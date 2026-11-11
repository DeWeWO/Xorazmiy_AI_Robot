"""XORAZMIY AI ROBOT - ASOSIY ORKESTRATOR (`main.py`)

ARCHITECTURE.md talablariga 100% muvofiq:
- Bluetooth Audio Engine (Continuous Keep-Alive + Single Persistent Mic Stream)
- Groq Whisper Turbo STT + Text-Level Echo Strip
- In-Memory TTS + Pre-Cached Audio (0.01s instant play)
- 4 yo'nalishli Intent Router (Vision, Sensor, Fixed, General Chat)
- ESP32 #1 Bridge (Bo'yin va Datchiklar) + Auto Gas Alert
- FastAPI + WebSocket Ko'krak Ekrani (Port 8080)
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import uvicorn

import config
from services.bt_audio_engine import BluetoothAudioEngine
from services.stt_service import STTService
from services.tts_service import TTSService
from services.camera_service import CameraService
from services.esp32_bridge import ESP32Bridge
from services.llm_vision_service import LLMVisionService
from services.intent_router import IntentRouter
from ui.server import app, manager, set_robot_orchestrator

# Loggerni sozlash
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s]: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("MAIN")


class RobotOrchestrator:
    """Xorazmiy AI Robotining barcha servislarini boshqaruvchi markaziy

    orkestrator.
    """

    def __init__(self):
        logger.info("🤖 Xorazmiy AI Robot tizimlari ishga tushirilmoqda...")
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self._is_running = True
        self.current_state = "IDLE"

        # 1. Asosiy servislarni initsializatsiya qilish
        self.bt_audio = BluetoothAudioEngine.get_instance()
        self.stt = STTService()
        self.tts = TTSService()
        self.camera = CameraService.get_instance()
        self.esp32 = ESP32Bridge.get_instance()
        self.llm = LLMVisionService()

        # Doimiy ochiq mikrofonda kalit so'z ("Xorazmiy") detektorini ulash
        self._initial_command: Optional[str] = None
        self.bt_audio.set_stt_service(self.stt)
        self.bt_audio.on_wake_detected = self.handle_mic_wake

        # 2. Intent Routerni ulash
        self.router = IntentRouter(
            tts=self.tts,
            camera=self.camera,
            esp32=self.esp32,
            llm=self.llm,
            ui_callback=self.broadcast_ui,
        )

        # 3. Is gazi avtomatik signalizatsiyasi (Auto-Alert)
        self.esp32.on_gas_alert = self.handle_gas_alert
        self._gas_alert_cooldown = 0.0

        # 4. Muloqotni boshlash trigger hodisasi
        self._wake_event = threading.Event()
        self._cycle_lock = threading.Lock()

        # ESP32 #2 (Ko'zlar) drayverini xavfsiz yuklash
        self.eyes = None
        try:
            from hardware.eyes_controller import EyesController
            self.eyes = EyesController()
            self.eyes.set_emotion("idle")
        except Exception:
            self.eyes = None

        # Ko'krak ekrani (HDMI Fullscreen Kiosk) jarayoni
        self._kiosk_proc: Optional[subprocess.Popen] = None

    def start(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop
        self._is_running = True

        # Telemetriya yangilash oqimi
        telemetry_t = threading.Thread(target=self._telemetry_sync_loop, daemon=True)
        telemetry_t.start()

        # Asosiy muloqot va nutq tinglash sikli
        dialog_t = threading.Thread(target=self._main_dialog_loop, daemon=True)
        dialog_t.start()

        # Ko'krak ekrani (Chromium Fullscreen Kiosk) oqimi
        kiosk_t = threading.Thread(target=self._launch_kiosk_worker, daemon=True)
        kiosk_t.start()

        logger.info("✅ Xorazmiy AI Robot barcha drayverlari va servislari tayyor!")

    def _launch_kiosk_worker(self):
        """HDMI monitorida ko'krak ekranini avtomatik to'liq ekranda ochish."""
        self._kiosk_proc = launch_kiosk_browser()

    def broadcast_ui(self, state: str, screen_mode: str, payload: dict):
        """Ko'krak ekraniga WebSocket orqali jonli ma'lumot uzatish."""
        if not self.loop or self.loop.is_closed():
            return
        sensor_data = self.esp32.get_sensor_data()
        msg = {
            "state": state,
            "screen_mode": screen_mode,
            "sensors": sensor_data,
            "payload": payload,
        }
        asyncio.run_coroutine_threadsafe(manager.broadcast(msg), self.loop)

    def _telemetry_sync_loop(self):
        """Fondagi oqim: Har 1.5 soniyada datchiklar va robot holatini ekranga

        uzatish.
        """
        while self._is_running:
            try:
                sensor_data = self.esp32.get_sensor_data()
                if self.loop and not self.loop.is_closed() and self.current_state == "IDLE":
                    msg = {
                        "state": "KUTISH (IDLE)",
                        "screen_mode": "idle_presentation",
                        "sensors": sensor_data,
                    }
                    asyncio.run_coroutine_threadsafe(manager.broadcast(msg), self.loop)
            except Exception as e:
                logger.debug(f"Telemetriya uzatishda xato: {e}")
            time.sleep(1.5)

    def handle_gas_alert(self, sensor_data: dict):
        """Is gazi aniqlanganda darhol ko'krak ekranida qizil animatsiya yoqish

        va ovozli signal berish.
        """
        now = time.time()
        if now - self._gas_alert_cooldown < 10.0:  # Har 10 soniyada ko'pi bilan 1 marta ogohlantirish
            return
        self._gas_alert_cooldown = now

        logger.warning(f"🚨 [XAVF] Is gazi aniqlandi: {sensor_data.get('gas_ppm')} PPM!")
        if self.eyes:
            self.eyes.set_emotion("think")

        self.broadcast_ui(
            state="🚨 GAZ TREVOGASI",
            screen_mode="weather_detail",
            payload={"text": "Havoda zararli is gazi aniqlandi!"},
        )
        # Ovozli ogohlantirish
        self.tts.speak_gas_alert(wait_complete=False)

    def handle_mic_wake(self, initial_cmd: Optional[str] = None):
        """Mikrofondan 'Xorazmiy' eshitilganda avtomatik chaqiriluvchi xabar."""
        self._initial_command = initial_cmd
        self.trigger_wake()

    def trigger_wake(self):
        """Robotni uyg'otish (Tugma, CLI yoki audio detektor orqali)."""
        logger.info("⚡ [TRIGGER] Robot uyg'otildi!")
        self._wake_event.set()

    def ask_question(self, query: str):
        """To'g'ridan-to'g'ri (UI yoki terminal orqali) savol berish."""
        with self._cycle_lock:
            self.bt_audio.pause_wake_listening()
            try:
                if self.eyes:
                    self.eyes.set_emotion("wakeup")
                self.router.route_and_execute(query)
                if self.eyes:
                    self.eyes.set_emotion("idle")
            finally:
                self.bt_audio.resume_wake_listening()

    def _main_dialog_loop(self):
        """ARCHITECTURE.md Section 3 va 5 ga muvofiq doimiy muloqot sikli."""
        while self._is_running:
            # 1. Uyg'onish hodisasini kutish (UI tugmasi, CLI yoki mikrofondan 'Xorazmiy')
            self._wake_event.wait(timeout=0.5)
            if not self._wake_event.is_set():
                continue

            self._wake_event.clear()
            with self._cycle_lock:
                self._run_single_interaction()

    def _run_single_interaction(self):
        """1 ta to'liq muloqot zanjiri."""
        try:
            self.bt_audio.pause_wake_listening()
            self.current_state = "WAKEUP"
            logger.info("=== [1-BOSQICH: WAKEUP & GREETING] ===")

            if self.eyes:
                self.eyes.set_emotion("wakeup")
            self.esp32.execute_gesture("nod")

            # Bir nafasda aytilgan buyruq bormi tekshirish (masalan: "Xorazmiy, oldingda nima bor?")
            cmd = getattr(self, "_initial_command", None)
            self._initial_command = None

            if cmd:
                logger.info(f"⚡ [INSTANT COMMAND]: Foydalanuvchi bir nafasda buyruq berdi: «{cmd}»")
                self.broadcast_ui(
                    state="UYG'ONISH (WAKEUP)",
                    screen_mode="wake_active",
                    payload={"text": f"Labbay! «{cmd}»"},
                )
                user_text = cmd
            else:
                self.broadcast_ui(
                    state="UYG'ONISH (WAKEUP)",
                    screen_mode="wake_active",
                    payload={"text": config.WAKE_REPLY_TEXT},
                )

                # Parallel: Ovozli salom ("Labbay, eshitaman!" 0.01s keshdan)
                # Shu soniyaning o'zidayoq mikrofon buyruqni yozishni boshlaydi (0ms kechikish!)
                threading.Thread(target=self.tts.speak_wakeup, args=(False,), daemon=True).start()

                # 2. Buyruqni doimiy ochiq mikrofondan olish (Rolling Ring Buffer + Dynamic VAD)
                self.current_state = "LISTEN"
                logger.info("=== [2-BOSQICH: LISTEN (Uzluksiz Mikrofon)] ===")
                self.broadcast_ui(state="TINGLASH (LISTEN)", screen_mode="listening", payload={})

                wav_io = self.bt_audio.start_command_recording()

                # 3. Groq Whisper Turbo orqali transkripsiya va Echo Strip
                user_text = self.stt.transcribe(wav_io)

            if not user_text:
                logger.info("Hech qanday gap eshitilmadi. Kutish rejimiga qaytiladi.")
                self.current_state = "IDLE"
                if self.eyes:
                    self.eyes.set_emotion("idle")
                self.esp32.execute_gesture("home")
                return

            # 4. Intent Router orqali 4 yo'nalishga yo'naltirish va bajarish
            self.current_state = "ROUTE_ACT"
            logger.info(f"=== [3-BOSQICH: ROUTE & ACT] «{user_text}» ===")
            self.router.route_and_execute(user_text)

            # Yakunlash va IDLE ga qaytish
            time.sleep(1.0)
            self.current_state = "IDLE"
            if self.eyes:
                self.eyes.set_emotion("idle")
            self.esp32.execute_gesture("home")
            logger.info("=== Muloqot yakunlandi (IDLE rejimiga qaytildi) ===")

        except Exception as e:
            logger.error(f"Muloqot siklida kutilmagan xato: {e}", exc_info=True)
            self.current_state = "IDLE"
            if self.eyes:
                self.eyes.set_emotion("idle")
            self.esp32.execute_gesture("home")
        finally:
            self.bt_audio.resume_wake_listening()


    def stop(self):
        """Barcha apparat, drayver va oqimlarni darhol va xavfsiz to'xtatish."""
        self._is_running = False
        self._wake_event.set()

        if self.eyes:
            try:
                self.eyes.set_emotion("idle")
                self.eyes.close()
            except Exception:
                pass

        if self.camera:
            try:
                self.camera.release()
            except Exception:
                pass

        if self.esp32:
            try:
                self.esp32.close()
            except Exception:
                pass

        if self.bt_audio:
            try:
                self.bt_audio.close()
            except Exception:
                pass

        if self._kiosk_proc:
            try:
                self._kiosk_proc.terminate()
            except Exception:
                pass
            self._kiosk_proc = None

        logger.info("🛑 Barcha resurslar xavfsiz tozalandi.")


def launch_kiosk_browser() -> Optional[subprocess.Popen]:
    """Ko'krak ekrani interfeysini HDMI monitorida avtomatik Fullscreen Kiosk rejimida ochish."""
    if not getattr(config, "AUTO_LAUNCH_KIOSK", True):
        return None

    if os.name == "nt":
        return None

    url = f"http://127.0.0.1:{config.SCREEN_PORT}/health"
    # Server to'liq yuklanguncha kutish (maksimal 20 soniya)
    for _ in range(40):
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=0.5) as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.5)

    env = os.environ.copy()
    if "DISPLAY" not in env and "WAYLAND_DISPLAY" not in env:
        env["DISPLAY"] = ":0"
    if "XDG_RUNTIME_DIR" not in env:
        uid = os.getuid() if hasattr(os, "getuid") else 1000
        env["XDG_RUNTIME_DIR"] = f"/run/user/{uid}"

    browser = shutil.which("chromium-browser") or shutil.which("chromium")
    if not browser:
        logger.info("ℹ️ [KIOSK] Chromium brauzeri topilmadi (sudo apt install chromium-browser).")
        return None

    try:
        pg = subprocess.check_output(["pgrep", "-f", f":{config.SCREEN_PORT}"], text=True)
        if pg.strip():
            logger.info("🖥️ [KIOSK] Ko'krak ekrani brauzeri allaqachon ishlab turibdi.")
            return None
    except Exception:
        pass

    extra_flags = []
    if env.get("WAYLAND_DISPLAY"):
        extra_flags.extend(["--enable-features=UseOzonePlatform", "--ozone-platform=wayland"])

    cmd = [
        browser,
        "--kiosk",
        "--noerrdialogs",
        "--disable-infobars",
        "--no-first-run",
        "--check-for-update-interval=31536000",
        "--disable-session-crashed-bubble",
        "--disable-features=Translate",
        "--overscroll-history-navigation=0",
        "--window-position=0,0",
        *extra_flags,
        f"http://127.0.0.1:{config.SCREEN_PORT}",
    ]

    try:
        proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info(f"🖥️ [KIOSK] Ko'krak ekrani (Chromium Fullscreen) muvaffaqiyatli ochildi (PID: {proc.pid})!")
        return proc
    except Exception as e:
        logger.warning(f"Kiosk brauzerni ochishda ogohlantirish: {e}")
        return None


def run_servo_calibration_cli(esp32: ESP32Bridge):
    """Terminal orqali bo'yin servolarini parallel boshqarish, MIN/MAX/HOME burchaklarini
    topish va ularni bir umrga 'config/servo_calibration.json' ga qotirish.
    """
    cur_pan = esp32.current_pan
    cur_tilt = esp32.current_tilt
    pan_min = esp32.pan_min
    pan_max = esp32.pan_max
    pan_home = esp32.pan_home
    tilt_min = esp32.tilt_min
    tilt_max = esp32.tilt_max
    tilt_home = esp32.tilt_home

    print("\n" + "=" * 68)
    print("🤖 XORAZMIY AI - BO'YIN SERVOSI PARALLEL KALIBROVKA VA QOTIRISH")
    print("=" * 68)
    print("📊 AMALDAGI CHEGARALAR:")
    print(f"  PAN  (Gorizontal) : Min={pan_min}°, Home={pan_home}°, Max={pan_max}° (Hozir: {cur_pan}°)")
    print(f"  TILT (Vertikal)   : Min={tilt_min}°, Home={tilt_home}°, Max={tilt_max}° (Hozir: {cur_tilt}°)")
    print("-" * 68)
    print("🕹️  HARAKAT BUYRUQLARI:")
    print("  'pan <gradus>'       -> masalan: 'pan 90', 'pan +5', 'pan -5'")
    print("  'tilt <gradus>'      -> masalan: 'tilt 90', 'tilt +5', 'tilt -5'")
    print("  'move <pan> <tilt>'  -> Ikkala servoni PARALLEL burish (masalan: 'move 90 100')")
    print("  'sweep'              -> Min va Max oraliqda silliq parallel sinov")
    print("  'home'               -> Markazga qaytish")
    print("-" * 68)
    print("📌 CHEGARALARNI SOZLASH:")
    print("  'set pan_min'        -> Hozirgi burchakni Pan MIN (eng chap) deb belgilash")
    print("  'set pan_max'        -> Hozirgi burchakni Pan MAX (eng o'ng) deb belgilash")
    print("  'set pan_home'       -> Hozirgi burchakni Pan HOME (markaz) deb belgilash")
    print("  'set tilt_min'       -> Hozirgi burchakni Tilt MIN (eng past) deb belgilash")
    print("  'set tilt_max'       -> Hozirgi burchakni Tilt MAX (eng tepa) deb belgilash")
    print("  'set tilt_home'      -> Hozirgi burchakni Tilt HOME (markaz) deb belgilash")
    print("-" * 68)
    print("💾 SAQLASH VA CHIQISH:")
    print("  'save' (yoki 'qotir') -> Chegaralarni faylga saqlash va ESP32 ga qotirish")
    print("  'exit' (yoki 'q')     -> Kalibrovkadan chiqish")
    print("=" * 68)

    while True:
        try:
            line = input(f"\n[CALIB: Pan={cur_pan}° Tilt={cur_tilt}°] > ").strip().lower()
            if not line:
                continue
            if line in ("exit", "q", "chiqish"):
                esp32.set_neck_angles(pan_home, tilt_home)
                print("⬅️ Kalibrovkadan chiqildi. Servolar markazga qaytarildi.\n")
                break

            elif line == "home":
                cur_pan = pan_home
                cur_tilt = tilt_home
                esp32.set_neck_angles(cur_pan, cur_tilt, clamp=False)
                print(f"🏠 Markazga (Home) qaytildi: Pan={cur_pan}°, Tilt={cur_tilt}°")

            elif line == "sweep":
                print("🔄 Min va Max oraliqda parallel silliq sinov o'tkazilmoqda...")
                esp32.parallel_sweep()
                cur_pan = esp32.pan_home
                cur_tilt = esp32.tilt_home
                print("✅ Parallel sinov yakunlandi.")

            elif line.startswith("pan"):
                arg = line[3:].strip()
                if arg.startswith("+"):
                    cur_pan = min(180, cur_pan + int(arg[1:] or 1))
                elif arg.startswith("-"):
                    cur_pan = max(0, cur_pan - int(arg[1:] or 1))
                elif arg.isdigit():
                    cur_pan = max(0, min(180, int(arg)))
                else:
                    print("⚠️ Noto'g'ri qiymat. Masalan: 'pan 90' yoki 'pan +5'")
                    continue
                esp32.set_neck_angles(cur_pan, cur_tilt, clamp=False)
                print(f"👉 Pan = {cur_pan}°")

            elif line.startswith("tilt"):
                arg = line[4:].strip()
                if arg.startswith("+"):
                    cur_tilt = min(180, cur_tilt + int(arg[1:] or 1))
                elif arg.startswith("-"):
                    cur_tilt = max(0, cur_tilt - int(arg[1:] or 1))
                elif arg.isdigit():
                    cur_tilt = max(0, min(180, int(arg)))
                else:
                    print("⚠️ Noto'g'ri qiymat. Masalan: 'tilt 90' yoki 'tilt +5'")
                    continue
                esp32.set_neck_angles(cur_pan, cur_tilt, clamp=False)
                print(f"👆 Tilt = {cur_tilt}°")

            elif line.startswith("move "):
                parts = line[5:].split()
                if len(parts) >= 2:
                    try:
                        p_val = int(parts[0])
                        t_val = int(parts[1])
                        cur_pan = max(0, min(180, p_val))
                        cur_tilt = max(0, min(180, t_val))
                        esp32.set_neck_angles(cur_pan, cur_tilt, clamp=False)
                        print(f"🚀 Parallel burildi: Pan={cur_pan}°, Tilt={cur_tilt}°")
                    except ValueError:
                        print("⚠️ Raqam kiritilishi kerak. Masalan: 'move 90 100'")
                else:
                    print("⚠️ Noto'g'ri format. Masalan: 'move 90 100'")

            elif line == "set pan_min":
                pan_min = cur_pan
                print(f"📌 Pan MIN = {pan_min}° qilib belgilandi.")
            elif line == "set pan_max":
                pan_max = cur_pan
                print(f"📌 Pan MAX = {pan_max}° qilib belgilandi.")
            elif line == "set pan_home":
                pan_home = cur_pan
                print(f"📌 Pan HOME = {pan_home}° qilib belgilandi.")
            elif line == "set tilt_min":
                tilt_min = cur_tilt
                print(f"📌 Tilt MIN = {tilt_min}° qilib belgilandi.")
            elif line == "set tilt_max":
                tilt_max = cur_tilt
                print(f"📌 Tilt MAX = {tilt_max}° qilib belgilandi.")
            elif line == "set tilt_home":
                tilt_home = cur_tilt
                print(f"📌 Tilt HOME = {tilt_home}° qilib belgilandi.")

            elif line in ("save", "qotir", "saqlash"):
                if pan_min >= pan_max:
                    print("❌ Xato: pan_min pan_max dan kichik bo'lishi kerak!")
                    continue
                if tilt_min >= tilt_max:
                    print("❌ Xato: tilt_min tilt_max dan kichik bo'lishi kerak!")
                    continue
                ok = esp32.save_calibration(
                    pan_min=pan_min, pan_max=pan_max, pan_home=pan_home,
                    tilt_min=tilt_min, tilt_max=tilt_max, tilt_home=tilt_home
                )
                if ok:
                    print("🎉 [MUVAFFAQIYAT] Barcha chegaralar 'config/servo_calibration.json' ga saqlandi va ESP32 apparatiga qotirildi!")
                else:
                    print("❌ Saqlashda xatolik yuz berdi.")
            else:
                print("❓ Noma'lum buyruq. 'save', 'sweep', 'pan <gradus>', 'set pan_min', 'exit' kabi buyruqlarni kiriting.")
        except Exception as e:
            print(f"Xatolik: {e}")


def run_interactive_cli(robot: RobotOrchestrator):
    """Terminal orqali interaktiv boshqaruv va test qilish."""
    if not sys.stdin or not sys.stdin.isatty():
        return

    time.sleep(2)
    print("\n" + "=" * 60)
    print("🤖 XORAZMIY AI ROBOT - ASOSIY BOSHQARUV TERMINALI")
    print("=" * 60)
    print("Buyruqlar:")
    print("  'wake'           -> Robotni uyg'otish (Xorazmiy!)")
    print("  'savol <matn>'   -> Savol berish (masalan: 'savol oldingda nima bor?')")
    print("  'gesture <nomi>' -> Bosh harakati (nod, tilt_curious, shake, home, sweep)")
    print("  'sensors'        -> Datchiklar holatini ko'rish")
    print("  'calibrate'      -> Bo'yin servolarini parallel kalibrovka qilish va qotirish")
    print("  'exit' yoki Ctrl+C -> Dasturni darhol to'xtatish")
    print("=" * 60 + "\n")

    while robot._is_running:
        try:
            line = input("\n[XORAZMIY_CLI] > ").strip()
            if not line:
                continue
            if line.lower() == "exit":
                print("\n🛑 Dastur to'xtatilmoqda...")
                robot.stop()
                os._exit(0)
            elif line.lower() in ["wake", "xorazmiy", "xarazmiy", "harazmiy", "horazmiy"]:
                robot.trigger_wake()
            elif line.lower() in ["sensors", "sensor", "datchik"]:
                data = robot.esp32.get_sensor_data()
                print(f"Datchiklar: Harorat={data.get('temp')}°C, Namlik={data.get('hum')}%, Gaz={data.get('gas_ppm')} PPM (Detected: {data.get('gas_detected')})")
            elif line.lower() in ["calibrate", "calib", "sozlash", "servo"]:
                run_servo_calibration_cli(robot.esp32)
            elif line.lower().startswith("savol "):
                q = line[6:].strip()
                robot.ask_question(q)
            elif line.lower().startswith("gesture ") or line.lower().startswith("head "):
                cmd_parts = line.split(maxsplit=1)
                if len(cmd_parts) > 1:
                    robot.esp32.execute_gesture(cmd_parts[1].strip())
            else:
                # To'g'ridan-to'g'ri berilgan savol deb qabul qilish
                print(f"Savol qabul qilindi: «{line}»")
                robot.ask_question(line)
        except (EOFError, KeyboardInterrupt):
            print("\n🛑 Dastur to'xtatilmoqda (Ctrl+C)...")
            robot.stop()
            os._exit(0)
        except Exception as e:
            logger.error(f"CLI xatosi: {e}")


async def main():
    logger.info("Xorazmiy AI Robot ishga tushirilmoqda (ARCHITECTURE.md Standard)...")
    robot = RobotOrchestrator()
    set_robot_orchestrator(robot)

    # Ctrl+C va SIGINT/SIGTERM signallarini darhol ushlash
    import signal

    def _fast_shutdown(sig, frame):
        print("\n🛑 Dastur to'xtatilmoqda (Ctrl+C)...")
        robot.stop()
        os._exit(0)

    try:
        signal.signal(signal.SIGINT, _fast_shutdown)
        signal.signal(signal.SIGTERM, _fast_shutdown)
    except Exception:
        pass

    # Web UI serverini sozlash
    server_config = uvicorn.Config(
        app=app,
        host=config.SCREEN_HOST,
        port=config.SCREEN_PORT,
        log_level="warning",
    )
    server = uvicorn.Server(server_config)

    # Robotni ishga tushirish
    loop = asyncio.get_running_loop()
    robot.start(loop)

    # Interaktiv CLI ni ochish
    cli_thread = threading.Thread(target=run_interactive_cli, args=(robot,), daemon=True)
    cli_thread.start()

    logger.info(f"🌐 Ko'krak ekrani interfeysi: http://localhost:{config.SCREEN_PORT}")
    try:
        await server.serve()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        robot.stop()
        os._exit(0)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        os._exit(0)
