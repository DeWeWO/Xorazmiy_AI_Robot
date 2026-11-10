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
  STATE_IDLE,        // Sokin kiber nigoh (jonli nafas, mayin qarash va tabiiy pirpirash)
  STATE_HAPPY,       // Quvnoq tabassum (Rasmdek: qoshlar yuqorida, ko'zlar kuluvchi yoy ^_^)
  STATE_WAKEUP,      // Uyg'onish ("Xorazmiy!" deganda chaqnab uyg'onish)
  STATE_LISTEN,      // Tinglash ("Labbay!" - diqqat bilan oldinga qarash va neon aura)
  STATE_THINK,       // O'ylash (Asimmetrik qoshlar, kahrabo rang va yuqoriga qarash)
  STATE_LOOK_LEFT,   // Chapga qarash (suhbatdoshga ergashish)
  STATE_LOOK_RIGHT,  // O'ngga qarash (suhbatdoshga ergashish)
  STATE_BLINK        // Bir martalik gorizontal pirpirash (—)
};

// ==============================================================================
// 4. Premium Robot Ko'z Animatsiya Dvigateli (Qoshlar + Kulgu Yoyi + Nur Qorachiq)
// ==============================================================================
class EyeEngine {
public:
  LGFX_EyeLeft eyeLeft;
  LGFX_EyeRight eyeRight;
  LGFX_Sprite sprite;

  EyeState currentState = STATE_IDLE;
  uint8_t leftRotation = 0;
  uint8_t rightRotation = 0;

  // Avtomatik Demo Rejimi (Barcha animatsiyalarni navbatma-navbat ko'rsatish)
  bool demoMode = true;
  unsigned long lastDemoSwitchTime = 0;
  uint8_t demoStep = 0;

  // Gaze / Qarash koordinatalari (Silliq lerp uchun)
  float gazeX = 0.0f;
  float gazeY = 0.0f;
  float targetGazeX = 0.0f;
  float targetGazeY = 0.0f;

  // Qoshlar holati
  float browOffsetY = 0.0f;
  float targetBrowOffsetY = 0.0f;

  // Pirpirash (Squash & Stretch: qovoqlar gorizontal chiziqqacha yumiladi)
  bool isBlinking = false;
  float blinkProgress = 0.0f; // 0.0 (ochiq) -> 1.0 (to'liq yumuq gorizontal chiziq)
  unsigned long lastBlinkTime = 0;
  unsigned long nextBlinkInterval = 3600;

  // Saccade (Tirik robotdek atrofga mayin nazar tashlash)
  unsigned long lastGlanceTime = 0;
  unsigned long nextGlanceInterval = 3200;

  // Ranglar (User rasmiga 100% mos elektr moviy va kahrabo palitrasi)
  uint16_t COLOR_CYAN_HI   = lgfx::color565(190, 248, 255); // Markaziy oq-moviy nur
  uint16_t COLOR_CYAN_MAIN = lgfx::color565(0, 215, 255);   // Yorqin elektr kiber havorang
  uint16_t COLOR_CYAN_GLOW = lgfx::color565(0, 70, 140);    // Yumshoq neon aura
  uint16_t COLOR_AMBER_MAIN= lgfx::color565(255, 195, 30);  // O'ylash iliq kahrabo
  uint16_t COLOR_AMBER_GLOW= lgfx::color565(140, 85, 10);

  void init() {
    eyeLeft.init();
    eyeRight.init();

    eyeLeft.setBrightness(255);
    eyeRight.setBrightness(255);

    setRotation(leftRotation, rightRotation);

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

  void setRotation(uint8_t rot) {
    leftRotation = rot % 4;
    rightRotation = rot % 4;
    eyeLeft.setRotation(leftRotation);
    eyeRight.setRotation(rightRotation);
    Serial.printf("[EYES] Ikkala ekran burilishi: L=%d, R=%d\n", leftRotation, rightRotation);
  }

  void setRotation(uint8_t lRot, uint8_t rRot) {
    leftRotation = lRot % 4;
    rightRotation = rRot % 4;
    eyeLeft.setRotation(leftRotation);
    eyeRight.setRotation(rightRotation);
    Serial.printf("[EYES] Ekran burilishlari: Left=%d, Right=%d\n", leftRotation, rightRotation);
  }

  void setHorizontalBlink(bool horiz) {
    // Gorizontal pirpirash o'rnatish
    Serial.printf("[EYES] Pirpirash rejimi: %s\n", horiz ? "Gorizontal" : "Standart");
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
      targetBrowOffsetY = -12.0f; // Qoshlar quvonchdan yuqoriga ko'tariladi
    } else if (state == STATE_THINK) {
      targetGazeX = 26.0f;  // O'ngga
      targetGazeY = -22.0f; // Yuqoriga o'ylanib qarash
      targetBrowOffsetY = -6.0f;
    } else if (state == STATE_WAKEUP) {
      targetGazeX = 0.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -18.0f; // Uyg'onishda qoshlar baland ko'tariladi
      triggerBlink();
    } else if (state == STATE_LISTEN) {
      targetGazeX = 0.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -8.0f;
    } else if (state == STATE_LOOK_LEFT) {
      targetGazeX = -42.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -4.0f;
    } else if (state == STATE_LOOK_RIGHT) {
      targetGazeX = 42.0f;
      targetGazeY = 0.0f;
      targetBrowOffsetY = -4.0f;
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

    // 0. Demo Rejimi (Har 3.2 soniyada navbatdagi emotsiyani namoyish etish)
    if (demoMode) {
      unsigned long stepDuration = (demoStep == 1 || demoStep == 2) ? 3500 : 3000;
      if (now - lastDemoSwitchTime > stepDuration) {
        lastDemoSwitchTime = now;
        demoStep = (demoStep + 1) % 7;

        switch (demoStep) {
          case 0: setState(STATE_HAPPY); break;      // Rasmdagi quvnoq jilmayish
          case 1: setState(STATE_IDLE); break;       // Sokin kiber nigoh
          case 2: setState(STATE_WAKEUP); break;     // Uyg'onish
          case 3: setState(STATE_LISTEN); break;     // Tinglash aurosi
          case 4: setState(STATE_THINK); break;      // O'ylash (asimmetrik qosh)
          case 5: setState(STATE_LOOK_LEFT); break;  // Chapga qarash
          case 6: setState(STATE_LOOK_RIGHT); break; // O'ngga qarash
        }
      }
    }

    // 1. Avtomatik tabiiy pirpirash
    if (!isBlinking && (now - lastBlinkTime > nextBlinkInterval)) {
      triggerBlink();
      lastBlinkTime = now;
      nextBlinkInterval = random(3200, 5800);
    }

    // 2. Gorizontal Pirpirash Animatsiyasi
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

    // 3. IDLE holatida tabiiy kichik sakkadalar
    if (currentState == STATE_IDLE && !isBlinking) {
      if (now - lastGlanceTime > nextGlanceInterval) {
        lastGlanceTime = now;
        nextGlanceInterval = random(2400, 4800);

        float ang = random(0, 360) * 0.0174533f;
        float dist = (float)random(0, 16);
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
    drawSingleEye(true);
    sprite.pushSprite(&eyeLeft, 0, 0);

    // O'ng ko'zni chizish
    drawSingleEye(false);
    sprite.pushSprite(&eyeRight, 0, 0);
  }

private:
  void drawSingleEye(bool isLeft) {
    sprite.fillScreen(TFT_BLACK);

    unsigned long now = millis();
    float breath = sin(now * 0.0035f) * 2.5f; // Nafas tebranishi

    // Ranglarni holatga qarab tanlash
    uint16_t mainCol = COLOR_CYAN_MAIN;
    uint16_t glowCol = COLOR_CYAN_GLOW;
    uint16_t hiCol   = COLOR_CYAN_HI;

    if (currentState == STATE_THINK) {
      mainCol = COLOR_AMBER_MAIN;
      glowCol = COLOR_AMBER_GLOW;
      hiCol   = lgfx::color565(255, 240, 180);
    } else if (currentState == STATE_WAKEUP) {
      mainCol = TFT_WHITE;
      glowCol = COLOR_CYAN_MAIN;
      hiCol   = TFT_WHITE;
    }

    // ========================================================================
    // 1. QOSH (EYEBROW) CHIZISH
    // ========================================================================
    float browX = 120.0f + gazeX * 0.35f;
    float browY = 62.0f + browOffsetY + breath * 0.5f;
    float browTilt = isLeft ? -5.0f : 5.0f; // Sokin holatda tabiiy qosh qiyaligi
    float browArch = 13.0f;

    if (currentState == STATE_HAPPY) {
      browY -= 8.0f;
      browArch = 18.0f; // Quvnoq baland egilgan qosh
      browTilt = isLeft ? -7.0f : 7.0f;
    } else if (currentState == STATE_THINK) {
      // Qiziqarli asimmetrik qosh: Bir tomoni pastga tushadi, ikkinchi tomoni o'ylanib baland ko'tariladi
      if (isLeft) {
        browTilt = -14.0f;
        browY += 6.0f;
      } else {
        browTilt = 22.0f;
        browY -= 12.0f;
        browArch = 18.0f;
      }
    } else if (currentState == STATE_WAKEUP) {
      browY -= 12.0f;
      browArch = 16.0f;
    }

    // Pirpirashda qosh biroz pastga engashadi
    if (blinkProgress > 0.0f) {
      browY += blinkProgress * 12.0f;
    }

    drawEyebrow(browX, browY, browTilt, browArch, 82.0f, mainCol, glowCol, hiCol);

    // ========================================================================
    // 2. TINGLASH REJIMI (LISTEN AURA AYLANA PULSI)
    // ========================================================================
    if (currentState == STATE_LISTEN) {
      float pulse = (sin(now * 0.009f) + 1.0f) * 0.5f; // 0..1
      uint16_t auraCol = lgfx::color565(0, (uint8_t)(140 + 115 * pulse), 255);
      sprite.drawCircle(LCD_CENTER_X, LCD_CENTER_Y, 102, auraCol);
      sprite.drawCircle(LCD_CENTER_X, LCD_CENTER_Y, 103, auraCol);
    }

    // ========================================================================
    // 3. ASOSIY KO'Z TANASI
    // ========================================================================
    float eyeCX = 120.0f + gazeX;
    float eyeCY = 142.0f + gazeY * 0.8f + breath;

    // A) Agar to'liq yumilish bo'lsa (Horizontal Blink Squash)
    if (blinkProgress > 0.85f) {
      drawClosedBlinkLine(eyeCX, eyeCY, mainCol, glowCol, hiCol);
      return;
    }

    // B) HAPPY HOLATI (User rasmiga 100% mos kuluvchi qalin yoy + nur qorachiq)
    if (currentState == STATE_HAPPY) {
      drawHappyEyeArc(eyeCX, eyeCY, isLeft, mainCol, glowCol, hiCol);
      return;
    }

    // C) OCHIQ KO'Z (IDLE, WAKEUP, LISTEN, THINK, LOOK_LEFT, LOOK_RIGHT)
    drawOpenRobotEye(eyeCX, eyeCY, isLeft, mainCol, glowCol, hiCol);
  }

  // ==========================================================================
  // Silliq Glowing Qosh (Eyebrow)
  // ==========================================================================
  void drawEyebrow(float cx, float cy, float tiltDeg, float archH, float len,
                   uint16_t mainCol, uint16_t glowCol, uint16_t hiCol) {
    float rad = tiltDeg * 0.0174533f;
    float cosA = cos(rad);
    float sinA = sin(rad);

    const int STEPS = 25;
    for (int i = 0; i < STEPS; i++) {
      float t = -1.0f + 2.0f * (float)i / (float)(STEPS - 1); // -1.0 .. +1.0
      float lx = t * (len * 0.5f);
      float ly = -(1.0f - t * t) * archH; // Yuqoriga egilgan arch

      float rx = lx * cosA - ly * sinA;
      float ry = lx * sinA + ly * cosA;

      int px = (int)(cx + rx);
      int py = (int)(cy + ry);

      // 1. Tashqi yumshoq neon aura
      sprite.fillCircle(px, py, 5, glowCol);
      // 2. Asosiy yorqin qosh tanasi
      sprite.fillCircle(px, py, 3, mainCol);
      // 3. Markaziy oq nur jilosi
      if (i >= 4 && i <= STEPS - 5) {
        sprite.fillCircle(px, py, 1, hiCol);
      }
    }
  }

  // ==========================================================================
  // Quvnoq Kulgu Yoyi (Happy Eye Arc - User rasmidek go'zal qalin yarim oy)
  // ==========================================================================
  void drawHappyEyeArc(float cx, float cy, bool isLeft, uint16_t mainCol, uint16_t glowCol, uint16_t hiCol) {
    // Pirpirash omili
    float squash = 1.0f - blinkProgress;

    // Yoy parametrlari: Yuqoriga egilgan qalin yarim oy (Crescent)
    float R = 48.0f * squash;
    int strokeR = 10; // Qalinlik radiusi (~20px qalin nurli yoy)

    const int ARC_STEPS = 36;
    float startAng = 200.0f * 0.0174533f;
    float endAng   = 340.0f * 0.0174533f;

    for (int i = 0; i < ARC_STEPS; i++) {
      float a = startAng + (endAng - startAng) * ((float)i / (float)(ARC_STEPS - 1));
      float px = cx + cos(a) * R;
      float py = (cy + 18.0f) + sin(a) * (R * 0.88f); // Screen koordinatasida manfiy sin yuqoriga chiqadi

      // 1. Tashqi aura
      sprite.fillCircle((int)px, (int)py, strokeR + 3, glowCol);
      // 2. Asosiy elektr kiber tanasi
      sprite.fillCircle((int)px, (int)py, strokeR, mainCol);
      // 3. Oq-moviy yorqin markaz
      sprite.fillCircle((int)px, (int)py, strokeR - 4, hiCol);
    }

    // Rasmdagi ko'z ostidagi kichik quvnoq nur-qorachiq (Sparkle bead)
    float pupilX = cx + (isLeft ? 14.0f : -14.0f);
    float pupilY = cy - 2.0f;

    if (squash > 0.5f) {
      sprite.fillCircle((int)pupilX, (int)pupilY, 8, glowCol);
      sprite.fillCircle((int)pupilX, (int)pupilY, 6, mainCol);
      sprite.fillCircle((int)pupilX + 1, (int)pupilY - 1, 3, TFT_WHITE);
    }
  }

  // ==========================================================================
  // Ochiq Robot Ko'zi (Expressive Visor Arch + Glowing Pupil Bead)
  // ==========================================================================
  void drawOpenRobotEye(float cx, float cy, bool isLeft, uint16_t mainCol, uint16_t glowCol, uint16_t hiCol) {
    float openFactor = 1.0f - blinkProgress;
    float w = 104.0f;
    float h = 106.0f * openFactor;
    int r = min(36, (int)(h * 0.40f));

    int rx = (int)(cx - w * 0.5f);
    int ry = (int)(cy - h * 0.5f);
    int iw = (int)w;
    int ih = (int)h;

    // 1. Tashqi yumshoq neon kontur
    sprite.drawRoundRect(rx - 3, ry - 3, iw + 6, ih + 6, r + 3, glowCol);
    sprite.drawRoundRect(rx - 2, ry - 2, iw + 4, ih + 4, r + 2, glowCol);
    sprite.drawRoundRect(rx - 1, ry - 1, iw + 2, ih + 2, r + 1, mainCol);

    // 2. Yuqori qalin qovoq arki (Visor Hood)
    if (ih > 30) {
      int hoodH = min(26, (int)(ih * 0.38f));
      sprite.fillRoundRect(rx, ry, iw, hoodH, r, mainCol);
      sprite.fillRoundRect(rx + 4, ry + 3, iw - 8, hoodH - 6, max(4, r - 3), hiCol);

      // Pastki ingichka qavariq chegara
      sprite.drawRoundRect(rx, ry + ih - 10, iw, 10, 5, mainCol);
    }

    // 3. Markazdagi Lojik Nur-Qorachiq (Expressive Pupil Gem)
    if (ih > 28) {
      // Qorachiq qarash yo'nalishiga qarab siljiydi
      float px = cx + (targetGazeX - gazeX) * 0.4f;
      float py = cy + 4.0f + (targetGazeY - gazeY) * 0.4f;

      // Agar LOOK_LEFT / LOOK_RIGHT bo'lsa
      if (currentState == STATE_LOOK_LEFT) px -= 18.0f;
      else if (currentState == STATE_LOOK_RIGHT) px += 18.0f;
      else if (currentState == STATE_THINK) {
        px += 14.0f;
        py -= 14.0f;
      }

      int pupR = 14;
      sprite.fillCircle((int)px, (int)py, pupR + 4, glowCol);
      sprite.fillCircle((int)px, (int)py, pupR, mainCol);
      sprite.fillCircle((int)px, (int)py, pupR - 5, hiCol);

      // Zamonaviy specular jilo nuqtasi (Glint)
      sprite.fillCircle((int)px + 4, (int)py - 4, 3, TFT_WHITE);
    }
  }

  // ==========================================================================
  // Gorizontal Yumilgan Pirpirash Chizig'i (—)
  // ==========================================================================
  void drawClosedBlinkLine(float cx, float cy, uint16_t mainCol, uint16_t glowCol, uint16_t hiCol) {
    int lineW = 98;
    int lineH = 6;
    int rx = (int)(cx - lineW * 0.5f);
    int ry = (int)(cy - lineH * 0.5f);

    sprite.fillRoundRect(rx - 2, ry - 2, lineW + 4, lineH + 4, 3, glowCol);
    sprite.fillRoundRect(rx, ry, lineW, lineH, 3, mainCol);
    sprite.fillRoundRect(rx + 6, ry + 1, lineW - 12, lineH - 2, 2, hiCol);
  }
};
