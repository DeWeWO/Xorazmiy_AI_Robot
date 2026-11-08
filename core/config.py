import json
import logging
import os
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger("Config")

# Loyiha asosiy katalogi
BASE_DIR = Path(__file__).resolve().parent.parent


def load_env_file(env_path: Path = BASE_DIR / ".env"):
    """Tashqi python-dotenv kutubxonasiga bog'lanmasdan ham .env faylini xavfsiz

    va to'liq yuklovchi yengil funksiya.
    """
    if not env_path.exists():
        return

    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("'\"")
                    # Agar allaqachon muhitda bo'lmasa yoki yangilash kerak bo'lsa
                    os.environ[key] = val
        logger.debug(f".env fayli muvaffaqiyatli yuklandi: {env_path}")
    except Exception as e:
        logger.warning(f".env faylini o'qishda xatolik: {e}")


# Dastur boshlanishidayoq .env ni yuklash
load_env_file()


class Settings:
    """Robotning barcha sozlamalarini bitta joyda jamlagan markaziy sozlamalar

    klassi.
    """

    def __init__(self, json_path: Path = BASE_DIR / "config" / "robot_config.json"):
        self.raw_config: Dict[str, Any] = {}
        if json_path.exists():
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    self.raw_config = json.load(f)
            except Exception as e:
                logger.error(
                    f"robot_config.json ni o'qishda xatolik: {e}. Standart sozlamalar olinadi."
                )

        # 1. API Kalitlari (.env dan)
        self.GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
        self.ROBOT_ENV: str = os.getenv("ROBOT_ENV", "development")

        # 2. Groq AI Modellari
        self.GROQ_LLM_MODEL: str = os.getenv(
            "GROQ_LLM_MODEL", "llama-3.3-70b-versatile"
        )
        self.GROQ_STT_MODEL: str = os.getenv(
            "GROQ_STT_MODEL", "whisper-large-v3-turbo"
        )
        self.GROQ_VISION_MODEL: str = os.getenv(
            "GROQ_VISION_MODEL", "llama-3.2-11b-vision-preview"
        )

        # 3. Ovoz Tizimi (Erkak kishi / O'g'il bola ovozi)
        self.TTS_VOICE: str = os.getenv("TTS_VOICE", "uz-UZ-SardorNeural")
        self.TTS_RATE: str = os.getenv("TTS_RATE", "+0%")
        self.TTS_PITCH: str = os.getenv("TTS_PITCH", "+0Hz")
        self.STT_LANGUAGE: str = os.getenv("STT_LANGUAGE", "uz")
        self.LISTEN_TIMEOUT_SECONDS: float = float(
            os.getenv("LISTEN_TIMEOUT_SECONDS", "6.0")
        )
        self.SILENCE_THRESHOLD_SECONDS: float = float(
            os.getenv("SILENCE_THRESHOLD_SECONDS", "1.5")
        )

        # 4. Bluetooth va Audio Qurilmalar (Windows va RPi uchun)
        self.AUDIO_INPUT_DEVICE: str = os.getenv("AUDIO_INPUT_DEVICE", "")
        self.AUDIO_OUTPUT_DEVICE: str = os.getenv("AUDIO_OUTPUT_DEVICE", "")
        self.MIC_SAMPLE_RATE: int = int(os.getenv("MIC_SAMPLE_RATE", "16000"))
        self.MIC_ENERGY_THRESHOLD: float = float(
            os.getenv("MIC_ENERGY_THRESHOLD", "250.0")
        )

        # 5. Apparat va Tarmoq sozlamalari
        self.SCREEN_HOST: str = os.getenv("SCREEN_HOST", "0.0.0.0")
        self.SCREEN_PORT: int = int(os.getenv("SCREEN_PORT", "8080"))

        # 5. Robot identifikatsiyasi
        identity = self.raw_config.get("robot_identity", {})
        self.ROBOT_NAME: str = identity.get("name", "XORAZMIY AI ROBOT")
        self.CREATOR: str = identity.get("creator", "Alibek (maktab o'quvchisi)")
        self.INSTITUTION: str = identity.get(
            "institution",
            "Muhammad al-Xorazmiy nomidagi ixtisoslashtirilgan maktab",
        )
        self.WAKE_WORDS: list = identity.get(
            "wake_words", ["xorazmiy", "xarazmiy", "harazmiy", "horazmiy"]
        )
        self.WAKE_REPLY: str = identity.get("wake_reply", "Labbay, eshitaman!")


# Global sozlamalar obyekti
settings = Settings()

