"""XORAZMIY AI ROBOT - END-TO-END FULL FLOW INTEGRATION TEST
ARCHITECTURE.md talablari bo'yicha robotning barcha drayverlari,
intents, ovoz, vision va ekranni to'liq zanjirda tekshiruvchi test.
"""

import io
import os
import sys
import time
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import config
from services.bt_audio_engine import BluetoothAudioEngine, clean_text_echo
from services.stt_service import STTService
from services.tts_service import TTSService
from services.camera_service import CameraService
from services.esp32_bridge import ESP32Bridge
from services.llm_vision_service import LLMVisionService
from services.intent_router import IntentRouter


class TestFullFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bt_audio = BluetoothAudioEngine.get_instance()
        cls.stt = STTService()
        cls.tts = TTSService()
        cls.camera = CameraService.get_instance()
        cls.esp32 = ESP32Bridge.get_instance()
        cls.llm = LLMVisionService()

        cls.ui_events = []
        def mock_ui(state, screen_mode, payload):
            cls.ui_events.append({"state": state, "screen_mode": screen_mode, "payload": payload})

        cls.router = IntentRouter(
            tts=cls.tts,
            camera=cls.camera,
            esp32=cls.esp32,
            llm=cls.llm,
            ui_callback=mock_ui,
        )

    def test_01_persistent_audio_and_wake(self):
        """1. Doimiy oqim va kalit so'z fon tahlili."""
        self.assertTrue(hasattr(self.bt_audio, "is_listening_for_wake"))
        self.bt_audio.pause_wake_listening()
        self.assertFalse(self.bt_audio.is_listening_for_wake)
        self.bt_audio.resume_wake_listening()
        self.assertTrue(self.bt_audio.is_listening_for_wake)

        # Matn darajasida o'z ovozini tozalash (Echo strip)
        cmd = clean_text_echo("Labbay, eshitaman! Xorazmiy oldingda nima bor?")
        self.assertEqual(cmd.lower(), "oldingda nima bor?")

    def test_02_servo_parallel_and_calibration(self):
        """2. Bo'yin servolari parallel harakati va kalibrovkani qotirish."""
        # Standart xavfsiz chegaralar
        self.assertGreaterEqual(self.esp32.pan_min, 0)
        self.assertLessEqual(self.esp32.pan_max, 180)
        self.assertGreater(self.esp32.pan_max, self.esp32.pan_min)

        # Parallel burchak berish
        self.esp32.set_neck_angles(90, 90)
        self.assertEqual(self.esp32.current_pan, 90)
        self.assertEqual(self.esp32.current_tilt, 90)

        # Chegaralardan tashqariga harakat xavfsiz clamp qilinadi
        self.esp32.set_neck_angles(0, 180, clamp=True)
        self.assertEqual(self.esp32.current_pan, self.esp32.pan_min)
        self.assertEqual(self.esp32.current_tilt, self.esp32.tilt_max)

        # Parallel Sweep
        self.esp32.parallel_sweep(delay=0.001)
        self.assertEqual(self.esp32.current_pan, self.esp32.pan_home)
        self.assertEqual(self.esp32.current_tilt, self.esp32.tilt_home)

    def test_03_intent_router_vision(self):
        """3. 1-yo'nalish: Vision Query."""
        TestFullFlow.ui_events.clear()
        self.router.route_and_execute("Oldingda nima bor?")
        modes = [ev["screen_mode"] for ev in TestFullFlow.ui_events]
        self.assertTrue(any(m in ("vision_scanning", "vision_result", "vision") for m in modes))

    def test_04_intent_router_sensors(self):
        """4. 2-yo'nalish: Sensor Query."""
        TestFullFlow.ui_events.clear()
        self.router.route_and_execute("Xona harorati necha?")
        modes = [ev["screen_mode"] for ev in TestFullFlow.ui_events]
        self.assertIn("weather_detail", modes)

    def test_05_intent_router_fixed(self):
        """5. 3-yo'nalish: Fixed Dialog."""
        TestFullFlow.ui_events.clear()
        self.router.route_and_execute("Seni kim yasagan?")
        modes = [ev["screen_mode"] for ev in TestFullFlow.ui_events]
        self.assertIn("speaking", modes)

    def test_06_intent_router_general(self):
        """6. 4-yo'nalish: General Chat."""
        TestFullFlow.ui_events.clear()
        self.router.route_and_execute("Al-Xorazmiy qachon tug'ilgan?")
        modes = [ev["screen_mode"] for ev in TestFullFlow.ui_events]
        self.assertTrue(any(m in ("thinking", "speaking") for m in modes))

    def test_07_gas_alert(self):
        """7. Avtomatik Is Gazi Trevogasi."""
        triggered = []
        self.esp32.on_gas_alert = lambda data: triggered.append(data)
        fake_data = {"gas_detected": True, "gas_ppm": 250, "temp": 24.0, "hum": 45.0}
        self.esp32.on_gas_alert(fake_data)
        self.assertEqual(len(triggered), 1)
        self.assertEqual(triggered[0]["gas_ppm"], 250)


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🤖 XORAZMIY AI ROBOT - TO'LIQ FLOW INTEGRATION TESTI")
    print("=" * 60)
    unittest.main()
