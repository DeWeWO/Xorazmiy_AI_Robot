import json
import logging
import os
import threading
import time
from typing import Optional

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

logger = logging.getLogger("EyesController")


class EyesController:
    """ESP32-S3 DualEye N16R8 (1.28" Round GC9A01 LCD) ko'z platasi bilan aloqa qiluvchi kontroller.

    Agar apparat ulanmagan bo'lsa, xatolik chiqarmaydi, mock/simulyatsiya
    rejimida ishlaydi.
    """

    def __init__(self, port: Optional[str] = None, baudrate: int = 115200):
        self.port = port
        self.baudrate = baudrate
        self.serial_conn: Optional[serial.Serial] = None
        self.current_state = "idle"
        self.current_style = "cyber"
        self._lock = threading.Lock()
        self._last_reconnect_time = 0.0
        self._connect()

    def _find_port(self) -> Optional[str]:
        """ESP32-S3 ko'z platasini avtomatik aniqlash."""
        if self.port and os.path.exists(self.port):
            return self.port

        # 1. pyserial orqali VID=303A (Espressif) portini izlash
        if serial and hasattr(serial, "tools") and hasattr(serial.tools, "list_ports"):
            for p in serial.tools.list_ports.comports():
                hwid = (p.hwid or "").upper()
                desc = (p.description or "").upper()
                if "303A" in hwid or "ESPRESSIF" in desc or "USB SERIAL" in desc:
                    logger.info(f"ESP32-S3 avtomatik topildi: {p.device} ({p.description})")
                    return p.device

        # 2. Linux standart USB CDC portlarini tekshirish
        for candidate in ["/dev/ttyACM0", "/dev/ttyACM1", "/dev/ttyUSB0", "/dev/ttyUSB1"]:
            if os.path.exists(candidate):
                logger.info(f"ESP32 porti mavjud nomzod bo'yicha topildi: {candidate}")
                return candidate

        return self.port or "/dev/ttyACM0"

    def _connect(self):
        if serial is None:
            logger.warning(
                "pyserial o'rnatilmagan. Ko'zlar mock rejimda ishlaydi."
            )
            return

        target_port = self._find_port()
        if not target_port:
            logger.info("Ko'z porti topilmadi. Virtual/simulyatsiya rejimida ishlanmoqda.")
            return

        try:
            self.serial_conn = serial.Serial(
                target_port, self.baudrate, timeout=1.0
            )
            self.port = target_port
            logger.info(
                f"ESP32-S3 ko'z platasiga muvaffaqiyatli ulandi ({target_port})"
            )
        except Exception as e:
            logger.info(
                f"Ko'z portiga ({target_port}) ulanib bo'lmadi ({e}). Ko'z kontrolleri virtual/simulyatsiya rejimida faol."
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
            # Agar serial ulanmagan bo'lsa, qayta ulanib ko'rish (hot-plug qo'llab-quvvatlash)
            if self.serial_conn is None or not self.serial_conn.is_open:
                now = time.time()
                if (now - self._last_reconnect_time) > 2.0:
                    self._last_reconnect_time = now
                    self._connect()

            if self.serial_conn and self.serial_conn.is_open:
                try:
                    self.serial_conn.write(cmd.encode("utf-8"))
                    self.serial_conn.flush()
                    logger.debug(f"Ko'zga buyruq jo'natildi: {emotion}")
                    return True
                except Exception as e:
                    logger.warning(f"Ko'zga yozishda uzilish: {e}. Port qayta ulanadi.")
                    try:
                        self.serial_conn.close()
                    except Exception:
                        pass
                    self.serial_conn = None
                    return False
            else:
                logger.debug(f"[VIRTUAL KO'Z] Holat o'zgardi -> {emotion}")
                return True

    def blink(self) -> bool:
        """Bir martalik ko'z pirpirashi."""
        return self.set_emotion("blink")

    def set_style(self, style: str) -> bool:
        """Ko'z uslubini o'zgartirish: cyber, human, pixar."""
        if style not in ["cyber", "human", "pixar"]:
            style = "cyber"
        self.current_style = style
        cmd = json.dumps({"type": "eye", "style": style}) + "\n"
        with self._lock:
            if self.serial_conn and self.serial_conn.is_open:
                try:
                    self.serial_conn.write(cmd.encode("utf-8"))
                    self.serial_conn.flush()
                    logger.info(f"Ko'z uslubi o'rnatildi: {style}")
                    return True
                except Exception as e:
                    logger.warning(f"Ko'z uslubini o'rnatishda xato: {e}")
                    return False
            else:
                logger.debug(f"[VIRTUAL KO'Z] Uslub o'zgardi -> {style}")
                return True

    def cycle_style(self) -> str:
        """Navbatdagi ko'z uslubiga o'tish (cyber -> pixar -> human -> cyber)."""
        styles = ["cyber", "pixar", "human"]
        idx = 0
        if hasattr(self, "current_style") and self.current_style in styles:
            idx = (styles.index(self.current_style) + 1) % len(styles)
        new_style = styles[idx]
        self.set_style(new_style)
        return new_style

    def send_raw_command(self, raw_cmd: str) -> bool:
        """ESP32 ga to'g'ridan-to'g'ri matn yoki maxsus buyruq uzatish (rotate, style, demo)."""
        line = raw_cmd.strip() + "\n"
        with self._lock:
            if self.serial_conn and self.serial_conn.is_open:
                try:
                    self.serial_conn.write(line.encode("utf-8"))
                    self.serial_conn.flush()
                    return True
                except Exception as e:
                    logger.error(f"Xom buyruq uzatishda xato: {e}")
                    return False
        return False

    def close(self):
        with self._lock:
            if self.serial_conn and self.serial_conn.is_open:
                try:
                    self.serial_conn.close()
                except Exception:
                    pass
                self.serial_conn = None

