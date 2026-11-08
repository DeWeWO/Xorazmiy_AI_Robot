# ⚡ XORAZMIY AI ROBOT — GROQ INTEGRATSIYASI VA OVOZ TIZIMI MUKAMMAL REJASI

> **Loyiha:** XORAZMIY AI ROBOT (Muhammad al-Xorazmiy maktabi, Urganch)  
> **Asosiy maqsad:** Groq Cloud API (STT, LLM, Vision) hamda Edge-TTS (`uz-UZ-SardorNeural` — erkak kishi ovozi) asosida robotning to'liq bepul, o'ta tezkor (Ultra-Low Latency) AI miyasi va ovoz tizimini 100% yopish.  
> **Fayl joylashuvi:** `docs/GROQ_INTEGRATION_PLAN.md`

---

## 🎯 1. UMUMIY KONSEPSIYA VA ME'MORIY CHIZMA

Groq robotning 3 ta eng og'ir qismini eng yuqori tezlikda va **mutlaqo bepul** hal qiladi:
1. **STT (Eshitish):** `whisper-large-v3` / `whisper-large-v3-turbo` — O'zbekcha nutqni bir zumda (150–250 ms) matnga o'giradi.
2. **AI Miya (Fikrlash va Harakat tanlash):** `llama-3.3-70b-versatile` / `qwen/qwen3.8-27b` — Tizim prompti asosida robot shaxsiyatini (Alibek, Xorazmiy maktabi) saqlab, Structured JSON formatda javob, ko'z va qo'l harakatlarini chiqaradi.
3. **Vision (Ko'rish):** `llama-3.2-11b-vision-preview` — Kamera kadrini qabul qilib, oldidagi buyumlar va insonlarni o'zbek tilida tasvirlab beradi.
4. **TTS (O'zbekcha Erkak Ovozi):** Edge-TTS (`uz-UZ-SardorNeural`) — Tabiiy, jarangdor va faqat o'g'il bola/erkak kishi ovozida javob beradi.

```mermaid
flowchart TD
    User(["Foydalanuvchi"]) -->|"Ovozli savol"| Mic["Mikrofon (Audio buffer)"]
    Mic -->|"WAV fayl/oqim"| Groq_STT["Groq Whisper Large v3 (STT)"]
    Groq_STT -->|"O'zbekcha matn"| Router["Dialog Router (Agent Miyasi)"]

    Router -->|"1. Tayyor maktab savoli bo'lsa"| Fixed["dialogs.json (Lokal tezkor yo'l)"]
    Router -->|"2. Kamera savoli ('Oldingda nima bor?')"| CamFrame["Kamera Kadri (Base64)"]
    CamFrame --> Groq_Vision["Groq Llama 3.2 Vision"]
    Router -->|"3. Umumiy savollar"| Groq_LLM["Groq Llama 3.3 70B (JSON Mode)"]

    Fixed --> OutputPack["Javob Paketi: Matn + Imo-ishora + Ko'z + Ekran"]
    Groq_Vision --> OutputPack
    Groq_LLM --> OutputPack

    OutputPack -->|"Matn"| Edge_TTS["Edge-TTS (uz-UZ-SardorNeural)"]
    OutputPack -->|"Gesture / Eye"| Hardware["ESP32 Ko'zlar & PCA9685 Servolar"]
    OutputPack -->|"UI Mode"| Screen["Ko'krak Ekrani (Web UI)"]
    Edge_TTS -->|"Erkak ovozidagi nutq"| Speaker["Karnay"]
```

---

## 🎙️ 2. OVOZ TIZIMI REJASI (ERKAK OVOZI + GROQ WHISPER)

### 2.1. Ovoz Sintezi (TTS — Text-to-Speech)
* **Ovoz modeli:** `uz-UZ-SardorNeural` (Microsoft Edge Neural Voice).
* **Qoida:** Loyihaning barcha joylaridan oldingi ayol ovozi (`MadinaNeural`) butunlay chiqarib tashlanadi va faqat **Sardor** ovozi qat'iy o'rnatiladi.
* **Xususiyatlari:**
  * Ovoz turi: O'zbekcha yosh yigit/o'g'il bola tembri.
  * O'qish tezligi: `+0%` (ravon, tabiiy).
  * Balandlik/Pitch: `+0Hz`.
  * Xarajat: 100% BEPUL, API kalit talab qilmaydi.

### 2.2. Nutqni Tanish (STT — Speech-to-Text via Groq)
* **Model:** `whisper-large-v3-turbo` yoki `whisper-large-v3`.
* **Til kodi:** `uz` (O'zbek tili).
* **Tezlik:** Audio olingandan so'ng 150–300 ms ichida transkripsiya tayyor bo'ladi.
* **Akustik himoya:** Robot (Sardor ovozi bilan) gapirayotgan paytda mikrofon oqimi dasturiy bloklanadi, aks holda robot o'z ovozini o'zi qayta yozib oladi.

---

## 🧠 3. AGENT MIYASI VA DIALOGLAR REJASI (GROQ LLM)

### 3.1. Shaxsiyat va Tizim Prompti (System Prompt)
Robotga beriladigan qat'iy tizim prompti:
```text
Siz Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab (Urganch shahri) loyihasi bo'lgan 'XORAZMIY AI ROBOT'siz.
Sizni maktab o'quvchisi Alibek yasagan.
Siz o'g'il bola/yosh yigit obrazidasiz, muloyim, zukko va ilm-fanga qiziqtiruvchi ruhda so'zlaysiz.
Javoblaringiz doimo qisqa (2-3 ta ixcham gap), lo'nda va faqat o'zbek tilida bo'lishi shart.
Hech qachon o'zingizni xorijiy kompaniya modeli yoki robot emas deb aytmang.
```

### 3.2. Structured JSON Mode (Harakatlarni boshqaruvchi miya)
Groq LLM faqat quruq matn qaytarmaydi. U javob bilan birga ko'z holati va servo imo-ishorasini ham JSON shaklida chiqaradi:
```json
{
  "response_text": "Al-Xorazmiy buyuk alloma, algebra fanining asoschisidir. Maktabimiz faxr bilan uning nomini tashiydi!",
  "eye": "happy",
  "gesture": "both_arms_open",
  "head": "nod",
  "screen_mode": "speaking"
}
```

---

## 👁️ 4. VISION — KAMERA KO'RISH TIZIMI (GROQ VISION)

### 4.1. Model va Integratsiya
* **Model:** `llama-3.2-11b-vision-preview` (Groq multimodal modeli).
* **Ishlash mexanizmi:**
  1. Foydalanuvchi *"Oldingda nima bor?"*, *"Bu nima?"*, *"Qo'limda nima ko'ryapsan?"* deb so'raydi.
  2. Raspberry Pi AI Camera (yoki noutbuk veb-kamerasi) darhol bitta kadr (JPEG) oladi.
  3. Kadr Base64 formatga o'tkazilib, Groq Vision API ga yuboriladi.
  4. Prompt: *"Ushbu rasmda robot oldida nimalar turganini o'zbek tilida 1-2 gapda aniq aytib ber."*
  5. Groq Vision 400 ms ichida tahlil qilib javob qaytaradi.
  6. Olingan kadr va aniqlangan obyektlar birdaniga ko'krak ekraniga chiqariladi.

---

## 📋 5. AMALGA OSHIRISHNING ANIQ BOSQICHLARI (ACTION PLAN)

Groq va yangi ovoz tizimini to'liq yopish uchun quyidagi 5 ta vazifa ketma-ket bajariladi:

### 1-Vazifa: Muhit va Konfiguratsiyani yangilash
* `.env` fayliga `GROQ_API_KEY` parametrini kiritish (`.env.example` ni yangilash).
* `config/robot_config.json` faylida:
  * TTS ovozini `uz-UZ-MadinaNeural` dan `uz-UZ-SardorNeural` ga o'zgartirish.
  * AI provayderini `groq` ga, modellarini `llama-3.3-70b-versatile`, `whisper-large-v3-turbo` va `llama-3.2-11b-vision-preview` ga sozlash.

### 2-Vazifa: `voice/tts.py` ni Erkak ovoziga o'tkazish
* Standart ovozni qat'iy `uz-UZ-SardorNeural` qilish.
* Audio generatsiya va ijro tezligini tekshirish.

### 3-Vazifa: `voice/stt.py` ga Groq Whisper drayverini qo'shish
* Foydalanuvchi ovozini mikrofon orqali yozib olib, to'g'ridan-to'g'ri Groq Whisper API ga yuborish.
* Internet uzilganda yoki API xato berganda zaxira (fallback) tizimini o'rnatish.

### 4-Vazifa: `voice/dialog_router.py` ni Groq LLM ga ulash
* Groq SDK (`groq` kutubxonasi) integratsiyasi.
* Qat'iy ssenariylar (`dialogs.json`) tezkor javob berishi uchun saqlanadi, qolgan barcha savollar Groq Llama 3.3 ga uzatiladi.
* Harakatlarni tanlovchi JSON parser yozish.

### 5-Vazifa: `vision/camera_tracker.py` ga Groq Vision funksiyasini ulash
* Kameradagi kadrni Groq Vision modeliga yuborib, o'zbekcha tasvir tahlilini olish funksiyasini qo'shish.
* Natijani ko'krak ekraniga uzatish.

---

## ⏱️ 6. TEZLIK (LATENCY) VA CHEKLOVLAR (LIMITS)

| Operatsiya | Mo'ljallangan Tezlik | Groq Modeli / Dvigatel |
| :--- | :--- | :--- |
| **STT (Ovozni matnga aylantirish)** | 180 – 280 ms | `whisper-large-v3-turbo` |
| **LLM (Miya fikrlashi va qaror)** | 150 – 250 ms | `llama-3.3-70b-versatile` |
| **Vision (Kamerani ko'rib tushunish)**| 350 – 500 ms | `llama-3.2-11b-vision-preview` |
| **TTS (Sardor ovozida o'qish)** | 200 – 400 ms | Edge-TTS `uz-UZ-SardorNeural` |
| **Umumiy kutish vaqti (End-to-End)** | **~1.0 – 1.3 soniya** | *(Insoniy suhbat uchun ideal me'yor)* |

---

## 🔒 7. DEFINITION OF DONE (QACHON TO'LIQ BITGAN HISOBLANADI?)

1. Mikrofonga o'zbekcha savol berilganda Groq Whisper uni to'liq va aniq taniy olsa.
2. Savol umumiy yoki fan haqida bo'lsa, Groq LLM o'zbek tilida Alibek va Xorazmiy maktabi shaxsiyati nomidan qisqa javob qaytarsa.
3. "Oldingda nima bor?" deb biror buyum ko'rsatilganda, Groq Vision uni tanib aytsa.
4. Barcha javoblar faqat va faqat **Sardor (erkak kishi/o'g'il bola)** ovozida yangrasa.
5. Butun jarayon 1.5 soniyadan oshmagan vaqtda amalga oshsa.

