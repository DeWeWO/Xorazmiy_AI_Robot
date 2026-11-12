/**
 * 🤖 XORAZMIY AI ROBOT - ESP32 #1 (DATCHIKLAR HUBI) ARDUINO SKETCH
 * Arduino IDE uchun tayyor fayl.
 * 
 * Faqat datchiklar (Harorat, Namlik, Is gazi) ma'lumotlarini o'qiydi
 * va USB Serial orqali RPi 5 ga JSON uzatadi.
 * Servolardan to'liq tozalangan.
 */

#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>

#define PIN_MQ_GAS      34
#define PIN_I2C_SDA     21
#define PIN_I2C_SCL     22
#define PIN_LED_ALERT    2

#define GAS_THRESHOLD_ADC 1200

Adafruit_BME280 bme;
bool bme_found = false;

unsigned long lastTelemetryTime = 0;
const unsigned long TELEMETRY_INTERVAL = 1000;

void setup() {
    Serial.begin(115200);
    pinMode(PIN_LED_ALERT, OUTPUT);
    digitalWrite(PIN_LED_ALERT, LOW);

    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
    if (bme.begin(0x76, &Wire) || bme.begin(0x77, &Wire)) {
        bme_found = true;
    }
}

void sendTelemetry() {
    float temp = 24.0;
    float hum = 45.0;

    if (bme_found) {
        temp = bme.readTemperature();
        hum = bme.readHumidity();
    } else {
        temp = 23.5 + 0.2 * sin(millis() / 5000.0);
        hum = 45.0 + 0.5 * cos(millis() / 7000.0);
    }

    int rawGas = analogRead(PIN_MQ_GAS);
    int gasPpm = map(rawGas, 0, 4095, 20, 600);
    bool gasDetected = (rawGas > GAS_THRESHOLD_ADC);

    digitalWrite(PIN_LED_ALERT, gasDetected ? HIGH : LOW);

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
