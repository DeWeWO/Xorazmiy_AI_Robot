import asyncio
import json
import logging
import os
import re
import tempfile
import threading
import time
from typing import Optional

import numpy as np
from core.config import settings

logger = logging.getLogger("TTS")


class TTSManager:
    """O'zbek tilida tabiiy ovoz bilan faqat toza inson nutqini o'qib berish moduli
    (Edge-TTS uz-UZ-SardorNeural - Erkak/o'g'il bola ovozi).

    Glitch va tutilishlarni bartaraf etish tizimi:
    - 44.1 kHz yuqori aniqlikdagi stereo audio oqimi (Bluetooth A2DP bilan 100% mos).
    - 5ms silliq fade-in (DAC pop/chertishni yo'qotadi).
    - Eshitilmas dither (-75 dB): Bluetooth TWS quloqchinlarining (TF-T01, AirPods va b.)
      DSP chiplari pauzalarda uyquga (squelch) ketib, keyingi so'zda uzilish/glitch
      berishini butunlay oldini oladi.
    - sounddevice orqali to'g'ridan-to'g'ri xotiradan (RAM) ijro (disk streaming kechikishlarisiz).
    - Keraksiz sun'iy tinish belgilari olib tashlangan, ravon va toza inson nutqi.
    """

    def __init__(self, voice: Optional[str] = None):
        self.voice = voice or settings.TTS_VOICE
        self.rate = settings.TTS_RATE
        self.pitch = settings.TTS_PITCH
        self.sample_rate = 44100
        self.device_index: Optional[int] = None
        self.device_name: str = "Standart"
        self.is_speaking = False
        self._stop_requested = False
        self._lock = threading.Lock()

        self._resolve_output_device()
        self._init_mixer()

    def _resolve_output_device(self):
        """Bluetooth yoki sozlangan audio chiqish qurilmasini avtomatik aniqlash."""
        try:
            import sounddevice as sd

            devices = sd.query_devices()
            configured = settings.AUDIO_OUTPUT_DEVICE.strip()

            # 1. Foydalanuvchi .env da ko'rsatgan bo'lsa
            if configured:
                if configured.isdigit():
                    idx = int(configured)
                    if idx < len(devices) and devices[idx]["max_output_channels"] > 0:
                        self.device_index = idx
                        self.device_name = devices[idx]["name"]
                        logger.info(
                            f"Ko'rsatilgan audio chiqish qurilmasi: [{idx}] {self.device_name}"
                        )
                        return
                else:
                    conf_lower = configured.lower()
                    for idx, d in enumerate(devices):
                        if (
                            d["max_output_channels"] > 0
                            and conf_lower in d["name"].lower()
                        ):
                            self.device_index = idx
                            self.device_name = d["name"]
                            logger.info(
                                f"Mos audio chiqish qurilmasi: [{idx}] {self.device_name}"
                            )
                            return

            # 2. Avtomatik Bluetooth quloqchin/dinamik qidirish
            bt_keywords = [
                "tf-t01",
                "headphone",
                "headset",
                "bluetooth",
                "airpods",
                "tws",
                "buds",
                "lenovo",
            ]
            for idx, d in enumerate(devices):
                if d["max_output_channels"] > 0:
                    d_name = d["name"].lower()
                    if any(k in d_name for k in bt_keywords):
                        self.device_index = idx
                        self.device_name = d["name"]
                        logger.info(
                            f"🎧 Bluetooth audio chiqishi aniqlandi: [{idx}] {self.device_name}"
                        )
                        return

            # 3. Tizim standarti
            default_out = sd.default.device[1]
            if default_out >= 0:
                self.device_index = default_out
                self.device_name = devices[default_out]["name"]
                logger.info(
                    f"Standart audio chiqish: [{default_out}] {self.device_name}"
                )
            else:
                self.device_index = None
                self.device_name = "Standart"

        except Exception as e:
            logger.warning(f"Audio chiqish qurilmasini qidirishda xatolik: {e}")
            self.device_index = None
            self.device_name = "Standart"

    def _init_mixer(self):
        """Pygame mixerini 44.1 kHz va 2048 xavfsiz bufer bilan tayyorlash."""
        try:
            import pygame

            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=self.sample_rate,
                    size=-16,
                    channels=2,
                    buffer=2048,
                )
            logger.info(
                f"TTS audio tizimi tayyor (Ovoz: {self.voice}, Qurilma: {self.device_name})"
            )
        except Exception as e:
            logger.warning(f"Audio tizimini initsializatsiya qilishda ogohlantirish: {e}")

    def stop(self):
        """Hozir yangrayotgan har qanday audioni darhol to'xtatish."""
        self._stop_requested = True
        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass

        try:
            import pygame

            if pygame.mixer.get_init():
                pygame.mixer.stop()
        except Exception:
            pass

        self.is_speaking = False

    def clean_for_speech(self, text: str) -> str:
        """Matnni har qanday kod, JSON, XML, HTML, Markdown va ortiqcha texnik
        belgilardan to'liq tozalaydi, inson nutqiga moslashtiradi.
        """
        if not text:
            return ""

        clean = str(text).strip()

        # 1. JSON obyekti bo'lsa
        if clean.startswith("{") and clean.endswith("}"):
            try:
                data = json.loads(clean)
                if isinstance(data, dict):
                    clean = data.get("response_text", data.get("text", clean))
            except Exception:
                pass

        # 2. `"response_text": "..."`
        json_match = re.search(r'"response_text"\s*:\s*"([^"]+)"', clean)
        if json_match:
            clean = json_match.group(1)

        # 3. Har qanday XML/HTML teglari (<speak>, <voice>, <p>, va h.k.)
        clean = re.sub(r"<[^>]+>", " ", clean)

        # 4. Markdown kod bloklari
        clean = re.sub(r"```.*?```", "", clean, flags=re.DOTALL)
        clean = re.sub(r"`([^`]+)`", r"\1", clean)

        # 5. Markdown formatlashlari (*, **, #, [link](url))
        clean = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", clean)
        clean = re.sub(r"#{1,6}\s+", "", clean)
        clean = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", clean)

        # 6. Texnik qavslar va keraksiz belgilar
        clean = re.sub(r"[{\}\[\]<>|~^\\_]", " ", clean)

        # 7. Takroriy tinish belgilari: ",," -> ",", ".." -> "."
        clean = re.sub(r",\s*,+", ",", clean)
        clean = re.sub(r"\.{2,}", ".", clean)
        clean = re.sub(r":\s*:+", ":", clean)
        clean = re.sub(r"[!?;:,]+\s*([!?;:,])", r"\1", clean)

        # 8. Ortiqcha bo'shliqlar
        clean = re.sub(r"\s+", " ", clean).strip()

        # 9. Boshidagi va oxiridagi xalaqit beruvchi tinish belgilari
        clean = clean.strip(" ,;:")

        return clean

    async def _generate_audio_file(self, clean_text: str, output_file: str):
        """Edge-TTS orqali FAQAT TOZA O'ZBEKCHA MATNNI MP3 ga aylantirish.
        Hech qanday sun'iy tinish belgilari yoki XML teglari aralashtirilmaydi.
        """
        import edge_tts

        communicate = edge_tts.Communicate(
            text=clean_text,
            voice=self.voice,
            rate=self.rate,
            pitch=self.pitch,
        )
        await communicate.save(output_file)

    def _play_pcm(self, pcm_array: np.ndarray, sample_rate: int = 44100):
        """Audio massivini xotiradan (RAM) to'g'ridan-to'g'ri ravon ijro qilish.

        - 5ms boshlang'ich silliqlash (anti-pop).
        - Inaudible dither floor (-75 dB) Bluetooth DAC/DSP squelch uyqusini
          bloklaydi, pauzalardan keyingi qayta ulanish glitchini yo'qotadi.
        """
        import sounddevice as sd

        # 1. 5ms silliq boshlanish rampasi
        audio = pcm_array.astype(np.float32)
        fade_samples = min(int(sample_rate * 0.005), len(audio))
        if fade_samples > 0:
            if audio.ndim > 1:
                fade_curve = np.linspace(0, 1, fade_samples)[:, np.newaxis]
            else:
                fade_curve = np.linspace(0, 1, fade_samples)
            audio[:fade_samples] *= fade_curve

        # 2. Bluetooth DSP squelch uyqusini oldini oluvchi eshitilmas dither (-75 dB)
        np.random.seed(42)
        dither = np.random.uniform(-3, 3, size=audio.shape).astype(np.float32)
        final_audio = np.clip(audio + dither, -32768, 32767).astype(np.int16)

        # 3. sounddevice orqali ijro
        try:
            sd.play(final_audio, samplerate=sample_rate, device=self.device_index)
            while sd.get_stream() and sd.get_stream().active and not self._stop_requested:
                time.sleep(0.02)

            if self._stop_requested:
                sd.stop()
        except Exception as e_sd:
            logger.warning(f"sounddevice ijrosida xato ({e_sd}), pygame zaxirasiga o'tiladi.")
            raise

    def speak(self, text: str, wait_complete: bool = True):
        """Toza o'zbekcha matnni karnay/quloqchindan jarangdor erkak ovozida o'qib berish."""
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
                    logger.info(f"[TTS GAPIRMOQDA (Sardor)]: «{clean_text}»")

                    with tempfile.NamedTemporaryFile(
                        suffix=".mp3", delete=False
                    ) as tmp:
                        temp_path = tmp.name

                    # 1. Edge-TTS orqali toza audio yaratish
                    asyncio.run(self._generate_audio_file(clean_text, temp_path))

                    if self._stop_requested:
                        return

                    # 2. Xotiraga yuklash va ijro qilish
                    try:
                        import pygame

                        if not pygame.mixer.get_init():
                            pygame.mixer.init(
                                frequency=self.sample_rate,
                                size=-16,
                                channels=2,
                                buffer=2048,
                            )

                        # Audio faylni xotiraga (RAM) uncompressed PCM sifatida ochish
                        sound = pygame.mixer.Sound(temp_path)
                        pcm_array = pygame.sndarray.array(sound)

                        # sounddevice orqali to'g'ridan-to'g'ri ijro (0-streaming glitch)
                        try:
                            self._play_pcm(pcm_array, sample_rate=self.sample_rate)
                        except Exception:
                            # Zaxira: pygame Sound orqali to'g'ridan-to'g'ri xotiradan ijro
                            channel = sound.play()
                            while channel.get_busy() and not self._stop_requested:
                                time.sleep(0.02)
                            if self._stop_requested:
                                channel.stop()

                    except Exception as e_play:
                        logger.error(f"TTS audio ijrosida xato: {e_play}")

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
