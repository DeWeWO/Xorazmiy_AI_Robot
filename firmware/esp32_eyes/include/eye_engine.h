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
// 3. Robot Ko'z Holatlari (Aniq va Lojik 6 ta Emotsiya)
// ==============================================================================
enum EyeState {
  STATE_IDLE,        // Sokin kutish (tirik nafas olish va tabiiy pirpirash)
  STATE_WAKEUP,      // Uyg'onish ("Xorazmiy!" deganda katta yorqin diqqat)
  STATE_LISTEN,      // Tinglash ("Labbay!" da oldinga qaragan diqqat aurosi)
  STATE_THINK,       // O'ylash (AI fikrlayotganda qiziqib yuqoriga qarash)
  STATE_HAPPY,       // Quvnoq tabassum (Wall-E / Eve uslubidagi ^_^ kulgi)
  STATE_LOOK_LEFT,   // Chapga qarash (suhbatdoshga ergashish)
  STATE_LOOK_RIGHT,  // O'ngga qarash (suhbatdoshga ergashish)
  STATE_BLINK        // Bir martalik gorizontal pirpirash
};

// ==============================================================================
// 4. Zamonaviy Robot Ko'z Animatsiyasi Dvigateli (Cozmo / Eve / Wall-E Style)
// ==============================================================================
class EyeEngine {
public:
  LGFX_EyeLeft eyeLeft;
  LGFX_EyeRight eyeRight;
  LGFX_Sprite sprite;

  EyeState currentState = STATE_IDLE;
  uint8_t leftRotation = 0;
  uint8_t rightRotation = 0;
  bool horizontalSquash = true; // Gorizontal chiziqqa pirpirash

  // Avtomatik demo rejimi (Barcha animatsiyalarni navbat bilan ko'rsatish)
  bool demoMode = true;
  unsigned long lastDemoSwitchTime = 0;
  uint8_t demoStep = 0;

  // Markaziy koordinatalar
  float posX = LCD_CENTER_X;
  float posY = LCD_CENTER_Y;
  float targetX = LCD_CENTER_X;
  float targetY = LCD_CENTER_Y;

  // Ko'z o'lchamlari (Kapsula / Squircle)
  float baseW = 105.0f; // Asosiy eni
  float baseH = 125.0f; // Asosiy bo'yi
  float currW = 105.0f;
  float currH = 125.0f;

  // Gorizontal pirpirash (Squash & Stretch: bo'yi qisqarib ingichka chiziq bo'ladi)
  bool isBlinking = false;
  float blinkProgress = 0.0f; // 0.0 (ochiq) -> 1.0 (to'liq yumuq gorizontal chiziq)
  unsigned long lastBlinkTime = 0;
  unsigned long nextBlinkInterval = 3500;

  // Sokin holatda atrofga mayin qarash (Saccade)
  unsigned long lastGlanceTime = 0;
  unsigned long nextGlanceInterval = 3000;

  // Ranglar (Futuristik Neon Kiber Robot)
  uint16_t COLOR_MAIN  = lgfx::color565(0, 230, 255);  // Yorqin Electric Cyan
  uint16_t COLOR_GLOW  = lgfx::color565(0, 70, 130);   // Neon tashqi aura
  uint16_t COLOR_HAPPY = lgfx::color565(30, 255, 170); // Quvnoq zumrad-yashil
  uint16_t COLOR_THINK = lgfx::color565(255, 205, 45); // O'ylash iliq sariq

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
    Serial.printf("[EYES] Ikkala displey burilishi (Rotation): L=%d, R=%d\n", leftRotation, rightRotation);
  }

  void setRotation(uint8_t lRot, uint8_t rRot) {
    leftRotation = lRot % 4;
    rightRotation = rRot % 4;
    eyeLeft.setRotation(leftRotation);
    eyeRight.setRotation(rightRotation);
    Serial.printf("[EYES] Displey burilishlari: Left=%d, Right=%d\n", leftRotation, rightRotation);
  }

  void setHorizontalBlink(bool horiz) {
    horizontalSquash = horiz;
    Serial.printf("[EYES] Pirpirash yo'nalishi (HorizontalSquash): %s\n", horiz ? "HA (Gorizontal)" : "YO'Q (Vertikal)");
  }

  void setDemoMode(bool enable) {
    demoMode = enable;
    if (enable) {
      demoStep = 0;
      lastDemoSwitchTime = millis();
      Serial.println("[EYES] Demo rejimi YOQILDI (Barcha animatsiyalar navbatma-navbat ko'rsatiladi).");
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
      targetX = LCD_CENTER_X;
      targetY = LCD_CENTER_Y;
    } else if (state == STATE_THINK) {
      targetX = LCD_CENTER_X + 24.0f;
      targetY = LCD_CENTER_Y - 25.0f; // O'ylanib yuqoriga qarash
    } else if (state == STATE_WAKEUP) {
      targetX = LCD_CENTER_X;
      targetY = LCD_CENTER_Y;
      triggerBlink();
    } else if (state == STATE_LISTEN) {
      targetX = LCD_CENTER_X;
      targetY = LCD_CENTER_Y;
    } else if (state == STATE_LOOK_LEFT) {
      targetX = LCD_CENTER_X - 44.0f;
      targetY = LCD_CENTER_Y;
    } else if (state == STATE_LOOK_RIGHT) {
      targetX = LCD_CENTER_X + 44.0f;
      targetY = LCD_CENTER_Y;
    } else { // IDLE
      targetX = LCD_CENTER_X;
      targetY = LCD_CENTER_Y;
    }
  }

  void triggerBlink() {
    isBlinking = true;
    blinkProgress = 0.0f;
  }

  void update() {
    unsigned long now = millis();

    // 0. Demo Rejimi (Avtomatik har 3 soniyada animatsiyalarni ko'rsatish)
    if (demoMode) {
      unsigned long stepDuration = (demoStep == 1 || demoStep == 5 || demoStep == 6) ? 2200 : 3200;
      if (now - lastDemoSwitchTime > stepDuration) {
        lastDemoSwitchTime = now;
        demoStep = (demoStep + 1) % 7;

        switch (demoStep) {
          case 0: setState(STATE_IDLE); break;
          case 1: setState(STATE_WAKEUP); break;
          case 2: setState(STATE_LISTEN); break;
          case 3: setState(STATE_THINK); break;
          case 4: setState(STATE_HAPPY); break;
          case 5: setState(STATE_LOOK_LEFT); break;
          case 6: setState(STATE_LOOK_RIGHT); break;
        }
      }
    }

    // 1. Avtomatik tabiiy pirpirash
    if (!isBlinking && (now - lastBlinkTime > nextBlinkInterval)) {
      triggerBlink();
      lastBlinkTime = now;
      nextBlinkInterval = random(3000, 5500); // Har 3-5.5 soniyada
    }

    // 2. Gorizontal Pirpirash Animatsiyasi (Squash to sleek horizontal bar)
    if (isBlinking) {
      static bool closing = true;
      if (blinkProgress == 0.0f) closing = true;

      if (closing) {
        blinkProgress += 0.28f; // Tez yumilish
        if (blinkProgress >= 1.0f) {
          blinkProgress = 1.0f;
          closing = false;
        }
      } else {
        blinkProgress -= 0.22f; // Tez ochilish
        if (blinkProgress <= 0.0f) {
          blinkProgress = 0.0f;
          isBlinking = false;
        }
      }
    }

    // 3. IDLE paytida ko'zlarni tirikdek mayin qimirlatish
    if (currentState == STATE_IDLE && !isBlinking) {
      if (now - lastGlanceTime > nextGlanceInterval) {
        lastGlanceTime = now;
        nextGlanceInterval = random(2200, 4800);

        // Markaz atrofida kichik insoniy siljish (±16 px)
        float ang = random(0, 360) * 0.0174533f;
        float dist = (float)random(0, 16);
        targetX = LCD_CENTER_X + cos(ang) * dist;
        targetY = LCD_CENTER_Y + sin(ang) * dist * 0.5f;
      }
    }

    // 4. Silliq interpolatsiya (Lerp)
    posX += (targetX - posX) * 0.24f;
    posY += (targetY - posY) * 0.24f;

    // 5. Tirik robot nafas olishi (Subtle Breathing Scale ±3%)
    float breath = sin(now * 0.0035f) * 0.03f;
    float targetHeight = baseH * (1.0f + breath);
    float targetWidth  = baseW * (1.0f - breath * 0.5f);

    // Pirpirashda gorizontal chiziqqacha (6 px) qisqartirish
    if (blinkProgress > 0.0f) {
      if (horizontalSquash) {
        // Balandlik qisqaradi, eni biroz cho'ziladi -> Gorizontal chiziq (—)
        float hFactor = 1.0f - blinkProgress * 0.95f;
        targetHeight = max(6.0f, targetHeight * hFactor);
        targetWidth  = targetWidth * (1.0f + blinkProgress * 0.15f);
      } else {
        // Eni qisqaradi, balandlik cho'ziladi
        float wFactor = 1.0f - blinkProgress * 0.95f;
        targetWidth  = max(6.0f, targetWidth * wFactor);
        targetHeight = targetHeight * (1.0f + blinkProgress * 0.15f);
      }
    }

    currW += (targetWidth  - currW) * 0.35f;
    currH += (targetHeight - currH) * 0.35f;
  }

  void render() {
    // Chap ko'zni ekranga chizish
    drawRobotEye(posX, posY, currW, currH, true);
    sprite.pushSprite(&eyeLeft, 0, 0);

    // O'ng ko'zni ekranga chizish
    drawRobotEye(posX, posY, currW, currH, false);
    sprite.pushSprite(&eyeRight, 0, 0);
  }

private:
  void drawRobotEye(float cx, float cy, float w, float h, bool isLeft) {
    sprite.fillScreen(TFT_BLACK);

    // ========================================================================
    // A) QUWNOQ / TABASSUM HOLATI (Wall-E / Eve Style Cheerful Crescent ^_^)
    // ========================================================================
    if (currentState == STATE_HAPPY) {
      drawHappyArc(cx, cy);
      return;
    }

    // ========================================================================
    // B) ASOSIY FUTURISTIK ROBOT KO'ZI (Sleek Glowing Neon Capsule)
    // ========================================================================
    int rx = (int)(cx - w * 0.5f);
    int ry = (int)(cy - h * 0.5f);
    int iw = (int)w;
    int ih = (int)h;
    int r  = min(38, (int)(h * 0.35f)); // Yumaloq burchak radiusi

    uint16_t mainColor = COLOR_MAIN;
    uint16_t glowColor = COLOR_GLOW;

    if (currentState == STATE_THINK) {
      mainColor = COLOR_THINK;
      glowColor = lgfx::color565(120, 90, 10);
    } else if (currentState == STATE_WAKEUP) {
      mainColor = TFT_WHITE;
      glowColor = COLOR_MAIN;
    }

    // 1. Tashqi yumshoq neon aura (Glow border)
    if (ih > 12) {
      sprite.drawRoundRect(rx - 3, ry - 3, iw + 6, ih + 6, r + 3, glowColor);
      sprite.drawRoundRect(rx - 2, ry - 2, iw + 4, ih + 4, r + 2, glowColor);
      sprite.drawRoundRect(rx - 1, ry - 1, iw + 2, ih + 2, r + 1, glowColor);
    }

    // 2. Asosiy yorqin kapsula tanasi
    sprite.fillRoundRect(rx, ry, iw, ih, r, mainColor);

    // 3. Markaziy nur jilosi (Specular highlight)
    if (ih > 25 && iw > 30) {
      int inRx = rx + 6;
      int inRy = ry + 6;
      int inW  = iw - 12;
      int inH  = (int)(ih * 0.42f);
      int inR  = max(8, r - 6);
      sprite.fillRoundRect(inRx, inRy, inW, inH, inR, lgfx::color565(180, 245, 255));

      // Kichik zamonaviy specular jilo nuqtasi
      sprite.fillCircle(rx + 18, ry + 18, 6, TFT_WHITE);
      sprite.fillCircle(rx + 28, ry + 15, 3, TFT_WHITE);
    }

    // 4. Tinglash rejimida nafas oluvchi aura
    if (currentState == STATE_LISTEN && ih > 20) {
      float pulse = (sin(millis() * 0.008f) + 1.0f) * 0.5f; // 0..1
      uint16_t ringColor = lgfx::color565((uint8_t)(0), (uint8_t)(160 + 95 * pulse), 255);
      sprite.drawCircle(LCD_CENTER_X, LCD_CENTER_Y, 96, ringColor);
      sprite.drawCircle(LCD_CENTER_X, LCD_CENTER_Y, 97, ringColor);
    }
  }

  // ==========================================================================
  // Wall-E / Eve uslubidagi tabassum (Happy Arc ^_^)
  // ==========================================================================
  void drawHappyArc(float cx, float cy) {
    float bounce = sin(millis() * 0.006f) * 3.0f;
    int y = (int)(cy + 8 + bounce);

    // Qalin neon kulgi yoyi
    for (int thick = 0; thick < 16; thick++) {
      sprite.drawCircle(LCD_CENTER_X, y, 68 - thick, COLOR_HAPPY);
    }

    // Pastki yarmini qora qilib, faqat yuqori go'zal tabassumni qoldiramiz
    sprite.fillRect(0, y - 5, LCD_WIDTH, LCD_HEIGHT - (y - 5), TFT_BLACK);

    // Aura
    sprite.drawCircle(LCD_CENTER_X, y, 71, lgfx::color565(10, 100, 60));
  }
};
