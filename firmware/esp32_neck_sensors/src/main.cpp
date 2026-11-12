/**
 * ==============================================================================
 * 🤖 XORAZMIY AI ROBOT - ESP32 #1 (DATCHIKLAR HUBI) FIRMWARE
 * ==============================================================================
 * Ushbu dastur ESP32 DevKit doskasida ishlaydi:
 * 1. Harorat va Namlik datchigi (BME280 / DHT22 - I2C SDA:21, SCL:22).
 * 2. Is gazi / Tutun datchigi (MQ-2 / MQ-7 / MQ-135 - ADC GPIO 34).
 * 3. Raspberry Pi 5 bilan USB Serial (115200 baud) orqali JSON uzatish:
 *    {"temp": 24.5, "hum": 45.0, "gas_ppm": 85, "gas_detected": false}
 * 4. Xavfli is gazi aniqlanganda apparat LED (GPIO 2) ni yoqish.
 * ==============================================================================
 */

#include <Arduino.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>

// --- PIN SOZLAMALARI ---
#define PIN_MQ_GAS      34   // Is gazi datchigi (Analog ADC)
#define PIN_I2C_SDA     21   // BME280 I2C SDA
#define PIN_I2C_SCL     22   // BME280 I2C SCL
#define PIN_LED_ALERT    2   // Ogohlantirish LED (Builtin)

// Is gazi ostonasi (ADC 12-bit: 0 - 4095)
#define GAS_THRESHOLD_ADC 1200

// Obyektlar
Adafruit_BME280 bme;
bool bme_found = false;

// Vaqt hisoblagichlari
unsigned long lastTelemetryTime = 0;
const unsigned long TELEMETRY_INTERVAL = 1000; // 1 soniyada 1 marta

void setup() {
    Serial.begin(115200);
    pinMode(PIN_LED_ALERT, OUTPUT);
    digitalWrite(PIN_LED_ALERT, LOW);

    // BME280 datchigini ishga tushirish (0x76 yoki 0x77)
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
    if (bme.begin(0x76, &Wire) || bme.begin(0x77, &Wire)) {
        bme_found = true;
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
        // Apparat ulanmagan holat uchun tebranish (Mock fallback)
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
    unsigned long now = millis();
    if (now - lastTelemetryTime >= TELEMETRY_INTERVAL) {
        lastTelemetryTime = now;
        sendTelemetry();
    }

    delay(20);
}
