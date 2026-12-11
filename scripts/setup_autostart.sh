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
    if [ -f "$DESKTOP_AUT" ] && ! grep -q '^Hidden=true' "$DESKTOP_AUT"; then
        echo -e " -> Desktop Autostart:   ${YELLOW}DUPLIKAT ISHGA TUSHIRISH YOQILGAN${NC} ($DESKTOP_AUT)"
    else
        echo -e " -> Desktop Autostart:   ${GREEN}Robot uchun o'chirilgan (systemd boshqaradi)${NC}"
    fi

    LABWC_AUT="$USER_HOME/.config/labwc/autostart"
    if [ -f "$LABWC_AUT" ] && grep -q "run_robot.sh" "$LABWC_AUT" 2>/dev/null; then
        echo -e " -> Labwc Wayland (Pi 5): ${YELLOW}DUPLIKAT ISHGA TUSHIRISH YOQILGAN${NC} ($LABWC_AUT)"
    else
        echo -e " -> Labwc Wayland (Pi 5): ${GREEN}Robot uchun o'chirilgan (systemd boshqaradi)${NC}"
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
# 5. Takroriy desktop autostartlarni o'chirish (bitta manba: systemd)
# ==============================================================================
AUTOSTART_DIR="$USER_HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"

DESKTOP_ENTRY="$AUTOSTART_DIR/xorazmiy-robot.desktop"
if [ -f "$DESKTOP_ENTRY" ]; then
    sed -i '/^Hidden=/d' "$DESKTOP_ENTRY"
    echo 'Hidden=true' >> "$DESKTOP_ENTRY"
fi
chown -R "$CURRENT_USER:$CURRENT_USER" "$AUTOSTART_DIR"
rm -f "$AUTOSTART_DIR/xorazmiy-kiosk.desktop" 2>/dev/null || true
echo -e " -> ${GREEN}XDG desktop orqali qo'shimcha ishga tushirish o'chirildi.${NC}"

# ==============================================================================
# 6. METOD 2: LABWC AUTOSTART (Raspberry Pi OS Bookworm / Pi 5 Asosiy Kompozitori)
# ==============================================================================
LABWC_DIR="$USER_HOME/.config/labwc"
mkdir -p "$LABWC_DIR"
LABWC_AUT="$LABWC_DIR/autostart"
touch "$LABWC_AUT"

sed -i '/run_robot.sh/d' "$LABWC_AUT"
chown -R "$CURRENT_USER:$CURRENT_USER" "$LABWC_DIR"
echo -e " -> ${GREEN}Labwc orqali qo'shimcha ishga tushirish o'chirildi.${NC}"

# ==============================================================================
# 7. METOD 3: WAYFIRE AUTOSTART (Oldingi Wayland kompozitori uchun)
# ==============================================================================
WAYFIRE_INI="$USER_HOME/.config/wayfire.ini"
if [ -f "$WAYFIRE_INI" ]; then
    sed -i '/xorazmiy_robot.*run_robot\.sh/d' "$WAYFIRE_INI" 2>/dev/null || true
fi

# ==============================================================================
# 8. METOD 4: SYSTEMD SERVICE (Apparat darajasidagi kafolatlangan xizmat)
# ==============================================================================
SERVICE_FILE="$PROJECT_DIR/systemd/xorazmiy-robot.service"
mkdir -p "$PROJECT_DIR/systemd"

cat <<EOF > "$SERVICE_FILE"
[Unit]
Description=XORAZMIY AI ROBOT - Asosiy Boshqaruv Markazi
After=network-online.target bluetooth.target graphical.target
Wants=network-online.target bluetooth.target graphical.target
StartLimitIntervalSec=120s
StartLimitBurst=5

[Service]
Type=simple
User=$CURRENT_USER
Group=$CURRENT_USER
WorkingDirectory=$PROJECT_DIR
EnvironmentFile=-$PROJECT_DIR/.env
Environment=PYTHONUNBUFFERED=1
Environment=HOME=$USER_HOME
Environment=XDG_RUNTIME_DIR=/run/user/$CURRENT_UID
Environment=PULSE_SERVER=unix:/run/user/$CURRENT_UID/pulse/native
ExecStart=/bin/bash $PROJECT_DIR/scripts/run_robot.sh
Restart=on-failure
RestartSec=8s
KillSignal=SIGINT
TimeoutStopSec=15
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=graphical.target
EOF

chown "$CURRENT_USER:$CURRENT_USER" "$SERVICE_FILE" 2>/dev/null || true

echo -e " -> Systemd xizmatini /etc/systemd/system ga o'rnatish..."
sudo install -m 644 "$SERVICE_FILE" /etc/systemd/system/xorazmiy-robot.service
sudo systemctl daemon-reload
sudo systemctl enable --now xorazmiy-robot.service
echo -e " -> ${GREEN}Systemd xizmati faollashtirildi (Auto-restart bilan kafolatlangan).${NC}"

# ==============================================================================
# 9. XULOSA VA TAYYOR TERMINAL BUYRUQLARI
# ==============================================================================
echo -e "\n${CYAN}==================================================================${NC}"
echo -e "${GREEN}   🎉 XORAZMIY AI ROBOT AUTOSTART MUVAFFAQISHLI SOZLANDI!       ${NC}"
echo -e "${CYAN}==================================================================${NC}"
echo -e "${BOLD}Avtostart himoyalari:${NC}"
echo -e " 1. ${GREEN}Systemd Service${NC}: yagona autostart manbasi, grafik sessiyadan so'ng ishga tushadi."
echo -e " 2. ${GREEN}Yagona nusxa qulfi${NC}: avtomatik va qo'lda start apparatni parallel ochmaydi."
echo -e " 3. ${GREEN}Kiosk${NC}: ilova serveri tayyor bo'lgach Chromium oynasini o'zi ochadi."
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
