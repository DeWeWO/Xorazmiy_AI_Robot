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

    Jumla boshidagi so'zlar uzilib (yutilib) qolmasligi uchun maxsus SSML
    lead-in pauzasi (180ms) va apparat audio-buferini oldindan isitish
    (pre-warming) mexanizmlari bilan jihozlangan.
    """

    def __init__(self, voice: Optional[str] = None):
        self.voice = voice or settings.TTS_VOICE
        self.rate = settings.TTS_RATE
        self.pitch = settings.TTS_PITCH
        self.is_speaking = False
        self._lock = threading.Lock()
        self._mixer_initialized = False

        self._warmup_audio_mixer()

    def _warmup_audio_mixer(self):
        """Karnay va audio DAC drayverini oldindan faollashtirib (isitib) qo'yish.

        Bu audio ijro boshlanishidagi kechikish va birinchi so'zning
        chala chiqishini bartaraf qiladi.
        """
        try:
            import pygame

            if not pygame.mixer.get_init():
                # 24000Hz - Edge-TTS standart chastotasi, 1024 bufer hajmi (past kechikish)
                pygame.mixer.init(frequency=24000, size=-16, channels=2, buffer=1024)
            self._mixer_initialized = True
            logger.info(
                f"Audio mikser (TTS) ishga tushirildi. Ovoz: {self.voice}"
            )
        except Exception as e:
            logger.warning(
                f"Pygame audio mikserini initsializatsiya qilishda xatolik: {e}"
            )
            self._mixer_initialized = False

    def _build_ssml(self, text: str) -> str:
        """Matn boshidagi jumlalar uzilib qolmasligi uchun 180ms xavfsizlik

        pauzasi (lead-in padding) qo'shilgan rasmiy SSML shablonini shakllantiradi.
        """
        # Maxsus belgilarni XML xavfsiz holatga keltirish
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
        """Edge-TTS orqali SSML formatida MP3 fayl yaratish."""
        import edge_tts

        ssml_content = self._build_ssml(text)
        # SSML to'g'ridan-to'g'ri Communicate obyektiga uzatiladi
        communicate = edge_tts.Communicate(
            text=ssml_content, voice=self.voice
        )
        await communicate.save(output_file)

    def speak(self, text: str, wait_complete: bool = True):
        """Berilgan o'zbekcha matnni karnaydan jarangdor erkak ovozida o'qib

        berish.
        """
        if not text or not text.strip():
            return

        clean_text = text.strip()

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

                    # 1. Edge-TTS orqali audio yaratish
                    asyncio.run(
                        self._generate_audio_file(clean_text, temp_path)
                    )

                    # 2. Ijro etish (Pygame orqali)
                    if self._mixer_initialized:
                        try:
                            import pygame

                            pygame.mixer.music.load(temp_path)
                            pygame.mixer.music.play()

                            # Audio tugashini kutish
                            while pygame.mixer.music.get_busy():
                                pygame.time.Clock().tick(20)

                            pygame.mixer.music.unload()
                        except Exception as e_play:
                            logger.error(
                                f"Pygame orqali ijroda xatolik: {e_play}"
                            )
                            self._fallback_play(temp_path)
                    else:
                        self._fallback_play(temp_path)

                except Exception as e:
                    logger.error(f"TTS ovoz generatsiyasida xato: {e}")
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

    def _fallback_play(self, file_path: str):
        """Pygame bo'lmagan holatda tizim darajasida ijro (Linux: mpg123, Windows: MediaPlayer)."""
        if os.name != "nt":
            os.system(f"mpg123 -q '{file_path}' 2>/dev/null")
        else:
            try:
                import subprocess

                safe_path = file_path.replace("\\", "/")
                ps_script = (
                    f"Add-Type -AssemblyName presentationCore; "
                    f"$p = New-Object System.Windows.Media.MediaPlayer; "
                    f"$p.Open([System.Uri]'{safe_path}'); "
                    f"$p.Play(); "
                    f"Start-Sleep -Milliseconds 400; "
                    f"while($p.NaturalDuration.HasTimeSpan -and $p.Position -lt $p.NaturalDuration.TimeSpan){{ Start-Sleep -Milliseconds 100 }}"
                )
                subprocess.run(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
            except Exception as e:
                logger.error(f"Windows audio ijrosida xato: {e}")
