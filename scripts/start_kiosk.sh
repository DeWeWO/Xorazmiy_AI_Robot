#!/bin/bash
# ==============================================================================
# XORAZMIY AI ROBOT - Ko'krak Ekrani Kiosk Rejimi Ishga Tushiruvchisi
# ==============================================================================

# Server ko'tarilishini kutish (3 soniya)
sleep 3

# Kursor (sichqoncha strelkasi)ni yashirish
unclutter -idle 0.5 -root &

# Chromium brauzerini to'liq ekran (Kiosk) rejimida ochish
chromium-browser \
  --noerrdialogs \
  --disable-infobars \
  --kiosk \
  --check-for-update-interval=31536000 \
  --disable-pinch \
  --overscroll-history-navigation=0 \
  http://localhost:8080

