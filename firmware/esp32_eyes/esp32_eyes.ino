/**
 * ============================================================================
 * XORAZMIY AI ROBOT - ESP32-S3 DualEye N16R8 (GC9A01 1.28" Round TFT)
 * ----------------------------------------------------------------------------
 * Ushbu dastur Muhammad al-Xorazmiy maktabi roboti ko'zlari uchun yozilgan.
 * U RPi 5 dan Serial (115200 baud) orqali buyruqlarni qabul qiladi va
 * ko'z animatsiyalarini mutlaqo blokirovkasiz (non-blocking millis()) chizadi.
 * ============================================================================
 */

#include <Arduino.h>
#include <SPI.h>
#include <TFT_eSPI.h> // GC9A01 dumaloq ekranlar uchun kutubxona

// TFT obyekti (ikkala ko'z bir xil SPI liniyasida yoki alohida CS pinlarda)
TFT_eSPI tft = TFT_eSPI();

// Ko'z o'lchamlari va ranglar
#define SCREEN_W 240
#define SCREEN_H 240
#define CENTER_X 120
#define CENTER_Y 120

#define COLOR_BG TFT_BLACK
#define COLOR_EYE_BASE TFT_CYAN
#define COLOR_PUPIL TFT_NAVY
#define COLOR_HIGHLIGHT TFT_WHITE
#define COLOR_HAPPY TFT_GREENYELLOW

// Ko'z holatlari (Emotsiyalar)
enum EyeState {
  STATE_IDLE,
  STATE_WAKEUP,
  STATE_LISTEN,
  STATE_THINK,
  STATE_HAPPY,
  STATE_BLINK,
  STATE_LOOK_LEFT,
  STATE_LOOK_RIGHT
};

EyeState currentEyeState = STATE_IDLE;
EyeState previousEyeState = STATE_IDLE;

// Animatsiya vaqt taymerlari (millis())
unsigned long lastBlinkTime = 0;
unsigned long blinkInterval = 4000; // Har 4 soniyada tabiiy pirpirash
bool isBlinking = false;
int blinkProgress = 0; // 0 dan 100 gacha

unsigned long lastAnimUpdate = 0;
const int ANIM_FRAME_MS = 25; // 40 FPS

// Qorachiq (Pupil) koordinatalari
float pupilX = CENTER_X;
float pupilY = CENTER_Y;
float targetPupilX = CENTER_X;
float targetPupilY = CENTER_Y;

// Ko'z radiusi
const int EYE_RADIUS = 75;
const int PUPIL_RADIUS = 35;

void processSerialCommands();
void updateAnimation();
void drawEye(int x, int y, EyeState state, int blinkPct);

void setup() {
  Serial.begin(115200);
  delay(100);

  Serial.println("[ESP32-S3 DualEye] Xorazmiy AI Robot ko'z tizimi ishga tushdi.");

  tft.init();
  tft.setRotation(0);
  tft.fillScreen(COLOR_BG);

  // Boshlang'ich test animatsiyasi
  currentEyeState = STATE_WAKEUP;
  lastBlinkTime = millis();
}

void loop() {
  // 1. RPi 5 dan kelgan Serial buyruqlarni o'qish
  processSerialCommands();

  // 2. Animatsiyani 40 FPS chastotada yangilash (hech qanday delay() yo'q!)
  if (millis() - lastAnimUpdate >= ANIM_FRAME_MS) {
    lastAnimUpdate = millis();
    updateAnimation();
  }
}

void processSerialCommands() {
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.length() == 0) return;

    Serial.print("[ESP32] Buyruq qabul qilindi: ");
    Serial.println(cmd);

    if (cmd.indexOf("idle") >= 0 || cmd == "EYE_IDLE") {
      currentEyeState = STATE_IDLE;
      targetPupilX = CENTER_X;
      targetPupilY = CENTER_Y;
    } else if (cmd.indexOf("wakeup") >= 0 || cmd == "EYE_WAKEUP") {
      currentEyeState = STATE_WAKEUP;
      targetPupilX = CENTER_X;
      targetPupilY = CENTER_Y;
    } else if (cmd.indexOf("listen") >= 0 || cmd == "EYE_LISTEN") {
      currentEyeState = STATE_LISTEN;
      targetPupilX = CENTER_X;
      targetPupilY = CENTER_Y;
    } else if (cmd.indexOf("think") >= 0 || cmd == "EYE_THINK") {
      currentEyeState = STATE_THINK;
      targetPupilX = CENTER_X + 25;
      targetPupilY = CENTER_Y - 30; // Yuqoriga o'ylanib qarash
    } else if (cmd.indexOf("happy") >= 0 || cmd == "EYE_HAPPY") {
      currentEyeState = STATE_HAPPY;
    } else if (cmd.indexOf("blink") >= 0 || cmd == "EYE_BLINK") {
      isBlinking = true;
      blinkProgress = 0;
    } else if (cmd.indexOf("left") >= 0 || cmd == "EYE_LOOK_LEFT") {
      currentEyeState = STATE_LOOK_LEFT;
      targetPupilX = CENTER_X - 35;
      targetPupilY = CENTER_Y;
    } else if (cmd.indexOf("right") >= 0 || cmd == "EYE_LOOK_RIGHT") {
      currentEyeState = STATE_LOOK_RIGHT;
      targetPupilX = CENTER_X + 35;
      targetPupilY = CENTER_Y;
    }
  }
}

void updateAnimation() {
  // Avtomatik tabiiy ko'z pirpirashi
  if (!isBlinking && (millis() - lastBlinkTime > blinkInterval)) {
    isBlinking = true;
    blinkProgress = 0;
    lastBlinkTime = millis();
    blinkInterval = random(3000, 6000); // Har 3-6 soniyada
  }

  // Pirpirash silliq animatsiyasi
  if (isBlinking) {
    blinkProgress += 15;
    if (blinkProgress >= 100) {
      isBlinking = false;
      blinkProgress = 0;
    }
  }

  // Qorachiqni silliq ko'chirish (Linear interpolation - lerp)
  pupilX += (targetPupilX - pupilX) * 0.25f;
  pupilY += (targetPupilY - pupilY) * 0.25f;

  // Ko'zni ekranga chizish
  drawEye(pupilX, pupilY, currentEyeState, isBlinking ? blinkProgress : 0);
}

void drawEye(int px, int py, EyeState state, int blinkPct) {
  // Oddiy va tez bufferlash yoki tozalab chizish
  tft.startWrite();

  if (state == STATE_HAPPY) {
    // Quvnoq holat: Kulib turgan yoy shaklidagi ko'zlar
    tft.fillScreen(COLOR_BG);
    for (int r = 0; r < 14; r++) {
      tft.drawCircle(CENTER_X, CENTER_Y + 20, EYE_RADIUS - r, COLOR_HAPPY);
    }
    // Pastki yarmini tozalash (faqat yuqori kamalak shakl qoladi)
    tft.fillRect(0, CENTER_Y + 15, SCREEN_W, SCREEN_H - CENTER_Y - 15, COLOR_BG);
  } else {
    // Oq/Moviy ko'z asosi
    tft.fillScreen(COLOR_BG);

    // Qovoq yopilishi foizi
    int currentRadiusY = EYE_RADIUS;
    if (blinkPct > 0) {
      float blinkFactor = 1.0f - abs(50 - blinkPct) / 50.0f; // 0..1..0
      currentRadiusY = max(4, (int)(EYE_RADIUS * (1.0f - blinkFactor * 0.92f)));
    }

    uint16_t eyeColor = (state == STATE_WAKEUP) ? TFT_CYAN : TFT_WHITE;
    tft.fillEllipse(CENTER_X, CENTER_Y, EYE_RADIUS, currentRadiusY, eyeColor);

    // Qorachiq (Pupil)
    if (currentRadiusY > 15) {
      int pRadY = min(PUPIL_RADIUS, currentRadiusY - 5);
      tft.fillEllipse(px, py, PUPIL_RADIUS, pRadY, COLOR_PUPIL);

      // Ko'zdagi nur qaytishi (Highlight)
      tft.fillCircle(px - 10, py - 10, 6, COLOR_HIGHLIGHT);
    }
  }

  tft.endWrite();
}

