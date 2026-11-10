#!/bin/bash
# ==============================================================================
# 🎧 XORAZMIY AI ROBOT - Bluetooth Karnay va Quloqchinlarni Ulash Yordamchisi
# ==============================================================================

echo "=================================================================="
echo "📶 BLUETOOTH QURILMASINI ULASH VA JUFTLASH (RPi 5)"
echo "=================================================================="

# Bluetooth xizmatini tekshirish
if ! systemctl is-active --quiet bluetooth; then
    echo "Bluetooth xizmati yoqilmoqda..."
    sudo systemctl start bluetooth
fi

echo "1. Bluetooth adapteri yoqilmoqda..."
bluetoothctl power on
bluetoothctl agent on
bluetoothctl default-agent

echo -e "\n2. 🔍 Yaqin atrofdagi Bluetooth qurilmalar qidirilmoqda (10 soniya)..."
echo "   (Quloqchin yoki karnayingizni 'Pairing / Ulanish' rejimiga o'tkazing!)"

bluetoothctl --timeout 10 scan on || true

echo -e "\n📋 TOPILGAN BLUETOOTH QURILMALAR:"
echo "------------------------------------------------------------------"
bluetoothctl devices
echo "------------------------------------------------------------------"

echo -e "\nUlamoqchi bo'lgan qurilmangizning MAC manzilini kiriting (Masalan: 41:42:00:00:11:22):"
read -r -p "MAC Manzil: " TARGET_MAC

if [ -z "$TARGET_MAC" ]; then
    echo "MAC manzil kiritilmadi. Bekor qilindi."
    exit 0
fi

echo -e "\n3. Juftlanmoqda (Pairing): $TARGET_MAC..."
bluetoothctl pair "$TARGET_MAC"

echo -e "\n4. Ishonchli ro'yxatga qo'shilmoqda (Trust): $TARGET_MAC..."
bluetoothctl trust "$TARGET_MAC"

echo -e "\n5. Ulanmoqda (Connect): $TARGET_MAC..."
bluetoothctl connect "$TARGET_MAC"

# PulseAudio default sink/source sozlash
if command -v pactl >/dev/null 2>&1; then
    sleep 2
    BT_SINK=$(pactl list short sinks | grep "bluez" | awk '{print $2}' | head -n 1)
    if [ -n "$BT_SINK" ]; then
        pactl set-default-sink "$BT_SINK"
        pactl set-sink-volume "$BT_SINK" 100%
        echo "✅ Bluetooth karnay asosiy ovoz qurilmasi deb belgilandi: $BT_SINK"
    fi
    BT_SOURCE=$(pactl list short sources | grep "bluez" | awk '{print $2}' | head -n 1)
    if [ -n "$BT_SOURCE" ]; then
        pactl set-default-source "$BT_SOURCE"
        pactl set-source-volume "$BT_SOURCE" 100%
        echo "✅ Bluetooth mikrofon asosiy audio kirish deb belgilandi: $BT_SOURCE"
    fi
fi

echo -e "\n🎉 Bluetooth ulanishi muvaffaqiyatli yakunlandi!"

