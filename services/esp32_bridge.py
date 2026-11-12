"""XORAZMIY AI ROBOT - ESP32 BRIDGE (`services/esp32_bridge.py`)

ARCHITECTURE.md Section 1 va Section 6 talablariga muvofiq:
- ESP32 #1 (Datchiklar Hubi) bilan USB Serial (115200 baud) aloqasi
- Alohida daemon oqimda har soniyada JSON qabul qilish:
  {"temp": 24.5, "hum": 45.0, "gas_ppm": 85, "gas_detected": false}
- Avtomatik Is Gazi Trevogasi (Auto-Alert): gas_detected == true bo'lsa darhol signal
- Servolardan to'liq tozalangan (RPi dan faqat datchik telemetriyasi o'qiladi).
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
    """ESP32 #1 (Datchiklar Hubi) mikrokontrolleri bilan uzluksiz ishlovchi ko'prik."""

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
            logger.info("pyserial o'rnatilmagan. ESP32 datchiklar simulyatsiya rejimida ishlaydi.")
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
            logger.info(f"✅ [ESP32 SENSORS] ESP32 #1 Datchiklar Hubiga ulandi: {port_to_try} ({self.baudrate} baud)")
        except Exception as e:
            self.is_connected = False
            self.latest_sensor_data["is_simulated"] = True
            logger.info(f"ℹ️ ESP32 #1 ulanmadi ({e}). Virtual datchik rejimi faol.")

    def _start_reader(self):
        self.is_running = True
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()

    def _reader_loop(self):
        """Fondagi oqim: ESP32 dan har soniyada kelayotgan JSON telemetriyani o'qish."""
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

    def execute_gesture(self, gesture_name: str = ""):
        """Loyihada servolar yo'qligi sababli bo'sh funksiya (No-op)."""
        pass

    def close(self):
        self.is_running = False
        if self.serial_conn:
            try:
                self.serial_conn.close()
            except Exception:
                pass
            self.serial_conn = None
        self.is_connected = False
