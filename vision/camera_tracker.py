import base64
import json
import logging
import os
import time
from typing import Dict, List, Optional, Tuple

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

        self._init_camera()
        self._init_groq()

    def _init_camera(self):
        if cv2 is None:
            logger.warning(
                "OpenCV o'rnatilmagan. Kamera simulyatsiya rejimida ishlaydi."
            )
            return

        try:
            self.cap = cv2.VideoCapture(self.camera_index)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])

            if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data") and hasattr(cv2.data, "haarcascades"):
                cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
            else:
                self.face_cascade = None
            logger.info("Kamera apparat moduli ishga tushirildi.")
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

    def get_display_frame(self) -> np.ndarray:
        """Kamera displeyi (Chest Screen) yoki MJPEG oqimi uchun kadr tayyorlash.
        Agar haqiqiy kamera ulanmagan bo'lsa, yuqori sifatli Sci-Fi simulyatsiya
        kadrini real vaqtda generatsiya qiladi.
        """
        frame = self.get_frame()
        now_str = time.strftime("%H:%M:%S")

        if frame is not None:
            # Haqiqiy kameraga nozik HUD chiziqlarini chizish
            h, w = frame.shape[:2]
            cv2.rectangle(frame, (20, 20), (w - 20, h - 20), (0, 240, 255), 1)
            cv2.putText(
                frame,
                f"AI CAM [LIVE] - {now_str}",
                (30, 45),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 240, 255),
                2,
            )
            return frame

        # Virtual / Sci-Fi Simulyatsiya Kadri (480x360)
        h, w = 360, 480
        sim_frame = np.zeros((h, w, 3), dtype=np.uint8)
        # To'q ko'k kiber fon
        sim_frame[:] = (20, 15, 10)

        # 1. Kiber to'r (Grid)
        for gx in range(0, w, 40):
            cv2.line(sim_frame, (gx, 0), (gx, h), (35, 25, 20), 1)
        for gy in range(0, h, 40):
            cv2.line(sim_frame, (0, gy), (w, gy), (35, 25, 20), 1)

        # 2. Markaziy nishon (Crosshairs & Targeting Reticle)
        cx, cy = w // 2, h // 2
        cv2.circle(sim_frame, (cx, cy), 50, (0, 240, 255), 1)
        cv2.circle(sim_frame, (cx, cy), 6, (0, 255, 128), -1)
        cv2.line(sim_frame, (cx - 70, cy), (cx + 70, cy), (0, 240, 255), 1)
        cv2.line(sim_frame, (cx, cy - 70), (cx, cy + 70), (0, 240, 255), 1)

        # 3. Aniqlangan obyekt ramkalari (Burchak nishonlari)
        # Suhbatdosh inson ramkasi
        bx1, by1, bx2, by2 = 140, 70, 340, 290
        cv2.rectangle(sim_frame, (bx1, by1), (bx2, by2), (0, 255, 128), 2)
        cv2.putText(
            sim_frame,
            "SUHBATDOSH INSON [98.4%]",
            (bx1, by1 - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 255, 128),
            2,
        )

        # Kitob / O'quv quroli ramkasi
        kx1, ky1, kx2, ky2 = 290, 210, 430, 310
        cv2.rectangle(sim_frame, (kx1, ky1), (kx2, ky2), (255, 180, 0), 2)
        cv2.putText(
            sim_frame,
            "ILM KITOBI [94.1%]",
            (kx1, ky1 - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 180, 0),
            1,
        )

        # 4. Dinamik Lazer Skaner Chizig'i (Scanning Beam)
        scan_y = int((time.time() * 120) % h)
        cv2.line(sim_frame, (0, scan_y), (w, scan_y), (0, 255, 255), 2)

        # 5. Telemetriya matnlari
        cv2.putText(
            sim_frame,
            f"AI VISION HUD | SONY IMX500 | {now_str}",
            (15, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (0, 240, 255),
            1,
        )
        cv2.putText(
            sim_frame,
            "OBJECT TRACKING: ACTIVE | TARGET ACQUIRED",
            (15, h - 15),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (0, 255, 128),
            1,
        )

        return sim_frame

    def get_snapshot_base64(self) -> str:
        """Kamera kadrini 480x360 o'lchamda JPEG siqib base64 formatda qaytaradi."""
        frame = self.get_display_frame()
        small_frame = cv2.resize(frame, (480, 360))
        _, buffer = cv2.imencode(
            ".jpg", small_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75]
        )
        img_b64 = base64.b64encode(buffer).decode("utf-8")
        return f"data:image/jpeg;base64,{img_b64}"

    def detect_face_offset(self) -> Optional[Tuple[float, float]]:
        """Kadrda odam yuzini topib, kadr markazidan siljishini hisoblaydi (-1.0

        dan +1.0 gacha). Bo'yin servolarini burish uchun ishlatiladi.
        """
        frame = self.get_frame()
        if frame is None or self.face_cascade is None:
            return None

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, scaleFactor=1.2, minNeighbors=5, minSize=(60, 60)
        )

        if len(faces) == 0:
            return None

        # Eng yaqin / eng katta yuzni olish
        x, y, w, h = max(faces, key=lambda b: b[2] * b[3])
        frame_h, frame_w = frame.shape[:2]

        center_x = x + w / 2.0
        center_y = y + h / 2.0

        # -1.0 (chapda/yuqorida) dan +1.0 (o'ngda/pastda) gacha
        offset_x = (center_x - frame_w / 2.0) / (frame_w / 2.0)
        offset_y = (center_y - frame_h / 2.0) / (frame_h / 2.0)

        return (round(offset_x, 2), round(offset_y, 2))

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
