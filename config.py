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
GROQ_LLM_MODEL: str = os.getenv("GROQ_LLM_MODEL", "llama-3.3-70b-versatile")
GROQ_STT_MODEL: str = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo")
GROQ_VISION_MODEL: str = os.getenv("GROQ_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
GROQ_VISION_FALLBACK: str = "llama-3.2-11b-vision-preview"

# 3. Bluetooth Audio Parametrlari (ARCHITECTURE.md Section 3)
BLUETOOTH_PRE_PADDING_MS: int = 450  # 450ms sukut header (Bluetooth so'zlarni yutmasligi uchun)
AUDIO_SAMPLE_RATE: int = 16000      # 16 kHz Mono
VAD_ENERGY_THRESHOLD: float = float(os.getenv("MIC_ENERGY_THRESHOLD", "80.0"))
SPEECH_START_TIMEOUT: float = 5.0   # Odam gap boshlashini kutish (5.0s)
SILENCE_TIMEOUT: float = 1.0        # Gap tugagach 1.0s jimlik kutish
MAX_COMMAND_LENGTH: float = 8.0     # Maksimal buyruq uzunligi (8.0s)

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

# 7.1 Bo'yin Servolari Xavfsiz Burchak Chegaralari (ESP32 Calibration)
SERVO_CALIBRATION_FILE: Path = BASE_DIR / "config" / "servo_calibration.json"

DEFAULT_SERVO_LIMITS: Dict[str, Dict[str, int]] = {
    "neck_pan": {"min": 20, "max": 160, "home": 90},
    "neck_tilt": {"min": 40, "max": 140, "home": 90},
}


def load_servo_limits() -> Dict[str, Dict[str, int]]:
    """Kalibrovka faylidan burchak chegaralarini o'qish (yoki standart qiymatlar)."""
    if SERVO_CALIBRATION_FILE.exists():
        try:
            with open(SERVO_CALIBRATION_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if "neck_pan" in data and "neck_tilt" in data:
                    return data
        except Exception as e:
            logger.warning(f"Kalibrovka faylini o'qishda xatolik: {e}")
    return {
        "neck_pan": dict(DEFAULT_SERVO_LIMITS["neck_pan"]),
        "neck_tilt": dict(DEFAULT_SERVO_LIMITS["neck_tilt"]),
    }


def save_servo_limits(limits: Dict[str, Dict[str, int]]) -> bool:
    """Yangi kalibrlangan burchaklarni faylga doimiy saqlash va qotirib qo'yish."""
    try:
        SERVO_CALIBRATION_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(SERVO_CALIBRATION_FILE, "w", encoding="utf-8") as f:
            json.dump(limits, f, indent=2, ensure_ascii=False)
        logger.info(f"💾 Bo'yin servolari kalibrovkasi saqlandi: {limits}")
        return True
    except Exception as e:
        logger.error(f"Kalibrovkani saqlashda xato: {e}")
        return False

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
        "response_text": "Meni Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab o'quvchisi Alibek yasagan!",
        "audio_file": "creator.wav",
        "eye": "happy",
        "head": "nod"
    },
    "identity": {
        "keywords": ["isming", "kimsan", "o'zingni tanishtir", "noming nima"],
        "response_text": "Men Muhammad al-Xorazmiy maktabida yaratilgan aqlli robot — Xorazmiy AIman!",
        "audio_file": "identity.wav",
        "eye": "wakeup",
        "head": "nod"
    },
    "origin": {
        "keywords": ["qayerda yasalgan", "qayerliksan", "qaysi maktab", "maktabing"],
        "response_text": "Men Urganch shahridagi Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktabda yaratilganman.",
        "audio_file": "origin.wav",
        "eye": "happy",
        "head": "tilt_curious"
    }
}

# 11. Tizim Ko'rsatmasi (System Prompt)
LLM_SYSTEM_PROMPT: str = (
    "Sen Muhammad al-Xorazmiy maktabining Xorazmiy AI robotisan. "
    "Seni ushbu maktab o'quvchisi Alibek yasagan. "
    "Savolga faqat o'zbek tilida, juda qisqa (1-2 gapda, maksimal 30 so'z) va aniq javob ber. "
    "Hech qanday markdown (*, #) belgilari ishlatma."
)

