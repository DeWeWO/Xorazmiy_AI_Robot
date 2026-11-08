import io
import os
import sys
import time

# Loyiha ildizini qo'shish
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.config import settings
from voice.dialog_router import DialogRouter
from voice.stt import SpeechToText
from voice.tts import TTSManager


def main():
    print("\n" + "=" * 65)
    print("🎙️  XORAZMIY AI ROBOT - BLUETOOTH MIKROFON VA JONLI SUHBAT TESTI")
    print("=" * 65)

    stt = SpeechToText()
    router = DialogRouter()
    tts = TTSManager()

    print(f" -> Tanlangan Mikrofon: [{stt.device_index}] {stt.device_name}")
    print(f" -> Chastota: {stt.sample_rate} Hz (Bluetooth uchun moslashtirilgan)")
    print(f" -> Ovoz energiyasi ostonasi: {stt.energy_threshold}")
    print(f" -> STT Modeli: {stt.model}")
    print(f" -> TTS Ovozi: {tts.voice} (Sardor - Toza inson nutqi)")
    print(f" -> TTS Chiqish: [{tts.device_index}] {tts.device_name} (44.1 kHz Hi-Fi)")
    print("=" * 65)

    print("\n1. Mikrofonga savol yoki buyruq ayting...")
    print("   (Masalan: 'Assalomu alaykum', 'Seni kim yasagan?', 'Al-Xorazmiy kim?')\n")

    text = stt.record_and_transcribe()

    print("\n" + "-" * 65)
    if text:
        print(f"✅ MUVAFFAQIYATLI ESHITILDI!")
        print(f"📝 Sizning gapingiz: «{text}»")
        print("🤖 Javob shakllantirilmoqda...")

        # Dialog Router / Groq orqali javob olish
        t0 = time.time()
        decision = router.route(text)
        elapsed = round((time.time() - t0) * 1000)

        javob = decision["response_text"]
        print(f"\n[XORAZMIY] ({decision['category']}, {elapsed}ms):")
        print(f" 💬 Matn: «{javob}»")
        print(f" 👁️  Ko'z: {decision['eye']}, 🤖 Bosh harakati: {decision.get('head', 'nod')}")
        print(f" 🗣️  Quloqchinda javob berilmoqda...")

        tts.speak(javob, wait_complete=True)
    else:
        print("❌ Hech qanday ovoz eshitilmadi!")
        print(
            "Maslahat: Bluetooth quloqchingiz Windows'da sukut rejimida (Muted) emasligini tekshiring."
        )
    print("-" * 65 + "\n")


if __name__ == "__main__":
    main()
