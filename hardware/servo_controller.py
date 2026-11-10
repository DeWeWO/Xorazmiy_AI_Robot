import json
import logging
import math
import os
import threading
import time
from typing import Dict, List, Optional

logger = logging.getLogger("ServoController")


class ServoController:
    """Robotning bosh/bo'yin qismini (gorizontal pan va vertikal tilt — 2 ta servo)
    silliq (Cosine S-Curve / Smooth Easing) harakatlantiruvchi universal kontroller.

    Qo'llab-quvvatlanadigan drayverlar:
    1. 'rpi_gpio': Raspberry Pi GPIO pinlariga to'g'ridan-to'g'ri ulash (PCA9685 talab qilinmaydi!)
       - pigpio (eng silliq, apparat taymerli PWM)
       - RPi.GPIO / rpi-lgpio (standart RPi kutubxonasi)
       - Standart pinlar: neck_pan -> GPIO 18 (Pin 12, PWM0), neck_tilt -> GPIO 13 (Pin 33, PWM1)
    2. 'PCA9685': I2C 16-kanal PWM drayveri (ixtiyoriy kengaytmalar uchun)
    3. Simulyatsiya (Mock): Apparat topilmasa, xatosiz virtual rejimda ishlaydi.
    """

    def __init__(self, config_path: str = "config/robot_config.json"):
        self.limits: Dict[str, Dict[str, int]] = {}
        self.current_angles: Dict[str, float] = {}
        self.channels: Dict[str, int] = {}
        self.gpio_pins: Dict[str, int] = {"neck_pan": 18, "neck_tilt": 13}
        self.driver_type: str = "rpi_gpio"  # Standart: to'g'ridan-to'g'ri RPi GPIO

        # Apparat obyektlari
        self.pca = None
        self.pigpio_pi = None
        self.rpi_gpio = None
        self.gpio_pwm_instances: Dict[str, any] = {}

        self._lock = threading.Lock()
        self._is_moving = False

        self._load_config(config_path)
        self._init_hardware()

    def _load_config(self, config_path: str):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                hw = cfg.get("hardware", {})
                self.driver_type = hw.get("servo_driver_type", "rpi_gpio").lower()
                self.gpio_pins = hw.get("gpio_pins", {"neck_pan": 18, "neck_tilt": 13})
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
                f"Konfiguratsiyani o'qishda xatolik: {e}. Standart qiymatlar qo'llaniladi."
            )
            self.driver_type = "rpi_gpio"
            self.gpio_pins = {"neck_pan": 18, "neck_tilt": 13}
            self.channels = {"neck_pan": 0, "neck_tilt": 1}
            self.limits = {
                "neck_pan": {"min": 20, "max": 160, "home": 90},
                "neck_tilt": {"min": 40, "max": 140, "home": 90},
            }

        for name, lim in self.limits.items():
            self.current_angles[name] = float(lim.get("home", 90))

    def _init_hardware(self):
        # 0. Agar foydalanuvchi servolarni vaqtincha o'chirgan bo'lsa
        if self.driver_type in ["disabled", "none", "off", "mock", "virtual"]:
            logger.info("Bo'yin servolari o'chirilgan (Simulyatsiya/Xavfsiz rejimda).")
            return

        # 1. Agar foydalanuvchi to'g'ridan-to'g'ri RPi GPIO ni tanlagan bo'lsa (yoki auto)
        if self.driver_type in ["rpi_gpio", "gpio", "direct"]:
            if self._init_rpi_gpio():
                return

        # 2. Agar PCA9685 sozlangan bo'lsa
        if self.driver_type in ["pca9685", "i2c"]:
            if self._init_pca9685():
                return

        # 3. Agar hech qaysi aniq ko'rsatilmagan bo'lsa, avval GPIO ni, so'ng PCA9685 ni sinab ko'ramiz
        if self._init_rpi_gpio():
            return
        if self._init_pca9685():
            return

        logger.info(
            "Bo'yin servolari simulyatsiya (virtual) rejimida faol. (Apparat drayver topilmadi)"
        )

    def _init_rpi_gpio(self) -> bool:
        """Raspberry Pi GPIO orqali servolarni initsializatsiya qilish."""
        # 1-Urinish: pigpio kutubxonasi (Jitter-free apparat taymerli PWM)
        try:
            import pigpio

            pi = pigpio.pi()
            if pi.connected:
                self.pigpio_pi = pi
                for name, pin in self.gpio_pins.items():
                    self.pigpio_pi.set_mode(pin, pigpio.OUTPUT)
                logger.info(
                    f"RPi pigpio drayveri faollashdi. Servolar: {self.gpio_pins}"
                )
                # Boshlang'ich neytral burchakni uzatish
                for name in self.limits:
                    self._apply_raw_angle(name, self.current_angles[name])
                return True
        except Exception:
            self.pigpio_pi = None

        # 2-Urinish: RPi.GPIO / rpi-lgpio (Standart 50Hz PWM)
        try:
            import RPi.GPIO as GPIO

            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)
            self.rpi_gpio = GPIO
            for name, pin in self.gpio_pins.items():
                GPIO.setup(pin, GPIO.OUT)
                pwm = GPIO.PWM(pin, 50)  # 50 Hz chastota
                pwm.start(self._angle_to_duty_percent(self.current_angles.get(name, 90.0)))
                self.gpio_pwm_instances[name] = pwm
            logger.info(
                f"RPi.GPIO drayveri faollashdi. Servolar: {self.gpio_pins}"
            )
            return True
        except Exception:
            self.rpi_gpio = None
            self.gpio_pwm_instances = {}

        return False

    def _init_pca9685(self) -> bool:
        """I2C PCA9685 drayverini initsializatsiya qilish."""
        try:
            import board
            import busio
            from adafruit_pca9685 import PCA9685

            i2c = busio.I2C(board.SCL, board.SDA)
            self.pca = PCA9685(i2c, address=0x40)
            self.pca.frequency = 50
            logger.info("PCA9685 I2C Servo drayveriga muvaffaqiyatli ulandi.")
            # Boshlang'ich neytral burchakni uzatish
            for name in self.limits:
                self._apply_raw_angle(name, self.current_angles[name])
            return True
        except Exception:
            self.pca = None
            return False

    def _angle_to_pulse_us(self, angle: float) -> int:
        """0-180 gradus burchakni mikrosekundli impulsga (500us - 2500us) aylantirish."""
        min_pulse = 500
        max_pulse = 2500
        pulse = min_pulse + (angle / 180.0) * (max_pulse - min_pulse)
        return int(max(500, min(2500, pulse)))

    def _angle_to_duty_percent(self, angle: float) -> float:
        """0-180 gradus burchakni 50Hz PWM foiziga (2.5% - 12.5%) aylantirish."""
        # 50Hz = 20ms davr. 500us = 2.5%, 2500us = 12.5%
        duty = 2.5 + (angle / 180.0) * 10.0
        return max(2.0, min(13.0, duty))

    def _angle_to_duty_16bit(self, angle: float) -> int:
        """0-180 gradusni 16-bit PCA9685 duty cycle ga o'tkazish (0-65535)."""
        pulse_us = self._angle_to_pulse_us(angle)
        duty = int((pulse_us / 20000.0) * 65535)
        return max(0, min(65535, duty))

    def _apply_raw_angle(self, name: str, angle: float, clamp_limits: bool = True):
        if clamp_limits:
            if name not in self.limits:
                return
            lim = self.limits[name]
            clamped = max(float(lim["min"]), min(float(lim["max"]), float(angle)))
        else:
            # Kalibrovka paytida servoning to'liq 0-180 gradus apparat chegarasiga ruxsat berish
            clamped = max(0.0, min(180.0, float(angle)))

        self.current_angles[name] = clamped

        # 1. pigpio orqali boshqarish
        if self.pigpio_pi is not None and name in self.gpio_pins:
            try:
                pin = self.gpio_pins[name]
                pulse_us = self._angle_to_pulse_us(clamped)
                self.pigpio_pi.set_servo_pulsewidth(pin, pulse_us)
                return
            except Exception as e:
                logger.error(f"pigpio orqali servo {name} xatosi: {e}")

        # 2. RPi.GPIO orqali boshqarish
        if name in self.gpio_pwm_instances:
            try:
                duty = self._angle_to_duty_percent(clamped)
                self.gpio_pwm_instances[name].ChangeDutyCycle(duty)
                return
            except Exception as e:
                logger.error(f"RPi.GPIO orqali servo {name} xatosi: {e}")

        # 3. PCA9685 orqali boshqarish
        if self.pca is not None and name in self.channels:
            try:
                ch = self.channels[name]
                duty = self._angle_to_duty_16bit(clamped)
                self.pca.channels[ch].duty_cycle = duty
                return
            except Exception as e:
                logger.error(f"PCA9685 orqali servo {name} xatosi: {e}")

    def set_angle_direct(self, name: str, angle: float, clamp_limits: bool = True):
        """Bitta servoni to'g'ridan-to'g'ri (kechikishsiz) kerakli burchakka burish."""
        with self._lock:
            self._apply_raw_angle(name, angle, clamp_limits=clamp_limits)

    def set_angles_direct(self, targets: Dict[str, float], clamp_limits: bool = True):
        """Bir nechta (Pan va Tilt) servolarni parallel ravishda to'g'ridan-to'g'ri yangilash."""
        with self._lock:
            for name, angle in targets.items():
                self._apply_raw_angle(name, angle, clamp_limits=clamp_limits)

    def save_limits(
        self, new_limits: Dict[str, Dict[str, int]], config_path: str = "config/robot_config.json"
    ) -> bool:
        """Yangi kalibrovka qilingan burchak chegaralarini xotiraga va robot_config.json fayliga saqlash."""
        try:
            for name, lim in new_limits.items():
                self.limits[name] = {
                    "min": int(lim["min"]),
                    "max": int(lim["max"]),
                    "home": int(lim["home"]),
                }

            cfg = {}
            if os.path.exists(config_path):
                with open(config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)

            cfg["servo_limits"] = self.limits

            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)

            logger.info(f"Yangi servo koordinatalari doimiy saqlandi: {self.limits}")
            return True
        except Exception as e:
            logger.error(f"Servo chegaralarini saqlashda xato: {e}")
            return False

    def reload_config(self, config_path: str = "config/robot_config.json"):
        """Fayldan yangi konfiguratsiyani qayta yuklash."""
        self._load_config(config_path)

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
        Kalibrovka qilingan chegaralar (robot_config.json) ga dinamik moslashadi.
        """
        pan_lim = self.limits.get("neck_pan", {"min": 35, "max": 145, "home": 90})
        tilt_lim = self.limits.get("neck_tilt", {"min": 75, "max": 115, "home": 90})

        pan_home = float(pan_lim.get("home", 90.0))
        tilt_home = float(tilt_lim.get("home", 90.0))

        # Oraliq kengligiga qarab burchak hisoblash
        pan_range = float(pan_lim.get("max", 145)) - float(pan_lim.get("min", 35))
        tilt_range = float(tilt_lim.get("max", 115)) - float(tilt_lim.get("min", 75))

        pan_angle = pan_home - (float(offset_x) * (pan_range * 0.45))
        tilt_angle = tilt_home + (float(offset_y) * (tilt_range * 0.40))

        # Kalibrovka qilingan xavfsiz chegaralarga qisish
        pan_clamped = max(float(pan_lim["min"]), min(float(pan_lim["max"]), pan_angle))
        tilt_clamped = max(float(tilt_lim["min"]), min(float(tilt_lim["max"]), tilt_angle))

        targets = {
            "neck_pan": round(pan_clamped, 1),
            "neck_tilt": round(tilt_clamped, 1),
        }

        # Deadband tekshiruvi: kichik titrashlarda servoni bezovta qilmaslik
        cur_pan = self.current_angles.get("neck_pan", pan_home)
        cur_tilt = self.current_angles.get("neck_tilt", tilt_home)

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
                self.move_to_angles_smooth({"neck_tilt": 110}, duration_ms=350, steps=15)
                self.move_to_angles_smooth({"neck_tilt": 90}, duration_ms=350, steps=15)

            elif action == "tilt_curious":
                self.move_to_angles_smooth(
                    {"neck_pan": 102, "neck_tilt": 82}, duration_ms=500, steps=20
                )

            elif action == "shake":
                self.move_to_angles_smooth({"neck_pan": 75}, duration_ms=250, steps=12)
                self.move_to_angles_smooth({"neck_pan": 105}, duration_ms=300, steps=14)
                self.move_to_angles_smooth({"neck_pan": 90}, duration_ms=250, steps=12)

            elif action == "bow_greeting":
                self.move_to_angles_smooth({"neck_tilt": 115}, duration_ms=500, steps=20)
                self.move_to_angles_smooth({"neck_tilt": 90}, duration_ms=500, steps=20)

            elif action == "look_around":
                self.move_to_angles_smooth({"neck_pan": 70}, duration_ms=500, steps=20)
                self.move_to_angles_smooth({"neck_pan": 110}, duration_ms=700, steps=25)
                self.move_to_angles_smooth({"neck_pan": 90}, duration_ms=500, steps=20)

        if wait_complete:
            _run()
        else:
            t = threading.Thread(target=_run, daemon=True)
            t.start()

    def close(self):
        """Dastur tugaganda resurslarni xavfsiz tozalash."""
        if self.pigpio_pi is not None:
            try:
                for name, pin in self.gpio_pins.items():
                    self.pigpio_pi.set_servo_pulsewidth(pin, 0)
                self.pigpio_pi.stop()
            except Exception:
                pass
            self.pigpio_pi = None

        if self.gpio_pwm_instances:
            try:
                for pwm in self.gpio_pwm_instances.values():
                    pwm.stop()
            except Exception:
                pass
            self.gpio_pwm_instances = {}

        if self.rpi_gpio is not None:
            try:
                self.rpi_gpio.cleanup()
            except Exception:
                pass
            self.rpi_gpio = None
