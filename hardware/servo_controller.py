import json
import logging
import math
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

    def _apply_raw_angle(self, name: str, angle: float):
        if name not in self.limits:
            return
        lim = self.limits[name]
        clamped = max(lim["min"], min(lim["max"], angle))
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
        pan_angle = 90.0 - (float(offset_x) * 45.0)
        tilt_angle = 90.0 + (float(offset_y) * 22.0)

        # Xavfsiz chegaralarga qisish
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
