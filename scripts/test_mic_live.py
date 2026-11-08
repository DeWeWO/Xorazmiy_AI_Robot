import io
import os
import sys
import time
import wave
import numpy as np
import sounddevice as sd

# Loyiha ildizini qo'shish
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.config import settings
from voice.stt import SpeechToText
from voice.tts import TTSManager


def main():
    print("\n" + "=" * 65)
    print("🎙️  XORAZMIY AI ROBOT - BLUETOOTH MIKROFON VA OVOZ TESTI")
    print("=" * 65)

    stt = SpeechToText()
    tts = TTSManager()

    print(f" -> Tanlangan Mikrofon: [{stt.device_index}] {stt.device_name}")
    print(f" -> Chastota: {stt.sample_rate} Hz (Bluetooth uchun moslashtirilgan)")
    print(f" -> Ovoz energiyasi ostonasi: {stt.energy_threshold}")
    print(f" -> STT Modeli: {stt.model}")
    print("=" * 65)

    print("\n1. Mikrofonga nimadir deb gapiring (5 soniya eshitiladi)...")
    print("   (Masalan: 'Assalomu alaykum Xorazmiy')")

    text = stt.record_and_transcribe()

    print("\n" + "-" * 65)
    if text:
        print(f"✅ MUVAFFAQIShIYATLI ESHITILDI!")
        print(f"📝 Eshitilgan gap: «{text}»")
        javob = f"Sizni juda yaxshi eshityapman! Siz: {text}, dedingiz."
        print(f"🗣️  Quloqchinda javob berilmoqda: «{javob}»")
        tts.speak(javob, wait_complete=True)
    else:
        print("❌ Hech qanday ovoz eshitilmadi!")
        print(
            "Maslahat: Bluetooth quloqchingiz Windows'da sukut rejimida (Muted) emasligini"
        )
        print("yoki Mikrofon ruxsatlari yoqilganini tekshiring.")
        print("Barcha mavjud qurilmalarni ko'rish uchun:")
        print("  .venv\\Scripts\\python.exe scripts/list_audio_devices.py")
    print("-" * 65 + "\n")


if __name__ == "__main__":
    main()
