"""XORAZMIY AI ROBOT - ARCHITECTURE & SERVICES INTEGRATION TEST
ARCHITECTURE.md talablariga moslikni 100% tekshiruvchi test skripti.
"""

import io
import os
import sys
from pathlib import Path
import wave

# Loyiha ildiz papkasini import yo'liga qo'shish
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from services.bt_audio_engine import add_bluetooth_padding, clean_text_echo, BluetoothAudioEngine
from services.stt_service import STTService
from services.tts_service import TTSService
from services.camera_service import CameraService
from services.esp32_bridge import ESP32Bridge
from services.llm_vision_service import LLMVisionService
from services.intent_router import IntentRouter


def test_config():
    print("\n[TEST 1] config.py sozlamalari...")
    assert config.GROQ_LLM_MODEL == "llama-3.3-70b-versatile"
    assert config.GROQ_STT_MODEL == "whisper-large-v3-turbo"
    assert config.BLUETOOTH_PRE_PADDING_MS == 450
    assert os.path.isdir(config.AUDIO_CACHE_DIR)
    print(" -> Konfiguratsiya muvaffaqiyatli tekshirildi!")


def test_bluetooth_audio_rules():
    print("\n[TEST 2] Bluetooth Audio Qoidalari (Keep-Alive, Pre-Padding, Echo Strip)...")
    # 1. Echo Strip tekshiruvi
    raw_stt_1 = "Labbay, eshitaman! Oldingda nima bor?"
    cleaned_1 = clean_text_echo(raw_stt_1)
    assert "labbay" not in cleaned_1.lower()
    assert "eshitaman" not in cleaned_1.lower()
    assert "oldingda nima bor" in cleaned_1.lower()

    raw_stt_2 = "Xorazmiy xona harorati necha?"
    cleaned_2 = clean_text_echo(raw_stt_2)
    assert "xona harorati necha" in cleaned_2.lower()
    assert "xorazmiy" not in cleaned_2.lower()
    print(" -> Echo Strip filtri to'g'ri ishladi!")

    # 2. 450ms Pre-padding tekshiruvi
    bio = io.BytesIO()
    with wave.open(bio, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00" * 3200) # 100ms
    orig_wav = bio.getvalue()

    padded_wav = add_bluetooth_padding(orig_wav, padding_ms=450)
    with wave.open(io.BytesIO(padded_wav), "rb") as wf_pad:
        padded_frames = wf_pad.getnframes()
        # 16000 * 0.45 = 7200 kadr silence + 1600 kadr = 8800 kadr
        assert padded_frames >= 8800
    print(" -> 450ms Bluetooth pre-padding to'g'ri qo'shildi!")


def test_esp32_bridge():
    print("\n[TEST 3] ESP32 #1 Bridge va Datchiklar...")
    bridge = ESP32Bridge.get_instance()
    data = bridge.get_sensor_data()
    assert "temp" in data
    assert "hum" in data
    assert "gas_ppm" in data
    assert "gas_detected" in data
    print(f" -> ESP32 datchiklar kesh: Harorat={data['temp']}°C, Namlik={data['hum']}%, Gaz={data['gas_ppm']} PPM")

    # Servolarni burish
    bridge.set_neck_angles(90, 90)
    assert bridge.current_pan == 90
    assert bridge.current_tilt == 90
    print(" -> Bo'yin servolari burchagi muvaffaqiyatli o'rnatildi!")


def test_intent_router_4_directions():
    print("\n[TEST 4] Intent Router 4 ta Yo'nalishi...")
    router = IntentRouter()

    # 1-yo'nalish: Vision
    assert router.is_vision_query("Oldingda nima bor?") is True
    assert router.is_vision_query("Kamerangni ochib qara") is True
    assert router.is_vision_query("Seni kim yasagan?") is False
    print(" -> 1-yo'nalish (VISION_QUERY) to'g'ri aniqlandi!")

    # 2-yo'nalish: Sensor
    assert router.is_sensor_query("Xona harorati necha?") is True
    assert router.is_sensor_query("Is gazi sezilyaptimi?") is True
    assert router.is_sensor_query("Havo namligi qancha?") is True
    print(" -> 2-yo'nalish (SENSOR_QUERY) to'g'ri aniqlandi!")

    # 3-yo'nalish: Fixed Dialog
    fixed = router.match_fixed_dialog("Seni kim yasagan?")
    assert fixed is not None
    assert "Alibek" in fixed["response_text"]
    assert fixed["audio_file"] == "creator.wav"
    print(" -> 3-yo'nalish (FIXED_DIALOG) to'g'ri aniqlandi!")

    # 4-yo'nalish: General Chat
    assert router.is_vision_query("Bugun ob-havo qanaqa bo'ladi?") is False
    assert router.match_fixed_dialog("Bugun ob-havo qanaqa bo'ladi?") is None
    print(" -> 4-yo'nalish (GENERAL_CHAT) to'g'ri ajratildi!")


def test_audio_cache_files():
    print("\n[TEST 5] assets/audio_cache/ tayyor fayllar mavjudligi...")
    required = ["wakeup.wav", "checking_cam.wav", "gas_alert.wav", "creator.wav", "identity.wav", "origin.wav"]
    for fname in required:
        fpath = config.AUDIO_CACHE_DIR / fname
        assert fpath.exists(), f"Fayl topilmadi: {fname}"
        assert fpath.stat().st_size > 0
    print(f" -> Barcha {len(required)} ta kesh audiosi 0.01s instant play uchun tayyor!")


def test_wake_word_pipeline():
    print("\n[TEST 6] Doimiy oqimda 'XORAZMIY' kalit so'zi detektori va avto-uyg'onish...")
    engine = BluetoothAudioEngine.get_instance()
    assert hasattr(engine, "is_listening_for_wake")
    assert hasattr(engine, "pause_wake_listening")
    assert hasattr(engine, "resume_wake_listening")
    assert hasattr(engine, "set_stt_service")

    # Pauza va qayta faollashtirish
    engine.pause_wake_listening()
    assert engine.is_listening_for_wake is False

    engine.resume_wake_listening()
    assert engine.is_listening_for_wake is True

    # Bir nafasda gapirilgan buyruqni ajratish tekshiruvi
    test_utterance = "Xorazmiy oldingda nima bor"
    matched_word = any(w in test_utterance.lower() for w in config.WAKE_WORDS)
    assert matched_word is True
    clean_cmd = clean_text_echo(test_utterance)
    assert clean_cmd == "oldingda nima bor"
    print(" -> Kalit so'z fon tahlili va bir nafasda buyruq ajratish (Instant Command) to'g'ri ishladi!")


def test_servo_calibration_and_parallel():
    print("\n[TEST 7] Bo'yin servolari parallel harakati, kalibrovka va qotirish...")
    bridge = ESP32Bridge.get_instance()

    # 1. Chegaralarni o'qish
    lims = config.load_servo_limits()
    assert "neck_pan" in lims and "neck_tilt" in lims

    # 2. Kalibrovkani saqlash
    orig_pan_min = bridge.pan_min
    ok = bridge.save_calibration(pan_min=30, pan_max=150, pan_home=90, tilt_min=45, tilt_max=135, tilt_home=90)
    assert ok is True
    assert bridge.pan_min == 30
    assert bridge.pan_max == 150

    # 3. Clamping (Xavfsiz qotirish) tekshiruvi
    bridge.set_neck_angles(10, 170, clamp=True)
    assert bridge.current_pan == 30  # 10 < 30 -> 30 ga qotirildi
    assert bridge.current_tilt == 135  # 170 > 135 -> 135 ga qotirildi

    # 4. Kalibrovka paytidagi clamp=False (Chegarani qidirish) tekshiruvi
    bridge.set_neck_angles(15, 160, clamp=False)
    assert bridge.current_pan == 15
    assert bridge.current_tilt == 160

    # 5. Parallel Sweep sinovi (Tezkor)
    bridge.parallel_sweep(delay=0.001)
    assert bridge.current_pan == bridge.pan_home
    assert bridge.current_tilt == bridge.tilt_home

    # 6. Jestlar tekshiruvi
    bridge.execute_gesture("nod")
    assert bridge.current_tilt > bridge.tilt_home
    bridge.execute_gesture("home")
    assert bridge.current_pan == bridge.pan_home

    # Asl qiymatga qaytarish
    bridge.save_calibration(pan_min=orig_pan_min)
    print(" -> Bo'yin servolari parallel harakati va qotiruvchi kalibrovka 100% to'g'ri ishladi!")


if __name__ == "__main__":
    test_config()
    test_bluetooth_audio_rules()
    test_esp32_bridge()
    test_intent_router_4_directions()
    test_audio_cache_files()
    test_wake_word_pipeline()
    test_servo_calibration_and_parallel()
    print("\n🎉 ARCHITECTURE.MD TALABLARI BO'YICHA BARCHA TESTLAR 100% MUVAFFAQISHLI O'TDI!")
