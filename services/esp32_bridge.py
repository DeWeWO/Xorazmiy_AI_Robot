"""XORAZMIY AI ROBOT - ESP32 BRIDGE (`services/esp32_bridge.py`)

ARCHITECTURE.md Section 1 va Section 6 talablariga muvofiq:
- ESP32 #1 bilan USB Serial (115200 baud) aloqasi
- Alohida daemon oqimda har soniyada JSON qabul qilish:
  {"temp": 24.5, "hum": 45.0, "gas_ppm": 85, "gas_detected": false}
- Bo'yin servolari (Pan/Tilt) burchaklarini ESP32 ga uzatish
- Avtomatik Is Gazi Trevogasi (Auto-Alert): gas_detected == true bo'lsa darhol signal
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Any, Callable, Dict, Optional

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

import config

logger = logging.getLogger("ESP32Bridge")


class ESP32Bridge:
    """ESP32 #1 (Bo'yin va Datchiklar) mikrokontrolleri bilan uzluksiz

    ishlovchi ko'prik.
    """

    _instance: Optional[ESP32Bridge] = None

    @classmethod
    def get_instance(cls) -> ESP32Bridge:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, port: Optional[str] = None, baudrate: int = config.ESP32_BAUDRATE):
        self.port = port or config.ESP32_SENSOR_PORT
        self.baudrate = baudrate
        self.serial_conn = None
        self.is_connected = False
        self.is_running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        # Datchiklar ma'lumoti kesh
        self.latest_sensor_data: Dict[str, Any] = {
            "temp": 24.0,
            "hum": 45.0,
            "gas_ppm": 45,
            "gas_detected": False,
            "is_simulated": True,
            "timestamp": time.time(),
        }

        # Is gazi avtomatik ogohlantirish callback funksiyasi
        self.on_gas_alert: Optional[Callable[[Dict[str, Any]], None]] = None

        # Bo'yin burchaklari
        self.current_pan: int = 90
        self.current_tilt: int = 90

        self._connect()
        self._start_reader()

    def _find_esp32_port(self) -> Optional[str]:
        if serial is None or not hasattr(serial, "tools") or not hasattr(serial.tools, "list_ports"):
            return None

        try:
            ports = list(serial.tools.list_ports.comports())
            # 1. Sozlangan port mavjudmi?
            for p in ports:
                if p.device == self.port:
                    return p.device

            # 2. USB yoki CP210x / CH340 / FTDI qurilmalarini qidirish
            for p in ports:
                desc = (p.description or "").lower()
                dev = (p.device or "").lower()
                if "ch340" in desc or "cp210" in desc or "usb-serial" in desc or "ttyusb" in dev:
                    return p.device
        except Exception:
            pass
        return None

    def _connect(self):
        if serial is None:
            logger.info("pyserial o'rnatilmagan. ESP32 simulyatsiya rejimida ishlaydi.")
            return

        port_to_try = self._find_esp32_port() or self.port
        try:
            self.serial_conn = serial.Serial(
                port_to_try,
                self.baudrate,
                timeout=1.0,
                write_timeout=1.0,
            )
            self.is_connected = True
            self.latest_sensor_data["is_simulated"] = False
            logger.info(f"✅ [ESP32 BRIDGE] ESP32 #1 ga ulandi: {port_to_try} ({self.baudrate} baud)")
        except Exception as e:
            self.is_connected = False
            self.latest_sensor_data["is_simulated"] = True
            logger.info(f"ℹ️ ESP32 #1 ulanmadi ({e}). Virtual datchik/servo rejimi faol.")

    def _start_reader(self):
        self.is_running = True
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()

    def _reader_loop(self):
        """Fondagi oqim: ESP32 dan har soniyada kelayotgan JSON telemetriyani

        o'qish.
        """
        while self.is_running:
            if self.is_connected and self.serial_conn:
                try:
                    line = self.serial_conn.readline().decode("utf-8", errors="ignore").strip()
                    if line and line.startswith("{") and line.endswith("}"):
                        data = json.loads(line)
                        with self._lock:
                            self.latest_sensor_data.update(data)
                            self.latest_sensor_data["is_simulated"] = False
                            self.latest_sensor_data["timestamp"] = time.time()

                        # Is gazi aniqlanganda darhol ogohlantirish (Auto-Alert)
                        if data.get("gas_detected", False) and self.on_gas_alert:
                            self.on_gas_alert(self.latest_sensor_data)
                except Exception as e:
                    logger.debug(f"ESP32 o'qishda xatolik: {e}")
                    time.sleep(0.5)
            else:
                # Simulyatsion tebranish (agar apparat ulanmagan bo'lsa)
                with self._lock:
                    self.latest_sensor_data["temp"] = round(23.5 + 0.3 * (time.time() % 5), 1)
                    self.latest_sensor_data["hum"] = round(45.0 + 0.5 * (time.time() % 3), 1)
                    self.latest_sensor_data["gas_ppm"] = int(40 + (time.time() % 10))
                    self.latest_sensor_data["gas_detected"] = False
                    self.latest_sensor_data["timestamp"] = time.time()
                time.sleep(1.0)

    def get_sensor_data(self) -> Dict[str, Any]:
        """Oxirgi o'qilgan harorat, namlik va is gazi ma'lumotlarini olish."""
        with self._lock:
            return dict(self.latest_sensor_data)

    def set_neck_angles(self, pan: int, tilt: int):
        """Bo'yin servolari burchagini ESP32 ga yuborish (Xavfsiz oraliqda:

        Pan 20-160, Tilt 40-140).
        """
        pan = max(20, min(160, int(pan)))
        tilt = max(40, min(140, int(tilt)))
        self.current_pan = pan
        self.current_tilt = tilt

        cmd = json.dumps({"pan": pan, "tilt": tilt}) + "\n"
        if self.is_connected and self.serial_conn:
            try:
                self.serial_conn.write(cmd.encode("utf-8"))
            except Exception as e:
                logger.debug(f"ESP32 ga servo buyrug'i yuborishda xato: {e}")
        else:
            logger.debug(f"[VIRTUAL SERVO] Pan={pan}°, Tilt={tilt}° ga burildi.")

    def execute_gesture(self, gesture_name: str):
        """Tayyor bosh jestlarini ijro qilish (nod, tilt_curious, shake, home)."""
        gestures = {
            "home": (90, 90),
            "nod": (90, 115),
            "tilt_curious": (110, 80),
            "shake": (65, 90),
            "look_around": (120, 95),
        }
        pan, tilt = gestures.get(gesture_name, (90, 90))
        self.set_neck_angles(pan, tilt)

    def close(self):
        self.is_running = False
        if self.serial_conn:
            try:
                self.serial_conn.close()
            except Exception:
                pass
            self.serial_conn = None
        self.is_connected = False

