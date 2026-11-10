# 🧭 XORAZMIY AI ROBOT — MUKAMMAL ISHLAB CHIQISH ROADMAP'I

> **Loyiha nomi:** XORAZMIY AI ROBOT  
> **Muassasa:** Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab (Urganch, Xorazm)  
> **Muallif va loyiha asoschisi:** Alibek (Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o'quvchisi)  
> **Bosh shior:** *ILMDAN — KELAJAK SARI!*  
> **Hujjat maqomi:** Loyihani to'liq topshirish bo'yicha rasmiy bosh reja (Master Blueprint)  
> **Versiya:** 1.0.0 (Production Release Plan)

---

## 📑 MUNDARIJA

1. [Loyihaning Umumiy Falsafasi va Maqsadi](#1-loyihaning-umumiy-falsafasi-va-maqsadi)
2. [1-QISM: Robot Agentining 6 Qadamli Holatlar Mashinasi (State Machine)](#2-1-qism-robot-agentining-6-qadamli-holatlar-mashinasi-state-machine)
3. [2-QISM: Texnologik Stak, Freymvorklar va Uskunalar](#3-2-qism-texnologik-stak-freymvorklar-va-uskunalar)
4. [3-QISM: Ishlash Tezligi (Performance) va Xavfsizlik (Safety) Standartlari](#4-3-qism-ishlash-tezligi-performance-va-xavfsizlik-safety-standartlari)
5. [4-QISM: 6 Bosqichli Dasturlash Roadmap'i va Definition of Done](#5-4-qism-6-bosqichli-dasturlash-roadmapi-va-definition-of-done)
6. [5-QISM: Rasmiy Ssenariylar va Imo-Ishoralar Matritsasi](#6-5-qism-rasmiy-ssenariylar-va-imo-ishoralar-matritsasi)
7. [6-QISM: Loyihaning Papkalar Tuzilmasi](#7-6-qism-loyihaning-papkalar-tuzilmasi)
8. [7-QISM: Ishga Tushirish va Yakuniy Qabul Qilish (Go-Live Checklist)](#8-7-qism-ishga-tushirish-va-yakuniy-qabul-qilish-go-live-checklist)

---

## 🎯 1. Loyihaning Umumiy Falsafasi va Maqsadi

**XORAZMIY AI ROBOT** — Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab nufuzini yuksaltirish, ko'rgazmalar va ta'lim maskanlarida tashrif buyuruvchilar bilan jonli muloqot o'rnatish, maktab tarixi va yutuqlarini tanishtirish, datchiklar orqali xona holatini bildirish hamda inson yuzi va obyektlarni taniy olish qobiliyatiga ega antropomorfik gumanoid robotdir.

Ushbu loyiha doirasida robotning **beldan yuqori qismi** (Bosh va bo'yin 2-DOF Pan/Tilt servolari, ko'zlar, ko'krak ekrani, ovoz va ko'rish tizimlari) to'liq avtomatlashtiriladi.

```mermaid
flowchart LR
    A["Tashrif buyuruvchi"] -->|"Ovoz: 'Xorazmiy!' / Savol"| B["Ovoz & Kamera Moduli"]
    B --> C["Raspberry Pi 5 (Master Agent Miyasi)"]
    C -->|"Ko'z emotsiyalari"| D["ESP32-S3 DualEye GC9A01"]
    C -->|"Silliq bosh kinematikasi"| E["PCA9685 / ESP32 Servolar (Bosh Pan/Tilt)"]
    C -->|"Jonli WebSocket vizual"| F["Ko'krak Ekrani (Web UI Kiosk)"]
    C -->|"O'zbekcha nutq"| G["Karnay (TTS)"]
```

---

## 🔄 2. 1-QISM: Robot Agentining 6 Qadamli Holatlar Mashinasi (State Machine)

Robot agenti hech qachon betartib ishlamaydi. U quyidagi **6 ta izolyatsiya qilingan holat (State)** bo'yicha qat'iy siklda harakat qiladi:

```text
[1. IDLE (Kutish)] ───────► [2. WAKE_UP (Uyg'onish)] ───────► [3. LISTEN (Eshitish)]
        ▲                                                               │
        │                                                               ▼
[6. FINISH (Yakunlash)] ◄─── [5. ACT & SPEAK (Bajarish)] ◄─── [4. THINK & ROUTE (Miya)]
```

### 1-Qadam: `IDLE` (Kutish rejimi — Boshlang'ich sokin holat)
* **Ko'zlar:** To'g'riga qaraydi, har 3–5 soniyada tabiiy ravishda pirpiraydi (`EYE_IDLE` / `EYE_BLINK`).
* **Ko'krak ekrani:** Maktab haqida prezentatsiya slaydlari va BME280 dan o'qilgan harorat/namlik vidjeti aylanib turadi (`idle_presentation`).
* **Servolar:** 2 ta bo'yin servosi (pan, tilt) xavfsiz boshlang'ich (`Home`: 90°, 90°) holatida sokin turadi.
* **Mikrofon:** Fon rejimida faqat **"Xorazmiy"** kalit so'zini (wake-word) poylaydi.
* **O'tish sharti:** Kalit so'z aytilishi bilan darhol **2-Qadam (`WAKE_UP`)** ga o'tadi.

### 2-Qadam: `WAKE_UP` (Uyg'onish va Diqqatni qaratish)
* **Kamera:** Gapirgan odamning yuzini kadrda qidiradi ➔ yuz koordinatasi markaziga nisbatan bo'yin servolari boshni o'sha odamga buradi.
* **Ko'zlar:** `EYE_WAKEUP` (yorqinlashgan, quvnoq diqqat) rejimiga o'tadi.
* **Ko'krak ekrani:** `wake_active` animatsiyasiga o'tadi.
* **Ovoz:** Karnaydan ravon o'zbek tilida: *"Labbay, eshitaman!"* deb javob beradi.
* **O'tish sharti:** Salomlashish so'zi aytib bo'lingach, zudlik bilan **3-Qadam (`LISTEN`)** ga o'tadi.

### 3-Qadam: `LISTEN` (Savolni tinglash va yozib olish)
* **Ko'krak ekrani:** Ovoz to'lqini (audio visualizer wave) animatsiyasini ko'rsatadi (`listening`).
* **Mikrofon:** Suhbatdoshning nutqini yozib oladi (gap tugaguncha yoki maksimal 6.0 soniya).
* **To'xtash sharti:** 
  * Agar 6 soniya davomida hech kim gapirmasa ➔ sikl to'xtatiladi va robot **1-Qadam (`IDLE`)** ga qaytadi.
  * Agar gapirilsa ➔ nutq Speech-To-Text orqali matnga aylantiriladi va **4-Qadam (`THINK & ROUTE`)** ga uzatiladi.

### 4-Qadam: `THINK & ROUTE` (O'ylash va Marshrutlash — Agent Miyasi)
* **Ko'zlar:** `EYE_THINK` (qorachiq yuqoriga yoki chetga qarab o'ylash) animatsiyasiga o'tadi.
* **Ko'krak ekrani:** Neyrotarmoq hisoblash shari (`thinking`) aylanadi.
* **Agent Miyasi (Dialog Router) matnni tahlil qilib, 4 ta yo'nalishdan birini belgilaydi:**
  1. **Maktab / Tanishuv savoli** (*"Seni kim yasagan?", "Isming nima?"* va h.k.) ➔ PDFdagi tayyor rasmiy javob + tabiiy bosh harakati (`nod`, `tilt_curious`).
  2. **Kamera savoli** (*"Oldingda nima bor?", "Bu nima?"*) ➔ Kamera rasmga oladi, obyektlar aniqlanadi, rasm va natija ko'krak ekraniga yuboriladi.
  3. **Ob-havo / Datchik savoli** (*"Xona harorati necha?"*) ➔ BME280 datchigidan raqamlar olinadi, ekranda to'liq datchik paneli ochiladi.
  4. **Umumiy bilim savoli** (*"Al-Xorazmiy kim bo'lgan?"*) ➔ Groq / Gemini AI orqali 2–3 ta qisqa va mazmunli gap bilan javob tuziladi.
* **O'tish sharti:** Javob matni, ko'z emotsiyasi va bosh harakati shakllangach, darhol **5-Qadam (`ACT & SPEAK`)** ga o'tiladi.

### 5-Qadam: `ACT & SPEAK` (Bajarish va Gapirish — Sinxron)
* **Xavfsizlik qoidasi (Muhim!):** Robot gapirayotganda mikrofon vaqtincha bloklanadi (robot o'zining ovozini eshitib, qayta savol deb tushunmasligi uchun).
* **Bir vaqtning o'zida:**
  1. Karnaydan Edge-TTS orqali o'zbek tilida javob o'qiladi.
  2. Bo'yin servolari javobga mos tabiiy bosh harakatini bajaradi (`nod`, `tilt_curious`, `shake`, `bow_greeting`).
  3. Ko'krak ekranida javob matni subtitri yoki kamera tahlili ko'rsatiladi.
* **O'tish sharti:** Ovoz va bosh harakati to'liq tugagach, **6-Qadam (`FINISH`)** ga o'tadi.

### 6-Qadam: `FINISH` (Ishni yakunlash va xavfsiz holatga qaytish)
* Bo'yin servolari sekinlik bilan boshlang'ich tinch (`Home`: 90°, 90°) joyiga qaytadi.
* Ko'zlar odatiy `EYE_IDLE` holatiga o'tadi.
* Ko'krak ekrani 2 soniyadan so'ng yana asosiy prezentatsiya rejimiga o'tadi.
* Sikl to'liq yopiladi va robot **1-Qadam (`IDLE`)** rejimiga qaytib, yangi chaqiruvni kutadi.

---

## 💻 3. 2-QISM: Texnologik Stak, Freymvorklar va Uskunalar

| Tizim qismi | Uskuna (Hardware) | Dasturiy ta'minot / Freymvork | Vazifasi |
| :--- | :--- | :--- | :--- |
| **Boshqaruv Markazi (Miya)** | Raspberry Pi 5 (8GB RAM, Broadcom BCM2712 2.4GHz) | Python 3.11+, Debian 12 (Bookworm), `asyncio` | Barcha modullarni birlashtiruvchi markaziy orkestrator |
| **Ko'z Animatsiyalari** | ESP32-S3 DualEye N16R8 (16MB Flash, 8MB PSRAM) + 2x GC9A01 1.28" Round TFT | C++ / Arduino, `TFT_eSPI`, Non-blocking `millis()` taymerlar | 6+ xil ko'z emotsiyasini 40 FPS chastotada ravon chizish |
| **Harakat Kontrolleri** | PCA9685 16-Channel 12-bit PWM Driver (I2C: 0x40) yoki GPIO PWM + 2 ta servo | Python `adafruit-circuitpython-pca9685`, Cosine S-curve Easing | Bo'yin (Pan/Tilt 2 DOF) bosh kinematikasini silkinishlarsiz boshqarish |
| **Ko'rish Tizimi (Vision)** | Raspberry Pi AI Camera (Sony IMX500 sensor, 12MP) | OpenCV, Groq Vision (llama-3.2-11b) / MobileNet | Yuz trackingi va atrofdagi buyumlarni aniqlash |
| **Ko'krak Ekrani (UI)** | 7–10 dyuymli HDMI/DSI LCD Displey | FastAPI, Uvicorn, WebSockets, HTML5, Vanilla CSS3, JS, Chromium Kiosk | Maktab slaydlarini, audio to'lqinni va datchik panelini ekranda ko'rsatish |
| **Iqlim Datchigi** | BME280 (I2C: 0x76) yoki DHT22 | Python `adafruit-circuitpython-bme280` | Harorat, namlik va havo bosimini o'lchash |
| **Ovoz Tizimi** | USB/Bluetooth Shovqinsiz Mikrofon + Yuqori sifatli Karnay | Groq Whisper (`whisper-large-v3-turbo`), Edge-TTS (`uz-UZ-SardorNeural`) | Wake-word ("Xorazmiy"), o'zbekcha STT va o'zbekcha erkak TTS |
| **Katta Til Modeli (LLM)** | Groq Cloud (Llama 3.3 70B / Qwen 2.5) + Gemini zaxirasi | `groq`, `google-generativeai` | Umumiy bilimlarga oid savollarga o'zbekcha qisqa javob qaytarish |

---

## ⚡ 4. 3-QISM: Ishlash Tezligi (Performance) va Xavfsizlik (Safety) Standartlari

### 1. Ishlash Tezligi va Kechikish (Latency Budget) Mezonlari:
* **Wake-word reaktsiya tezligi:** "Xorazmiy" so'zi aytilgandan so'ng robot **< 350 ms** ichida javob berishi va ko'zini yoqishi shart.
* **Ko'z animatsiyalari FPS:** ESP32-S3 da GC9A01 ekranlariga kadr uzatish chastotasi **≥ 35–40 FPS** bo'lishi kerak.
* **TTS Audio boshlanishi:** Savol matni olingandan so'ng ovoz eshitilishi **< 1.0 soniya** ichida boshlanishi shart (Edge-TTS + RAM ijro).
* **Ekran yangilanishi:** RPi 5 dan WebSocket orqali ko'krak ekraniga ma'lumot uzatish kechikishi **< 50 ms**.

### 2. Mexanik Xavfsizlik va Korpus Himoyasi:
* **Smooth/Easing (S-Curve) Algoritmi:** Servolarga hech qachon to'g'ridan-to'g'ri keskin burchak buyrug'i berilmaydi. Harakat quyidagi kosinusli formula asosida silliqlanadi:
  $$\theta(t) = \theta_{start} + (\theta_{target} - \theta_{start}) \cdot \frac{1 - \cos(\pi \cdot t)}{2}$$
  Bu algoritm servolarning tezlanish va tormozlanishini muloyimlashtirib, 3D-bosilgan plastik korpus va reduktor tishlarini sinishdan saqlaydi.
* **Dasturiy chegaralar (Software Limits):** 2 ta bo'yin servosi uchun xavfsiz chegaralar:
  * Bo'yin gorizontal burilish (Pan): `20° – 160°` (Home: 90°)
  * Bo'yin vertikal egilish (Tilt): `40° – 140°` (Home: 90°)

### 3. Elektr Ta'minoti va GND Xavfsizligi:
* **Alohida quvvat manbai:** Servolar hech qachon Raspberry Pi 5 ning 5V pinidan oziqlantirilmaydi! Bosh servolari uchun alohida 5V/6V kamida 2A-3A quvvat beriladi.
* **Umumiy yerlash (Common GND):** RPi 5 ning GND pini, ESP32 ning GND pini va Servo quvvat manbaining GND pini bitta nuqtada o'zaro tutashtirilishi shart. Aks holda signal chiziqlarida parazit shovqinlar paydo bo'lib, servolar qaltiraydi.

### 4. Akustik Xavfsizlik (Acoustic Feedback Protection):
* Robot gapirayotgan paytda STT mikrofon oqimi dasturiy jihatdan to'liq bloklanadi (Mute). Faqat karnaydan ovoz to'liq chiqib bo'lgach, mikrofonga 300 ms kechikish bilan qayta ruxsat beriladi.

### 5. Xatoliklarga Chidamlilik (Fail-Safe & Watchdog):
* Agar tashqi internet uzilsa: Tizim to'xtab qolmaydi, PDF dagi maktab ssenariylariga to'liq oflayn rejimda javob beraveradi.
* Agar BME280 datchigi uzilib qolsa: Tizim avtomatik virtual simulyatsiyaga o'tadi va ko'krak ekraniga xavfsiz qiymatlarni chiqaradi.
* Agar kamera uzilsa: Bosh harakatlari tasodifiy (ambient wandering) rejimida davom etadi.

---

## 🚀 5. 4-QISM: 6 Bosqichli Dasturlash Roadmap'i va Definition of Done

Kod yozish jarayonida tartibsizlik yuzaga kelmasligi uchun ishlab chiqish quyidagi **6 ta mustaqil bosqichga (Phase)** bo'lingan:

```mermaid
gantt
    title Xorazmiy AI Robot Dasturlash Bosqichlari
    dateFormat  YYYY-MM-DD
    section Dasturlash
    Phase 1 (JSON Protokol va Arxitektura)    :done, 2026-11-01, 2d
    Phase 2 (Ko'z ESP32 va Servo Kinematika)  :done, 2026-11-03, 3d
    Phase 3 (Ko'krak Ekrani Kiosk + Datchik)  :done, 2026-11-06, 3d
    Phase 4 (Kamera Yuz Tracking va Vision)   :done, 2026-11-09, 3d
    Phase 5 (Ovoz Wake-word, STT, Router, TTS):done, 2026-11-12, 4d
    Phase 6 (Master Orchestrator va RPi 5 Deploy):done, 2026-11-16, 3d
```

---

### 🟢 Phase 1: Kontrakt & Arxitektura (JSON Protokol)
* **Boshlanish nuqtasi:** Taqdimot va texnik talablar tahlil qilinadi.
* **Bajariladigan ishlar:**
  1. RPi 5, ESP32-S3, PCA9685 va Web UI o'rtasidagi aloqa shartnomasini (`config/protocol.json`) yaratish.
  2. Robot parametrlarini saqlovchi konfiguratsiya faylini (`config/robot_config.json`) ishlab chiqish.
  3. Maktab dialoglari va promptlarini (`config/dialogs.json`) shakllantirish.
* **Definition of Done (Qachon tugagan hisoblanadi?):**
  * Barcha harakatlar, ko'z emotsiyalari, ekran rejimlari va xabar formatlari JSON sxemasida tasdiqlangan va testdan muvaffaqiyatli o'tgan bo'lishi kerak.

---

### 🟢 Phase 2: Ko'zlar va Servolar Boshqaruvi (Hardware Control)
* **Boshlanish nuqtasi:** Phase 1 protokoli tasdiqlangach.
* **Bajariladigan ishlar:**
  1. ESP32-S3 DualEye GC9A01 uchun blokirovkasiz C++ proshivkasini (`firmware/esp32_eyes/esp32_eyes.ino`) yozish.
  2. RPi 5 da ko'z kontrolleri drayverini (`hardware/eyes_controller.py`) yaratish.
  3. PCA9685 uchun *Cosine S-Curve* kinematika modulini (`hardware/servo_controller.py`) ishlab chiqish.
  4. Apparat qismlarini tekshirish skriptini (`scripts/test_hardware.py`) tuzish.
* **Definition of Done (Qachon tugagan hisoblanadi?):**
  * Terminaldan test buyruq berilganda 2 ta bo'yin servosi (Pan/Tilt) silkinishsiz kerakli burchakka o'tishi va ESP32-S3 ekranlarida ko'z animatsiyalari qotmasdan almashishi kerak.

---

### 🟢 Phase 3: Ko'krak Ekrani (Chest Display Web UI) + Datchik
* **Boshlanish nuqtasi:** Ko'z va servo modullari ajratib olingach.
* **Bajariladigan ishlar:**
  1. FastAPI va WebSocket brauzer serverini (`ui/app.py`) qurish.
  2. Sci-Fi Neon uslubidagi interfeysni (`ui/static/index.html`, `style.css`, `script.js`) yaratish.
  3. Rejimlarni joriy qilish: Maktab slaydlari, ovoz to'lqini, sun'iy intellekt hisoblash shari, datchiklar paneli, kamera oynasi.
  4. BME280/DHT22 datchik drayverini (`hardware/sensor_manager.py`) ulash.
* **Definition of Done (Qachon tugagan hisoblanadi?):**
  * Brauzerda sahifa Kiosk rejimida to'liq ochilib, WebSocket orqali kelgan buyruqqa binoan animatsiyalar uzluksiz almashishi, datchik harorati real vaqtda yangilanishi kerak.

---

### 🟢 Phase 4: Kamera, Speaker Lock-On va Face Tracking (Sony IMX500 / OpenCV)
* **Boshlanish nuqtasi:** Ekran va apparat drayverlari tayyor bo'lgach.
* **Bajarilgan senior-darajadagi ishlar:**
  1. RPi AI Camera (Sony IMX500) yoki USB kameradan kadr o'qish modulini (`vision/camera_tracker.py`) yaratish va simulyatsiya HUD interfeysi bilan boyitish.
  2. **Multi-Person Speaker Lock-On & Centroid Tracker:**
     * Kadrda bir nechta odam bo'lganda robotning ikkilanib (jitter) boshni u yoqdan-bu yoqqa silkitishini 100% yo'qotish.
     * "Xorazmiy!" kalit so'zi aytilgan lahzada asosiy suhbatdosh tanlanadi va unga nishon qulflanadi (`lock_speaker_target()`).
     * Spatial Centroid Coherence: Suhbat davomida boshqa yangi odamlar kadrga kirsa ham robot faqat o'sha birinchi suhbatdoshga ergashadi.
     * 25 kadr (~1.5s) tolerans bilan yo'qotishdan himoya (suhbatdosh ko'z yumsa yoki biroz burilsa ham nishon yo'qolmaydi).
  3. **Ultra-Past Kechikish (<15ms):** Kadr 0.5x masshtabda qayta ishlanib, CPU yuki 4 barobar kamaytirildi (Raspberry Pi 5 da 30+ FPS barqaror ishlash kafolati).
  4. **Bo'yin Servolari Kinematikasi (Smooth Easing & Deadband):**
     * 3.5% / 2.0° Deadband filtri servolarning titrashi (chatter) va shovqinini yo'qotadi.
     * EMA (Exponential Moving Average) va Cosine S-Curve orqali bosh insoniy ravonlikda buriladi.
     * Fiziologik xavfsiz chegaralar (Pan: 35°-145°, Tilt: 75°-115°).
  5. **Ko'rish Tahlili (Vision Scanning):** "Oldingda nima bor?" so'ralganda ekranda 1.0s oldindan kamera ochilishi, kadr siqilishi (480x360 75% JPEG) va TTS tugaguncha displey ochiq turishi.
* **Definition of Done (Qachon tugagan hisoblanadi?):**
  * Inson gapirganda robot nishonni qulflab, boshini unga qaratadi, kadrda odamlar ko'paysa ham suhbatdoshdan chalg'imaydi, suhbat tugagach nishonni bo'shatib `Home (90°, 90°)` holatiga xavfsiz qaytadi.

---

### 🟢 Phase 5: Ovoz Tizimi va AI Agent Miyasi
* **Boshlanish nuqtasi:** Vision va Web UI tayyor bo'lgach.
* **Bajarilgan senior-darajadagi ishlar:**
  1. 400ms Pre-Roll VAD buferi va fonetik variantlar bilan boyitilgan "Xorazmiy" kalit so'zi detektori (`voice/wake_word.py`).
  2. In-memory WAV oqimi va Whisper lug'at prompt inyeksiyasi bilan tezkor STT (`voice/stt.py`).
  3. Zero-disk in-memory streaming, -75dB dither (Bluetooth pop/glitch bartaraf etildi) va tezkor jumlalar keshi (0.01 ms kechikish) bilan Edge-TTS (`voice/tts.py` — `uz-UZ-SardorNeural`).
  4. Kontekstli xotira (`self.history`) va multi-turn davomiy suhbat bilan Dialog Router (`voice/dialog_router.py`).
* **Definition of Done (Qachon tugagan hisoblanadi?):**
  * "Xorazmiy!" deb chaqirilganda robot 0ms da uyg'onadi, savolga mos o'zbekcha ifodali javob beradi va 3.8s davomiy savolni kutadi.

---

### 🟢 Phase 6: Master Orchestrator, RPi 5 1-Click O'rnatish va Systemd Deploy
* **Boshlanish nuqtasi:** Barcha 5 ta mustaqil modul sinovdan o'tgach.
* **Bajarilgan senior-darajadagi ishlar:**
  1. **6 Bosqichli Markaziy State Machine (`core/state_machine.py`):** Barcha apparat (bo'yin servolari, ESP32 ko'zlar, datchik) va dasturiy (Wake-word, STT, Groq Qwen router, Edge-TTS, Kiosk Web UI) modullarni yagona zanjirga birlashtirish.
  2. **Interaktiv CLI Boshqaruvi (`main.py`):** Dasturchi uchun qulay terminal interfeysi, fonda (headless/systemd) ishlaganda avtomatik o'chish himoyasi bilan.
  3. **RPi 5 1-Click Avtomatik O'rnatish Skripti (`scripts/install_rpi.sh`):**
     * Debian Bookworm 64-bit da PEP 668 talablariga mos `.venv` yaratish.
     * I2C (`dtparam=i2c_arm=on`), Kamera (`camera_auto_detect=1`) va audio drayverlarini faollashtirish.
     * Foydalanuvchini `audio`, `video`, `i2c`, `dialout`, `bluetooth`, `gpio` guruhlariga bir zumda qo'shish.
     * PortAudio, PyAudio, BlueZ, OpenCV, PulseAudio va Chromium bog'liqliklarini to'liq o'rnatish.
  4. **Systemd Avtomatik Xizmati (`systemd/xorazmiy-robot.service`):**
     * Raspberry Pi 5 yoqilganda avtomatik ishga tushish (`Restart=always`, `RestartSec=4s`).
     * `XDG_RUNTIME_DIR` va `PULSE_SERVER` soketlarini to'g'ri ko'rsatib, fonda audio va mikrofondan uzilishlarsiz foydalanish.
  5. **Ko'krak Ekrani Kiosk Avto-Start (`scripts/start_kiosk.sh` va `autostart/xorazmiy-kiosk.desktop`):**
     * FastAPI serveri tayyor bo'lishini kutib, so'ng Chromiumni Wayland/X11 da to'liq ekranga ochish.
     * Kursorni yashirish va ekran o'chib qolishining (screensaver blanking) oldini olish.
  6. **Bluetooth va Audio Avtomatizatsiyasi (`scripts/pair_bluetooth.sh`, `scripts/setup_audio.sh`):**
     * Quloqchin/karnay va mikrofonni avtomatik skanerlash, juftlash va 100% balandlik bilan asosiy audio qurilma qilib belgilash.
  7. **To'liq Tizim Diagnostikasi (`scripts/diagnostics_rpi.sh`):**
     * 8 bosqichli tezkor apparat va dasturiy holat auditini o'tkazish.
  8. **O'rnatish va Foydalanish Qo'llanmasi (`docs/RPI_DEPLOYMENT_GUIDE.md`):**
     * RPi 5 uskunalar pinout jadvali, ulanish qoidalari va muammolarni bartaraf etish yo'riqnomasi.
* **Definition of Done (Qachon tugagan hisoblanadi?):**
  * Tizim RPi 5 da bitta buyruq (`sudo ./scripts/install_rpi.sh`) orqali o'rnatilishi, Raspberry Pi 5 yoqilganda fon xizmati va ko'krak ekrani avtomatik ko'tarilishi, odam chaqirganda nishonni qulflab javob berishi va barcha testlar (`tests/test_components.py`) 100% muvaffaqiyatli o'tishi shart.

---

## 🎭 6. 5-QISM: Rasmiy Ssenariylar va Bosh Harakatlari Matritsasi

Taqdimot hujjatiga binoan quyidagi savollarga robotning xatti-harakati 100% muvofiqlashtirilgan:

| Savol Kalit So'zlari | Robotning O'zbekcha Javobi | Bosh Harakati (2 ta Servo) | Ko'z Holati | Ko'krak Ekrani |
| :--- | :--- | :--- | :--- | :--- |
| **"Isming nima?"** | *"Mening ismim XORAZMIY AI ROBOT. Siz bilan tanishganimdan xursandman!"* | Bosh irg'ash (`nod`) | Quvnoq (`happy`) | Matn subtitri |
| **"Seni kim yasagan?"** | *"Meni Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o'quvchisi Alibek yasagan!"* | Bosh irg'ash (`nod`) | Neytral (`idle`) | Matn subtitri |
| **"Qayerda yasalgansan?"** | *"Men Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab bilan bog'liq loyiha sifatida yaratilganman."* | Bosh irg'ash (`nod`) | Diqqat (`wakeup`) | Maktab slaydi |
| **"Nima qila olasan?"** | *"Men suhbatlashaman, savollarga javob beraman va ayrim harakatlarni bajara olaman."* | Bosh qiyshaytirish (`tilt_curious`) | Quvnoq (`happy`) | Matn subtitri |
| **"Aqllimisan?"** | *"Men o'rganishda davom etyapman!"* | Bosh qiyshaytirish (`tilt_curious`) | Quvnoq (`happy`) | AI orb animatsiyasi |
| **"Xayrlashamizmi?"** | *"Yana ko'rishguncha!"* | Bosh egish (`bow_greeting`) | Quvnoq (`happy`) | Xayrlashuv vizuali |
| **"Oldingda nima bor?"** | *"Kameram orqali men [obyekt nomlari]ni ko'rib turibman."* | Yuzga qarash (`track_target`) | Diqqat (`wakeup`) | Kamera tahlil oynasi |
| **"Xona harorati necha?"** | *"Hozir xona harorati X daraja, namlik esa Y foiz."* | Bosh irg'ash (`nod`) | Diqqat (`wakeup`) | Datchiklar paneli |

---

## 📁 7. 6-QISM: Loyihaning Papkalar Tuzilmasi

```text
Xorazmiy_AI_Robot/
├── config/
│   ├── protocol.json        # Rasmiy JSON aloqa protokoli (RPi, ESP32, Ekran)
│   ├── robot_config.json    # Pinlar, burchaklar, portlar va sozlamalar
│   └── dialogs.json         # Rasmiy savol-javoblar, harakatlar lug'ati
├── core/
│   ├── __init__.py
│   └── state_machine.py     # 6 bosqichli Master State Machine
├── firmware/
│   └── esp32_eyes/
│       └── esp32_eyes.ino   # ESP32-S3 DualEye GC9A01 uchun Arduino kodi
├── hardware/
│   ├── __init__.py
│   ├── eyes_controller.py   # Serial orqali ko'z emotsiyalarini yuboruvchi drayver
│   ├── servo_controller.py  # Cosine S-curve Smooth Easing servo kinematikasi
│   └── sensor_manager.py    # BME280 / DHT22 iqlim datchiklari moduli
├── vision/
│   ├── __init__.py
│   └── camera_tracker.py    # Sony IMX500 yuz tracking va obyekt tanish
├── voice/
│   ├── __init__.py
│   ├── wake_word.py         # "Xorazmiy" kalit so'zi detektori
│   ├── stt.py               # Nutqni matnga aylantirish (STT)
│   ├── tts.py               # O'zbekcha tabiiy ovoz sintezi (Edge-TTS)
│   └── dialog_router.py     # 4 yo'nalishli Agent Miyasi
├── ui/
│   ├── __init__.py
│   ├── app.py               # FastAPI + WebSocket ko'krak ekrani serveri
│   └── static/
│       ├── index.html       # Kiosk Dashboard interfeysi
│       ├── style.css        # Futuristic Sci-Fi neon dizayn
│       └── script.js        # Jonli WebSocket muloqot mijoz kodi
├── scripts/
│   ├── run_robot.sh         # Linux/RPi tizimida to'liq ishga tushirish skripti
│   ├── start_kiosk.sh       # Chromium Kiosk rejimini ochish skripti
│   └── test_hardware.py     # Apparatni kalibrovka qilish va sinash menyusi
├── tests/
│   └── test_components.py   # Avtomatlashtirilgan integratsiya testlari
├── docs/
│   ├── ROADMAP.md           # Ushbu mukammal reja va bosh yo'riqnoma
│   ├── XORAZMIY_AI_ROBOT_taqdimot.pdf
│   └── Google AI Studio Export 2026-11-08.pdf
├── .env.example             # API kalitlar shabloni (GEMINI_API_KEY)
├── requirements.txt         # Python kutubxonalari
├── main.py                  # Dasturni ishga tushirish markazi va CLI terminal
└── README.md                # Loyiha umumiy tanishtiruv hujjati
```

---

## ✅ 8. 7-QISM: Ishga Tushirish va Yakuniy Qabul Qilish (Go-Live Checklist)

Loyiha to'liq topshirilgan deb hisoblanishi uchun quyidagi nazorat ro'yxati (Checklist) bo'yicha sinovdan o'tkaziladi:

- [x] **Protokol:** `protocol.json` da barcha harakat va ko'z nomlari aniq belgilangan.
- [x] **Ko'zlar:** ESP32-S3 da GC9A01 dumaloq ekranlarida ko'z animatsiyalari qotmasdan ishlaydi.
- [x] **Servolar:** Bo'yin servolari (Pan/Tilt 2 ta servo) silkinishlarsiz, kosinusli S-curve bilan silliq harakatlanadi.
- [x] **Ko'krak ekrani:** Brauzerda Kiosk rejimida maktab slaydlari, ovoz to'lqini va AI orb uzluksiz almashadi.
- [x] **Datchiklar:** BME280 dan olingan xona harorati va namligi ekranda aks etadi.
- [x] **Kamera:** Yuz ko'ringanda bosh odamga buriladi, obyektlar o'zbek tilida aniqlanadi.
- [x] **Wake-word:** "Xorazmiy" so'zi aytilganda robot 350 ms ichida "Labbay, eshitaman!" deb javob beradi.
- [x] **Ovozli dialog:** Taqdimotdagi savollarga rasmiy javob beriladi, qolgan savollar Gemini AI ga yo'naltiriladi.
- [x] **Avtonom sikl:** Suhbat yakunlangach, barcha qismlar xavfsiz Home holatiga qaytib, siklni yopadi.

