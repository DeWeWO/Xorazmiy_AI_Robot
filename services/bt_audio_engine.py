"""XORAZMIY AI ROBOT - BLUETOOTH AUDIO ENGINE (`services/bt_audio_engine.py`)

ARCHITECTURE.md Section 3 talablariga 100% javob beruvchi dvigatel:
1. Bluetooth Keep-Alive Player (Continuous 0.001 silent stream + 450ms pre-padding).
2. Single Persistent Input Stream (Doimiy uzluksiz ochiq mikrofon + Ring Buffer).
3. Dinamik VAD (5.0s start timeout, 1.0s silence, 8.0s max).
"""

from __future__ import annotations

from collections import deque
import io
import logging
import math
import os
import re
import struct
import threading
import time
from typing import Callable, Optional
import wave

try:
    import numpy as np
except ImportError:
    np = None

try:
    import sounddevice as sd
except ImportError:
    sd = None

try:
    import pygame
except ImportError:
    pygame = None

import config

try:
    from voice.audio_devices import resolve_input_device, sync_linux_audio_system
except Exception:
    resolve_input_device = None
    sync_linux_audio_system = None

logger = logging.getLogger("BTAudioEngine")


def add_bluetooth_padding(wav_bytes: bytes, padding_ms: int = config.BLUETOOTH_PRE_PADDING_MS) -> bytes:
    """WAV audio buferi boshiga Bluetooth karnay uyg'onishi uchun sukut (silence)

    qo'shish.

    Bu orqali birinchi harf va bo'g'inlar 100% kesilmasdan, tiniq eshitiladi.
    """
    try:
        bio_in = io.BytesIO(wav_bytes)
        with wave.open(bio_in, "rb") as w_in:
            params = w_in.getparams()
            nchannels = params.nchannels
            sampwidth = params.sampwidth
            framerate = params.framerate
            nframes = w_in.getnframes()
            raw_audio = w_in.readframes(nframes)

        # 450ms sukut kadrlari soni
        silence_frames_count = int(framerate * (padding_ms / 1000.0))
        silence_data = b"\x00" * (silence_frames_count * nchannels * sampwidth)

        bio_out = io.BytesIO()
        with wave.open(bio_out, "wb") as w_out:
            w_out.setnchannels(nchannels)
            w_out.setsampwidth(sampwidth)
            w_out.setframerate(framerate)
            w_out.writeframes(silence_data + raw_audio)

        return bio_out.getvalue()
    except Exception as e:
        logger.debug(f"Audio pre-padding qo'shishda xatolik: {e}. Asl audio qaytariladi.")
        return wav_bytes


def clean_text_echo(text: str) -> str:
    """Matn darajasida o'z-ovozini filtrlash (Text-Level Echo Strip).

    Agar mikrofon 'Labbay, eshitaman!' yoki 'Xorazmiy' ni ham eshitib olgan bo'lsa,
    boshidagi bu so'zlarni regex bilan olib tashlab, sof buyruqni qoldiradi.
    """
    if not text:
        return ""
    # "Labbay", "eshitaman", "xorazmiy" so'zlarini boshidan tozalash
    pattern = r"^(labbay\s*,?\s*|eshitaman\s*,?\s*|xorazmiy\s*,?\s*|xarazmiy\s*,?\s*|harazmiy\s*,?\s*)+"
    cleaned = re.sub(pattern, "", text.strip(), flags=re.IGNORECASE)
    return cleaned.strip()


class BluetoothAudioEngine:
    """Bluetooth karnay va mikrofon uchun uzluksiz, uzilishlarsiz va

    kesilmasdan ishlovchi yaxlit audio dvigateli.
    """

    _instance: Optional[BluetoothAudioEngine] = None

    @classmethod
    def get_instance(cls) -> BluetoothAudioEngine:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.sample_rate = config.AUDIO_SAMPLE_RATE
        self.channels = 1
        self.dtype = "int16"
        self.chunk_size = 1024  # 64ms har bir kadr
        self.energy_threshold = config.VAD_ENERGY_THRESHOLD

        # Doimiy oqim holati
        self.is_running = False
        self._input_stream = None
        self._stream_thread = None

        # Pre-roll bufer (so'nggi 500ms audio)
        # 500ms / 64ms ~= 8 ta kadr
        self._pre_roll_frames = deque(maxlen=10)
        self._audio_lock = threading.Lock()

        # Buyruq yozish holati (Command Recording Buffer)
        self._is_recording_command = False
        self._command_frames = []
        self._recording_event = threading.Event()
        self._speech_detected = False
        self._last_speech_time = 0.0
        self._record_start_time = 0.0

        # Bluetooth Keep-Alive pleer
        self._init_pygame_mixer()
        self._start_keep_alive_carrier()

        # Doimiy mikrofon oqimini ochish
        self._start_persistent_mic_stream()

    def _init_pygame_mixer(self):
        """Pygame mikserini 1 marta ishga tushirish (hech qachon quit qilinmaydi)."""
        if pygame is None:
            logger.warning("pygame o'rnatilmagan. Audio pleer cheklangan bo'ladi.")
            return

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=2048)
            logger.info("🔊 [BT AUDIO] Pygame mixer muvaffaqiyatli ishga tushirildi.")
        except Exception as e:
            logger.warning(f"Pygame mixer yuklashda xatolik: {e}")

    def _start_keep_alive_carrier(self):
        """QOIDA 1: Bluetooth A2DP/HFP kanalini doimiy uyg'oq ushlab turuvchi

        eshitilmas signal (loops=-1, volume=0.001) fon oqimi.
        """
        if pygame is None or not pygame.mixer.get_init() or np is None:
            return

        def _carrier_worker():
            try:
                # 1 soniyalik deyarli eshitilmas (0.001) 40Hz past chastotali signal
                sr = 44100
                duration = 1.0
                t = np.linspace(0, duration, int(sr * duration), False)
                # 0.001 amplituda
                tone = np.sin(2 * np.pi * 40 * t) * 32.0  # Juda past
                tone_16 = tone.astype(np.int16)
                stereo = np.column_stack((tone_16, tone_16))

                # Sound obyektiga o'girish
                sound = pygame.sndarray.make_sound(stereo)
                sound.set_volume(0.001)

                # Channel 0 da cheksiz sikl
                channel_0 = pygame.mixer.Channel(0)
                channel_0.play(sound, loops=-1)
                logger.info("📡 [BT AUDIO] Bluetooth Keep-Alive fon oqimi ishga tushdi (Channel 0, loops=-1).")
            except Exception as e:
                logger.debug(f"Keep-alive oqimi ishga tushmadi: {e}")

        carrier_t = threading.Thread(target=_carrier_worker, daemon=True)
        carrier_t.start()

    def _start_persistent_mic_stream(self):
        """QOIDA 2: Single Persistent Input Stream.

        Mikrofon oqimi dastur yonganda 1 marta ochiladi va hech qachon yopilmaydi!
        Linux / PipeWire / Bluetooth / USB apparatida chastotani (16k, 48k, 44.1k)
        va to'g'ri qurilmani avtomatik kelishadi (Zero -9997 Error).
        """
        if sd is None:
            logger.warning("sounddevice o'rnatilmagan. Mikrofon mock rejimida ishlaydi.")
            return

        # 1. Linux PipeWire / PulseAudio tizimini sinxronlash
        if sync_linux_audio_system is not None:
            try:
                sync_linux_audio_system()
            except Exception as e:
                logger.debug(f"PipeWire sinxronlashda ogohlantirish: {e}")

        # 2. Qurilma nomzodlarini aniqlash
        device_candidates = []
        if resolve_input_device is not None:
            try:
                conf_dev = getattr(config, "AUDIO_INPUT_DEVICE", "")
                resolved_idx, resolved_name = resolve_input_device(conf_dev)
                if resolved_idx is not None:
                    device_candidates.append((resolved_idx, resolved_name))
            except Exception as e:
                logger.debug(f"resolve_input_device xatosi: {e}")

        try:
            all_devs = sd.query_devices()
            # Linux da "pulse" qurilmasini birinchi o'ringa qo'yish (PipeWire resampler)
            if os.name != "nt":
                for idx, d in enumerate(all_devs):
                    if d.get("max_input_channels", 0) > 0 and d.get("name", "").lower() == "pulse":
                        if not any(c[0] == idx for c in device_candidates):
                            device_candidates.insert(0, (idx, "pulse"))

            # Standart tizim qurilmasi
            try:
                def_in = sd.default.device[0]
                if def_in >= 0 and not any(c[0] == def_in for c in device_candidates):
                    device_candidates.append((def_in, "default"))
            except Exception:
                pass

            # Boshqa barcha kirish kanallari
            for idx, d in enumerate(all_devs):
                if d.get("max_input_channels", 0) > 0 and not any(c[0] == idx for c in device_candidates):
                    device_candidates.append((idx, d.get("name", f"device_{idx}")))
        except Exception as e:
            logger.warning(f"Audio qurilmalarni so'rashda xato: {e}")

        if not device_candidates:
            device_candidates.append((None, "System Default"))

        self.is_running = True

        def _audio_callback(indata, frames, time_info, status):
            if status:
                pass
            raw_bytes = indata.tobytes()

            # RMS energiyani hisoblash (16-bit PCM)
            if np is not None:
                data_arr = np.frombuffer(raw_bytes, dtype=np.int16)
                rms = float(np.sqrt(np.mean(np.square(data_arr.astype(np.float32)))))
            else:
                count = len(raw_bytes) // 2
                shorts = struct.unpack(f"<{count}h", raw_bytes)
                rms = math.sqrt(sum(s * s for s in shorts) / max(1, count))

            with self._audio_lock:
                self._pre_roll_frames.append(raw_bytes)

                if self._is_recording_command:
                    self._command_frames.append(raw_bytes)

                    now = time.time()
                    if rms >= self.energy_threshold:
                        self._speech_detected = True
                        self._last_speech_time = now

                    # 1. Start timeout tekshiruvi: Odam gap boshlamasa
                    if not self._speech_detected and (now - self._record_start_time > config.SPEECH_START_TIMEOUT):
                        self._is_recording_command = False
                        self._recording_event.set()

                    # 2. Silence timeout: Gapirib bo'lgach 1.0s jimlik bo'lsa
                    elif self._speech_detected and (now - self._last_speech_time > config.SILENCE_TIMEOUT):
                        self._is_recording_command = False
                        self._recording_event.set()

                    # 3. Max length: 8.0s limit
                    elif (now - self._record_start_time > config.MAX_COMMAND_LENGTH):
                        self._is_recording_command = False
                        self._recording_event.set()

        # 3. Chastota nomzodlari: 16kHz, 48kHz, 44.1kHz (Har qanday audio chipga 100% mos)
        sample_rates_to_try = [16000, 48000, 44100]

        opened = False
        for dev_idx, dev_name in device_candidates:
            for sr in sample_rates_to_try:
                try:
                    chunk_sz = int(sr * 0.064)  # ~64ms
                    stream = sd.InputStream(
                        device=dev_idx,
                        samplerate=sr,
                        channels=self.channels,
                        dtype=self.dtype,
                        blocksize=chunk_sz,
                        callback=_audio_callback,
                    )
                    stream.start()
                    self._input_stream = stream
                    self.sample_rate = sr
                    self.chunk_size = chunk_sz
                    self.input_device_index = dev_idx
                    self.input_device_name = dev_name
                    opened = True
                    logger.info(
                        f"🎤 [BT AUDIO] Doimiy uzluksiz mikrofon ochildi: "
                        f"[{dev_idx}] {dev_name} ({sr} Hz, Ring-Buffer faol)."
                    )
                    break
                except Exception as e_open:
                    logger.debug(f"Device [{dev_idx}] {dev_name} at {sr}Hz ochilmadi: {e_open}")
                    continue
            if opened:
                break

        if not opened:
            logger.error("❌ [BT AUDIO] Hech bir mikrofon qurilmasi ochilmadi! Qurilmalar ulanishini tekshiring.")

    def start_command_recording(self) -> io.BytesIO:
        """'Xorazmiy' aytilgan lahzadanoq buyruq yozishni boshlash (0ms kutish!).

        Parallel 'Labbay, eshitaman!' yangrayotgan paytda ham mikrofon ochiq
        turadi.
        """
        # Agar stream ochiq bo'lmasa, qayta ochishga urinish
        if self._input_stream is None:
            self._start_persistent_mic_stream()

        with self._audio_lock:
            self._command_frames = list(self._pre_roll_frames)  # 500ms pre-roll qo'shiladi
            self._speech_detected = False
            self._record_start_time = time.time()
            self._last_speech_time = time.time()
            self._is_recording_command = True
            self._recording_event.clear()

        logger.info("🎙️ [BT AUDIO] Buyruq yozish darhol boshlandi (Pre-roll bilan, 0ms kechikish).")

        # Dinamik VAD tugashini kutish
        # Maksimal 8.5 soniya kutamiz
        self._recording_event.wait(timeout=config.MAX_COMMAND_LENGTH + 0.5)

        with self._audio_lock:
            self._is_recording_command = False
            captured_bytes = b"".join(self._command_frames)

        # In-memory WAV BytesIO ga o'girish
        wav_io = io.BytesIO()
        with wave.open(wav_io, "wb") as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(2)  # 16-bit
            wf.setframerate(self.sample_rate)
            wf.writeframes(captured_bytes)
        wav_io.seek(0)

        duration = len(captured_bytes) / (self.sample_rate * 2) if self.sample_rate > 0 else 0
        logger.info(f"🎙️ [BT AUDIO] Buyruq yozib olindi: {duration:.2f} soniya ({len(captured_bytes)} bayt, {self.sample_rate}Hz).")
        return wav_io

    def play_wav_bytes(self, wav_bytes: bytes, wait_complete: bool = True):
        """WAV audio baytlarini 450ms pre-padding bilan Bluetooth orqali ijro

        etish.
        """
        if not wav_bytes:
            return

        # 450ms Bluetooth uyg'onish sukuti qo'shish
        padded_wav = add_bluetooth_padding(wav_bytes, config.BLUETOOTH_PRE_PADDING_MS)

        if pygame and pygame.mixer.get_init():
            try:
                bio = io.BytesIO(padded_wav)
                sound = pygame.mixer.Sound(bio)
                # Channel 1 da yangratamiz (Channel 0 da keep-alive turadi)
                chan = pygame.mixer.Channel(1)
                chan.play(sound)
                if wait_complete:
                    while chan.get_busy():
                        time.sleep(0.02)
                return
            except Exception as e:
                logger.debug(f"Pygame orqali ijroda xatolik: {e}. Zaxiraga o'tiladi.")

        # Zaxira: sounddevice
        if sd:
            try:
                bio = io.BytesIO(padded_wav)
                with wave.open(bio, "rb") as wf:
                    sr = wf.getframerate()
                    frames = wf.readframes(wf.getnframes())
                    data = np.frombuffer(frames, dtype=np.int16)
                sd.play(data, sr)
                if wait_complete:
                    sd.wait()
            except Exception as e_sd:
                logger.warning(f"Sounddevice ijro xatosi: {e_sd}")

    def play_cached_file(self, filename: str, wait_complete: bool = True):
        """assets/audio_cache/ papkasidagi tayyor faylni 0.01s da ijro etish."""
        file_path = config.AUDIO_CACHE_DIR / filename
        if not file_path.exists():
            logger.warning(f"Kesh audiosi topilmadi: {file_path}")
            return False

        try:
            with open(file_path, "rb") as f:
                wav_data = f.read()
            self.play_wav_bytes(wav_data, wait_complete=wait_complete)
            return True
        except Exception as e:
            logger.error(f"Kesh faylini ijro etishda xato ({filename}): {e}")
            return False

    def close(self):
        """Resurslarni xavfsiz tozalash."""
        self.is_running = False
        self._is_recording_command = False
        self._recording_event.set()
        if self._input_stream:
            try:
                self._input_stream.stop()
                self._input_stream.close()
            except Exception:
                pass
            self._input_stream = None
        logger.info("Bluetooth Audio Engine to'xtatildi.")
