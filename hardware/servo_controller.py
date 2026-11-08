import json
import logging
import math
import threading
import time
from typing import Dict, List, Optional

logger = logging.getLogger("ServoController")


class ServoController:
    """Robotning bosh/bo'yin qismini (gorizontal pan va vertikal tilt — 2 ta servo)
    silliq (Cosine S-Curve / Smooth Easing) harakatlantiruvchi kontroller.
    
    Qo'llar olib tashlangan arxitekturaga mos:
    - neck_pan (kanal 0): Boshni o'ngga/chapga burish (20° - 160°, home: 90°)
    - neck_tilt (kanal 1): Boshni yuqoriga/pastga egish (40° - 140°, home: 90°)
    - Suhbat paytida tabiiy bosh qimirlatish: nod (irg'ash), tilt_curious (egish),
      shake (chayqash), bow_greeting (ta'zim), look_around (atrofga qarash).
    - PCA9685 drayveri topilmasa, virtual/simulyatsiya rejimida ishlaydi.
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
                self.channels = cfg.get(
                    "servo_channels", {"neck_pan": 0, "neck_tilt": 1}
                )
                self.limits = cfg.get(
                    "servo_limits",
                    {
                        "neck_pan": {"min": 20, "max": 160, "home": 90},
                        "neck_tilt": {"min": 40, "max": 140, "home": 90},
                    },
                )
        except Exception as e:
            logger.warning(
                f"Konfiguratsiyani o'qishda xatolik: {e}. Standart 2-servo qiymatlari qo'llaniladi."
            )
            self.channels = {"neck_pan": 0, "neck_tilt": 1}
            self.limits = {
                "neck_pan": {"min": 20, "max": 160, "home": 90},
                "neck_tilt": {"min": 40, "max": 140, "home": 90},
            }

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
            logger.info("PCA9685 Servo drayveriga muvaffaqiyatli ulandi (Bosh servolari: Pan/Tilt)")
        except Exception as e:
            logger.info(
                f"PCA9685 apparati topilmadi ({e}). Bosh servolari simulyatsiya rejimida ishlaydi."
            )
            self.pca = None

    def _angle_to_duty(self, angle: float) -> int:
        """0-180 gradusni 50Hz PWM da 16-bit PCA9685 duty cycle ga o'tkazish (0.5ms - 2.5ms)."""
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
        self, targets: Dict[str, float], duration_ms: int = 600, steps: int = 25
    ):
        """Kosinusli S-curve (Smooth Easing) orqali bosh servolarini
        silkinishlarsiz, ravon va insoniy tarzda kerakli burchakka ko'chirish.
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

    def track_face_offset(
        self, offset_x: float, offset_y: float, duration_ms: int = 350
    ) -> Dict[str, float]:
        """Kamerada aniqlangan suhbatdosh inson koordinatalari (-1.0 dan +1.0 gacha)
        bo'yicha bo'yin servolarini (pan/tilt) silliq va xavfsiz burish.
        
        Kinematik Xususiyatlar:
        1. Pan (gorizontal): 90 - (offset_x * 45) -> Xavfsiz oraliq: [35°, 145°]
        2. Tilt (vertikal): 90 + (offset_y * 22) -> Xavfsiz oraliq: [75°, 115°]
        3. Deadband filtri: 2.0° dan kam o'zgarishlarda servolarni bezovta qilmaydi (Zero Chatter).
        """
        # Burchaklarni hisoblash
        pan_angle = 90.0 - (float(offset_x) * 45.0)
        tilt_angle = 90.0 + (float(offset_y) * 22.0)

        # Xavfsiz chegaralarga qisish (bo'yin kabeli va mexanikasini asrash)
        pan_clamped = max(35.0, min(145.0, pan_angle))
        tilt_clamped = max(75.0, min(115.0, tilt_angle))

        targets = {
            "neck_pan": round(pan_clamped, 1),
            "neck_tilt": round(tilt_clamped, 1),
        }

        # Deadband tekshiruvi: kichik titrashlarda servoni qo'zg'atmaslik
        cur_pan = self.current_angles.get("neck_pan", 90.0)
        cur_tilt = self.current_angles.get("neck_tilt", 90.0)

        if abs(targets["neck_pan"] - cur_pan) < 2.0 and abs(targets["neck_tilt"] - cur_tilt) < 1.5:
            return {"neck_pan": cur_pan, "neck_tilt": cur_tilt}

        self.move_to_angles_smooth(targets, duration_ms=duration_ms, steps=14)
        return targets

    def home(self, duration_ms: int = 800):
        """Bosh servolarini boshlang'ich neytral (to'g'ri) holatga qaytarish (90°, 90°)."""
        home_targets = {
            name: float(lim.get("home", 90)) for name, lim in self.limits.items()
        }
        logger.info("[SERVO] Bosh neytral (Home) holatiga keltirilmoqda...")
        self.move_to_angles_smooth(home_targets, duration_ms=duration_ms)

    def execute_gesture(self, gesture_name: str, wait_complete: bool = False):
        """Suhbat va reaksiyalarda tabiiy bosh harakatlarini bajarish:
        - 'nod': Rozilik / tasdiq (bosh irg'ash)
        - 'tilt_curious': Qiziqish / diqqat (boshni bir tomonga egish)
        - 'shake': Inkor / yo'q (bosh chayqash)
        - 'bow_greeting': Salomlashish / ta'zim (bosh egish)
        - 'look_around': Atrofga qarash (boshni o'ng-chapga burish)
        - 'home': Neytral to'g'ri qarash
        """
        # Eski qo'l ishoralarini mos bosh harakatlariga moslashtirish (xavfsiz muvofiqlik)
        legacy_map = {
            "wave_hand": "bow_greeting",
            "hand_to_chest": "nod",
            "both_arms_open": "nod",
            "explain": "tilt_curious",
        }
        action = legacy_map.get(gesture_name, gesture_name)

        def _run():
            logger.info(f"[SERVO] Bosh harakati: {action}")
            if action == "home":
                self.home(duration_ms=600)

            elif action == "nod":
                # Boshni yengil irg'ash (tasdiqlash)
                self.move_to_angles_smooth({"neck_tilt": 110}, duration_ms=350, steps=15)
                self.move_to_angles_smooth({"neck_tilt": 90}, duration_ms=350, steps=15)

            elif action == "tilt_curious":
                # Diqqat bilan qiziqib qarash
                self.move_to_angles_smooth(
                    {"neck_pan": 102, "neck_tilt": 82}, duration_ms=500, steps=20
                )

            elif action == "shake":
                # Inkor bildirish (yo'q ma'nosida bosh chayqash)
                self.move_to_angles_smooth({"neck_pan": 75}, duration_ms=250, steps=12)
                self.move_to_angles_smooth({"neck_pan": 105}, duration_ms=300, steps=14)
                self.move_to_angles_smooth({"neck_pan": 90}, duration_ms=250, steps=12)

            elif action == "bow_greeting":
                # Muloyim salomlashish/xayrlashish ta'zimi
                self.move_to_angles_smooth({"neck_tilt": 115}, duration_ms=500, steps=20)
                self.move_to_angles_smooth({"neck_tilt": 90}, duration_ms=500, steps=20)

            elif action == "look_around":
                # Atrofdagilarga qarash
                self.move_to_angles_smooth({"neck_pan": 70}, duration_ms=500, steps=20)
                self.move_to_angles_smooth({"neck_pan": 110}, duration_ms=700, steps=25)
                self.move_to_angles_smooth({"neck_pan": 90}, duration_ms=500, steps=20)

        if wait_complete:
            _run()
        else:
            t = threading.Thread(target=_run, daemon=True)
            t.start()
