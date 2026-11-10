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
  Serial.println("  'demo'         -> Avtomatik barcha animatsiyalarni navbat bilan ko'rsatish");
  Serial.println("  'happy'        -> Kulgu (^ _ ^)");
  Serial.println("  'think'        -> O'ylash (Orbital HUD)");
  Serial.println("  'wakeup'       -> Uyg'onish chaqnashi");
  Serial.println("  'listen'       -> Tinglash diqqati");
  Serial.println("  'idle'         -> Sokin kutish va sakkadalar");
  Serial.println("  'left'/'right' -> Yonga qarash");
  Serial.println("  'blink'        -> Bir martalik pirpirash");
  Serial.println("  'blink horiz'  -> Gorizontal pirpirash (Chap-O'ng)");
  Serial.println("  'blink vert'   -> Vertikal pirpirash (Yuqori-Past)");
  Serial.println("  'rotate 0..3'  -> Ekranni 90 gradusga burish");
  Serial.println("  'style cyber/human/pixar' -> Ko'z dizaynini almashtirish");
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
      const char* stateStr = doc["state"] | doc["name"] | doc["action"];
      if (stateStr) {
        String s = String(stateStr);
        s.toLowerCase();

        if (s == "idle" || s == "eye_idle") eyeEngine.setState(STATE_IDLE);
        else if (s == "wakeup" || s == "eye_wakeup") eyeEngine.setState(STATE_WAKEUP);
        else if (s == "listen" || s == "eye_listen") eyeEngine.setState(STATE_LISTEN);
        else if (s == "think" || s == "eye_think") eyeEngine.setState(STATE_THINK);
        else if (s == "happy" || s == "eye_happy") eyeEngine.setState(STATE_HAPPY);
        else if (s == "blink" || s == "eye_blink") eyeEngine.setState(STATE_BLINK);
        else if (s == "look_left" || s == "left") eyeEngine.setState(STATE_LOOK_LEFT);
        else if (s == "look_right" || s == "right") eyeEngine.setState(STATE_LOOK_RIGHT);
      }

      const char* styleStr = doc["style"];
      if (styleStr) {
        String st = String(styleStr);
        st.toLowerCase();
        if (st == "cyber") eyeEngine.setStyle(STYLE_CYBER_ROBOT);
        else if (st == "human") eyeEngine.setStyle(STYLE_HUMAN_ORGANIC);
        else if (st == "pixar") eyeEngine.setStyle(STYLE_PIXAR_EMOTIVE);
      }
      return;
    }
  }

  // 2. Agar buyruq oddiy matn bo'lsa
  String lowerCmd = cmd;
  lowerCmd.toLowerCase();

  if (lowerCmd == "demo" || lowerCmd == "eye_demo") {
    eyeEngine.setDemoMode(true);
  } else if (lowerCmd.indexOf("blink horiz") >= 0) {
    eyeEngine.setHorizontalBlink(true);
  } else if (lowerCmd.indexOf("blink vert") >= 0) {
    eyeEngine.setHorizontalBlink(false);
  } else if (lowerCmd.startsWith("rotate ")) {
    int r = lowerCmd.substring(7).toInt();
    eyeEngine.setRotation((uint8_t)r);
  } else if (lowerCmd.indexOf("idle") >= 0) {
    eyeEngine.setState(STATE_IDLE);
  } else if (lowerCmd.indexOf("wakeup") >= 0) {
    eyeEngine.setState(STATE_WAKEUP);
  } else if (lowerCmd.indexOf("listen") >= 0) {
    eyeEngine.setState(STATE_LISTEN);
  } else if (lowerCmd.indexOf("think") >= 0) {
    eyeEngine.setState(STATE_THINK);
  } else if (lowerCmd.indexOf("happy") >= 0) {
    eyeEngine.setState(STATE_HAPPY);
  } else if (lowerCmd.indexOf("blink") >= 0) {
    eyeEngine.setState(STATE_BLINK);
  } else if (lowerCmd.indexOf("left") >= 0) {
    eyeEngine.setState(STATE_LOOK_LEFT);
  } else if (lowerCmd.indexOf("right") >= 0) {
    eyeEngine.setState(STATE_LOOK_RIGHT);
  } else if (lowerCmd.indexOf("style cyber") >= 0) {
    eyeEngine.setStyle(STYLE_CYBER_ROBOT);
  } else if (lowerCmd.indexOf("style human") >= 0) {
    eyeEngine.setStyle(STYLE_HUMAN_ORGANIC);
  } else if (lowerCmd.indexOf("style pixar") >= 0) {
    eyeEngine.setStyle(STYLE_PIXAR_EMOTIVE);
  }
}

