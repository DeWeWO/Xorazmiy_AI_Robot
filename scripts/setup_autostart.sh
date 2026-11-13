#!/bin/bash
# ==============================================================================
# 🤖 XORAZMIY AI ROBOT - RASPBERRY PI AUTOSTART SOZLASH DASTURI
# ==============================================================================
# Sensor bo'lmagan HDMI LCD ekranda Raspberry Pi yoqilishi (boot) bilan
# robot dasturini (audio, kamera, datchiklar va to'liq ekranli kiosk)
# hech qanday tugma bosmasdan 100% avtomatik ishga tushirish uchun xizmat qiladi.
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
# 1. PARAMETRLARNI TEKSHIRISH (--disable, --status, --systemd)
# ==============================================================================

if [ "$1" == "--disable" ] || [ "$1" == "disable" ] || [ "$1" == "stop" ]; then
    echo -e "\n${YELLOW}🛑 Avtomatik ishga tushirish sozlamalari o'chirilmoqda...${NC}"
    
    # Desktop autostart fayllarini o'chirish
    rm -f "$USER_HOME/.config/autostart/xorazmiy-robot.desktop" 2>/dev/null || true
    rm -f "$USER_HOME/.config/autostart/xorazmiy-kiosk.desktop" 2>/dev/null || true
    echo -e " -> Desktop autostart fayli o'chirildi."

    # Systemd xizmatini to'xtatish va o'chirish (agar mavjud bo'lsa)
    if [ -f "/etc/systemd/system/xorazmiy-robot.service" ]; then
        sudo systemctl stop xorazmiy-robot.service 2>/dev/null || true
        sudo systemctl disable xorazmiy-robot.service 2>/dev/null || true
        sudo rm -f "/etc/systemd/system/xorazmiy-robot.service" 2>/dev/null || true
        sudo systemctl daemon-reload 2>/dev/null || true
        echo -e " -> Systemd xizmati to'xtatildi va o'chirildi."
    fi

    # Ishlayotgan jarayonlarni o'chirish
    pkill -f "python3 main.py" 2>/dev/null || true
    pkill -f ":8080" 2>/dev/null || true

    echo -e "\n${GREEN}✅ Avtostart muvaffaqiyatli o'chirildi! Endi robot Raspberry Pi yoqilganda o'z-o'zidan ishga tushmaydi.${NC}\n"
    exit 0
fi

if [ "$1" == "--status" ] || [ "$1" == "status" ]; then
    echo -e "\n${CYAN}🔍 Avtostart holati tekshirilmoqda:${NC}"
    
    DESKTOP_AUT="$USER_HOME/.config/autostart/xorazmiy-robot.desktop"
    if [ -f "$DESKTOP_AUT" ]; then
        echo -e " -> Desktop Autostart: ${GREEN}FAOL (O'rnatilgan)${NC} ($DESKTOP_AUT)"
    else
        echo -e " -> Desktop Autostart: ${YELLOW}O'RNATILMAGAN${NC}"
    fi

    if systemctl is-active --quiet xorazmiy-robot.service 2>/dev/null; then
        echo -e " -> Systemd Xizmati:    ${GREEN}ISHAMOQDA (Active)${NC}"
    else
        echo -e " -> Systemd Xizmati:    ${YELLOW}Faol emas / O'rnatilmagan${NC}"
    fi

    if pgrep -f "main.py" >/dev/null 2>&1; then
        echo -e " -> Robot Jarayoni:     ${GREEN}ISHCHI HOLATDA (PID: $(pgrep -f "main.py" | head -n1))${NC}"
    else
        echo -e " -> Robot Jarayoni:     ${YELLOW}To'xtatilgan${NC}"
    fi
    echo ""
    exit 0
fi

# ==============================================================================
# 2. SKRIPTLARGA IJRO HUQUQINI BERISH
# ==============================================================================
chmod +x "$PROJECT_DIR"/scripts/*.sh 2>/dev/null || true
chmod +x "$PROJECT_DIR"/*.sh 2>/dev/null || true
echo -e " -> ${GREEN}Skriptlarga ijro huquqi (chmod +x) berildi.${NC}"

# ==============================================================================
# 3. RASPBERRY PI OS AUTO-LOGIN SOZLASH
# ==============================================================================
# Ekran sensori bo'lmagani uchun Pi parol so'ramasdan darhol Desktop ga kirishi shart
if command -v raspi-config >/dev/null 2>&1; then
    echo -e " -> Raspberry Pi Desktop Auto-login tekshirilmoqda..."
    sudo raspi-config nonint do_boot_behaviour B4 2>/dev/null || true
    echo -e " -> ${GREEN}Desktop Auto-login (Desktop GUI parolsiz kirish) faollashtirildi.${NC}"
fi

# ==============================================================================
# 4. KERAKLI PAKETLARNI TEKSHIRISH (Chromium va Xdotool)
# ==============================================================================
# unclutter kabi kursor yashiruvchi vositalar o'chiriladi
killall unclutter 2>/dev/null || true

MISSING_PKGS=""
if ! command -v chromium-browser >/dev/null 2>&1 && ! command -v chromium >/dev/null 2>&1; then
    MISSING_PKGS="$MISSING_PKGS chromium-browser"
fi
if ! command -v xdotool >/dev/null 2>&1; then
    MISSING_PKGS="$MISSING_PKGS xdotool"
fi

if [ -n "$MISSING_PKGS" ]; then
    echo -e " ${YELLOW}ℹ️  Kerakli yordamchi paketlar o'rnatilmoqda: $MISSING_PKGS${NC}"
    sudo apt-get update -y && sudo apt-get install -y $MISSING_PKGS || true
fi

# ==============================================================================
# 5. ASOSIY METOD: DESKTOP AUTOSTART (~/.config/autostart/)
# ==============================================================================
# Bu usul Raspberry Pi HDMI LCD ekrani, PipeWire audio, Bluetooth va kamera
# bilan 100% muammosiz integratsiyalashadi (Desktop ochilishi bilan ishga tushadi).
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

chown -R "$CURRENT_USER:$CURRENT_USER" "$USER_HOME/.config/autostart"
chmod +x "$DESKTOP_ENTRY"
# Eski kiosk-only faylini o'chirish
rm -f "$AUTOSTART_DIR/xorazmiy-kiosk.desktop" 2>/dev/null || true

echo -e " -> ${GREEN}Desktop Autostart muvaffaqiyatli o'rnatildi:${NC}"
echo -e "    ${CYAN}$DESKTOP_ENTRY${NC}"

# ==============================================================================
# 6. SYSTEMD SERVICE FAYLINI HAM TAYYORLASH (Loyiha ichida)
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
Environment=DISPLAY=:0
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

# Agar foydalanuvchi --systemd kalitini bergan bo'lsa, systemd ga ham faol ulab qo'yish
if [ "$1" == "--systemd" ] || [ "$1" == "systemd" ]; then
    echo -e " -> Systemd xizmatini /etc/systemd/system ga o'rnatish..."
    sudo cp "$SERVICE_FILE" /etc/systemd/system/xorazmiy-robot.service
    sudo systemctl daemon-reload
    sudo systemctl enable xorazmiy-robot.service
    echo -e " -> ${GREEN}Systemd xizmati faollashtirildi (Auto-restart bilan).${NC}"
fi

# ==============================================================================
# 7. XULOSA VA TAYYOR TERMINAL BUYRUQLARI
# ==============================================================================
echo -e "\n${CYAN}==================================================================${NC}"
echo -e "${GREEN}   🎉 XORAZMIY AI ROBOT AUTOSTART MUVAFFAQISHLI SOZLANDI!       ${NC}"
echo -e "${CYAN}==================================================================${NC}"
echo -e "${BOLD}Endi nima bo'ladi?${NC}"
echo -e " 1. Raspberry Pi elektrga ulanganda parolsiz Desktop ga kiradi."
echo -e " 2. ${GREEN}run_robot.sh${NC} avtomatik ishga tushadi:"
echo -e "    - Audio (Bluetooth karnay & USB mikrofon) ulanadi;"
echo -e "    - LCD monitorida to'liq ekranli (Fullscreen Kiosk) brending ochiladi;"
echo -e "    - AI savollarga javob berishga tayyor holatga keladi."
echo -e ""
echo -e "${BOLD}Foydali terminal buyruqlari:${NC}"
echo -e " - Tizimni qayta yuklash (Reboot qilish):"
echo -e "   ${CYAN}sudo reboot${NC}"
echo -e " - Jonli loglarni kuzatish:"
echo -e "   ${CYAN}tail -f $PROJECT_DIR/logs/robot.log${NC}"
echo -e " - Avtostart holatini tekshirish:"
echo -e "   ${CYAN}bash setup_autostart.sh --status${NC}"
echo -e " - Avtostartni o'chirish (kerak bo'lsa):"
echo -e "   ${CYAN}bash setup_autostart.sh --disable${NC}"
echo -e "${CYAN}==================================================================${NC}\n"
