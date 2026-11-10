# 👁️ XORAZMIY AI ROBOT - ESP32-S3 DUAL EYE PROSHIVKASI

Ushbu loyiha **Waveshare ESP32-S3-DualEye-Touch-LCD-1.28** platasi va ikkita 1.28 dyuymli dumaloq GC9A01 IPS ekranlari uchun maxsus tayyorlangan yuqori unumdorlikdagi (50 FPS, mutlaqo blokirovkasiz) ko'z animatsiyalari va robot emotsiyalari proshivkasidir.

---

## 📌 1. Apparat Tavsifi va Pinlar Xaritasi

* **Mikrokontroller:** ESP32-S3 (Xtensa Dual-Core 240MHz, 16MB Flash, 8MB OPI PSRAM)
* **Displeylar:** 2 dona 1.28 dyuymli dumaloq IPS LCD (240x240 piksel, GC9A01 drayveri)
* **Grafik Dvigatel:** `LovyanGFX` + 8MB PSRAM Double-Buffering (0% miltillash, 50 FPS)
* **Aloqa interfeysi:** USB Type-C orqali Native CDC Serial (115200 baud)

### Pinlar Jadvali:
| Vazifasi | Pin Raqami | Tavsifi |
| :--- | :--- | :--- |
| **SPI SCLK (Clock)** | `GPIO 41` | Umumiy yuqori tezlikdagi SPI soat liniyasi (40MHz) |
| **SPI MOSI (Data In)** | `GPIO 42` | Umumiy SPI ma'lumot uzatish liniyasi |
| **SPI MISO (Data Out)** | `GPIO 40` | Umumiy SPI kirish liniyasi |
| **SPI DC (Data/Command)** | `GPIO 45` | Ikkala displey uchun umumiy DC signali |
| **Chap Ko'z CS** | `GPIO 47` | Asosiy platadagi chap displey Chip Select |
| **Chap Ko'z RST** | `GPIO 48` | Chap displeyni qayta yuklash (Reset) |
| **Chap Ko'z Backlight (BL)** | `GPIO 46` | Chap displey yorug'ligi (PWM) |
| **O'ng Ko'z CS** | `GPIO 38` | FPC shleyfli o'ng displey Chip Select |
| **O'ng Ko'z RST** | `GPIO 8` | O'ng displeyni qayta yuklash (Reset) |
| **O'ng Ko'z Backlight (BL)** | `GPIO 39` | O'ng displey yorug'ligi (PWM) |

---

## ⚡ 2. PlatformIO Orqali Yozish (1-Click Upload)

Plata kompyuterga USB Type-C kabel orqali ulanganda PlatformIO uni avtomatik taniydi.

### A) VS Code / Antigravity IDE ichida:
1. Loyihani oching.
2. Chap panelda **PlatformIO (Chumoli/Alien belgisi)** ni bosing.
3. `Project Tasks` -> `esp32-s3-dualeye` bo'limidan:
   * **`Build`** — Dasturni kompilyatsiya qilish.
   * **`Upload`** — Plataga yozish (Flash).
   * **`Monitor`** — Serial port loglarini kuzatish (115200 baud).

### B) Terminal orqali (Command Line):
```bash
# Plataga dasturni yozish:
pio run --target upload

# Aniq port orqali yozish (masalan Windows da COM5):
pio run --target upload --upload-port COM5

# Serial monitorni kuzatish:
pio device monitor -b 115200
```

---

## 🎭 3. Ko'z Emotsiyalari va Effektlari

Proshivka quyidagi barcha robot emotsiyalarini silliq organik interpolatsiya (Lerp / Saccade) bilan chizadi:

| Buyruq | Ko'z Holati | Vizual Effekt Tavsifi |
| :--- | :--- | :--- |
| **`idle`** | Kutish / Dam olish | Tabiiy insoniy qorachiq siljishi (sakkadalar) va har 3-5 soniyada avtomatik pirpirash. |
| **`wakeup`** | Uyg'onish ("Xorazmiy!") | Qorachiq kengayadi (dilatsiya), kiber moviy chaqnash va tezkor quvnoq diqqat. |
| **`listen`** | Tinglash ("Labbay!") | Oldinga qaragan diqqat markazi va audio ritmiga mos sekin aylanuvchi nafas oluvchi aura. |
| **`think`** | O'ylash (Groq AI) | Qorachiqlar yuqoriga va yonga o'ylanib qaraydi, atrofida Sci-Fi HUD hisoblash halqasi aylanadi. |
| **`happy`** | Quvnoq / Tabassum | Neon yashil-moviy kuluvchi yoy ko'zlar (`^_^`) va ritmik nafas olish tebranishi. |
| **`blink`** | Pirpirash | Yuqori va pastki qovoqlarning realistik yumilishi va ochilishi. |
| **`left` / `right`** | Yonga qarash | Suhbatdoshga ergashib bosh bilan sinxron bir tomonga qarash. |

### Ko'z Stillari (Skins):
Serial terminaldan quyidagi buyruqlar orqali ko'z dizaynini o'zgartirish mumkin:
* **`style cyber`** — Futuristic Cybernetic AI Eye (Neon halqalar, HUD orbitalari va kiber qorachiq).
* **`style human`** — Realistik inson ko'zi (Gradientli kamalak parda, oq sklera va yorug'lik jilolari).
* **`style pixar`** — Disney/Pixar uslubidagi katta quvnoq robot ko'zi.

---

## 🤖 4. Raspberry Pi 5 Bilan Integratsiya

Robotning Raspberry Pi 5 boshqaruv moduli (`hardware/eyes_controller.py`) ushbu plataga USB orqali ulangan holda JSON xabarlar yuboradi:
```json
{"type": "eye", "state": "happy"}
{"type": "eye", "state": "think"}
```
Plata ushbu JSON xabarlarni mikrosoniyalarda tahlil qilib, ekranda mos animatsiyaga silliq o'tadi.

