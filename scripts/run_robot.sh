#!/bin/bash
# ==============================================================================
# XORAZMIY AI ROBOT - Asosiy Dasturni Qo'lda Ishga Tushirish Skripti (Raspberry Pi 5)
# ==============================================================================

set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "=========================================================="
echo "🤖 XORAZMIY AI ROBOT - Tizim Qo'lda Ishga Tushirilmoqda..."
echo "=========================================================="

# 1. Virtual muhitni tekshirish va faollashtirish
PYTHON_BIN="python3"
if [ -f ".venv/bin/python3" ]; then
    source .venv/bin/activate
    PYTHON_BIN=".venv/bin/python3"
elif [ -f "venv/bin/python3" ]; then
    source venv/bin/activate
    PYTHON_BIN="venv/bin/python3"
fi

# 2. .env konfiguratsiya faylini tekshirish
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo "⚠️ .env fayli topilmadi. .env.example dan nusxa olinmoqda..."
        cp .env.example .env
        echo "❗ Iltimos, .env faylini tahrirlab GROQ_API_KEY kalitini kiriting!"
    fi
fi

# 3. Agar grafik ekran (X11 yoki Wayland) mavjud bo'lsa, Kioskni fonda ochish
if [ -n "$DISPLAY" ] || [ -n "$WAYLAND_DISPLAY" ]; then
    echo "🖥️  Grafik displey aniqlandi. Ko'krak ekrani Kiosk rejimida ochilmoqda..."
    bash scripts/start_kiosk.sh &
fi

# 4. Asosiy orkestratorni ishga tushirish
echo "🚀 Python asosiy tizimi yurgizilmoqda..."
exec "$PYTHON_BIN" main.py
