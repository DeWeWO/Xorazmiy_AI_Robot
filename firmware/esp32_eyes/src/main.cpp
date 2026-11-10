/**
 * ==============================================================================
 * 🤖 XORAZMIY AI ROBOT - ESP32-S3 DualEye Asosiy Proshivkasi
 * Apparat: Waveshare ESP32-S3-DualEye-Touch-LCD-1.28 (16MB Flash, 8MB OPI PSRAM)
 * Displey: 2x 1.28" Round GC9A01 IPS LCD (240x240)
 * ==============================================================================
 */

#include <Arduino.h>
#include <ArduinoJson.h>
#include "eye_engine.h"

EyeEngine eyeEngine;

unsigned long lastFrameTime = 0;
const int FRAME_INTERVAL_MS = 20; // 50 FPS

void handleCommand(const String& cmd);

void setup() {
  // Native USB CDC Serial
  Serial.begin(115200);
  delay(200);

  Serial.println("\n=======================================================");
  Serial.println("🤖 XORAZMIY AI ROBOT - ESP32-S3 DUAL EYE ISHGA TUSHDI");
  Serial.println("=======================================================");
  Serial.println("Buyruqlar ro'yxati (Serial orqali yuborish mumkin):");
  Serial.println("  'demo'          -> Avtomatik barcha animatsiyalarni navbat bilan ko'rsatish");
  Serial.println("  'idle'          -> Sokin kutish va sakkadalar");
  Serial.println("  'wakeup'        -> Uyg'onish chaqnashi ('Xorazmiy!')");
  Serial.println("  'listen'        -> Tinglash diqqati ('Labbay!')");
  Serial.println("  'think'         -> O'ylash (Iliq sariq kiber nigoh)");
  Serial.println("  'happy'         -> Tabassum (^ _ ^)");
  Serial.println("  'left'/'right'  -> Yonga qarash");
  Serial.println("  'blink'         -> Bir martalik gorizontal pirpirash");
  Serial.println("  'blink horiz'   -> Gorizontal pirpirash (Squash —)");
  Serial.println("  'blink vert'    -> Vertikal pirpirash (Squash |)");
  Serial.println("  'rotate 0..3'   -> Displey burilish burchagini o'zgartirish");
  Serial.println("  'stop'          -> Demo rejimini to'xtatish");
  Serial.println("=======================================================\n");

  // Ekranlarni va PSRAM grafik dvigatelini initsializatsiya qilish
  eyeEngine.init();

  // Dastlab avtomatik demo rejimi yoqiladi (barcha animatsiyalar navbatma-navbat ko'rinadi)
  eyeEngine.setDemoMode(true);
}

void loop() {
  // 1. RPi 5 yoki kompyuterdan kelgan Serial buyruqlarni o'qish
  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n');
    input.trim();
    if (input.length() > 0) {
      handleCommand(input);
    }
  }

  // 2. Animatsiyani 50 FPS chastotada yangilash va chizish (Blokirovkasiz)
  unsigned long currentMillis = millis();
  if (currentMillis - lastFrameTime >= FRAME_INTERVAL_MS) {
    lastFrameTime = currentMillis;

    eyeEngine.update();
    eyeEngine.render();
  }
}

void handleCommand(const String& cmd) {
  Serial.print("[EYES] Buyruq keldi: ");
  Serial.println(cmd);

  // 1. Agar buyruq JSON formatida bo'lsa
  if (cmd.startsWith("{") && cmd.endsWith("}")) {
    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, cmd);
    if (!err) {
      if (!doc["demo"].isNull()) {
        eyeEngine.setDemoMode(doc["demo"].as<bool>());
      }

      if (!doc["rotate"].isNull()) {
        eyeEngine.setRotation((uint8_t)doc["rotate"].as<int>());
      }

      const char* stateStr = doc["state"] | doc["name"] | doc["action"];
      if (stateStr) {
        String s = String(stateStr);
        s.toLowerCase();

        eyeEngine.setDemoMode(false); // Aniq holat belgilanganda demoni to'xtatamiz

        if (s == "idle" || s == "eye_idle") eyeEngine.setState(STATE_IDLE);
        else if (s == "wakeup" || s == "eye_wakeup") eyeEngine.setState(STATE_WAKEUP);
        else if (s == "listen" || s == "eye_listen") eyeEngine.setState(STATE_LISTEN);
        else if (s == "think" || s == "eye_think") eyeEngine.setState(STATE_THINK);
        else if (s == "happy" || s == "eye_happy") eyeEngine.setState(STATE_HAPPY);
        else if (s == "blink" || s == "eye_blink") eyeEngine.setState(STATE_BLINK);
        else if (s == "look_left" || s == "left") eyeEngine.setState(STATE_LOOK_LEFT);
        else if (s == "look_right" || s == "right") eyeEngine.setState(STATE_LOOK_RIGHT);
      }
      return;
    }
  }

  // 2. Agar buyruq oddiy matn bo'lsa
  String lowerCmd = cmd;
  lowerCmd.toLowerCase();

  if (lowerCmd == "demo" || lowerCmd == "eye_demo") {
    eyeEngine.setDemoMode(true);
  } else if (lowerCmd == "stop") {
    eyeEngine.setDemoMode(false);
  } else if (lowerCmd.indexOf("blink horiz") >= 0) {
    eyeEngine.setHorizontalBlink(true);
  } else if (lowerCmd.indexOf("blink vert") >= 0) {
    eyeEngine.setHorizontalBlink(false);
  } else if (lowerCmd.startsWith("rotate ") || lowerCmd.startsWith("rot ")) {
    int spaceIdx = lowerCmd.indexOf(' ');
    String args = lowerCmd.substring(spaceIdx + 1);
    args.trim();
    int secondSpace = args.indexOf(' ');
    if (secondSpace > 0) {
      int lRot = args.substring(0, secondSpace).toInt();
      int rRot = args.substring(secondSpace + 1).toInt();
      eyeEngine.setRotation((uint8_t)lRot, (uint8_t)rRot);
    } else {
      int r = args.toInt();
      eyeEngine.setRotation((uint8_t)r);
    }
  } else if (lowerCmd.indexOf("idle") >= 0) {
    eyeEngine.setDemoMode(false);
    eyeEngine.setState(STATE_IDLE);
  } else if (lowerCmd.indexOf("wakeup") >= 0) {
    eyeEngine.setDemoMode(false);
    eyeEngine.setState(STATE_WAKEUP);
  } else if (lowerCmd.indexOf("listen") >= 0) {
    eyeEngine.setDemoMode(false);
    eyeEngine.setState(STATE_LISTEN);
  } else if (lowerCmd.indexOf("think") >= 0) {
    eyeEngine.setDemoMode(false);
    eyeEngine.setState(STATE_THINK);
  } else if (lowerCmd.indexOf("happy") >= 0) {
    eyeEngine.setDemoMode(false);
    eyeEngine.setState(STATE_HAPPY);
  } else if (lowerCmd.indexOf("blink") >= 0) {
    eyeEngine.setState(STATE_BLINK);
  } else if (lowerCmd.indexOf("left") >= 0) {
    eyeEngine.setDemoMode(false);
    eyeEngine.setState(STATE_LOOK_LEFT);
  } else if (lowerCmd.indexOf("right") >= 0) {
    eyeEngine.setDemoMode(false);
    eyeEngine.setState(STATE_LOOK_RIGHT);
  }
}
