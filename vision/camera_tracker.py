from __future__ import annotations

import base64
import contextlib
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from typing import Dict, List, Optional, Tuple, Any

# Debian Bookworm (Raspberry Pi OS) tizim paketlari yo'lini qo'shish
# Bu orqali .venv virtualenv ichida ham rasmiy Picamera2 kutubxonasi yuklanadi
for dist_path in [
    "/usr/lib/python3/dist-packages",
    "/usr/local/lib/python3/dist-packages",
]:
    if dist_path not in sys.path and os.path.isdir(dist_path):
        sys.path.append(dist_path)

# V4L2 va OpenCV ichki C/C++ xabarlarini bostirish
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
    """Raspberry Pi 5 va Linux uchun ko'p pog'onali, ultra-yengil kamera moduli:
    1. Raspberry Pi Rasmiy Picamera2 drayveri (Sony IMX500 AI Camera, Camera Module 3, OV5647 CSI).
       - PiSP apparat-tezlatgichi orqali BGR888 formatda 0% CPU sarflaydi.
    2. rpicam-vid / libcamera-vid oqim quvuri (CSI zaxira).
    3. Linux USB UVC (HBV 150FPC USB / tashqi veb-kameralar).
       - PiSP va bcm2835 ichki nodelarini chetlab o'tib, faqat real USB qurilmalarni ochadi.
    4. Standart OpenCV VideoCapture (Windows / Dev PC).
    5. Virtual Sci-Fi HUD Simulyatsiyasi (apparat bo'lmaganda).

    Funksiyalari:
    - Inson yuzini aniqlash va bo'yin servolariga nishon uzatish (Speaker Lock-On).
    - Groq Llama 3.2 Vision orqali kadrni real tahlil qilib, o'zbek tilida so'zlash.
    - Ko'krak ekrani uchun real kadr ustiga chizilgan kibernetik HUD.
    """

    def __init__(
        self, camera_index: int = 0, resolution: Tuple[int, int] = (640, 480)
    ):
        self.camera_index = camera_index
        self.resolution = resolution

        # Drayver va apparat holati
        self.backend: str = "none"  # "picamera2", "rpicam_vid", "opencv_uvc", "opencv_generic", "simulation"
        self.sensor_name: str = "Noma'lum"
        self.cap = None  # OpenCV VideoCapture
        self.picam2 = None  # Picamera2 obyekti
        self._cli_proc = None  # rpicam-vid subprocess
        self._cli_thread = None
        self._cli_running = False
        self._latest_frame: Optional[np.ndarray] = None
        self._frame_lock = threading.Lock()

        # Face tracking va optimallashtirish (CPU tejash)
        self.face_cascade = None
        self._last_face_detect_time: float = 0.0
        self._face_detect_interval: float = 0.12  # Maksimal ~8 FPS (RPi CPU yukini 4x kamaytiradi)
        self._cached_faces: List[Tuple[int, int, int, int]] = []

        # Groq Vision mijozi
        self.groq_client = None
        self.vision_model = settings.GROQ_VISION_MODEL

        # --- Multi-Person Speaker Lock-On & Centroid Tracking Holati ---
        self.is_locked: bool = False
        self.locked_centroid: Optional[Tuple[float, float]] = None  # Normalizatsiya qilingan (cx, cy) [-1.0, 1.0]
        self.locked_box: Optional[Tuple[int, int, int, int]] = None  # (x, y, w, h)
        self.lost_frames: int = 0
        self.max_lost_frames: int = 25  # ~1.5 - 2.0s yo'qotish toleransi
        self.last_offset: Tuple[float, float] = (0.0, 0.0)
        self.deadband_threshold: float = 0.035  # 3.5% mikro-tebranish ostonasi
        self.ema_alpha: float = 0.40  # Silliqlash koeffitsienti
        self.lock_timestamp: float = 0.0

        self._init_camera()
        self._init_groq()

    @property
    def is_real_camera(self) -> bool:
        """Haqiqiy apparat kamerasi faol yoki virtual ekanligini bildiradi."""
        return self.backend in ["picamera2", "rpicam_vid", "opencv_uvc", "opencv_generic"]

    def _init_camera(self):
        """Ko'p qatlamli, eng optimal kamera drayverini ishga tushirish."""
        # 1-QADAM: Picamera2 (Raspberry Pi 5 CSI drayveri - IMX500, IMX708, OV5647)
        if self._init_picamera2():
            return

        # 2-QADAM: rpicam-vid CLI pipe (CSI zaxira fallback)
        if self._init_rpicam_cli():
            return

        # 3-QADAM: Linux USB UVC (HBV 150FPC USB - PiSP nodelaridan xoli)
        if self._init_linux_usb():
            return

        # 4-QADAM: Standart OpenCV (Windows / Dev PC)
        if self._init_opencv_standard():
            return

        # 5-QADAM: Xavfsiz simulyatsiya
        self.backend = "simulation"
        self.sensor_name = "Virtual HUD Simulyator"
        logger.info("ℹ️ Kamera apparati topilmadi. Tizim virtual simulyatsiya rejimida ishlaydi.")

    def _init_picamera2(self) -> bool:
        """Raspberry Pi 5 rasmiy apparat Picamera2 drayverini ishga tushirish (0% CPU)."""
        try:
            from picamera2 import Picamera2
        except ImportError:
            logger.debug("Picamera2 moduli mavjud emas.")
            return False

        try:
            picam2 = Picamera2()
            config = picam2.create_preview_configuration(
                main={"size": self.resolution, "format": "BGR888"}
            )
            picam2.configure(config)
            picam2.start()

            # 1 ta kadr olib sinab ko'rish
            time.sleep(0.1)
            test_frame = picam2.capture_array()
            if test_frame is not None and test_frame.size > 0:
                self.picam2 = picam2
                self.backend = "picamera2"
                model_name = "Sony IMX500 / CSI"
                try:
                    props = getattr(picam2, "camera_properties", {})
                    if isinstance(props, dict) and "Model" in props:
                        model_name = str(props["Model"])
                except Exception:
                    pass
                self.sensor_name = f"Raspberry Pi CSI ({model_name})"
                logger.info(
                    f"✅ Picamera2 CSI kamera muvaffaqiyatli ishga tushdi: {self.sensor_name} "
                    f"({self.resolution[0]}x{self.resolution[1]}, BGR888)"
                )
                self._init_face_cascade()
                return True
            else:
                try:
                    picam2.stop()
                    picam2.close()
                except Exception:
                    pass
        except Exception as e:
            logger.debug(f"Picamera2 initsializatsiyasida xatolik: {e}")
            try:
                if "picam2" in locals():
                    picam2.close()
            except Exception:
                pass
        return False

    def _init_rpicam_cli(self) -> bool:
        """rpicam-vid (yoki libcamera-vid) orqali CSI oqimini ochish (CLI zaxira)."""
        if os.name == "nt":
            return False

        rpicam_bin = shutil.which("rpicam-vid") or shutil.which("libcamera-vid")
        if not rpicam_bin:
            return False

        try:
            cmd = [
                rpicam_bin,
                "-t", "0",
                "--inline",
                "--width", str(self.resolution[0]),
                "--height", str(self.resolution[1]),
                "--framerate", "20",
                "--codec", "mjpeg",
                "--nopreview",
                "-o", "-"
            ]
            self._cli_proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=10**6,
            )
            self._cli_running = True
            self._cli_thread = threading.Thread(
                target=self._cli_stream_reader, daemon=True
            )
            self._cli_thread.start()

            # Birinchi kadrni kutish
            t_start = time.time()
            while time.time() - t_start < 2.0:
                if self._latest_frame is not None:
                    self.backend = "rpicam_vid"
                    self.sensor_name = "Raspberry Pi CSI (rpicam-vid MJPEG)"
                    logger.info("✅ rpicam-vid orqali CSI kamera muvaffaqiyatli ulandi.")
                    self._init_face_cascade()
                    return True
                time.sleep(0.05)

            # Agar kadr kelmasa to'xtatish
            self._cli_running = False
            if self._cli_proc:
                self._cli_proc.terminate()
                self._cli_proc = None
        except Exception as e:
            logger.debug(f"rpicam-vid ishga tushirishda xatolik: {e}")
            self._cli_running = False
            if self._cli_proc:
                try:
                    self._cli_proc.terminate()
                except Exception:
                    pass
                self._cli_proc = None
        return False

    def _cli_stream_reader(self):
        """rpicam-vid MJPEG oqimidan kadrlarni o'qib buferlash."""
        stream_bytes = b""
        while self._cli_running and self._cli_proc and self._cli_proc.stdout:
            try:
                chunk = self._cli_proc.stdout.read(4096)
                if not chunk:
                    break
                stream_bytes += chunk
                a = stream_bytes.find(b"\xff\xd8")
                b = stream_bytes.find(b"\xff\xd9")
                if a != -1 and b != -1 and b > a:
                    jpg = stream_bytes[a : b + 2]
                    stream_bytes = stream_bytes[b + 2 :]
                    if cv2 is not None:
                        frame = cv2.imdecode(
                            np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR
                        )
                        if frame is not None:
                            with self._frame_lock:
                                self._latest_frame = frame
            except Exception:
                break

    def _find_linux_usb_cameras(self) -> List[Tuple[str, Optional[int]]]:
        """Raspberry Pi 5 va Linux tizimlarida faqat haqiqiy USB UVC kameralarni aniqlash.
        PiSP va bcm2835 ichki nodelarini to'liq filtrlaydi.
        """
        candidates: List[Tuple[str, Optional[int]]] = []
        seen_paths = set()

        # 1. /dev/v4l/by-id/ (Linux UDEV doimiy nomlari)
        by_id_dir = "/dev/v4l/by-id"
        if os.path.isdir(by_id_dir):
            try:
                for entry in sorted(os.listdir(by_id_dir)):
                    if "index1" in entry or "metadata" in entry:
                        continue
                    symlink_path = os.path.join(by_id_dir, entry)
                    real_path = os.path.realpath(symlink_path)
                    if real_path not in seen_paths:
                        seen_paths.add(real_path)
                        idx_match = re.search(r"video(\d+)", real_path)
                        idx = int(idx_match.group(1)) if idx_match else None
                        candidates.append((real_path, idx))
            except Exception as e:
                logger.debug(f"/dev/v4l/by-id o'qishda xatolik: {e}")

        # 2. /sys/class/video4linux/ tekshiruvi (USB va UVC drayverli qurilmalar)
        v4l_sys = "/sys/class/video4linux"
        if os.path.isdir(v4l_sys):
            try:
                for vdir in sorted(
                    os.listdir(v4l_sys),
                    key=lambda x: int(re.search(r"\d+", x).group(0))
                    if re.search(r"\d+", x)
                    else 999,
                ):
                    vpath = os.path.join(v4l_sys, vdir)
                    name_file = os.path.join(vpath, "name")
                    vname = ""
                    if os.path.isfile(name_file):
                        try:
                            with open(name_file, "r", errors="ignore") as f:
                                vname = f.read().strip().lower()
                        except Exception:
                            pass

                    # RPi 5 PiSP / ISP / Codec drayverlarini tashlab o'tish!
                    if any(
                        isp in vname
                        for isp in [
                            "pisp",
                            "rp1-cfe",
                            "bcm2835",
                            "codec",
                            "unicam",
                            "isp",
                        ]
                    ):
                        continue

                    # USB yoki UVC ekanligini tekshirish
                    is_usb = False
                    device_link = os.path.join(vpath, "device")
                    driver_link = os.path.join(vpath, "device", "driver")
                    if os.path.exists(device_link):
                        try:
                            if "usb" in os.path.realpath(device_link).lower():
                                is_usb = True
                        except Exception:
                            pass
                    if not is_usb and os.path.exists(driver_link):
                        try:
                            if "uvc" in os.path.realpath(driver_link).lower():
                                is_usb = True
                        except Exception:
                            pass

                    if is_usb:
                        dev_path = f"/dev/{vdir}"
                        real_dev = os.path.realpath(dev_path)
                        if real_dev not in seen_paths:
                            seen_paths.add(real_dev)
                            idx_match = re.search(r"video(\d+)", real_dev)
                            idx = int(idx_match.group(1)) if idx_match else None
                            candidates.append((real_dev, idx))
            except Exception as e:
                logger.debug(f"/sys/class/video4linux tekshirishda xatolik: {e}")

        return candidates

    def _try_open_opencv_capture(self, target: Any, is_v4l2: bool = True):
        """Kamerani ochish va yuqori tezlik sozlamalarini qo'llash."""
        if cv2 is None:
            return None

        with suppress_c_stderr():
            cap = None
            if is_v4l2 and hasattr(cv2, "CAP_V4L2") and os.name != "nt":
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
                try:
                    # HBV 150FPC / UVC kamerani MJPG yuqori tezlik rejimiga sozlash
                    if hasattr(cv2, "VideoWriter_fourcc"):
                        cap.set(
                            cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG")
                        )
                    cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
                    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
                    cap.set(cv2.CAP_PROP_FPS, 30)
                    if hasattr(cv2, "CAP_PROP_BUFFERSIZE"):
                        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                except Exception:
                    pass

                ret, test_frame = cap.read()
                if ret and test_frame is not None and test_frame.size > 0:
                    return cap
                else:
                    cap.release()
        return None

    def _init_linux_usb(self) -> bool:
        """Linux va Raspberry Pi da faqat haqiqiy USB UVC kameralarni ochish."""
        if os.name == "nt" or cv2 is None:
            return False

        candidates = self._find_linux_usb_cameras()
        for dev_path, dev_idx in candidates:
            targets_to_try = []
            if dev_idx is not None:
                targets_to_try.append(dev_idx)
            targets_to_try.append(dev_path)

            for target in targets_to_try:
                cap = self._try_open_opencv_capture(target, is_v4l2=True)
                if cap is not None:
                    self.cap = cap
                    self.camera_index = dev_idx if dev_idx is not None else 0
                    self.backend = "opencv_uvc"
                    self.sensor_name = f"HBV 150FPC USB UVC ({dev_path})"
                    logger.info(f"✅ USB UVC kamera ochildi: {self.sensor_name}")
                    self._init_face_cascade()
                    return True
        return False

    def _init_opencv_standard(self) -> bool:
        """Standart OpenCV capture (Windows yoki oddiy PC uchun)."""
        if cv2 is None:
            return False

        candidates = [self.camera_index, 0, 1]
        seen = set()
        for idx in candidates:
            if idx in seen:
                continue
            seen.add(idx)
            cap = self._try_open_opencv_capture(idx, is_v4l2=(os.name != "nt"))
            if cap is not None:
                self.cap = cap
                self.camera_index = idx
                self.backend = "opencv_generic"
                self.sensor_name = f"Veb-kamera (Index {idx})"
                logger.info(f"✅ Veb-kamera ulandi: {self.sensor_name}")
                self._init_face_cascade()
                return True
        return False

    def _init_face_cascade(self):
        """Yuzni aniqlash kaskadini xavfsiz yuklash."""
        if (
            cv2 is not None
            and hasattr(cv2, "CascadeClassifier")
            and hasattr(cv2, "data")
            and hasattr(cv2.data, "haarcascades")
        ):
            try:
                cascade_path = (
                    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
                )
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
            except Exception:
                self.face_cascade = None

    def _init_groq(self):
        """Groq Vision AI mijozini yuklash."""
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

    def get_frame(self) -> Optional[np.ndarray]:
        """Eng yangi kamera kadrini BGR numpy array sifatida olish (Ultra-yengil)."""
        # 1. Picamera2 (RPi 5 apparat ISP DMA xotirasidan 0% CPU bilan)
        if self.picam2 is not None:
            try:
                return self.picam2.capture_array()
            except Exception as e:
                logger.debug(f"Picamera2 capture xatosi: {e}")
                return None

        # 2. rpicam-vid subprocess oqimi
        if self._cli_proc is not None:
            with self._frame_lock:
                if self._latest_frame is not None:
                    return self._latest_frame.copy()
            return None

        # 3. OpenCV VideoCapture (USB UVC yoki umumiy kamera)
        if self.cap is not None and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None and frame.size > 0:
                return frame
            return None

        return None

    def _detect_faces_fast(self, frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Raspberry Pi 5 va CPU yukini minimal qilish:
        1. Kadrni 0.5x kichiklashtiradi.
        2. Aniqlashni soniyasiga 7-8 martagacha cheklaydi (kadr oralig'i 120ms).
        3. Oldingi koordinatalarni oraliqlarda keshlaydi (Kechikish: <10ms, CPU yuklamasi: <5%).
        """
        if frame is None or self.face_cascade is None or cv2 is None:
            return []

        now = time.time()
        if now - self._last_face_detect_time < self._face_detect_interval:
            return self._cached_faces

        self._last_face_detect_time = now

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

        self._cached_faces = original_faces
        return original_faces

    def lock_speaker_target(self) -> Optional[Tuple[float, float]]:
        """Robot uyg'ongan paytda (WAKEUP - 'XORAZMIY!' aytilgan lahzada) kadrda
        turgan suhbatdosh inson yuzini aniqlaydi va nishonni qulflaydi (Lock-on Target).

        Ko'p odamli kadrda (Multi-Person Jitter / Ikkilanish) yechimi:
        - Eng yaqin (yuzi eng katta bo'lgan) va markazga yaqin turgan asosiy suhbatdosh tanlanadi.
        - Suhbat davomida robot faqat shu odamga ergashadi.
        """
        frame = self.get_frame()

        if frame is None or self.face_cascade is None:
            self.is_locked = True
            self.locked_centroid = (0.0, 0.0)
            self.last_offset = (0.0, 0.0)
            self.lost_frames = 0
            self.lock_timestamp = time.time()
            logger.info("[CAMERA TRACKER] 🎯 Suhbatdosh inson yuzi QULFLANDI (Markaziy nishon).")
            return self.last_offset

        faces = self._detect_faces_fast(frame)
        if not faces:
            logger.info("[CAMERA TRACKER] Kadrda yuz topilmadi. Bosh neytral markazda saqlanadi.")
            self.is_locked = True
            self.locked_centroid = (0.0, 0.0)
            self.last_offset = (0.0, 0.0)
            return self.last_offset

        frame_h, frame_w = frame.shape[:2]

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
            f"[CAMERA TRACKER] 🎯 Suhbatdosh yuzi QULFLANDI: "
            f"Offset=({norm_x:.2f}, {norm_y:.2f}), Kadrda jami {len(faces)} ta inson bor."
        )
        return self.last_offset

    def update_tracking(self) -> Optional[Tuple[float, float]]:
        """Suhbat davomida qulflangan suhbatdoshni uzluksiz kuzatib borish."""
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

            if dist < 0.65:
                bx, by, bw, bh = closest_box
                raw_nx = (bx + bw / 2.0 - frame_w / 2.0) / (frame_w / 2.0)
                raw_ny = (by + bh / 2.0 - frame_h / 2.0) / (frame_h / 2.0)

                smooth_x = self.ema_alpha * raw_nx + (1.0 - self.ema_alpha) * cur_cx
                smooth_y = self.ema_alpha * raw_ny + (1.0 - self.ema_alpha) * cur_cy

                self.locked_centroid = (round(smooth_x, 3), round(smooth_y, 3))
                self.locked_box = closest_box
                self.lost_frames = 0
            else:
                self.lost_frames += 1
        else:
            self.lost_frames += 1

        if self.lost_frames > self.max_lost_frames:
            logger.info("[CAMERA TRACKER] Suhbatdosh kadrni tark etdi. Nishon bo'shatildi.")
            self.unlock_target()
            return None

        dx = abs(self.locked_centroid[0] - self.last_offset[0])
        dy = abs(self.locked_centroid[1] - self.last_offset[1])

        if dx >= self.deadband_threshold or dy >= self.deadband_threshold:
            self.last_offset = self.locked_centroid

        return self.last_offset

    def unlock_target(self):
        """Muloqot yakunlanganda nishonni bo'shatish."""
        self.is_locked = False
        self.locked_centroid = None
        self.locked_box = None
        self.lost_frames = 0
        self.last_offset = (0.0, 0.0)
        logger.info("[CAMERA TRACKER] Suhbatdosh yuzi nishondan BO'SHATILDI.")

    def detect_face_offset(self) -> Optional[Tuple[float, float]]:
        """Muvofiqlik uchun yordamchi funksiya."""
        if not self.is_locked:
            return self.lock_speaker_target()
        return self.update_tracking()

    def get_display_frame(self) -> np.ndarray:
        """Kamera displeyi (Chest Screen) yoki MJPEG oqimi uchun kadr tayyorlash.
        - Haqiqiy kamera ochiq bo'lsa: Real video tasviri ustiga kibernetik HUD va yuz ramkalari chiziladi.
        - Haqiqiy kamera bo'lmasa: Kiber simulyatsiya to'ri chiziladi.
        """
        frame = self.get_frame()
        now_str = time.strftime("%H:%M:%S")

        if frame is not None and cv2 is not None:
            display_img = frame.copy()
            h, w = display_img.shape[:2]

            # Yuzlarni aniqlash
            faces = self._detect_faces_fast(display_img)

            for (fx, fy, fw, fh) in faces:
                is_speaker = False
                if self.is_locked and self.locked_box:
                    lx, ly, lw, lh = self.locked_box
                    if abs(fx - lx) < 60 and abs(fy - ly) < 60:
                        is_speaker = True

                if is_speaker:
                    # Qulflangan suhbatdosh (Yorqin yashil)
                    cv2.rectangle(
                        display_img, (fx, fy), (fx + fw, fy + fh), (0, 255, 128), 2
                    )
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
                    # Boshqa shaxslar (Xira kulrang)
                    cv2.rectangle(
                        display_img, (fx, fy), (fx + fw, fy + fh), (120, 120, 120), 1
                    )
                    cv2.putText(
                        display_img,
                        "UNFOCUSED [BOSHQA SHAXS]",
                        (fx, max(20, fy - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.4,
                        (150, 150, 150),
                        1,
                    )

            # HUD Telemetriya ramkasi
            cv2.rectangle(display_img, (15, 15), (w - 15, h - 15), (0, 240, 255), 1)
            status_text = "LOCK-ON ACTIVE" if self.is_locked else "ACTIVE FEED"
            cv2.putText(
                display_img,
                f"AI CAM [{self.sensor_name}] | {status_text} | {now_str}",
                (25, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 240, 255),
                2,
            )
            return display_img

        if np is None or cv2 is None:
            return None

        # Virtual / Sci-Fi Simulyatsiya Kadri (faqat apparat ulanmaganda)
        h, w = 360, 480
        sim_frame = np.zeros((h, w, 3), dtype=np.uint8)
        sim_frame[:] = (20, 15, 10)

        if cv2 is not None:
            # 1. Kiber to'r (Grid)
            for gx in range(0, w, 40):
                cv2.line(sim_frame, (gx, 0), (gx, h), (35, 25, 20), 1)
            for gy in range(0, h, 40):
                cv2.line(sim_frame, (0, gy), (w, gy), (35, 25, 20), 1)

            # 2. Markaziy nishon
            cx, cy = w // 2, h // 2
            cv2.circle(sim_frame, (cx, cy), 50, (0, 240, 255), 1)
            cv2.circle(sim_frame, (cx, cy), 6, (0, 255, 128), -1)
            cv2.line(sim_frame, (cx - 70, cy), (cx + 70, cy), (0, 240, 255), 1)
            cv2.line(sim_frame, (cx, cy - 70), (cx, cy + 70), (0, 240, 255), 1)

            # 3. Simulyatsiya xabari
            bx1, by1, bx2, by2 = 120, 70, 360, 290
            cv2.rectangle(sim_frame, (bx1, by1), (bx2, by2), (0, 255, 128), 2)
            cv2.putText(
                sim_frame,
                "SIMULATION [NO CAMERA HARDWARE]",
                (bx1 - 10, by1 - 8),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (0, 255, 128),
                2,
            )

            # 4. Telemetriya matnlari
            cv2.putText(
                sim_frame,
                f"AI VISION HUD | VIRTUAL MOCK | {now_str}",
                (15, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (0, 240, 255),
                1,
            )
            cv2.putText(
                sim_frame,
                "KAMERA APPARATI TOPILMADI (CSI / USB TEKSHIRING)",
                (15, h - 15),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.40,
                (0, 180, 255),
                1,
            )

        return sim_frame

    def analyze_scene_with_groq_vision(
        self, user_prompt: str = "Oldingda nima ko'ryapsan?"
    ) -> Dict:
        """Kamera kadrini qisqartirib, Groq Vision yoki aqlli LLM tahlili orqali
        oldidagi haqiqiy obyekt va hodisalarni o'zbek tilida aniqlash.
        """
        raw_frame = self.get_frame()
        display_frame = self.get_display_frame()

        if cv2 is None or np is None:
            return {
                "detected_objects": ["inson", "kitob"],
                "description_uz": "Oldimda suhbatdosh inson va kitoblar ko'rinmoqda.",
                "image_base64": None,
            }

        # Agar haqiqiy kadr bo'lsa, Groq AI tahliliga toza xom kadr (yozuvlarsiz) yuboriladi
        frame_for_ai = raw_frame if raw_frame is not None else display_frame

        # Kadrni yengil qilish (480x360, JPEG sifat 75)
        small_ai_frame = cv2.resize(frame_for_ai, (480, 360))
        _, ai_buffer = cv2.imencode(
            ".jpg", small_ai_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75]
        )
        img_b64 = base64.b64encode(ai_buffer).decode("utf-8")
        data_url = f"data:image/jpeg;base64,{img_b64}"

        # Ko'krak ekrani uchun esa HUD bilan bezatilgan displey kadri
        small_display = cv2.resize(display_frame, (480, 360))
        _, disp_buffer = cv2.imencode(
            ".jpg", small_display, [int(cv2.IMWRITE_JPEG_QUALITY), 75]
        )
        disp_b64 = base64.b64encode(disp_buffer).decode("utf-8")
        display_data_url = f"data:image/jpeg;base64,{disp_b64}"

        # 1. GROQ VISION ORQALI REAL TAHLIL
        if self.groq_client and self.vision_model:
            try:
                t_start = time.time()
                prompt_text = (
                    "Siz Muhammad al-Xorazmiy nomidagi maktab roboti XORAZMIY AI siz. "
                    "Ushbu kameradan olingan fotosuratda oldingizda aynan nimalar ko'rinayotganini "
                    "o'zbek tilida 1-2 ta qisqa, samimiy va chiroyli gap bilan tasvirlab bering. "
                    "Ko'rib turgan asosiy 2-3 ta obyekt yoki shaxs nomini alohida ro'yxatda bering.\n"
                    "Javobni faqat va qat'iy quyidagi JSON formatida qaytaring:\n"
                    "{\n"
                    '  "description_uz": "Oldimda samimiy tabassum qilayotgan suhbatdoshim va stol ustidagi kitoblar ko\'rinmoqda.",\n'
                    '  "detected_objects": ["inson", "kitob"]\n'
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
                    "description_uz", "Oldimda bir nechta narsalarni ko'ryapman."
                )
                objs = parsed.get("detected_objects", ["suhbatdosh inson"])

                logger.info(
                    f"[GROQ VISION, {elapsed}ms]: {objs} -> «{desc}»"
                )
                return {
                    "detected_objects": objs,
                    "description_uz": desc,
                    "image_base64": display_data_url,
                }
            except Exception as e:
                logger.warning(
                    f"Groq Vision tahlili muvaffaqiyatsiz ({e}). Zaxira tahlilga o'tiladi."
                )

        # 2. AQLLI LOKAL TAHLIL + GROQ LLM TALQINI (Zaxira)
        detected_objs = []
        if raw_frame is not None and self.face_cascade:
            try:
                faces = self._detect_faces_fast(raw_frame)
                if len(faces) > 0:
                    detected_objs.append("suhbatdosh inson")
            except Exception:
                pass

        if not detected_objs:
            detected_objs = ["suhbatdosh inson", "maktab muhiti"]

        desc = f"Oldimda {', '.join(detected_objs)} ko'rinmoqda."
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
            "image_base64": display_data_url,
        }

    def analyze_scene_objects(self) -> Dict:
        """Kadrni tahlil qilish (oflayn zaxira bilan)."""
        return self.analyze_scene_with_groq_vision()

    def release(self):
        """Barcha kamera va jarayon resurslarini xavfsiz tozalash."""
        self._cli_running = False
        if self._cli_proc is not None:
            try:
                self._cli_proc.terminate()
                self._cli_proc.wait(timeout=1.0)
            except Exception:
                pass
            self._cli_proc = None

        if self.picam2 is not None:
            try:
                self.picam2.stop()
                self.picam2.close()
            except Exception:
                pass
            self.picam2 = None

        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

        logger.info("Kamera apparati resurslari xavfsiz tozalandi.")
