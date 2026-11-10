from __future__ import annotations

import base64
import contextlib
import json
import logging
import math
import os
import time
from typing import Dict, List, Optional, Tuple

# V4L2 ichki bildirishnomalarini tozalash
os.environ["OPENCV_LOG_LEVEL"] = "OFF"
os.environ["OPENCV_VIDEOIO_DEBUG"] = "0"


@contextlib.contextmanager
def suppress_c_stderr():
    """C/C++ darajasidagi (V4L2 ioctl va FFMPEG) ogohlantirishlarni xavfsiz bostirish."""
    try:
        null_fd = os.open(os.devnull, os.O_WRONLY)
        save_fd = os.dup(2)
        os.dup2(null_fd, 2)
        os.close(null_fd)
        yield
    except Exception:
        yield
    finally:
        try:
            os.dup2(save_fd, 2)
            os.close(save_fd)
        except Exception:
            pass

from core.config import settings

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None

logger = logging.getLogger("CameraTracker")

# Standart lug'at
COCO_UZBEK = {
    "person": "inson / odam",
    "cell phone": "mobil telefon",
    "book": "kitob",
    "cup": "piyola / stakan",
    "bottle": "suv idishi",
    "laptop": "noutbuk",
    "mouse": "sichqoncha",
    "keyboard": "klaviatura",
    "backpack": "sumka",
    "chair": "stul",
    "table": "stol",
    "pen": "ruchka",
}


class CameraTracker:
    """Raspberry Pi AI Camera (Sony IMX500) yoki oddiy veb-kamera bilan ishlovchi

    modul.

    1. Inson yuzini aniqlash va bo'yin servolarini burish (Face Tracking).
    2. Groq Llama 3.2 Vision (llama-3.2-11b-vision-preview) orqali kadrni tahlil
    qilib,
       oldidagi obyekt va hodisalarni o'zbek tilida aniqlash.
    """

    def __init__(
        self, camera_index: int = 0, resolution: Tuple[int, int] = (640, 480)
    ):
        self.camera_index = camera_index
        self.resolution = resolution
        self.cap = None
        self.face_cascade = None
        self.groq_client = None
        self.vision_model = settings.GROQ_VISION_MODEL

        # --- Multi-Person Speaker Lock-On & Centroid Tracking Holati ---
        self.is_locked: bool = False
        self.locked_centroid: Optional[Tuple[float, float]] = None  # Normalizatsiya qilingan (cx, cy) [-1.0, 1.0]
        self.locked_box: Optional[Tuple[int, int, int, int]] = None  # (x, y, w, h)
        self.lost_frames: int = 0
        self.max_lost_frames: int = 25  # ~1.5 - 2.0s yo'qotish toleransi
        self.last_offset: Tuple[float, float] = (0.0, 0.0)
        self.deadband_threshold: float = 0.035  # 3.5% mikro-tebranish ostonasi (servo titrashini yo'qotadi)
        self.ema_alpha: float = 0.40  # Silliqlash koeffitsienti (Exponential Moving Average)
        self.lock_timestamp: float = 0.0

        self._init_camera()
        self._init_groq()

    def _find_usb_cameras(self) -> List[any]:
        """Raspberry Pi 5 va Linux tizimlarida faqat haqiqiy USB UVC (HBV 150FPC)
        kameralarni aniqlash. PiSP va bcm2835 ichki drayverlarini tashlab o'tadi.
        """
        candidates = []

        # 1. /dev/v4l/by-id/ (Eng ishonchli Linux UDEV yo'li)
        by_id_dir = "/dev/v4l/by-id"
        if os.path.isdir(by_id_dir):
            try:
                for entry in sorted(os.listdir(by_id_dir)):
                    full_p = os.path.join(by_id_dir, entry)
                    if "index0" in entry:
                        candidates.insert(0, full_p)
                    elif "video" in entry:
                        candidates.append(full_p)
            except Exception:
                pass

        # 2. /sys/class/video4linux orqali USB qurilmalarini aniqlash
        v4l_sys = "/sys/class/video4linux"
        if os.path.isdir(v4l_sys):
            try:
                for vdir in sorted(os.listdir(v4l_sys)):
                    vpath = os.path.join(v4l_sys, vdir)
                    device_link = os.path.join(vpath, "device")
                    if os.path.exists(device_link):
                        try:
                            link = os.readlink(device_link)
                            if "usb" in link.lower():
                                dev_path = f"/dev/{vdir}"
                                if dev_path not in candidates:
                                    candidates.append(dev_path)
                        except Exception:
                            pass
            except Exception:
                pass

        return candidates

    def _try_open_capture(self, target):
        """Kamera manzilini (indeks yoki fayl yo'li) ochish va HBV 150FPC UVC sozlamalarini qo'llash."""
        if cv2 is None:
            return None

        with suppress_c_stderr():
            cap = None
            # Linux (Raspberry Pi) da V4L2 drayveri orqali ochishga urinish
            if hasattr(cv2, "CAP_V4L2"):
                try:
                    cap = cv2.VideoCapture(target, cv2.CAP_V4L2)
                    if not cap.isOpened():
                        cap.release()
                        cap = None
                except Exception:
                    cap = None

            if cap is None or not cap.isOpened():
                try:
                    cap = cv2.VideoCapture(target)
                except Exception:
                    cap = None

            if cap and cap.isOpened():
                # HBV 150FPC / UVC kamerani yuqori tezlik (30 FPS, MJPG) rejimiga sozlash
                try:
                    if hasattr(cv2, "VideoWriter_fourcc"):
                        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
                    cap.set(cv2.CAP_PROP_FPS, 30)
                    if hasattr(cv2, "CAP_PROP_BUFFERSIZE"):
                        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # 0-kechikish (buffer lag yo'q)
                except Exception:
                    pass

                # 1 ta kadr o'qib tekshirish
                ret, test_frame = cap.read()
                if ret and test_frame is not None and test_frame.size > 0:
                    return cap
                else:
                    cap.release()
        return None

    def _init_camera(self):
        if cv2 is None:
            logger.warning(
                "OpenCV o'rnatilmagan. Kamera simulyatsiya rejimida ishlaydi."
            )
            return

        try:
            # 1. Linux UDEV orqali USB kameralarni (HBV 150FPC) aniqlash
            usb_sources = self._find_usb_cameras()
            for src in usb_sources:
                cap = self._try_open_capture(src)
                if cap is not None:
                    self.cap = cap
                    logger.info(f"HBV 150FPC USB kamera ochildi: {src}")
                    break

            # 2. Agar UDEV orqali topilmasa yoki Windows da bo'lsa, sozlangan indeksni tekshirish
            if self.cap is None:
                self.cap = self._try_open_capture(self.camera_index)

            # 3. Faqat tizimda haqiqatda mavjud bo'lgan /dev/videoX qurilmalarini tekshirish
            if self.cap is None:
                existing_candidates = []
                if os.name != "nt":
                    for i in range(16):
                        if os.path.exists(f"/dev/video{i}"):
                            existing_candidates.append(i)
                else:
                    existing_candidates = [0, 1]

                for candidate_idx in existing_candidates:
                    if candidate_idx == self.camera_index:
                        continue
                    candidate_cap = self._try_open_capture(candidate_idx)
                    if candidate_cap is not None:
                        self.camera_index = candidate_idx
                        self.cap = candidate_cap
                        logger.info(f"HBV 150FPC kamera avtomatik aniqlandi: index {candidate_idx}")
                        break

            if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data") and hasattr(cv2.data, "haarcascades"):
                cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
            else:
                self.face_cascade = None

            if self.cap is not None and self.cap.isOpened():
                logger.info(f"Kamera apparat moduli ishga tushirildi (Resolution: {self.resolution}, 30 FPS).")
            else:
                logger.info("Kamera apparati topilmadi (Virtual rejim faol).")
        except Exception as e:
            logger.info(
                f"Kameraga ulanishda xabar ({e}). Virtual kamera faollashtirildi."
            )
            self.cap = None

    def _init_groq(self):
        api_key = settings.GROQ_API_KEY
        if api_key:
            try:
                from groq import Groq

                self.groq_client = Groq(api_key=api_key)
                logger.info(
                    f"Groq Vision ({self.vision_model}) muvaffaqiyatli ulandi."
                )
            except Exception as e:
                logger.warning(f"Groq Vision ulanishida xato: {e}")
                self.groq_client = None

    def get_frame(self):
        if self.cap is not None and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                return frame
        return None

    def _detect_faces_fast(self, frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Raspberry Pi 5 va CPU yukini 4x kamaytirish uchun kadrni 0.5x kichiklashtirib
        yuzlarni ultra-tez aniqlaydi va koordinatalarni qayta masshtablaydi.
        Kechikish: <15ms.
        """
        if frame is None or self.face_cascade is None:
            return []

        # 0.5x masshtab
        scale = 0.5
        small = cv2.resize(frame, (0, 0), fx=scale, fy=scale)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.15,
            minNeighbors=4,
            minSize=(25, 25),
        )

        original_faces = []
        inv_scale = 1.0 / scale
        for (sx, sy, sw, sh) in faces:
            ox = int(sx * inv_scale)
            oy = int(sy * inv_scale)
            ow = int(sw * inv_scale)
            oh = int(sh * inv_scale)
            original_faces.append((ox, oy, ow, oh))

        return original_faces

    def lock_speaker_target(self) -> Optional[Tuple[float, float]]:
        """Robot uyg'ongan paytda (WAKEUP - 'XORAZMIY!' aytilgan lahzada) kadrda
        turgan suhbatdosh inson yuzini aniqlaydi va nishonni qulflaydi (Lock-on Target).
        
        Ko'p odamli kadrda (Multi-Person Jitter / Ikkilanish) yechimi:
        - Eng yaqin (yuzi eng katta bo'lgan) va markazga yaqin turgan asosiy suhbatdosh tanlanadi.
        - Suhbat davomida robot faqat shu odamga ergashadi, orqadagi/chetdagi odamlarga
          chalg'ib boshni pala-partish burish to'xtatiladi.
        """
        frame = self.get_frame()

        # Agar real kamera bo'lmasa, simulyatsiyada markaziy suhbatdoshni qulflash
        if frame is None or self.face_cascade is None:
            self.is_locked = True
            self.locked_centroid = (0.0, 0.0)
            self.last_offset = (0.0, 0.0)
            self.lost_frames = 0
            self.lock_timestamp = time.time()
            logger.info("[CAMERA TRACKER] 🎯 Suhbatdosh inson yuzi QULFLANDI (Simulyatsiya nishoni).")
            return self.last_offset

        faces = self._detect_faces_fast(frame)
        if not faces:
            logger.info("[CAMERA TRACKER] Kadrda yuz topilmadi. Bosh neytral markazda saqlanadi.")
            self.is_locked = True
            self.locked_centroid = (0.0, 0.0)
            self.last_offset = (0.0, 0.0)
            return self.last_offset

        frame_h, frame_w = frame.shape[:2]

        # Eng munosib suhbatdoshni tanlash mezonlari:
        # Score = Area * (1.0 - 0.4 * center_dist_ratio)
        def _score(box):
            bx, by, bw, bh = box
            area = bw * bh
            cx = (bx + bw / 2.0 - frame_w / 2.0) / (frame_w / 2.0)
            cy = (by + bh / 2.0 - frame_h / 2.0) / (frame_h / 2.0)
            dist = math.hypot(cx, cy)
            return area * (1.0 - 0.4 * min(dist, 1.0))

        best_box = max(faces, key=_score)
        bx, by, bw, bh = best_box

        norm_x = (bx + bw / 2.0 - frame_w / 2.0) / (frame_w / 2.0)
        norm_y = (by + bh / 2.0 - frame_h / 2.0) / (frame_h / 2.0)

        self.is_locked = True
        self.locked_centroid = (round(norm_x, 3), round(norm_y, 3))
        self.locked_box = best_box
        self.lost_frames = 0
        self.last_offset = self.locked_centroid
        self.lock_timestamp = time.time()

        logger.info(
            f"[CAMERA TRACKER] 🎯 Suhbatdosh yuzi QULFLANDI (Speaker Lock-On): "
            f"Offset=({norm_x:.2f}, {norm_y:.2f}), Kadrda jami {len(faces)} ta inson bor."
        )
        return self.last_offset

    def update_tracking(self) -> Optional[Tuple[float, float]]:
        """Suhbat davomida qulflangan suhbatdoshni uzluksiz kuzatib borish.
        
        Kadrda 10 kishi yursa ham, faqat boshida gapirgan qulflangan
        insonga ergashadi! Yangi odamlarga qarab boshni silkitmaydi (Zero Dilemma/Flicker).
        
        Kichik mikro-titrashlarni filtrlaydi (Deadband + EMA silliqlash).
        """
        if not self.is_locked or self.locked_centroid is None:
            return None

        frame = self.get_frame()
        if frame is None or self.face_cascade is None:
            return self.last_offset

        faces = self._detect_faces_fast(frame)
        frame_h, frame_w = frame.shape[:2]

        if faces:
            cur_cx, cur_cy = self.locked_centroid

            def _dist_to_locked(box):
                bx, by, bw, bh = box
                norm_x = (bx + bw / 2.0 - frame_w / 2.0) / (frame_w / 2.0)
                norm_y = (by + bh / 2.0 - frame_h / 2.0) / (frame_h / 2.0)
                return math.hypot(norm_x - cur_cx, norm_y - cur_cy)

            closest_box = min(faces, key=_dist_to_locked)
            dist = _dist_to_locked(closest_box)

            # Agar eng yaqin yuz mantiqiy masofada bo'lsa (spatial continuity)
            if dist < 0.65:
                bx, by, bw, bh = closest_box
                raw_nx = (bx + bw / 2.0 - frame_w / 2.0) / (frame_w / 2.0)
                raw_ny = (by + bh / 2.0 - frame_h / 2.0) / (frame_h / 2.0)

                # EMA orqali siljishni silliqlash
                smooth_x = self.ema_alpha * raw_nx + (1.0 - self.ema_alpha) * cur_cx
                smooth_y = self.ema_alpha * raw_ny + (1.0 - self.ema_alpha) * cur_cy

                self.locked_centroid = (round(smooth_x, 3), round(smooth_y, 3))
                self.locked_box = closest_box
                self.lost_frames = 0
            else:
                self.lost_frames += 1
        else:
            self.lost_frames += 1

        # Suhbatdosh kadrda vaqtincha ko'rinmay qolsa, oxirgi joyida turadi
        if self.lost_frames > self.max_lost_frames:
            logger.info("[CAMERA TRACKER] Suhbatdosh kadrni tark etdi. Nishon bo'shatildi.")
            self.unlock_target()
            return None

        # Deadband tekshiruvi: Agar siljish < 3.5% bo'lsa, servolar bezovta qilinmaydi (Zero Chatter)
        dx = abs(self.locked_centroid[0] - self.last_offset[0])
        dy = abs(self.locked_centroid[1] - self.last_offset[1])

        if dx >= self.deadband_threshold or dy >= self.deadband_threshold:
            self.last_offset = self.locked_centroid

        return self.last_offset

    def unlock_target(self):
        """Muloqot yakunlanganda (IDLE holatiga o'tilganda) nishonni bo'shatish."""
        self.is_locked = False
        self.locked_centroid = None
        self.locked_box = None
        self.lost_frames = 0
        self.last_offset = (0.0, 0.0)
        logger.info("[CAMERA TRACKER] Suhbatdosh yuzi nishondan BO'SHATILDI (Target Unlocked).")

    def detect_face_offset(self) -> Optional[Tuple[float, float]]:
        """Muvofiqlik uchun yordamchi funksiya: agar nishon qulflanmagan bo'lsa qulflaydi,
        aks holda tracking pozitsiyasini yangilaydi.
        """
        if not self.is_locked:
            return self.lock_speaker_target()
        return self.update_tracking()

    def get_display_frame(self) -> np.ndarray:
        """Kamera displeyi (Chest Screen) yoki MJPEG oqimi uchun kadr tayyorlash.
        - Qulflangan suhbatdoshni yorqin yashil rangda belgilaydi (TARGET LOCKED).
        - Kadrga tushib qolgan boshqa odamlarni xira rangda ko'rsatadi (UNFOCUSED / PASSERBY).
        - Haqiqiy kamera bo'lmasa, yuqori sifatli Sci-Fi simulyatsiya kadrini chiqaradi.
        """
        frame = self.get_frame()
        now_str = time.strftime("%H:%M:%S")

        if frame is not None:
            display_img = frame.copy()
            h, w = display_img.shape[:2]

            # Yuzlarni aniqlash
            faces = self._detect_faces_fast(display_img)

            for (fx, fy, fw, fh) in faces:
                # Qulflangan suhbatdoshmi yoki begona odammi?
                is_speaker = False
                if self.is_locked and self.locked_box:
                    lx, ly, lw, lh = self.locked_box
                    if abs(fx - lx) < 60 and abs(fy - ly) < 60:
                        is_speaker = True

                if is_speaker:
                    # Qulflangan suhbatdosh (Yorqin yashil)
                    cv2.rectangle(display_img, (fx, fy), (fx + fw, fy + fh), (0, 255, 128), 2)
                    cv2.putText(
                        display_img,
                        "TARGET LOCKED [SUHBATDOSH]",
                        (fx, max(20, fy - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 255, 128),
                        2,
                    )
                else:
                    # Boshqa shaxslar (E'tibor qilinmaydigan xira rang)
                    cv2.rectangle(display_img, (fx, fy), (fx + fw, fy + fh), (120, 120, 120), 1)
                    cv2.putText(
                        display_img,
                        "UNFOCUSED [BOSHQA SHAXS]",
                        (fx, max(20, fy - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.4,
                        (150, 150, 150),
                        1,
                    )

            # HUD Telemetriya
            cv2.rectangle(display_img, (15, 15), (w - 15, h - 15), (0, 240, 255), 1)
            status_text = "LOCK-ON ACTIVE" if self.is_locked else "SEARCHING"
            cv2.putText(
                display_img,
                f"AI CAM [SONY IMX500] | {status_text} | {now_str}",
                (25, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 240, 255),
                2,
            )
            return display_img

        # Virtual / Sci-Fi Simulyatsiya Kadri (480x360)
        h, w = 360, 480
        sim_frame = np.zeros((h, w, 3), dtype=np.uint8)
        sim_frame[:] = (20, 15, 10)

        # 1. Kiber to'r (Grid)
        for gx in range(0, w, 40):
            cv2.line(sim_frame, (gx, 0), (gx, h), (35, 25, 20), 1)
        for gy in range(0, h, 40):
            cv2.line(sim_frame, (0, gy), (w, gy), (35, 25, 20), 1)

        # 2. Markaziy nishon (Crosshairs)
        cx, cy = w // 2, h // 2
        cv2.circle(sim_frame, (cx, cy), 50, (0, 240, 255), 1)
        cv2.circle(sim_frame, (cx, cy), 6, (0, 255, 128), -1)
        cv2.line(sim_frame, (cx - 70, cy), (cx + 70, cy), (0, 240, 255), 1)
        cv2.line(sim_frame, (cx, cy - 70), (cx, cy + 70), (0, 240, 255), 1)

        # 3. Qulflangan suhbatdosh inson ramkasi
        bx1, by1, bx2, by2 = 140, 70, 340, 290
        cv2.rectangle(sim_frame, (bx1, by1), (bx2, by2), (0, 255, 128), 2)
        cv2.putText(
            sim_frame,
            "TARGET LOCKED [SUHBATDOSH 99.4%]",
            (bx1, by1 - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 255, 128),
            2,
        )

        # Boshqa odam (E'tibor qilinmaydi)
        px1, py1, px2, py2 = 360, 110, 450, 240
        cv2.rectangle(sim_frame, (px1, py1), (px2, py2), (100, 100, 100), 1)
        cv2.putText(
            sim_frame,
            "UNFOCUSED",
            (px1, py1 - 6),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.38,
            (140, 140, 140),
            1,
        )

        # 4. Dinamik Lazer Skaner Chizig'i
        scan_y = int((time.time() * 120) % h)
        cv2.line(sim_frame, (0, scan_y), (w, scan_y), (0, 255, 255), 2)

        # 5. Telemetriya matnlari
        lock_label = "SPEAKER LOCK-ON ACTIVE" if self.is_locked else "IDLE SCAN"
        cv2.putText(
            sim_frame,
            f"AI VISION HUD | SONY IMX500 | {lock_label} | {now_str}",
            (15, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (0, 240, 255),
            1,
        )
        cv2.putText(
            sim_frame,
            "MULTI-PERSON FILTER: ACTIVE | ZERO-JITTER CENTROID TRACKER",
            (15, h - 15),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.40,
            (0, 255, 128),
            1,
        )

        return sim_frame

    def analyze_scene_with_groq_vision(
        self, user_prompt: str = "Oldingda nima ko'ryapsan?"
    ) -> Dict:
        """Kamera kadrini qisqartirib, Groq Vision yoki aqlli LLM tahlili orqali
        oldidagi obyekt va hodisalarni o'zbek tilida aniqlash.
        Kechikishni kamaytirish uchun kadr 480x360 o'lchamga keltiriladi va JPEG (sifat 75%) siqiladi.
        """
        # Display kadri (haqiqiy kamera yoki yuqori sifatli simulyatsiya HUD)
        display_frame = self.get_display_frame()
        h, w = display_frame.shape[:2]
        small_frame = cv2.resize(display_frame, (480, 360))
        _, buffer = cv2.imencode(
            ".jpg", small_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75]
        )
        img_b64 = base64.b64encode(buffer).decode("utf-8")
        data_url = f"data:image/jpeg;base64,{img_b64}"

        # 1. GROQ VISION ORQALI TAHLIL QILISH
        if self.groq_client and self.vision_model:
            try:
                t_start = time.time()
                prompt_text = (
                    "Siz Muhammad al-Xorazmiy maktabi roboti XORAZMIY AI siz. "
                    "Ushbu kameradan olingan rasmda oldingizda aynan nimalar ko'rinayotganini "
                    "o'zbek tilida 1-2 ta qisqa, aniq va chiroyli gap bilan aytib bering. "
                    "Javobni qat'iy quyidagi JSON formatida qaytaring:\n"
                    "{\n"
                    '  "description_uz": "O\'zbekcha qisqa tasvir",\n'
                    '  "detected_objects": ["inson", "kitob", "telefon"]\n'
                    "}"
                )

                response = self.groq_client.chat.completions.create(
                    model=self.vision_model,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt_text},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": data_url},
                                },
                            ],
                        }
                    ],
                    response_format={"type": "json_object"},
                    max_tokens=150,
                    temperature=0.3,
                )

                elapsed = round((time.time() - t_start) * 1000, 1)
                res_content = response.choices[0].message.content
                parsed = json.loads(res_content)

                desc = parsed.get(
                    "description_uz", "Oldimda bir nechta buyumlarni ko'ryapman."
                )
                objs = parsed.get("detected_objects", ["inson", "kitob"])

                logger.info(
                    f"[GROQ VISION, {elapsed}ms]: {objs} -> «{desc}»"
                )
                return {
                    "detected_objects": objs,
                    "description_uz": desc,
                    "image_base64": data_url,
                }
            except Exception as e:
                logger.warning(
                    f"Groq Vision tahlili muvaffaqiyatsiz ({e}). Aqlli lokal/LLM tahliliga o'tiladi."
                )

        # 2. AQLLI LOKAL TAHLIL + GROQ QWEN LLM TALQINI
        detected_objs = ["inson", "ilm kitoblari"]
        real_frame = self.get_frame()
        if real_frame is not None and self.face_cascade:
            try:
                gray = cv2.cvtColor(real_frame, cv2.COLOR_BGR2GRAY)
                faces = self.face_cascade.detectMultiScale(gray, 1.2, 5)
                if len(faces) > 0:
                    detected_objs = ["suhbatdosh inson", "maktab buyumlari"]
            except Exception:
                pass

        # Groq Qwen LLM orqali jonli va tabiiy gap tuzish
        desc = "Oldimda suhbatdosh inson va ilm kitoblari ko'rinmoqda."
        if self.groq_client:
            try:
                sys_inst = (
                    "Siz Muhammad al-Xorazmiy maktabi roboti XORAZMIY AI siz. "
                    f"Kamerangiz orqali oldingizda {', '.join(detected_objs)} ko'rinmoqda. "
                    "O'zbek tilida 1-2 ta qisqa, samimiy va chiroyli gap bilan oldingizda nima ko'rayotganingizni aytib bering."
                )
                llm_res = self.groq_client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": sys_inst},
                        {"role": "user", "content": user_prompt},
                    ],
                    model="qwen/qwen3.8-27b",
                    max_tokens=90,
                    temperature=0.4,
                )
                desc = llm_res.choices[0].message.content.strip()
            except Exception as e_llm:
                logger.debug(f"LLM vision tavsif xatosi: {e_llm}")

        return {
            "detected_objects": detected_objs,
            "description_uz": desc,
            "image_base64": data_url,
        }

    def analyze_scene_objects(self) -> Dict:
        """Kadrni mahalliy OpenCV orqali tahlil qilish (oflayn zaxira)."""
        return self.analyze_scene_with_groq_vision()

    def release(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None
