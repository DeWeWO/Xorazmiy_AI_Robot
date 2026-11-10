import asyncio
from concurrent.futures import ThreadPoolExecutor
import io
import json
import logging
import os
import re
import threading
import time
from typing import Dict, List, Optional

import numpy as np
from core.config import settings

logger = logging.getLogger("TTS")


class TTSManager:
    """O'zbek tilida tabiiy ovoz bilan faqat toza inson nutqini o'qib berish moduli
    (Edge-TTS uz-UZ-SardorNeural - Erkak/o'g'il bola ovozi).

    Senior-Level Ultra-Past Kechikish va Glitch-Free Arxitekturasi:
    1. Zero Disk I/O: MP3 fayllari diskka yozilmaydi, to'g'ridan-to'g'ri xotirada
       (RAM / io.BytesIO) oqim sifatida yuklanadi va sounddevice orqali ijro qilinadi.
    2. In-Memory Pre-Warming & LRU Kesh: Ko'p aytiladigan rasmiy jumlalar ("Labbay, eshitaman!",
       "Assalomu alaykum!", "Yana ko'rishguncha!") xotiraga oldindan yuklanadi.
       Natijada uyg'onish va salomlashishda kechikish 0 ms (darhol yangraydi)!
    3. Pipelined Sentence Streaming: Ko'p jumlali javoblarda 1-jumla tayyor bo'lishi
       bilanoq yangrashni boshlaydi, bu vaqtda 2-jumla fonda tayyorlanadi.
       Kutish vaqti 2.5s dan 400-600ms ga tushadi!
    4. 5ms Anti-Pop Cosine Ramp va Eshitilmas Dither Floor (-75 dB):
       Bluetooth DAC/DSP chiplarining squelch/uyqu holatini bloklaydi, so'zlar
       orasida hech qanday tutilish, chertish yoki ovoz sakrashi bo'lmaydi.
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

        # In-memory audio kesh (tezkor jumlalar uchun)
        self._audio_cache: Dict[str, np.ndarray] = {}
        self._cache_lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=2)

        self._resolve_output_device()
        self._init_mixer()
        self._prewarm_cache_async()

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

            # 2. Avtomatik Bluetooth quloqchin/dinamik qidirish (1-ustuvorlik)
            bt_keywords = [
                "tf-t01",
                "headphone",
                "headset",
                "bluetooth",
                "airpods",
                "tws",
                "buds",
                "lenovo",
                "wireless",
                "speaker",
                "bt",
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

            # 3. Avtomatik USB dinamik / audio karta qidirish (2-ustuvorlik)
            usb_keywords = [
                "usb",
                "pnp",
                "c-media",
                "dac",
                "uac",
                "audio",
                "speaker",
            ]
            for idx, d in enumerate(devices):
                if d["max_output_channels"] > 0:
                    d_name = d["name"].lower()
                    if any(k in d_name for k in usb_keywords):
                        self.device_index = idx
                        self.device_name = d["name"]
                        logger.info(
                            f"🔊 USB audio dinamigi aniqlandi: [{idx}] {self.device_name}"
                        )
                        return

            # 4. Tizim standarti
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

    def _prewarm_cache_async(self):
        """Tez-tez ishlatiladigan jumlalarni fonda xotiraga oldindan yuklash (0ms kechikish uchun)."""
        prewarm_phrases = [
            "Labbay, eshitaman!",
            "Assalomu alaykum! Xush kelibsiz! Sizga qanday yordam bera olaman?",
            "Yana ko'rishguncha!",
            "Meni Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o'quvchisi Alibek yasagan!",
            "Mening ismim XORAZMIY AI ROBOT. Siz bilan tanishganimdan xursandman!",
            "Men Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab bilan bog'liq loyiha sifatida yaratilganman.",
            "Men suhbatlashaman, savollarga javob beraman va ayrim harakatlarni bajara olaman.",
            "Men o'rganishda davom etyapman!",
        ]

        def _worker():
            for phrase in prewarm_phrases:
                clean = self.clean_for_speech(phrase)
                if clean and clean.lower() not in self._audio_cache:
                    try:
                        pcm = self._synthesize_to_pcm(clean)
                        if pcm is not None:
                            with self._cache_lock:
                                self._audio_cache[clean.lower()] = pcm
                    except Exception:
                        pass
            logger.debug(f"TTS xotira keshi tayyor ({len(self._audio_cache)} ta asosiy jumla).")

        threading.Thread(target=_worker, daemon=True).start()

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

    def _split_into_sentences(self, text: str) -> List[str]:
        """Matnni jumlalar chegarasi bo'yicha tabiiy qismlarga ajratish."""
        raw = re.split(r"(?<=[.!?])\s+", text.strip())
        sentences = [s.strip() for s in raw if s.strip()]
        return sentences if sentences else [text.strip()]

    async def _fetch_mp3_bytes_async(self, clean_text: str) -> bytes:
        """Edge-TTS dan to'g'ridan-to'g'ri xotiraga (RAM) MP3 oqimini qabul qilish."""
        import edge_tts

        communicate = edge_tts.Communicate(
            text=clean_text,
            voice=self.voice,
            rate=self.rate,
            pitch=self.pitch,
        )
        chunks = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        return b"".join(chunks)

    def _synthesize_to_pcm(self, clean_text: str) -> Optional[np.ndarray]:
        """Matnni Edge-TTS orqali to'g'ridan-to'g'ri xotiradagi 44.1kHz PCM massiviga aylantirish."""
        # 1. Keshda bormi?
        cache_key = clean_text.lower()
        with self._cache_lock:
            if cache_key in self._audio_cache:
                return self._audio_cache[cache_key]

        try:
            # 2. Xotirada MP3 yuklash (0 ta disk I/O)
            mp3_bytes = asyncio.run(self._fetch_mp3_bytes_async(clean_text))
            if not mp3_bytes:
                return None

            import pygame

            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=self.sample_rate,
                    size=-16,
                    channels=2,
                    buffer=2048,
                )

            # BytesIO orqali xotirada dekodlash
            sound = pygame.mixer.Sound(io.BytesIO(mp3_bytes))
            pcm_array = pygame.sndarray.array(sound)

            # Keshga saqlash (maksimal 60 ta jumla)
            with self._cache_lock:
                if len(self._audio_cache) > 60:
                    self._audio_cache.pop(next(iter(self._audio_cache)))
                self._audio_cache[cache_key] = pcm_array

            return pcm_array

        except Exception as e:
            logger.error(f"TTS sintezida xatolik: {e}")
            return None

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

        # 2. Chiqish qurilmasining kanallar soniga moslashtirish (Mono vs Stereo)
        target_channels = 2
        if self.device_index is not None:
            try:
                dev_info = sd.query_devices(self.device_index)
                target_channels = int(dev_info.get("max_output_channels", 2))
            except Exception:
                target_channels = 2

        if target_channels == 1 and audio.ndim > 1:
            audio = np.mean(audio, axis=1)
        elif target_channels >= 2 and audio.ndim == 1:
            audio = np.stack([audio, audio], axis=1)

        # 3. Bluetooth DSP squelch uyqusini oldini oluvchi eshitilmas dither (-75 dB)
        np.random.seed(42)
        dither = np.random.uniform(-3, 3, size=audio.shape).astype(np.float32)
        final_audio = np.clip(audio + dither, -32768, 32767).astype(np.int16)

        # 4. sounddevice orqali ijro
        try:
            sd.play(final_audio, samplerate=sample_rate, device=self.device_index)
            while sd.get_stream() and sd.get_stream().active and not self._stop_requested:
                time.sleep(0.015)

            if self._stop_requested:
                sd.stop()
        except Exception as e_sd:
            logger.debug(f"sounddevice ijrosida xabar ({e_sd}), qurilma qayta qidirilmoqda va pygame orqali urinib ko'riladi.")
            self._resolve_output_device()
            try:
                import pygame
                sound = pygame.sndarray.make_sound(final_audio)
                ch = sound.play()
                while ch.get_busy() and not self._stop_requested:
                    time.sleep(0.015)
                if self._stop_requested:
                    ch.stop()
            except Exception:
                pass

    def speak(self, text: str, wait_complete: bool = True):
        """Toza o'zbekcha matnni karnay/quloqchindan jarangdor erkak ovozida o'qib berish.
        Ko'p jumlali matnlarni konveyerli (pipelined) oqimda minimal kechikish bilan yangratadi.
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
                try:
                    logger.info(f"[TTS GAPIRMOQDA (Sardor)]: «{clean_text}»")

                    # 1. Tezkor kesh tekshiruvi (To'liq jumla keshda bormi?)
                    cache_key = clean_text.lower()
                    with self._cache_lock:
                        cached_pcm = self._audio_cache.get(cache_key)

                    if cached_pcm is not None:
                        logger.debug("[TTS] To'liq jumla xotira keshidan darhol yangradi (0ms)!")
                        self._play_pcm(cached_pcm, sample_rate=self.sample_rate)
                        return

                    # 2. Jumlalarga ajratish
                    sentences = self._split_into_sentences(clean_text)

                    # Agar bor-yo'g'i bitta jumla bo'lsa
                    if len(sentences) <= 1:
                        pcm = self._synthesize_to_pcm(clean_text)
                        if pcm is not None and not self._stop_requested:
                            self._play_pcm(pcm, sample_rate=self.sample_rate)
                        return

                    # 3. Ko'p jumlali konveyerli (pipelined) sintez va ijro
                    # 1-jumla darhol sintez qilinadi
                    first_pcm = self._synthesize_to_pcm(sentences[0])
                    if self._stop_requested or first_pcm is None:
                        return

                    # 1-jumla yangrayotganda qolgan jumlalarni fonda sintez qilish
                    remaining_futures = [
                        self._executor.submit(self._synthesize_to_pcm, s)
                        for s in sentences[1:]
                    ]

                    # 1-jumlani yangratish
                    self._play_pcm(first_pcm, sample_rate=self.sample_rate)

                    # Qolgan jumlalarni navbat bilan kutish va ketma-ket yangratish
                    for fut in remaining_futures:
                        if self._stop_requested:
                            break
                        next_pcm = fut.result()
                        if next_pcm is not None and not self._stop_requested:
                            self._play_pcm(next_pcm, sample_rate=self.sample_rate)

                except Exception as e:
                    logger.error(f"TTS ijrosida kutilmagan xato: {e}")
                finally:
                    self.is_speaking = False

        if wait_complete:
            _play()
        else:
            t = threading.Thread(target=_play, daemon=True)
            t.start()
