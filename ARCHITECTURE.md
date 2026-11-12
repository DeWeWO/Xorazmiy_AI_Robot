# XORAZMIY AI ROBOT — BLUETOOTH AUDIO & AI SYSTEM ARCHITECTURE (`ARCHITECTURE.md`)

Ushbu hujjat **XORAZMIY AI ROBOT** (Raspberry Pi 5 + Bluetooth Mic/Speaker + ESP32) dasturiy ta’minotining qat’iy arxitekturasi hisoblanadi. Kod yozuvchi AI Agent ushbu qoidalarga 100% amal qilishi shart.

---

## 1. APPARAT VA ULANISHLAR ARXITEKTURASI

* **Asosiy Miya:** Raspberry Pi 5 (Raspberry Pi OS 64-bit, PipeWire Audio).
* **Audio Kirish/Chiqish (BLUETOOTH):** Bluetooth Mikrofon va Bluetooth Karnay.
* **Kamera:** Raspberry Pi Camera (`picamera2` yoki OpenCV).
* **Ko‘krak Ekrani (Chest Display):** RPi 5 ga ulangan ekran (FastAPI + WebSocket + Chromium Kiosk).
* **ESP32 #1 (Datchiklar Hubi):** USB Serial (`/dev/ttyUSB0` yoki `/dev/ttyACM0`, `115200 baud`) — Harorat, Namlik, Is gazi (MQ) datchiklari. (Servolardan to'liq tozalangan, barcha ortiqcha yuklama va tok tebranishlari 100% bartaraf etilgan).
* **ESP32 #2 (DualEye 1.28" Display):** USB Serial — Ko‘z animatsiyalari platasi.

---

## 2. PAPKALAR TUZILMASI (PROJECT STRUCTURE)

```text
xorazmiy_robot/
├── .env                        # GROQ_API_KEY va port sozlamalari
├── config.py                   # Konstantalar, kalit so'zlar, tayyor javoblar
├── main.py                     # Asosiy State Machine (Orkestrator)
├── assets/
│   └── audio_cache/            # Oldindan tayyorlangan .wav fayllar ("wakeup.wav" va h.k.)
├── services/
│   ├── bt_audio_engine.py      # BLUETOOTH Keep-Alive Player + Uzluksiz Ring-Buffer Mic
│   ├── stt_service.py          # Groq Whisper STT (whisper-large-v3-turbo + Uzbek prompt)
│   ├── tts_service.py          # Tezkor In-Memory TTS + Bluetooth Wake-Padding
│   ├── intent_router.py        # Buyruqlarni 4 yo'nalishga (FIXED, SENSOR, VISION, CHAT) ajratuvchi
│   ├── llm_vision_service.py   # Groq Text (Llama-3.3-70B) va Groq Vision (Llama-4-Scout)
│   ├── camera_service.py       # Kameradan rasm olish va Base64 ga o'girish
│   └── esp32_bridge.py         # ESP32 Serial aloqa (Harorat, Namlik, Is gazi datchiklari)
└── ui/
    ├── server.py               # FastAPI + WebSocket server (Ko'krak ekrani uchun)
    └── static/
        └── index.html          # Ko'krak ekrani UI (Prezentatsiya, Datchiklar, Kamera)
```

---

## 3. BLUETOOTH AUDIO MUAMMOLARI VA QAT’IY YECHIMLARI (`services/bt_audio_engine.py`)

Bluetooth mikrofon va karnay oddiy simli audiodan tubdan farq qiladi: Bluetooth’da kodek kechikishi (latency) va "Auto-Sleep" bor. Agent quyidagi **3 ta qat’iy qoidani** kodda qo‘llashi shart:

### QOIDA 1: Bluetooth Karnayda boshidagi harflar va so‘zlar uzilib qolmasligi (Bluetooth Keep-Alive)
* **Muammo:** Bluetooth karnay 2 soniya jimlikdan so‘ng "Standby" (uyqu) rejimiga o‘tadi. TTS boshlanganda Bluetooth uyg‘onguncha birinchi 400–600ms ovoz (boshidagi so‘zlar) yutilib ketadi.
* **QAT’IY YECHIM:**
  1. **Continuous Keep-Alive Stream:** `pygame.mixer` (yoki `sounddevice`) dastur yonganda 1 marta ishga tushiriladi va hech qachon `quit()` qilinmaydi. Fon kanalida (`Channel 0`) doimiy ravishda eshitilmaydigan (`volume = 0.001`) past chastotali signal (yoki 0-bitli oqim) cheksiz siklda (`loops=-1`) aylantirib turiladi. Bu Bluetooth A2DP/HFP radio kanalini **doimiy uyg‘oq (Active)** ushlab turadi!
  2. **Bluetooth Pre-Padding (450ms):** Har qanday TTS audio buferi (`BytesIO`) boshiga ijrodan oldin **450ms jimlik (silence header)** qo‘shiladi. Natijada birinchi harf va bo‘g‘in **100% aniq, kesilmasdan** eshitiladi.

### QOIDA 2: "Xorazmiy" kalit so‘zidan keyin komandani 100% eshitish (HECH QANDAY `flush` VA `sleep` YO‘Q!)
* **Muammo:** Bluetooth mikrofonda stream yopib-ochilsa yoki `"Labbay, eshitaman!"` dan keyin `sleep` / `flush` qilinsa, Bluetooth profil almashib qoladi yoki odamning gapirgan birinchi so‘zlari o‘chib ketadi.
* **QAT’IY YECHIM:**
  1. **Single Persistent Input Stream:** Mikrofon oqimi (`16000 Hz, Mono, int16`) dastur yonganda **1 marta ochiladi** va dastur o‘chguncha **HECH QACHON to‘xtatilmaydi (`stop_stream` qilinmaydi) va `flush` qilinmaydi!**
  2. **`adjust_for_ambient_noise()` TAQIQLANADI:** Asosiy siklda shovqinni qayta o‘lchash qat’iyan man etiladi.
  3. **Rolling Ring-Buffer + Overlap Recording:**
     * `"Xorazmiy"` kalit so‘zi aniqlangan soniyadanoq yozib olish (`command_buffer`) **darhol boshlanadi** (kutish `0ms`!).
     * `"Labbay, eshitaman!"` (`wakeup.wav`) parallel ravishda yangraydi, lekin mikrofon yozishdan to‘xtamaydi.
     * **Matn darajasida o‘z-ovozini filtrlash (Text-Level Echo Strip):** Agar mikrofon `"Labbay, eshitaman!"` ovozini ham qo‘shib yozib olgan bo‘lsa (masalan, STT dan `"Labbay eshitaman oldingda nima bor"` matni chiqsa), kod matnning boshidagi `"labbay"`, `"eshitaman"` so‘zlarini `regex` bilan olib tashlaydi va toza `"oldingda nima bor"` komandasini qoldiradi!
     * **Natija:** Foydalanuvchi *"Xorazmiy, oldingda nima bor?"* deb to‘xtamasdan gapirsa ham, yoki *"Xorazmiy"* deb *"Labbay, eshitaman"* ni eshitib keyin gapirsa ham — komanda **100% to‘liq** ushlanadi!

### QOIDA 3: Dinamik VAD (Gap tugashini to‘g‘ri kutish)
* Kalit so‘zdan keyin komanda yozib olishda:
  * Odam gap boshlashini kutish (`speech_start_timeout`): **5.0 soniya** (`"Labbay, eshitaman"` tugab, odam bemalol gap boshlashi uchun yetarli vaqt).
  * Odam haqiqiy gapini boshlagandan keyin (`RMS > threshold`), to **1.0 soniya to‘liq jimlik** bo‘lmaguncha yozishni to‘xtatmaslik.
  * Maksimal komanda uzunligi: **8.0 soniya**.

---

## 4. TEZKOR STT VA TTS ARXITEKTURASI (GROQ + EDGE-TTS)

### 1. STT (`services/stt_service.py` — Groq Whisper Turbo)
Bluetooth mikrofondan olingan audio diskka yozilmasdan (`io.BytesIO` orqali) Groq’ning eng tezkor **`whisper-large-v3-turbo`** modeliga yuboriladi:

```python
transcription = groq_client.audio.transcriptions.create(
    file=("cmd.wav", wav_bytes_io),
    model="whisper-large-v3-turbo",
    language="uz",
    temperature=0.0,
    prompt=(
        "Xorazmiy, oldingda nima bor, nimani ko'ryapsan, qo'limdagi nima, bu nima, "
        "havo harorati necha, namlik qancha, is gazi bormi, gaz sezilyaptimi, "
        "isming nima, seni kim yasagan, qayerda yasalgansan, Ali ustoz."
    )
)
```
**Post-Processing (Tozalash):**
STT dan qaytgan matndan `"labbay"`, `"eshitaman"`, `"xorazmiy"` kabi kirish so‘zlari olib tashlanadi, faqat sof buyruq qoldiriladi.

### 2. Ultra-Tezkor TTS (`services/tts_service.py`)
1. **Tayyor Audio Kesh (`assets/audio_cache/`):** Tez-tez ishlatiladigan frazalar (`"Labbay, eshitaman!"`, `"Hozir ko‘raman..."`, maktab haqidagi tayyor javoblar) dastur yonganda `.wav` qilib keshlanadi (har birining boshida 450ms Bluetooth wake-padding bilan). Ular internet kutmasdan **0.01s** ichida yangraydi.
2. **Groq Javoblarini Tez O‘qish:**
   * Groq’dan kelgan matn (1–2 gap) xotirada (`io.BytesIO`) `edge-tts` (`uz-UZ-MadinaNeural`, `rate="+10%"`) orqali sintez qilinadi, boshiga `450ms` silence pad qo‘shilib, darhol Bluetooth Keep-Alive mikseriga uzatiladi.

---

## 5. AQLLI BUYRUQ YO‘NALTIRUVCHI (`services/intent_router.py`)

Agent komandalarni adashtirmasligi uchun `intent_router.py` matnni aniq **4 ta yo‘nalishga** bo‘ladi:

### 1-YO‘NALISH: `VISION_QUERY` (Kamera — "Oldingda nima bor?")
* **Kalit so‘zlar:** `["oldingda", "nimani ko'r", "nima bor", "qo'limda", "bu nima", "qara", "ko'rchi", "ro'para", "kamera", "ko'rsat"]`
* **Algoritm:**
  1. Darhol keshdan `"Hozir ko‘raman..."` (`checking_cam.wav`) eshittiriladi.
  2. `camera_service` kamerani ochib (yoki doimiy issiq turgan kameradan) `640x480` kadrni oladi (JPEG Base64).
  3. Ko‘krak ekraniga rasm chiqariladi (`VISION` rejimi).
  4. **Groq Vision API** (`meta-llama/llama-4-scout-17b-16e-instruct`) ga rasm + savol yuboriladi:
     * *Prompt:* `"Rasmda nima ko'rayotganingni faqat o'zbek tilida, aniq va qisqa (1-2 gapda) aytib ber. Belgilar ishlatma."*
  5. Javob ekranda rasm tagiga yoziladi va Bluetooth karnay orqali o‘qib beriladi.

### 2-YO‘NALISH: `SENSOR_QUERY` (ESP32 — Harorat, Namlik, Is gazi)
* **Kalit so‘zlar:** `["harorat", "issiq", "sovuq", "daraja", "gradus", "namlik", "havo", "gaz", "is gazi", "tutun", "hid", "datchik", "xona"]`
* **Algoritm:**
  1. `esp32_bridge` fonda har soniyada ESP32 dan o‘qib turgan tayyor qiymatlarni oladi:
     `{"temp": 24.5, "hum": 45.0, "gas_ppm": 85, "gas_detected": false}`
  2. Ko‘krak ekraniga `SENSORS` rejimi (Harorat termometri, Namlik foizi va Is gazi holati animatsiyasi) chiqariladi.
  3. Javob matni shakllantiriladi (yoki Groq’ga shu JSON berilib, foydalanuvchi savoliga mos 1 gaplik javob olinadi):
     * Masalan: *"Hozir havo harorati 24 yarim daraja, namlik 45 foiz. Havoda is gazi yoki zararli gaz sezilmayapti, hammasi me’yorda."*
  4. TTS orqali darhol eshittiriladi.

### 3-YO‘NALISH: `FIXED_DIALOG` (Maktab haqida tayyor savollar)
* **Kalit so‘zlar:** `["isming", "kim yasagan", "kim yaratgan", "qayerda yasalgan", "qaysi maktab"]`
* **Algoritm:** Groq va TTS kutmasdan, tayyor keshdagi `.wav` javob (`0.01s` ichida) eshittiriladi va ekranga chiqariladi.

### 4-YO‘NALISH: `GENERAL_CHAT` (Boshqa har qanday savol)
* **Model:** Groq `llama-3.3-70b-versatile` (`temperature=0.3`, `max_tokens=100`).
* **System Prompt:** *"Sen Muhammad al-Xorazmiy maktabining Xorazmiy AI robotisan. Seni Ali ustoz yasagan. Savolga faqat o'zbek tilida, juda qisqa (1-2 gapda, maksimal 30 so'z) va aniq javob ber. Hech qanday markdown (*, #) ishlatma."*
* Javob ekranga chiqariladi va TTS orqali o‘qib eshittiriladi.

---

## 6. ESP32 SERIAL ALOQA VA EKRAN SINXRONIZATSIYASI (`services/esp32_bridge.py`)

1. **Alohida Thread:** ESP32 bilan Serial aloqa (`115200 baud`) alohida oqimda (`daemon=True`) ishlaydi.
2. **ESP32 JSON Formati (ESP32 ➔ RPi 5):**
   ```json
   {"temp": 25.0, "hum": 48.0, "gas_ppm": 120, "gas_detected": false}
   ```
3. **Ekranda Jonli Ko‘rsatish:** Har safar ESP32 dan yangi ma’lumot kelganda, WebSocket orqali Ko‘krak ekranidagi (`ui/static/index.html`) harorat, namlik va is gazi ko‘rsatkichlari jonli yangilanadi.
4. **Avtomatik Is Gazi Trevoogasi (Auto-Alert):** Agar `gas_detected == true` bo‘lsa, robot darhol ekranda qizil ogohlantirish animatsiyasini yoqadi va ovozli xabar beradi.

---

## 7. AGENT UCHUN QAT’IY TEKSHIRUV RO‘YXATI (IMPLEMENTATION CHECKLIST)

Agent kodni yozib bo‘lgach, quyidagi bandlarni tekshirishi shart:
- [ ] Bluetooth mikrofon stream’i hech qachon yopilmaydi va `"Labbay, eshitaman"` dan keyin **HECH QANDAY `flush()` yoki `sleep()` qilinmaydi**.
- [ ] STT matnidan `"labbay, eshitaman"` aks-sadosi matn darajasida (regex bilan) tozalanadi, foydalanuvchi gapi kesilmaydi.
- [ ] Bluetooth karnay uxlab qolib boshidagi harflarni yutmasligi uchun **Keep-Alive silent stream** va **450ms audio pre-padding** yoqilgan.
- [ ] *"Oldingda nima bor"* kabi savollarda kamera rasmga olib, Groq Vision (`meta-llama/llama-4-scout-17b-16e-instruct`) orqali aniqlaydi va TTS qiladi.
- [ ] Harorat, namlik va is gazi ESP32 dan Serial orqali o‘qilib, ham ekranda animatsiya bilan ko‘rsatiladi, ham so‘ralganda TTS orqali aytiladi.