import logging
import threading
import time
from typing import Callable, List, Optional

logger = logging.getLogger("WakeWord")


class WakeWordDetector:
    """Robotni kutish (IDLE) rejimidan faol rejimga o'tkazuvchi kalit so'z

    ("XORAZMIY") detektori.
    """

    def __init__(
        self,
        wake_words: Optional[List[str]] = None,
        on_wake_callback: Optional[Callable[[], None]] = None,
    ):
        self.wake_words = wake_words or [
            "xorazmiy",
            "xarazmiy",
            "harazmiy",
            "horazmiy",
        ]
        self.on_wake_callback = on_wake_callback
        self.is_running = False
        self._thread = None

    def start_listening(self):
        """Fon rejimida 'Xorazmiy' so'zini kutishni boshlaydi."""
        self.is_running = True
        logger.info(
            f"Uyg'otish kalit so'zi detektori faollashdi. Kutilmoqda: {self.wake_words}"
        )

    def trigger_wake(self):
        """Dasturiy ravishda yoki mikrofon orqali uyg'otishni chaqirish."""
        logger.info("[WAKE] 'XORAZMIY' kalit so'zi aniqlandi!")
        if self.on_wake_callback:
            self.on_wake_callback()

    def stop_listening(self):
        self.is_running = False

