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

# 3. Sichqoncha kursori yo'qolmasligini ta'minlash
killall unclutter 2>/dev/null || true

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

# Oynani faol displey o'lchamiga moslab, Raspberry Pi taskbariga joy qoldirish.
WINDOW_SIZE=""
if [ -n "$WAYLAND_DISPLAY" ] && command -v wlr-randr >/dev/null 2>&1; then
    MODE_LINE="$(wlr-randr 2>/dev/null | awk '/current/ && /px/ {print $1; exit}')"
    SCALE="$(wlr-randr 2>/dev/null | awk '/Scale:/ {print $2; exit}')"
    if [[ "$MODE_LINE" =~ ^([0-9]+)x([0-9]+)$ ]]; then
        SCALE="${SCALE:-1}"
        read -r DISPLAY_WIDTH DISPLAY_HEIGHT < <(awk -v mode="${BASH_REMATCH[1]} ${BASH_REMATCH[2]}" -v scale="$SCALE" 'BEGIN {split(mode,m," "); printf "%d %d\n", m[1]/scale, m[2]/scale}')
        WINDOW_SIZE="--window-size=${DISPLAY_WIDTH},$((DISPLAY_HEIGHT - 36))"
    fi
fi

KIOSK_PROFILE="$HOME/.local/share/xorazmiy-ai-kiosk"
mkdir -p "$KIOSK_PROFILE"

# 6. Chromium ilovasini App rejimida ochish (Minimize qilish va Desktop ga chiqish imkoniyati bilan)
exec "$BROWSER_BIN" \
    --app="http://127.0.0.1:8080" \
    --user-data-dir="$KIOSK_PROFILE" \
    --password-store=basic \
    --disable-translate \
    ${WINDOW_SIZE:---start-maximized} \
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
    $EXTRA_FLAGS
