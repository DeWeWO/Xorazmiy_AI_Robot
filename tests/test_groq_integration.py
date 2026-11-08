import os
import sys
import time

# Loyiha ildizini qo'shish
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.config import settings
from vision.camera_tracker import CameraTracker
from voice.dialog_router import DialogRouter
from voice.stt import SpeechToText
from voice.tts import TTSManager


def test_groq_settings():
    print("\n" + "=" * 55)
    print("1. [TEST] Sozlamalar va .env yuklanishi...")
    print("=" * 55)
    print(f" -> TTS Ovozi (Qat'iy Erkak): {settings.TTS_VOICE}")
    assert settings.TTS_VOICE == "uz-UZ-SardorNeural", "Ovoz Sardor bo'lishi shart!"
    print(f" -> Groq LLM Modeli: {settings.GROQ_LLM_MODEL}")
    print(f" -> Groq STT Modeli: {settings.GROQ_STT_MODEL}")
    print(f" -> Groq Vision Modeli: {settings.GROQ_VISION_MODEL}")
    print(
        f" -> GROQ_API_KEY kiritilganmi?: {'HA (Mavjud)' if settings.GROQ_API_KEY else 'YO Q (Kiritilmagan - Zaxira rejim faol)'}"
    )
    print("✅ Sozlamalar muvaffaqiyatli yuklandi.")


def test_dialog_router_groq():
    print("\n" + "=" * 55)
    print("2. [TEST] Dialog Router va Agent Miyasi...")
    print("=" * 55)
    router = DialogRouter()

    # 1. Taqdimot savoli (Lokal tezkor yo'l)
    q1 = "Seni kim yasagan?"
    res1 = router.route(q1)
    print(f" -> Savol: '{q1}'")
    print(f" -> Kategoriya: {res1['category']}")
    print(f" -> Javob: '{res1['response_text']}'")
    print(f" -> Bosh harakati: {res1['head']}, Ko'z: {res1['eye']}")
    assert "Alibek" in res1["response_text"]

    # 2. Umumiy savol (Groq Llama 3.3 yoki zaxira)
    q2 = "Al-Xorazmiy haqida 1 gap ayt"
    res2 = router.route(q2)
    print(f"\n -> Savol: '{q2}'")
    print(f" -> Kategoriya: {res2['category']}")
    print(f" -> Javob: '{res2['response_text']}'")
    print(f" -> Bosh harakati: {res2.get('head', res2.get('gesture'))}, Ko'z: {res2['eye']}")
    print("✅ Dialog Router testi muvaffaqiyatli o'tdi.")


def test_tts_clean_speech():
    print("\n" + "=" * 55)
    print("3. [TEST] TTS - Toza Inson Nutqi (Kod, JSON, XML to'liq tozalanadi)...")
    print("=" * 55)
    tts = TTSManager()
    assert tts.voice == "uz-UZ-SardorNeural"

    # 1. XML teglarini tozalash
    dirty_xml = "<speak version='1.0'><voice name='Sardor'>Assalomu alaykum!</voice></speak>"
    clean1 = tts.clean_for_speech(dirty_xml)
    print(f" -> XML tozalash: «{clean1}»")
    assert "<" not in clean1 and ">" not in clean1
    assert "Assalomu alaykum!" in clean1

    # 2. JSON qolib ketgan holatni tozalash
    dirty_json = '{"response_text": "Men Xorazmiy AI robotiman!", "gesture": "explain"}'
    clean2 = tts.clean_for_speech(dirty_json)
    print(f" -> JSON tozalash: «{clean2}»")
    assert "response_text" not in clean2
    assert "Men Xorazmiy AI robotiman!" in clean2

    # 3. Markdown va belgilarni tozalash
    dirty_md = "### **Al-Xorazmiy** (783-850) - buyuk olim!"
    clean3 = tts.clean_for_speech(dirty_md)
    print(f" -> Markdown tozalash: «{clean3}»")
    assert "#" not in clean3 and "*" not in clean3

    print(" -> Ovoz generatsiyasi tekshirilmoqda...")
    tts.speak("Assalomu alaykum!", wait_complete=False)
    print("✅ TTS Toza Nutq filtrlash testi 100% muvaffaqiyatli yakunlandi.")


def test_groq_vision():
    print("\n" + "=" * 55)
    print("4. [TEST] Groq Vision va Kamera moduli...")
    print("=" * 55)
    cam = CameraTracker()
    print(
        f" -> Groq mijoz holati: {'Ulangan' if cam.groq_client else 'Zaxira (Offline)'}"
    )
    res = cam.analyze_scene_with_groq_vision("Oldingda nima ko'ryapsan?")
    print(f" -> Natija: {res['description_uz']}")
    print(f" -> Aniqlangan obyektlar: {res['detected_objects']}")
    print("✅ Groq Vision moduli tekshirildi.")


if __name__ == "__main__":
    test_groq_settings()
    test_dialog_router_groq()
    test_tts_clean_speech()
    test_groq_vision()
    print("\n" + "=" * 55)
    print("🎉 GROQ VA OVOZ TIZIMI INTEGRATSIYASI 100% TAYYOR!")
    print("=" * 55)

