#!/bin/bash
# ==============================================================================
# XORAZMIY AI ROBOT - Asosiy Dasturni Ishga Tushirish Skripti (Raspberry Pi 5)
# ==============================================================================

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "=========================================================="
echo "🤖 XORAZMIY AI ROBOT - Tizim Ishga Tushmoqda..."
echo "=========================================================="

# Virtual muhit mavjud bo'lsa faollashtirish
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Agar ekranda GUI (X11 yoki Wayland) bo'lsa, Kioskni fonda ishga tushirish
if [ -n "$DISPLAY" ] || [ -n "$WAYLAND_DISPLAY" ]; then
    bash scripts/start_kiosk.sh &
fi

# Python asosiy boshqaruv markazini yurgizish
python3 main.py

