from collections import deque
import io
import logging
import threading
import time
import wave
from typing import Callable, List, Optional

import numpy as np
import sounddevice as sd
from core.config import settings

logger = logging.getLogger("WakeWord")


class WakeWordDetector:
    """Robotni kutish (IDLE) rejimidan faol rejimga o'tkazuvchi kalit so'z
    ("XORAZMIY") detektori.

    Senior-Level Xususiyatlar:
    1. 400ms Circular Pre-Roll: 'X' unchsiz tovushi qirqilib ketmasligi uchun
       ovoz paydo bo'lishidan oldingi 400ms bufer saqlanadi.
    2. Prompt Injection: Whisper modeliga 'Xorazmiy' lug'at yo'riqnomasi beriladi.
    3. Ko'p variantli fonetik moslashuv (xorazmiy, xarazmiy, xorazim, xorezmiy, al-xorazmiy).
    4. Anti-Flood Cooldown: Tasodifiy shovqinlar ketma-ket API so'rov yubormasligi uchun
       tekshiruvlar orasida aqlli tanaffus o'rnatilgan.
    """

    def __init__(
        self,
        wake_words: Optional[List[str]] = None,
        on_wake_callback: Optional[Callable[[], None]] = None,
        device_index: Optional[int] = None,
    ):
        base_words = wake_words or settings.WAKE_WORDS
        # Fonetik variantlar bilan boyitish
        extra_variants = [
            "xorazmiy",
            "xarazmiy",
            "harazmiy",
            "horazmiy",
            "xorazim",
            "xorezmiy",
            "xorazmi",
            "al-xorazmiy",
            "xurazmiy",
            "harazmi",
            "xorazm",
        ]
        self.wake_words = list(set([w.lower() for w in base_words + extra_variants]))
        self.on_wake_callback = on_wake_callback
        self.device_index = device_index
        self.sample_rate = settings.MIC_SAMPLE_RATE
        self.energy_threshold = settings.MIC_ENERGY_THRESHOLD
        self.is_running = False
        self.is_paused = False
        self._thread: Optional[threading.Thread] = None
        self._last_check_time = 0.0

        self.groq_client = None
        self._init_groq()
        self._resolve_device()

    def _init_groq(self):
        if settings.GROQ_API_KEY:
            try:
                from groq import Groq

                self.groq_client = Groq(api_key=settings.GROQ_API_KEY)
            except Exception:
                self.groq_client = None

    def _resolve_device(self):
        try:
            devices = sd.query_devices()
            # 1. Konfiguratsiya
            if (
                settings.AUDIO_INPUT_DEVICE
                and settings.AUDIO_INPUT_DEVICE.strip()
            ):
                conf = settings.AUDIO_INPUT_DEVICE.strip()
                if conf.isdigit() and int(conf) < len(devices):
                    self.device_index = int(conf)
                    return
                for idx, d in enumerate(devices):
                    if (
                        d["max_input_channels"] > 0
                        and conf.lower() in d["name"].lower()
                    ):
                        self.device_index = idx
                        return

            # 2. Bluetooth avtomatik aniqlash (1-ustuvorlik)
            bt_keywords = [
                "tf-t01",
                "headset",
                "bluetooth",
                "hands-free",
                "airpods",
                "tws",
                "buds",
                "lenovo",
                "wireless",
                "bt",
            ]
            for idx, d in enumerate(devices):
                if d["max_input_channels"] > 0 and any(
                    k in d["name"].lower() for k in bt_keywords
                ):
                    self.device_index = idx
                    logger.info(f"🎧 [WAKE] Bluetooth mikrofon topildi: [{idx}] {d['name']}")
                    return

            # 3. USB mikrofon / tashqi audio karta (2-ustuvorlik)
            usb_keywords = [
                "usb",
                "pnp",
                "c-media",
                "respeaker",
                "array",
                "mic",
                "webcam",
                "camera",
                "audio",
            ]
            for idx, d in enumerate(devices):
                if d["max_input_channels"] > 0 and any(
                    k in d["name"].lower() for k in usb_keywords
                ):
                    self.device_index = idx
                    logger.info(f"🎙️ [WAKE] USB mikrofon topildi: [{idx}] {d['name']}")
                    return

            self.device_index = sd.default.device[0]
            logger.info(f"🎙️ [WAKE] Standart tizim mikrofoni tanlandi: [{self.device_index}]")
        except Exception as e:
            logger.warning(f"[WAKE] Mikrofonni aniqlashda xato: {e}")
            self.device_index = None

    def start_listening(self):
        """Fon rejimida 'Xorazmiy' so'zini kutishni boshlaydi."""
        if self.is_running:
            return
        self.is_running = True
        self.is_paused = False
        logger.info(
            f"Uyg'otish detektori faollashdi (Qurilma: {self.device_index}). Kutilmoqda: ['xorazmiy', ...]"
        )
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()

    def pause(self):
        """Robot gapirayotganda yoki savol tinglayotganda wake detector to'xtab turadi."""
        self.is_paused = True

    def resume(self):
        """Robot kutish (IDLE) rejimiga qaytganda yana tinglashni davom ettiradi."""
        self.is_paused = False
        self._last_check_time = time.time()

    def trigger_wake(self):
        """Dasturiy ravishda yoki mikrofon orqali uyg'otishni chaqirish."""
        logger.info("[WAKE] 'XORAZMIY' kalit so'zi qabul qilindi!")
        self.pause()
        if self.on_wake_callback:
            self.on_wake_callback()

    def stop_listening(self):
        self.is_running = False
        self.is_paused = True

    def _listen_loop(self):
        chunk_duration = 0.08  # 80ms
        chunk_samples = int(self.sample_rate * chunk_duration)
        # 400ms pre-roll (5 chunks)
        pre_roll = deque(maxlen=5)

        while self.is_running:
            if self.is_paused:
                time.sleep(0.15)
                continue

            try:
                with sd.InputStream(
                    device=self.device_index,
                    channels=1,
                    samplerate=self.sample_rate,
                    dtype="int16",
                    blocksize=chunk_samples,
                ) as stream:

                    while self.is_running and not self.is_paused:
                        chunk, _ = stream.read(chunk_samples)
                        data = chunk.flatten()
                        rms = float(np.sqrt(np.mean(data.astype(float) ** 2)))

                        # Cooldown tekshiruvi (oxirgi so'rovdan keyin kamida 0.5s o'tishi kerak)
                        now = time.time()
                        if rms >= self.energy_threshold and (now - self._last_check_time) > 0.5:
                            # Ovoz aniqlandi, pre-roll bilan birga ~1.4s audio yig'amiz
                            wake_buffer = list(pre_roll)
                            wake_buffer.append(data)

                            # Qo'shimcha 14 kadr (~1.1s)
                            for _ in range(14):
                                c, _ = stream.read(chunk_samples)
                                wake_buffer.append(c.flatten())

                            full_audio = np.concatenate(wake_buffer)
                            self._last_check_time = time.time()

                            if self._check_wake_word(full_audio):
                                self.trigger_wake()
                                break
                        else:
                            pre_roll.append(data)

            except Exception as e:
                logger.warning(f"[WAKE] Audio oqimida uzilish ({e}). Qurilma qayta qidirilmoqda...")
                self._resolve_device()
                time.sleep(1.0)

    def _check_wake_word(self, audio_data: np.ndarray) -> bool:
        if not self.groq_client:
            return False

        try:
            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(self.sample_rate)
                wf.writeframes(audio_data.tobytes())
            wav_bytes = wav_buffer.getvalue()

            transcription = self.groq_client.audio.transcriptions.create(
                file=("wake.wav", wav_bytes),
                model=settings.GROQ_STT_MODEL,
                language="uz",
                prompt="Xorazmiy, Muhammad al-Xorazmiy robot",
                response_format="json",
                temperature=0.0,
            )
            text = transcription.text.lower().strip()
            logger.debug(f"[WAKE CHECK]: «{text}»")

            for word in self.wake_words:
                if word in text:
                    logger.info(
                        f"[WAKE] Kalit so'z aniqlandi: '{word}' in «{text}»"
                    )
                    return True
        except Exception:
            pass

        return False
