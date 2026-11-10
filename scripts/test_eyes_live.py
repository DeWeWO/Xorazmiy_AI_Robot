#!/usr/bin/env python3
"""
==============================================================================
🤖 XORAZMIY AI ROBOT - ESP32-S3 DualEye Jonli Test va Demo Boshqaruvchisi
Vazifasi: Kompyuterga ulangan ko'z platasiga (COM7) turli emotsiyalarni yuborish,
          barcha animatsiyalarni ko'rish, gorizontal pirpirash va ekran burilishini
          real vaqtda sinab ko'rish.
==============================================================================
"""

import sys
import time

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    print("Xatolik: pyserial kutubxonasi topilmadi.")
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
    print("🤖 XORAZMIY AI ROBOT - ESP32-S3 KO'Z ANIMATSIYALARI TESTI")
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

    print("\nBUYRUQLAR RO'YXATI:")
    print(" [1] - WAKEUP (Uyg'onish chaqnashi)")
    print(" [2] - LISTEN (Tinglash diqqati va nafas oluvchi aura)")
    print(" [3] - THINK  (O'ylash va aylanuvchi Sci-Fi HUD orbita)")
    print(" [4] - HAPPY  (Kulgi ^_^)")
    print(" [5] - LEFT   (Chapga qarash)")
    print(" [6] - RIGHT  (O'ngga qarash)")
    print(" [7] - BLINK  (Bir martalik pirpirash)")
    print(" [8] - IDLE   (Sokin kutish va sakkadalar)")
    print(" [D] - DEMO   (Barcha animatsiyalarni navbat bilan avto-shou qilish)")
    print(" [H] - GORIZONTAL pirpirashga o'tkazish (Chap-O'ng)")
    print(" [V] - VERTIKAL pirpirashga o'tkazish (Yuqori-Past)")
    print(" [R] - ROTATE (Ekranni 90° ga burish: rotate 0, 1, 2, 3)")
    print(" [C] - STYLE CYBER (Futuristic AI kiber ko'z)")
    print(" [U] - STYLE HUMAN (Realistik inson ko'zi)")
    print(" [P] - STYLE PIXAR (Pixar robot ko'zi)")
    print(" [Q] - Chiqish")
    print("=" * 65)

    current_rot = 0

    while True:
        try:
            choice = input("\n[KO'Z BUYRUG'I] > ").strip().lower()
            if not choice:
                continue

            if choice == "q" or choice == "exit":
                print("Dastur yakunlandi.")
                break

            elif choice == "1" or choice == "wakeup":
                send_cmd("wakeup")
            elif choice == "2" or choice == "listen":
                send_cmd("listen")
            elif choice == "3" or choice == "think":
                send_cmd("think")
            elif choice == "4" or choice == "happy":
                send_cmd("happy")
            elif choice == "5" or choice == "left":
                send_cmd("left")
            elif choice == "6" or choice == "right":
                send_cmd("right")
            elif choice == "7" or choice == "blink":
                send_cmd("blink")
            elif choice == "8" or choice == "idle":
                send_cmd("idle")
            elif choice == "d" or choice == "demo":
                send_cmd("demo")
            elif choice == "h" or choice == "horiz":
                send_cmd("blink horiz")
            elif choice == "v" or choice == "vert":
                send_cmd("blink vert")
            elif choice == "r" or choice == "rotate":
                current_rot = (current_rot + 1) % 4
                send_cmd(f"rotate {current_rot}")
            elif choice == "c" or choice == "cyber":
                send_cmd("style cyber")
            elif choice == "u" or choice == "human":
                send_cmd("style human")
            elif choice == "p" or choice == "pixar":
                send_cmd("style pixar")
            else:
                # To'g'ridan-to'g'ri matnni jo'natish
                send_cmd(choice)

        except (KeyboardInterrupt, EOFError):
            break

    ser.close()


if __name__ == "__main__":
    main()
