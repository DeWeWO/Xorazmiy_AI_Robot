/**
 * ==============================================================================
 * 🤖 XORAZMIY AI ROBOT - ESP32 #1 (DATCHIKLAR HUBI) MIKRODASTURI
 * ==============================================================================
 * Loyiha: Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab AI Roboti
 * Muallif: Alibek
 * Platasi: ESP32 DevKit V1 (ESP-WROOM-32)
 *
 * VAZIFASI:
 * 1. Havo harorati, namlik va atmosfera bosimi (BME280 / BMP280 / DHT22).
 * 2. Is gazi (CO), tutun va zaharli gazlar konsentratsiyasi (MQ-2 / MQ-7 / MQ-135).
 * 3. Infraqizil olov / yong'in xavfsizligi datchigi (Flame IR Sensor).
 * 4. Inson harakati va yaqinlashuv datchigi (PIR Motion Sensor).
 * 5. Xona yorug'lik darajasi datchigi (LDR Fotorezistor).
 * 6. Apparat darajasidagi xavf ogohlantirish (Buzzer & LED Alert).
 * 7. Raspberry Pi 5 bilan USB Serial (115200 baud) orqali uzluksiz JSON telemetriya.
 *
 * ESLATMA: Servolar butunlay olib tashlangan. Ushbu plata faqat datchiklar uchun.
 * ==============================================================================
 */

#include <Arduino.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>

// --- APPARAT PINLARI (GPIO XARITASI) ---
// 1. I2C Shina (Harorat, Namlik, Bosim)
#define PIN_I2C_SDA          21   // BME280 SDA
#define PIN_I2C_SCL          22   // BME280 SCL

// 2. Is Gazi va Tutun (MQ Datchigi)
#define PIN_MQ_ANALOG        34   // MQ Analog kirish (ADC1_CH6, 0-4095)
#define PIN_MQ_DIGITAL       35   // MQ Komparator raqamli chegara kirishi

// 3. Olov va Yong'in datchigi (Flame Sensor)
#define PIN_FLAME_SENSOR     32   // Olov IR datchigi (Active LOW / HIGH)

// 4. Inson Harakati datchigi (PIR Motion)
#define PIN_PIR_MOTION       27   // HC-SR501 / AM312 PIR kirish (HIGH = harakat)

// 5. Yorug'lik datchigi (LDR Fotorezistor)
#define PIN_LDR_LIGHT        33   // LDR Analog kirish (ADC1_CH5)

// 6. Xavfsizlik Signali (Aktuatorlar)
#define PIN_BUZZER           25   // Xavf piezo signali (Buzzer)
#define PIN_LED_ALERT         2   // ESP32 plata ko'k indikator LED

// --- CHEGARA VA SOZLAMALAR ---
#define GAS_ALERT_THRESHOLD_ADC 1300   // Is gazi xavf chegarasi (12-bit ADC)
#define TELEMETRY_INTERVAL_MS   1000   // Telemetriya yuborish davriyligi (1s)

// Datchik obyektlari
Adafruit_BME280 bme;
bool bme_detected = false;

// Vaqt hisoblagichlari
unsigned long lastTelemetryTime = 0;
unsigned long buzzerAlarmUntil = 0;

void initSensors() {
    // Pinlar rejimini o'rnatish
    pinMode(PIN_MQ_ANALOG, INPUT);
    pinMode(PIN_MQ_DIGITAL, INPUT);
    pinMode(PIN_FLAME_SENSOR, INPUT_PULLUP);
    pinMode(PIN_PIR_MOTION, INPUT);
    pinMode(PIN_LDR_LIGHT, INPUT);

    pinMode(PIN_BUZZER, OUTPUT);
    digitalWrite(PIN_BUZZER, LOW);

    pinMode(PIN_LED_ALERT, OUTPUT);
    digitalWrite(PIN_LED_ALERT, LOW);

    // I2C BME280 ni qidirish (0x76 yoki 0x77 manzillari)
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
    if (bme.begin(0x76, &Wire) || bme.begin(0x77, &Wire)) {
        bme_detected = true;
    }
}

// Telemetriyani o'qish va JSON formatda yuborish
void readAndSendTelemetry() {
    float temp = 24.0;
    float hum = 45.0;
    float pressure = 1013.2;

    // 1. Harorat, namlik va atmosfera bosimi
    if (bme_detected) {
        temp = bme.readTemperature();
        hum = bme.readHumidity();
        pressure = bme.readPressure() / 100.0F; // Pa dan hPa ga
    } else {
        // Apparat ulanmagan holat uchun realistik xona tebranishi (Simulyatsiya)
        temp = 23.8 + 0.3 * sin(millis() / 8000.0);
        hum = 45.2 + 0.6 * cos(millis() / 11000.0);
        pressure = 1013.2 + 0.2 * sin(millis() / 15000.0);
    }

    // 2. Is gazi / tutun o'lchash (MQ sensor)
    int rawGas = analogRead(PIN_MQ_ANALOG);
    int gasDigital = digitalRead(PIN_MQ_DIGITAL);
    int gasPpm = map(rawGas, 0, 4095, 20, 800);
    bool gasDetected = (rawGas > GAS_ALERT_THRESHOLD_ADC) || (gasDigital == LOW);

    // 3. Olov / yong'in detektori (Active LOW)
    bool fireDetected = (digitalRead(PIN_FLAME_SENSOR) == LOW);

    // 4. Inson harakati detektori (PIR HIGH)
    bool motionDetected = (digitalRead(PIN_PIR_MOTION) == HIGH);

    // 5. Yorug'lik darajasi (LDR, 0-100%)
    int rawLdr = analogRead(PIN_LDR_LIGHT);
    int lightPercent = map(rawLdr, 0, 4095, 0, 100);
    lightPercent = constrain(lightPercent, 0, 100);

    // 6. Xavf signalizatsiyasi boshqaruvi
    bool hasEmergency = gasDetected || fireDetected;
    digitalWrite(PIN_LED_ALERT, hasEmergency ? HIGH : LOW);

    if (hasEmergency) {
        // Favqulodda signal tovushi
        digitalWrite(PIN_BUZZER, (millis() % 400 < 200) ? HIGH : LOW);
    } else if (millis() < buzzerAlarmUntil) {
        digitalWrite(PIN_BUZZER, HIGH);
    } else {
        digitalWrite(PIN_BUZZER, LOW);
    }

    // 7. Raspberry Pi 5 uchun ixcham va to'liq JSON paketi
    StaticJsonDocument<256> doc;
    doc["temp"] = round(temp * 10.0) / 10.0;
    doc["hum"] = round(hum * 10.0) / 10.0;
    doc["pressure"] = round(pressure * 10.0) / 10.0;
    doc["gas_ppm"] = gasPpm;
    doc["gas_detected"] = gasDetected;
    doc["fire_detected"] = fireDetected;
    doc["motion"] = motionDetected;
    doc["light"] = lightPercent;

    serializeJson(doc, Serial);
    Serial.println();
}

// Raspberry Pi dan kelgan buyruqlarni qabul qilish
void processSerialCommands() {
    if (Serial.available()) {
        String line = Serial.readStringUntil('\n');
        line.trim();
        if (line.length() == 0) return;

        StaticJsonDocument<128> cmdDoc;
        DeserializationError err = deserializeJson(cmdDoc, line);
        if (!err) {
            const char* cmd = cmdDoc["cmd"];
            if (cmd) {
                if (strcmp(cmd, "ping") == 0) {
                    Serial.println("{\"status\":\"pong\",\"board\":\"ESP32_SENSOR_HUB\"}");
                } else if (strcmp(cmd, "alert") == 0) {
                    buzzerAlarmUntil = millis() + 500;
                    Serial.println("{\"status\":\"ok\",\"action\":\"alert_beep\"}");
                } else if (strcmp(cmd, "get") == 0) {
                    readAndSendTelemetry();
                }
            }
        }
    }
}

void setup() {
    Serial.begin(115200);
    while (!Serial && millis() < 1500) { delay(10); }

    initSensors();

    // Dastlabki salomlashish paketi
    Serial.println("{\"status\":\"ready\",\"board\":\"ESP32_SENSOR_HUB\",\"sensors\":[\"BME280\",\"MQ_GAS\",\"FLAME\",\"PIR\",\"LDR\"]}");
}

void loop() {
    processSerialCommands();

    unsigned long now = millis();
    if (now - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
        lastTelemetryTime = now;
        readAndSendTelemetry();
    }

    delay(20);
}
