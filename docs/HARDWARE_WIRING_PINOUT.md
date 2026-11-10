# 🤖 XORAZMIY AI ROBOT - APPARAT ULASH VA PINOUT XARITASI (RASPBERRY PI 5)

Ushbu qo'llanmada **Xorazmiy AI Robot**ning barcha apparat qismlarini (bo'yin servolari, ESP32-S3 ko'zlar, HBV 150FPC kamera, Bluetooth/USB audio) **Raspberry Pi 5** ga to'g'ri va xavfsiz ulash bo'yicha to'liq instruksiya jamlangan.

---

## 1. 2 ta Bo'yin Servolarini To'g'ridan-To'g'ri RPi 5 ga Ulash

Robotning bo'yin qismi 2 ta servodan iborat:
- **Servo 1 (Pan):** Boshni gorizontal (chapga va o'ngga) burish
- **Servo 2 (Tilt):** Boshni vertikal (yuqoriga va pastga) egish

### ⚠️ MUHIM OGOHLANTIRISH (Qisqa tutashuvning oldini olish!)
Standart RC servolarning zavod 3-simli qolipida simlar quyidagicha joylashgan:
- **Jigar rang (yoki Qora):** GND (Yer)
- **Qizil rang:** +5V (Quvvat — **HAR DOIM O'RTADA!**)
- **To'q sariq (yoki Sariq):** PWM Signal

> [!CAUTION]
> **Nega 3-simli yaxlit qolipni to'g'ridan-to'g'ri RPi pinlariga (masalan 4-6-8 ga) tiqib bo'lmaydi?**
> Raspberry Pi ning 40-pin boshqaruv platasida:
> - Pin 4 = 5V
> - Pin 6 = GND (O'rtada!)
> - Pin 8 = GPIO 14
> 
> Agar servoning yaxlit qolipini to'g'ridan-to'g'ri tiqsangiz, servoning o'rtadagi 5V simi RPi ning GND piniga, servoning GND simi esa RPi ning 5V piniga tushib qoladi! Natijada **teskari qutblanish (reverse polarity short-circuit)** sodir bo'lib, servoni yoki platani kuydirishi mumkin!

### ✅ To'g'ri va Xavfsiz Yechim
Servoning zavod 3-simli qolipini qirqmang yoki buzmang! 
Har bir servo uchun **3 dona standart "Female-to-Male" (Mama-Papa) jumper simi** oling:
1. Jumperlarning Mama (Female) uchini servoning 3 ta teshigiga tiqing.
2. Jumperlarning Papa (Male) uchlarini esa Raspberry Pi ning quyidagi pinlariga alohida ulang:

### 📌 Raspberry Pi 40-Pin Header Ulash Jadvali

| Servo | Sim rangi / Vazifasi | RPi Fizik Pini | RPi BCM Nomi | Izoh |
| :--- | :--- | :--- | :--- | :--- |
| **Servo 1 (Pan - Gorizontal)** | **Qizil (+5V)** | **Pin 2** | `5V Power` | Asosiy 5V quvvat liniyasi |
| | **Jigar rang (GND)** | **Pin 6** | `Ground` | Umumiy yer liniyasi |
| | **To'q sariq (Signal)** | **Pin 12** | `GPIO 18` | **Hardware PWM0** (Ultra silliq) |
| **Servo 2 (Tilt - Vertikal)** | **Qizil (+5V)** | **Pin 4** | `5V Power` | Ikkinchi 5V quvvat liniyasi |
| | **Jigar rang (GND)** | **Pin 14** | `Ground` | Umumiy yer liniyasi |
| | **To'q sariq (Signal)** | **Pin 33** | `GPIO 13` | **Hardware PWM1** (Ultra silliq) |

*(Eslatma: Agar `GPIO 13` band bo'lsa, `GPIO 12` (Pin 32) ham to'liq qo'llab-quvvatlanadi).*

```
Raspberry Pi 5 Header (Tepadan ko'rinish):
       3.3V  ( 1) ( 2)  5V Power  ---------> [Servo 1 Qizil - 5V]
   GPIO 2    ( 3) ( 4)  5V Power  ---------> [Servo 2 Qizil - 5V]
   GPIO 3    ( 5) ( 6)  GND       ---------> [Servo 1 Jigar - GND]
   GPIO 4    ( 7) ( 8)  GPIO 14
        GND  ( 9) (10)  GPIO 15
   GPIO 17   (11) (12)  GPIO 18   ---------> [Servo 1 Sariq - Signal]
   GPIO 27   (13) (14)  GND       ---------> [Servo 2 Jigar - GND]
   ...
             (31) (32)  GPIO 12
   GPIO 13   (33) (34)  GND       ---------> [Servo 2 Sariq - Signal] (GPIO 13)
```

---

## 2. ESP32-S3 DualEye (Dumaloq Ko'zlar) Ulanishi

1. **Ulanish turi:** Type-C USB kabeli orqali Raspberry Pi 5 ning USB 3.0 / 2.0 portiga ulanadi.
2. **Aniqlanishi:** Dastur USB CDC orqali Espressif VID `0x303A` ni avtomatik taniydi (`/dev/ttyACM0` yoki `/dev/ttyUSB0`).
3. **Qayta ulanish (Hot-Plug):** Agar kabel tasodifan chiqib ketsa va qayta ulansa, dastur 2 soniyada avtomatik qayta bog'lanadi (dasturni o'chirib yoqish shart emas).
4. **Proshivka:** PlatformIO orqali `firmware/esp32_eyes` proshivkasi yuklangan (GC9A01 chap: 1, o'ng: 3 apparat rotatsiyasi bilan gorizontal pirpirash va qarash aniq sozlangan).

---

## 3. HBV 150FPC Kamera Ulanishi

1. **Ulanish turi:** USB port orqali to'g'ridan-to'g'ri RPi ga ulanadi.
2. **Kamera formati:** UVC (Universal Video Class) standarti.
3. **Avtomatik aniqlash:** Tizim `/dev/video0`, `/dev/video1`, `/dev/video2`, `/dev/video4` portlarini avtomatik tekshirib HBV 150FPC modulini aniqlaydi.
4. **Tezlik va Format:** 
   - Ruxsat: `640x480`
   - Oqim: `MJPEG` (30 FPS)
   - Kechikish (Buffer lag): `0 ms` (CAP_PROP_BUFFERSIZE = 1)
   - Face Tracking va Groq Vision tahlili <15ms ichida ishlaydi.

---

## 4. Ovoz Tizimi: Bluetooth va USB Audio (Mic & Speaker)

Tizim quyidagi ustuvorlik tartibida audio qurilmalarni avtomatik topadi va ulaydi:

1. **1-Ustuvorlik: Bluetooth quloqchin / karnay** (masalan, TF-T01, AirPods, TWS, Bluetooth speaker).
2. **2-Ustuvorlik: USB Mikrofon / Karnay** (USB PnP Audio, C-Media, ReSpeaker, USB Webcam mic).
3. **3-Ustuvorlik: Tizim standarti (System Default ALSA/PipeWire)**.

### Bluetooth ulanish:
```bash
# Bluetooth quloqchinni ulash uchun:
./scripts/pair_bluetooth.sh
```
Agar Bluetooth batareyasi o'chib qolsa yoki u uzilsa, STT va TTS tizimi avtomatik ravishda USB yoki tizim mikrofoni/karnayiga o'tadi va osilib qolmaydi.

---

## 5. Apparatni Jonli Test Qilish va Kalibrovka

Ulagandan so'ng quyidagi skriptni ishga tushirib hamma narsani tekshiring:

```bash
python scripts/test_hardware.py
```

Menyudan quyidagilarni tanlang:
- **`1`** -> Servolar harakatini test qilish (Nod, Tilt, Shake, Look around)
- **`2`** -> Pan va Tilt servolarini alohida burchak kiritib kalibrovka qilish
- **`3`** -> Pinout ko'rsatmasini ko'rish
- **`4`** -> Ko'z emotsiyalarini test qilish (idle, wakeup, listen, think, happy, blink)
- **`5`** -> HBV 150FPC kamera va Speaker Lock-On yuz kuzatuvini test qilish
- **`7`** -> Edge-TTS Sardor o'zbekcha ovozini tekshirish
- **`8`** -> Mikrofon va STT orqali o'zbekcha gapirib ko'rish
- **`9`** -> Barcha tizimlarning to'liq integratsiya oqimi (End-to-End Flow)

---

## 6. Bo'yin Servolarini Klaviaturadagi Strelkalar Bilan Jonli Kalibrovka Qilish va Qotirish

Bo'yinning 2 ta servosini (Pan va Tilt) real vaqtda birgalikda boshqarib, ularning xavfsiz chegaralarini aniqlash va **bir umrga robot_config.json ga qotirib qo'yish** uchun:

```bash
python scripts/calibrate_neck.py
```

### Boshqaruv Tugmalari:
- ◀️ **[CHAPGA Strelka]**: Pan servoni chapga burish (`-` qadam)
- ▶️ **[O'NGGA Strelka]**: Pan servoni o'ngga burish (`+` qadam)
- ▲ **[TEPAGA Strelka]**: Tilt servoni yuqoriga ko'tarish (`+` qadam)
- ▼ **[PASTGA Strelka]**: Tilt servoni pastga egish (`-` qadam)
- **`[SPACE]` yoki `[H]`**: Boshni markaziy (Home) holatga qaytarish
- **`[+]` yoki `[-]`**: Qadam o'lchamini almashtirish (`1.0°`, `2.0°`, `5.0°`, `10.0°`)

### Chegaralarni Qotirib Qo'yish (Belgilash):
- **`[1]`**: Hozirgi Pan burchagini **MIN (Eng chap)** chegara deb qotirish
- **`[2]`**: Hozirgi Pan burchagini **MAX (Eng o'ng)** chegara deb qotirish
- **`[3]`**: Hozirgi Pan burchagini **HOME (To'g'ri qarash markazi)** deb qotirish
- **`[4]`**: Hozirgi Tilt burchagini **MIN (Eng past)** chegara deb qotirish
- **`[5]`**: Hozirgi Tilt burchagini **MAX (Eng yuqori)** chegara deb qotirish
- **`[6]`**: Hozirgi Tilt burchagini **HOME (To'g'ri qarash markazi)** deb qotirish

### Sinash va Saqlash:
- **`[T]`**: Belgilangan chegaralar bo'ylab silliq test (Sweep) harakatini amalga oshirish
- **`[S]` yoki `[ENTER]`**: Barcha koordinatalarni `config/robot_config.json` ga **bir umrga doimiy saqlash va qotirish** (avtomatik ravishda `.bak` zaxira nusxasi ham yaratiladi)
- **`[Q]` yoki `[ESC]`**: Chiqish


