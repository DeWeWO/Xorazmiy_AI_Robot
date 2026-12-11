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
from contextlib import contextmanager
import logging
import os
import re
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

_is_shutting_down = False
_orchestrator: Optional[RobotOrchestrator] = None
_instance_lock_file = None


def acquire_single_instance_lock():
    """Prevent systemd, labwc, and manual launches from opening hardware twice."""
    global _instance_lock_file
    if os.name == "nt":
        return

    import fcntl

    uid = os.getuid()
    runtime_dir = f"/run/user/{uid}"
    if not os.path.isdir(runtime_dir):
        runtime_dir = "/tmp"
    lock_path = os.path.join(runtime_dir, f"xorazmiy-ai-robot-{uid}.lock")
    lock_file = open(lock_path, "w", encoding="utf-8")
    try:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        logger.error("Xorazmiy AI Robot boshqa jarayonda ishlab turibdi; ikkinchi nusxa ochilmadi.")
        lock_file.close()
        raise SystemExit(0)
    _instance_lock_file = lock_file


def emergency_shutdown(sig=None, frame=None):
    """Ctrl+C / SIGINT yoki exit buyrug'i berilganda tizimni DARHOL va qat'iy to'xtatish."""
    global _is_shutting_down
    if _is_shutting_down:
        os._exit(0)
    _is_shutting_down = True

    sys.stderr.write("\n🛑 [STOP] Ctrl+C / SIGINT qabul qilindi. Dastur darhol to'xtatilmoqda...\n")
    sys.stderr.flush()

    # 1. Kiosk brauzerni tez o'chirish
    try:
        if os.name != "nt":
            subprocess.run(
                ["pkill", "-9", "-f", f":{config.SCREEN_PORT}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    except Exception:
        pass

    # 2. Asosiy drayver va apparat resurslarini tozalash (0.4s limit)
    try:
        if _orchestrator:
            _orchestrator.stop()
    except Exception:
        pass
    finally:
        os._exit(0)


import signal
try:
    signal.signal(signal.SIGINT, emergency_shutdown)
    signal.signal(signal.SIGTERM, emergency_shutdown)
except Exception:
    pass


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

        # ESP32 #2 (Ko'zlar) drayverini xavfsiz yuklash (Routerdan oldin)
        self.eyes = None
        try:
            from hardware.eyes_controller import EyesController
            self.eyes = EyesController()
            self.eyes.set_emotion("idle")
        except Exception as e:
            logger.info(f"Ko'z drayverini yuklashda bildirishnoma: {e}")
            self.eyes = None

        # Doimiy ochiq mikrofonda kalit so'z ("Xorazmiy") detektorini ulash
        self._initial_command: Optional[str] = None
        self.bt_audio.set_stt_service(self.stt)
        self.bt_audio.on_wake_detected = self.handle_mic_wake

        # 2. Intent Routerni ulash (ESP32 ko'z drayveri bilan birga)
        self.router = IntentRouter(
            tts=self.tts,
            camera=self.camera,
            esp32=self.esp32,
            llm=self.llm,
            ui_callback=self.broadcast_ui,
            eyes=self.eyes,
        )

        # 3. Is gazi avtomatik signalizatsiyasi (Auto-Alert)
        self.esp32.on_gas_alert = self.handle_gas_alert
        self._gas_alert_cooldown = 0.0

        # 4. Muloqotni boshlash trigger hodisasi
        self._wake_event = threading.Event()
        self._cycle_lock = threading.Lock()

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
            if not self._is_running:
                break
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

                # Foydalanuvchi talabiga muvofiq: Uyg'onganda ortiqcha signal yoki shovqin chiqarilmaydi!
                # Mikrofon darhol suhbatdoshni toza tinglashga o'tadi (0ms kechikish, signal shovqinisiz)

                # 2. Buyruqni doimiy ochiq mikrofondan olish (Rolling Ring Buffer + Dynamic VAD)
                self.current_state = "LISTEN"
                logger.info("=== [2-BOSQICH: LISTEN (Uzluksiz Mikrofon)] ===")
                self.broadcast_ui(state="TINGLASH (LISTEN)", screen_mode="listening", payload={})
                if self.eyes:
                    self.eyes.set_emotion("listen")

                wav_io = self.bt_audio.start_command_recording()

                # 3. Groq Whisper Turbo orqali transkripsiya va Echo Strip
                if self.eyes:
                    self.eyes.set_emotion("think")
                user_text = self.stt.transcribe(wav_io)

            if not user_text:
                logger.info("Hech qanday gap eshitilmadi. Kutish rejimiga qaytiladi.")
                self.current_state = "IDLE"
                if self.eyes:
                    self.eyes.set_emotion("idle")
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
            logger.info("=== Muloqot yakunlandi (IDLE rejimiga qaytildi) ===")

        except Exception as e:
            logger.error(f"Muloqot siklida kutilmagan xato: {e}", exc_info=True)
            self.current_state = "IDLE"
            if self.eyes:
                self.eyes.set_emotion("idle")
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


def _active_display_size(env: dict) -> Optional[tuple[int, int]]:
    """Return the active display size in logical pixels when it can be detected."""
    wlr_randr = shutil.which("wlr-randr") if env.get("WAYLAND_DISPLAY") else None
    if wlr_randr:
        try:
            output = subprocess.check_output(
                [wlr_randr], env=env, text=True, stderr=subprocess.DEVNULL, timeout=3
            )
            blocks = []
            block = []
            for line in output.splitlines():
                if line and not line[0].isspace():
                    if block:
                        blocks.append("\n".join(block))
                    block = [line]
                elif block:
                    block.append(line)
            if block:
                blocks.append("\n".join(block))

            for block in blocks:
                mode = re.search(
                    r"^\s*(\d+)x(\d+)\s+px,[^\n]*\bcurrent\b", block, re.MULTILINE
                )
                if not mode:
                    continue
                scale_match = re.search(r"^\s*Scale:\s*([0-9.]+)", block, re.MULTILINE)
                scale = float(scale_match.group(1)) if scale_match else 1.0
                if scale <= 0:
                    scale = 1.0
                return round(int(mode.group(1)) / scale), round(int(mode.group(2)) / scale)
        except (OSError, subprocess.SubprocessError, ValueError):
            pass

    xrandr = shutil.which("xrandr") if env.get("DISPLAY") else None
    if xrandr:
        try:
            output = subprocess.check_output(
                [xrandr, "--current"], env=env, text=True, stderr=subprocess.DEVNULL, timeout=3
            )
            mode = re.search(
                r"^\S+\s+connected(?:\s+primary)?\s+(\d+)x(\d+)\+\d+\+\d+",
                output,
                re.MULTILINE,
            )
            if mode:
                return int(mode.group(1)), int(mode.group(2))
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    return None


def _panel_height() -> int:
    """Raspberry Pi wf-panel-pi uses icon_size + 4 logical pixels for its taskbar."""
    icon_size = 32
    panel_config = os.path.expanduser("~/.config/wf-panel-pi/wf-panel-pi.ini")
    try:
        in_panel_section = False
        with open(panel_config, encoding="utf-8") as config_file:
            for line in config_file:
                section = re.match(r"\s*\[([^]]+)\]", line)
                if section:
                    in_panel_section = section.group(1).strip().lower() == "panel"
                    continue
                if in_panel_section:
                    size = re.match(r"\s*icon_size\s*=\s*(\d+)", line)
                    if size:
                        icon_size = int(size.group(1))
                        break
    except OSError:
        pass
    return icon_size + 4


def launch_kiosk_browser() -> Optional[subprocess.Popen]:
    """Open the dashboard across the display work area while keeping the panel visible."""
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
    if "XDG_RUNTIME_DIR" not in env:
        uid = os.getuid() if hasattr(os, "getuid") else 1000
        env["XDG_RUNTIME_DIR"] = f"/run/user/{uid}"

    # Wayland mavjudligini tekshirish
    if "WAYLAND_DISPLAY" not in env:
        r_dir = env["XDG_RUNTIME_DIR"]
        if os.path.exists(f"{r_dir}/wayland-0"):
            env["WAYLAND_DISPLAY"] = "wayland-0"
        elif os.path.exists(f"{r_dir}/wayland-1"):
            env["WAYLAND_DISPLAY"] = "wayland-1"

    if env.get("WAYLAND_DISPLAY"):
        env.pop("DISPLAY", None)
    elif "DISPLAY" not in env:
        env["DISPLAY"] = ":0"

    browser = shutil.which("chromium-browser") or shutil.which("chromium")
    if not browser:
        logger.info("ℹ️ [KIOSK] Chromium brauzeri topilmadi (sudo apt install chromium-browser).")
        return None

    try:
        pg = subprocess.check_output(["pgrep", "-f", f"chromium.*:{config.SCREEN_PORT}"], text=True)
        if pg.strip():
            logger.info("🖥️ [KIOSK] Ko'krak ekrani brauzeri allaqachon ishlab turibdi.")
            return None
    except Exception:
        pass

    extra_flags = [
        "--disable-cache",
        "--disk-cache-size=1",
        "--media-cache-size=1",
        "--password-store=basic",
        "--disable-translate",
        "--user-data-dir=" + os.path.join(
            os.path.expanduser("~"), ".local", "share", "xorazmiy-ai-kiosk"
        ),
    ]
    if env.get("WAYLAND_DISPLAY"):
        extra_flags.extend(["--enable-features=UseOzonePlatform", "--ozone-platform=wayland"])

    display_size = _active_display_size(env)
    if display_size:
        display_width, display_height = display_size
        panel_height = _panel_height()
        window_height = max(1, display_height - panel_height)
        extra_flags.append(f"--window-size={display_width},{window_height}")
        logger.info(
            "🖥️ [KIOSK] Display o'lchami aniqlandi: %sx%s (panel uchun %s px joy qoldirildi).",
            display_width,
            display_height,
            panel_height,
        )
    else:
        extra_flags.append("--start-maximized")
        logger.warning("[KIOSK] Display o'lchami olinmadi; Chromium maximize rejimida ochiladi.")

    cmd = [
        browser,
        f"--app=http://127.0.0.1:{config.SCREEN_PORT}",
        "--noerrdialogs",
        "--disable-infobars",
        "--no-first-run",
        "--check-for-update-interval=31536000",
        "--disable-session-crashed-bubble",
        "--disable-features=Translate",
        "--overscroll-history-navigation=0",
        "--window-position=0,0",
        *extra_flags,
    ]

    try:
        os.makedirs("logs", exist_ok=True)
        kiosk_log = open("logs/kiosk.log", "a", encoding="utf-8")
        proc = subprocess.Popen(cmd, env=env, stdout=kiosk_log, stderr=kiosk_log)
        logger.info(f"🖥️ [KIOSK] Ko'krak ekrani (Chromium) muvaffaqiyatli ochildi (PID: {proc.pid})!")
        return proc
    except Exception as e:
        logger.warning(f"Kiosk brauzerni ochishda ogohlantirish: {e}")
        return None


class RobotUvicornServer(uvicorn.Server):
    """Leave SIGINT/SIGTERM handling to emergency_shutdown()."""

    @contextmanager
    def capture_signals(self):
        yield


def run_interactive_cli(robot: RobotOrchestrator):
    """Terminal orqali interaktiv boshqaruv va test qilish."""
    if not sys.stdin or not sys.stdin.isatty():
        return

    time.sleep(1.5)
    print("\n" + "=" * 60)
    print("🤖 XORAZMIY AI ROBOT - ASOSIY BOSHQARUV TERMINALI")
    print("=" * 60)
    print("Buyruqlar:")
    print("  'wake'           -> Robotni uyg'otish (Xorazmiy!)")
    print("  'savol <matn>'   -> Savol berish (masalan: 'savol oldingda nima bor?')")
    print("  'sensors'        -> Datchiklar holatini ko'rish (Harorat, Namlik, Gaz)")
    print("  'exit' yoki Ctrl+C -> Dasturni darhol to'xtatish")
    print("=" * 60 + "\n")

    while robot._is_running and not _is_shutting_down:
        try:
            line = input("[XORAZMIY_CLI] > ").strip()
            if not line:
                continue
            if line.lower() in ["exit", "quit", "q", "stop"]:
                emergency_shutdown()
            elif line.lower() in ["wake", "xorazmiy", "xarazmiy", "harazmiy", "horazmiy"]:
                robot.trigger_wake()
            elif line.lower() in ["sensors", "sensor", "datchik"]:
                data = robot.esp32.get_sensor_data()
                print(f"Datchiklar: Harorat={data.get('temp')}°C, Namlik={data.get('hum')}%, Gaz={data.get('gas_ppm')} PPM (Detected: {data.get('gas_detected')})")
            elif line.lower().startswith("savol "):
                q = line[6:].strip()
                robot.ask_question(q)
            else:
                # To'g'ridan-to'g'ri berilgan savol deb qabul qilish
                print(f"Savol qabul qilindi: «{line}»")
                robot.ask_question(line)
        except (KeyboardInterrupt, EOFError):
            emergency_shutdown()
        except Exception as e:
            if _is_shutting_down:
                break
            logger.error(f"CLI xatosi: {e}")


async def main():
    global _orchestrator
    logger.info("Xorazmiy AI Robot ishga tushirilmoqda (ARCHITECTURE.md Standard)...")
    robot = RobotOrchestrator()
    _orchestrator = robot
    set_robot_orchestrator(robot)

    # Web UI serverini sozlash
    server_config = uvicorn.Config(
        app=app,
        host=config.SCREEN_HOST,
        port=config.SCREEN_PORT,
        log_level="warning",
    )
    server = RobotUvicornServer(server_config)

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
        emergency_shutdown()
    except Exception as e:
        logger.error(f"❌ [SERVER XATOSI]: Web server ishga tushishida xatolik: {e}")
        emergency_shutdown()
    finally:
        emergency_shutdown()


if __name__ == "__main__":
    acquire_single_instance_lock()
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        emergency_shutdown()
    except Exception as e:
        logger.exception(f"❌ [KRITIK XATOLIK]: Dastur to'xtadi: {e}")
        emergency_shutdown()
    finally:
        os._exit(0)
