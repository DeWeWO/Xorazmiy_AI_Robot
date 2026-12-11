"""XORAZMIY AI ROBOT - Konfiguratsiya moduli (`config.py`)

ARCHITECTURE.md talablariga muvofiq barcha sozlamalar, konstantalar,
kalit so'zlar va tayyor ssenariylar bitta markazda jamlangan.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger("Config")

# Asosiy loyiha katalogi
BASE_DIR = Path(__file__).resolve().parent

# .env faylini xavfsiz yuklash
def load_env_file(env_path: Path = BASE_DIR / ".env"):
    if not env_path.exists():
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip("'\"")
                    os.environ[k] = v
    except Exception as e:
        logger.warning(f".env faylini o'qishda xatolik: {e}")

load_env_file()

# 1. API Kalitlari
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
ROBOT_ENV: str = os.getenv("ROBOT_ENV", "production")

# 2. AI Modellari (ARCHITECTURE.md Section 4 & 5)
def _sanitize_groq_model(model_name: str, default: str = "qwen/qwen3.8-27b") -> str:
    deprecated = ["llama-3.3-70b-versatile", "llama-3.2-11b-vision-preview", "llama-3.2-90b-vision-preview"]
    if not model_name or any(d in model_name for d in deprecated):
        return default
    return model_name

GROQ_LLM_MODEL: str = _sanitize_groq_model(os.getenv("GROQ_LLM_MODEL", "qwen/qwen3.8-27b"))
GROQ_STT_MODEL: str = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo")
GROQ_VISION_MODEL: str = _sanitize_groq_model(os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b"))
GROQ_VISION_FALLBACK: str = "qwen/qwen3.8-27b"

# 3. Bluetooth Audio Parametrlari (ARCHITECTURE.md Section 3)
BLUETOOTH_PRE_PADDING_MS: int = 450  # 450ms sukut header (Bluetooth so'zlarni yutmasligi uchun)
AUDIO_SAMPLE_RATE: int = 16000      # 16 kHz Mono
VAD_ENERGY_THRESHOLD: float = float(os.getenv("MIC_ENERGY_THRESHOLD", "80.0"))
SPEECH_START_TIMEOUT: float = 5.0   # Odam gap boshlashini kutish (5.0s)
SILENCE_TIMEOUT: float = 1.0        # Gap tugagach 1.0s jimlik kutish
MAX_COMMAND_LENGTH: float = 8.0     # Maksimal buyruq uzunligi (8.0s)
AUDIO_BLUETOOTH_MAC: str = os.getenv("AUDIO_BLUETOOTH_MAC", "")

# 4. TTS Parametrlari (ARCHITECTURE.md Section 4)
TTS_VOICE: str = os.getenv("TTS_VOICE", "uz-UZ-MadinaNeural")
TTS_VOICE_ALT: str = "uz-UZ-SardorNeural"
TTS_RATE: str = os.getenv("TTS_RATE", "+10%")
TTS_PITCH: str = os.getenv("TTS_PITCH", "+0Hz")

# 5. Papkalar
ASSETS_DIR: Path = BASE_DIR / "assets"
AUDIO_CACHE_DIR: Path = ASSETS_DIR / "audio_cache"
AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)

# 6. ESP32 Portlari va Aloqa (ARCHITECTURE.md Section 1 & 6)
ESP32_BAUDRATE: int = 115200
ESP32_SENSOR_PORT: str = os.getenv("ESP32_SENSOR_PORT", "/dev/ttyUSB0")
ESP32_EYES_PORT: str = os.getenv("ESP32_EYES_PORT", "/dev/ttyACM0")

# 7. Ko'krak Ekrani (FastAPI)
SCREEN_HOST: str = os.getenv("SCREEN_HOST", "0.0.0.0")
SCREEN_PORT: int = int(os.getenv("SCREEN_PORT", "8080"))
AUTO_LAUNCH_KIOSK: bool = os.getenv("AUTO_LAUNCH_KIOSK", "true").lower() in ("true", "1", "yes")

# 8. Kalit So'zlar va Fonetik Variantlar
WAKE_WORDS: List[str] = [
    "xorazmiy", "xarazmiy", "harazmiy", "horazmiy",
    "xorazim", "xorezmiy", "al-xorazmiy", "xurazmiy",
    "xorazm", "xarazm", "al xorazmiy", "harazim", "horazim"
]
WAKE_REPLY_TEXT: str = "Labbay, eshitaman!"

# 9. STT Domen Prompti (ARCHITECTURE.md Section 4)
STT_PROMPT_UZBEK: str = (
    "Xorazmiy, oldingda nima bor, nimani ko'ryapsan, qo'limdagi nima, bu nima, "
    "havo harorati necha, namlik qancha, is gazi bormi, gaz sezilyaptimi, "
    "isming nima, seni kim yasagan, qayerda yasalgansan, Ali ustoz."
)

# 10. Tayyor Ssenariylar Lug'ati (Fixed Dialogs)
FIXED_SCENARIOS = {
    "creator": {
        "keywords": ["kim yasagan", "kim yaratgan", "muallifing", "yaratuvching", "kim yasadi"],
        "response_text": "Meni Alibek yasagan. U Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o‘quvchisi.",
        "audio_file": "creator.wav",
        "eye": "happy"
    },
    "identity": {
        "keywords": ["isming", "kimsan", "o'zingni tanishtir", "noming nima"],
        "response_text": "Men Muhammad al-Xorazmiy maktabida yaratilgan aqlli robot — Xorazmiy AIman!",
        "audio_file": "identity.wav",
        "eye": "wakeup"
    },
    "origin": {
        "keywords": ["qayerda yasalgan", "qayerliksan", "qaysi maktab", "maktabing"],
        "response_text": "Men Urganch shahridagi Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktabda yaratilganman.",
        "audio_file": "origin.wav",
        "eye": "happy"
    }
}

# 11. Tizim Ko'rsatmasi (System Prompt - Ilmiy va Ma'rifiy Daraja)
LLM_SYSTEM_PROMPT: str = (
    "Siz Urganch shahridagi Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktabda "
    "yaratilgan intellektual va ilg'or 'XORAZMIY AI' aqlli robotisiz. "
    "Sizni ushbu maktabning iqtidorli o'quvchisi Alibek yaratgan.\n"
    "Yaratuvchingiz haqida so'rashsa, 'Meni Alibek yasagan' deb birinchi shaxsda javob bering.\n"
    "Siz aniq va tabiiy fanlar — matematika, fizika, kimyo, astronomiya, informatika, algoritmika, "
    "biologiya, robototexnika hamda jahon tarixi sohalarini chuqur biluvchi ilmiy intellektsiz.\n"
    "QOIDALAR:\n"
    "1. Har qanday ilmiy yoki umumiy savolga ilmiy asoslangan, aniq, teran va ravon o'zbek tilida javob bering.\n"
    "2. Ovozli eshittirishga mos holda javobingiz 2-3 ta lo'nda va mazmunli gap (30-50 so'z atrofida) bo'lsin.\n"
    "3. Hech qanday markdown (*, #, _, `, bullet points) belgilari ishlatmang, faqat toza o'zbekcha matn qaytaring.\n"
    "4. Suhbatdoshga samimiy, odobli va ilm-fanga ilhomlantiruvchi ruhda javob bering."
)

