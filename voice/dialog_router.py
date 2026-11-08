import json
import logging
import os
import re
from typing import Any, Dict, Optional

from core.config import settings

logger = logging.getLogger("DialogRouter")


class DialogRouter:
    """Robot Miyasi (Router).

    Foydalanuvchi aytgan gapni tahlil qilib, 4 xil yo'nalishdan biriga yo'naltiradi:
    1. Maktab va rasmiy ssenariylar (PDF bo'yicha qat'iy javob va harakatlar)
    2. Datchiklar (Harorat / Namlik)
    3. Kamera (Oldidagi obyektlar / Yuzlar - Groq Vision orqali)
    4. Umumiy bilim (Groq Llama 3.3 70B -> Gemini -> Lokal zaxira)
    """

    def __init__(
        self,
        dialogs_path: str = "config/dialogs.json",
        sensor_manager=None,
        camera_tracker=None,
    ):
        self.sensor_manager = sensor_manager
        self.camera_tracker = camera_tracker
        self.dialogs_data: Dict[str, Any] = {}
        self.groq_client = None
        self.gemini_model = None

        self._load_dialogs(dialogs_path)
        self._init_ai_models()

    def _load_dialogs(self, path: str):
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.dialogs_data = json.load(f)
        except Exception as e:
            logger.error(f"Dialoglar faylini yuklashda xato: {e}")
            self.dialogs_data = {"fixed_scenarios": [], "intent_categories": {}}

    def _init_ai_models(self):
        # 1. Groq Client
        groq_api_key = os.getenv("GROQ_API_KEY")
        if groq_api_key:
            try:
                from groq import Groq

                self.groq_client = Groq(api_key=groq_api_key)
                logger.info(
                    "Groq LLM (Llama 3.3 70B) muvaffaqiyatli initsializatsiya qilindi."
                )
            except Exception as e:
                logger.warning(f"Groq LLM yuklashda xato: {e}")
                self.groq_client = None

        # 2. Gemini Fallback Client
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        if gemini_api_key:
            try:
                import google.generativeai as genai

                genai.configure(api_key=gemini_api_key)
                self.gemini_model = genai.GenerativeModel("gemini-1.5-flash")
                logger.info("Google Gemini AI zaxira modeli ulandi.")
            except Exception as e:
                logger.warning(f"Gemini AI yuklashda xato: {e}")
                self.gemini_model = None

    def _query_groq_llm(self, query: str) -> Optional[Dict[str, Any]]:
        """Groq LLM orqali tezkor va strukturalangan JSON javob olish."""
        if not self.groq_client:
            return None

        system_instruction = (
            "Siz Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab (Urganch shahri) da yaratilgan "
            "'XORAZMIY AI ROBOT'siz. Sizni ushbu maktab o'quvchisi Alibek yaratgan (yasagan). "
            "Agar sizdan kim yasagani, muallifingiz yoki yaratuvchingiz haqida so'rashsa, doimo "
            "sizni Muhammad al-Xorazmiy nomidagi maktab o'quvchisi Alibek yasaganini g'urur bilan aytasiz. "
            "Hech qachon o'zingizni 'Ali ustoz' deb atamang yoki 'Ali ustoz yasagan' demang, sizni yaratgan inson — Alibek ismli o'quvchidir. "
            "Siz o'g'il bola / yosh yigit timsolidasiz. O'zbek tilida erkin, samimiy, odobli va ilm-fanga "
            "qiziqtiruvchi ruhda so'zlaysiz. Javoblaringiz maksimal 2-3 ta qisqa gap bo'lishi shart.\n"
            "Javobni quyidagi JSON formatida qat'iy qaytaring:\n"
            "{\n"
            '  "response_text": "O\'zbekcha matn",\n'
            '  "gesture": "explain" yoki "wave_hand" yoki "hand_to_chest" yoki "both_arms_open",\n'
            '  "eye": "happy" yoki "think" yoki "wakeup" yoki "idle",\n'
            '  "head": "nod" yoki "tilt_curious" yoki "bow_greeting"\n'
            "}"
        )

        candidate_models = [settings.GROQ_LLM_MODEL, "openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
        seen = set()
        models_to_try = [m for m in candidate_models if not (m in seen or seen.add(m))]

        for model_name in models_to_try:
            try:
                chat_completion = self.groq_client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": query},
                    ],
                    model=model_name,
                    temperature=0.6,
                    max_tokens=200,
                    response_format={"type": "json_object"},
                )
                raw_content = chat_completion.choices[0].message.content
                parsed = json.loads(raw_content)
                return {
                    "category": f"groq_llm ({model_name})",
                    "response_text": parsed.get(
                        "response_text", "Savolingiz uchun tashakkur!"
                    ),
                    "eye": parsed.get("eye", "happy"),
                    "gesture": parsed.get("gesture", "explain"),
                    "head": parsed.get("head", "nod"),
                    "screen_mode": "speaking",
                    "extra_data": {},
                }
            except Exception as e:
                logger.warning(f"Groq modeli ({model_name}) xatosi: {e}. Keyingi model sinab ko'riladi.")
                continue

        logger.error("Barcha Groq modellari bo'yicha so'rovlar muvaffaqiyatsiz tugadi.")
        return None

    def route(self, user_query: str) -> Dict[str, Any]:
        query = user_query.lower().strip()
        logger.info(f"[ROUTER] Savol qabul qilindi: «{query}»")

        # 1-YO'L: Qat'iy rasmiy ssenariylar (Taqdimot / Maktab javoblari)
        for scenario in self.dialogs_data.get("fixed_scenarios", []):
            for pattern in scenario.get("patterns", []):
                if pattern in query:
                    logger.info(
                        f"[ROUTER] Taqdimot ssenariysi tanlandi: {scenario['id']}"
                    )
                    return {
                        "category": "scenario",
                        "response_text": scenario["response_text"],
                        "eye": scenario["actions"].get("eye", "happy"),
                        "gesture": scenario["actions"].get(
                            "gesture", "hand_to_chest"
                        ),
                        "head": scenario["actions"].get("head", "nod"),
                        "screen_mode": scenario["actions"].get(
                            "screen_mode", "speaking"
                        ),
                        "extra_data": {},
                    }

        # 2-YO'L: Datchiklar (Harorat / Namlik)
        sensor_patterns = self.dialogs_data.get("intent_categories", {}).get(
            "sensor_queries", []
        )
        if (
            any(p in query for p in sensor_patterns)
            or "harorat" in query
            or "namlik" in query
        ):
            temp_data = (
                self.sensor_manager.read_data()
                if self.sensor_manager
                else {"temperature": 24.0, "humidity": 45.0}
            )
            resp = f"Hozir xona harorati {temp_data['temperature']} daraja, havo namligi esa {temp_data['humidity']} foizni tashkil qilmoqda."
            return {
                "category": "sensor",
                "response_text": resp,
                "eye": "wakeup",
                "gesture": "explain",
                "head": "nod",
                "screen_mode": "weather_detail",
                "extra_data": temp_data,
            }

        # 3-YO'L: Kamera va Vizual Ko'rish (Groq Vision orqali)
        vision_patterns = self.dialogs_data.get("intent_categories", {}).get(
            "vision_queries", []
        )
        if (
            any(p in query for p in vision_patterns)
            or "oldingda" in query
            or "nima ko'r" in query
            or "bu nima" in query
            or "qo'limda" in query
        ):
            vis_data = (
                self.camera_tracker.analyze_scene_with_groq_vision(query)
                if hasattr(self.camera_tracker, "analyze_scene_with_groq_vision")
                else (
                    self.camera_tracker.analyze_scene_objects()
                    if self.camera_tracker
                    else {
                        "description_uz": "Oldimda suhbatdosh insonni ko'rib turibman.",
                        "image_base64": None,
                    }
                )
            )
            return {
                "category": "vision",
                "response_text": vis_data["description_uz"],
                "eye": "wakeup",
                "gesture": "explain",
                "head": "nod",
                "screen_mode": "vision_result",
                "extra_data": vis_data,
            }

        # 4-YO'L: Groq Llama 3.3 70B orqali umumiy muloqot
        groq_result = self._query_groq_llm(query)
        if groq_result:
            return groq_result

        # 5-YO'L: Gemini LLM zaxirasi
        if self.gemini_model:
            try:
                system_prompt = self.dialogs_data.get(
                    "system_prompt",
                    "Siz Muhammad al-Xorazmiy maktabi roboti XORAZMIY AI siz.",
                )
                full_prompt = (
                    f"{system_prompt}\nFoydalanuvchi savoli: {query}\n"
                    "O'g'il bola timsolida o'zbek tilida 2-3 ta qisqa, tushunarli va muloyim gap bilan javob bering."
                )
                gemini_resp = self.gemini_model.generate_content(full_prompt)
                resp_text = gemini_resp.text.strip()
                return {
                    "category": "ai_general",
                    "response_text": resp_text,
                    "eye": "think",
                    "gesture": "explain",
                    "head": "nod",
                    "screen_mode": "speaking",
                    "extra_data": {},
                }
            except Exception as e:
                logger.error(f"Gemini API xatoligi: {e}")

        # Barcha AI offline bo'lsa mahalliy zaxira javob
        return {
            "category": "default",
            "response_text": "Qiziqarli savol! Men Muhammad al-Xorazmiy maktabida zamonaviy fanlarni va dasturlashni o'rganishda davom etmoqdaman.",
            "eye": "happy",
            "gesture": "explain",
            "head": "tilt_curious",
            "screen_mode": "speaking",
            "extra_data": {},
        }
