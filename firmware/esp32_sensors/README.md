# 🌡️ ESP32 #1 - Datchiklar Hubi (Sensors Hub) Firmware

Ushbu mikrodastur **Xorazmiy AI Robot**ining atrof-muhitni his qilish va xavfsizlik datchiklarini boshqaruvchi **ESP32 DevKit V1** platasi uchun mo'ljallangan.

> [!IMPORTANT]
> **DIQQAT: SERVOLAR TO'LIQ OLIB TASHLANGAN!**
> Loyiha arxitekturasida hech qanday servo motorlar ishlatilmaydi. Ushbu plata **faqat ekologik va xavfsizlik datchiklari** ma'lumotlarini yig'ib, Raspberry Pi 5 ga uzatish uchun xizmat qiladi.

---

## 📌 1. Qo'llab-quvvatlanadigan Datchiklar

| № | Datchik Turi | Modeli | O'lchanadigan Ko'rsatkich | Ulanish Interfeysi |
|---|---|---|---|---|
| 1 | **Harorat, Namlik va Bosim** | `BME280` / `BMP280` | Harorat (°C), Namlik (%), Bosim (hPa) | I2C (SDA / SCL) |
| 2 | **Is Gazi va Zaharli Tutun** | `MQ-7` / `MQ-2` / `MQ-135` | Is gazi (CO), Tutun konsentratsiyasi (PPM) | Analog ADC + Digital |
| 3 | **Olov va Yong'in Xavfi** | `Flame IR Sensor` | Olov / alanga nuri | Digital Kirish |
| 4 | **Inson Harakati** | `PIR (HC-SR501 / AM312)` | Inson mavjudligi / yaqinlashuvi | Digital Kirish |
| 5 | **Yorug'lik Darajasi** | `LDR Fotorezistor` | Xona yorug'ligi (0 - 100%) | Analog ADC |
| 6 | **Ovozli Signalizatsiya** | `Active Piezo Buzzer` | Favqulodda xavf signali | Digital Chiqish |
| 7 | **Vizual Xavf Chirog'i** | `Builtin Blue LED` | Holat va trevoga indikatori | Digital Chiqish |

---

## 🔌 2. ESP32 Pinlar Ulanish Xaritasi (Pinout & Wiring)

ESP32 platasi 30-pin yoki 38-pin DevKit bo'lishi mumkin. Quyidagi pinlar har qanday standart ESP32 da mavjud:

```
                          ESP32 DevKit V1
                       +-------------------+
                       | [ ] [USB TYPE-C]  |
                 3V3 --| 3V3           GND |-- GND (Umumiy Yer)
                       | EN             23 |-- 
  Flame Sensor [D0] ---| 36(VP)         22 |-- [SCL] BME280
    MQ Sensor [A0] ----| 34             1 |-- TXD0 (USB Serial)
    MQ Sensor [D0] ----| 35             3 |-- RXD0 (USB Serial)
       LDR Light [A0] -| 32             21 |-- [SDA] BME280
   Flame Sensor [D0] --| 33             19 |-- 
      PIR Motion [OUT] | 25             18 |-- 
                       | 26              5 |-- 
       Active Buzzer --| 27(TX2)         4 |-- (Zaxira DHT22)
                       | 14              0 |-- 
                       | 12              2 |-- [LED] Built-in Alert LED
                       | 13             15 |-- 
                 GND --| GND           GND |-- GND
                 VIN --| 5V(VIN)       3V3 |-- 3V3
                       +-------------------+
```

### Aniq Pinlar Jadvali:

| Datchik / Qurilma | Datchik Pini | ESP32 GPIO Pini | Ta'minot (VCC) | Izoh |
|---|---|---|---|---|
| **BME280 (I2C)** | `SDA` | **`GPIO 21`** | `3.3V` | I2C Ma'lumot liniyasi |
| | `SCL` | **`GPIO 22`** | `3.3V` | I2C Soat (Clock) liniyasi |
| | `VCC` | `3.3V` | `3.3V` | Qat'iy 3.3V ga ulanadi |
| | `GND` | `GND` | `GND` | Umumiy massa |
| **MQ Sensor (Is Gazi)** | `A0 (Analog)` | **`GPIO 34`** | `5V (VIN)` | 12-bit ADC1_CH6 (0-4095) |
| | `D0 (Digital)` | **`GPIO 35`** | `5V (VIN)` | Chegara komparatori (ixtiyoriy) |
| | `VCC` | `VIN (5V)` | `5V` | Isitgich uchun 5V talab qilinadi |
| | `GND` | `GND` | `GND` | Umumiy massa |
| **Flame (Olov) Sensor** | `D0` | **`GPIO 32`** | `3.3V / 5V` | Active LOW (Olov ko'rganda LOW) |
| | `GND` | `GND` | `GND` | Umumiy massa |
| **PIR (Harakat) Sensor** | `OUT` | **`GPIO 27`** | `5V` | Harakatda HIGH (3.3V mantiq) |
| | `GND` | `GND` | `GND` | Umumiy massa |
| **LDR (Yorug'lik)** | `A0` | **`GPIO 33`** | `3.3V` | 12-bit ADC1_CH5 (Yorug'lik darajasi) |
| | `GND` | `GND` | `GND` | Umumiy massa |
| **Active Buzzer** | `+ (Signal)` | **`GPIO 25`** | `3.3V / 5V` | Xavf tug'ilganda signal berish |
| | `- (GND)` | `GND` | `GND` | Umumiy massa |
| **Alert LED** | Ichki | **`GPIO 2`** | Ichki | Platadagi ko'k LED |

> [!TIP]
> **Nima uchun ADC1 pinlari (GPIO 32, 33, 34, 35) tanlangan?**
> ESP32 mikrokontrollerida ADC2 pinlari WiFi yoqilganda bloklanadi. Datchiklar uchun tanlangan barcha analog pinlar **ADC1** blokiga tegishli bo'lib, WiFi yoqilgan yoki o'chirilgan holatda ham 100% barqaror ishlaydi.

---

## 📡 3. Raspberry Pi 5 Bilan Serial Protokol

* **Baudrate:** `115200`
* **Format:** Bir qatorda bitta JSON paketi (`\n` bilan tugaydi).
* **Davriylik:** Har `1000 ms` (1 soniyada 1 marta uzluksiz).

### Telemetriya Paketi Namunasi:
```json
{
  "temp": 24.5,
  "hum": 45.2,
  "pressure": 1013.2,
  "gas_ppm": 65,
  "gas_detected": false,
  "fire_detected": false,
  "motion": false,
  "light": 78
}
```

### JSON Kalitlari:
* `temp` (float): Xona harorati (°C).
* `hum` (float): Nisbiy havo namligi (%).
* `pressure` (float): Atmosfera bosimi (hPa).
* `gas_ppm` (int): Gaz va tutun konsentratsiyasi (PPM).
* `gas_detected` (bool): Xavfli is gazi aniqlanganda `true` (Robot darhol qizil ogohlantirishga o'tadi).
* `fire_detected` (bool): Olov/alanga aniqlanganda `true`.
* `motion` (bool): Inson harakati aniqlanganda `true`.
* `light` (int): Xona yorug'ligi (0 - 100%).

---

## 💻 4. Plataga Dasturni Yozish (Flashing)

### Usul 1: PlatformIO Orqali (Tavsiya etiladi)
Loyiha papkasida turib terminalda quyidagi buyruqni bering:
```bash
# PlatformIO orqali to'g'ridan-to'g'ri yuklash:
pio run -e esp32-sensors --target upload

# Serial monitorni kuzatish:
pio device monitor -b 115200
```

### Usul 2: Arduino IDE Orqali
1. Arduino IDE ni oching.
2. `firmware/esp32_sensors/esp32_sensors.ino` faylini oching.
3. Platani tanlang: `Tools -> Board -> ESP32 Arduino -> ESP32 Dev Module`.
4. Kerakli kutubxonalarni o'rnating (`Sketch -> Include Library -> Manage Libraries`):
   * `ArduinoJson` (v7)
   * `Adafruit BME280 Library`
   * `Adafruit Unified Sensor`
5. `Upload` tugmasini bosing.

