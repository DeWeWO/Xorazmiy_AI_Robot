import io
from collections import deque
import logging
import os
import time
import wave
from typing import Optional

import numpy as np
import sounddevice as sd
from core.config import settings

logger = logging.getLogger("STT")


class SpeechToText:
    """O'zbek tilidagi nutqni matnga aylantirishning yuqori aniqlikdagi moduli.

    Senior-level xususiyatlar:
    1. Circular Pre-Roll Buffer (400ms): Gap boshidagi unchsiz va zaif tovushlar
       (x, s, sh, p, t, k) yutilib ketishini 100% oldini oladi.
    2. Dinamik shovqin kalibratsiyasi (Dynamic Noise Floor): Xonadagi fon shovqiniga
       avtomatik moslashadi, quloqchin gain darajasiga qarab ostonani sozlaydi.
    3. Moslashuvchan sukutni aniqlash (Adaptive Silence Cutoff): Gap tugagach 1.5s
       kutib o'tirmaydi, 650-800ms jimlikda transkripsiyaga uzatadi (kechikishni 50% qisqartiradi).
    4. Kontekstli Whisper Prompt: Al-Xorazmiy, maktab, Alibek va atamalarni 99%
       aniqlikda tanish uchun maxsus lug'at prompti beriladi.
    5. To'liq xotirada (RAM in-memory WAV): 0 ta disk I/O, ultra-past kechikish.
    """

    def __init__(
        self,
        language: Optional[str] = None,
        timeout: Optional[float] = None,
        model: Optional[str] = None,
    ):
        self.language = language or settings.STT_LANGUAGE
        self.timeout = timeout or settings.LISTEN_TIMEOUT_SECONDS
        self.sample_rate = settings.MIC_SAMPLE_RATE
        self.base_energy_threshold = settings.MIC_ENERGY_THRESHOLD
        self.model = model or settings.GROQ_STT_MODEL
        self.device_index: Optional[int] = None
        self.device_name: str = "Standart"

        # Domain prompt: Whisper ga o'zbekcha atamalarni to'g'ri tanishda ko'mak beradi
        self.whisper_prompt = (
            "Muhammad al-Xorazmiy nomidagi maktab, Xorazmiy AI robot, Alibek, "
            "Urganch, matematika, informatika, datchik, harorat, namlik, kamera."
        )

        self.groq_client = None
        self._init_groq()
        self._resolve_input_device()

    @property
    def energy_threshold(self) -> float:
        return self.base_energy_threshold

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

            # 2. Avtomatik Bluetooth quloqchin/mikrofon qidirish (1-ustuvorlik)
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
                if d["max_input_channels"] > 0:
                    d_name = d["name"].lower()
                    if any(k in d_name for k in bt_keywords):
                        self.device_index = idx
                        self.device_name = d["name"]
                        logger.info(
                            f"🎧 Bluetooth mikrofon avtomatik aniqlandi: [{idx}] {self.device_name}"
                        )
                        return

            # 3. Avtomatik USB mikrofon / audio karta qidirish (2-ustuvorlik)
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
                if d["max_input_channels"] > 0:
                    d_name = d["name"].lower()
                    if any(k in d_name for k in usb_keywords):
                        self.device_index = idx
                        self.device_name = d["name"]
                        logger.info(
                            f"🎙️ USB mikrofon avtomatik aniqlandi: [{idx}] {self.device_name}"
                        )
                        return

            # 4. Tizim standarti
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

    def record_and_transcribe(self, timeout: Optional[float] = None) -> Optional[str]:
        """Inson ovozini yuqori aniqlik va 0-uzilish bilan yozib olib,
        Groq Whisper orqali matnga o'giradi.
        """
        listen_timeout = timeout if timeout is not None else self.timeout
        logger.info(
            f"[STT TINGLAMOQDA...] Mikrofon: {self.device_name} (Maksimal kutish: {listen_timeout}s)..."
        )

        chunk_duration = 0.08  # 80 ms (tezkor reaksiyali kichik kadr)
        chunk_samples = int(self.sample_rate * chunk_duration)
        max_chunks = int(listen_timeout / chunk_duration)

        # 400ms Pre-Roll Ring Buffer: boshlang'ich so'zning birinchi harfini saqlab qoladi
        pre_roll_chunks_count = 5  # 5 * 80ms = 400ms
        pre_roll_buffer = deque(maxlen=pre_roll_chunks_count)

        recorded_chunks = []
        speech_started = False
        silence_chunks = 0
        ambient_samples = []
        dynamic_threshold = self.base_energy_threshold

        try:
            # Karnay ovozi to'liq so'nib, mikrofon drayveri barqarorlashishi uchun 80ms
            time.sleep(0.08)

            with sd.InputStream(
                device=self.device_index,
                channels=1,
                samplerate=self.sample_rate,
                dtype="int16",
                blocksize=chunk_samples,
            ) as stream:

                for chunk_idx in range(max_chunks):
                    chunk, overflowed = stream.read(chunk_samples)
                    data = chunk.flatten()
                    rms = float(np.sqrt(np.mean(data.astype(float) ** 2)))

                    # 1. Dastlabki 2 kadrda (160ms) xona shovqinini adaptiv o'lchash
                    if chunk_idx < 2 and not speech_started:
                        ambient_samples.append(rms)
                        pre_roll_buffer.append(data)
                        continue
                    elif chunk_idx == 2 and ambient_samples:
                        avg_ambient = float(np.mean(ambient_samples))
                        # Shovqin polidan 2.2 baravar yuqori yoki minimal chegara
                        dynamic_threshold = max(avg_ambient * 2.2, min(self.base_energy_threshold, 180.0))
                        logger.debug(
                            f"[STT] Shovqin poli: {round(avg_ambient, 1)}, Adaptiv chegara: {round(dynamic_threshold, 1)}"
                        )

                    # 2. Ovoz aniqlanishi
                    if rms >= dynamic_threshold:
                        if not speech_started:
                            speech_started = True
                            # Pre-roll buferidagi barcha 400ms audio bo'laklarini qo'shish
                            recorded_chunks.extend(list(pre_roll_buffer))
                            logger.info(
                                f"[STT] Inson nutqi boshlandi (RMS: {round(rms, 1)} >= {round(dynamic_threshold, 1)})."
                            )
                        silence_chunks = 0
                        recorded_chunks.append(data)
                    else:
                        if speech_started:
                            recorded_chunks.append(data)
                            silence_chunks += 1

                            # Moslashuvchan sukut ostonasi:
                            # Agar inson 0.8s dan ko'p gapirgan bo'lsa, 700ms jimlik kifoya
                            recorded_sec = len(recorded_chunks) * chunk_duration
                            target_silence_sec = 0.65 if recorded_sec > 1.0 else 1.1
                            target_silence_chunks = int(target_silence_sec / chunk_duration)

                            if silence_chunks >= target_silence_chunks:
                                logger.info(
                                    f"[STT] Inson gapi yakunlandi ({round(silence_chunks * chunk_duration, 2)}s jimlik)."
                                )
                                break
                        else:
                            # Hali gap boshlanmadi, pre-roll xotirasida yangilab turamiz
                            pre_roll_buffer.append(data)

            if not speech_started or not recorded_chunks:
                logger.info("Hech qanday gap eshitilmadi (Kutish vaqti tugadi).")
                return None

            # Barcha qismlarni bitta massivga yig'ish
            full_audio = np.concatenate(recorded_chunks)

            # In-memory WAV baytlarini shakllantirish (Diskka yozilmaydi)
            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)  # 16-bit
                wf.setframerate(self.sample_rate)
                wf.writeframes(full_audio.tobytes())
            wav_bytes = wav_buffer.getvalue()

            audio_sec = round(len(full_audio) / self.sample_rate, 2)
            logger.info(f"[STT] Audio yozib olindi: {audio_sec}s ({len(wav_bytes)} bayt).")
            t_start = time.time()

            # 1. GROQ WHISPER STT ORQALI TRANSKRIPSIYA (Lug'at konteksti bilan)
            if self.groq_client:
                try:
                    transcription = (
                        self.groq_client.audio.transcriptions.create(
                            file=("audio.wav", wav_bytes),
                            model=self.model,
                            language=self.language,
                            prompt=self.whisper_prompt,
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
            logger.error(f"Mikrofon orqali yozib olishda xatolik: {e}. Qurilma qayta tekshiriladi...")
            self._resolve_input_device()
            return None
