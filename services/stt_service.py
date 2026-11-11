"""XORAZMIY AI ROBOT - STT SERVICE (`services/stt_service.py`)

ARCHITECTURE.md Section 4.1 talablariga muvofiq:
- Groq Whisper Turbo (whisper-large-v3-turbo)
- In-Memory WAV BytesIO (0 ta disk I/O)
- O'zbekcha domen prompti
- Text-Level Echo Strip ("labbay", "eshitaman", "xorazmiy" prefikslarini tozalash)
"""

from __future__ import annotations

import io
import logging
import os
import time
from typing import Optional

import config
from services.bt_audio_engine import clean_text_echo

logger = logging.getLogger("STTService")


class STTService:
    """O'zbek tilidagi nutqni ultra-tezkor va aniq matnga aylantiruvchi servis."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or config.GROQ_API_KEY
        self.model = config.GROQ_STT_MODEL
        self.prompt = config.STT_PROMPT_UZBEK
        self.groq_client = None
        self._init_client()

    def _init_client(self):
        if not self.api_key:
            logger.warning("GROQ_API_KEY topilmadi. STT simulyatsiya rejimida ishlaydi.")
            return

        try:
            from groq import Groq

            self.groq_client = Groq(api_key=self.api_key)
            logger.info(f"✅ Groq Whisper STT muvaffaqiyatli ulandi (Model: {self.model}).")
        except Exception as e:
            logger.warning(f"Groq mijozi yuklashda xatolik: {e}")
            self.groq_client = None

    def transcribe(self, wav_bytes_io: io.BytesIO) -> str:
        """In-memory WAV buferini qabul qilib, o'zbekcha toza matn qaytaradi.

        1. Groq Whisper Turbo orqali transkripsiya qilinadi.
        2. Echo Strip: 'Labbay', 'eshitaman', 'xorazmiy' kabi kirish so'zlari
           olib tashlanadi va faqat sof buyruq qoldiriladi.
        """
        if not wav_bytes_io:
            return ""

        wav_bytes_io.seek(0)
        raw_bytes = wav_bytes_io.getvalue()
        if len(raw_bytes) < 3200:  # < 100ms
            logger.debug("Audio juda qisqa, bo'sh qaytariladi.")
            return ""

        if not self.groq_client:
            # Ofline / Mock rejim zaxirasi
            logger.info("[STT MOCK] API kalitsiz rejim: test buyrug'i qaytarilmoqda.")
            return "oldingda nima bor"

        try:
            t0 = time.time()
            wav_bytes_io.seek(0)
            wav_bytes_io.name = "cmd.wav"

            transcription = self.groq_client.audio.transcriptions.create(
                file=("cmd.wav", wav_bytes_io),
                model=self.model,
                language="uz",
                temperature=0.0,
                prompt=self.prompt,
            )

            raw_text = transcription.text.strip()
            elapsed_ms = round((time.time() - t0) * 1000, 1)

            # Matn darajasida o'z-ovozini filtrlash (Echo Strip)
            clean_text = clean_text_echo(raw_text)

            logger.info(
                f"🎙️ [STT {elapsed_ms}ms]: «{raw_text}» ➔ Tozalangan buyruq: «{clean_text}»"
            )
            return clean_text
        except Exception as e:
            logger.error(f"Groq Whisper transkripsiya xatosi: {e}")
            return ""

    def transcribe_raw(self, wav_bytes_io: io.BytesIO) -> str:
        """In-memory WAV buferini transkripsiya qilib, to'liq xom matnni (Echo strip'siz) qaytarish."""
        if not wav_bytes_io:
            return ""

        wav_bytes_io.seek(0)
        raw_bytes = wav_bytes_io.getvalue()
        if len(raw_bytes) < 3200:
            return ""

        if not self.groq_client:
            return ""

        try:
            wav_bytes_io.seek(0)
            wav_bytes_io.name = "audio.wav"
            transcription = self.groq_client.audio.transcriptions.create(
                file=("audio.wav", wav_bytes_io),
                model=self.model,
                language="uz",
                temperature=0.0,
                prompt=self.prompt,
            )
            return transcription.text.strip()
        except Exception as e:
            logger.debug(f"Transcribe raw xatosi: {e}")
            return ""

