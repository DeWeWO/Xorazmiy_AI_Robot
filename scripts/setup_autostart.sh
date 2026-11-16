#!/bin/bash
# ==============================================================================
# 🤖 XORAZMIY AI ROBOT - RASPBERRY PI AUTOSTART SOZLASH DASTURI
# ==============================================================================
# Sensor bo'lmagan HDMI LCD ekranda Raspberry Pi yoqilishi (boot) bilan
# robot dasturini (audio, kamera, datchiklar va to'liq ekranli kiosk)
# hech qanday tugma bosmasdan 100% avtomatik ishga tushirish uchun xizmat qiladi.
# Raspberry Pi 5 (Wayland - Labwc / Wayfire) va Pi 4 (X11 / LXDE) moslashuvchan.
# ==============================================================================

set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
BOLD='\033[1m'
NC='\033[0m'

PROJECT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
CURRENT_USER="${SUDO_USER:-$USER}"
USER_HOME=$(getent passwd "$CURRENT_USER" | cut -d: -f6)
CURRENT_UID=$(id -u "$CURRENT_USER")

# Virtual muhitni aniqlash
PYTHON_BIN="python3"
if [ -f "$PROJECT_DIR/.venv/bin/python3" ]; then
    PYTHON_BIN="$PROJECT_DIR/.venv/bin/python3"
elif [ -f "$PROJECT_DIR/venv/bin/python3" ]; then
    PYTHON_BIN="$PROJECT_DIR/venv/bin/python3"
fi

echo -e "\n${CYAN}==================================================================${NC}"
echo -e "${CYAN}   🤖 XORAZMIY AI ROBOT - RASPBERRY PI AVTO-START SOZLASH         ${NC}"
echo -e "${CYAN}==================================================================${NC}"
echo -e " 👤 Foydalanuvchi: ${GREEN}$CURRENT_USER (UID: $CURRENT_UID)${NC}"
echo -e " 📂 Loyiha yo'li:  ${GREEN}$PROJECT_DIR${NC}"
echo -e " 🐍 Python:        ${GREEN}$PYTHON_BIN${NC}"

# ==============================================================================
# 1. PARAMETRLARNI TEKSHIRISH (--disable, --status)
# ==============================================================================

if [ "$1" == "--disable" ] || [ "$1" == "disable" ] || [ "$1" == "stop" ]; then
    echo -e "\n${YELLOW}🛑 Avtomatik ishga tushirish sozlamalari o'chirilmoqda...${NC}"
    
    # 1. Desktop autostart fayllarini o'chirish
    rm -f "$USER_HOME/.config/autostart/xorazmiy-robot.desktop" 2>/dev/null || true
    rm -f "$USER_HOME/.config/autostart/xorazmiy-kiosk.desktop" 2>/dev/null || true
    echo -e " -> Desktop autostart fayllari o'chirildi."

    # 2. Labwc autostart tozalash (Raspberry Pi OS 5 default)
    if [ -f "$USER_HOME/.config/labwc/autostart" ]; then
        sed -i '/run_robot.sh/d' "$USER_HOME/.config/labwc/autostart" 2>/dev/null || true
        echo -e " -> Labwc autostart tozalandi."
    fi

    # 3. Wayfire autostart tozalash
    if [ -f "$USER_HOME/.config/wayfire.ini" ]; then
        sed -i '/xorazmiy_robot/d' "$USER_HOME/.config/wayfire.ini" 2>/dev/null || true
        echo -e " -> Wayfire autostart tozalandi."
    fi

    # 4. LXDE autostart tozalash
    if [ -f "/etc/xdg/lxsession/LXDE-pi/autostart" ]; then
        sudo sed -i '/run_robot.sh/d' /etc/xdg/lxsession/LXDE-pi/autostart 2>/dev/null || true
    fi

    # 5. Systemd xizmatini to'xtatish va o'chirish
    if [ -f "/etc/systemd/system/xorazmiy-robot.service" ]; then
        sudo systemctl stop xorazmiy-robot.service 2>/dev/null || true
        sudo systemctl disable xorazmiy-robot.service 2>/dev/null || true
        sudo rm -f "/etc/systemd/system/xorazmiy-robot.service" 2>/dev/null || true
        sudo systemctl daemon-reload 2>/dev/null || true
        echo -e " -> Systemd xizmati to'xtatildi va o'chirildi."
    fi

    # 6. Ishlayotgan jarayonlarni to'xtatish
    pkill -f "python3 main.py" 2>/dev/null || true
    pkill -f ":8080" 2>/dev/null || true

    echo -e "\n${GREEN}✅ Avtostart muvaffaqiyatli o'chirildi! Endi robot Raspberry Pi yoqilganda o'z-o'zidan ishga tushmaydi.${NC}\n"
    exit 0
fi

if [ "$1" == "--status" ] || [ "$1" == "status" ]; then
    echo -e "\n${CYAN}🔍 Avtostart holati tekshirilmoqda:${NC}"
    
    DESKTOP_AUT="$USER_HOME/.config/autostart/xorazmiy-robot.desktop"
    if [ -f "$DESKTOP_AUT" ]; then
        echo -e " -> Desktop Autostart:   ${GREEN}FAOL (O'rnatilgan)${NC} ($DESKTOP_AUT)"
    else
        echo -e " -> Desktop Autostart:   ${YELLOW}O'RNATILMAGAN${NC}"
    fi

    LABWC_AUT="$USER_HOME/.config/labwc/autostart"
    if [ -f "$LABWC_AUT" ] && grep -q "run_robot.sh" "$LABWC_AUT" 2>/dev/null; then
        echo -e " -> Labwc Wayland (Pi 5): ${GREEN}FAOL (O'rnatilgan)${NC} ($LABWC_AUT)"
    else
        echo -e " -> Labwc Wayland (Pi 5): ${YELLOW}O'rnatilmagan${NC}"
    fi

    if systemctl is-active --quiet xorazmiy-robot.service 2>/dev/null; then
        echo -e " -> Systemd Xizmati:      ${GREEN}ISHAMOQDA (Active)${NC}"
    elif systemctl is-enabled --quiet xorazmiy-robot.service 2>/dev/null; then
        echo -e " -> Systemd Xizmati:      ${CYAN}FAOL (Enabled - Boot da ishga tushadi)${NC}"
    else
        echo -e " -> Systemd Xizmati:      ${YELLOW}Faol emas / O'rnatilmagan${NC}"
    fi

    if pgrep -f "main.py" >/dev/null 2>&1; then
        echo -e " -> Robot Jarayoni:       ${GREEN}ISHCHI HOLATDA (PID: $(pgrep -f "main.py" | head -n1))${NC}"
    else
        echo -e " -> Robot Jarayoni:       ${YELLOW}To'xtatilgan${NC}"
    fi
    echo ""
    exit 0
fi

# ==============================================================================
# 2. SKRIPTLARGA IJRO HUQUQINI BERISH
# ==============================================================================
chmod +x "$PROJECT_DIR"/scripts/*.sh 2>/dev/null || true
chmod +x "$PROJECT_DIR"/*.sh 2>/dev/null || true
mkdir -p "$PROJECT_DIR/logs"
echo -e " -> ${GREEN}Skriptlarga ijro huquqi (chmod +x) berildi.${NC}"

# ==============================================================================
# 3. RASPBERRY PI OS AUTO-LOGIN SOZLASH
# ==============================================================================
if command -v raspi-config >/dev/null 2>&1; then
    echo -e " -> Raspberry Pi Desktop Auto-login tekshirilmoqda..."
    sudo raspi-config nonint do_boot_behaviour B4 2>/dev/null || true
    echo -e " -> ${GREEN}Desktop Auto-login (Desktop GUI parolsiz kirish) faollashtirildi.${NC}"
fi

# ==============================================================================
# 4. KERAKLI PAKETLARNI TEKSHIRISH (Chromium va Xdotool)
# ==============================================================================
killall unclutter 2>/dev/null || true

MISSING_PKGS=""
if ! command -v chromium-browser >/dev/null 2>&1 && ! command -v chromium >/dev/null 2>&1; then
    MISSING_PKGS="$MISSING_PKGS chromium-browser"
fi

if [ -n "$MISSING_PKGS" ]; then
    echo -e " ${YELLOW}ℹ️ Kerakli yordamchi paketlar o'rnatilmoqda: $MISSING_PKGS${NC}"
    sudo apt-get update -y && sudo apt-get install -y $MISSING_PKGS || true
fi

# ==============================================================================
# 5. METOD 1: DESKTOP XDG AUTOSTART (~/.config/autostart/)
# ==============================================================================
AUTOSTART_DIR="$USER_HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"

DESKTOP_ENTRY="$AUTOSTART_DIR/xorazmiy-robot.desktop"
cat <<EOF > "$DESKTOP_ENTRY"
[Desktop Entry]
Type=Application
Name=Xorazmiy AI Robot
Comment=Xorazmiy AI Robot - Avtomatik Ishga Tushirish
Exec=/bin/bash $PROJECT_DIR/scripts/run_robot.sh
Terminal=false
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
EOF

chown -R "$CURRENT_USER:$CURRENT_USER" "$AUTOSTART_DIR"
chmod +x "$DESKTOP_ENTRY"
rm -f "$AUTOSTART_DIR/xorazmiy-kiosk.desktop" 2>/dev/null || true
echo -e " -> ${GREEN}Desktop XDG Autostart muvaffaqiyatli sozlandi.${NC}"

# ==============================================================================
# 6. METOD 2: LABWC AUTOSTART (Raspberry Pi OS Bookworm / Pi 5 Asosiy Kompozitori)
# ==============================================================================
LABWC_DIR="$USER_HOME/.config/labwc"
mkdir -p "$LABWC_DIR"
LABWC_AUT="$LABWC_DIR/autostart"
touch "$LABWC_AUT"

if ! grep -q "run_robot.sh" "$LABWC_AUT" 2>/dev/null; then
    echo "" >> "$LABWC_AUT"
    echo "# 🤖 Xorazmiy AI Robot - Autostart" >> "$LABWC_AUT"
    echo "/bin/bash $PROJECT_DIR/scripts/run_robot.sh &" >> "$LABWC_AUT"
fi
chown -R "$CURRENT_USER:$CURRENT_USER" "$LABWC_DIR"
chmod +x "$LABWC_AUT"
echo -e " -> ${GREEN}Labwc (Wayland Pi 5) Autostart muvaffaqiyatli sozlandi.${NC}"

# ==============================================================================
# 7. METOD 3: WAYFIRE AUTOSTART (Oldingi Wayland kompozitori uchun)
# ==============================================================================
WAYFIRE_INI="$USER_HOME/.config/wayfire.ini"
if [ -f "$WAYFIRE_INI" ]; then
    if ! grep -q "xorazmiy_robot" "$WAYFIRE_INI" 2>/dev/null; then
        if ! grep -q "\[autostart\]" "$WAYFIRE_INI" 2>/dev/null; then
            echo -e "\n[autostart]" >> "$WAYFIRE_INI"
        fi
        sed -i '/\[autostart\]/a xorazmiy_robot = /bin/bash '"$PROJECT_DIR"'/scripts/run_robot.sh' "$WAYFIRE_INI" 2>/dev/null || true
        echo -e " -> ${GREEN}Wayfire Autostart sozlandi.${NC}"
    fi
fi

# ==============================================================================
# 8. METOD 4: SYSTEMD SERVICE (Apparat darajasidagi kafolatlangan xizmat)
# ==============================================================================
SERVICE_FILE="$PROJECT_DIR/systemd/xorazmiy-robot.service"
mkdir -p "$PROJECT_DIR/systemd"

cat <<EOF > "$SERVICE_FILE"
[Unit]
Description=XORAZMIY AI ROBOT - Asosiy Boshqaruv Markazi
After=network-online.target sound.target bluetooth.target graphical.target
Wants=network-online.target sound.target bluetooth.target

[Service]
Type=simple
User=$CURRENT_USER
Group=$CURRENT_USER
WorkingDirectory=$PROJECT_DIR
EnvironmentFile=-$PROJECT_DIR/.env
Environment=PYTHONUNBUFFERED=1
Environment=XDG_RUNTIME_DIR=/run/user/$CURRENT_UID
Environment=PULSE_SERVER=unix:/run/user/$CURRENT_UID/pulse/native
ExecStart=/bin/bash $PROJECT_DIR/scripts/run_robot.sh
Restart=always
RestartSec=5s
KillSignal=SIGINT
TimeoutStopSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=graphical.target
EOF

chown "$CURRENT_USER:$CURRENT_USER" "$SERVICE_FILE" 2>/dev/null || true

echo -e " -> Systemd xizmatini /etc/systemd/system ga o'rnatish..."
sudo cp "$SERVICE_FILE" /etc/systemd/system/xorazmiy-robot.service
sudo systemctl daemon-reload
sudo systemctl enable xorazmiy-robot.service
echo -e " -> ${GREEN}Systemd xizmati faollashtirildi (Auto-restart bilan kafolatlangan).${NC}"

# ==============================================================================
# 9. XULOSA VA TAYYOR TERMINAL BUYRUQLARI
# ==============================================================================
echo -e "\n${CYAN}==================================================================${NC}"
echo -e "${GREEN}   🎉 XORAZMIY AI ROBOT AUTOSTART MUVAFFAQISHLI SOZLANDI!       ${NC}"
echo -e "${CYAN}==================================================================${NC}"
echo -e "${BOLD}Avtostart himoyalari:${NC}"
echo -e " 1. ${GREEN}Labwc (Wayland Pi 5)${NC}: Ish stoli ochilishi bilan dastur fonida ishga tushadi."
echo -e " 2. ${GREEN}Systemd Service${NC}: Agar grafik qobiq kechiksa ham tizim darajasida xizmat ishga tushadi va qulab tushsa avtomatik qayta yoqiladi."
echo -e " 3. Sichqoncha kursori yo'qolmaydi, WiFi va oynalarni boshqarish saqlanadi."
echo -e ""
echo -e "${BOLD}Foydali terminal buyruqlari:${NC}"
echo -e " - Qayta yuklash (Reboot):"
echo -e "   ${CYAN}sudo reboot${NC}"
echo -e " - Jonli loglarni kuzatish:"
echo -e "   ${CYAN}tail -f $PROJECT_DIR/logs/robot.log${NC}"
echo -e " - Brauzer (Kiosk) loglarini kuzatish:"
echo -e "   ${CYAN}tail -f $PROJECT_DIR/logs/kiosk.log${NC}"
echo -e " - Systemd xizmati holatini tekshirish:"
echo -e "   ${CYAN}sudo systemctl status xorazmiy-robot.service${NC}"
echo -e " - Avtostart holatini tekshirish:"
echo -e "   ${CYAN}bash setup_autostart.sh --status${NC}"
echo -e "${CYAN}==================================================================${NC}\n"
