import json
import logging
import threading
import time
from typing import Optional

try:
    import serial
except ImportError:
    serial = None

logger = logging.getLogger("EyesController")


class EyesController:
    """ESP32-S3 DualEye N16R8 (1.28" Round GC9A01 LCD) ko'z platasi bilan aloqa qiluvchi kontroller.

    Agar apparat ulanmagan bo'lsa, xatolik chiqarmaydi, mock/simulyatsiya
    rejimida ishlaydi.
    """

    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 115200):
        self.port = port
        self.baudrate = baudrate
        self.serial_conn: Optional[serial.Serial] = None
        self.current_state = "idle"
        self._lock = threading.Lock()
        self._connect()

    def _connect(self):
        if serial is None:
            logger.warning(
                "pyserial o'rnatilmagan. Ko'zlar mock rejimda ishlaydi."
            )
            return

        try:
            self.serial_conn = serial.Serial(
                self.port, self.baudrate, timeout=1.0
            )
            logger.info(
                f"ESP32-S3 ko'z platasiga muvaffaqiyatli ulandi ({self.port})"
            )
        except Exception as e:
            logger.info(
                f"Ko'z portiga ({self.port}) ulanib bo'lmadi ({e}). Ko'z kontrolleri virtual/simulyatsiya rejimida faol."
            )
            self.serial_conn = None

    def set_emotion(self, emotion: str) -> bool:
        """Ko'z holatini o'zgartirish buyrug'i:

        - idle (oldinga qarash, vaqti-vaqti bilan pirpirash)
        - wakeup (quvnoq, yorqin diqqat)
        - listen (suhbatdosh tomonga yo'naltirilgan)
        - think (yuqoriga/yonga qarash animatsiyasi)
        - happy (quvnoq yoy ko'zlar)
        - blink (bir martalik pirpirash)
        """
        valid_emotions = [
            "idle",
            "wakeup",
            "listen",
            "think",
            "happy",
            "blink",
            "look_left",
            "look_right",
        ]
        if emotion not in valid_emotions:
            emotion = "idle"

        self.current_state = emotion
        cmd = json.dumps({"type": "eye", "state": emotion}) + "\n"

        with self._lock:
            if self.serial_conn and self.serial_conn.is_open:
                try:
                    self.serial_conn.write(cmd.encode("utf-8"))
                    self.serial_conn.flush()
                    logger.debug(f"Ko'zga buyruq jo'natildi: {emotion}")
                    return True
                except Exception as e:
                    logger.error(f"Ko'zga yozishda xato: {e}")
                    return False
            else:
                logger.debug(f"[VIRTUAL KO'Z] Holat o'zgardi -> {emotion}")
                return True

    def close(self):
        with self._lock:
            if self.serial_conn and self.serial_conn.is_open:
                try:
                    self.serial_conn.close()
                except Exception:
                    pass
                self.serial_conn = None

