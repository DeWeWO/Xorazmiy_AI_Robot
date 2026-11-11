"""XORAZMIY AI ROBOT - LLM & VISION SERVICE (`services/llm_vision_service.py`)

ARCHITECTURE.md Section 5.1 va 5.4 talablariga muvofiq:
- Groq Text LLM: Llama-3.3-70B-Versatile (1-2 gap, qisqa va aniq)
- Groq Vision API: meta-llama/llama-4-scout-17b-16e-instruct (yoki llama-3.2-11b-vision-preview)
  Prompt: "Rasmda nima ko'rayotganingni faqat o'zbek tilida, aniq va qisqa (1-2 gapda) aytib ber. Belgilar ishlatma."
- Markdown belgilaridan xoli toza o'zbekcha matn.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Dict, List, Optional

import config

logger = logging.getLogger("LLMVisionService")


class LLMVisionService:
    """Matnli fikrlash va rasmlarni tahlil qilish uchun Groq AI mijozi."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or config.GROQ_API_KEY
        self.text_model = config.GROQ_LLM_MODEL
        self.vision_model = config.GROQ_VISION_MODEL
        self.vision_fallback = config.GROQ_VISION_FALLBACK
        self.system_prompt = config.LLM_SYSTEM_PROMPT
        self.groq_client = None

        self._init_client()

    def _init_client(self):
        if not self.api_key:
            logger.warning("GROQ_API_KEY topilmadi. LLM offline rejimida ishlaydi.")
            return

        try:
            from groq import Groq

            self.groq_client = Groq(api_key=self.api_key)
            logger.info(
                f"✅ Groq LLM va Vision muvaffaqiyatli ulandi (Text: {self.text_model}, Vision: {self.vision_model})."
            )
        except Exception as e:
            logger.warning(f"Groq mijozi ulanishida xato: {e}")
            self.groq_client = None

    def ask_general_chat(self, user_query: str) -> str:
        """Umumiy savollarga Groq Llama-3.3-70B orqali 1-2 gapda aniq javob

        olish.
        """
        if not self.groq_client:
            return "Men Muhammad al-Xorazmiy maktabida zamonaviy fanlar va robototexnikani o'rganmoqdaman."

        try:
            t0 = time.time()
            completion = self.groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_query},
                ],
                model=self.text_model,
                temperature=0.3,
                max_tokens=90,
            )
            raw = completion.choices[0].message.content.strip()
            # Markdown belgilarini tozalash
            clean = raw.replace("*", "").replace("#", "").replace("`", "").strip()
            elapsed_ms = round((time.time() - t0) * 1000, 1)
            logger.info(f"🤖 [LLM CHAT {elapsed_ms}ms]: «{clean}»")
            return clean
        except Exception as e:
            logger.error(f"Groq LLM xatoligi: {e}")
            return "Qiziqarli savol! Men al-Xorazmiy maktabi roboti sifatida bu haqda mamnuniyat bilan aytib beraman."

    def analyze_image(self, base64_data_url: str, user_prompt: str = "Oldingda nima ko'ryapsan?") -> Dict[str, Any]:
        """Kamera kadrini Groq Vision orqali tahlil qilish.

        Qaytaradi: {"description": "...", "detected_objects": [...]}
        """
        default_res = {
            "description": "Oldimda samimiy suhbatdosh inson va kitoblarni ko'ryapman.",
            "detected_objects": ["inson", "kitob"],
        }

        if not self.groq_client or not base64_data_url:
            return default_res

        prompt_text = (
            "Rasmda nima ko'rayotganingni faqat o'zbek tilida, aniq va qisqa (1-2 gapda) aytib ber. "
            "Belgilar ishlatma. Asosiy 2-3 ta obyekt yoki shaxs nomini alohida ro'yxatda JSON formatda qaytar:\n"
            "{\n"
            '  "description": "Oldimda kitoblar va suhbatdoshim ko\'rinmoqda.",\n'
            '  "detected_objects": ["inson", "kitob"]\n'
            "}"
        )

        models_to_try = [self.vision_model, self.vision_fallback]
        for v_model in models_to_try:
            try:
                t0 = time.time()
                response = self.groq_client.chat.completions.create(
                    model=v_model,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt_text},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": base64_data_url},
                                },
                            ],
                        }
                    ],
                    response_format={"type": "json_object"},
                    max_tokens=150,
                    temperature=0.2,
                )
                elapsed_ms = round((time.time() - t0) * 1000, 1)
                res_content = response.choices[0].message.content
                parsed = json.loads(res_content)

                desc = parsed.get("description", default_res["description"])
                desc = desc.replace("*", "").replace("#", "").strip()
                objs = parsed.get("detected_objects", default_res["detected_objects"])

                logger.info(f"👁️ [GROQ VISION {elapsed_ms}ms ({v_model})]: {objs} -> «{desc}»")
                return {"description": desc, "detected_objects": objs}
            except Exception as e:
                logger.debug(f"Groq Vision ({v_model}) xatoligi: {e}")
                continue

        return default_res

