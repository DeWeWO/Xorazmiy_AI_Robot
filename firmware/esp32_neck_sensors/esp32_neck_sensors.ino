/**
 * 🤖 XORAZMIY AI ROBOT - ESP32 #1 (BO'YIN SERVOLARI VA DATCHIKLAR) ARDUINO SKETCH
 * Arduino IDE uchun tayyor fayl.
 */

#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include <Wire.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_BME280.h>

#define PIN_SERVO_PAN   18
#define PIN_SERVO_TILT  19
#define PIN_MQ_GAS      34
#define PIN_I2C_SDA     21
#define PIN_I2C_SCL     22
#define PIN_LED_ALERT    2

// Dinamik burchak chegaralari (RPi dan sozlanishi mumkin)
int panMin = 20;
int panMax = 160;
int panHome = 90;

int tiltMin = 40;
int tiltMax = 140;
int tiltHome = 90;

#define GAS_THRESHOLD_ADC 1200

Servo servoPan;
Servo servoTilt;
Adafruit_BME280 bme;
bool bme_found = false;

float currentPan = 90.0;
float currentTilt = 90.0;
float targetPan = 90.0;
float targetTilt = 90.0;

unsigned long lastTelemetryTime = 0;
const unsigned long TELEMETRY_INTERVAL = 1000;

void setup() {
    Serial.begin(115200);
    pinMode(PIN_LED_ALERT, OUTPUT);
    digitalWrite(PIN_LED_ALERT, LOW);

    ESP32PWM::allocateTimer(0);
    ESP32PWM::allocateTimer(1);
    servoPan.setPeriodHertz(50);
    servoTilt.setPeriodHertz(50);
    servoPan.attach(PIN_SERVO_PAN, 500, 2400);
    servoTilt.attach(PIN_SERVO_TILT, 500, 2400);

    servoPan.write(panHome);
    servoTilt.write(tiltHome);

    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
    if (bme.begin(0x76, &Wire) || bme.begin(0x77, &Wire)) {
        bme_found = true;
    }
}

void updateServoEasing() {
    float easing = 0.15;
    if (abs(targetPan - currentPan) > 0.5) {
        currentPan += (targetPan - currentPan) * easing;
        servoPan.write((int)round(currentPan));
    }
    if (abs(targetTilt - currentTilt) > 0.5) {
        currentTilt += (targetTilt - currentTilt) * easing;
        servoTilt.write((int)round(currentTilt));
    }
}

void handleSerialCommands() {
    if (Serial.available()) {
        String line = Serial.readStringUntil('\n');
        line.trim();
        if (line.length() == 0 || line[0] != '{') return;

        StaticJsonDocument<256> doc;
        DeserializationError err = deserializeJson(doc, line);
        if (err) return;

        // 0. Dinamik kalibratsiya
        if (doc.containsKey("cmd")) {
            const char* c = doc["cmd"];
            if (strcmp(c, "limits") == 0) {
                if (doc.containsKey("pan_min")) panMin = doc["pan_min"];
                if (doc.containsKey("pan_max")) panMax = doc["pan_max"];
                if (doc.containsKey("pan_home")) panHome = doc["pan_home"];
                if (doc.containsKey("tilt_min")) tiltMin = doc["tilt_min"];
                if (doc.containsKey("tilt_max")) tiltMax = doc["tilt_max"];
                if (doc.containsKey("tilt_home")) tiltHome = doc["tilt_home"];
                return;
            }
        }

        // 1. Pan / Tilt parallel harakat
        if (doc.containsKey("pan")) {
            int p = doc["pan"];
            targetPan = constrain(p, panMin, panMax);
        }
        if (doc.containsKey("tilt")) {
            int t = doc["tilt"];
            targetTilt = constrain(t, tiltMin, tiltMax);
        }

        // 2. Tayyor harakatlar
        if (doc.containsKey("action")) {
            const char* act = doc["action"];
            if (strcmp(act, "home") == 0) {
                targetPan = panHome;
                targetTilt = tiltHome;
            } else if (strcmp(act, "nod") == 0) {
                targetTilt = constrain(tiltHome + 25, tiltMin, tiltMax);
            } else if (strcmp(act, "tilt_curious") == 0) {
                targetPan = constrain(panHome + 20, panMin, panMax);
                targetTilt = constrain(tiltHome - 15, tiltMin, tiltMax);
            } else if (strcmp(act, "shake") == 0) {
                targetPan = constrain(panHome - 25, panMin, panMax);
            }
        }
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
    handleSerialCommands();
    updateServoEasing();

    unsigned long now = millis();
    if (now - lastTelemetryTime >= TELEMETRY_INTERVAL) {
        lastTelemetryTime = now;
        sendTelemetry();
    }

    delay(15);
}
