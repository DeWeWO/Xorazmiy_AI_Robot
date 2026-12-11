# 🤖 XORAZMIY AI ROBOT

> **Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab** (Urganch, Xorazm) loyihasi.  
> **Yaratuvchi:** Alibek (Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o'quvchisi).  
> **Shior:** *ILMDAN — KELAJAK SARI!*

---

## 📌 1. Loyihaning Umumiy Tavsifi

**XORAZMIY AI ROBOT** — Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab nufuzini oshirish, o'quvchi va mehmonlar bilan o'zbek tilida muloqot qilish, maktab yutuqlarini tanishtirish, datchik ko'rsatkichlarini yetkazish hamda atrofdagi inson va buyumlarni ko'rib tahlil qilish uchun mo'ljallangan gumanoid ko'rinishidagi sun'iy intellektli robotdir.

Ushbu dasturiy ta'minot robotning boshqaruv markazi, 2 ta bo'yin servolari (bosh harakati va yuz trackingi), ko'z emotsiyalari, ko'krak ekrani, ovoz va ko'rish tizimlarini to'liq avtomatlashtirishga qaratilgan.

---

## 🛠️ 2. Texnik Tuzilma va Apparat Qismlari

| Komponent | Vazifasi va Texnik Tavsifi |
| :--- | :--- |
| **Raspberry Pi 5 (8GB)** | **Boshqaruv Markazi (Miya):** Ovozni tanish (Groq Whisper STT), Sun'iy intellekt (Dialog Router & Groq Llama 3.3 70B / Qwen 2.5), O'zbekcha erkak ovozi (Edge-TTS `uz-UZ-SardorNeural`), Ko'krak ekrani (Web UI Server), Sensorlar va Groq Vision kamera nazorati. |
| **ESP32-S3 DualEye N16R8** | **Ko'z Emotsiyalari:** 2 ta 1.28" dumaloq GC9A01 TFT displeylar orqali 6+ xil ko'z animatsiyalari (`idle`, `wakeup`, `listen`, `think`, `happy`, `blink`). RPi 5 bilan USB-Serial (115200 baud) orqali bog'langan. |
| **PCA9685 / ESP32 Servo Drayver** | **Tabiiy Bosh Kinematikasi (2 ta servo):** Bo'yin (Pan/Tilt: gorizontal va vertikal). Suhbat paytida tabiiy bosh irg'ash (`nod`), qiziqib qarash (`tilt_curious`), inkor qilish (`shake`) hamda kamera orqali inson yuzini kuzatish (face tracking) uchun *Cosine S-Curve (Smooth Easing)* algoritmi bilan harakatlanadi. |
| **Raspberry Pi AI Camera (Sony IMX500)** | **Computer Vision:** Inson yuzini topish (boshni suhbatdoshga burish uchun tracking) va Groq Llama 3.2 Vision orqali atrofdagi obyektlarni tanib o'zbek tilida ifodalash. |
| **Ko'krak Ekrani (Chest Display)** | **Vizual Interfeys:** Raspberry Pi 5 da Chromium Kiosk rejimida ishlovchi mahalliy Web UI (FastAPI + WebSocket). Maktab slaydlari, ovoz to'lqini, AI orb, datchik paneli va kamera kadrlari. |
| **BME280 / DHT22 Datchiklari** | **Iqlim Monitoringi:** Xona harorati, havo namligi va atmosfera bosimini o'lchash va ko'krak ekraniga chiqarish. |
| **Audio Tizim** | **Kirish va Chiqish:** Yo'naltirilgan USB/Bluetooth mikrofon (Groq Whisper) va yuqori sifatli karnay (Edge-TTS `uz-UZ-SardorNeural` — erkak ovozi, 44.1 kHz Hi-Fi PCM). |

---

## 🔄 3. 6 Bosqichli Holatlar Mashinasi (State Machine)

Robot quyidagi tartibda ketma-ket ishlaydi:

```mermaid
stateDiagram-v2
    [*] --> IDLE: Tizim ishga tushishi
    IDLE --> WAKEUP: "Xorazmiy!" kalit so'zi
    WAKEUP --> LISTEN: "Labbay, eshitaman!"
    LISTEN --> THINK: Savol yozib olindi (STT)
    LISTEN --> IDLE: 6s kutishdan so'ng jimlik bo'lsa
    THINK --> ACT_SPEAK: Marshrut va javob tayyor
    ACT_SPEAK --> FINISH: Javob o'qildi & harakat bajarildi
    FINISH --> IDLE: 2-3 soniyadan so'ng kutishga qaytish
```

1. **`IDLE` (Kutish):** Ko'zlar oldinga qaraydi va vaqti-vaqti bilan tabiiy pirpiraydi. Ko'krak ekranida maktab slaydlari va ob-havo aylanadi. Servolar xavfsiz Home holatida. Mikrofon faqat "Xorazmiy" so'zini kutadi.
2. **`WAKEUP` (Uyg'onish):** "Xorazmiy!" so'zi aytilishi bilan kamera odam yuzini topib, bo'yin boshni odamga buradi. Ko'zlar diqqat rejimiga o'tadi, robot "Labbay, eshitaman!" deb javob beradi.
3. **`LISTEN` (Tinglash):** Ko'krak ekranida chiroyli audio to'lqin animatsiyasi paydo bo'ladi. Foydalanuvchining gapi yozib olinadi va o'zbekcha matnga aylantiriladi.
4. **`THINK & ROUTE` (O'ylash va Marshrutlash):** Ko'zlar o'ylash animatsiyasiga o'tadi. Dialog Router matnni tahlil qilib, 4 yo'ldan birini tanlaydi:
   - *Maktab / Tanishuv:* PDF bo'yicha rasmiy kafolatlangan javob va bosh harakati (`nod`, `tilt_curious`).
   - *Datchik:* BME280 dan harorat va namlik o'qiladi.
   - *Kamera:* Kadr olinib, obyektlar aniqlanadi.
   - *Umumiy AI:* Groq Qwen/Llama orqali 2-3 gaplik muloyim o'zbekcha javob shakllantiriladi.
5. **`ACT & SPEAK` (Bajarish va Gapirish - Sinxron):** Karnaydan javob o'qiladi, bir vaqtning o'zida bo'yin servolari mos bosh harakatini silliq bajaradi, ko'krak ekranida tegishli ma'lumot aks etadi. O'z ovozini o'zi qayta yozib olmasligi uchun mikrofon vaqtincha bloklanadi.
6. **`FINISH` (Yakunlash):** Bosh servolari sekin boshlang'ich tinch (Home: 90°, 90°) holatga qaytadi, ko'zlar odatiy holatga o'tadi va robot yana `IDLE` rejimiga o'tadi.

---

## 🎭 4. Rasmiy Ssenariylar va Bosh Harakatlari

| Savol | Javob | Bosh Harakati (2 ta Servo) | Ko'z Emotsiyasi |
| :--- | :--- | :--- | :--- |
| **"Isming nima?"** | *"Mening ismim XORAZMIY AI ROBOT. Siz bilan tanishganimdan xursandman!"* | Bosh irg'ash (`nod`) | Quvnoq (`happy`) |
| **"Seni kim yasagan?"** | *"Meni Alibek yasagan. U Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o‘quvchisi."* | Bosh irg'ash (`nod`) | Neytral (`idle`) |
| **"Qayerda yasalgansan?"** | *"Men Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab bilan bog'liq loyiha sifatida yaratilganman."* | Bosh irg'ash (`nod`) | Diqqat (`wakeup`) |
| **"Nima qila olasan?"** | *"Men suhbatlashaman, savollarga javob beraman va ayrim harakatlarni bajara olaman."* | Bosh qiyshaytirish (`tilt_curious`) | Quvnoq (`happy`) |
| **"Aqllimisan?"** | *"Men o'rganishda davom etyapman!"* | Bosh qiyshaytirish (`tilt_curious`) | Quvnoq (`happy`) |
| **"Xayrlashamizmi?"** | *"Yana ko'rishguncha!"* | Ta'zim / bosh egish (`bow_greeting`) | Quvnoq (`happy`) |

---

## 📂 5. Loyiha Papkalar Tuzilmasi

```text
Xorazmiy_AI_Robot/
├── config/
│   ├── protocol.json        # RPi 5, ESP32, Ekran va Servolar ma'lumot protokoli
│   ├── robot_config.json    # Portlar, pinlar, ovoz va apparat sozlamalari
│   └── dialogs.json         # Rasmiy savol-javoblar, harakatlar va promptlar
├── core/
│   ├── __init__.py
│   └── state_machine.py     # 6 bosqichli Master Orchestrator
├── hardware/
│   ├── __init__.py
│   ├── eyes_controller.py   # ESP32-S3 DualEye GC9A01 boshqaruvi
│   ├── servo_controller.py  # Cosine S-Curve Smooth Easing servo kinematikasi
│   └── sensor_manager.py    # BME280 / DHT22 datchiklari integratsiyasi
├── vision/
│   ├── __init__.py
│   └── camera_tracker.py    # Yuzni kuzatish (Face Tracking) va Obyektlarni tanish
├── voice/
│   ├── __init__.py
│   ├── wake_word.py         # "Xorazmiy" uyg'otish so'zi detektori
│   ├── stt.py               # O'zbekcha nutqni matnga aylantirish (STT)
│   ├── tts.py               # O'zbekcha ovoz sintezi (Edge-TTS)
│   └── dialog_router.py     # Agent Miyasi (4 yo'nalishli Intent Router)
├── ui/
│   ├── __init__.py
│   ├── app.py               # FastAPI + WebSocket Ko'krak ekrani serveri
│   └── static/
│       ├── index.html       # Kiosk Dashboard interfeysi
│       ├── style.css        # Futuristic Sci-Fi neon dizayn
│       └── script.js        # Jonli WebSocket muloqot mantiqi
├── docs/                    # Loyiha PDF va rejalari
├── tests/
│   └── test_components.py   # Barcha modullarni avtotest qilish skripti
├── main.py                  # Dasturni ishga tushirish markazi va CLI test terminali
└── requirements.txt         # Kerakli Python kutubxonalari
```

---

## 🚀 6. Ishga Tushirish

### 🍓 A) Raspberry Pi 5 da 1-Click Avtomatik O'rnatish (Tavsiya etiladi):
```bash
git clone https://github.com/dewew/Xorazmiy_AI_Robot.git
cd Xorazmiy_AI_Robot
chmod +x scripts/*.sh
sudo ./scripts/install_rpi.sh
```
*To'liq qo'llanma: [Raspberry Pi 5 Deployment Qo'llanmasi](docs/RPI_DEPLOYMENT_GUIDE.md)*

### 💻 B) Kompyuterda (Windows / Linux) Dasturchi Rejimida Ishga Tushirish:
1. Kutubxonalarni o'rnatish:
   ```bash
   pip install -r requirements.txt
   ```
2. Dasturni ishga tushirish (Raspberry Pi/Linux’da launcher `.env` va audio kutubxona yo‘lini yuklaydi):
   ```bash
   ./scripts/run_robot.sh
   ```
   Windows dasturchi rejimida `python main.py` buyrug'idan foydalaning.
3. Ko'krak ekrani interfeysi:
   Brauzerda `http://localhost:8080` manzilini oching (Raspberry Pi 5 da avtomatik Kiosk rejimida ishlaydi).
4. Terminaldan test qilish:
   `wake` (uyg'otish), `savol seni kim yasagan?`, `head nod`, `eye happy` kabi buyruqlarni kiritish mumkin.

