#!/usr/bin/env python3
"""
==============================================================================
🤖 XORAZMIY AI ROBOT - BO'YIN SERVOSI PARALLEL KALIBROVKA VA QOTIRISH DASTURI
==============================================================================
Ushbu skript klaviaturadagi ko'rsatkich (strelka) tugmalari orqali:
  - Pan (gorizontal chap/o'ng) va Tilt (vertikal yuqori/past) servolarini
    bir vaqtda (parallel) boshqarish;
  - Servolarning aniq mexanik koordinatalarini (MIN, MAX, HOME) aniqlash;
  - Va ularni robot_config.json ga bir umrga QOTIRIB (saqlab) qo'yish
  imkonini beradi.

Cross-Platform: Windows va Raspberry Pi (Linux) da bir xil ishlaydi.
==============================================================================
"""

import json
import os
import shutil
import sys
import time

# Loyiha ildiz katalogini ulash
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, BASE_DIR)

from hardware.servo_controller import ServoController

CONFIG_PATH = os.path.join(BASE_DIR, "config", "robot_config.json")


class KeyboardController:
    """Windows va Linux (Raspberry Pi) uchun klaviatura tugmalarini
    Enter bosmasdan to'g'ridan-to'g'ri (real-time) o'quvchi klass.
    """

    def __init__(self):
        self.is_windows = os.name == "nt"
        if not self.is_windows:
            import select
            import termios
            import tty

            self.select = select
            self.termios = termios
            self.tty = tty

    def get_key(self) -> str:
        if self.is_windows:
            import msvcrt

            if not msvcrt.kbhit():
                time.sleep(0.02)
                return ""
            ch = msvcrt.getch()
            # Strelkalar va maxsus tugmalar
            if ch in (b"\x00", b"\xe0"):
                ch2 = msvcrt.getch()
                if ch2 == b"H":
                    return "UP"
                elif ch2 == b"P":
                    return "DOWN"
                elif ch2 == b"K":
                    return "LEFT"
                elif ch2 == b"M":
                    return "RIGHT"
                return "SPECIAL"
            elif ch == b"\x1b":
                return "ESC"
            elif ch in (b"\r", b"\n"):
                return "ENTER"
            elif ch == b" ":
                return "SPACE"
            else:
                try:
                    return ch.decode("utf-8").lower()
                except Exception:
                    return ""
        else:
            fd = sys.stdin.fileno()
            old_settings = self.termios.tcgetattr(fd)
            try:
                self.tty.setraw(fd)
                rlist, _, _ = self.select.select([sys.stdin], [], [], 0.05)
                if not rlist:
                    return ""
                ch = sys.stdin.read(1)
                if ch == "\x1b":
                    rlist2, _, _ = self.select.select([sys.stdin], [], [], 0.04)
                    if rlist2:
                        ch2 = sys.stdin.read(1)
                        if ch2 == "[":
                            ch3 = sys.stdin.read(1)
                            if ch3 == "A":
                                return "UP"
                            elif ch3 == "B":
                                return "DOWN"
                            elif ch3 == "C":
                                return "RIGHT"
                            elif ch3 == "D":
                                return "LEFT"
                    return "ESC"
                elif ch in ("\r", "\n"):
                    return "ENTER"
                elif ch == " ":
                    return "SPACE"
                else:
                    return ch.lower()
            finally:
                self.termios.tcsetattr(fd, self.termios.TCSADRAIN, old_settings)


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def draw_bar(val: float, min_val: float = 0, max_val: float = 180, width: int = 30) -> str:
    """Burchak qiymatini vizual chiziq ko'rinishida chiqarish."""
    ratio = max(0.0, min(1.0, (val - min_val) / (max_val - min_val)))
    pos = int(ratio * (width - 1))
    bar = ["-"] * width
    bar[pos] = "█"
    return "[" + "".join(bar) + "]"


def run_calibration():
    controller = ServoController(CONFIG_PATH)
    kb = KeyboardController()

    # Boshlang'ich konfiguratsiyadan chegaralar va home qiymatlarini olish
    limits = controller.limits.copy()
    pan_lim = limits.get("neck_pan", {"min": 20, "max": 160, "home": 90})
    tilt_lim = limits.get("neck_tilt", {"min": 40, "max": 140, "home": 90})

    cur_pan = float(pan_lim.get("home", 90))
    cur_tilt = float(tilt_lim.get("home", 90))

    step_sizes = [1.0, 2.0, 5.0, 10.0]
    step_idx = 1  # 2.0° standart
    status_msg = "Kalibrovka boshlandi. Boshni harakatlantirish uchun strelkalarni bosing."

    # Servolarni boshlang'ich markazga qo'yish
    controller.set_angles_direct({"neck_pan": cur_pan, "neck_tilt": cur_tilt}, clamp_limits=False)

    need_redraw = True

    try:
        while True:
            step = step_sizes[step_idx]

            if need_redraw:
                clear_screen()
                print("=" * 74)
                print("🤖  XORAZMIY AI ROBOT - BO'YIN SERVOSI PARALLEL KALIBROVKA DASTURI")
                print("=" * 74)
                print(f"📡 Drayver: {controller.driver_type.upper()} | GPIO Pinlar: Pan={controller.gpio_pins.get('neck_pan')}, Tilt={controller.gpio_pins.get('neck_tilt')}")
                print("-" * 74)
                print("🕹️  HARAKATLANTIRISH (Klaviaturadagi Ko'rsatkich Tugmalari):")
                print("  ◀️  [CHAPGA]       : Pan  - Boshni chapga burish  (- qadam)")
                print("  ▶️  [O'NGGA]        : Pan  - Boshni o'ngga burish   (+ qadam)")
                print("  ▲   [TEPAGA]        : Tilt - Boshni tepaga ko'tarish (+ qadam)")
                print("  ▼   [PASTGA]        : Tilt - Boshni pastga egish   (- qadam)")
                print("  [SPACE] yoki [H]    : Markaz (Home) burchaklariga qaytarish")
                print(f"  [+] / [-]           : Qadam o'lchamini o'zgartirish (Hozir: {step}°)")
                print("-" * 74)
                print("📌  CHEGARALARNI BIR JOYGA QOTIRIB QO'YISH:")
                print(f"  [1] -> Hozirgi Pan ({cur_pan:5.1f}°) ni  MIN (Eng chap) deb belgilash")
                print(f"  [2] -> Hozirgi Pan ({cur_pan:5.1f}°) ni  MAX (Eng o'ng)  deb belgilash")
                print(f"  [3] -> Hozirgi Pan ({cur_pan:5.1f}°) ni  HOME (Markaz)   deb belgilash")
                print(f"  [4] -> Hozirgi Tilt ({cur_tilt:5.1f}°) ni MIN (Eng past) deb belgilash")
                print(f"  [5] -> Hozirgi Tilt ({cur_tilt:5.1f}°) ni MAX (Eng yuqori) deb belgilash")
                print(f"  [6] -> Hozirgi Tilt ({cur_tilt:5.1f}°) ni HOME (Markaz)   deb belgilash")
                print("  [T] -> Belgilangan chegaralarda silliq TEST o'tkazish (Sweep)")
                print("  [S] -> BARCHASINI 'robot_config.json' GA DOIMIY SAQLASH VA QOTIRISH")
                print("  [Q] -> Chiqish")
                print("=" * 74)
                print("📊 HOZIRGI HOLAT VA SAQLANGAN CHEGARALAR:")
                print(f"  PAN  (Gorizontal) : {cur_pan:5.1f}°  {draw_bar(cur_pan)}  [MIN: {pan_lim['min']:3d}°, MAX: {pan_lim['max']:3d}°, HOME: {pan_lim['home']:3d}°]")
                print(f"  TILT (Vertikal)   : {cur_tilt:5.1f}°  {draw_bar(cur_tilt)}  [MIN: {tilt_lim['min']:3d}°, MAX: {tilt_lim['max']:3d}°, HOME: {tilt_lim['home']:3d}°]")
                print("=" * 74)
                print(f"📢 XABAR: {status_msg}")
                print("=" * 74)
                need_redraw = False

            key = kb.get_key()
            if not key:
                time.sleep(0.02)
                continue

            # 1. Chiqish
            if key in ("q", "esc"):
                print("\nKalibrovka dasturi yakunlandi.")
                break

            # 2. Qadamni o'zgartirish
            elif key in ("+", "="):
                step_idx = min(len(step_sizes) - 1, step_idx + 1)
                status_msg = f"Qadam o'lchami kattalashtirildi: {step_sizes[step_idx]}°"
                need_redraw = True

            elif key in ("-", "_"):
                step_idx = max(0, step_idx - 1)
                status_msg = f"Qadam o'lchami kichraytirildi: {step_sizes[step_idx]}°"
                need_redraw = True

            # 3. Pan Harakati (Chap / O'ng)
            elif key == "LEFT":
                cur_pan = max(0.0, round(cur_pan - step, 1))
                controller.set_angles_direct({"neck_pan": cur_pan, "neck_tilt": cur_tilt}, clamp_limits=False)
                status_msg = f"Pan (Gorizontal): {cur_pan}°"
                need_redraw = True

            elif key == "RIGHT":
                cur_pan = min(180.0, round(cur_pan + step, 1))
                controller.set_angles_direct({"neck_pan": cur_pan, "neck_tilt": cur_tilt}, clamp_limits=False)
                status_msg = f"Pan (Gorizontal): {cur_pan}°"
                need_redraw = True

            # 4. Tilt Harakati (Tepa / Past)
            elif key == "UP":
                cur_tilt = min(180.0, round(cur_tilt + step, 1))
                controller.set_angles_direct({"neck_pan": cur_pan, "neck_tilt": cur_tilt}, clamp_limits=False)
                status_msg = f"Tilt (Vertikal): {cur_tilt}°"
                need_redraw = True

            elif key == "DOWN":
                cur_tilt = max(0.0, round(cur_tilt - step, 1))
                controller.set_angles_direct({"neck_pan": cur_pan, "neck_tilt": cur_tilt}, clamp_limits=False)
                status_msg = f"Tilt (Vertikal): {cur_tilt}°"
                need_redraw = True

            # 5. Markazga (Home) qaytish
            elif key in ("space", "h"):
                cur_pan = float(pan_lim["home"])
                cur_tilt = float(tilt_lim["home"])
                controller.set_angles_direct({"neck_pan": cur_pan, "neck_tilt": cur_tilt}, clamp_limits=False)
                status_msg = f"Markaziy (Home) holatga qaytildi: Pan={cur_pan}°, Tilt={cur_tilt}°"
                need_redraw = True

            # 6. Chegaralarni belgilash (Qotirish)
            elif key == "1":
                pan_lim["min"] = int(cur_pan)
                status_msg = f"✅ Pan MIN chegarasi {pan_lim['min']}° ga qotirildi."
                need_redraw = True

            elif key == "2":
                pan_lim["max"] = int(cur_pan)
                status_msg = f"✅ Pan MAX chegarasi {pan_lim['max']}° ga qotirildi."
                need_redraw = True

            elif key == "3":
                pan_lim["home"] = int(cur_pan)
                status_msg = f"✅ Pan HOME markazi {pan_lim['home']}° ga qotirildi."
                need_redraw = True

            elif key == "4":
                tilt_lim["min"] = int(cur_tilt)
                status_msg = f"✅ Tilt MIN chegarasi {tilt_lim['min']}° ga qotirildi."
                need_redraw = True

            elif key == "5":
                tilt_lim["max"] = int(cur_tilt)
                status_msg = f"✅ Tilt MAX chegarasi {tilt_lim['max']}° ga qotirildi."
                need_redraw = True

            elif key == "6":
                tilt_lim["home"] = int(cur_tilt)
                status_msg = f"✅ Tilt HOME markazi {tilt_lim['home']}° ga qotirildi."
                need_redraw = True

            # 7. Test Sweep o'tkazish
            elif key == "t":
                status_msg = "🔄 Belgilangan chegaralar bo'yicha silliq test bajarilmoqda..."
                need_redraw = True
                clear_screen()
                print("\n[TEST REJIMI] Servolar silliq harakatlanmoqda...")
                # Home
                controller.move_to_angles_smooth({"neck_pan": pan_lim["home"], "neck_tilt": tilt_lim["home"]}, duration_ms=400)
                time.sleep(0.3)
                # Pan Chap
                controller.move_to_angles_smooth({"neck_pan": pan_lim["min"]}, duration_ms=500)
                time.sleep(0.2)
                # Pan O'ng
                controller.move_to_angles_smooth({"neck_pan": pan_lim["max"]}, duration_ms=700)
                time.sleep(0.2)
                # Pan Markaz
                controller.move_to_angles_smooth({"neck_pan": pan_lim["home"]}, duration_ms=400)
                time.sleep(0.2)
                # Tilt Yuqori
                controller.move_to_angles_smooth({"neck_tilt": tilt_lim["max"]}, duration_ms=500)
                time.sleep(0.2)
                # Tilt Past
                controller.move_to_angles_smooth({"neck_tilt": tilt_lim["min"]}, duration_ms=500)
                time.sleep(0.2)
                # Tilt Markaz
                controller.move_to_angles_smooth({"neck_tilt": tilt_lim["home"]}, duration_ms=400)

                cur_pan = float(pan_lim["home"])
                cur_tilt = float(tilt_lim["home"])
                status_msg = "✅ Test muvaffaqiyatli yakunlandi! Mexanika va simlar xavfsiz holatda."
                need_redraw = True

            # 8. Saqlash va doimiy qotirish
            elif key in ("s", "enter"):
                # Mantiqiy tekshiruv
                if pan_lim["min"] >= pan_lim["max"]:
                    status_msg = "⚠️ Xato: Pan MIN qiymati MAX dan kichik bo'lishi kerak!"
                    need_redraw = True
                    continue
                if tilt_lim["min"] >= tilt_lim["max"]:
                    status_msg = "⚠️ Xato: Tilt MIN qiymati MAX dan kichik bo'lishi kerak!"
                    need_redraw = True
                    continue

                # Zaxira nusxa yaratish
                bak_path = CONFIG_PATH + ".bak"
                try:
                    shutil.copyfile(CONFIG_PATH, bak_path)
                except Exception:
                    pass

                new_limits = {
                    "neck_pan": pan_lim,
                    "neck_tilt": tilt_lim,
                }
                success = controller.save_limits(new_limits, CONFIG_PATH)
                if success:
                    status_msg = f"🎉 MUVAFFAQIYAT! Barcha koordinatalar '{CONFIG_PATH}' ga doimiy saqlandi va qotirildi!"
                else:
                    status_msg = "❌ Faylga yozishda xatolik yuz berdi!"
                need_redraw = True

    finally:
        # Dastur tugaganda xavfsiz neytralga qo'yish
        controller.home(duration_ms=400)
        controller.close()


if __name__ == "__main__":
    run_calibration()

