import sys
import sounddevice as sd


def list_devices():
    print("\n" + "=" * 65)
    print("🎧 XORAZMIY AI ROBOT - AUDIO QURILMALAR RO'YXATI")
    print("=" * 65)

    devices = sd.query_devices()
    default_in, default_out = sd.default.device

    print("\n[MIKROFONLAR (Input Devices)]:")
    for idx, d in enumerate(devices):
        if d["max_input_channels"] > 0:
            is_def = " (STANDART)" if idx == default_in else ""
            is_bt = (
                " [BLUETOOTH]"
                if any(
                    k in d["name"].lower()
                    for k in [
                        "headset",
                        "bluetooth",
                        "hands-free",
                        "tws",
                        "airpods",
                        "tf-t01",
                    ]
                )
                else ""
            )
            print(
                f"  [{idx}] {d['name']} | Kanallar: {d['max_input_channels']} | HostAPI: {d['hostapi']}{is_def}{is_bt}"
            )

    print("\n[KARNAYLAR / QULOQCHINLAR (Output Devices)]:")
    for idx, d in enumerate(devices):
        if d["max_output_channels"] > 0:
            is_def = " (STANDART)" if idx == default_out else ""
            is_bt = (
                " [BLUETOOTH]"
                if any(
                    k in d["name"].lower()
                    for k in [
                        "headphone",
                        "bluetooth",
                        "hands-free",
                        "tws",
                        "airpods",
                        "tf-t01",
                    ]
                )
                else ""
            )
            print(
                f"  [{idx}] {d['name']} | Kanallar: {d['max_output_channels']} | HostAPI: {d['hostapi']}{is_def}{is_bt}"
            )

    print("\n" + "=" * 65)
    print("Maslahat: .env faylida AUDIO_INPUT_DEVICE ga qurilma nomi yoki")
    print("indeksini yozishingiz mumkin (Masalan: AUDIO_INPUT_DEVICE=TF-T01).")
    print("=" * 65)


if __name__ == "__main__":
    list_devices()

