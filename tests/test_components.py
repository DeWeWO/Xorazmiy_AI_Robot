import json
import os
import sys

# Loyiha ildizini Python yo'liga qo'shish
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from hardware.eyes_controller import EyesController
from hardware.sensor_manager import SensorManager
from hardware.servo_controller import ServoController
from vision.camera_tracker import CameraTracker
from voice.dialog_router import DialogRouter


def test_configs():
    print("[TEST] 1. Konfiguratsiya fayllarini tekshirish...")
    with open("config/protocol.json", "r", encoding="utf-8") as f:
        proto = json.load(f)
        assert "eye_states" in proto
        assert "arm_gestures" in proto
        assert "screen_modes" in proto

    with open("config/robot_config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)
        assert cfg["robot_identity"]["name"] == "XORAZMIY AI ROBOT"

    with open("config/dialogs.json", "r", encoding="utf-8") as f:
        dlg = json.load(f)
        assert len(dlg["fixed_scenarios"]) >= 6

    print(" -> Konfiguratsiya fayllari to'liq va to'g'ri!")


def test_hardware_modules():
    print("[TEST] 2. Apparat modullari (Eyes, Servos, Sensors)...")
    eyes = EyesController()
    eyes.set_emotion("happy")
    eyes.set_emotion("think")

    servos = ServoController()
    servos.home(duration_ms=200)
    servos.execute_gesture("wave_hand", wait_complete=True)

    sensors = SensorManager()
    data = sensors.read_data()
    assert "temperature" in data
    assert "humidity" in data
    print(
        f" -> Datchik ma'lumotlari: Harorat={data['temperature']}°C, Namlik={data['humidity']}%"
    )
    print(" -> Apparat modullari xatosiz ishladi!")


def test_dialog_router():
    print("[TEST] 3. Dialog Router (Agent Miyasi)...")
    sensors = SensorManager()
    cam = CameraTracker()
    router = DialogRouter(sensor_manager=sensors, camera_tracker=cam)

    # 1. Taqdimot savoli
    res1 = router.route("Seni kim yasagan?")
    assert "Ali ustoz" in res1["response_text"]
    assert res1["gesture"] == "hand_to_chest"
    print(f" -> Savol: 'Seni kim yasagan?' => Javob: '{res1['response_text']}'")

    # 2. Qayerda yasalgansan
    res2 = router.route("Qayerda yasalgansan?")
    assert "Muhammad al-Xorazmiy" in res2["response_text"]
    assert res2["gesture"] == "both_arms_open"
    print(
        f" -> Savol: 'Qayerda yasalgansan?' => Javob: '{res2['response_text']}'"
    )

    # 3. Datchik savoli
    res3 = router.route("Xona harorati necha?")
    assert "harorat" in res3["response_text"]
    print(
        f" -> Savol: 'Xona harorati necha?' => Javob: '{res3['response_text']}'"
    )

    print(" -> Barcha testlar muvaffaqiyatli o'tdi!")


if __name__ == "__main__":
    test_configs()
    test_hardware_modules()
    test_dialog_router()
    print("\n✅ BARCHA MODULLAR TO'LIQ ISHCHI HOLATDA!")

