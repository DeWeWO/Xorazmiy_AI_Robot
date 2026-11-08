import io
import logging
import os
import time
import wave
from typing import Optional, Tuple

import numpy as np
import sounddevice as sd
from core.config import settings

logger = logging.getLogger("STT")


class SpeechToText:
    """O'zbek tilidagi nutqni matnga aylantirish moduli.

    sounddevice orqali Bluetooth quloqchinlar (TF-T01, AirPods, TWS) va USB
    mikrofonlardan 16kHz mono audio oqimini to'g'ridan-to'g'ri qabul qiladi.
    Voice Activity Detection (VAD) orqali inson gapini tugatganini avtomatik
    sezadi va Groq Whisper (whisper-large-v3-turbo) orqali 200ms ichida matnga
    o'giradi.
    """

    def __init__(
        self,
        language: Optional[str] = None,
        timeout: Optional[float] = None,
        model: Optional[str] = None,
    ):
        self.language = language or settings.STT_LANGUAGE
        self.timeout = timeout or settings.LISTEN_TIMEOUT_SECONDS
        self.silence_threshold = settings.SILENCE_THRESHOLD_SECONDS
        self.sample_rate = settings.MIC_SAMPLE_RATE
        self.energy_threshold = settings.MIC_ENERGY_THRESHOLD
        self.model = model or settings.GROQ_STT_MODEL
        self.device_index: Optional[int] = None
        self.device_name: str = "Standart"

        self.groq_client = None
        self._init_groq()
        self._resolve_input_device()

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
                logger.warning(f"Groq STT ulanishida xatolik: {e}")
                self.groq_client = None
        else:
            logger.info("GROQ_API_KEY topilmadi.")

    def _resolve_input_device(self):
        """Bluetooth yoki sozlangan mikrofon qurilmasini avtomatik aniqlash."""
        try:
            devices = sd.query_devices()
            configured = settings.AUDIO_INPUT_DEVICE.strip()

            # 1. Foydalanuvchi .env da ko'rsatgan bo'lsa
            if configured:
                if configured.isdigit():
                    idx = int(configured)
                    if (
                        idx < len(devices)
                        and devices[idx]["max_input_channels"] > 0
                    ):
                        self.device_index = idx
                        self.device_name = devices[idx]["name"]
                        logger.info(
                            f"Ko'rsatilgan mikrofon tanlandi: [{idx}] {self.device_name}"
                        )
                        return
                else:
                    conf_lower = configured.lower()
                    for idx, d in enumerate(devices):
                        if (
                            d["max_input_channels"] > 0
                            and conf_lower in d["name"].lower()
                        ):
                            self.device_index = idx
                            self.device_name = d["name"]
                            logger.info(
                                f"Mos mikrofon topildi: [{idx}] {self.device_name}"
                            )
                            return

            # 2. Avtomatik Bluetooth quloqchin/mikrofon qidirish
            bt_keywords = [
                "tf-t01",
                "headset",
                "bluetooth",
                "hands-free",
                "airpods",
                "tws",
                "buds",
                "lenovo",
            ]
            for idx, d in enumerate(devices):
                if d["max_input_channels"] > 0:
                    d_name = d["name"].lower()
                    if any(k in d_name for k in bt_keywords):
                        self.device_index = idx
                        self.device_name = d["name"]
                        logger.info(
                            f"🎧 Bluetooth mikrofon avtomatik aniqlandi: [{idx}] {self.device_name}"
                        )
                        return

            # 3. Tizim standarti
            default_in = sd.default.device[0]
            if default_in >= 0:
                self.device_index = default_in
                self.device_name = devices[default_in]["name"]
                logger.info(
                    f"Standart tizim mikrofoni tanlandi: [{default_in}] {self.device_name}"
                )
            else:
                self.device_index = None
                self.device_name = "Noma'lum"

        except Exception as e:
            logger.warning(f"Audio qurilmalarni qidirishda xato: {e}")
            self.device_index = None

    def record_and_transcribe(self) -> Optional[str]:
        """Bluetooth yoki USB mikrofondan inson ovozini yozib oladi.

        VAD (Voice Activity Detection) orqali inson gap boshlashini va
        to'xtaganini avtomatik sezadi, in-memory WAV orqali Groq Whisper ga
        yuboradi.
        """
        logger.info(
            f"[STT TINGLAMOQDA...] Mikrofon: {self.device_name} (Kutish: {self.timeout}s)..."
        )

        chunk_duration = 0.1  # 100 ms
        chunk_samples = int(self.sample_rate * chunk_duration)
        max_chunks = int(self.timeout / chunk_duration)
        silence_limit_chunks = int(self.silence_threshold / chunk_duration)

        recorded_chunks = []
        speech_started = False
        silence_chunks = 0

        try:
            with sd.InputStream(
                device=self.device_index,
                channels=1,
                samplerate=self.sample_rate,
                dtype="int16",
                blocksize=chunk_samples,
            ) as stream:

                for _ in range(max_chunks):
                    chunk, overflowed = stream.read(chunk_samples)
                    data = chunk.flatten()
                    rms = np.sqrt(np.mean(data.astype(float) ** 2))

                    if rms >= self.energy_threshold:
                        speech_started = True
                        silence_chunks = 0
                        recorded_chunks.append(data)
                    else:
                        if speech_started:
                            recorded_chunks.append(data)
                            silence_chunks += 1
                            # Agar inson gapirib bo'lib 1.5 soniya jim qolsa, yozishni to'xtatamiz
                            if silence_chunks >= silence_limit_chunks:
                                logger.info(
                                    "[STT] Inson gapi yakunlandi (Jimlik aniqlandi)."
                                )
                                break

            if not speech_started or not recorded_chunks:
                logger.info(
                    "Hech qanday gap eshitilmadi (Shovqin ostonasidan past)."
                )
                return None

            # Barcha audio bo'laklarini bitta int16 massivga birlashtirish
            full_audio = np.concatenate(recorded_chunks)

            # In-memory WAV baytlarini shakllantirish
            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)  # 16-bit
                wf.setframerate(self.sample_rate)
                wf.writeframes(full_audio.tobytes())
            wav_bytes = wav_buffer.getvalue()

            logger.info(
                f"[STT] Audio yozib olindi ({round(len(full_audio) / self.sample_rate, 1)}s, {len(wav_bytes)} bayt)."
            )
            t_start = time.time()

            # 1. GROQ WHISPER STT ORQALI TRANSKRIPSIYA
            if self.groq_client:
                try:
                    transcription = (
                        self.groq_client.audio.transcriptions.create(
                            file=("audio.wav", wav_bytes),
                            model=self.model,
                            language=self.language,
                            response_format="json",
                            temperature=0.0,
                        )
                    )
                    elapsed = round((time.time() - t_start) * 1000)
                    text = transcription.text.strip()
                    logger.info(
                        f"[STT MATN (Groq Whisper, {elapsed}ms)]: «{text}»"
                    )
                    return text.lower().strip()
                except Exception as e_groq:
                    logger.warning(
                        f"Groq Whisper xatosi ({e_groq}). Zaxiraga o'tiladi."
                    )

            # 2. ZAXIRA GOOGLE STT (WAV baytlari orqali)
            try:
                import speech_recognition as sr

                r = sr.Recognizer()
                with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
                    audio_data = r.record(source)
                text = r.recognize_google(audio_data, language=f"{self.language}-UZ")
                logger.info(f"[STT MATN (Google Fallback)]: «{text}»")
                return text.lower().strip()
            except Exception as e_fallback:
                logger.debug(f"Zaxira STT xatosi: {e_fallback}")
                return None

        except Exception as e:
            logger.error(f"Mikrofon orqali yozib olishda xatolik: {e}")
            return None
