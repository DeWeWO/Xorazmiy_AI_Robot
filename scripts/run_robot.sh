#!/bin/bash
# ==============================================================================
# XORAZMIY AI ROBOT - Avtomatik Ishga Tushirish Skripti (Raspberry Pi)
# ==============================================================================
# Ushbu skript Raspberry Pi yoqilganda tizim, audio, kamera va ekran
# interfeysini to'liq avtomatik tarzda ishga tushiradi.
# ==============================================================================

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
cd "$DIR"

# 1. Log papkasini yaratish
mkdir -p "$DIR/logs"
LOG_FILE="$DIR/logs/robot.log"

echo "==========================================================" >> "$LOG_FILE"
echo "🤖 [AUTOSTART] $(date '+%Y-%m-%d %H:%M:%S') - Xorazmiy AI Robot ishga tushirilmoqda..." >> "$LOG_FILE"
echo "📂 Loyiha katalogi: $DIR" >> "$LOG_FILE"

# 2. Agar robot allaqachon ishlab turgan bo'lsa, ikkinchi nusxasini ochmaslik
EXISTING_PID=$(pgrep -f "python3 main.py" | head -n1)
if [ -n "$EXISTING_PID" ]; then
    echo "⚠️ [AUTOSTART] Xorazmiy AI Robot allaqachon ishlab turibdi (PID: $EXISTING_PID). Qayta ishga tushirilmaydi." >> "$LOG_FILE"
    exit 0
fi

# 3. Grafik Displey va Audio muhitini sozlash (Wayland / X11 va PipeWire)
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

# 4. Raspberry Pi yoqilganda audio drayverlar (PipeWire / Bluetooth) va ekran barqarorlashishi uchun 3s kutish
sleep 3

# 5. Virtual muhitni aniqlash
PYTHON_BIN="python3"
if [ -f "$DIR/.venv/bin/python3" ]; then
    PYTHON_BIN="$DIR/.venv/bin/python3"
elif [ -f "$DIR/venv/bin/python3" ]; then
    PYTHON_BIN="$DIR/venv/bin/python3"
fi
echo "🐍 Python interpretatori: $PYTHON_BIN" >> "$LOG_FILE"

# 6. LCD ekranning o'chib qolishini (screensaver/sleep/blanking) o'chirish
if command -v xset >/dev/null 2>&1 && [ -n "$DISPLAY" ]; then
    xset s off 2>/dev/null || true
    xset -dpms 2>/dev/null || true
    xset s noblank 2>/dev/null || true
fi

# 7. Sichqoncha kursori yo'qolmasligini ta'minlash (unclutter to'xtatiladi)
killall unclutter 2>/dev/null || true

# 8. Asosiy orkestratorni ishga tushirish (logs/robot.log ga yoziladi)
echo "🚀 [AUTOSTART] Asosiy orkestrator (main.py) ishga tushmoqda..." >> "$LOG_FILE"
exec "$PYTHON_BIN" main.py >> "$LOG_FILE" 2>&1
