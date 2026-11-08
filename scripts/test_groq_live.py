import os
import sys
import time

# Loyiha ildizini qo'shish
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.config import settings
from voice.dialog_router import DialogRouter
from voice.tts import TTSManager


def main():
    print("\n" + "=" * 65)
    print("🤖 XORAZMIY AI ROBOT — JONLI GROQ TEST VA MULOQOT")
    print("=" * 65)
    print(f" -> Groq Kaliti: {'✅ ULANDI' if settings.GROQ_API_KEY else '❌ YO Q'}")
    print(f" -> Tanlangan Model: {settings.GROQ_LLM_MODEL}")
    print(f" -> Ovoz: {settings.TTS_VOICE} (Erkak/o'g'il bola ovozi, SSML buferli)")
    print("=" * 65)
    print("Istalgan savolingizni o'zbek tilida yozing (Chiqish uchun 'exit'):\n")

    router = DialogRouter()
    tts = TTSManager()

    while True:
        try:
            savol = input("\n[SIZ] > ").strip()
            if not savol:
                continue

            if savol.lower() in ["exit", "chiqish", "quit", "q"]:
                print("\nRobot: Salomat bo'ling, yana ko'rishguncha!")
                break

            t0 = time.time()
            decision = router.route(savol)
            elapsed = round((time.time() - t0) * 1000)

            print(f"\n[XORAZMIY] ({decision['category']}, {elapsed}ms):")
            print(f" 💬 Matn: «{decision['response_text']}»")
            print(f" 👁️  Ko'z: {decision['eye']}")
            print(f" 🦾 Harakat: {decision['gesture']}")
            print(f" 🗣️  Ovoz ijro etilmoqda...")

            # Sardor ovozida karnaydan o'qib berish
            tts.speak(decision["response_text"], wait_complete=True)

        except (KeyboardInterrupt, EOFError):
            print("\nTest to'xtatildi.")
            break
        except Exception as e:
            print(f"Xatolik yuz berdi: {e}")


if __name__ == "__main__":
    main()

