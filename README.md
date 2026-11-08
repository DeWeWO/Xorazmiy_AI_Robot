# 🤖 XORAZMIY AI ROBOT

> **Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab** (Urganch, Xorazm) loyihasi.  
> **Yaratuvchi:** Alibek (Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o'quvchisi).  
> **Shior:** *ILMDAN — KELAJAK SARI!*

---

## 📌 1. Loyihaning Umumiy Tavsifi

**XORAZMIY AI ROBOT** — Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab nufuzini oshirish, o'quvchi va mehmonlar bilan o'zbek tilida muloqot qilish, maktab yutuqlarini tanishtirish, datchik ko'rsatkichlarini yetkazish hamda atrofdagi inson va buyumlarni ko'rib tahlil qilish uchun mo'ljallangan gumanoid ko'rinishidagi sun'iy intellektli robotdir.

Ushbu dasturiy ta'minot robotning **beldan yuqori qismini** (Bosh, bo'yin, ikki qo'l va qisqichlar, ko'zlar, ko'krak ekrani, ovoz va ko'rish tizimlari) to'liq avtomatlashtirishga qaratilgan.

---

## 🛠️ 2. Texnik Tuzilma va Apparat Qismlari

| Komponent | Vazifasi va Texnik Tavsifi |
| :--- | :--- |
| **Raspberry Pi 5 (8GB)** | **Boshqaruv Markazi (Miya):** Ovozni tanish (Groq Whisper STT), Sun'iy intellekt (Dialog Router & Groq Llama 3.3 70B), O'zbekcha erkak ovozi (Edge-TTS `uz-UZ-SardorNeural`), Ko'krak ekrani (Web UI Server), Sensorlar va Groq Vision kamera nazorati. |
| **ESP32-S3 DualEye N16R8** | **Ko'z Emotsiyalari:** 2 ta 1.28" dumaloq GC9A01 TFT displeylar orqali 6+ xil ko'z animatsiyalari (`idle`, `wakeup`, `listen`, `think`, `happy`, `blink`). RPi 5 bilan USB-Serial (115200 baud) orqali bog'langan. |
| **PCA9685 / ESP32 Servo Drayver** | **Silliq Harakatlar Kinematikasi:** Bo'yin (Pan/Tilt) hamda 2 ta qo'l va qisqichlar (jami 6–8 ta servo). Korpusni shikastlamaslik uchun *Cosine S-Curve (Smooth Easing)* algoritmi bilan harakatlanadi. |
| **Raspberry Pi AI Camera (Sony IMX500)** | **Computer Vision:** Inson yuzini topish (boshni suhbatdoshga burish uchun tracking) va Groq Llama 3.2 Vision orqali atrofdagi obyektlarni tanib o'zbek tilida ifodalash. |
| **Ko'krak Ekrani (Chest Display)** | **Vizual Interfeys:** Raspberry Pi 5 da Chromium Kiosk rejimida ishlovchi mahalliy Web UI (FastAPI + WebSocket). Maktab slaydlari, ovoz to'lqini, AI orb, datchik paneli va kamera kadrlari. |
| **BME280 / DHT22 Datchiklari** | **Iqlim Monitoringi:** Xona harorati, havo namligi va atmosfera bosimini o'lchash va ko'krak ekraniga chiqarish. |
| **Audio Tizim** | **Kirish va Chiqish:** Yo'naltirilgan USB mikrofon (Groq Whisper) va kuchaytirgichli karnay (Edge-TTS `uz-UZ-SardorNeural` — o'g'il bola/erkak ovozi, SSML lead-in buferi bilan). |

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
   - *Maktab / Tanishuv:* PDF bo'yicha rasmiy kafolatlangan javob va qo'l harakati.
   - *Datchik:* BME280 dan harorat va namlik o'qiladi.
   - *Kamera:* Kadr olinib, obyektlar aniqlanadi.
   - *Umumiy AI:* Gemini API orqali 2-3 gaplik muloyim javob shakllantiriladi.
5. **`ACT & SPEAK` (Bajarish va Gapirish - Sinxron):** Karnaydan javob o'qiladi, bir vaqtning o'zida servolar mos harakatni silliq bajaradi, ko'krak ekranida tegishli ma'lumot aks etadi. O'z ovozini o'zi qayta yozib olmasligi uchun mikrofon vaqtincha bloklanadi.
6. **`FINISH` (Yakunlash):** Qo'llar va bosh sekin boshlang'ich tinch holatga qaytadi, ko'zlar odatiy holatga o'tadi va robot yana `IDLE` rejimiga o'tadi.

---

## 🎭 4. Rasmiy Ssenariylar va Harakatlar

| Savol | Javob | Bosh / Bo'yin | Qo'l Harakati | Ko'z |
| :--- | :--- | :--- | :--- | :--- |
| **"Isming nima?"** | *"Mening ismim XORAZMIY AI ROBOT. Siz bilan tanishganimdan xursandman!"* | Bosh irg'ash (`nod`) | Qo'l ko'krakka (`hand_to_chest`) | Quvnoq (`happy`) |
| **"Seni kim yasagan?"** | *"Meni Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o'quvchisi Alibek yasagan!"* | Bosh irg'ash (`nod`) | Qo'l ko'krakka (`hand_to_chest`) | Neytral (`idle`) |
| **"Qayerda yasalgansan?"** | *"Men Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab bilan bog'liq loyiha sifatida yaratilganman."* | Bosh irg'ash (`nod`) | Ikkala qo'l ochiladi (`both_arms_open`) | Diqqat (`wakeup`) |
| **"Nima qila olasan?"** | *"Men suhbatlashaman, savollarga javob beraman va ayrim harakatlarni bajara olaman."* | Bosh irg'ash (`nod`) | Kaft yuqoriga tushuntirish (`explain`) | Quvnoq (`happy`) |
| **"Aqllimisan?"** | *"Men o'rganishda davom etyapman!"* | Bosh yonboshga (`tilt_curious`) | Tushuntirish (`explain`) | Quvnoq (`happy`) |
| **"Xayrlashamizmi?"** | *"Yana ko'rishguncha!"* | Bosh egish (`bow_greeting`) | Qo'l silkitish (`wave_hand`) | Quvnoq (`happy`) |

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

1. Kutubxonalarni o'rnatish:
   ```bash
   pip install -r requirements.txt
   ```
2. Dasturni ishga tushirish:
   ```bash
   python main.py
   ```
3. Ko'krak ekrani interfeysi:
   Brauzerda `http://localhost:8080` manzilini oching (Raspberry Pi 5 da avtomatik Kiosk rejimida ishlaydi).
4. Terminaldan test qilish:
   `wake` (uyg'otish), `savol seni kim yasagan?`, `gesture wave_hand`, `eye happy` kabi buyruqlarni kiritish mumkin.

