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
    print("1. Servolar harakatini test qilish (Wave, Chest, Open)")
    print("2. Har bir servoni burchak bo'yicha kalibrovka qilish")
    print("3. Ko'zlar (ESP32-S3 GC9A01) emotsiyalarini test qilish")
    print("4. Kamera (Yuz trackingi va obyekt tanish) testi")
    print("5. Datchiklar (BME280 Harorat va Namlik) testi")
    print("6. Karnay va O'zbekcha TTS ovoz testi")
    print("0. Chiqish")
    print("=" * 55)


def test_servos():
    controller = ServoController()
    print("\n[SERVO TEST] Xavfsiz holatga (Home) o'tilmoqda...")
    controller.home(duration_ms=600)
    time.sleep(1)

    print("Qo'l silkitish (wave_hand) harakati...")
    controller.execute_gesture("wave_hand", wait_complete=True)
    time.sleep(1)

    print("Qo'lni ko'kragiga qo'yish (hand_to_chest)...")
    controller.execute_gesture("hand_to_chest", wait_complete=True)
    time.sleep(1)

    print("Ikkala qo'lni ochish (both_arms_open)...")
    controller.execute_gesture("both_arms_open", wait_complete=True)
    time.sleep(1)

    print("Xavfsiz boshlang'ich holatga qaytish...")
    controller.home(duration_ms=800)
    print("✅ Servolar testi yakunlandi.")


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
    print("\n[KAMERA TESTI] Kadr olinmoqda...")
    offset = cam.detect_face_offset()
    if offset:
        print(f" -> Inson yuzi topildi! Siljish: X={offset[0]}, Y={offset[1]}")
    else:
        print(" -> Hozir kadrda yuz aniqlanmadi (yoki kamera virtual).")

    print("Atrofdagi obyektlar tahlili...")
    scene = cam.analyze_scene_objects()
    print(f" -> Topilgan obyektlar: {scene['detected_objects']}")
    print(f" -> O'zbekcha ifoda: {scene['description_uz']}")
    print("✅ Kamera testi yakunlandi.")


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

