import asyncio
import json
import logging
import os
import re
import tempfile
import threading
import time
from typing import Optional

from core.config import settings

logger = logging.getLogger("TTS")


class TTSManager:
    """O'zbek tilida tabiiy ovoz bilan faqat toza inson nutqini o'qib berish

    moduli (Edge-TTS uz-UZ-SardorNeural - Erkak/o'g'il bola ovozi).

    - Qat'iy tozalash: Har qanday kod, JSON, XML/SSML teglari va Markdown belgilarini
      to'liq olib tashlaydi. Faqat toza matn o'qiladi.
    - Pygame-ce orqali 0-kechikishli bevosita ijro.
    - So'z yutilib ketmasligi uchun tabiiy pre-speech tinish nuqtalari.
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

    def clean_for_speech(self, text: str) -> str:
        """Matnni har qanday kod, JSON, XML, HTML, Markdown va ortiqcha texnik

        belgilardan 100% tozalaydi.
        """
        if not text:
            return ""

        clean = str(text).strip()

        # 1. Agar xatolik tufayli to'liq JSON obyekti kelib qolgan bo'lsa
        if clean.startswith("{") and clean.endswith("}"):
            try:
                data = json.loads(clean)
                if isinstance(data, dict):
                    clean = data.get("response_text", data.get("text", clean))
            except Exception:
                pass

        # 2. Agar matn ichida `"response_text": "..."` qolib ketgan bo'lsa
        json_match = re.search(r'"response_text"\s*:\s*"([^"]+)"', clean)
        if json_match:
            clean = json_match.group(1)

        # 3. Har qanday XML/HTML teglarini (<speak>, <voice>, <p>, va h.k.) tozalash
        clean = re.sub(r"<[^>]+>", " ", clean)

        # 4. Markdown kod bloklarini (```...```) tozalash
        clean = re.sub(r"```.*?```", "", clean, flags=re.DOTALL)
        clean = re.sub(r"`([^`]+)`", r"\1", clean)

        # 5. Markdown formatlashlarini (*, **, #, [link](url)) tozalash
        clean = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", clean)
        clean = re.sub(r"#{1,6}\s+", "", clean)
        clean = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", clean)

        # 6. Texnik qavslar va keraksiz belgilarni tozalash: {, }, [, ], <, >, |, ~, ^, \
        clean = re.sub(r"[{\}\[\]<>|~^\\_]", " ", clean)

        # 7. Takroriy tinish belgilari va ortiqcha bo'shliqlarni to'g'rilash
        clean = re.sub(r"\s+", " ", clean).strip()
        clean = re.sub(r",+", ",", clean)
        clean = re.sub(r"\.+", ".", clean)

        return clean

    async def _generate_audio_file(self, clean_text: str, output_file: str):
        """Edge-TTS orqali FAQAT TOZA O'ZBEKCHA MATNNI MP3 ga aylantirish.

        Hech qanday XML yoki SSML teglari aralashtirilmaydi.
        """
        import edge_tts

        # Birinchi so'z yutilib qolmasligi uchun tabiiy 150ms pauza (uch nuqta)
        tts_input = f"... {clean_text}"

        communicate = edge_tts.Communicate(
            text=tts_input,
            voice=self.voice,
            rate=self.rate,
            pitch=self.pitch,
        )
        await communicate.save(output_file)

    def speak(self, text: str, wait_complete: bool = True):
        """Toza o'zbekcha matnni karnay/quloqchindan jarangdor erkak ovozida o'qib

        berish.
        """
        clean_text = self.clean_for_speech(text)
        if not clean_text:
            return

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

                    # 1. Edge-TTS orqali toza audio yaratish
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
