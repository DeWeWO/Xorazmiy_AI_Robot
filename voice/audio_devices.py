import logging
import os
import shutil
import subprocess
from typing import List, Optional, Tuple

logger = logging.getLogger("AudioDevices")

try:
    import sounddevice as sd
except ImportError:
    sd = None


def sync_linux_audio_system():
    """Raspberry Pi (Linux / PipeWire / PulseAudio) tizimida Bluetooth karnay
    va Petlichka mikrofonni avtomatik aniqlab, asosiy faol qurilma (Default Sink/Source)
    qilib belgilash va ovozini 100% ga ochish.
    """
    if os.name == "nt":
        return

    # pactl (PulseAudio/PipeWire boshqaruvchisi) mavjudligini tekshirish
    if not shutil.which("pactl"):
        return

    try:
        # 1. Chiqish qurilmalarini (Karnay / Bluetooth Speaker) tekshirish
        sinks_out = subprocess.check_output(
            ["pactl", "list", "short", "sinks"], stderr=subprocess.DEVNULL, text=True
        )
        bt_sink = None
        usb_sink = None
        for line in sinks_out.strip().split("\n"):
            parts = line.split()
            if len(parts) >= 2:
                sink_name = parts[1]
                if "bluez" in sink_name.lower():
                    bt_sink = sink_name
                    break
                elif "usb" in sink_name.lower():
                    usb_sink = sink_name

        target_sink = bt_sink or usb_sink
        if target_sink:
            subprocess.run(["pactl", "set-default-sink", target_sink], check=False)
            subprocess.run(["pactl", "set-sink-mute", target_sink, "0"], check=False)
            subprocess.run(["pactl", "set-sink-volume", target_sink, "100%"], check=False)
            logger.info(f"🔊 [PipeWire] Asosiy karnay belgilandi: {target_sink}")

        # 2. Kirish qurilmalarini (Petlichka / Mikrofon) tekshirish
        sources_out = subprocess.check_output(
            ["pactl", "list", "short", "sources"], stderr=subprocess.DEVNULL, text=True
        )
        mic_source = None
        for line in sources_out.strip().split("\n"):
            parts = line.split()
            if len(parts) >= 2:
                source_name = parts[1]
                # ".monitor" bu karnayning qaytuvchi oqimi, mikrofon emas
                if ".monitor" in source_name:
                    continue
                # Barcha kirish kanallarining ovozini 100% ochish va un-mute qilish
                subprocess.run(["pactl", "set-source-mute", source_name, "0"], check=False)
                subprocess.run(["pactl", "set-source-volume", source_name, "100%"], check=False)

                # Petlichka (USB / Wireless) ni Bluetooth dan yuqori qo'yish
                if any(k in source_name.lower() for k in ["usb", "wireless", "dongle", "k8", "k9"]):
                    mic_source = source_name
                elif not mic_source and any(k in source_name.lower() for k in ["bluez", "mic", "input"]):
                    mic_source = source_name

        if mic_source:
            subprocess.run(["pactl", "set-default-source", mic_source], check=False)
            logger.info(f"🎙️ [PipeWire] Asosiy mikrofon belgilandi: {mic_source}")

        # ALSA darajasida mikser ovozini ko'tarish
        if shutil.which("amixer"):
            for card in ["0", "1", "2", "3"]:
                subprocess.run(["amixer", "-c", card, "sset", "Mic", "100%", "unmute"], stderr=subprocess.DEVNULL, check=False)
                subprocess.run(["amixer", "-c", card, "sset", "Capture", "100%", "unmute"], stderr=subprocess.DEVNULL, check=False)
            subprocess.run(["amixer", "sset", "Capture", "100%", "unmute"], stderr=subprocess.DEVNULL, check=False)

    except Exception as e:
        logger.debug(f"pactl sozlashda ogohlantirish: {e}")


def resolve_input_device(configured_name: str = "") -> Tuple[Optional[int], str]:
    """Mikrofon (Petlichka / Bluetooth / USB) qurilmasini xatosiz aniqlash.
    Hech qachon -1 qaytarmaydi (agar tizimda kamida 1 ta kirish kanali bo'lsa).
    """
    if sd is None:
        return None, "sounddevice yo'q"

    # Linux PipeWire sozlamalarini yangilash
    sync_linux_audio_system()

    try:
        devices = sd.query_devices()
    except Exception as e:
        logger.warning(f"Audio qurilmalarni so'rashda xato: {e}")
        return None, "Qurilmalar topilmadi"

    # 1. Foydalanuvchi .env da ko'rsatgan bo'lsa
    if configured_name and configured_name.strip():
        conf = configured_name.strip()
        if conf.isdigit():
            idx = int(conf)
            if idx < len(devices) and devices[idx]["max_input_channels"] > 0:
                return idx, devices[idx]["name"]
        else:
            conf_lower = conf.lower()
            for idx, d in enumerate(devices):
                if d["max_input_channels"] > 0 and conf_lower in d["name"].lower():
                    return idx, d["name"]

    # 2. Linux (Raspberry Pi) da PipeWire / PulseAudio orqali ulangan mikrofon (Petlichka / Bluetooth)
    # PortAudio da "pulse" qurilmasi PipeWire ning faol mikrofoniga to'g'ridan-to'g'ri ulanadi
    if os.name != "nt":
        for idx, d in enumerate(devices):
            if d["name"].lower() == "pulse" and d["max_input_channels"] > 0:
                logger.info(f"🎙️ [LINUX] PipeWire/PulseAudio mikrofoni tanlandi: [{idx}] {d['name']}")
                return idx, "pulse (PipeWire Petlichka/BT)"

    # 3. Nom bo'yicha qidirish (Bluetooth, USB, Petlichka kalit so'zlari)
    keywords = [
        "petlichka",
        "wireless",
        "k8",
        "k9",
        "sx8",
        "boya",
        "fifine",
        "jieli",
        "mic",
        "headset",
        "bluetooth",
        "hands-free",
        "airpods",
        "tws",
        "buds",
        "usb",
        "pnp",
        "c-media",
        "respeaker",
        "array",
        "capture",
        "dongle",
        "audio",
    ]
    for idx, d in enumerate(devices):
        if d["max_input_channels"] > 0:
            d_name = d["name"].lower()
            if any(k in d_name for k in keywords):
                logger.info(f"🎙️ Mikrofon aniqlandi: [{idx}] {d['name']}")
                return idx, d["name"]

    # 4. Tizim standarti (agar mavjud bo'lsa)
    try:
        def_in = sd.default.device[0]
        if def_in >= 0 and def_in < len(devices) and devices[def_in]["max_input_channels"] > 0:
            return def_in, devices[def_in]["name"]
    except Exception:
        pass

    # 5. Har qanday mavjud bo'lgan 1-kirish kanali (Zero -1 Error Kafolati)
    for idx, d in enumerate(devices):
        if d["max_input_channels"] > 0:
            logger.info(f"🎙️ Birinchi mavjud mikrofon tanlandi: [{idx}] {d['name']}")
            return idx, d["name"]

    logger.warning("⚠️ Tizimda bitta ham mikrofon (input device) topilmadi!")
    return None, "Mikrofon topilmadi"


def resolve_output_device(configured_name: str = "") -> Tuple[Optional[int], str]:
    """Karnay (Bluetooth Speaker / USB Audio) qurilmasini xatosiz aniqlash."""
    if sd is None:
        return None, "sounddevice yo'q"

    sync_linux_audio_system()

    try:
        devices = sd.query_devices()
    except Exception as e:
        logger.warning(f"Audio chiqish qurilmalarini so'rashda xato: {e}")
        return None, "Qurilmalar topilmadi"

    # 1. Foydalanuvchi ko'rsatgan bo'lsa
    if configured_name and configured_name.strip():
        conf = configured_name.strip()
        if conf.isdigit():
            idx = int(conf)
            if idx < len(devices) and devices[idx]["max_output_channels"] > 0:
                return idx, devices[idx]["name"]
        else:
            conf_lower = conf.lower()
            for idx, d in enumerate(devices):
                if d["max_output_channels"] > 0 and conf_lower in d["name"].lower():
                    return idx, d["name"]

    # 2. Linux (Raspberry Pi) da PipeWire / PulseAudio (Bluetooth karnayga uzatuvchi)
    if os.name != "nt":
        for idx, d in enumerate(devices):
            if d["name"].lower() == "pulse" and d["max_output_channels"] > 0:
                logger.info(f"🔊 [LINUX] PipeWire/PulseAudio karnayi tanlandi: [{idx}] {d['name']}")
                return idx, "pulse (PipeWire Bluetooth Karnay)"

    # 3. Nom bo'yicha qidirish (Bluetooth, USB, Speaker)
    keywords = [
        "bluez",
        "bluetooth",
        "tf-t01",
        "headphone",
        "headset",
        "speaker",
        "airpods",
        "tws",
        "buds",
        "lenovo",
        "wireless",
        "bt",
        "usb",
        "pnp",
        "c-media",
        "dac",
        "uac",
        "audio",
    ]
    for idx, d in enumerate(devices):
        if d["max_output_channels"] > 0:
            d_name = d["name"].lower()
            if any(k in d_name for k in keywords):
                logger.info(f"🔊 Chiqish qurilmasi aniqlandi: [{idx}] {d['name']}")
                return idx, d["name"]

    # 4. Tizim standarti
    try:
        def_out = sd.default.device[1]
        if def_out >= 0 and def_out < len(devices) and devices[def_out]["max_output_channels"] > 0:
            return def_out, devices[def_out]["name"]
    except Exception:
        pass

    # 5. Har qanday 1-chiqish qurilmasi
    for idx, d in enumerate(devices):
        if d["max_output_channels"] > 0:
            return idx, d["name"]

    return None, "Standart"

