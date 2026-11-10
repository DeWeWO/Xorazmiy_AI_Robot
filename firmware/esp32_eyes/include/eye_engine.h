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
// 3. Ko'z Holatlari va Rejimlari
// ==============================================================================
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

enum EyeStyle {
  STYLE_CYBER_ROBOT,
  STYLE_HUMAN_ORGANIC,
  STYLE_PIXAR_EMOTIVE
};

// ==============================================================================
// 4. Ko'z Animatsiyasi Dvigateli (Eye Animation Engine)
// ==============================================================================
class EyeEngine {
public:
  LGFX_EyeLeft eyeLeft;
  LGFX_EyeRight eyeRight;
  LGFX_Sprite sprite;

  EyeState currentState = STATE_IDLE;
  EyeStyle currentStyle = STYLE_CYBER_ROBOT;

  // Qovoq yo'nalishi: true = Gorizontal (Chap va O'ngdan markazga), false = Vertikal
  bool horizontalBlink = true;

  // Avtomatik Demo rejimi (barcha animatsiyalarni navbat bilan ko'rsatish)
  bool demoMode = true;
  unsigned long lastDemoTime = 0;
  int demoStep = 0;
  const unsigned long DEMO_STEP_INTERVAL = 3500; // Har 3.5 soniyada keyingi animatsiya

  // Qorachiq koordinatalari va silliq siljish
  float pupilX = LCD_CENTER_X;
  float pupilY = LCD_CENTER_Y;
  float targetPupilX = LCD_CENTER_X;
  float targetPupilY = LCD_CENTER_Y;

  // Ko'z pirpirashi (Blink)
  bool isBlinking = false;
  float blinkAmount = 0.0f; // 0.0 (ochiq) dan 1.0 (to'liq yumuq) gacha
  unsigned long lastBlinkTime = 0;
  unsigned long nextBlinkInterval = 4000;

  // Sakkadik tabiiy harakat (Saccade)
  unsigned long lastSaccadeTime = 0;
  unsigned long nextSaccadeInterval = 3000;

  // Sci-Fi Orbita va aylanish burchagi (Think rejimida)
  float hudAngle = 0.0f;
  float pulseScale = 1.0f;

  void init() {
    // 1. Ekranlarni initsializatsiya qilish
    eyeLeft.init();
    eyeRight.init();

    eyeLeft.setBrightness(240);
    eyeRight.setBrightness(240);

    eyeLeft.fillScreen(TFT_BLACK);
    eyeRight.fillScreen(TFT_BLACK);

    // 2. 8MB PSRAM da 240x240 16-bit rangli sprite (Double Buffer)
    sprite.setColorDepth(16);
    sprite.setPsram(true);
    sprite.createSprite(LCD_WIDTH, LCD_HEIGHT);

    randomSeed(analogRead(0));
    lastBlinkTime = millis();
    lastSaccadeTime = millis();
    lastDemoTime = millis();
  }

  void setState(EyeState state) {
    demoMode = false; // Aniq buyruq kelganda avto-demo to'xtatiladi
    currentState = state;
    if (state == STATE_BLINK) {
      triggerBlink();
      return;
    }

    if (state == STATE_HAPPY) {
      targetPupilX = LCD_CENTER_X;
      targetPupilY = LCD_CENTER_Y;
    } else if (state == STATE_THINK) {
      targetPupilX = LCD_CENTER_X + 28.0f;
      targetPupilY = LCD_CENTER_Y - 32.0f; // O'ylanib yuqoriga qarash
    } else if (state == STATE_WAKEUP) {
      targetPupilX = LCD_CENTER_X;
      targetPupilY = LCD_CENTER_Y;
      triggerBlink();
    } else if (state == STATE_LISTEN) {
      targetPupilX = LCD_CENTER_X;
      targetPupilY = LCD_CENTER_Y;
    } else if (state == STATE_LOOK_LEFT) {
      targetPupilX = LCD_CENTER_X - 40.0f;
      targetPupilY = LCD_CENTER_Y;
    } else if (state == STATE_LOOK_RIGHT) {
      targetPupilX = LCD_CENTER_X + 40.0f;
      targetPupilY = LCD_CENTER_Y;
    } else {
      targetPupilX = LCD_CENTER_X;
      targetPupilY = LCD_CENTER_Y;
    }
  }

  void setStyle(EyeStyle style) {
    currentStyle = style;
  }

  void setDemoMode(bool enable) {
    demoMode = enable;
    lastDemoTime = millis();
    if (enable) {
      Serial.println("[EYES] Avtomatik Demo Shou rejimi yoqildi!");
    } else {
      Serial.println("[EYES] Demo rejimi o'chirildi (qo'lda boshqaruv).");
    }
  }

  void setHorizontalBlink(bool enable) {
    horizontalBlink = enable;
    if (enable) {
      Serial.println("[EYES] Pirpirash yo'nalishi: GORIZONTAL");
    } else {
      Serial.println("[EYES] Pirpirash yo'nalishi: VERTIKAL");
    }
  }

  void setRotation(uint8_t rot) {
    eyeLeft.setRotation(rot % 4);
    eyeRight.setRotation(rot % 4);
    Serial.printf("[EYES] Ekran burilish burchagi (Rotation): %d\n", rot % 4);
  }

  void triggerBlink() {
    isBlinking = true;
    blinkAmount = 0.0f;
  }

  void update() {
    unsigned long now = millis();

    // 0. Avtomatik Demo Showcase (Barcha animatsiyalarni navbat bilan ko'rsatish)
    if (demoMode && (now - lastDemoTime > DEMO_STEP_INTERVAL)) {
      lastDemoTime = now;
      demoStep = (demoStep + 1) % 9;

      switch (demoStep) {
        case 0:
          currentState = STATE_WAKEUP;
          currentStyle = STYLE_CYBER_ROBOT;
          targetPupilX = LCD_CENTER_X;
          targetPupilY = LCD_CENTER_Y;
          triggerBlink();
          Serial.println(">>> [DEMO 1/9] WAKEUP (Uyg'onish chaqnashi)");
          break;
        case 1:
          currentState = STATE_LISTEN;
          Serial.println(">>> [DEMO 2/9] LISTEN (Tinglash va aura)");
          break;
        case 2:
          currentState = STATE_THINK;
          targetPupilX = LCD_CENTER_X + 28.0f;
          targetPupilY = LCD_CENTER_Y - 32.0f;
          Serial.println(">>> [DEMO 3/9] THINK (O'ylash va aylanuvchi HUD)");
          break;
        case 3:
          currentState = STATE_HAPPY;
          targetPupilX = LCD_CENTER_X;
          targetPupilY = LCD_CENTER_Y;
          Serial.println(">>> [DEMO 4/9] HAPPY (Kulgu ^_^)");
          break;
        case 4:
          currentState = STATE_LOOK_LEFT;
          targetPupilX = LCD_CENTER_X - 40.0f;
          targetPupilY = LCD_CENTER_Y;
          Serial.println(">>> [DEMO 5/9] LOOK_LEFT (Chapga qarash)");
          break;
        case 5:
          currentState = STATE_LOOK_RIGHT;
          targetPupilX = LCD_CENTER_X + 40.0f;
          targetPupilY = LCD_CENTER_Y;
          Serial.println(">>> [DEMO 6/9] LOOK_RIGHT (O'ngga qarash)");
          break;
        case 6:
          currentState = STATE_IDLE;
          currentStyle = STYLE_HUMAN_ORGANIC;
          targetPupilX = LCD_CENTER_X;
          targetPupilY = LCD_CENTER_Y;
          triggerBlink();
          Serial.println(">>> [DEMO 7/9] STYLE HUMAN (Inson ko'zi)");
          break;
        case 7:
          currentState = STATE_IDLE;
          currentStyle = STYLE_PIXAR_EMOTIVE;
          targetPupilX = LCD_CENTER_X;
          targetPupilY = LCD_CENTER_Y;
          triggerBlink();
          Serial.println(">>> [DEMO 8/9] STYLE PIXAR (Pixar robot ko'zi)");
          break;
        case 8:
          currentState = STATE_IDLE;
          currentStyle = STYLE_CYBER_ROBOT;
          targetPupilX = LCD_CENTER_X;
          targetPupilY = LCD_CENTER_Y;
          triggerBlink();
          Serial.println(">>> [DEMO 9/9] IDLE (Kutish, sakkadalar va gorizontal pirpirash)");
          break;
      }
    }

    // 1. Avtomatik tabiiy pirpirash (Blinking)
    if (!isBlinking && (now - lastBlinkTime > nextBlinkInterval)) {
      triggerBlink();
      lastBlinkTime = now;
      nextBlinkInterval = random(2800, 6000); // 2.8 - 6.0s
    }

    if (isBlinking) {
      static bool closing = true;
      if (blinkAmount == 0.0f) closing = true;

      if (closing) {
        blinkAmount += 0.22f; // Tezda yopilish
        if (blinkAmount >= 1.0f) {
          blinkAmount = 1.0f;
          closing = false;
        }
      } else {
        blinkAmount -= 0.16f; // Muloyim ochilish
        if (blinkAmount <= 0.0f) {
          blinkAmount = 0.0f;
          isBlinking = false;
        }
      }
    }

    // 2. IDLE rejimida tabiiy insoniy qorachiq siljishi (Saccades)
    if (currentState == STATE_IDLE) {
      if (now - lastSaccadeTime > nextSaccadeInterval) {
        lastSaccadeTime = now;
        nextSaccadeInterval = random(2000, 4500);

        // Markaz atrofida ±24 px tabiiy qarab turish
        float angle = random(0, 360) * 0.0174533f;
        float dist = (float)random(0, 24);
        targetPupilX = LCD_CENTER_X + cos(angle) * dist;
        targetPupilY = LCD_CENTER_Y + sin(angle) * dist * 0.6f;
      }
    }

    // 3. Qorachiqni silliq ko'chirish (Exponential Lerp)
    pupilX += (targetPupilX - pupilX) * 0.20f;
    pupilY += (targetPupilY - pupilY) * 0.20f;

    // 4. Sci-Fi animatsiyalar
    hudAngle += 2.8f;
    if (hudAngle >= 360.0f) hudAngle -= 360.0f;

    if (currentState == STATE_LISTEN) {
      pulseScale = 1.0f + sin(now * 0.007f) * 0.08f;
    } else {
      pulseScale = 1.0f;
    }
  }

  void render() {
    // Har ikkala ko'zni chizish va ekranga chiqarish
    // 1. Chap ko'zni sprite ga chizamiz
    drawEyeCanvas(pupilX, pupilY, blinkAmount, true);
    sprite.pushSprite(&eyeLeft, 0, 0);

    // 2. O'ng ko'zni sprite ga chizamiz
    drawEyeCanvas(pupilX, pupilY, blinkAmount, false);
    sprite.pushSprite(&eyeRight, 0, 0);
  }

private:
  void drawEyeCanvas(float px, float py, float blink, bool isLeft) {
    sprite.fillScreen(TFT_BLACK);

    if (currentState == STATE_HAPPY) {
      drawHappyEye();
      return;
    }

    // Stilga qarab ko'z chizish
    if (currentStyle == STYLE_CYBER_ROBOT) {
      drawCyberEye(px, py, blink, isLeft);
    } else if (currentStyle == STYLE_HUMAN_ORGANIC) {
      drawHumanEye(px, py, blink, isLeft);
    } else {
      drawPixarEye(px, py, blink, isLeft);
    }

    // Qovoq yopilishi (Blink Eyelids)
    if (blink > 0.01f) {
      drawEyelids(blink);
    }
  }

  // ==========================================================================
  // Quvnoq / Xursand Ko'zlar (Happy Arcs ^_^)
  // ==========================================================================
  void drawHappyEye() {
    float bounce = sin(millis() * 0.006f) * 3.5f;
    int centerY = LCD_CENTER_Y + 12 + (int)bounce;

    // Neon Yashil-Sariq qalin kamalak shaklidagi kulgi yoyi
    for (int r = 70; r >= 52; r--) {
      sprite.drawCircle(LCD_CENTER_X, centerY, r, lgfx::color565(50, 255, 180));
    }
    // Pastki yarmini qora bilan yopib, faqat yuqori chiroyli yoy qoldiramiz
    sprite.fillRect(0, centerY, LCD_WIDTH, LCD_HEIGHT - centerY, TFT_BLACK);

    // Nur taralishi (Aura)
    sprite.drawCircle(LCD_CENTER_X, centerY, 72, lgfx::color565(15, 120, 80));
  }

  // ==========================================================================
  // Modern Sci-Fi Kiber Ko'z (Cyber Robot Eye)
  // ==========================================================================
  void drawCyberEye(float px, float py, float blink, bool isLeft) {
    // 1. Tashqi Sci-Fi neon halqa (Aura)
    uint16_t auraColor = (currentState == STATE_WAKEUP) ? lgfx::color565(0, 255, 255) :
                         (currentState == STATE_LISTEN) ? lgfx::color565(30, 200, 255) :
                         (currentState == STATE_THINK)  ? lgfx::color565(255, 180, 0) :
                                                          lgfx::color565(0, 160, 220);

    sprite.drawCircle(LCD_CENTER_X, LCD_CENTER_Y, 94 * pulseScale, auraColor);
    sprite.drawCircle(LCD_CENTER_X, LCD_CENTER_Y, 93 * pulseScale, auraColor);

    // 2. Ko'z sklera asosi (To'q ko'k Sci-Fi foni)
    sprite.fillCircle(LCD_CENTER_X, LCD_CENTER_Y, 86, lgfx::color565(8, 18, 32));

    // 3. Iris (Kamalak parda) - Neon gradient
    float irisRadius = 54.0f * pulseScale;
    sprite.fillCircle(px, py, (int)irisRadius, lgfx::color565(0, 120, 200));
    sprite.fillCircle(px, py, (int)(irisRadius * 0.82f), lgfx::color565(0, 190, 255));
    sprite.fillCircle(px, py, (int)(irisRadius * 0.65f), lgfx::color565(120, 230, 255));

    // 4. Think rejimida aylanuvchi orbital texnologik segmentlar (HUD Ring)
    if (currentState == STATE_THINK) {
      float rad = irisRadius + 14.0f;
      for (int i = 0; i < 3; i++) {
        float a1 = hudAngle + i * 120.0f;
        float a2 = a1 + 55.0f;
        drawArc(px, py, rad, rad + 3.0f, a1, a2, lgfx::color565(255, 210, 40));
      }
    }

    // 5. Qorachiq (Pupil) - To'q kiber qora yadro
    int pupilRadius = (currentState == STATE_WAKEUP) ? 28 : 22;
    sprite.fillCircle(px, py, pupilRadius, lgfx::color565(2, 6, 14));

    // 6. Yorug'lik nuri (Specular Highlights)
    sprite.fillCircle(px - 12, py - 12, 7, TFT_WHITE);
    sprite.fillCircle(px + 10, py + 10, 3, lgfx::color565(200, 240, 255));
  }

  // ==========================================================================
  // Realistik Organik Inson Ko'zi (Realistic Human Eye)
  // ==========================================================================
  void drawHumanEye(float px, float py, float blink, bool isLeft) {
    // 1. Oq sklera asosi
    sprite.fillCircle(LCD_CENTER_X, LCD_CENTER_Y, 88, lgfx::color565(240, 245, 250));

    // 2. Chuqur moviy iris
    sprite.fillCircle(px, py, 50, lgfx::color565(20, 80, 160));
    sprite.fillCircle(px, py, 44, lgfx::color565(40, 130, 220));
    sprite.fillCircle(px, py, 36, lgfx::color565(70, 175, 240));

    // 3. Markaziy qorachiq
    sprite.fillCircle(px, py, 22, lgfx::color565(10, 10, 15));

    // 4. Nur jilosi
    sprite.fillCircle(px - 14, py - 14, 8, TFT_WHITE);
    sprite.fillCircle(px + 8, py + 12, 4, TFT_WHITE);
  }

  // ==========================================================================
  // Pixar / Emotiv Robot Ko'zi (Expressive Robot Eye)
  // ==========================================================================
  void drawPixarEye(float px, float py, float blink, bool isLeft) {
    // To'liq ekranni qamragan katta yumaloq qorachiq
    sprite.fillRoundRect(LCD_CENTER_X - 75, LCD_CENTER_Y - 75, 150, 150, 45, lgfx::color565(0, 195, 255));
    sprite.fillRoundRect(LCD_CENTER_X - 65, LCD_CENTER_Y - 65, 130, 130, 38, lgfx::color565(20, 140, 230));

    // Ko'z nuri
    sprite.fillCircle(px - 22, py - 22, 16, TFT_WHITE);
    sprite.fillCircle(px + 24, py + 20, 8, TFT_WHITE);
  }

  // ==========================================================================
  // Qovoqlar (Eyelids - Gorizontal va Vertikal moslashuvchan)
  // ==========================================================================
  void drawEyelids(float amount) {
    if (horizontalBlink) {
      // GORIZONTAL YOPILISH (Chap va O'ng tomondan markazga qarab)
      int coverW = (int)(LCD_WIDTH * 0.52f * amount);

      // Chap qovoq
      sprite.fillRect(0, 0, coverW, LCD_HEIGHT, TFT_BLACK);
      // O'ng qovoq
      sprite.fillRect(LCD_WIDTH - coverW, 0, coverW, LCD_HEIGHT, TFT_BLACK);

      // Qovoq cheti silliq chizig'i
      if (coverW > 0 && coverW < LCD_WIDTH / 2) {
        sprite.drawFastVLine(coverW, 0, LCD_HEIGHT, lgfx::color565(30, 60, 95));
        sprite.drawFastVLine(LCD_WIDTH - coverW, 0, LCD_HEIGHT, lgfx::color565(30, 60, 95));
      }
    } else {
      // VERTIKAL YOPILISH (Yuqori va Pastdan markazga qarab)
      int coverH = (int)(LCD_HEIGHT * 0.52f * amount);

      // Yuqori qovoq
      sprite.fillRect(0, 0, LCD_WIDTH, coverH, TFT_BLACK);
      // Pastki qovoq
      sprite.fillRect(0, LCD_HEIGHT - coverH, LCD_WIDTH, coverH, TFT_BLACK);

      // Qovoq cheti yumshoq chizig'i
      if (coverH > 0 && coverH < LCD_HEIGHT / 2) {
        sprite.drawFastHLine(0, coverH, LCD_WIDTH, lgfx::color565(30, 60, 95));
        sprite.drawFastHLine(0, LCD_HEIGHT - coverH, LCD_WIDTH, lgfx::color565(30, 60, 95));
      }
    }
  }

  // Yordamchi yoy chizuvchi
  void drawArc(float cx, float cy, float r1, float r2, float a1, float a2, uint16_t color) {
    float step = 3.0f;
    for (float a = a1; a < a2; a += step) {
      float rad = a * 0.0174533f;
      float x1 = cx + cos(rad) * r1;
      float y1 = cy + sin(rad) * r1;
      float x2 = cx + cos(rad) * r2;
      float y2 = cy + sin(rad) * r2;
      sprite.drawLine((int)x1, (int)y1, (int)x2, (int)y2, color);
    }
  }
};

