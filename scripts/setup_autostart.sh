#!/bin/bash
# ==============================================================================
# 🤖 XORAZMIY AI ROBOT - RASPBERRY PI AUTOSTART & FULLSCREEN KIOSK SOZLASH
# ==============================================================================
# Ushbu skript Raspberry Pi yoqilishi bilan:
# 1. Ko'krak ekranini (Chromium Kiosk) monitorga FULLSCREEN avtomatik ochadi.
# 2. Xorazmiy AI Robot tizim xizmatini (systemd) avtomatik ishga tushiradi.
# ==============================================================================

set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

PROJECT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
CURRENT_USER="${SUDO_USER:-$USER}"
USER_HOME=$(getent passwd "$CURRENT_USER" | cut -d: -f6)

echo -e "\n${CYAN}==================================================================${NC}"
echo -e "${CYAN}   🤖 XORAZMIY AI ROBOT - AUTOSTART VA KIOSK SOZLASH SKRIPTI     ${NC}"
echo -e "${CYAN}==================================================================${NC}"
echo -e " Foydalanuvchi: ${GREEN}$CURRENT_USER${NC}"
echo -e " Loyiha yo'li:  ${GREEN}$PROJECT_DIR${NC}"

# 1. Barcha skriptlarga ijro huquqini berish
chmod +x "$PROJECT_DIR"/scripts/*.sh 2>/dev/null || true

# 2. Desktop Kiosk Autostart faylini yaratish
AUTOSTART_DIR="$USER_HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"

DESKTOP_FILE="$AUTOSTART_DIR/xorazmiy-kiosk.desktop"
cat <<EOF > "$DESKTOP_FILE"
[Desktop Entry]
Type=Application
Name=Xorazmiy AI Robot Kiosk Display
Comment=Raspberry Pi Ko'krak Ekrani Kiosk Rejimi
Exec=/bin/bash $PROJECT_DIR/scripts/start_kiosk.sh
Terminal=false
Hidden=false
NoDisplay=false
X-GNOME-Autostart-enabled=true
EOF

chown "$CURRENT_USER:$CURRENT_USER" "$DESKTOP_FILE"
echo -e " -> ${GREEN}Kiosk autostart fayli yaratildi:${NC} $DESKTOP_FILE"

# 3. Brauzerni tekshirish
if ! command -v chromium-browser >/dev/null 2>&1 && ! command -v chromium >/dev/null 2>&1; then
    echo -e " ${YELLOW}⚠️ OGOHLANTIRISH: Chromium brauzeri topilmadi.${NC}"
    echo -e " O'rnatish uchun quyidagilarni bajaring: ${CYAN}sudo apt install -y chromium-browser unclutter${NC}"
else
    echo -e " -> ${GREEN}Chromium brauzeri mavjud va tayyor!${NC}"
fi

# 4. Systemd xizmatini sozlash (Ixtiyoriy)
SERVICE_TEMPLATE="$PROJECT_DIR/systemd/xorazmiy-robot.service"
cat <<EOF > "$SERVICE_TEMPLATE"
[Unit]
Description=XORAZMIY AI ROBOT - Asosiy Boshqaruv Markazi va Web Server
Documentation=https://github.com/dewew/Xorazmiy_AI_Robot
After=network-online.target sound.target bluetooth.target
Wants=network-online.target sound.target bluetooth.target

[Service]
Type=simple
User=$CURRENT_USER
Group=$CURRENT_USER
WorkingDirectory=$PROJECT_DIR
EnvironmentFile=-$PROJECT_DIR/.env
Environment=PYTHONUNBUFFERED=1
Environment=XDG_RUNTIME_DIR=/run/user/$(id -u "$CURRENT_USER")
Environment=PULSE_SERVER=unix:/run/user/$(id -u "$CURRENT_USER")/pulse/native
ExecStart=$PROJECT_DIR/.venv/bin/python3 main.py
Restart=always
RestartSec=4s
KillSignal=SIGINT
TimeoutStopSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

echo -e " -> ${GREEN}Systemd shabloni loyiha yo'liga moslandi:${NC} $SERVICE_TEMPLATE"

echo -e "\n${CYAN}==================================================================${NC}"
echo -e "${GREEN}   ✅ AUTOSTART SOZLAMALARI MUVAFFAQISHLI YAKUNLANDI!             ${NC}"
echo -e "${CYAN}==================================================================${NC}"
echo -e "Endi Raspberry Pi monitorga ulanganda:"
echo -e " 1. ${GREEN}Ko'krak ekrani avtomatik to'liq ekranda (Fullscreen Kiosk) ochiladi.${NC}"
echo -e " 2. Agar tizim yuklanganda robot avtomatik yonishini xohlasangiz:"
echo -e "    ${CYAN}sudo cp $SERVICE_TEMPLATE /etc/systemd/system/${NC}"
echo -e "    ${CYAN}sudo systemctl daemon-reload${NC}"
echo -e "    ${CYAN}sudo systemctl enable xorazmiy-robot${NC}"
echo -e "    ${CYAN}sudo systemctl start xorazmiy-robot${NC}"
echo -e " 3. Yoki to'g'ridan-to'g'ri terminalda ishga tushirish uchun:"
echo -e "    ${CYAN}python3 main.py${NC} (Brauzer baribir avtomatik ochiladi!)\n"

