import asyncio
import logging
import threading
import time
from typing import Optional

from hardware.eyes_controller import EyesController
from hardware.sensor_manager import SensorManager
from hardware.servo_controller import ServoController
from ui.app import manager as screen_manager
from vision.camera_tracker import CameraTracker
from voice.dialog_router import DialogRouter
from voice.stt import SpeechToText
from voice.tts import TTSManager
from voice.wake_word import WakeWordDetector

logger = logging.getLogger("RobotStateMachine")


class RobotStateMachine:
    """XORAZMIY AI ROBOT - 6 Bosqichli Asosiy Holatlar Mashinasi (Master

    Orchestrator).
    """

    def __init__(self):
        logger.info("Xorazmiy AI Robot tizimlari initsializatsiya qilinmoqda...")

        # Apparat qismlari
        self.eyes = EyesController()
        self.servos = ServoController()
        self.sensors = SensorManager()
        self.camera = CameraTracker()

        # Ovoz va AI qismlari
        self.tts = TTSManager()
        self.stt = SpeechToText()
        self.router = DialogRouter(
            sensor_manager=self.sensors, camera_tracker=self.camera
        )

        # Wake word
        self.wake_detector = WakeWordDetector(
            on_wake_callback=self._on_wake_detected
        )

        self.current_state = "IDLE"
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._is_running = False
        self._cycle_lock = threading.Lock()

    def _broadcast_ui_sync(
        self,
        state: str,
        screen_mode: str,
        payload: dict = None,
        sensors: dict = None,
    ):
        """Web UI ekraniga holatni xavfsiz uzatish."""
        if self._loop and self._loop.is_running():
            msg = {
                "state": state,
                "screen_mode": screen_mode,
                "payload": payload or {},
                "sensors": sensors or self.sensors.read_data(),
            }
            asyncio.run_coroutine_threadsafe(
                screen_manager.broadcast(msg), self._loop
            )

    def _on_wake_detected(self):
        """Wake word aniqlanganda chaqiriladi."""
        if self.current_state != "IDLE":
            logger.info(f"Robot hozir band ({self.current_state}). Yangi uyg'onish inkor qilindi.")
            return

        logger.info(">>> UYG'ONISH KOD SO'ZI QABUL QILINDI! <<<")
        threading.Thread(target=self._run_interaction_cycle, daemon=True).start()

    def _run_interaction_cycle(self):
        """To'liq ko'p bosqichli muloqot zanjirini bajarish (Wake -> Answer -> Multi-turn follow-up -> Idle)."""
        if not self._cycle_lock.acquire(blocking=False):
            logger.warning("Boshqa muloqot sikli faol bo'lgani sababli uyg'onish inkor qilindi.")
            return

        self.wake_detector.pause()
        try:
            # 2-QADAM: WAKE UP (Uyg'onish)
            self.current_state = "WAKEUP"
            logger.info("=== [2-QADAM: WAKEUP] ===")
            self.eyes.set_emotion("wakeup")

            # 1. Suhbatdoshni aniqlash va qulflash (Speaker Lock-On / Zero Multi-Person Jitter)
            speaker_offset = self.camera.lock_speaker_target()
            if speaker_offset:
                self.servos.track_face_offset(
                    speaker_offset[0], speaker_offset[1], duration_ms=500
                )

            self._broadcast_ui_sync(
                state="UYG'ONISH (WAKEUP)",
                screen_mode="wake_active",
                payload={"text": "Labbay, eshitaman!"},
            )

            # Ovozli salom
            self.tts.speak("Labbay, eshitaman!", wait_complete=True)

            # Karnay/quloqchin aks-sadosi so'nishi uchun 150ms tanaffus
            time.sleep(0.15)

            # Ko'p bosqichli (multi-turn) muloqot tsikli
            turn_count = 0
            while self._is_running:
                turn_count += 1
                # 3-QADAM: LISTEN (Savolni tinglash)
                self.current_state = "LISTEN"
                logger.info(f"=== [3-QADAM: LISTEN] (Turn {turn_count}) ===")
                self.eyes.set_emotion("listen")
                self._broadcast_ui_sync(
                    state="TINGLASH (LISTEN)", screen_mode="listening"
                )

                # Dastlabki savol uchun standart timeout, keyingi davomiy savollar uchun 3.8s
                listen_timeout = None if turn_count == 1 else 3.8
                user_text = self.stt.record_and_transcribe(timeout=listen_timeout)

                if not user_text:
                    if turn_count == 1:
                        logger.info("Hech qanday gap eshitilmadi. Kutish rejimiga qaytiladi.")
                    else:
                        logger.info("Suhbatdosh savolini yakunladi. Muloqot yakunlanmoqda.")
                    break

                # Qulflangan suhbatdosh harakatlangan bo'lsa, boshni unga moslash
                tracked_offset = self.camera.update_tracking()
                if tracked_offset:
                    self.servos.track_face_offset(
                        tracked_offset[0], tracked_offset[1], duration_ms=300
                    )

                # 4-QADAM: THINK & ROUTE (O'ylash va Marshrutlash)
                is_vision = self.router.is_vision_query(user_text)
                if is_vision:
                    # 1. Kamerani ekranda ochish va skanerlash rejimini ko'rsatish
                    self.current_state = "VISION"
                    logger.info(f"=== [4-QADAM: VISION SCANNING] - «{user_text}» ===")
                    self.eyes.set_emotion("wakeup")
                    self._broadcast_ui_sync(
                        state="KAMERA SKANERLASH (VISION)",
                        screen_mode="vision_scanning",
                        payload={"text": "Kamera faollashtirildi. 1 soniyadan so'ng kadr olinadi..."},
                    )
                    # 2. 1 soniya davomida ekranda kamera ochiq turadi va keyin surat olinadi
                    time.sleep(1.0)
                else:
                    self.current_state = "THINK"
                    logger.info(f"=== [4-QADAM: THINK & ROUTE] - «{user_text}» ===")
                    self.eyes.set_emotion("think")
                    self._broadcast_ui_sync(
                        state="O'YLASH (THINK)", screen_mode="thinking"
                    )

                # Qaror qabul qilish (Router / Vision tahlili)
                decision = self.router.route(user_text)

                # 5-QADAM: ACT & SPEAK (Bajarish va Gapirish - Sinxron)
                self.current_state = "ACT_SPEAK"
                logger.info(
                    f"=== [5-QADAM: ACT & SPEAK] Javob: «{decision['response_text']}» ==="
                )

                # Ko'z va bosh holati (2 ta servo orqali tabiiy bosh harakati)
                self.eyes.set_emotion(decision.get("eye", "happy"))
                head_action = decision.get("head", "nod")
                self.servos.execute_gesture(head_action, wait_complete=False)

                # Ko'krak ekranini yangilash
                screen_mode = decision.get("screen_mode", "speaking")
                payload = {
                    "text": decision["response_text"],
                    "image_base64": decision.get("extra_data", {}).get(
                        "image_base64"
                    ),
                    "detected_objects": decision.get("extra_data", {}).get(
                        "detected_objects"
                    ),
                }
                self._broadcast_ui_sync(
                    state="GAPIRMOQDA (SPEAKING)",
                    screen_mode=screen_mode,
                    payload=payload,
                )

                # TTS orqali gapirish (to'liq tugaguncha kutadi - kamera shu vaqt davomida ochiq turadi!)
                self.tts.speak(decision["response_text"], wait_complete=True)

                # Agar vision bo'lsa, tomoshabinlar tahlilni ko'rishi uchun yana 1.5s ochiq turadi
                if is_vision:
                    time.sleep(1.5)
                else:
                    # Karnay aks-sadosi so'nishi va keyingi savolni kutish uchun pauza
                    time.sleep(0.3)

            # Suhbat xotirasini xavfsiz tozalash va IDLE ga qaytish
            self.router.reset_conversation()
            self._finish_and_return_to_idle()

        except Exception as e:
            logger.error(f"Muloqot siklida kutilmagan xato: {e}", exc_info=True)
            self.router.reset_conversation()
            self._finish_and_return_to_idle()
        finally:
            if self._cycle_lock.locked():
                self._cycle_lock.release()

    def ask_question_direct(self, user_text: str):
        """To'g'ridan-to'g'ri (Web UI yoki CLI orqali) savol berish funksiyasi."""
        if not self._cycle_lock.acquire(blocking=False):
            logger.warning(
                f"Robot hozir band ({self.current_state}). Savol inkor qilindi: «{user_text}»"
            )
            return

        self.wake_detector.pause()
        try:
            # Suhbatdosh inson yuzini qulflash (Speaker Lock-On)
            speaker_offset = self.camera.lock_speaker_target()
            if speaker_offset:
                self.servos.track_face_offset(
                    speaker_offset[0], speaker_offset[1], duration_ms=500
                )

            # 4-QADAM: THINK & ROUTE (Direct)
            is_vision = self.router.is_vision_query(user_text)
            if is_vision:
                self.current_state = "VISION"
                logger.info(f"=== [4-QADAM: VISION SCANNING (Direct)] - «{user_text}» ===")
                self.eyes.set_emotion("wakeup")
                self._broadcast_ui_sync(
                    state="KAMERA SKANERLASH (VISION)",
                    screen_mode="vision_scanning",
                    payload={"text": "Kamera faollashtirildi. 1 soniyadan so'ng kadr olinadi..."},
                )
                time.sleep(1.0)
            else:
                self.current_state = "THINK"
                logger.info(f"=== [4-QADAM: THINK & ROUTE (Direct)] - «{user_text}» ===")
                self.eyes.set_emotion("think")
                self._broadcast_ui_sync(state="O'YLASH (THINK)", screen_mode="thinking")

            decision = self.router.route(user_text)

            # 5-QADAM: ACT & SPEAK
            self.current_state = "ACT_SPEAK"
            logger.info(f"=== [5-QADAM: ACT & SPEAK] Javob: «{decision['response_text']}» ===")

            self.eyes.set_emotion(decision.get("eye", "happy"))
            head_action = decision.get("head", "nod")
            self.servos.execute_gesture(head_action, wait_complete=False)

            screen_mode = decision.get("screen_mode", "speaking")
            payload = {
                "text": decision["response_text"],
                "image_base64": decision.get("extra_data", {}).get("image_base64"),
                "detected_objects": decision.get("extra_data", {}).get("detected_objects"),
            }
            self._broadcast_ui_sync(
                state="GAPIRMOQDA (SPEAKING)",
                screen_mode=screen_mode,
                payload=payload,
            )

            self.tts.speak(decision["response_text"], wait_complete=True)
            if is_vision:
                time.sleep(1.5)
            else:
                time.sleep(0.5)
            self._finish_and_return_to_idle()

        except Exception as e:
            logger.error(f"To'g'ridan-to'g'ri savol siklida xato: {e}", exc_info=True)
            self._finish_and_return_to_idle()
        finally:
            if self._cycle_lock.locked():
                self._cycle_lock.release()

    def _finish_and_return_to_idle(self):
        """6-QADAM: FINISH (Ishni yakunlash va xavfsiz IDLE holatga o'tish)."""
        self.current_state = "FINISH"
        logger.info("=== [6-QADAM: FINISH] ===")

        # Suhbatdosh nishonini bo'shatish (Unlock Target)
        self.camera.unlock_target()

        # Servolar xavfsiz joyga
        self.servos.home(duration_ms=750)
        self.eyes.set_emotion("idle")

        # 2 soniyadan so'ng ekranni prezentatsiyaga qaytarish
        time.sleep(1.5)

        self.current_state = "IDLE"
        self.wake_detector.resume()
        logger.info("=== [1-QADAM: IDLE - KUTISH REJIMI] ===")
        self._broadcast_ui_sync(
            state="KUTISH (IDLE)",
            screen_mode="idle_presentation",
            sensors=self.sensors.read_data(),
        )

    def start(self, loop: asyncio.AbstractEventLoop):
        """Butun tizimni ishga tushirish."""
        self._loop = loop
        self._is_running = True
        logger.info("Xorazmiy AI Robot ishga tushdi!")
        self.servos.home(duration_ms=800)
        self.eyes.set_emotion("idle")
        self.wake_detector.start_listening()
        self._broadcast_ui_sync(
            state="KUTISH (IDLE)",
            screen_mode="idle_presentation",
            sensors=self.sensors.read_data(),
        )

