"""XORAZMIY AI ROBOT - INTENT ROUTER (`services/intent_router.py`)

ARCHITECTURE.md Section 5 talablariga muvofiq buyruqlarni 4 yo'nalishga ajratuvchi:
1. VISION_QUERY (Kamera — "Oldingda nima bor?")
2. SENSOR_QUERY (ESP32 — Harorat, Namlik, Is gazi)
3. FIXED_DIALOG (Maktab va yaratuvchi haqida tayyor savollar)
4. GENERAL_CHAT (Boshqa har qanday savol)
"""

from __future__ import annotations

import logging
import re
from typing import Any, Callable, Dict, Optional

import config
from services.camera_service import CameraService
from services.esp32_bridge import ESP32Bridge
from services.llm_vision_service import LLMVisionService
from services.tts_service import TTSService

logger = logging.getLogger("IntentRouter")


class IntentRouter:
    """Foydalanuvchi buyruqlarini qat'iy 4 ta arxitekturaviy yo'nalishga

    yo'naltiruvchi boshqaruvchi.
    """

    def __init__(
        self,
        tts: Optional[TTSService] = None,
        camera: Optional[CameraService] = None,
        esp32: Optional[ESP32Bridge] = None,
        llm: Optional[LLMVisionService] = None,
        ui_callback: Optional[Callable[[str, str, Dict[str, Any]], None]] = None,
        eyes: Optional[Any] = None,
    ):
        self.tts = tts or TTSService()
        self.camera = camera or CameraService.get_instance()
        self.esp32 = esp32 or ESP32Bridge.get_instance()
        self.llm = llm or LLMVisionService()
        self.ui_callback = ui_callback
        self.eyes = eyes

    def set_eyes(self, eyes: Any):
        """ESP32-S3 ko'z kontrollerini bog'lash."""
        self.eyes = eyes

    def set_eye_emotion(self, emotion: str):
        """ESP32-S3 ko'z platasiga holat o'zgartirish buyrug'ini uzatish."""
        if self.eyes:
            try:
                self.eyes.set_emotion(emotion)
            except Exception as e:
                logger.debug(f"Ko'z holatini o'zgartirishda ogohlantirish: {e}")

    def set_eye_style(self, style: str) -> bool:
        """ESP32-S3 ko'z platasiga uslub o'zgartirish buyrug'ini uzatish (cyber, pixar, human)."""
        if self.eyes and hasattr(self.eyes, "set_style"):
            try:
                return self.eyes.set_style(style)
            except Exception as e:
                logger.debug(f"Ko'z uslubini o'zgartirishda ogohlantirish: {e}")
        return False

    def cycle_eye_style(self) -> str:
        """ESP32-S3 ko'z platasini navbatdagi uslubga o'tkazish."""
        if self.eyes and hasattr(self.eyes, "cycle_style"):
            try:
                return self.eyes.cycle_style()
            except Exception as e:
                logger.debug(f"Ko'z uslubini almashtirishda ogohlantirish: {e}")
        return "cyber"

    def set_ui_callback(self, cb: Callable[[str, str, Dict[str, Any]], None]):
        self.ui_callback = cb

    def _notify_ui(self, state: str, screen_mode: str, payload: Dict[str, Any]):
        if self.ui_callback:
            try:
                self.ui_callback(state, screen_mode, payload)
            except Exception as e:
                logger.debug(f"UI xabarnoma xatosi: {e}")

    def is_eye_style_query(self, query: str) -> bool:
        q = query.lower()
        has_eye = any(w in q for w in ["ko'z", "koz", "ko‘z", "ko`z", "eyes", "eye"])
        has_action = any(w in q for w in ["o'zgartir", "almashtir", "stil", "uslub", "kiber", "cyber", "multfilm", "pixar", "inson", "odam", "human", "qanaqa", "tur", "ko'rinish"])
        return has_eye and has_action

    def is_vision_query(self, query: str) -> bool:
        q = query.lower()
        vision_words = [
            "oldingda", "nimani ko'r", "nima ko'r", "nima bor", "qo'limda",
            "bu nima", "qara", "ko'rchi", "ro'para", "kamera", "ko'rsat", "surat"
        ]
        return any(w in q for w in vision_words)

    def is_sensor_query(self, query: str) -> bool:
        q = query.lower()
        sensor_words = [
            "harorat", "issiq", "sovuq", "daraja", "gradus", "namlik",
            "havo", "gaz", "is gazi", "tutun", "hid", "datchik", "xona"
        ]
        return any(w in q for w in sensor_words)

    def match_fixed_dialog(self, query: str) -> Optional[Dict[str, Any]]:
        q = query.lower()
        for key, sc in config.FIXED_SCENARIOS.items():
            if any(kw in q for kw in sc["keywords"]):
                return sc
        return None

    def route_and_execute(self, user_query: str) -> Dict[str, Any]:
        """Foydalanuvchi buyrug'ini 4 yo'nalish bo'yicha tahlil qilib, to'liq
        bajaradi va ESP32-S3 ko'z platasiga tegishli animatsiya buyruqlarini uzatadi.
        """
        q = user_query.strip()
        logger.info(f"🧭 [ROUTER] Buyruq qabul qilindi: «{q}»")

        # -------------------------------------------------------------
        # MAXSUS BUYRUQ: Ko'z uslubini o'zgartirish (Cyber / Pixar / Human)
        # -------------------------------------------------------------
        if self.is_eye_style_query(q):
            logger.info("👀 [ROUTER] Ko'z uslubini o'zgartirish buyrug'i tanlandi.")
            ql = q.lower()
            if any(w in ql for w in ["kiber", "cyber", "robot"]):
                self.set_eye_style("cyber")
                resp_text = "Ko'z uslubim zamonaviy kiber robot rejimiga o'tkazildi."
            elif any(w in ql for w in ["multfilm", "pixar", "multik", "katta"]):
                self.set_eye_style("pixar")
                resp_text = "Ko'z uslubim quvnoq multfilm rejimiga o'tkazildi."
            elif any(w in ql for w in ["inson", "odam", "human", "tabiiy", "organik"]):
                self.set_eye_style("human")
                resp_text = "Ko'z uslubim tabiiy inson ko'zi rejimiga o'tkazildi."
            else:
                new_style = self.cycle_eye_style()
                style_names = {"cyber": "kiber robot", "pixar": "multfilm", "human": "tabiiy inson"}
                resp_text = f"Ko'z uslubim {style_names.get(new_style, new_style)} ko'rinishiga o'zgartirildi."

            self._notify_ui(
                state="GAPIRMOQDA",
                screen_mode="speaking",
                payload={"text": resp_text},
            )
            self.set_eye_emotion("happy")
            self.esp32.execute_gesture("nod")
            self.tts.speak(resp_text, wait_complete=True)
            self.set_eye_emotion("idle")

            return {
                "category": "EYE_STYLE_QUERY",
                "response_text": resp_text,
            }

        # -------------------------------------------------------------
        # 1-YO'NALISH: VISION_QUERY (Kamera — "Oldingda nima bor?")
        # -------------------------------------------------------------
        if self.is_vision_query(q):
            logger.info("📸 [ROUTER] 1-YO'NALISH: VISION_QUERY tanlandi.")

            # 1. Ob'yektni qidirish va skanerlash rejimida ko'z yonga qaraydi
            self.set_eye_emotion("look_left")
            self._notify_ui(
                state="KAMERA SKANERLASH",
                screen_mode="vision_scanning",
                payload={"text": "Kamera ochilmoqda..."},
            )
            self.tts.speak_checking_cam(wait_complete=False)

            # 2. Kamera kadrini olish (Base64 JPEG)
            img_b64 = self.camera.capture_base64_jpeg(quality=75)

            # 3. Groq Vision API tahlili - O'ylash holatiga o'tish (orbital oltin kiber halqalar)
            self.set_eye_emotion("think")
            analysis = self.llm.analyze_image(img_b64, user_prompt=q)
            resp_text = analysis.get("description", "Oldimda suhbatdosh inson ko'rinmoqda.")
            detected_objs = analysis.get("detected_objects", ["inson"])

            # 4. Ko'krak ekraniga natijani chiqarish
            self._notify_ui(
                state="OBYEKTLAR ANIQLANDI",
                screen_mode="vision_result",
                payload={
                    "text": resp_text,
                    "image_base64": img_b64,
                    "detected_objects": detected_objs,
                },
            )

            # 5. Ovozli o'qib berish paytida quvnoq ko'zlar
            self.set_eye_emotion("happy")
            self.esp32.execute_gesture("nod")
            self.tts.speak(resp_text, wait_complete=True)
            self.set_eye_emotion("idle")

            return {
                "category": "VISION_QUERY",
                "response_text": resp_text,
                "detected_objects": detected_objs,
                "image_base64": img_b64,
            }

        # -------------------------------------------------------------
        # 2-YO'NALISH: SENSOR_QUERY (ESP32 — Harorat, Namlik, Is gazi)
        # -------------------------------------------------------------
        if self.is_sensor_query(q):
            logger.info("🌡️ [ROUTER] 2-YO'NALISH: SENSOR_QUERY tanlandi.")
            # Datchiklar tekshirilganda o'ylash / tahlil ko'rinishi
            self.set_eye_emotion("think")
            sensor_data = self.esp32.get_sensor_data()

            temp = sensor_data.get("temp", 24.0)
            hum = sensor_data.get("hum", 45.0)
            gas_detected = sensor_data.get("gas_detected", False)
            gas_ppm = sensor_data.get("gas_ppm", 45)
            press = sensor_data.get("pressure", 1013)

            # Aniq qaysi datchik so'ralganini aniqlash (Spotlight Focus)
            is_temp = any(w in q for w in ["harorat", "issiq", "sovuq", "daraja", "gradus"])
            is_hum = any(w in q for w in ["namlik", "rutubat"])
            is_gas = any(w in q for w in ["is gazi", "gaz", "tutun", "hid", "zaharli"])

            target_sensor = "all"
            if is_temp and not (is_hum or is_gas):
                target_sensor = "temperature"
                resp_text = f"Hozirgi xona harorati {temp} daraja Selsiy."
            elif is_hum and not (is_temp or is_gas):
                target_sensor = "humidity"
                resp_text = f"Xonadagi havo namligi {hum} foizni tashkil qilmoqda."
            elif is_gas and not (is_temp or is_hum):
                target_sensor = "gas"
                if gas_detected or gas_ppm > 80:
                    resp_text = f"Diqqat! Havoda zararli gaz yoki is gazi aniqlandi! Konsentratsiya {gas_ppm} ppm."
                else:
                    resp_text = f"Havoda is gazi yoki tutun yo'q, xona havosi toza va xavfsiz. Ko'rsatkich {gas_ppm} ppm."
            else:
                target_sensor = "all"
                if gas_detected:
                    resp_text = (
                        f"Diqqat! Xonada zararli gaz yoki is gazi aniqlandi! Konsentratsiya {gas_ppm} ppm. "
                        f"Hozir havo harorati {temp} daraja, namlik {hum} foiz."
                    )
                else:
                    resp_text = (
                        f"Hozir xona harorati {temp} daraja, namlik {hum} foiz. "
                        "Havoda is gazi yoki zararli gaz sezilmayapti, barchasi me'yorda."
                    )

            # Ko'krak ekraniga aynan so'ralgan datchikni katta qilib ko'rsatish
            self._notify_ui(
                state="DATCHIKLAR",
                screen_mode="weather_detail",
                payload={
                    "text": resp_text,
                    "target_sensor": target_sensor,
                    "temperature": temp,
                    "humidity": hum,
                    "gas_ppm": gas_ppm,
                    "gas_detected": gas_detected,
                    "pressure": press,
                    "auto_revert_sec": 7,
                },
            )

            # Agar xavfli gaz bo'lsa xavotirli / o'ylash, aks holda quvnoq ko'rinish
            if gas_detected or gas_ppm > 80:
                self.set_eye_emotion("think")
            else:
                self.set_eye_emotion("happy")

            self.esp32.execute_gesture("nod")
            self.tts.speak(resp_text, wait_complete=True)
            self.set_eye_emotion("idle")

            return {
                "category": "SENSOR_QUERY",
                "response_text": resp_text,
                "sensor_data": sensor_data,
                "target_sensor": target_sensor,
            }

        # -------------------------------------------------------------
        # 3-YO'NALISH: FIXED_DIALOG (Maktab va Yaratuvchi haqida)
        # -------------------------------------------------------------
        fixed = self.match_fixed_dialog(q)
        if fixed:
            logger.info(f"⭐ [ROUTER] 3-YO'NALISH: FIXED_DIALOG tanlandi ({fixed['audio_file']}).")
            resp_text = fixed["response_text"]
            audio_file = fixed["audio_file"]

            self._notify_ui(
                state="GAPIRMOQDA",
                screen_mode="speaking",
                payload={"text": resp_text},
            )

            # Quvnoq, samimiy kulgi ko'zlari bilan gapirish
            self.set_eye_emotion("happy")

            # Harakat
            self.esp32.execute_gesture(fixed.get("head", "nod"))

            # Keshdan tezkor ijro (0.01s)
            if not self.tts.play_cached(audio_file, wait_complete=True):
                self.tts.speak(resp_text, wait_complete=True)

            self.set_eye_emotion("idle")

            return {
                "category": "FIXED_DIALOG",
                "response_text": resp_text,
                "audio_file": audio_file,
            }

        # -------------------------------------------------------------
        # 4-YO'NALISH: GENERAL_CHAT (Groq Llama-3.3-70B)
        # -------------------------------------------------------------
        logger.info("💬 [ROUTER] 4-YO'NALISH: GENERAL_CHAT tanlandi.")
        self._notify_ui(
            state="O'YLAMOQDA",
            screen_mode="thinking",
            payload={"text": "Savolingiz haqida o'ylamoqdaman..."},
        )

        # Groq Llama o'ylayotganda oltin-sariq aylanuvchi orbital HUD kiber ko'zlar
        self.set_eye_emotion("think")
        resp_text = self.llm.ask_general_chat(q)

        self._notify_ui(
            state="GAPIRMOQDA",
            screen_mode="speaking",
            payload={"text": resp_text},
        )

        # Speaker orqali javob berayotganda quvnoq ko'zlar
        self.set_eye_emotion("happy")
        self.esp32.execute_gesture("nod")
        self.tts.speak(resp_text, wait_complete=True)
        self.set_eye_emotion("idle")

        return {
            "category": "GENERAL_CHAT",
            "response_text": resp_text,
        }

