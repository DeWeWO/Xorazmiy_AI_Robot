import asyncio
import logging
import os
import tempfile
import threading
import time
from typing import Optional

from core.config import settings

logger = logging.getLogger("TTS")


class TTSManager:
    """O'zbek tilida tabiiy ovoz bilan matnni o'qib berish moduli (Edge-TTS

    uz-UZ-SardorNeural orqali - Erkak/o'g'il bola ovozi).

    - Pygame-ce orqali 0-kechikishli to'g'ridan-to'g'ri ijro.
    - SSML 180ms lead-in buferi (birinchi so'z uzilib qolmasligi uchun).
    - Eski navbatlarni to'plamaslik (audio ketma-ket yig'ilib qolib, logni o'qiyotgandek
      taassurot qoldirishini oldini olish).
    """

    def __init__(self, voice: Optional[str] = None):
        self.voice = voice or settings.TTS_VOICE
        self.rate = settings.TTS_RATE
        self.pitch = settings.TTS_PITCH
        self.is_speaking = False
        self._stop_requested = False
        self._lock = threading.Lock()

        self._init_mixer()

    def _init_mixer(self):
        try:
            import pygame

            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=24000, size=-16, channels=2, buffer=1024
                )
            logger.info(f"TTS audio tizimi tayyor (Ovoz: {self.voice})")
        except Exception as e:
            logger.warning(f"Pygame audio initsializatsiyasida xatolik: {e}")

    def stop(self):
        """Hozir yangrayotgan har qanday audioni darhol to'xtatish."""
        self._stop_requested = True
        try:
            import pygame

            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
        except Exception:
            pass
        self.is_speaking = False

    def _build_ssml(self, text: str) -> str:
        """Matn boshidagi so'zlar yutilib ketmasligi uchun 180ms SSML xavfsizlik

        buferi.
        """
        clean_text = (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&apos;")
        )

        ssml = (
            f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' "
            f"xmlns:mstts='https://www.w3.org/2001/mstts' xml:lang='uz-UZ'>"
            f"<voice name='{self.voice}'>"
            f"<prosody rate='{self.rate}' pitch='{self.pitch}'>"
            f"<break time='180ms'/>"
            f"{clean_text}"
            f"<break time='100ms'/>"
            f"</prosody>"
            f"</voice>"
            f"</speak>"
        )
        return ssml

    async def _generate_audio_file(self, text: str, output_file: str):
        """Edge-TTS orqali SSML formatida MP3 yaratish."""
        import edge_tts

        ssml_content = self._build_ssml(text)
        communicate = edge_tts.Communicate(text=ssml_content, voice=self.voice)
        await communicate.save(output_file)

    def speak(self, text: str, wait_complete: bool = True):
        """Matnni karnaydan jarangdor erkak ovozida o'qib berish.

        Agar eski audio yangrayotgan bo'lsa, uni darhol to'xtatadi.
        """
        if not text or not text.strip():
            return

        clean_text = text.strip()

        # Eski ijroni to'xtatish
        self.stop()
        self._stop_requested = False

        def _play():
            with self._lock:
                self.is_speaking = True
                temp_path = None
                try:
                    logger.info(
                        f"[TTS GAPIRMOQDA (Sardor)]: «{clean_text}»"
                    )

                    with tempfile.NamedTemporaryFile(
                        suffix=".mp3", delete=False
                    ) as tmp:
                        temp_path = tmp.name

                    # 1. Edge-TTS orqali audio generatsiya
                    asyncio.run(
                        self._generate_audio_file(clean_text, temp_path)
                    )

                    if self._stop_requested:
                        return

                    # 2. Pygame orqali to'g'ridan-to'g'ri ijro (0 ms kechikish)
                    try:
                        import pygame

                        if not pygame.mixer.get_init():
                            pygame.mixer.init(
                                frequency=24000,
                                size=-16,
                                channels=2,
                                buffer=1024,
                            )

                        pygame.mixer.music.load(temp_path)
                        pygame.mixer.music.play()

                        while (
                            pygame.mixer.music.get_busy()
                            and not self._stop_requested
                        ):
                            pygame.time.Clock().tick(25)

                        pygame.mixer.music.unload()

                    except Exception as e_play:
                        logger.error(f"Pygame ijrosida xato: {e_play}")

                except Exception as e:
                    logger.error(f"TTS audio generatsiyasida xato: {e}")
                finally:
                    if temp_path and os.path.exists(temp_path):
                        try:
                            os.remove(temp_path)
                        except Exception:
                            pass
                    self.is_speaking = False

        if wait_complete:
            _play()
        else:
            t = threading.Thread(target=_play, daemon=True)
            t.start()
