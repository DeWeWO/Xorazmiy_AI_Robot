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

# 2. Grafik Displey va Audio muhitini sozlash (Wayland / X11 va PipeWire)
CURRENT_UID="$(id -u)"
export XDG_RUNTIME_DIR="/run/user/$CURRENT_UID"

if [ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ]; then
    export DISPLAY=":0"
fi

if [ -z "$WAYLAND_DISPLAY" ] && [ -e "$XDG_RUNTIME_DIR/wayland-0" ]; then
    export WAYLAND_DISPLAY="wayland-0"
fi

export PULSE_SERVER="unix:$XDG_RUNTIME_DIR/pulse/native"
export PYTHONUNBUFFERED=1

# 3. Raspberry Pi yoqilganda audio drayverlar (PipeWire / Bluetooth) va ekran barqarorlashishi uchun 4s kutish
echo "⏳ Tizim drayverlari va audio oqimlari barqarorlashishi kutilmoqda (4s)..." >> "$LOG_FILE"
sleep 4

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

# 6. Sichqoncha kursorini yashirish (sensor bo'lmagan ekranda xalaqit bermasligi uchun)
if command -v unclutter >/dev/null 2>&1 && [ -n "$DISPLAY" ]; then
    killall unclutter 2>/dev/null || true
    unclutter -idle 0.5 -root &
fi

# 7. Eski robot jarayonlari ishlab turgan bo'lsa tozalash
pkill -f "python3 main.py" 2>/dev/null || true
sleep 1

# 8. Asosiy orkestratorni ishga tushirish (logs/robot.log ga yoziladi)
echo "🚀 [AUTOSTART] Asosiy orkestrator (main.py) ishga tushmoqda..." >> "$LOG_FILE"
exec "$PYTHON_BIN" main.py >> "$LOG_FILE" 2>&1
