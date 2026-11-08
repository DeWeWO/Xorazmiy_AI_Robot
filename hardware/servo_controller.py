import json
import logging
import math
import threading
import time
from typing import Dict, List, Optional

logger = logging.getLogger("ServoController")


class ServoController:
    """Robotning bo'yin, ikki qo'l va qisqich servolarini silliq (Smooth/Easing)

    harakatlantiruvchi kontroller. PCA9685 yoki Serial orqali ishlaydi. Uskuna
    topilmasa, xavfsiz simulyatsiya rejimiga o'tadi.
    """

    def __init__(self, config_path: str = "config/robot_config.json"):
        self.limits: Dict[str, Dict[str, int]] = {}
        self.current_angles: Dict[str, float] = {}
        self.channels: Dict[str, int] = {}
        self.pca = None
        self._lock = threading.Lock()
        self._is_moving = False

        self._load_config(config_path)
        self._init_hardware()

    def _load_config(self, config_path: str):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                self.channels = cfg.get("servo_channels", {})
                self.limits = cfg.get("servo_limits", {})
        except Exception as e:
            logger.warning(
                f"Konfiguratsiyani o'qishda xatolik: {e}. Standart qiymatlar qo'llaniladi."
            )
            self.channels = {
                "neck_pan": 0,
                "neck_tilt": 1,
                "right_shoulder": 2,
                "right_elbow": 3,
                "right_gripper": 4,
                "left_shoulder": 5,
                "left_elbow": 6,
                "left_gripper": 7,
            }
            self.limits = {k: {"min": 0, "max": 180, "home": 90} for k in self.channels}

        for name, lim in self.limits.items():
            self.current_angles[name] = float(lim.get("home", 90))

    def _init_hardware(self):
        try:
            import board
            import busio
            from adafruit_pca9685 import PCA9685

            i2c = busio.I2C(board.SCL, board.SDA)
            self.pca = PCA9685(i2c, address=0x40)
            self.pca.frequency = 50
            logger.info("PCA9685 Servo drayveriga muvaffaqiyatli ulandi (I2C: 0x40)")
        except Exception as e:
            logger.info(
                f"PCA9685 apparati topilmadi ({e}). Servolar simulyatsiya/virtual rejimda ishlaydi."
            )
            self.pca = None

    def _angle_to_duty(self, angle: float) -> int:
        """0-180 gradusni 50Hz PWM da 16-bit PCA9685 duty cycle ga o'tkazish

        (0.5ms - 2.5ms).
        """
        min_pulse = 500  # mikrosekund
        max_pulse = 2500  # mikrosekund
        pulse = min_pulse + (angle / 180.0) * (max_pulse - min_pulse)
        duty = int((pulse / 20000.0) * 65535)
        return max(0, min(65535, duty))

    def _apply_raw_angle(self, name: str, angle: float):
        if name not in self.limits:
            return
        lim = self.limits[name]
        clamped = max(lim["min"], min(lim["max"], angle))
        self.current_angles[name] = clamped

        if self.pca is not None and name in self.channels:
            try:
                ch = self.channels[name]
                duty = self._angle_to_duty(clamped)
                self.pca.channels[ch].duty_cycle = duty
            except Exception as e:
                logger.error(f"Servo {name} burchagini o'rnatishda xato: {e}")

    def move_to_angles_smooth(
        self, targets: Dict[str, float], duration_ms: int = 800, steps: int = 30
    ):
        """Kosinusli S-curve (Smooth Easing) orqali barcha ko'rsatilgan servolarni

        silkinishlarsiz, ravon kerakli burchakka ko'chirish.
        """
        with self._lock:
            self._is_moving = True

            start_angles = {}
            for name, target in targets.items():
                if name in self.current_angles:
                    start_angles[name] = self.current_angles[name]

            interval = (duration_ms / 1000.0) / max(steps, 1)

            for step in range(1, steps + 1):
                t = step / steps
                # Cosine easing formula: (1 - cos(pi * t)) / 2
                ease_factor = (1.0 - math.cos(math.pi * t)) / 2.0

                for name, target in targets.items():
                    if name in start_angles:
                        current = (
                            start_angles[name]
                            + (target - start_angles[name]) * ease_factor
                        )
                        self._apply_raw_angle(name, current)

                time.sleep(interval)

            self._is_moving = False

    def home(self, duration_ms: int = 1000):
        """Barcha servolarni boshlang'ich tinch (xavfsiz) holatga qaytarish."""
        home_targets = {
            name: float(lim.get("home", 90)) for name, lim in self.limits.items()
        }
        logger.info("[SERVO] Xavfsiz boshlang'ich (Home) holatiga qaytilmoqda...")
        self.move_to_angles_smooth(home_targets, duration_ms=duration_ms)

    def execute_gesture(self, gesture_name: str, wait_complete: bool = True):
        """Taqdimotda belgilangan rasmiy ssenariylar harakatini bajarish:

        - 'wave_hand': Salomlashish / xayrlashish (qo'l silkitish)
        - 'hand_to_chest': O'zini tanishtirish ("Meni Ali ustoz yasagan")
        - 'both_arms_open': Maktab haqida faxrlanib gapirish
        - 'explain': Kaftni ochib tushuntirish
        - 'nod': Rozilik (bosh irg'ash)
        - 'tilt_curious': Qiziqish (boshni bir tomonga burish)
        """

        def _run():
            logger.info(f"[SERVO] Harakat boshlandi: {gesture_name}")
            if gesture_name == "home":
                self.home(duration_ms=800)
            elif gesture_name == "wave_hand":
                # O'ng qo'lni ko'tarish
                self.move_to_angles_smooth(
                    {"right_shoulder": 85, "right_elbow": 40}, duration_ms=600
                )
                # 2 marta silkitish
                for _ in range(2):
                    self.move_to_angles_smooth(
                        {"right_elbow": 75}, duration_ms=350, steps=15
                    )
                    self.move_to_angles_smooth(
                        {"right_elbow": 35}, duration_ms=350, steps=15
                    )
                # Tushirish
                self.move_to_angles_smooth(
                    {"right_shoulder": 0, "right_elbow": 0}, duration_ms=700
                )
            elif gesture_name == "hand_to_chest":
                # Qo'lni ko'kragiga qo'yish
                self.move_to_angles_smooth(
                    {"right_shoulder": 60, "right_elbow": 80, "neck_tilt": 105},
                    duration_ms=900,
                )
            elif gesture_name == "both_arms_open":
                # Ikkala qo'lni ochib, maktab taqdimoti ishorasi
                self.move_to_angles_smooth(
                    {
                        "left_shoulder": 70,
                        "left_elbow": 35,
                        "right_shoulder": 70,
                        "right_elbow": 35,
                        "neck_tilt": 90,
                    },
                    duration_ms=1000,
                )
            elif gesture_name == "explain":
                # Muloyim tushuntirish harakati
                self.move_to_angles_smooth(
                    {"right_shoulder": 45, "right_elbow": 55}, duration_ms=700
                )
            elif gesture_name == "nod":
                self.move_to_angles_smooth({"neck_tilt": 110}, duration_ms=450)
                self.move_to_angles_smooth({"neck_tilt": 90}, duration_ms=450)
            elif gesture_name == "tilt_curious":
                self.move_to_angles_smooth(
                    {"neck_pan": 105, "neck_tilt": 85}, duration_ms=600
                )

        if wait_complete:
            _run()
        else:
            t = threading.Thread(target=_run, daemon=True)
            t.start()

