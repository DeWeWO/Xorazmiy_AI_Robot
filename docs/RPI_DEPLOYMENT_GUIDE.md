# 🍓 RASPBERRY PI 5 - 1-CLICK O'RNATISH VA DEPLOYMENT QO'LLANMASI

Ushbu hujjat **XORAZMIY AI ROBOT** tizimini **Raspberry Pi 5 (8GB / Debian 12 Bookworm 64-bit)** ga 1-bosqichli avtomatlashtirilgan tarzda o'rnatish, apparat modullarini sozlash, Bluetooth audio integratsiyasi va `systemd` xizmati orqali avtomatik ishga tushirish bo'yicha to'liq qo'llanmadir.

---

## 📋 1. Uskunalar va Aloqa Sxemasi (Hardware Pinout)

| Uskuna | Raspberry Pi 5 Ulanish Nuqtasi | Vazifasi | Protokol / Interfeys |
| :--- | :--- | :--- | :--- |
| **PCA9685 Servo Drayveri** | SDA (Pin 3), SCL (Pin 5), GND (Pin 6) | Bo'yinning 2 ta servosi (Pan/Tilt) | I2C (Manzil: `0x40`) |
| **BME280 Iqlim Datchigi** | SDA (Pin 3), SCL (Pin 5), 3.3V (Pin 1), GND (Pin 9) | Xona harorati, namlik va havo bosimi | I2C (Manzil: `0x76` yoki `0x77`) |
| **ESP32-S3 DualEye** | RPi 5 USB 3.0 porti (Type-C / Micro-USB kabel) | GC9A01 dumaloq ekranlarida ko'zlar | UART Serial (`/dev/ttyUSB0`) |
| **Sony IMX500 / Pi Cam** | CAM/DISP0 yoki CAM/DISP1 shleyfi | Inson yuzini tanish va video tahlil | MIPI CSI (`libcamera` / V4L2) |
| **Ko'krak Ekrani (LCD)** | Micro-HDMI 0 porti | Sci-Fi Web UI taqdimot va slaydlar | HDMI / DSI (Kiosk Fullscreen) |
| **Bluetooth Karnay & Mic** | O'rnatilgan Bluetooth 5.0 (BCM43455) | Ovoz eshitish va gapirish | PulseAudio / PipeWire A2DP & HFP |

> [!CAUTION]
> **Elektr xavfsizligi:** Bo'yin servolari (Pan/Tilt) **hech qachon** Raspberry Pi ning 5V pinidan oziqlantirilmaydi! PCA9685 drayverining V+ klemensiga tashqi 5V/6V (kamida 3A) alohida quvvat bering. RPi GND va Servo Quvvat GND nuqtalarini bitta umumiy yerga tutashtiring (**Common GND**).

---

## ⚡ 2. 1-Click Avtomatik O'rnatish (Fast Setup)

Raspberry Pi 5 terminalida quyidagi 3 ta buyruqni ketma-ket bajaring:

```bash
# 1. Loyihani yuklab olish (agar yuklanmagan bo'lsa)
cd ~
git clone https://github.com/dewew/Xorazmiy_AI_Robot.git
cd Xorazmiy_AI_Robot

# 2. Skriptlarga bajarish huquqini berish
chmod +x scripts/*.sh

# 3. 1-Click o'rnatish skriptini ishga tushirish (Root huquqi bilan)
sudo ./scripts/install_rpi.sh
```

### O'rnatish skripti nimalarni avtomatlashtiradi?
1. **APT paketlari:** `python3-venv`, `libportaudio2`, `pulseaudio`, `pulseaudio-module-bluetooth`, `i2c-tools`, `libcamera-tools`, `chromium-browser` va kompilyatorlar.
2. **Apparat sozlamalari:** `/boot/firmware/config.txt` da I2C (`dtparam=i2c_arm=on`) va kamerani (`camera_auto_detect=1`) faollashtiradi, `i2c-dev` modulini yuklaydi.
3. **Ruxsatlar:** Foydalanuvchini `audio`, `video`, `i2c`, `dialout`, `bluetooth`, `gpio` guruhlariga qo'shadi.
4. **Python Venv:** PEP 668 standartiga mos `.venv` virtual muhitini yaratib, `requirements.txt` kutubxonalarini o'rnatadi.
5. **Systemd xizmati:** `/etc/systemd/system/xorazmiy-robot.service` ni yaratadi va avtomatik yuklanishga qo'yadi.
6. **Kiosk autostart:** Tizim ochilganda ko'krak ekranini Chromium Kiosk rejimida to'liq ekranga ochuvchi faylni sozlaydi.

---

## 🔑 3. API Kalitlarini Sozlash (.env)

O'rnatish yakunlangach, `.env` faylini oching va Groq API kalitini kiriting:

```bash
nano .env
```

Quyidagi qatorga o'zingizning Groq kalitingizni yozing:
```env
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```
Faylni saqlash: `Ctrl + O` -> `Enter` -> `Ctrl + X`.

---

## 🎧 4. Bluetooth Karnay va Mikrofonni Juftlash (Pairing)

Robot bilan alohida simsiz Bluetooth quloqchin yoki karnayni ulash uchun tayyor interaktiv yordamchini ishga tushiring:

```bash
./scripts/pair_bluetooth.sh
```

1. Quloqchin/karnayingizni ulanish (Pairing) rejimiga o'tkazing.
2. Skript yaqin atrofdagi qurilmalarni qidiradi va ro'yxatni ko'rsatadi.
3. Qurilmangizning MAC manzilini (masalan, `41:42:00:11:22:33`) terminalga kiriting.
4. Skript avtomatik juftlab, ishonchli ro'yxatga qo'shadi va asosiy ovoz qurilmasi qilib belgilaydi.

### Audio sozlamalarini tekshirish va sinov ovozi:
```bash
./scripts/setup_audio.sh
```
Ushbu buyruq ovoz balandligini 100% ga chiqaradi va karnayda o'zbekcha sinov gapini ijro etadi.

---

## 🩺 5. Tizim Diagnostikasi (Health Check)

Barcha modullar, I2C datchiklari, kamera va serial port to'g'ri ulanganini bir zumda tekshirish:

```bash
./scripts/diagnostics_rpi.sh
```

Natijada terminalda:
* `PCA9685 (0x40)`: ✅ ANIQLANDI
* `BME280 (0x76)`: ✅ ANIQLANDI
* `Kamera`: ✅ ANIQLANDI
* `ESP32 Serial`: ✅ ANIQLANDI
* `Audio/Bluetooth`: ✅ ANIQLANDI
* `Systemd Service`: ✅ FAOL

---

## ⚡ 6. Systemd Xizmati Boshqaruvi

Robot fonga o'rnatilgan systemd xizmati sifatida ishlaydi. Uni boshqarish buyruqlari:

```bash
# Xizmatni ishga tushirish:
sudo systemctl start xorazmiy-robot

# Xizmatni to'xtatish:
sudo systemctl stop xorazmiy-robot

# Qayta yuklash:
sudo systemctl restart xorazmiy-robot

# Xizmat holatini ko'rish:
systemctl status xorazmiy-robot

# Real-vaqtda jonli loglarni kuzatish:
journalctl -u xorazmiy-robot -f
```

---

## 🖥️ 7. Ko'krak Ekrani (Kiosk Rejimi)

Raspberry Pi ishga tushganda yoki foydalanuvchi tizimga kirganida, `scripts/start_kiosk.sh` skripti orqali Chromium avtomatik ravishda `http://localhost:8080` manzilini to'liq ekran (Kiosk) rejimida ochadi.

Qo'lda sinab ko'rish uchun:
```bash
./scripts/start_kiosk.sh
```

---

## 🛡️ 8. Muammolarni Bartaraf Etish (Troubleshooting)

| Muammo | Sababi | Yechim |
| :--- | :--- | :--- |
| **I2C da 0x40 yoki 0x76 ko'rinmayapti** | Simlar noto'g'ri yoki I2C yoqilmagan | `sudo ./scripts/install_rpi.sh` qayta yurgizilsin; SDA/SCL simlari tekshirilsin. |
| **Kamera ochilmayapti** | Shleyf teskari ulangan yoki lenta mahkam emas | RPi 5 quvvatini uzib, kamera shleyfini tekshiring; `rpicam-hello` orqali tekshiring. |
| **Bluetooth qayta ulanganda ovoz chiqmayapti** | PulseAudio sink yangilanmagan | `./scripts/setup_audio.sh` ni ishga tushiring (avtomatik 100% ga ko'taradi). |
| **PortAudio xatosi (-9998)** | Mikrofon chastotasi mos emas | `.env` da `MIC_SAMPLE_RATE=16000` deb belgilanganini tekshiring. |

