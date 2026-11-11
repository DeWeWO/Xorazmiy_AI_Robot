import os
import sys
import time

# Loyiha ildizini qo'shish
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from hardware.eyes_controller import EyesController
from hardware.sensor_manager import SensorManager
from hardware.servo_controller import ServoController
from scripts.calibrate_neck import run_calibration
from vision.camera_tracker import CameraTracker
from voice.audio_devices import sync_linux_audio_system
from voice.stt import SpeechToText
from voice.tts import TTSManager


def print_wiring_guide():
    print("""
========================================================================
🔌 RASPBERRY PI 5 - 2 TA BO'YIN SERVOSINI TO'G'RIDAN-TO'G'RI ULASH
========================================================================
DIQQAT: RC servolarning zavod 3-simli qolipi (JR female plug):
  - 1-sim (Jigar rang / Brown / Qora) = GND (Yer)
  - 2-sim (Qizil rang / Red)         = +5V (Quvvat - O'RTADA!)
  - 3-sim (To'q sariq / Orange/Sariq) = PWM Signal

⚠️  Nega to'g'ridan-to'g'ri RPi ning ketma-ket 3 ta piniga tiqib bo'lmaydi?
Chunki servoda 5V O'RTADA joylashgan! RPi ning 4-6-8 pinlarida esa Pin 6 GND
o'rtada bo'ladi. Agar qolipni to'g'ridan-to'g'ri 4-6-8 ga tiqsangiz, 5V va GND
teskari ulanib qisqa tutashuv (short circuit) beradi!

Yechim: Servoning 3-simli qolipini buzmasdan, uchiga 3 dona 'Female-to-Male'
(Mama-Papa) standart jumper simini tiqing va RPi ga quyidagicha ulang:

1. SERVO 1: BO'YIN PAN (Gorizontal chap-o'ng burish)
   - Qizil (5V)       ---> RPi Fizik Pin 2  [5V Power]
   - Jigar (GND)      ---> RPi Fizik Pin 6  [GND Ground]
   - To'q sariq (PWM) ---> RPi Fizik Pin 12 [GPIO 18 - PWM0]

2. SERVO 2: BO'YIN TILT (Vertikal yuqori-past egish)
   - Qizil (5V)       ---> RPi Fizik Pin 4  [5V Power]
   - Jigar (GND)      ---> RPi Fizik Pin 14 [GND Ground]
   - To'q sariq (PWM) ---> RPi Fizik Pin 33 [GPIO 13 - PWM1]
========================================================================
""")


def print_menu():
    print("\n" + "=" * 60)
    print("🛠️  XORAZMIY AI ROBOT - TO'LIQ APPARAT VA FLOW TESTI")
    print("=" * 60)
    print("1. Bosh servolari harakatini test qilish (Nod, Tilt, Shake, Look around)")
    print("2. Bo'yin servolarini kalibrovka qilish (Strelkalar bilan parallel yoki qo'lda)")
    print("3. Bo'yin servolarining RPi ulanish xaritasi (Wiring Guide)")
    print("4. Ko'zlar (ESP32-S3 DualEye GC9A01) emotsiyalarini test qilish")
    print("5. Kamera (HBV 150FPC / Speaker Lock-On va Vision tahlili)")
    print("6. Datchiklar (BME280 Harorat va Namlik) testi")
    print("7. Karnay va O'zbekcha TTS ovoz testi (Edge-TTS Sardor)")
    print("8. Mikrofon (Bluetooth/USB STT va ovoz yozib olish) testi")
    print("9. TO'LIQ INTEGRATSIYA FLOW TESTI (Barcha tizimlar birga)")
    print("0. Chiqish")
    print("=" * 60)


def test_servos():
    controller = ServoController()
    print(f"\n[SERVO TEST] Drayver turi: {controller.driver_type.upper()}")
    print("Bosh neytral (Home) holatiga keltirilmoqda (90°, 90°)...")
    controller.home(duration_ms=600)
    time.sleep(1)

    print("1. Bosh irg'ash (nod - tasdiq)...")
    controller.execute_gesture("nod", wait_complete=True)
    time.sleep(1)

    print("2. Qiziqib qarash (tilt_curious - diqqat)...")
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
    print("\n" + "=" * 60)
    print("🛠️  BO'YIN SERVOSI KALIBROVKASI VA KOORDINATALARINI QOTIRISH")
    print("=" * 60)
    print("1. 🕹️  Klaviaturadagi strelkalar orqali jonli (real-time) parallel kalibrovka qilish va qotirish (Tavsiya etiladi)")
    print("2. 🔢 Qo'lda bitta servoni burchak kiritib sinash")
    print("0. Orqaga qaytish")
    print("=" * 60)
    tanlov = input("Tanlovingizni kiriting [1/2/0]: ").strip()
    if tanlov == "1":
        run_calibration()
        return
    elif tanlov == "0":
        return

    controller = ServoController()
    print("\nMavjud servolar:")
    all_keys = list(controller.limits.keys())
    for k in all_keys:
        lim = controller.limits.get(k, {})
        pin_info = controller.gpio_pins.get(k, controller.channels.get(k, "N/A"))
        print(f" - {k} (Pin/Kanal: {pin_info}, Xavfsiz oraliq: {lim.get('min', 0)}°-{lim.get('max', 180)}°, Neytral: {lim.get('home', 90)}°)")

    servo_name = input("\nQaysi servoni sozlamoqchisiz? [neck_pan / neck_tilt]: ").strip()
    if servo_name not in controller.limits:
        print("Xato nom kiritildi! 'neck_pan' yoki 'neck_tilt' deb kiriting.")
        return

    lim = controller.limits[servo_name]
    print(f"\n'{servo_name}' uchun test boshlandi. Ruxsat etilgan oraliq: [{lim['min']}° dan {lim['max']}° gacha].")
    print("Chiqish uchun 'q' bosing.")

    while True:
        val = input(f"'{servo_name}' yangi burchak (masalan 90, 70, 110): ").strip()
        if val.lower() == 'q':
            break
        try:
            ang = float(val)
            controller.move_to_angles_smooth({servo_name: ang}, duration_ms=400)
            print(f" -> {servo_name} {ang}° ga silliq ko'chirildi.")
        except ValueError:
            print("Faqat son kiriting.")


def test_eyes():
    eyes = EyesController()
    emotions = ["idle", "wakeup", "listen", "think", "happy", "blink", "look_left", "look_right"]
    print(f"\n[KO'Z TESTI] Ulanish: {eyes.port if eyes.serial_conn else 'Virtual Simulyatsiya'}")
    print(f"Mavjud emotsiyalar: {', '.join(emotions)}")
    for emo in emotions:
        print(f" -> Emotsiya: {emo}")
        eyes.set_emotion(emo)
        time.sleep(1.2)
    eyes.set_emotion("idle")
    print("✅ Ko'zlar testi yakunlandi.")


def test_camera():
    cam = CameraTracker()
    servos = ServoController()
    print("\n[KAMERA VA YUZNI QULFLASH TESTI - RPi CSI / HBV 150FPC / UVC]")
    print(f"Kamera drayveri: {cam.backend}")
    print(f"Kamera datchigi: {cam.sensor_name}")
    print(f"Kamera holati: {'✅ Haqiqiy Uskuna Faol' if cam.is_real_camera else '⚠️ Virtual Simulyatsiya'}")

    print("\n1. Suhbatdoshni aniqlash va qulflash (Speaker Lock-On)...")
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

    print("\n3. Atrofdagi obyektlar va sahna tahlili (Groq Vision)...")
    scene = cam.analyze_scene_objects()
    print(f" -> Topilgan obyektlar: {scene.get('detected_objects', [])}")
    print(f" -> O'zbekcha ifoda: «{scene.get('description_uz', '')}»")

    # Kadrni tekshirish uchun diskka saqlash
    try:
        import cv2
        test_img = cam.get_display_frame()
        if test_img is not None and cv2 is not None:
            snapshot_path = "cam_test_snapshot.jpg"
            cv2.imwrite(snapshot_path, test_img)
            print(f" -> 📸 Kamera sinov surati saqlandi: {snapshot_path}")
    except Exception as e:
        print(f" -> Surat saqlashda ogohlantirish: {e}")

    cam.unlock_target()
    cam.release()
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
    sync_linux_audio_system()
    tts = TTSManager()
    print(f"\n[TTS TEST] Qurilma: {tts.device_name} (Index: {tts.device_index})")
    matn = "Assalomu alaykum! Men Muhammad al-Xorazmiy nomidagi maktab roboti Xorazmiyman. Barcha audio tizimlar namunali ishlamoqda."
    print(f"Gapirilmoqda: «{matn}»")
    tts.speak(matn, wait_complete=True)
    print("✅ Ovoz testi yakunlandi.")


def test_microphone_stt():
    sync_linux_audio_system()
    stt = SpeechToText()
    print(f"\n[MIKROFON & STT TESTI]")
    print(f"Tanlangan mikrofon: [{stt.device_index}] {stt.device_name}")

    if stt.device_index is None:
        print("⚠️ Tizimda hech qanday mikrofon kanali topilmadi!")
        print("Iltimos, Petlichka yoki Bluetooth mikrofon ulanganligini tekshiring:")
        print("  1. USB Petlichka dongle RPi USB portiga ulanganmi?")
        print("  2. Bluetooth quloqchin ulanganmi? (Ulash uchun: ./scripts/pair_bluetooth.sh)")
        return

    print("Mikrofon orqali biror gap ayting (masalan: 'Salom Xorazmiy!')...")
    text = stt.record_and_transcribe(timeout=5.0)
    if text:
        print(f"✅ Ovoz muvaffaqiyatli tanildi: «{text}»")
    else:
        print("⚠️ Ovoz eshitilmadi yoki mikrofon signali past bo'ldi.")


def test_full_pipeline():
    print("\n" + "=" * 60)
    print("🚀 TO'LIQ END-TO-END INTEGRATSIYA FLOW TESTI")
    print("=" * 60)
    eyes = EyesController()
    servos = ServoController()
    tts = TTSManager()

    print("\n[1/4] Uyg'onish (WAKEUP) fazasi...")
    eyes.set_emotion("wakeup")
    servos.execute_gesture("nod", wait_complete=False)
    tts.speak("Labbay, eshitaman!", wait_complete=True)
    time.sleep(0.5)

    print("\n[2/4] Tinglash (LISTEN) fazasi...")
    eyes.set_emotion("listen")
    time.sleep(1.0)

    print("\n[3/4] O'ylash (THINK) fazasi...")
    eyes.set_emotion("think")
    servos.execute_gesture("tilt_curious", wait_complete=False)
    time.sleep(1.5)

    print("\n[4/4] Javob berish va tabassum (HAPPY & SPEAK)...")
    eyes.set_emotion("happy")
    servos.execute_gesture("bow_greeting", wait_complete=False)
    tts.speak("Barcha modullar, ko'zlar, servolar va kamera mukammal uyg'unlikda ishlamoqda!", wait_complete=True)

    print("\nNeytral holatga qaytish...")
    eyes.set_emotion("idle")
    servos.home(duration_ms=600)
    print("✅ To'liq integratsiya testi 100% muvaffaqiyatli yakunlandi!")


def main():
    while True:
        print_menu()
        tanlov = input("Tanlovingizni kiriting [0-9]: ").strip()
        if tanlov == "1":
            test_servos()
        elif tanlov == "2":
            calibrate_single_servo()
        elif tanlov == "3":
            print_wiring_guide()
        elif tanlov == "4":
            test_eyes()
        elif tanlov == "5":
            test_camera()
        elif tanlov == "6":
            test_sensors()
        elif tanlov == "7":
            test_audio_tts()
        elif tanlov == "8":
            test_microphone_stt()
        elif tanlov == "9":
            test_full_pipeline()
        elif tanlov == "0":
            print("Dasturdan chiqildi.")
            break
        else:
            print("Noto'g'ri tanlov!")


if __name__ == "__main__":
    main()
