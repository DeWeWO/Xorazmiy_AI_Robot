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
        """Kamera kadrini qisqartirib, Groq Llama 3.2 Vision modeliga yuborish.

        Kechikishni kamaytirish uchun kadr 480x360 o'lchamga keltiriladi va JPEG
        (sifat 75%) siqiladi.
        """
        frame = self.get_frame()

        # Agar kamera ulanmagan bo'lsa (simulyatsiya)
        if frame is None:
            return {
                "detected_objects": ["inson", "kitob"],
                "description_uz": "Oldimda suhbatdosh inson va ilm kitoblari ko'rinmoqda.",
                "image_base64": None,
            }

        # Kechikishni minimallashtirish uchun kadrni siqish
        h, w = frame.shape[:2]
        small_frame = cv2.resize(frame, (480, 360))
        _, buffer = cv2.imencode(
            ".jpg", small_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75]
        )
        img_b64 = base64.b64encode(buffer).decode("utf-8")
        data_url = f"data:image/jpeg;base64,{img_b64}"

        # 1. GROQ VISION ORQALI TAHLIL QILISH
        if self.groq_client:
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
                objs = parsed.get("detected_objects", ["buyumlar"])

                logger.info(
                    f"[GROQ VISION, {elapsed}ms]: {objs} -> «{desc}»"
                )
                return {
                    "detected_objects": objs,
                    "description_uz": desc,
                    "image_base64": data_url,
                }
            except Exception as e:
                logger.error(
                    f"Groq Vision tahlilida xatolik ({e}). Mahalliy tahlilga o'tiladi."
                )

        # 2. MAHALLIY ZAXIRA (OpenCV Face Detection)
        return self.analyze_scene_objects()

    def analyze_scene_objects(self) -> Dict:
        """Kadrni mahalliy OpenCV orqali tahlil qilish (oflayn zaxira)."""
        frame = self.get_frame()
        if frame is None:
            return {
                "detected_objects": ["inson"],
                "description_uz": "Oldimda suhbatdosh insonni ko'rib turibman.",
                "image_base64": None,
            }

        detected = []
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = (
            self.face_cascade.detectMultiScale(gray, 1.2, 5)
            if self.face_cascade
            else []
        )

        if len(faces) > 0:
            detected.append("inson")
            for x, y, w, h in faces:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(
                    frame,
                    "Inson",
                    (x, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2,
                )

        _, buffer = cv2.imencode(".jpg", frame)
        img_b64 = base64.b64encode(buffer).decode("utf-8")

        if not detected:
            detected = ["maktab buyumlari"]

        return {
            "detected_objects": detected,
            "description_uz": f"Kameram orqali men {', '.join(detected)}ni ko'rib turibman.",
            "image_base64": f"data:image/jpeg;base64,{img_b64}",
        }

    def release(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None
