import os
import sys
import time

# Loyiha ildizini qo'shish
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from hardware.eyes_controller import EyesController
from hardware.sensor_manager import SensorManager
from hardware.servo_controller import ServoController
from vision.camera_tracker import CameraTracker
from voice.tts import TTSManager


def print_menu():
    print("\n" + "=" * 55)
    print("🛠️  XORAZMIY AI ROBOT - APPARAT TEST VA KALIBROVKA")
    print("=" * 55)
    print("1. Bosh servolari harakatini test qilish (Nod, Tilt, Shake, Look around)")
    print("2. Har bir servoni burchak bo'yicha kalibrovka qilish")
    print("3. Ko'zlar (ESP32-S3 GC9A01) emotsiyalarini test qilish")
    print("4. Kamera (Yuz trackingi va obyekt tanish) testi")
    print("5. Datchiklar (BME280 Harorat va Namlik) testi")
    print("6. Karnay va O'zbekcha TTS ovoz testi")
    print("0. Chiqish")
    print("=" * 55)


def test_servos():
    controller = ServoController()
    print("\n[SERVO TEST] Bosh neytral (Home) holatiga keltirilmoqda...")
    controller.home(duration_ms=600)
    time.sleep(1)

    print("1. Bosh irg'ash (nod)...")
    controller.execute_gesture("nod", wait_complete=True)
    time.sleep(1)

    print("2. Qiziqib qarash (tilt_curious)...")
    controller.execute_gesture("tilt_curious", wait_complete=True)
    time.sleep(1)

    print("3. Inkor / bosh chayqash (shake)...")
    controller.execute_gesture("shake", wait_complete=True)
    time.sleep(1)

    print("4. Atrofga qarash (look_around)...")
    controller.execute_gesture("look_around", wait_complete=True)
    time.sleep(1)

    print("Neytral holatga qaytish...")
    controller.home(duration_ms=600)
    print("✅ Bosh servolari testi muvaffaqiyatli yakunlandi.")


def calibrate_single_servo():
    controller = ServoController()
    print("\nMavjud servolar:")
    for ch_name, pin in controller.channels.items():
        lim = controller.limits.get(ch_name, {})
        print(f" - {ch_name} (Kanal: {pin}, Chegaralar: {lim.get('min', 0)}-{lim.get('max', 180)}, Home: {lim.get('home', 90)})")

    servo_name = input("\nQaysi servoni sozlamoqchisiz? : ").strip()
    if servo_name not in controller.channels:
        print("Xato nom kiritildi!")
        return

    while True:
        val = input(f"'{servo_name}' uchun yangi burchak kiriting (0-180, yoki 'q' chiqish): ").strip()
        if val.lower() == 'q':
            break
        try:
            ang = float(val)
            controller.move_to_angles_smooth({servo_name: ang}, duration_ms=400)
            print(f" -> {servo_name} {ang} gradusga o'rnatildi.")
        except ValueError:
            print("Faqat son kiriting.")


def test_eyes():
    eyes = EyesController()
    emotions = ["idle", "wakeup", "listen", "think", "happy", "blink", "look_left", "look_right"]
    print(f"\n[KO'Z TESTI] Mavjud emotsiyalar: {', '.join(emotions)}")
    for emo in emotions:
        print(f" -> Emotsiya yuborilmoqda: {emo}")
        eyes.set_emotion(emo)
        time.sleep(1.5)
    eyes.set_emotion("idle")
    print("✅ Ko'zlar testi yakunlandi.")


def test_camera():
    cam = CameraTracker()
    servos = ServoController()
    print("\n[KAMERA VA YUZNI QULFLASH TESTI]")
    print("1. Suhbatdoshni aniqlash va qulflash (Speaker Lock-On)...")
    offset = cam.lock_speaker_target()
    if offset:
        print(f" -> Suhbatdosh topildi va qulflandi! Siljish: X={offset[0]}, Y={offset[1]}")
        angles = servos.track_face_offset(offset[0], offset[1], duration_ms=400)
        print(f" -> Bo'yin servolari burildi: Pan={angles['neck_pan']}°, Tilt={angles['neck_tilt']}°")
    else:
        print(" -> Kadrda yuz aniqlanmadi (yoki kamera virtual).")

    print("\n2. Qulflangan suhbatdoshni kuzatish (update_tracking)...")
    updated = cam.update_tracking()
    print(f" -> Tracking koordinatalari: {updated}")

    print("\n3. Atrofdagi obyektlar va sahna tahlili...")
    scene = cam.analyze_scene_objects()
    print(f" -> Topilgan obyektlar: {scene['detected_objects']}")
    print(f" -> O'zbekcha ifoda: {scene['description_uz']}")

    cam.unlock_target()
    servos.home(duration_ms=400)
    print("✅ Kamera va Face Tracking testi muvaffaqiyatli yakunlandi.")


def test_sensors():
    sensor = SensorManager()
    print("\n[DATCHIK TESTI] Ko'rsatkichlar o'qilmoqda...")
    data = sensor.read_data()
    print(f" -> Harorat: {data['temperature']} °C")
    print(f" -> Havoning nisbiy namligi: {data['humidity']} %")
    print(f" -> Bosim: {data['pressure']} hPa")
    print(f" -> Rejim: {'Virtual Simulyatsiya' if data.get('is_simulated') else 'Haqiqiy Uskuna'}")
    print("✅ Datchik testi yakunlandi.")


def test_audio_tts():
    tts = TTSManager()
    matn = "Assalomu alaykum! Men Muhammad al-Xorazmiy nomidagi maktab roboti Xorazmiyman. Barcha tizimlarim namunali holatda ishlamoqda."
    print(f"\n[TTS TEST] Gapirilmoqda: «{matn}»")
    tts.speak(matn, wait_complete=True)
    print("✅ Ovoz testi yakunlandi.")


def main():
    while True:
        print_menu()
        tanlov = input("Tanlovingizni kiriting [0-6]: ").strip()
        if tanlov == "1":
            test_servos()
        elif tanlov == "2":
            calibrate_single_servo()
        elif tanlov == "3":
            test_eyes()
        elif tanlov == "4":
            test_camera()
        elif tanlov == "5":
            test_sensors()
        elif tanlov == "6":
            test_audio_tts()
        elif tanlov == "0":
            print("Dasturdan chiqildi.")
            break
        else:
            print("Noto'g'ri tanlov!")


if __name__ == "__main__":
    main()

