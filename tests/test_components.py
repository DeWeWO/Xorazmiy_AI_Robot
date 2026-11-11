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
        assert "head_gestures" in proto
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
    servos.execute_gesture("nod", wait_complete=True)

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
    assert "Alibek" in res1["response_text"]
    assert res1["head"] == "nod"
    print(f" -> Savol: 'Seni kim yasagan?' => Javob: '{res1['response_text']}'")

    # 2. Qayerda yasalgansan
    res2 = router.route("Qayerda yasalgansan?")
    assert "Muhammad al-Xorazmiy" in res2["response_text"]
    assert res2["head"] == "nod"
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


def test_camera_tracking():
    print("[TEST] 4. Kamera Face Detection va Speaker Lock-On...")
    cam = CameraTracker()
    servos = ServoController()

    # 1. Suhbatdoshni qulflash (Lock-on Target)
    lock_offset = cam.lock_speaker_target()
    assert lock_offset is not None
    assert cam.is_locked is True
    print(f" -> Suhbatdosh yuzi qulflandi: Offset={lock_offset}")

    # 2. Servolarni suhbatdoshga burish
    angles = servos.track_face_offset(lock_offset[0], lock_offset[1], duration_ms=200)
    assert 35.0 <= angles["neck_pan"] <= 145.0
    assert 75.0 <= angles["neck_tilt"] <= 115.0
    print(f" -> Bosh servolari burildi: Pan={angles['neck_pan']}°, Tilt={angles['neck_tilt']}°")

    # 3. Tracking pozitsiyasini yangilash
    updated = cam.update_tracking()
    assert updated is not None
    print(f" -> Tracking yangilandi: Offset={updated}")

    # 4. Muloqot yakunida nishonni bo'shatish
    cam.unlock_target()
    assert cam.is_locked is False
    servos.home(duration_ms=200)
    print(" -> Nishon bo'shatildi va bosh Home (90, 90) ga qaytarildi.")

    # 5. Sahna tahlili va ko'krak ekrani kadri
    disp_frame = cam.get_display_frame()
    scene_res = cam.analyze_scene_objects()
    assert "description_uz" in scene_res
    assert "detected_objects" in scene_res
    assert isinstance(scene_res["detected_objects"], list)
    print(f" -> Sahna tahlili natijasi: {scene_res['detected_objects']} => «{scene_res['description_uz']}»")
    print(" -> Kamera tracking va vision testi 100% muvaffaqiyatli!")


if __name__ == "__main__":
    test_configs()
    test_hardware_modules()
    test_dialog_router()
    test_camera_tracking()
    print("\n✅ BARCHA MODULLAR TO'LIQ ISHCHI HOLATDA!")

