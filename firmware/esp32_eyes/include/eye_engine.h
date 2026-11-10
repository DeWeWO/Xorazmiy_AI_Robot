#pragma once

#include <Arduino.h>
#include <LovyanGFX.hpp>
#include "display_pins.h"

// ==============================================================================
// 1. LovyanGFX Chap Ko'z (Left Eye) Konfiguratsiyasi
// ==============================================================================
class LGFX_EyeLeft : public lgfx::LGFX_Device {
  lgfx::Panel_GC9A01 _panel;
  lgfx::Bus_SPI _bus;
  lgfx::Light_PWM _light;

public:
  LGFX_EyeLeft() {
    {
      auto cfg = _bus.config();
      cfg.spi_host = SPI2_HOST;
      cfg.spi_mode = 0;
      cfg.freq_write = 40000000;
      cfg.freq_read  = 16000000;
      cfg.spi_3wire  = true;
      cfg.use_lock   = true;
      cfg.pin_sclk   = PIN_LCD_SCLK;
      cfg.pin_mosi   = PIN_LCD_MOSI;
      cfg.pin_miso   = PIN_LCD_MISO;
      cfg.pin_dc     = PIN_LCD_DC;
      _bus.config(cfg);
      _panel.setBus(&_bus);
    }
    {
      auto cfg = _panel.config();
      cfg.pin_cs     = PIN_LCD_LEFT_CS;
      cfg.pin_rst    = PIN_LCD_LEFT_RST;
      cfg.pin_busy   = -1;
      cfg.panel_width  = LCD_WIDTH;
      cfg.panel_height = LCD_HEIGHT;
      cfg.offset_x   = 0;
      cfg.offset_y   = 0;
      cfg.invert     = true;
      cfg.rgb_order  = false;
      cfg.bus_shared = true;
      _panel.config(cfg);
    }
    {
      auto cfg = _light.config();
      cfg.pin_bl = PIN_LCD_LEFT_BL;
      cfg.invert = false;
      cfg.freq = 44100;
      cfg.pwm_channel = 7;
      _light.config(cfg);
      _panel.setLight(&_light);
    }
    setPanel(&_panel);
  }
};

// ==============================================================================
// 2. LovyanGFX O'ng Ko'z (Right Eye) Konfiguratsiyasi
// ==============================================================================
class LGFX_EyeRight : public lgfx::LGFX_Device {
  lgfx::Panel_GC9A01 _panel;
  lgfx::Bus_SPI _bus;
  lgfx::Light_PWM _light;

public:
  LGFX_EyeRight() {
    {
      auto cfg = _bus.config();
      cfg.spi_host = SPI2_HOST;
      cfg.spi_mode = 0;
      cfg.freq_write = 40000000;
      cfg.freq_read  = 16000000;
      cfg.spi_3wire  = true;
      cfg.use_lock   = true;
      cfg.pin_sclk   = PIN_LCD_SCLK;
      cfg.pin_mosi   = PIN_LCD_MOSI;
      cfg.pin_miso   = PIN_LCD_MISO;
      cfg.pin_dc     = PIN_LCD_DC;
      _bus.config(cfg);
      _panel.setBus(&_bus);
    }
    {
      auto cfg = _panel.config();
      cfg.pin_cs     = PIN_LCD_RIGHT_CS;
      cfg.pin_rst    = PIN_LCD_RIGHT_RST;
      cfg.pin_busy   = -1;
      cfg.panel_width  = LCD_WIDTH;
      cfg.panel_height = LCD_HEIGHT;
      cfg.offset_x   = 0;
      cfg.offset_y   = 0;
      cfg.invert     = true;
      cfg.rgb_order  = false;
      cfg.bus_shared = true;
      _panel.config(cfg);
    }
    {
      auto cfg = _light.config();
      cfg.pin_bl = PIN_LCD_RIGHT_BL;
      cfg.invert = false;
      cfg.freq = 44100;
      cfg.pwm_channel = 6;
      _light.config(cfg);
      _panel.setLight(&_light);
    }
    setPanel(&_panel);
  }
};

// ==============================================================================
// 3. Robot Ko'z Emotsiyalari
// ==============================================================================
enum EyeState {
  STATE_IDLE,        // Rasmdagi asosiy kiber nigoh (gumbaz qovoq, nur qorachiq, qosh)
  STATE_HAPPY,       // Quvnoq tabassum (qoshlar baland, qovoq jilmayuvchi yarim oy)
  STATE_WAKEUP,      // Uyg'onish ("Xorazmiy!" - chaqnab uyg'onish)
  STATE_LISTEN,      // Tinglash ("Labbay!" - oldinga qarash va nafas aurosi)
  STATE_THINK,       // O'ylash (asimmetrik qoshlar, kahrabo rang va yuqoriga qarash)
  STATE_LOOK_LEFT,   // Chapga qarash (suhbatdoshga ergashish)
  STATE_LOOK_RIGHT,  // O'ngga qarash (suhbatdoshga ergashish)
  STATE_BLINK        // Bir martalik gorizontal pirpirash (—)
};

// ==============================================================================
// 4. Premium Robot Ko'z Dvigateli (User Rasmiga 100% Mos Gumbaz + Nur Qorachiq)
// ==============================================================================
class EyeEngine {
public:
  LGFX_EyeLeft eyeLeft;
  LGFX_EyeRight eyeRight;
  LGFX_Sprite sprite;

  EyeState currentState = STATE_IDLE;

  // Waveshare DualEye platasida shleyflar 180° qarama-qarshi ulangan:
  // USB port yuqorida turganda: Left=1 (90° CW), Right=3 (270° CW)
  uint8_t leftRotation = 1;
  uint8_t rightRotation = 3;
  uint8_t boardOrientation = 0; // 0: USB Up, 1: 90° CW, 2: USB Down, 3: 90° CCW

  // Avtomatik Demo Rejimi
  bool demoMode = true;
  unsigned long lastDemoSwitchTime = 0;
  uint8_t demoStep = 0;

  // Qarash koordinatalari (Silliq lerp)
  float gazeX = 0.0f;
  float gazeY = 0.0f;
  float targetGazeX = 0.0f;
  float targetGazeY = 0.0f;

  // Qosh balandligi
  float browOffsetY = 0.0f;
  float targetBrowOffsetY = 0.0f;

  // Gorizontal pirpirash
  bool isBlinking = false;
  float blinkProgress = 0.0f;
  unsigned long lastBlinkTime = 0;
  unsigned long nextBlinkInterval = 3800;

  // Sokin holatda tabiiy kichik sakkadalar
  unsigned long lastGlanceTime = 0;
  unsigned long nextGlanceInterval = 3400;

  // Ranglar (User rasmiga 100% mos elektr kiber moviy va kahrabo palitrasi)
  uint16_t COLOR_CYAN_HI   = lgfx::color565(225, 252, 255); // Markaziy oq-moviy nur
  uint16_t COLOR_CYAN_MAIN = lgfx::color565(0, 220, 255);   // Yorqin elektr havorang
  uint16_t COLOR_CYAN_GLOW = lgfx::color565(0, 75, 145);    // Yumshoq neon aura
  uint16_t COLOR_AMBER_MAIN= lgfx::color565(255, 195, 30);  // O'ylash iliq kahrabo
  uint16_t COLOR_AMBER_GLOW= lgfx::color565(140, 85, 10);
  uint16_t COLOR_AMBER_HI  = lgfx::color565(255, 240, 180);

  void init() {
    eyeLeft.init();
    eyeRight.init();

    eyeLeft.setBrightness(255);
    eyeRight.setBrightness(255);

    applyOrientation(boardOrientation);

    eyeLeft.fillScreen(TFT_BLACK);
    eyeRight.fillScreen(TFT_BLACK);

    // 8MB PSRAM da silliq 240x240 bufer
    sprite.setColorDepth(16);
    sprite.setPsram(true);
    sprite.createSprite(LCD_WIDTH, LCD_HEIGHT);

    randomSeed(analogRead(0));
    lastBlinkTime = millis();
    lastGlanceTime = millis();
    lastDemoSwitchTime = millis();
  }

  void setBoardOrientation(uint8_t mode) {
    boardOrientation = mode % 4;
    applyOrientation(boardOrientation);
  }

  void applyOrientation(uint8_t mode) {
    // 4 xil montaj holati (USB Yuqorida / Pastda / Yonboshda)
    switch (mode % 4) {
      case 0: leftRotation = 1; rightRotation = 3; break; // USB Yuqorida (Standart)
      case 1: leftRotation = 2; rightRotation = 0; break; // 90° soat strelkasi
      case 2: leftRotation = 3; rightRotation = 1; break; // USB Pastda (180°)
      case 3: leftRotation = 0; rightRotation = 2; break; // 90° teskari
    }
    eyeLeft.setRotation(leftRotation);
    eyeRight.setRotation(rightRotation);
    Serial.printf("[EYES] Plata orientatsiyasi: Mode=%d (Left=%d, Right=%d)\n", mode, leftRotation, rightRotation);
  }

  void setRotation(uint8_t rot) {
    setBoardOrientation(rot);
  }

  void setRotation(uint8_t lRot, uint8_t rRot) {
    leftRotation = lRot % 4;
    rightRotation = rRot % 4;
    eyeLeft.setRotation(leftRotation);
    eyeRight.setRotation(rightRotation);
    Serial.printf("[EYES] Qo'lda burilish: Left=%d, Right=%d\n", leftRotation, rightRotation);
  }

  void setHorizontalBlink(bool horiz) {
    Serial.printf("[EYES] Gorizontal pirpirash rejimi: %s\n", horiz ? "HA" : "YO'Q");
  }

  void setDemoMode(bool enable) {
    demoMode = enable;
    if (enable) {
      demoStep = 0;
      lastDemoSwitchTime = millis();
      Serial.println("[EYES] Demo rejimi YOQILDI.");
    } else {
      Serial.println("[EYES] Demo rejimi O'CHIRILDI.");
    }
  }

  bool isDemoMode() const {
    return demoMode;
  }

  void setState(EyeState state) {
    currentState = state;

    if (state == STATE_BLINK) {
      triggerBlink();
      return;
    }

    if (state == STATE_HAPPY) {
      targetGazeX = 0.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -10.0f;
    } else if (state == STATE_THINK) {
      targetGazeX = 18.0f;
      targetGazeY = -12.0f;
      targetBrowOffsetY = -4.0f;
    } else if (state == STATE_WAKEUP) {
      targetGazeX = 0.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -16.0f;
      triggerBlink();
    } else if (state == STATE_LISTEN) {
      targetGazeX = 0.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -6.0f;
    } else if (state == STATE_LOOK_LEFT) {
      targetGazeX = -32.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -2.0f;
    } else if (state == STATE_LOOK_RIGHT) {
      targetGazeX = 32.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -2.0f;
    } else { // IDLE
      targetGazeX = 0.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = 0.0f;
    }
  }

  void triggerBlink() {
    isBlinking = true;
    blinkProgress = 0.0f;
  }

  void update() {
    unsigned long now = millis();

    // 0. Demo Rejimi (Har 3.5 soniyada yangi ifoda ko'rsatish)
    if (demoMode) {
      unsigned long stepDuration = (demoStep == 1 || demoStep == 2) ? 3600 : 3000;
      if (now - lastDemoSwitchTime > stepDuration) {
        lastDemoSwitchTime = now;
        demoStep = (demoStep + 1) % 7;

        switch (demoStep) {
          case 0: setState(STATE_IDLE); break;       // Rasmdagi asosiy kiber nigoh
          case 1: setState(STATE_HAPPY); break;      // Quvnoq jilmayish
          case 2: setState(STATE_WAKEUP); break;     // Uyg'onish
          case 3: setState(STATE_LISTEN); break;     // Tinglash aurosi
          case 4: setState(STATE_THINK); break;      // O'ylash (asimmetrik qosh)
          case 5: setState(STATE_LOOK_LEFT); break;  // Chapga qarash
          case 6: setState(STATE_LOOK_RIGHT); break; // O'ngga qarash
        }
      }
    }

    // 1. Avtomatik tabiiy pirpirash (har 3.5 - 5.5s)
    if (!isBlinking && (now - lastBlinkTime > nextBlinkInterval)) {
      triggerBlink();
      lastBlinkTime = now;
      nextBlinkInterval = random(3500, 5600);
    }

    // 2. Gorizontal Pirpirash Animatsiyasi (Squash to horizontal bar)
    if (isBlinking) {
      static bool closing = true;
      if (blinkProgress == 0.0f) closing = true;

      if (closing) {
        blinkProgress += 0.28f;
        if (blinkProgress >= 1.0f) {
          blinkProgress = 1.0f;
          closing = false;
        }
      } else {
        blinkProgress -= 0.22f;
        if (blinkProgress <= 0.0f) {
          blinkProgress = 0.0f;
          isBlinking = false;
        }
      }
    }

    // 3. IDLE paytidagi mayin kiber harakatlar (Saccade)
    if (currentState == STATE_IDLE && !isBlinking) {
      if (now - lastGlanceTime > nextGlanceInterval) {
        lastGlanceTime = now;
        nextGlanceInterval = random(2500, 4800);

        float ang = random(0, 360) * 0.0174533f;
        float dist = (float)random(0, 10);
        targetGazeX = cos(ang) * dist;
        targetGazeY = sin(ang) * dist * 0.5f;
      }
    }

    // 4. Silliq interpolatsiya (Lerp)
    gazeX += (targetGazeX - gazeX) * 0.22f;
    gazeY += (targetGazeY - gazeY) * 0.22f;
    browOffsetY += (targetBrowOffsetY - browOffsetY) * 0.20f;
  }

  void render() {
    // Chap ko'zni chizish
    drawRobotEye(true);
    sprite.pushSprite(&eyeLeft, 0, 0);

    // O'ng ko'zni chizish
    drawRobotEye(false);
    sprite.pushSprite(&eyeRight, 0, 0);
  }

private:
  void drawRobotEye(bool isLeft) {
    sprite.fillScreen(TFT_BLACK);

    unsigned long now = millis();
    float breath = sin(now * 0.0035f) * 2.0f;

    // Ranglarni belgilash
    uint16_t mainCol = COLOR_CYAN_MAIN;
    uint16_t glowCol = COLOR_CYAN_GLOW;
    uint16_t hiCol   = COLOR_CYAN_HI;

    if (currentState == STATE_THINK) {
      mainCol = COLOR_AMBER_MAIN;
      glowCol = COLOR_AMBER_GLOW;
      hiCol   = COLOR_AMBER_HI;
    } else if (currentState == STATE_WAKEUP) {
      mainCol = TFT_WHITE;
      glowCol = COLOR_CYAN_MAIN;
      hiCol   = TFT_WHITE;
    }

    // ========================================================================
    // 1. TINGLASH REJIMI (AURA RING PULSE)
    // ========================================================================
    if (currentState == STATE_LISTEN) {
      float pulse = (sin(now * 0.009f) + 1.0f) * 0.5f;
      uint16_t auraCol = lgfx::color565(0, (uint8_t)(140 + 115 * pulse), 255);
      sprite.drawCircle(LCD_CENTER_X, LCD_CENTER_Y, 104, auraCol);
      sprite.drawCircle(LCD_CENTER_X, LCD_CENTER_Y, 105, auraCol);
    }

    // ========================================================================
    // 2. QOSH (EYEBROW) CHIZISH
    // ========================================================================
    float browX = 120.0f + gazeX * 0.35f;
    float browY = 60.0f + browOffsetY + breath * 0.5f;
    float browTilt = isLeft ? -5.0f : 5.0f;
    float browArch = 17.0f;

    if (currentState == STATE_HAPPY) {
      browY -= 8.0f;
      browArch = 20.0f;
      browTilt = isLeft ? -8.0f : 8.0f;
    } else if (currentState == STATE_THINK) {
      if (isLeft) {
        browTilt = -12.0f;
        browY += 6.0f;
      } else {
        browTilt = 22.0f;
        browY -= 12.0f;
        browArch = 20.0f;
      }
    } else if (currentState == STATE_WAKEUP) {
      browY -= 12.0f;
      browArch = 18.0f;
    }

    // Pirpirashda qosh ham pastga biroz tushadi
    if (blinkProgress > 0.0f) {
      browY += blinkProgress * 14.0f;
    }

    drawEyebrow(browX, browY, browTilt, browArch, 86.0f, mainCol, glowCol, hiCol);

    // ========================================================================
    // 3. ASOSIY KO'Z GUMBAZI (EYE DOME ARCH)
    // ========================================================================
    float eyeCX = 120.0f + gazeX;
    float eyeCY = 136.0f + gazeY * 0.8f + breath;

    // A) To'liq yumuq gorizontal pirpirash chizig'i
    if (blinkProgress > 0.85f) {
      drawClosedBlinkLine(eyeCX, eyeCY, mainCol, glowCol, hiCol);
      return;
    }

    // B) Asosiy Ko'z (Rasmdagi Gumbaz + Bo'shliq + Nur Qorachiq)
    drawUserReferenceEye(eyeCX, eyeCY, isLeft, mainCol, glowCol, hiCol);
  }

  // ==========================================================================
  // Silliq Glowing Qosh (Eyebrow)
  // ==========================================================================
  void drawEyebrow(float cx, float cy, float tiltDeg, float archH, float len,
                   uint16_t mainCol, uint16_t glowCol, uint16_t hiCol) {
    float rad = tiltDeg * 0.0174533f;
    float cosA = cos(rad);
    float sinA = sin(rad);

    const int STEPS = 28;
    for (int i = 0; i < STEPS; i++) {
      float t = -1.0f + 2.0f * (float)i / (float)(STEPS - 1);
      float lx = t * (len * 0.5f);
      float ly = -(1.0f - t * t) * archH;

      float rx = lx * cosA - ly * sinA;
      float ry = lx * sinA + ly * cosA;

      int px = (int)(cx + rx);
      int py = (int)(cy + ry);

      // Tashqi aura
      sprite.fillCircle(px, py, 5, glowCol);
      // Asosiy qosh
      sprite.fillCircle(px, py, 3, mainCol);
      // Oq nur jilosi
      if (i >= 5 && i <= STEPS - 6) {
        sprite.fillCircle(px, py, 1, hiCol);
      }
    }
  }

  // ==========================================================================
  // Rasmdagi Aniq Ko'z (Thick Solid Dome + Hollow Cutout + Pupil Bead)
  // ==========================================================================
  void drawUserReferenceEye(float cx, float cy, bool isLeft,
                            uint16_t mainCol, uint16_t glowCol, uint16_t hiCol) {
    float openFactor = 1.0f - blinkProgress * 0.92f;

    int R_ox = 64;
    int R_oy = (int)(48.0f * openFactor);
    int bottom_h = (int)(36.0f * openFactor);

    if (currentState == STATE_HAPPY) {
      // Quvnoq jilmayishda pastdan biroz yuqoriga qisqaradi (Smile squint)
      bottom_h = (int)(24.0f * openFactor);
      R_oy = (int)(42.0f * openFactor);
    }

    // 1. Tashqi yumshoq jilo (Glow)
    sprite.fillEllipse((int)cx, (int)cy, R_ox + 3, R_oy + 3, glowCol);
    sprite.fillRect((int)cx - R_ox - 3, (int)cy, (R_ox + 3) * 2, bottom_h + 3, glowCol);

    // 2. Asosiy yorqin gumbaz (Main Cyan Dome)
    sprite.fillEllipse((int)cx, (int)cy, R_ox, R_oy, mainCol);
    sprite.fillRect((int)cx - R_ox, (int)cy, R_ox * 2, bottom_h, mainCol);

    // Asimmetriya: Tashqi tomon pastroq tushadi, ichki tomon biroz balandroq qirqiladi
    if (isLeft) {
      // Chap ko'zda o'ng tomon ichki, chap tomon tashqi
      sprite.fillRect((int)cx + R_ox - 16, (int)cy + bottom_h - 10, 20, 20, TFT_BLACK);
      sprite.fillCircle((int)cx - R_ox + 13, (int)cy + bottom_h - 2, 13, mainCol);
    } else {
      // O'ng ko'zda chap tomon ichki, o'ng tomon tashqi
      sprite.fillRect((int)cx - R_ox - 4, (int)cy + bottom_h - 10, 20, 20, TFT_BLACK);
      sprite.fillCircle((int)cx + R_ox - 13, (int)cy + bottom_h - 2, 13, mainCol);
    }

    // 3. Ichki bo'shliq (Hollow Cutout - Qora rang bilan o'yish)
    int R_ix = 34;
    int R_iy = (int)(26.0f * openFactor);
    int hollow_ox = isLeft ? 10 : -10; // Ichki tomonga biroz surilgan
    int hollow_oy = (int)(14.0f * openFactor);
    int hcx = (int)cx + hollow_ox;
    int hcy = (int)cy + hollow_oy;

    sprite.fillEllipse(hcx, hcy, R_ix, R_iy, TFT_BLACK);
    sprite.fillRect(hcx - R_ix, hcy, R_ix * 2, bottom_h + 40, TFT_BLACK);

    // Bo'shliq ichki chegarasiga mayin neon chegara
    sprite.drawEllipse(hcx, hcy, R_ix, R_iy, glowCol);

    // 4. Yuqori gumbaz nur jilosi (Specular highlight curve)
    if (R_oy > 20) {
      sprite.drawEllipse((int)cx, (int)cy, R_ox - 6, R_oy - 4, hiCol);
      // Pastki yarmini qora bilan tozalash
      sprite.fillRect((int)cx - R_ox, (int)cy, R_ox * 2, bottom_h + 10, TFT_BLACK);
      // Hollow qayta tozalash
      sprite.fillEllipse(hcx, hcy, R_ix, R_iy, TFT_BLACK);
      sprite.fillRect(hcx - R_ix, hcy, R_ix * 2, bottom_h + 40, TFT_BLACK);
      // Gumbaz tanasini qayta mustahkamlash
      sprite.fillEllipse((int)cx, (int)cy - 4, R_ox - 10, R_oy - 8, mainCol);
      sprite.fillEllipse(hcx, hcy, R_ix, R_iy, TFT_BLACK);
      sprite.fillRect(hcx - R_ix, hcy, R_ix * 2, bottom_h + 40, TFT_BLACK);
    }

    // 5. Rasmdagi Dumaloq Nur-Qorachiq (Luminous Pupil Bead)
    if (R_iy > 10) {
      float pupil_x = cx + (isLeft ? 18.0f : -18.0f);
      float pupil_y = cy + 4.0f;

      // Agar LOOK_LEFT / LOOK_RIGHT yoki THINK bo'lsa
      if (currentState == STATE_LOOK_LEFT) pupil_x -= 14.0f;
      else if (currentState == STATE_LOOK_RIGHT) pupil_x += 14.0f;
      else if (currentState == STATE_THINK) {
        pupil_x += 12.0f;
        pupil_y -= 8.0f;
      }

      int px = (int)pupil_x;
      int py = (int)pupil_y;

      // Tashqi halo
      sprite.fillCircle(px, py, 14, glowCol);
      // Asosiy sfera
      sprite.fillCircle(px, py, 10, mainCol);
      // Oq yorqin yadro
      sprite.fillCircle(px, py, 6, hiCol);
      // Specular yaltiroq nuqta
      sprite.fillCircle(px + 2, py - 3, 3, TFT_WHITE);

      // Rasmdagi o'ng ko'zdagi ikkinchi yumshoq linza nuri (Depth lens flare)
      if (!isLeft && currentState == STATE_IDLE) {
        sprite.fillCircle(px - 14, py + 3, 5, lgfx::color565(0, 60, 120));
        sprite.fillCircle(px - 13, py + 4, 3, lgfx::color565(0, 130, 190));
      }
    }
  }

  // ==========================================================================
  // Gorizontal Yumilgan Pirpirash Chizig'i (—)
  // ==========================================================================
  void drawClosedBlinkLine(float cx, float cy, uint16_t mainCol, uint16_t glowCol, uint16_t hiCol) {
    int lineW = 104;
    int lineH = 6;
    int rx = (int)(cx - lineW * 0.5f);
    int ry = (int)(cy - lineH * 0.5f);

    sprite.fillRoundRect(rx - 2, ry - 2, lineW + 4, lineH + 4, 3, glowCol);
    sprite.fillRoundRect(rx, ry, lineW, lineH, 3, mainCol);
    sprite.fillRoundRect(rx + 6, ry + 1, lineW - 12, lineH - 2, 2, hiCol);
  }
};
