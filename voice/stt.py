import io
import logging
import time
from typing import Optional

from core.config import settings

logger = logging.getLogger("STT")


class SpeechToText:
    """O'zbek tilidagi nutqni matnga aylantirish moduli.

    Groq Whisper (whisper-large-v3-turbo) orqali in-memory buferda ultra-tez (150-250ms)
    ishlaydi. Agar internet yoki Groq kaliti bo'lmasa, zaxira STT ga o'tadi.
    """

    def __init__(
        self,
        language: Optional[str] = None,
        timeout: Optional[float] = None,
        model: Optional[str] = None,
    ):
        self.language = language or settings.STT_LANGUAGE
        self.timeout = timeout or settings.LISTEN_TIMEOUT_SECONDS
        self.model = model or settings.GROQ_STT_MODEL
        self.groq_client = None
        self._init_groq()

    def _init_groq(self):
        api_key = settings.GROQ_API_KEY
        if api_key:
            try:
                from groq import Groq

                self.groq_client = Groq(api_key=api_key)
                logger.info(
                    f"Groq Whisper STT muvaffaqiyatli ulandi (Model: {self.model}, Til: {self.language})."
                )
            except Exception as e:
                logger.warning(
                    f"Groq mijozini yuklashda xatolik: {e}. Zaxira STT ga o'tiladi."
                )
                self.groq_client = None
        else:
            logger.info(
                "GROQ_API_KEY .env da kiritilmagan. Zaxira STT (Google) dan foydalaniladi."
            )

    def record_and_transcribe(self) -> Optional[str]:
        """Mikrofon orqali inson nutqini yozib olib, o'zbekcha matnga aylantiradi.

        - Olingan audio diskka yozilmasdan to'g'ridan-to'g'ri RAM (in-memory) orqali
          Groq Whisper API ga yuboriladi (kechikish minimallashtirilgan).
        """
        logger.info(
            f"[STT TINGLAMOQDA...] Maksimal {self.timeout} soniya kutilyapti..."
        )

        try:
            import speech_recognition as sr

            r = sr.Recognizer()
            # Dinamik shovqin ostonasini sozlash (maktab va zallardagi shovqinga moslashadi)
            r.dynamic_energy_threshold = True
            r.energy_threshold = 300
            r.pause_threshold = 0.8  # Inson gapirib to'xtaganini tezroq sezish uchun

            with sr.Microphone() as source:
                # 0.3 soniya shovqinni o'lchash (tezkor start)
                r.adjust_for_ambient_noise(source, duration=0.3)
                audio = r.listen(
                    source, timeout=self.timeout, phrase_time_limit=self.timeout
                )

            logger.info(
                "[STT] Ovoz buferga olindi, Groq Whisper orqali matnga o'girilmoqda..."
            )
            t_start = time.time()

            # 1. GROQ WHISPER STT (In-Memory RAM WAV orqali Ultra-Tez)
            if self.groq_client:
                try:
                    wav_bytes = audio.get_wav_data()
                    # Fayl nomini ko'rsatish Groq SDK talabi hisoblanadi
                    transcription = (
                        self.groq_client.audio.transcriptions.create(
                            file=("audio.wav", wav_bytes),
                            model=self.model,
                            language=self.language,
                            response_format="json",
                            temperature=0.0,
                        )
                    )
                    elapsed = round((time.time() - t_start) * 1000, 1)
                    text = transcription.text.strip()
                    logger.info(
                        f"[STT MATN (Groq Whisper, {elapsed}ms)]: «{text}»"
                    )
                    return text.lower().strip()
                except Exception as e_groq:
                    logger.warning(
                        f"Groq Whisper xatosi ({e_groq}). Zaxiraga o'tilmoqda..."
                    )

            # 2. ZAXIRA (Google Speech Recognition)
            text = r.recognize_google(audio, language=f"{self.language}-UZ")
            logger.info(f"[STT MATN (Google Fallback)]: «{text}»")
            return text.lower().strip()

        except Exception as e:
            logger.debug(f"Ovoz aniqlanmadi yoki vaqt tugadi: {e}")
            return None
