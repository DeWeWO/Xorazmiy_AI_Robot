#!/bin/bash
# ==============================================================================
# 🤖 XORAZMIY AI ROBOT - Raspberry Pi 5 1-Click Avtomatik O'rnatish Skripti
# Moslik: Raspberry Pi OS 64-bit (Debian 12 Bookworm)
# Vazifasi: Tizim paketlari, I2C/Kamera apparati, Python Venv, Audio/Bluetooth,
#           Systemd servisi va Kiosk rejimini avtomatik to'liq sozlash.
# ==============================================================================

set -e

# Ranglar
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

echo -e "${CYAN}==================================================================${NC}"
echo -e "${CYAN}   🤖 XORAZMIY AI ROBOT - RASPBERRY PI 5 (1-CLICK DEPLOY)        ${NC}"
echo -e "${CYAN}==================================================================${NC}"

# 1. Root huquqini tekshirish
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}❌ XATOLIK: Ushbu skript tizim darajasidagi o'rnatishlar uchun root huquqini talab qiladi.${NC}"
    echo -e "${YELLOW}Iltimos, skriptni quyidagicha ishga tushiring:${NC}"
    echo -e "   sudo bash scripts/install_rpi.sh"
    exit 1
fi

# 2. Haqiqiy (sudo chaqirgan) foydalanuvchini aniqlash
REAL_USER="${SUDO_USER:-$USER}"
if [ "$REAL_USER" = "root" ]; then
    if id -u pi >/dev/null 2>&1; then
        REAL_USER="pi"
    else
        REAL_USER=$(awk -F: '$3 >= 1000 && $3 < 60000 {print $1; exit}' /etc/passwd)
    fi
fi

REAL_HOME=$(getent passwd "$REAL_USER" | cut -d: -f6)
REAL_UID=$(id -u "$REAL_USER")
PROJECT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"

echo -e " Foydalanuvchi: ${GREEN}$REAL_USER${NC} (UID: $REAL_UID, Home: $REAL_HOME)"
echo -e " Loyiha katalogi: ${GREEN}$PROJECT_DIR${NC}"
echo -e " Arxitektura: ${GREEN}$(uname -m)${NC}"

# 3. Tizim paketlarini (APT) yangilash va kerakli kutubxonalarni o'rnatish
echo -e "\n${BLUE}[1/7] 📦 Tizim paketlari va apparat kutubxonalari o'rnatilmoqda...${NC}"
apt-get update -y

PACKAGES=(
    python3-full
    python3-venv
    python3-pip
    python3-dev
    build-essential
    cmake
    pkg-config
    git
    curl
    portaudio19-dev
    libportaudio2
    libasound2-dev
    libasound2-plugins
    pulseaudio
    pulseaudio-module-bluetooth
    bluez
    bluez-tools
    i2c-tools
    python3-smbus
    libgpiod-dev
    v4l-utils
    libcamera-tools
    ffmpeg
    xdotool
)

for pkg in "${PACKAGES[@]}"; do
    if ! dpkg -s "$pkg" >/dev/null 2>&1; then
        echo -e " -> O'rnatilmoqda: $pkg..."
        apt-get install -y "$pkg" || echo -e "${YELLOW}⚠️ $pkg o'rnatishda ogohlantirish (davom etiladi)${NC}"
    fi
done

# Chromium brauzerini o'rnatish (Bookworm da 'chromium' yoki 'chromium-browser')
if ! command -v chromium-browser >/dev/null 2>&1 && ! command -v chromium >/dev/null 2>&1; then
    echo -e " -> Chromium brauzeri o'rnatilmoqda..."
    apt-get install -y chromium-browser || apt-get install -y chromium
fi

# 4. Apparat interfeyslarini (I2C, Camera, UART) yoqish
echo -e "\n${BLUE}[2/7] ⚙️  Apparat interfeyslari (I2C, Camera, Audio) sozlanmoqda...${NC}"

# RPi 5 da konfiguratsiya fayli /boot/firmware/config.txt bo'ladi, eskilarida /boot/config.txt
BOOT_CONFIG="/boot/firmware/config.txt"
if [ ! -f "$BOOT_CONFIG" ]; then
    BOOT_CONFIG="/boot/config.txt"
fi

if [ -f "$BOOT_CONFIG" ]; then
    echo -e " -> Konfiguratsiya fayli: $BOOT_CONFIG"
    
    # I2C ni yoqish
    if ! grep -q "^dtparam=i2c_arm=on" "$BOOT_CONFIG"; then
        echo "dtparam=i2c_arm=on" >> "$BOOT_CONFIG"
        echo -e "    ${GREEN}+ dtparam=i2c_arm=on qo'shildi${NC}"
    fi
    
    # Kamerani avtomatik aniqlashni yoqish
    if ! grep -q "^camera_auto_detect=1" "$BOOT_CONFIG"; then
        echo "camera_auto_detect=1" >> "$BOOT_CONFIG"
        echo -e "    ${GREEN}+ camera_auto_detect=1 qo'shildi${NC}"
    fi

    # Ovoz drayverini yoqish
    if ! grep -q "^dtparam=audio=on" "$BOOT_CONFIG"; then
        echo "dtparam=audio=on" >> "$BOOT_CONFIG"
        echo -e "    ${GREEN}+ dtparam=audio=on qo'shildi${NC}"
    fi
fi

# i2c-dev modulini yuklash
if [ -f "/etc/modules" ]; then
    if ! grep -q "^i2c-dev" /etc/modules; then
        echo "i2c-dev" >> /etc/modules
        echo -e "    ${GREEN}+ i2c-dev /etc/modules ga qo'shildi${NC}"
    fi
fi
modprobe i2c-dev 2>/dev/null || true

# 5. Foydalanuvchi guruhlarini sozlash (Audio, Video, I2C, Bluetooth)
echo -e "\n${BLUE}[3/7] 👤 Foydalanuvchi ($REAL_USER) apparat ruxsatlari sozlanmoqda...${NC}"
GROUPS=(audio video i2c dialout bluetooth gpio input)
for grp in "${GROUPS[@]}"; do
    if getent group "$grp" >/dev/null 2>&1; then
        usermod -aG "$grp" "$REAL_USER"
        echo -e " -> Guruhga qo'shildi: ${GREEN}$grp${NC}"
    fi
done

# Bluetooth ulanganda avtomatik PulseAudio ga yo'naltirish
PULSE_CONFIG="/etc/pulse/default.pa"
if [ -f "$PULSE_CONFIG" ]; then
    if ! grep -q "module-switch-on-connect" "$PULSE_CONFIG"; then
        echo "load-module module-switch-on-connect" >> "$PULSE_CONFIG"
        echo -e " -> PulseAudio avtomatik Bluetooth ulanishi faollashtirildi."
    fi
fi

# 6. Python Virtual Muhiti (.venv) va Kutubxonalarni o'rnatish
echo -e "\n${BLUE}[4/7] 🐍 Python virtual muhiti (.venv) tayyorlanmoqda...${NC}"
VENV_DIR="$PROJECT_DIR/.venv"

if [ ! -d "$VENV_DIR" ]; then
    echo -e " -> Yangi virtual muhit yaratilmoqda: $VENV_DIR..."
    sudo -u "$REAL_USER" python3 -m venv --system-site-packages "$VENV_DIR"
fi

echo -e " -> Pip, setuptools va wheel yangilanmoqda..."
sudo -u "$REAL_USER" "$VENV_DIR/bin/pip" install --upgrade pip setuptools wheel

echo -e " -> Loyiha kutubxonalari o'rnatilmoqda (requirements.txt)..."
sudo -u "$REAL_USER" "$VENV_DIR/bin/pip" install -r "$PROJECT_DIR/requirements.txt"

# 7. Konfiguratsiya (.env) faylini tekshirish
echo -e "\n${BLUE}[5/7] 🔑 Muhit sozlamalari (.env) tekshirilmoqda...${NC}"
if [ ! -f "$PROJECT_DIR/.env" ]; then
    if [ -f "$PROJECT_DIR/.env.example" ]; then
        cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
        chown "$REAL_USER:$REAL_USER" "$PROJECT_DIR/.env"
        echo -e " -> ${GREEN}.env fayli .env.example dan nusxalandi.${NC}"
        echo -e " ${YELLOW}❗ ILTIMOS, GROQ_API_KEY kalitini .env fayliga kiriting!${NC}"
    fi
else
    echo -e " -> ${GREEN}.env fayli mavjud.${NC}"
fi

# 8. Systemd Servisini o'rnatish va faollashtirish
echo -e "\n${BLUE}[6/7] ⚡ Systemd xizmati (xorazmiy-robot.service) sozlanmoqda...${NC}"
SERVICE_FILE="/etc/systemd/system/xorazmiy-robot.service"

cat <<EOF > "$SERVICE_FILE"
[Unit]
Description=XORAZMIY AI ROBOT - Asosiy Boshqaruv Markazi
After=network-online.target bluetooth.target graphical.target
Wants=network-online.target bluetooth.target graphical.target
StartLimitIntervalSec=120s
StartLimitBurst=5

[Service]
Type=simple
User=$REAL_USER
Group=$REAL_USER
WorkingDirectory=$PROJECT_DIR
EnvironmentFile=-$PROJECT_DIR/.env
Environment="PYTHONUNBUFFERED=1"
Environment="HOME=$REAL_HOME"
Environment="XDG_RUNTIME_DIR=/run/user/$REAL_UID"
Environment="PULSE_SERVER=unix:/run/user/$REAL_UID/pulse/native"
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

chmod 644 "$SERVICE_FILE"
systemctl daemon-reload
systemctl enable --now xorazmiy-robot.service
echo -e " -> ${GREEN}xorazmiy-robot.service tizim yuklanganda avtomatik yonishga sozlandi!${NC}"

# 9. Bitta autostart manbasi: systemd xizmati. Kioskni main.py ochadi.
echo -e "\n${BLUE}[7/7] 🖥️  Takroriy desktop autostart o'chirilmoqda...${NC}"
AUTOSTART_DIR="$REAL_HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"
rm -f "$AUTOSTART_DIR/xorazmiy-kiosk.desktop"
if [ -f "$AUTOSTART_DIR/xorazmiy-robot.desktop" ]; then
    sed -i '/^Hidden=/d' "$AUTOSTART_DIR/xorazmiy-robot.desktop"
    echo 'Hidden=true' >> "$AUTOSTART_DIR/xorazmiy-robot.desktop"
fi

chown -R "$REAL_USER:$REAL_USER" "$REAL_HOME/.config"
chmod +x "$PROJECT_DIR"/scripts/*.sh

echo -e "\n${GREEN}==================================================================${NC}"
echo -e "${GREEN}   ✅ O'RNATISH MUVAFFAQIShIYATLI YAKUNLANDI!                     ${NC}"
echo -e "${GREEN}==================================================================${NC}"
echo -e "Keyingi tavsiya etilgan qadamlar:"
echo -e " 1. ${CYAN}API kalitini kiriting:${NC} nano $PROJECT_DIR/.env"
echo -e " 2. ${CYAN}Bluetooth karnay/mikrofonni ulang:${NC} bash $PROJECT_DIR/scripts/pair_bluetooth.sh"
echo -e " 3. ${CYAN}Tizim datchik va apparatlarini tekshiring:${NC} bash $PROJECT_DIR/scripts/diagnostics_rpi.sh"
echo -e " 4. ${CYAN}Xizmatni qo'lda ishga tushirish:${NC} sudo systemctl start xorazmiy-robot"
echo -e " 5. ${CYAN}Loglarni kuzatish:${NC} journalctl -u xorazmiy-robot -f"
echo -e " 6. ${YELLOW}Yangi I2C va ruxsatlar to'liq kuchga kirishi uchun qayta yuklash tavsiya etiladi: sudo reboot${NC}\n"

