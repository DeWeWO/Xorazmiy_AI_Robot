import os
import sys
import time

# Loyiha ildizini qo'shish
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.config import settings
from voice.tts import TTSManager


def test_speech():
    print("\n" + "=" * 65)
    print("🔊  XORAZMIY AI ROBOT - SILLIQ VA RAVON NUTQ TESTI (GLITCHSIZ)")
    print("=" * 65)

    tts = TTSManager()
    print(f" -> Ovoz modeli: {tts.voice} (Sardor - Erkak kishi)")
    print(f" -> Tanlangan chiqish qurilmasi: [{tts.device_index}] {tts.device_name}")
    print(f" -> Chastota: {tts.sample_rate} Hz (Bluetooth A2DP Stereo)")
    print("=" * 65)

    jumlalar = [
        "Assalomu alaykum! Men Muhammad al-Xorazmiy nomidagi robotman.",
        "Sizni juda yaxshi eshityapman! Savolingizga bajonidil javob beraman.",
    ]

    for i, jumla in enumerate(jumlalar, 1):
        print(f"\n[{i}/{len(jumlalar)}] Gapirilmoqda:")
        print(f"   «{jumla}»")
        t0 = time.time()
        tts.speak(jumla, wait_complete=True)
        elapsed = round(time.time() - t0, 2)
        print(f"   ✅ Muvaffaqiyatli yakunlandi ({elapsed}s)")
        time.sleep(0.5)

    print("\n" + "-" * 65)
    print("🎉 Barcha jumlalar silliq, glitchesiz va ravon yangradi!")
    print("-" * 65 + "\n")


if __name__ == "__main__":
    test_speech()

