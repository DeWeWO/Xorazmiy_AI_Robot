#!/bin/bash
# ==============================================================================
# XORAZMIY AI ROBOT - Ko'krak Ekrani Kiosk Rejimi Ishga Tushiruvchisi
# Raspberry Pi 5 (Debian Bookworm - Wayland va X11 moslashuvchan)
# ==============================================================================

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "[KIOSK] Ko'krak ekrani interfeysi tayyorlanmoqda..."

# 1. Asosiy Web Server (FastAPI) to'liq yuklanguncha kutish (maksimal 40 soniya)
SERVER_URL="http://127.0.0.1:8080/health"
MAX_RETRIES=40
COUNTER=0

echo "[KIOSK] Server ($SERVER_URL) ko'tarilishi kutilmoqda..."
until curl -s -f "$SERVER_URL" >/dev/null 2>&1; do
    sleep 1
    COUNTER=$((COUNTER + 1))
    if [ $COUNTER -ge $MAX_RETRIES ]; then
        echo "[KIOSK] OGOHLANTIRISH: Server kutilgan vaqtda javob bermadi, baribir brauzer ochilmoqda."
        break
    fi
done

echo "[KIOSK] Server tayyor! Brauzer Kiosk rejimida ishga tushirilmoqda..."

# 2. X11 muhiti mavjud bo'lsa ekran o'chishi (blanking/screensaver)ni o'chirish
if command -v xset >/dev/null 2>&1 && [ -n "$DISPLAY" ]; then
    xset s off 2>/dev/null || true
    xset -dpms 2>/dev/null || true
    xset s noblank 2>/dev/null || true
fi

# 3. Sichqoncha kursorini yashirish (X11)
if command -v unclutter >/dev/null 2>&1 && [ -n "$DISPLAY" ]; then
    killall unclutter 2>/dev/null || true
    unclutter -idle 0.5 -root &
fi

# 4. Brauzer dasturini aniqlash (chromium-browser yoki chromium)
BROWSER_BIN=""
if command -v chromium-browser >/dev/null 2>&1; then
    BROWSER_BIN="chromium-browser"
elif command -v chromium >/dev/null 2>&1; then
    BROWSER_BIN="chromium"
else
    echo "[KIOSK] XATOLIK: Chromium brauzeri topilmadi! 'sudo apt install chromium-browser' qiling."
    exit 1
fi

# 5. Wayland / X11 parametrlarini sozlash
EXTRA_FLAGS=""
if [ -n "$WAYLAND_DISPLAY" ]; then
    EXTRA_FLAGS="--enable-features=UseOzonePlatform --ozone-platform=wayland"
fi

# 6. Chromium Kiosk rejimida ishga tushirish
exec "$BROWSER_BIN" \
    --kiosk \
    --noerrdialogs \
    --disable-infobars \
    --no-first-run \
    --simulate-outdated-no-au='Tue, 31 Dec 2099 23:59:59 GMT' \
    --disable-session-crashed-bubble \
    --disable-features=Translate \
    --fast \
    --fast-start \
    --disable-pinch \
    --overscroll-history-navigation=0 \
    --check-for-update-interval=31536000 \
    --window-position=0,0 \
    $EXTRA_FLAGS \
    "http://127.0.0.1:8080"
