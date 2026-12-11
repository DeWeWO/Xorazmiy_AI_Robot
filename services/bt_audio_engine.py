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
import queue
import re
import shutil
import struct
import subprocess
import threading
import time
from typing import Callable, Optional
import wave

try:
    import numpy as np
except ImportError:
    np = None

_sounddevice_import_error = None
try:
    import sounddevice as sd
except (ImportError, OSError) as exc:
    sd = None
    _sounddevice_import_error = exc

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
if _sounddevice_import_error is not None:
    logger.error(
        "sounddevice/PortAudio yuklanmadi; audio engine qolgan qismlarni ishga tushiradi, "
        "mikrofon esa mavjud bo'lmaydi: %s",
        _sounddevice_import_error,
    )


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
    boshidagi bu so'zlarni va tinish belgilarini olib tashlab, sof buyruqni qoldiradi.
    """
    if not text:
        return ""
    # Kirish so'zlari va har qanday tinish belgilari (!, ,, ., :, -, ?)
    pattern = r"^([,\s!?:.-]*(labbay|eshitaman|xorazmiy|xarazmiy|harazmiy|horazmiy|al-xorazmiy|al\s+xorazmiy)[,\s!?:.-]*)+"
    cleaned = re.sub(pattern, "", text.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"^[,\s!?:.-]+", "", cleaned)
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
        self.is_running = True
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

        # Kalit so'z ("XORAZMIY") fon detektori (Doimiy oqim ustida)
        self.is_listening_for_wake = True
        self.on_wake_detected: Optional[Callable[[Optional[str]], None]] = None
        self._stt_service = None
        self._wake_queue = queue.Queue(maxsize=3)
        self._wake_candidate_frames = []
        self._wake_in_speech = False
        self._wake_speech_start = 0.0
        self._wake_last_speech = 0.0
        self._wake_speech_chunks_count = 0
        self._last_wake_trigger_time = 0.0
        self._last_voice_log_time = 0.0

        # Bluetooth Keep-Alive pleer
        self._init_pygame_mixer()
        self._start_keep_alive_carrier()

        # Doimiy mikrofon oqimini ochish
        self._start_persistent_mic_stream()

        self._bt_reconnect_thread = threading.Thread(
            target=self._bluetooth_reconnect_loop,
            name="bluetooth-reconnect",
            daemon=True,
        )
        self._bt_reconnect_thread.start()

        # Bluetooth/USB audio devices can appear after the desktop session starts.
        # Retry until a capture device is available instead of permanently losing wake input.
        self._mic_retry_thread = threading.Thread(
            target=self._mic_reconnect_loop,
            name="microphone-retry",
            daemon=True,
        )
        self._mic_retry_thread.start()

        # Fondagi kalit so'z tahlilchi oqimini ishga tushirish
        self._wake_thread = threading.Thread(target=self._wake_worker, daemon=True)
        self._wake_thread.start()

    def _bluetooth_reconnect_loop(self):
        """Reconnect the configured, already-paired Bluetooth audio device."""
        mac = getattr(config, "AUDIO_BLUETOOTH_MAC", "").strip()
        if not mac or os.name == "nt":
            return
        bluetoothctl = shutil.which("bluetoothctl")
        if not bluetoothctl:
            logger.warning("bluetoothctl topilmadi; Bluetooth audio avtomatik ulanmaydi.")
            return

        while self.is_running:
            try:
                info = subprocess.run(
                    [bluetoothctl, "info", mac],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                if "Connected: yes" in info.stdout:
                    time.sleep(30.0)
                    continue
            except Exception as e:
                logger.debug(f"Bluetooth holatini tekshirishda xato: {e}")

            try:
                result = subprocess.run(
                    [bluetoothctl, "connect", mac],
                    capture_output=True,
                    text=True,
                    timeout=12,
                    check=False,
                )
                if result.returncode == 0:
                    logger.info(f"🔊 [BT AUDIO] Konfiguratsiyadagi qurilma ulandi: {mac}")
                else:
                    logger.info("🔊 [BT AUDIO] Bluetooth qurilmasi hozircha mavjud emas; keyin qayta uriniladi.")
            except subprocess.TimeoutExpired:
                logger.info("🔊 [BT AUDIO] Bluetooth ulanishi vaqt tugadi; keyin qayta uriniladi.")
            except Exception as e:
                logger.debug(f"Bluetooth ulanish xatosi: {e}")

            time.sleep(30.0)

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
        if self._input_stream is not None:
            try:
                if self._input_stream.active:
                    return
            except Exception:
                pass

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

                elif self.is_listening_for_wake:
                    now = time.time()
                    if rms >= self.energy_threshold:
                        if not self._wake_in_speech:
                            self._wake_in_speech = True
                            self._wake_speech_start = now
                            self._wake_speech_chunks_count = 0
                            # Pre-roll kadrlarini (oxirgi ~500ms) qo'shish
                            self._wake_candidate_frames = list(self._pre_roll_frames)
                            if (now - self._last_voice_log_time) > 2.0:
                                self._last_voice_log_time = now
                                logger.info(f"🎙️ [VOICE DETECTED]: Tovush aniqlandi (RMS: {rms:.1f} >= {self.energy_threshold:.1f})...")

                        self._wake_candidate_frames.append(raw_bytes)
                        self._wake_last_speech = now
                        self._wake_speech_chunks_count += 1

                        # Agar to'xtovsiz 3 soniyadan oshiq gapirsa, xavfsiz bo'lish
                        if (now - self._wake_speech_start) > 3.0:
                            self._wake_in_speech = False
                            snippet = b"".join(self._wake_candidate_frames)
                            self._wake_candidate_frames = []
                            self._enqueue_wake_snippet(snippet)
                    else:
                        if self._wake_in_speech:
                            self._wake_candidate_frames.append(raw_bytes)
                            silence_dur = now - self._wake_last_speech
                            speech_dur = now - self._wake_speech_start
                            # 0.35s sukut bo'lganda gap bo'lagi tugagan deb hisoblash
                            if silence_dur >= 0.35 or speech_dur >= 2.5:
                                self._wake_in_speech = False
                                if self._wake_speech_chunks_count >= 2 and speech_dur >= 0.25:
                                    snippet = b"".join(self._wake_candidate_frames)
                                    self._enqueue_wake_snippet(snippet)
                                self._wake_candidate_frames = []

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

    def _mic_reconnect_loop(self):
        """PipeWire yoki mikrofon keyinroq paydo bo'lsa, yozuv oqimini qayta ochadi."""
        while self.is_running:
            time.sleep(10.0)
            if not self.is_running or sd is None:
                return

            stream = self._input_stream
            if stream is not None:
                try:
                    if stream.active:
                        continue
                except Exception:
                    pass
                try:
                    stream.close()
                except Exception:
                    pass
                self._input_stream = None

            logger.info("🎤 [BT AUDIO] Mikrofon qurilmasi qayta tekshirilmoqda...")
            self._start_persistent_mic_stream()

    def start_command_recording(self) -> io.BytesIO:
        """'Xorazmiy' aytilgan lahzadanoq buyruq yozishni boshlash (0ms kutish!).

        Parallel 'Labbay, eshitaman!' yangrayotgan paytda ham mikrofon ochiq
        turadi.
        """
        # Agar stream ochiq bo'lmasa, qayta ochishga urinish
        if self._input_stream is None:
            self._start_persistent_mic_stream()

        with self._audio_lock:
            self.is_listening_for_wake = False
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

    def _enqueue_wake_snippet(self, snippet: bytes):
        """Uyg'onish ehtimoli bo'lgan audio bo'lagini navbatga qo'yish."""
        if not snippet or len(snippet) < (self.sample_rate * 0.4):  # < 0.2s
            return
        # Navbat to'lib qolmasligi uchun eskisini chiqarib tashlash
        while not self._wake_queue.empty():
            try:
                self._wake_queue.get_nowait()
            except Exception:
                break
        try:
            self._wake_queue.put_nowait(snippet)
        except Exception:
            pass

    def set_stt_service(self, stt_service):
        """STT servisini kalit so'z tekshiruvi uchun ulash."""
        self._stt_service = stt_service

    def pause_wake_listening(self):
        """Muloqot yoki javob berish paytida kalit so'z qidirishni to'xtatib turish."""
        with self._audio_lock:
            self.is_listening_for_wake = False
            self._wake_candidate_frames = []
            self._wake_in_speech = False
            self._wake_speech_chunks_count = 0
            while not self._wake_queue.empty():
                try:
                    self._wake_queue.get_nowait()
                except Exception:
                    break

    def resume_wake_listening(self):
        """Muloqot yakunlangach, yana kalit so'zni tinglashni davom ettirish."""
        with self._audio_lock:
            self._wake_candidate_frames = []
            self._wake_in_speech = False
            self._wake_speech_chunks_count = 0
            while not self._wake_queue.empty():
                try:
                    self._wake_queue.get_nowait()
                except Exception:
                    break
            self.is_listening_for_wake = True
        logger.info("👂 [BT AUDIO] Mikrofon 'Xorazmiy' kalit so'zini kutish rejimiga o'tdi.")

    def _wake_worker(self):
        """Fondagi oqim: Mikrofon qabul qilgan tovush bo'laklarida 'Xorazmiy' kalit so'zini qidiradi."""
        while self.is_running:
            try:
                snippet_bytes = self._wake_queue.get(timeout=0.5)
            except Exception:
                continue

            if not self.is_listening_for_wake or self._is_recording_command:
                continue

            now = time.time()
            if now - self._last_wake_trigger_time < 2.0:
                continue

            if not self._stt_service:
                continue

            try:
                wav_io = io.BytesIO()
                with wave.open(wav_io, "wb") as wf:
                    wf.setnchannels(self.channels)
                    wf.setsampwidth(2)
                    wf.setframerate(self.sample_rate)
                    wf.writeframes(snippet_bytes)
                wav_io.seek(0)

                raw_text = self._stt_service.transcribe_raw(wav_io)
                if not raw_text:
                    continue

                text_lower = raw_text.lower().strip()
                logger.debug(f"🎙️ [WAKE CHECK]: «{text_lower}»")

                # Kalit so'z mavjudligini tekshirish
                matched_word = None
                for w in config.WAKE_WORDS:
                    if w in text_lower:
                        matched_word = w
                        break

                if matched_word:
                    self._last_wake_trigger_time = time.time()
                    self.pause_wake_listening()

                    # Bir nafasda gapirilgan bo'lsa, sof buyruqni ajratib olish
                    clean_cmd = clean_text_echo(text_lower)
                    logger.info(
                        f"🎯 [WAKE DETECTED] Mikrofonda 'XORAZMIY' eshitildi! "
                        f"(Moslik: '{matched_word}', Asl: «{raw_text}», Buyruq: «{clean_cmd}»)"
                    )
                    if self.on_wake_detected:
                        self.on_wake_detected(clean_cmd if clean_cmd else None)
            except Exception as e:
                logger.debug(f"Wake tahlilda xatolik: {e}")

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
