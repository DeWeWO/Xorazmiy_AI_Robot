#!/bin/bash
# ==============================================================================
# XORAZMIY AI ROBOT - Avtomatik Ishga Tushirish Skripti (Raspberry Pi)
# ==============================================================================
# Ushbu skript Raspberry Pi yoqilganda tizim, audio, kamera va ekran
# interfeysini to'liq avtomatik tarzda ishga tushiradi.
# ==============================================================================

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
cd "$DIR"

# Load runtime settings for both systemd and direct/manual launches. In
# particular, this makes any configured native audio library path available
# before Python imports sounddevice/PortAudio.
if [ -f "$DIR/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    . "$DIR/.env"
    set +a
fi

# 1. Log papkasini yaratish
mkdir -p "$DIR/logs"
LOG_FILE="$DIR/logs/robot.log"

echo "==========================================================" >> "$LOG_FILE"
echo "🤖 [AUTOSTART] $(date '+%Y-%m-%d %H:%M:%S') - Xorazmiy AI Robot ishga tushirilmoqda..." >> "$LOG_FILE"
echo "📂 Loyiha katalogi: $DIR" >> "$LOG_FILE"

# 2. Grafik Displey va Audio muhitini sozlash (Wayland / X11 va PipeWire)
CURRENT_UID="$(id -u)"
export XDG_RUNTIME_DIR="/run/user/$CURRENT_UID"
export PULSE_SERVER="unix:$XDG_RUNTIME_DIR/pulse/native"
export PYTHONUNBUFFERED=1

# Desktop / Wayland / X11 paydo bo'lishini kutish (maksimal 15 soniya)
echo "⏳ Grafik muhit (Wayland / X11) va drayverlar kutilmoqda..." >> "$LOG_FILE"
for i in {1..15}; do
    if [ -e "$XDG_RUNTIME_DIR/wayland-0" ]; then
        export WAYLAND_DISPLAY="wayland-0"
        echo "✅ Wayland aniqlandi: wayland-0" >> "$LOG_FILE"
        break
    elif [ -e "$XDG_RUNTIME_DIR/wayland-1" ]; then
        export WAYLAND_DISPLAY="wayland-1"
        echo "✅ Wayland aniqlandi: wayland-1" >> "$LOG_FILE"
        break
    elif [ -n "$DISPLAY" ]; then
        echo "✅ X11 Display aniqlandi: $DISPLAY" >> "$LOG_FILE"
        break
    fi
    sleep 1
done

# Agar Wayland bo'lsa, DISPLAY ni bekor qilish (Chromium Wayland Ozone bilan to'g'ri ochilishi uchun)
if [ -n "$WAYLAND_DISPLAY" ]; then
    unset DISPLAY
elif [ -z "$DISPLAY" ]; then
    export DISPLAY=":0"
fi

# 3. PipeWire Pulse socket va grafik sessiya tayyor bo'lishini kutish.
for i in {1..30}; do
    if [ -S "$XDG_RUNTIME_DIR/pulse/native" ]; then
        break
    fi
    sleep 1
done

# 4. Virtual muhitni aniqlash
PYTHON_BIN="python3"
if [ -f "$DIR/.venv/bin/python3" ]; then
    PYTHON_BIN="$DIR/.venv/bin/python3"
elif [ -f "$DIR/venv/bin/python3" ]; then
    PYTHON_BIN="$DIR/venv/bin/python3"
fi
echo "🐍 Python interpretatori: $PYTHON_BIN" >> "$LOG_FILE"

# 5. LCD ekranning o'chib qolishini (screensaver/sleep/blanking) o'chirish
if command -v xset >/dev/null 2>&1 && [ -n "$DISPLAY" ]; then
    xset s off 2>/dev/null || true
    xset -dpms 2>/dev/null || true
    xset s noblank 2>/dev/null || true
fi

# 6. Sichqoncha kursori yo'qolmasligini ta'minlash (unclutter to'xtatiladi)
killall unclutter 2>/dev/null || true

# 7. Asosiy orkestratorni ishga tushirish (logs/robot.log ga yoziladi)
echo "🚀 [AUTOSTART] Asosiy orkestrator (main.py) ishga tushmoqda..." >> "$LOG_FILE"
exec "$PYTHON_BIN" main.py >> "$LOG_FILE" 2>&1
