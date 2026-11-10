import asyncio
import logging
import sys
import threading
import time
import uvicorn

from core.config import settings
from core.state_machine import RobotStateMachine
from ui.app import app, set_robot_instance

# Loggerni chiroyli formatda sozlash
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s]: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("MAIN")


def run_interactive_cli(robot: RobotStateMachine):
    """Dasturchi uchun qulay terminal interfeysi.

    Robotni klaviaturadan turib ham to'liq test qilish imkonini beradi.
    Systemd xizmatida (fon/headless rejimida) avtomatik o'chadi.
    """
    if not sys.stdin or not sys.stdin.isatty():
        logger.info("Interaktiv terminal aniqlanmadi (fon/systemd rejim). CLI o'chirildi.")
        return

    time.sleep(2)  # Server ko'tarilishini kutish
    print("\n" + "=" * 60)
    print("🤖 XORAZMIY AI ROBOT - BOSHQARUV TERMINALI")
    print("=" * 60)
    print("Buyruqlar:")
    print("  'wake'           -> Uyg'otish kod so'zini yuborish (Xorazmiy!)")
    print("  'savol <matn>'   -> Savol berish (masalan: 'savol seni kim yasagan?')")
    print("  'head <nomi>'    -> Bosh harakatini test qilish (nod, tilt_curious, shake, look_around, home)")
    print("  'eye <nomi>'     -> Ko'zni test qilish (happy, think, wakeup, idle)")
    print("  'exit'           -> Dasturni to'xtatish")
    print("=" * 60 + "\n")

    while True:
        try:
            line = input("\n[XORAZMIY_CLI] > ").strip()
            if not line:
                continue

            if line.lower() == "exit":
                print("Dastur to'xtatilmoqda...")
                sys.exit(0)

            elif line.lower() == "wake":
                robot.wake_detector.trigger_wake()

            elif line.lower().startswith("savol "):
                q = line[6:].strip()
                # Simulyatsion ravishda to'g'ridan-to'g'ri router va muloqotni tekshirish
                print(f"Savol yuborildi: {q}")
                decision = robot.router.route(q)
                print(f"Javob: {decision['response_text']}")
                head_act = decision.get("head", "nod")
                print(f"Bosh harakati: {head_act}, Ko'z: {decision['eye']}")
                robot.eyes.set_emotion(decision.get("eye", "happy"))
                robot.servos.execute_gesture(head_act, wait_complete=False)
                robot.tts.speak(decision["response_text"], wait_complete=True)

            elif line.lower().startswith("head ") or line.lower().startswith("gesture "):
                cmd_parts = line.split(maxsplit=1)
                if len(cmd_parts) > 1:
                    robot.servos.execute_gesture(cmd_parts[1].strip())

            elif line.lower().startswith("eye "):
                e = line[4:].strip()
                robot.eyes.set_emotion(e)

            else:
                print("Noma'lum buyruq. Yordam uchun 'wake' yoki 'savol <matn>' deb yozing.")

        except (EOFError, KeyboardInterrupt):
            break
        except Exception as err:
            logger.error(f"CLI xatosi: {err}")


async def main():
    logger.info("Xorazmiy AI Robot ishga tushirilmoqda...")
    robot = RobotStateMachine()
    set_robot_instance(robot)

    # Web UI serverini ishga tushirish (FastAPI + Uvicorn)
    config = uvicorn.Config(
        app=app,
        host=settings.SCREEN_HOST,
        port=settings.SCREEN_PORT,
        log_level="warning",
    )
    server = uvicorn.Server(config)

    # Robot State Machine ni faollashtirish
    loop = asyncio.get_running_loop()
    robot.start(loop)

    # Terminal orqali boshqaruv oqimini ochish
    cli_thread = threading.Thread(target=run_interactive_cli, args=(robot,), daemon=True)
    cli_thread.start()

    logger.info("Ko'krak ekrani interfeysi ochildi: http://localhost:8080")
    await server.serve()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Dastur to'xtatildi.")

