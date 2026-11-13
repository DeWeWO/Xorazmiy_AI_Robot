# 🔌 XORAZMIY AI ROBOT - MIKROKONTROLLER PROSHIVKALARI (`firmware/`)

Ushbu katalogda robotning apparat darajasidagi ikkita mustaqil **ESP32** mikrokontrolleri uchun proshivkalar (firmware) jamlangan.

> [!IMPORTANT]
> **ARXITEKTURA QOIDASI: SERVOLAR ISHLATILMAYDI!**
> Loyihada bo'yin yoki tana servolari butunlay olib tashlangan. Tizim ikkita mustaqil ESP32 platasi bilan ishlaydi:
> 1. **ESP32 #1 (`firmware/esp32_sensors/`)** — Faqat atrof-muhit va xavfsizlik datchiklari.
> 2. **ESP32 #2 (`firmware/esp32_eyes/`)** — Ikkita dumaloq LCD ko'zlar emotsiyasi.

---

## 📂 1. Proshivkalar Tuzilishi

```
firmware/
├── esp32_sensors/                  # ESP32 #1: Datchiklar Hubi (Sensors Hub)
│   ├── src/
│   │   └── main.cpp                # PlatformIO C++ asosiy dasturi
│   ├── esp32_sensors.ino           # Arduino IDE sketch varianti
│   ├── platformio.ini              # PlatformIO sozlamalari
│   └── README.md                   # To'liq pinlar xaritasi va sxemasi
│
└── esp32_eyes/                     # ESP32 #2: Ko'zlar Ekrani (Dual Eye Displays)
    ├── src/
    │   └── main.cpp                # GC9A01 50 FPS grafik render dvigateli
    ├── include/
    │   ├── display_pins.h          # SPI displey pinlari
    │   └── eye_engine.h            # Emotsiyalar va ko'z animatsiyalari
    ├── esp32_eyes.ino              # Arduino sketch varianti
    └── platformio.ini              # 16MB Flash, 8MB PSRAM sozlamalari
```

---

## 🌡️ 2. ESP32 #1 — Datchiklar Hubi (`esp32_sensors/`)

ESP32 DevKit V1 platasi atrof-muhit ko'rsatkichlarini yig'ib, Raspberry Pi 5 ga USB Serial (115200 baud) orqali JSON uzatadi.

### Ulangan Datchiklar va Pinlar:
* **`BME280` (Harorat, Namlik, Bosim)**: `SDA -> GPIO 21`, `SCL -> GPIO 22` (I2C)
* **`MQ-2 / MQ-7` (Is gazi va Tutun)**: `A0 -> GPIO 34` (12-bit ADC1), `D0 -> GPIO 35`
* **`Flame Sensor` (Olov / Yong'in)**: `D0 -> GPIO 32`
* **`PIR Sensor` (Inson Harakati)**: `OUT -> GPIO 27`
* **`LDR` (Xona Yorug'ligi)**: `A0 -> GPIO 33` (ADC1)
* **`Buzzer` (Xavf Signali)**: `GPIO 25`
* **`Alert LED`**: `GPIO 2`

👉 *Batafsil pinout va ulanish sxemasi:* [esp32_sensors/README.md](file:///d:/The%20Last%20Of%20Us%20dewew/PROJECTS/Xorazmiy_AI_Robot/firmware/esp32_sensors/README.md)

---

## 👁️ 3. ESP32 #2 — Dual Eyes Ekrani (`esp32_eyes/`)

Waveshare ESP32-S3-DualEye platasi ikkita 1.28 dyuymli dumaloq GC9A01 IPS LCD ekranida 50 FPS tezlikda miltillashsiz (flicker-free) ko'z emotsiyalarini chizadi.

### Asosiy Emotsiyalar:
* `idle` — Erkin kutish, tabiiy qorachiq siljishi va pirpirash.
* `wakeup` — "Xorazmiy!" chaqirilganda kiber moviy chaqnash va quvnoq diqqat.
* `listen` — Tinglash aurasining sekin aylanuvchi nafas olishi.
* `think` — Groq AI tahlili paytida o'ylanuvchi ko'z va HUD halqalari.
* `happy` — Kuluvchi tabassum ko'zlar (`^_^`).

---

## ⚡ 4. Plataga Dasturni Yozish (1-Click Upload)

Root papkada turib PlatformIO orqali kerakli platani tanlab yozish mumkin:

```bash
# 1. Datchiklar Hubi platasiga yozish:
pio run -e esp32-sensors --target upload

# 2. Ko'zlar platasiga yozish:
pio run -e esp32-s3-dualeye --target upload
```
