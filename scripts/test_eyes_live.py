#!/usr/bin/env python3
"""
==============================================================================
🤖 XORAZMIY AI ROBOT - ESP32-S3 DualEye Jonli Test va Boshqaruv Dasturi
Vazifasi: Kompyuterga ulangan ko'z platasiga (COM7) buyruqlarni yuborish,
          barcha robot emotsiyalarini test qilish, gorizontal pirpirash va
          displey burilish burchagini (rotation) sinab ko'rish.
==============================================================================
"""

import sys
import time

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    print("Xatolik: pyserial kutubxonasi topilmadi. O'rnatish uchun: pip install pyserial")
    sys.exit(1)


def find_esp32_port() -> str:
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        if "303A" in (p.hwid or "") or "USB Serial" in (p.description or "") or p.device == "COM7":
            return p.device
    if ports:
        return ports[0].device
    return "COM7"


def main():
    target_port = find_esp32_port()
    print("=" * 65)
    print("🤖 XORAZMIY AI ROBOT - ESP32-S3 ROBOT KO'ZLARI TESTI")
    print("=" * 65)
    print(f" -> Tanlangan port: {target_port} (Baudrate: 115200)")

    try:
        ser = serial.Serial(target_port, 115200, timeout=1.0)
        time.sleep(1.0)
    except Exception as e:
        print(f"❌ Portga ulanib bo'lmadi ({target_port}): {e}")
        print("Iltimos, plata ulanganini va boshqa dastur portni band qilmaganini tekshiring.")
        return

    def send_cmd(cmd: str):
        payload = (cmd.strip() + "\n").encode("utf-8")
        ser.write(payload)
        ser.flush()
        print(f" -> [YUBORILDI]: '{cmd}'")

    print("\nANIMAТSIYALAR RO'YXATI:")
    print(" [1] - IDLE       (Sokin kutish, tirik nafas va tabiiy kiber nigoh)")
    print(" [2] - WAKEUP     ('Xorazmiy!' deganda yorqin uyg'onish chaqnashi)")
    print(" [3] - LISTEN     ('Labbay!' - diqqat bilan tinglash va neon aura)")
    print(" [4] - THINK      (O'ylash - iliq kahrabo/sariq nigoh yuqoriga qarash)")
    print(" [5] - HAPPY      (Tabassum - Eve/Wall-E uslubidagi quvnoq ^_^ yoy)")
    print(" [6] - LEFT       (Chapga qarash - inson tomon burilish)")
    print(" [7] - RIGHT      (O'ngga qarash - inson tomon burilish)")
    print(" [8] - BLINK      (Bir martalik gorizontal pirpirash —)")
    print(" [D] - DEMO       (Barcha animatsiyalarni navbatma-navbat avto-ko'rsatish)")
    print(" [S] - STOP       (Demo rejimini to'xtatish)")
    print(" [H] - BLINK HORIZ (Gorizontal chiziqqa pirpirash —)")
    print(" [V] - BLINK VERT  (Vertikal chiziqqa pirpirash |)")
    print(" [R] - ROTATE     (Displeyni burish: 0, 1, 2, 3)")
    print(" [Q] - Chiqish")
    print("=" * 65)

    current_rot = 0

    while True:
        try:
            choice = input("\n[KO'Z BUYRUG'I] > ").strip().lower()
            if not choice:
                continue

            if choice in ("q", "exit", "quit"):
                print("Dastur yakunlandi.")
                break

            elif choice in ("1", "idle"):
                send_cmd("idle")
            elif choice in ("2", "wakeup"):
                send_cmd("wakeup")
            elif choice in ("3", "listen"):
                send_cmd("listen")
            elif choice in ("4", "think"):
                send_cmd("think")
            elif choice in ("5", "happy"):
                send_cmd("happy")
            elif choice in ("6", "left"):
                send_cmd("left")
            elif choice in ("7", "right"):
                send_cmd("right")
            elif choice in ("8", "blink"):
                send_cmd("blink")
            elif choice in ("d", "demo"):
                send_cmd("demo")
            elif choice in ("s", "stop"):
                send_cmd("stop")
            elif choice in ("h", "horiz", "horizontal"):
                send_cmd("blink horiz")
            elif choice in ("v", "vert", "vertical"):
                send_cmd("blink vert")
            elif choice in ("r", "rotate"):
                current_rot = (current_rot + 1) % 4
                send_cmd(f"rotate {current_rot}")
            elif choice.startswith("rot"):
                send_cmd(choice)
            else:
                send_cmd(choice)

        except KeyboardInterrupt:
            print("\nDastur to'xtatildi.")
            break
        except Exception as e:
            print(f"Xatolik: {e}")
            break

    try:
        ser.close()
    except Exception:
        pass


if __name__ == "__main__":
    main()
