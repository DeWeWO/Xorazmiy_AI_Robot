from collections import deque
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from core.config import settings

logger = logging.getLogger("DialogRouter")


class DialogRouter:
    """Robot Miyasi (Router).

    Senior-Level Xususiyatlar:
    1. Kontekstli Xotira (Sliding Conversational Context): Oxirgi muloqot
       bosqichlarini eslab qoladi ("U qachon yashagan?", "Yana qanday fanlar bor?").
    2. Moslashuvchan Token-Set Intent Matching: Qo'shimchalar, kirish so'zlari
       ("ayt-chi", "menga", "iltimos") ga qaramay, rasmiy ssenariylarni 0ms da taniydi.
    3. Groq LLM (Qwen / Llama 3.3) orqali 400-600ms tezkor javob va bosh harakati.
    4. Gemini AI va Mahalliy zaxira kafolati.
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

        # Oxirgi 6 ta xabar (3 ta to'liq savol-javob zanjiri)
        self.history: deque = deque(maxlen=6)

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
                    f"Groq LLM ({settings.GROQ_LLM_MODEL}) muvaffaqiyatli initsializatsiya qilindi."
                )
            except Exception as e:
                logger.warning(f"Groq LLM yuklashda xato: {e}")
                self.groq_client = None

        # 2. Gemini Fallback Client
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        if gemini_api_key:
            try:
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", category=FutureWarning)
                    import google.generativeai as genai

                    genai.configure(api_key=gemini_api_key)
                    self.gemini_model = genai.GenerativeModel("gemini-1.5-flash")
                logger.info("Google Gemini AI zaxira modeli ulandi.")
            except Exception as e:
                logger.warning(f"Gemini AI yuklashda xato: {e}")
                self.gemini_model = None

    def reset_conversation(self):
        """Muloqot kontekstini tozalash (yangi muloqot boshlanganda)."""
        self.history.clear()

    def _add_to_history(
        self,
        user_query: str,
        resp_text: str,
        eye: str = "happy",
        head: str = "nod",
    ):
        """Suhbat tarixiga foydalanuvchi va robot xabarini JSON sxemasi bilan mos holda saqlash."""
        self.history.append({"role": "user", "content": user_query})
        self.history.append(
            {
                "role": "assistant",
                "content": json.dumps(
                    {"response_text": resp_text, "eye": eye, "head": head},
                    ensure_ascii=False,
                ),
            }
        )

    def _query_groq_llm(self, query: str) -> Optional[Dict[str, Any]]:
        """Groq LLM orqali kontekstli, tezkor va strukturalangan JSON javob olish."""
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
            "Sizning jismoniy harakatingiz faqat 2 ta bo'yin servosi orqali boshni qimirlatishdan iborat (nod, tilt_curious, shake, home).\n"
            "Javobni quyidagi JSON formatida qat'iy qaytaring:\n"
            "{\n"
            '  "response_text": "O\'zbekcha matn",\n'
            '  "eye": "happy" yoki "think" yoki "wakeup" yoki "idle",\n'
            '  "head": "nod" yoki "tilt_curious" yoki "shake" yoki "home"\n'
            "}"
        )

        candidate_models = [settings.GROQ_LLM_MODEL, "openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
        seen = set()
        models_to_try = [m for m in candidate_models if not (m in seen or seen.add(m))]

        # Muloqot kontekstini tuzish
        messages = [{"role": "system", "content": system_instruction}]
        for turn in self.history:
            messages.append(turn)
        messages.append({"role": "user", "content": query})

        for model_name in models_to_try:
            try:
                chat_completion = self.groq_client.chat.completions.create(
                    messages=messages,
                    model=model_name,
                    temperature=0.4,
                    max_tokens=180,
                    response_format={"type": "json_object"},
                )
                raw_content = chat_completion.choices[0].message.content
                parsed = json.loads(raw_content)

                resp_text = parsed.get("response_text", "Savolingiz uchun tashakkur!")
                head_act = parsed.get("head", "nod")
                eye_emotion = parsed.get("eye", "happy")

                # Kontekst tarixini yangilash
                self._add_to_history(query, resp_text, eye=eye_emotion, head=head_act)

                return {
                    "category": f"groq_llm ({model_name})",
                    "response_text": resp_text,
                    "eye": eye_emotion,
                    "head": head_act,
                    "gesture": head_act,
                    "screen_mode": "speaking",
                    "extra_data": {},
                }
            except Exception as e:
                logger.warning(f"Groq modeli ({model_name}) xatosi: {e}. Keyingi model sinab ko'riladi.")
                continue

        logger.error("Barcha Groq modellari bo'yicha so'rovlar muvaffaqiyatsiz tugadi.")
        return None

    def is_vision_query(self, query: str) -> bool:
        """Berilgan savol kamera yoki ko'rish tahliliga tegishli ekanligini aniqlash."""
        q = str(query).lower().strip()
        vision_patterns = self.dialogs_data.get("intent_categories", {}).get("vision_queries", [])
        return (
            any(p in q for p in vision_patterns)
            or "oldingda" in q
            or "nima ko'r" in q
            or "nima kor" in q
            or "bu nima" in q
            or "qo'limda" in q
            or "qolimda" in q
            or "ko'ryapsanmi" in q
            or "koryapsanmi" in q
            or "kamera" in q
            or "qara" in q
        )

    def route(self, user_query: str) -> Dict[str, Any]:
        """Savolni tezkor ssenariylar, datchiklar, kamera yoki AI miyasiga yo'naltiradi."""
        query = user_query.lower().strip()
        logger.info(f"[ROUTER] Savol qabul qilindi: «{query}»")

        # 1-YO'L: Qat'iy rasmiy ssenariylar (Fuzzy + Pattern Matching)
        for scenario in self.dialogs_data.get("fixed_scenarios", []):
            patterns = scenario.get("patterns", [])

            # A) Substring tekshiruvi
            matched = any(p in query for p in patterns)

            # B) Kalit so'zlar to'plami (Keyword set) tekshiruvi
            if not matched:
                words = set(re.findall(r"\w+", query))
                if scenario["id"] == "creator" and (("kim" in words and ("yasagan" in words or "yaratgan" in words or "yasadi" in words)) or "muallifing" in words):
                    matched = True
                elif scenario["id"] == "identity_name" and ("isming" in words or "kimsan" in words or ("o'zingni" in words and "tanishtir" in words)):
                    matched = True
                elif scenario["id"] == "origin_place" and ("qayerda" in words or "qayerliksan" in words or "maktab" in words):
                    matched = True

            if matched:
                logger.info(f"[ROUTER] Taqdimot ssenariysi tanlandi: {scenario['id']}")
                head_act = scenario["actions"].get("head", "nod")
                resp_text = scenario["response_text"]

                eye_act = scenario["actions"].get("eye", "happy")
                self._add_to_history(query, resp_text, eye=eye_act, head=head_act)

                return {
                    "category": "scenario",
                    "response_text": resp_text,
                    "eye": eye_act,
                    "head": head_act,
                    "gesture": head_act,
                    "screen_mode": scenario["actions"].get("screen_mode", "speaking"),
                    "extra_data": {},
                }

        # 2-YO'L: Datchiklar (Harorat / Namlik)
        sensor_patterns = self.dialogs_data.get("intent_categories", {}).get("sensor_queries", [])
        if any(p in query for p in sensor_patterns) or "harorat" in query or "namlik" in query or "gradus" in query:
            temp_data = (
                self.sensor_manager.read_data()
                if self.sensor_manager
                else {"temperature": 23.5, "humidity": 45.0}
            )
            resp = f"Hozir xona harorati {temp_data['temperature']} daraja, havo namligi esa {temp_data['humidity']} foizni tashkil qilmoqda."
            self._add_to_history(query, resp, eye="wakeup", head="nod")
            return {
                "category": "sensor",
                "response_text": resp,
                "eye": "wakeup",
                "head": "nod",
                "gesture": "nod",
                "screen_mode": "weather_detail",
                "extra_data": temp_data,
            }

        # 3-YO'L: Kamera va Vizual Ko'rish (Groq Vision)
        if self.is_vision_query(query):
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
            resp_text = vis_data.get("description_uz", "Oldimda suhbatdosh inson ko'rinmoqda.")
            self._add_to_history(query, resp_text, eye="wakeup", head="nod")
            return {
                "category": "vision",
                "response_text": resp_text,
                "eye": "wakeup",
                "head": "nod",
                "gesture": "nod",
                "screen_mode": "vision_result",
                "extra_data": vis_data,
            }

        # 4-YO'L: Groq LLM (Kontekstli fikrlash)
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
                self._add_to_history(query, resp_text, eye="think", head="nod")
                return {
                    "category": "ai_general",
                    "response_text": resp_text,
                    "eye": "think",
                    "head": "nod",
                    "gesture": "nod",
                    "screen_mode": "speaking",
                    "extra_data": {},
                }
            except Exception as e:
                logger.error(f"Gemini API xatoligi: {e}")

        # Barcha AI offline bo'lsa mahalliy zaxira javob
        default_resp = "Qiziqarli savol! Men Muhammad al-Xorazmiy maktabida zamonaviy fanlarni va dasturlashni o'rganishda davom etmoqdaman."
        return {
            "category": "default",
            "response_text": default_resp,
            "eye": "happy",
            "head": "tilt_curious",
            "gesture": "tilt_curious",
            "screen_mode": "speaking",
            "extra_data": {},
        }
