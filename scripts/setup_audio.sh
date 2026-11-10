#!/bin/bash
# ==============================================================================
# 🎙️ XORAZMIY AI ROBOT - Audio va Bluetooth Ovoz Sozlamalari (Raspberry Pi 5)
# ==============================================================================

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
cd "$DIR"

# Virtual muhitni yuklash
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
elif [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

echo "=================================================================="
echo "🔊 XORAZMIY AI ROBOT - AUDIO VA KARNAY/MIKROFON DIAGNOSTIKASI"
echo "=================================================================="

# 1. PulseAudio / PipeWire holati
if command -v pactl >/dev/null 2>&1; then
    echo -e "\n📋 [1/4] PULSEAUDIO / PIPEWIRE QURILMALARI:"
    echo "--- Chiquvchi audio (Karnaylar / Sinks) ---"
    pactl list short sinks || aplay -l
    echo ""
    echo "--- Kiruvchi audio (Mikrofonlar / Sources) ---"
    pactl list short sources || arecord -l

    echo -e "\n🔧 [2/4] OVOZ BALANDLIGINI OPTIMALLASHTIRISH (100%):"
    pactl set-sink-mute @DEFAULT_SINK@ 0 2>/dev/null || true
    pactl set-sink-volume @DEFAULT_SINK@ 100% 2>/dev/null || true
    pactl set-source-mute @DEFAULT_SOURCE@ 0 2>/dev/null || true
    pactl set-source-volume @DEFAULT_SOURCE@ 100% 2>/dev/null || true
    echo " -> Asosiy karnay va mikrofon ovozi 100% ga ko'tarildi va ovozsiz (mute) rejimdan chiqarildi."
else
    echo "⚠️ pactl buyrug'i topilmadi. ALSA qurilmalari tekshiriladi:"
    aplay -l
    arecord -l
fi

# 2. Python orqali audio qurilmalar ro'yxatini chiqarish
echo -e "\n🔍 [3/4] PYTHON VA PYGAME/PORTAUDIO QURILMALARI:"
python3 -c "
import sounddevice if False else None
try:
    import pygame._sdl2.audio as sdl_audio
    import pygame
    pygame.mixer.init()
    print('  -> SDL2 Chiquvchi qurilmalar:', sdl_audio.get_audio_device_names(False))
    print('  -> SDL2 Kiruvchi qurilmalar:', sdl_audio.get_audio_device_names(True))
except Exception as e:
    print('  -> SDL2 tekshiruvida xatolik:', e)
" 2>/dev/null || true

# 3. Karnayni test qilish (O'zbekcha salomlashish ovozi ijrosi)
echo -e "\n🗣️ [4/4] KARNAYNI TEST QILISH (Sinov ovozi yangramoqda)..."
python3 -c "
import asyncio
from voice.tts import TTSManager

async def test_sound():
    tts = TTSManager()
    await tts.speak_async('Assalomu alaykum! Xorazmiy robot karnayi muvaffaqiyatli ishlamoqda.')

asyncio.run(test_sound())
" || echo "⚠️ Test ovozini chiqarishda xatolik yuz berdi. Bluetooth yoki karnay ulanishini tekshiring."

echo -e "\n=================================================================="
echo "✅ AUDIO DIAGNOSTIKASI YAKUNLANDI!"
echo "=================================================================="

