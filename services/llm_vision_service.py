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
import re
import time
from typing import Any, Dict, List, Optional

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
        """Umumiy savollarga Groq orqali 1-2 gapda aniq javob olish."""
        if not self.groq_client:
            return "Men Muhammad al-Xorazmiy maktabida zamonaviy fanlar va robototexnikani o'rganmoqdaman."

        # Model nomzodlari ketma-ketligi (birinchi ishlaydigan model darhol javob beradi)
        candidates = []
        for m in [self.text_model, "qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]:
            if m and m not in candidates:
                candidates.append(m)

        for model_name in candidates:
            try:
                t0 = time.time()
                completion = self.groq_client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": user_query},
                    ],
                    model=model_name,
                    temperature=0.3,
                    max_tokens=100,
                )
                raw = completion.choices[0].message.content or ""
                clean = raw.replace("*", "").replace("#", "").replace("`", "").strip()
                if clean:
                    elapsed_ms = round((time.time() - t0) * 1000, 1)
                    logger.info(f"🤖 [LLM CHAT {elapsed_ms}ms ({model_name})]: «{clean}»")
                    return clean
            except Exception as e:
                logger.warning(f"Groq LLM ({model_name}) xatosi: {e}. Keyingi model tekshiriladi.")
                continue

        logger.error("Barcha Groq LLM modellari javob bera olmadi.")
        return "Qiziqarli savol! Men al-Xorazmiy maktabi roboti sifatida bu haqda mamnuniyat bilan aytib beraman."

    def analyze_image(self, base64_data_url: str, user_prompt: str = "Oldingda nima ko'ryapsan?") -> Dict[str, Any]:
        """Kamera kadrini Groq Vision orqali tahlil qilish.
        Qaytaradi: {"description": "...", "detected_objects": [...]}
        """
        default_res = {
            "description": "Oldimda suhbatdosh inson va atrofdagi buyumlar ko'rinmoqda.",
            "detected_objects": ["inson", "xona"],
        }

        if not self.groq_client or not base64_data_url:
            return default_res

        prompt_text = (
            "Sen Muhammad al-Xorazmiy maktabining Xorazmiy AI robotisan. "
            "Kamerang orqali ko'rayotgan ushbu fotosuratda aynan nimalar borligini faqat o'zbek tilida, "
            "samimiy, aniq va qisqa (1-2 gapda, maksimal 25 so'z) aytib ber. "
            "Hech qanday markdown belgilari ishlatma. Asosiy 2-3 ta ko'ringan buyum yoki shaxs nomini JSON da qaytar:\n"
            "{\n"
            '  "description": "Oldimda ... ko\'rinmoqda.",\n'
            '  "detected_objects": ["obyekt1", "obyekt2"]\n'
            "}"
        )

        candidates = []
        for m in [self.vision_model, "qwen/qwen3.8-27b", self.vision_fallback]:
            if m and m not in candidates:
                candidates.append(m)

        for v_model in candidates:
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
                res_content = response.choices[0].message.content or ""

                desc = None
                objs = []

                # 1. JSON parse
                try:
                    parsed = json.loads(res_content)
                    desc = parsed.get("description") or parsed.get("text") or parsed.get("tavsif")
                    objs = parsed.get("detected_objects", [])
                except Exception:
                    pass

                # 2. Regex fallback if JSON contains markdown or extra wrapper
                if not desc:
                    match = re.search(r"\{.*\}", res_content, re.DOTALL)
                    if match:
                        try:
                            parsed = json.loads(match.group(0))
                            desc = parsed.get("description") or parsed.get("text")
                            objs = parsed.get("detected_objects", [])
                        except Exception:
                            pass

                # 3. Plain text fallback if model replied in prose
                if not desc and res_content.strip():
                    desc = res_content.strip()

                if desc:
                    desc = desc.replace("*", "").replace("#", "").replace("`", "").strip()
                    if not objs:
                        objs = ["atrof-muhit"]
                    logger.info(f"👁️ [GROQ VISION {elapsed_ms}ms ({v_model})]: {objs} -> «{desc}»")
                    return {"description": desc, "detected_objects": objs}

            except Exception as e:
                logger.warning(f"Groq Vision ({v_model}) xatoligi: {e}. Keyingi model sinab ko'riladi.")
                continue

        logger.error("Barcha Groq Vision modellari muvaffaqiyatsiz yakunlandi.")
        return default_res

