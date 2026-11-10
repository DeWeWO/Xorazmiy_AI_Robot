#!/bin/bash
# ==============================================================================
# 🩺 XORAZMIY AI ROBOT - Raspberry Pi 5 To'liq Tizim Diagnostikasi
# Vazifasi: Barcha apparat (I2C, Camera, Audio, ESP32) va dasturiy ta'minot
#           (Python, Venv, API kalitlari, Systemd) holatini tekshirish.
# ==============================================================================

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
cd "$DIR"

# Ranglar
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${CYAN}==================================================================${NC}"
echo -e "${CYAN}   🩺 XORAZMIY AI ROBOT - RPI 5 TO'LIQ TIZIM DIAGNOSTIKASI        ${NC}"
echo -e "${CYAN}==================================================================${NC}"

# 1. Tizim va Protsessor
echo -e "\n${BLUE}[1/8] 🖥️  TIZIM MA'LUMOTLARI:${NC}"
echo " Model: $(tr -d '\0' < /proc/device-tree/model 2>/dev/null || uname -m)"
echo " Kernel: $(uname -r) ($(uname -m))"
echo " Xotira (RAM): $(free -h | awk '/^Mem:/ {print $3 "/" $2}')"

# 2. I2C Shinalari (PCA9685 va BME280)
echo -e "\n${BLUE}[2/8] 🔌 I2C SHINASI VA APPARAT DRAYVERLARI:${NC}"
if command -v i2cdetect >/dev/null 2>&1; then
    I2C_OUT=$(i2cdetect -y 1 2>/dev/null || true)
    echo "$I2C_OUT"
    
    # PCA9685 (0x40)
    if echo "$I2C_OUT" | grep -q "40"; then
        echo -e " -> PCA9685 Servo drayveri (0x40): ${GREEN}ANIQLANDI (OK)${NC}"
    else
        echo -e " -> PCA9685 Servo drayveri (0x40): ${YELLOW}TOPILMADI (Virtual simulyatsiya ishlaydi)${NC}"
    fi

    # BME280 (0x76 yoki 0x77)
    if echo "$I2C_OUT" | grep -q -E "76|77"; then
        echo -e " -> BME280 Iqlim datchigi (0x76/0x77): ${GREEN}ANIQLANDI (OK)${NC}"
    else
        echo -e " -> BME280 Iqlim datchigi (0x76/0x77): ${YELLOW}TOPILMADI (Virtual datchik ishlaydi)${NC}"
    fi
else
    echo -e "${YELLOW}i2cdetect buyrug'i topilmadi. 'sudo apt install i2c-tools' qiling.${NC}"
fi

# 3. Kamera (Sony IMX500 / Pi Camera / USB Camera)
echo -e "\n${BLUE}[3/8] 📷 KAMERA HOLATI:${NC}"
if command -v rpicam-hello >/dev/null 2>&1; then
    rpicam-hello --list-cameras 2>/dev/null || true
elif command -v libcamera-hello >/dev/null 2>&1; then
    libcamera-hello --list-cameras 2>/dev/null || true
fi

CAM_DEVS=$(ls /dev/video* 2>/dev/null || true)
if [ -n "$CAM_DEVS" ]; then
    echo -e " -> Video qurilmalari: ${GREEN}$CAM_DEVS${NC}"
else
    echo -e " -> Kamera: ${YELLOW}/dev/video qurilmasi topilmadi (Simulyatsion kadrlar ishlatiladi)${NC}"
fi

# 4. ESP32 UART Serial Porti
echo -e "\n${BLUE}[4/8] 👁️  ESP32 KO'Z KONTROLLERI (UART SERIAL):${NC}"
SERIAL_PORTS=$(ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || true)
if [ -n "$SERIAL_PORTS" ]; then
    echo -e " -> ESP32 Serial porti: ${GREEN}$SERIAL_PORTS${NC}"
else
    echo -e " -> Serial port: ${YELLOW}Topilmadi (ESP32 simulyatsiya rejimida ishlaydi)${NC}"
fi

# 5. Audio va Karnay/Mikrofon
echo -e "\n${BLUE}[5/8] 🎙️  AUDIO VA BLUETOOTH OVOZ:${NC}"
if command -v pactl >/dev/null 2>&1; then
    DEFAULT_SINK=$(pactl get-default-sink 2>/dev/null || echo "Noma'lum")
    DEFAULT_SOURCE=$(pactl get-default-source 2>/dev/null || echo "Noma'lum")
    echo " -> Chiqish (Karnay): $DEFAULT_SINK"
    echo " -> Kirish (Mikrofon): $DEFAULT_SOURCE"
else
    echo " -> ALSA tekshirilmoqda..."
    aplay -l 2>/dev/null | grep -E "card|device" || echo "Karnay aniqlanmadi"
fi

# 6. Python Virtual Muhiti va Kutubxonalar
echo -e "\n${BLUE}[6/8] 🐍 PYTHON VIRTUAL MUHITI VA KUTUBXONALARI:${NC}"
PYTHON_BIN="python3"
if [ -f ".venv/bin/python3" ]; then
    PYTHON_BIN=".venv/bin/python3"
fi

"$PYTHON_BIN" -c "
import sys
modules = ['fastapi', 'uvicorn', 'websockets', 'pyserial', 'edge_tts', 'pygame', 'cv2', 'numpy', 'groq', 'speech_recognition']
missing = []
for m in modules:
    try:
        __import__(m)
    except ImportError:
        missing.append(m)

if missing:
    print('❌ Yetishmayotgan kutubxonalar:', missing)
    sys.exit(1)
else:
    print('✅ Barcha asosiy kutubxonalar to\'liq o\'rnatilgan!')
"

# 7. Konfiguratsiya va API Kalitlari
echo -e "\n${BLUE}[7/8] 🔑 KONFIGURATSIYA VA GROQ API KALITI:${NC}"
if [ -f ".env" ]; then
    if grep -q "^GROQ_API_KEY=" .env && ! grep -q "^GROQ_API_KEY=your_groq_api_key_here" .env; then
        echo -e " -> GROQ_API_KEY: ${GREEN}SOZLANGAN (OK)${NC}"
    else
        echo -e " -> GROQ_API_KEY: ${RED}TO'LDIRILMAGAN (Iltimos, .env fayliga haqiqiy Groq kalitingizni yozing!)${NC}"
    fi
else
    echo -e " -> .env fayli: ${RED}TOPILMADI!${NC}"
fi

# 8. Systemd Xizmati va Web UI
echo -e "\n${BLUE}[8/8] ⚡ SYSTEMD XIZMATI VA WEB SERVER:${NC}"
if systemctl is-active --quiet xorazmiy-robot.service; then
    echo -e " -> xorazmiy-robot.service: ${GREEN}FAOL (RUNNING)${NC}"
else
    echo -e " -> xorazmiy-robot.service: ${YELLOW}HOZIR ISHLAMAYAPTI (sudo systemctl start xorazmiy-robot)${NC}"
fi

if curl -s -f "http://127.0.0.1:8080/health" >/dev/null 2>&1; then
    echo -e " -> Web UI (http://localhost:8080): ${GREEN}ISHLAMOQDA (HTTP 200 OK)${NC}"
else
    echo -e " -> Web UI (http://localhost:8080): ${YELLOW}JAVOB BERMAYAPTI (Server hali ishga tushmagan bo'lishi mumkin)${NC}"
fi

echo -e "\n${CYAN}==================================================================${NC}"
echo -e "${CYAN}   🎉 DIAGNOSTIKA YAKUNLANDI!                                    ${NC}"
echo -e "${CYAN}==================================================================${NC}\n"

