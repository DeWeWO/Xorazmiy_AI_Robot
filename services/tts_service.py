"""XORAZMIY AI ROBOT - TTS SERVICE (`services/tts_service.py`)

ARCHITECTURE.md Section 4.2 talablariga muvofiq:
1. Tayyor Audio Kesh (assets/audio_cache/):
   - "wakeup.wav", "checking_cam.wav", "gas_alert.wav", maktab ssenariylari
   - 450ms Bluetooth wake-padding bilan oldindan tayyorlangan
   - Internet kutmasdan 0.01s ichida yangraydi!
2. In-Memory Edge-TTS sintezi (uz-UZ-MadinaNeural, rate="+10%"):
   - Diskka yozilmasdan (RAM / BytesIO)
   - 450ms silence padding qo'shilib, darhol Bluetooth Keep-Alive mikseriga uzatiladi.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import io
import logging
import os
import threading
import time
from typing import Dict, Optional
import wave

import config
from services.bt_audio_engine import BluetoothAudioEngine, add_bluetooth_padding

logger = logging.getLogger("TTSService")

try:
    import edge_tts
except ImportError:
    edge_tts = None


class TTSService:
    """Tezkor in-memory va keshli matnni ovozga aylantirish xizmati."""

    def __init__(self, voice: Optional[str] = None):
        self.voice = voice or config.TTS_VOICE
        self.rate = config.TTS_RATE
        self.pitch = config.TTS_PITCH
        self.bt_engine = BluetoothAudioEngine.get_instance()
        self._executor = ThreadPoolExecutor(max_workers=2)
        self._lock = threading.Lock()

        # Audio kesh katalogini tekshirish
        config.AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)

        # Standart tayyor audio keshlarini tekshirish / yaratish
        self._ensure_prewarmed_cache()

    def _is_dummy_placeholder(self, file_path) -> bool:
        """Eski sinov (sine-wave signal) fayli ekanligini tekshirish."""
        try:
            p = str(file_path)
            if not os.path.exists(p):
                return False
            with wave.open(p, "rb") as wf:
                if wf.getnframes() == 24000 and wf.getframerate() == 16000:
                    return True
        except Exception:
            pass
        return False

    def _ensure_prewarmed_cache(self):
        """Barcha asosiy ssenariy audiolari mavjudligini tekshirish,
        bo'lmasa fon rejimida generatsiya qilish.
        """
        essential_files = {
            "checking_cam.wav": "Hozir ko'raman...",
            "gas_alert.wav": "Diqqat! Havoda zararli gaz yoki is gazi aniqlandi! Ehtiyot bo'ling!",
        }
        for sc_key, sc_val in config.FIXED_SCENARIOS.items():
            essential_files[sc_val["audio_file"]] = sc_val["response_text"]

        def _worker():
            for fname, text in essential_files.items():
                fpath = config.AUDIO_CACHE_DIR / fname
                # Agar fayl yo'q bo'lsa yoki eski dummy sine-wave bo'lsa, haqiqiy ovoz bilan yangilaymiz
                if not fpath.exists() or self._is_dummy_placeholder(fpath):
                    logger.info(f"⏳ [TTS KESH] '{fname}' haqiqiy ovoz bilan tayyorlanmoqda...")
                    wav_data = self._synthesize_wav_sync(text)
                    if wav_data and wav_data[:4] == b"RIFF":
                        # 450ms Bluetooth uyg'onish sukuti bilan saqlash
                        padded_wav = add_bluetooth_padding(wav_data, config.BLUETOOTH_PRE_PADDING_MS)
                        try:
                            with open(fpath, "wb") as f:
                                f.write(padded_wav)
                            logger.info(f"✅ [TTS KESH] '{fname}' saqlandi (0.01s instant play).")
                        except Exception as e:
                            logger.warning(f"Kesh faylini saqlashda xato: {e}")

        threading.Thread(target=_worker, daemon=True).start()

    def _synthesize_wav_sync(self, text: str) -> Optional[bytes]:
        """Edge-TTS orqali matnni sinxron MP3 -> WAV ga o'girish."""
        if not edge_tts:
            logger.warning("edge_tts o'rnatilmagan.")
            return None

        clean_text = text.replace("*", "").replace("#", "").strip()
        if not clean_text:
            return None

        async def _async_gen():
            voices_to_try = [self.voice, config.TTS_VOICE_ALT]
            for v in voices_to_try:
                try:
                    communicate = edge_tts.Communicate(
                        clean_text, voice=v, rate=self.rate, pitch=self.pitch
                    )
                    mp3_bytes = io.BytesIO()
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            mp3_bytes.write(chunk["data"])
                    mp3_data = mp3_bytes.getvalue()
                    if mp3_data:
                        return mp3_data
                except Exception as e:
                    logger.debug(f"Ovoz ({v}) sintezida xato: {e}")
            return None

        try:
            loop = asyncio.new_event_loop()
            mp3_data = loop.run_until_complete(_async_gen())
            loop.close()

            if not mp3_data:
                return None

            # MP3 ni xotiraning o'zida WAV ga o'girish
            import subprocess
            import shutil

            ffmpeg_bin = shutil.which("ffmpeg")
            if ffmpeg_bin:
                proc = subprocess.Popen(
                    [
                        ffmpeg_bin,
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-i",
                        "pipe:0",
                        "-f",
                        "wav",
                        "-acodec",
                        "pcm_s16le",
                        "-ac",
                        "1",
                        "-ar",
                        "16000",
                        "pipe:1",
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                )
                wav_out, _ = proc.communicate(input=mp3_data)
                return wav_out
            else:
                return mp3_data
        except Exception as e:
            logger.error(f"TTS sintez xatoligi: {e}")
            return None

    def play_cached(self, filename: str, wait_complete: bool = True) -> bool:
        """Keshdagi audio faylni darhol (0.01s da) ijro etish."""
        fpath = config.AUDIO_CACHE_DIR / filename
        if not fpath.exists():
            return False
        # Agar fayl eski dummy sine-wave bo'lsa, uni o'ynatmasdan False qaytaramiz (TTS jonli sintez qiladi)
        if self._is_dummy_placeholder(fpath):
            return False
        return self.bt_engine.play_cached_file(filename, wait_complete=wait_complete)

    def speak(self, text: str, wait_complete: bool = True):
        """Matnni tezkor sintez qilib, 450ms pre-padding bilan Bluetooth orqali o'qish."""
        if not text:
            return

        with self._lock:
            t0 = time.time()
            wav_bytes = self._synthesize_wav_sync(text)
            if not wav_bytes:
                logger.warning("TTS audio baytlari hosil bo'lmadi.")
                return

            elapsed_synth = round((time.time() - t0) * 1000, 1)
            logger.info(f"🔊 [TTS {elapsed_synth}ms]: «{text}» ijro etilmoqda...")

            # 450ms pre-padding va Bluetooth orqali ijro
            self.bt_engine.play_wav_bytes(wav_bytes, wait_complete=wait_complete)

    def speak_wakeup(self, wait_complete: bool = True):
        """Foydalanuvchi talabi: Uyg'onganda ortiqcha signal yoki ovoz chiqarilmaydi (No-op)."""
        pass

    def speak_checking_cam(self, wait_complete: bool = False):
        """'Hozir ko'raman...' ni 0.01s keshdan yangratish."""
        if not self.play_cached("checking_cam.wav", wait_complete=wait_complete):
            self.speak("Hozir ko'raman...", wait_complete=wait_complete)

    def speak_gas_alert(self, wait_complete: bool = True):
        """Is gazi trevoga ogohlantirishini 0.01s keshdan yangratish."""
        if not self.play_cached("gas_alert.wav", wait_complete=wait_complete):
            self.speak(
                "Diqqat! Havoda zararli gaz yoki is gazi aniqlandi!",
                wait_complete=wait_complete,
            )

