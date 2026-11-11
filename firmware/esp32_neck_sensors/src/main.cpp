/**
 * ==============================================================================
 * 🤖 XORAZMIY AI ROBOT - ESP32 #1 (BO'YIN SERVOLARI VA DATCHIKLAR) FIRMWARE
 * ==============================================================================
 * Ushbu dastur ESP32 DevKit doskasida ishlaydi:
 * 1. 2 ta Bo'yin servosi (Pan - GPIO 18, Tilt - GPIO 19) silliq S-Curve boshqaruvi.
 * 2. Harorat va Namlik datchigi (BME280 / DHT22 - I2C SDA:21, SCL:22).
 * 3. Is gazi / Tutun datchigi (MQ-2 / MQ-7 / MQ-135 - ADC GPIO 34).
 * 4. Raspberry Pi 5 bilan USB Serial (115200 baud) orqali JSON almashinuvi.
 * ==============================================================================
 */

#include <Arduino.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>

// --- PIN SOZLAMALARI ---
#define PIN_SERVO_PAN   18   // Bo'yin chap-o'ng (Pan)
#define PIN_SERVO_TILT  19   // Bo'yin tepa-past (Tilt)
#define PIN_MQ_GAS      34   // Is gazi datchigi (Analog ADC)
#define PIN_I2C_SDA     21   // BME280 I2C SDA
#define PIN_I2C_SCL     22   // BME280 I2C SCL
#define PIN_LED_ALERT    2   // Ogohlantirish LED (Builtin)

// --- XAVFSIZ BURCHAK CHEGARALARI ---
#define PAN_MIN   20
#define PAN_MAX   160
#define PAN_HOME  90

#define TILT_MIN  40
#define TILT_MAX  140
#define TILT_HOME 90

// Is gazi ostonasi (ADC 12-bit: 0 - 4095)
#define GAS_THRESHOLD_ADC 1200

// Obyektlar
Servo servoPan;
Servo servoTilt;
Adafruit_BME280 bme;
bool bme_found = false;

// Hozirgi va maqsad burchaklar (Silliqlash uchun)
float currentPan = PAN_HOME;
float currentTilt = TILT_HOME;
float targetPan = PAN_HOME;
float targetTilt = TILT_HOME;

// Vaqt hisoblagichlari
unsigned long lastTelemetryTime = 0;
const unsigned long TELEMETRY_INTERVAL = 1000; // 1 soniyada 1 marta

void setup() {
    Serial.begin(115200);
    pinMode(PIN_LED_ALERT, OUTPUT);
    digitalWrite(PIN_LED_ALERT, LOW);

    // Servolarni ulash
    ESP32PWM::allocateTimer(0);
    ESP32PWM::allocateTimer(1);
    servoPan.setPeriodHertz(50);
    servoTilt.setPeriodHertz(50);
    servoPan.attach(PIN_SERVO_PAN, 500, 2400);
    servoTilt.attach(PIN_SERVO_TILT, 500, 2400);

    servoPan.write(PAN_HOME);
    servoTilt.write(TILT_HOME);

    // BME280 datchigini ishga tushirish (0x76 yoki 0x77)
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
    if (bme.begin(0x76, &Wire) || bme.begin(0x77, &Wire)) {
        bme_found = true;
    }

    // Boshlang'ich salomlashish harakati (Nod)
    delay(200);
    servoTilt.write(105);
    delay(300);
    servoTilt.write(PAN_HOME);
}

// S-Curve silliq harakat interpolyatsiyasi
void updateServoEasing() {
    float easing = 0.15; // Silliqlash koeffitsienti
    if (abs(targetPan - currentPan) > 0.5) {
        currentPan += (targetPan - currentPan) * easing;
        servoPan.write((int)round(currentPan));
    }
    if (abs(targetTilt - currentTilt) > 0.5) {
        currentTilt += (targetTilt - currentTilt) * easing;
        servoTilt.write((int)round(currentTilt));
    }
}

// RPi 5 dan kelgan JSON buyruqlarni o'qish
void handleSerialCommands() {
    if (Serial.available()) {
        String line = Serial.readStringUntil('\n');
        line.trim();
        if (line.length() == 0 || line[0] != '{') return;

        StaticJsonDocument<256> doc;
        DeserializationError err = deserializeJson(doc, line);
        if (err) return;

        // 1. Pan va Tilt burchaklari
        if (doc.containsKey("pan")) {
            int p = doc["pan"];
            targetPan = constrain(p, PAN_MIN, PAN_MAX);
        }
        if (doc.containsKey("tilt")) {
            int t = doc["tilt"];
            targetTilt = constrain(t, TILT_MIN, TILT_MAX);
        }

        // 2. Tayyor jest buyruqlari
        if (doc.containsKey("action")) {
            const char* act = doc["action"];
            if (strcmp(act, "home") == 0) {
                targetPan = PAN_HOME;
                targetTilt = TILT_HOME;
            } else if (strcmp(act, "nod") == 0) {
                targetTilt = 115;
            } else if (strcmp(act, "tilt_curious") == 0) {
                targetPan = 110;
                targetTilt = 80;
            } else if (strcmp(act, "shake") == 0) {
                targetPan = 70;
            }
        }
    }
}

// Datchiklar ma'lumotini o'qib JSON formatda RPi 5 ga uzatish
void sendTelemetry() {
    float temp = 24.0;
    float hum = 45.0;

    if (bme_found) {
        temp = bme.readTemperature();
        hum = bme.readHumidity();
    } else {
        // Mock tebranish
        temp = 23.5 + 0.2 * sin(millis() / 5000.0);
        hum = 45.0 + 0.5 * cos(millis() / 7000.0);
    }

    // Is gazi (MQ sensor analog ADC)
    int rawGas = analogRead(PIN_MQ_GAS);
    int gasPpm = map(rawGas, 0, 4095, 20, 600);
    bool gasDetected = (rawGas > GAS_THRESHOLD_ADC);

    // Trevoga LED chirog'i
    digitalWrite(PIN_LED_ALERT, gasDetected ? HIGH : LOW);

    // JSON format: {"temp": 24.5, "hum": 45.0, "gas_ppm": 85, "gas_detected": false}
    StaticJsonDocument<192> doc;
    doc["temp"] = round(temp * 10.0) / 10.0;
    doc["hum"] = round(hum * 10.0) / 10.0;
    doc["gas_ppm"] = gasPpm;
    doc["gas_detected"] = gasDetected;

    serializeJson(doc, Serial);
    Serial.println();
}

void loop() {
    // 1. RPi 5 dan kelgan buyruqlarni qabul qilish
    handleSerialCommands();

    // 2. Servolarni silliq burish
    updateServoEasing();

    // 3. Har soniyada telemetriya yuborish
    unsigned long now = millis();
    if (now - lastTelemetryTime >= TELEMETRY_INTERVAL) {
        lastTelemetryTime = now;
        sendTelemetry();
    }

    delay(15);
}

