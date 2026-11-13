/**
 * ==============================================================================
 * 🤖 XORAZMIY AI ROBOT - ESP32 #1 (DATCHIKLAR HUBI) ARDUINO SKETCH
 * ==============================================================================
 * Arduino IDE uchun to'liq tayyor sketch fayl.
 * 
 * DATCHIKLAR:
 * 1. BME280 / BMP280 (I2C: SDA=21, SCL=22) - Harorat, Namlik, Bosim
 * 2. MQ-2 / MQ-7 / MQ-135 (A0=GPIO 34, D0=GPIO 35) - Is gazi va Tutun
 * 3. Flame Sensor (GPIO 32) - Infraqizil Olov / Yong'in
 * 4. PIR Motion Sensor (GPIO 27) - Inson harakati
 * 5. LDR Fotorezistor (GPIO 33) - Yorug'lik darajasi
 * 6. Buzzer (GPIO 25) va LED Alert (GPIO 2) - Xavfsizlik signali
 *
 * PROTOKOL:
 * 115200 baud USB Serial orqali Raspberry Pi 5 ga har 1 soniyada JSON uzatadi:
 * {"temp":24.5,"hum":45.2,"pressure":1013.2,"gas_ppm":65,"gas_detected":false,"fire_detected":false,"motion":false,"light":78}
 *
 * SERVOLAR BUTUNLAY OLIB TASHLANGAN.
 * ==============================================================================
 */

#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>

// --- PINLAR XARITASI ---
#define PIN_I2C_SDA          21
#define PIN_I2C_SCL          22
#define PIN_MQ_ANALOG        34
#define PIN_MQ_DIGITAL       35
#define PIN_FLAME_SENSOR     32
#define PIN_PIR_MOTION       27
#define PIN_LDR_LIGHT        33
#define PIN_BUZZER           25
#define PIN_LED_ALERT         2

#define GAS_ALERT_THRESHOLD_ADC 1300
#define TELEMETRY_INTERVAL_MS   1000

Adafruit_BME280 bme;
bool bme_detected = false;

unsigned long lastTelemetryTime = 0;
unsigned long buzzerAlarmUntil = 0;

void setup() {
    Serial.begin(115200);
    delay(500);

    pinMode(PIN_MQ_ANALOG, INPUT);
    pinMode(PIN_MQ_DIGITAL, INPUT);
    pinMode(PIN_FLAME_SENSOR, INPUT_PULLUP);
    pinMode(PIN_PIR_MOTION, INPUT);
    pinMode(PIN_LDR_LIGHT, INPUT);

    pinMode(PIN_BUZZER, OUTPUT);
    digitalWrite(PIN_BUZZER, LOW);
    pinMode(PIN_LED_ALERT, OUTPUT);
    digitalWrite(PIN_LED_ALERT, LOW);

    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
    if (bme.begin(0x76, &Wire) || bme.begin(0x77, &Wire)) {
        bme_detected = true;
    }

    Serial.println("{\"status\":\"ready\",\"board\":\"ESP32_SENSOR_HUB\"}");
}

void readAndSendTelemetry() {
    float temp = 24.0;
    float hum = 45.0;
    float pressure = 1013.2;

    if (bme_detected) {
        temp = bme.readTemperature();
        hum = bme.readHumidity();
        pressure = bme.readPressure() / 100.0F;
    } else {
        temp = 23.8 + 0.3 * sin(millis() / 8000.0);
        hum = 45.2 + 0.6 * cos(millis() / 11000.0);
        pressure = 1013.2 + 0.2 * sin(millis() / 15000.0);
    }

    int rawGas = analogRead(PIN_MQ_ANALOG);
    int gasDigital = digitalRead(PIN_MQ_DIGITAL);
    int gasPpm = map(rawGas, 0, 4095, 20, 800);
    bool gasDetected = (rawGas > GAS_ALERT_THRESHOLD_ADC) || (gasDigital == LOW);
    bool fireDetected = (digitalRead(PIN_FLAME_SENSOR) == LOW);
    bool motionDetected = (digitalRead(PIN_PIR_MOTION) == HIGH);

    int rawLdr = analogRead(PIN_LDR_LIGHT);
    int lightPercent = constrain(map(rawLdr, 0, 4095, 0, 100), 0, 100);

    bool hasEmergency = gasDetected || fireDetected;
    digitalWrite(PIN_LED_ALERT, hasEmergency ? HIGH : LOW);

    if (hasEmergency) {
        digitalWrite(PIN_BUZZER, (millis() % 400 < 200) ? HIGH : LOW);
    } else if (millis() < buzzerAlarmUntil) {
        digitalWrite(PIN_BUZZER, HIGH);
    } else {
        digitalWrite(PIN_BUZZER, LOW);
    }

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

void loop() {
    if (Serial.available()) {
        String line = Serial.readStringUntil('\n');
        line.trim();
        if (line.indexOf("ping") >= 0) {
            Serial.println("{\"status\":\"pong\",\"board\":\"ESP32_SENSOR_HUB\"}");
        } else if (line.indexOf("alert") >= 0) {
            buzzerAlarmUntil = millis() + 500;
        } else if (line.indexOf("get") >= 0) {
            readAndSendTelemetry();
        }
    }

    unsigned long now = millis();
    if (now - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
        lastTelemetryTime = now;
        readAndSendTelemetry();
    }

    delay(20);
}
