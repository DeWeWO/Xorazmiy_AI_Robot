// XORAZMIY AI ROBOT - Chest Display Frontend Client (Minimalist & Voice-Only)

// 1. Ekran Ko'rinishlari
const views = {
  idle: document.getElementById('view-idle'),
  listening: document.getElementById('view-listening'),
  thinking: document.getElementById('view-thinking'),
  speaking: document.getElementById('view-speaking'),
  vision: document.getElementById('view-vision'),
  weather: document.getElementById('view-weather'),
};

// 2. Elementlar
const clockEl = document.getElementById('clock-display');
const spokenTextEl = document.getElementById('spoken-text');

// Kichik burchak datchik elementlari
const miniTempEl = document.getElementById('mini-temp');
const miniHumEl = document.getElementById('mini-hum');
const miniGasEl = document.getElementById('mini-gas');
const miniGasSvg = document.getElementById('mini-gas-svg');
const gasAlertBanner = document.getElementById('gas-alert-banner');

// Katta datchik modal elementlari (Grid View)
const sensorGridBox = document.getElementById('sensor-grid-box');
const fullTempEl = document.getElementById('full-temp');
const fullHumEl = document.getElementById('full-hum');
const fullGasEl = document.getElementById('full-gas');
const fullGasBox = document.getElementById('full-gas-box');
const fullGasSvg = document.getElementById('full-gas-svg');
const fullPressEl = document.getElementById('full-press');

// Katta datchik SPOTLIGHT elementlari (Aynan so'ralgan bitta datchik uchun)
const sensorSpotlightBox = document.getElementById('sensor-spotlight-box');
const spotlightTitle = document.getElementById('spotlight-title');
const spotlightSvg = document.getElementById('spotlight-svg');
const spotlightVal = document.getElementById('spotlight-val');
const spotlightStatusText = document.getElementById('spotlight-status-text');
const spotlightBarFill = document.getElementById('spotlight-bar-fill');

// Vision elementlari
const cameraSnapshotEl = document.getElementById('camera-snapshot');
const visionStatusTextEl = document.getElementById('vision-status-text');
const visionSpokenTextEl = document.getElementById('vision-spoken-text');
const detectedTagsListEl = document.getElementById('detected-tags-list');
const hudLaserEl = document.getElementById('hud-laser');

// 3. Orqa Fon Slayd-shou (Slideshow Background Engine)
let bgSlideElements = [];
let currentBgIndex = 0;
const BG_SLIDE_INTERVAL = 60000; // 60 soniya (1 daqiqa)

function refreshBgSlides() {
  bgSlideElements = Array.from(document.querySelectorAll('.bg-slide'));
}

function cycleBackground() {
  refreshBgSlides();
  if (bgSlideElements.length < 2) return;
  bgSlideElements[currentBgIndex].classList.remove('active');
  currentBgIndex = (currentBgIndex + 1) % bgSlideElements.length;
  bgSlideElements[currentBgIndex].classList.add('active');
}

function initBackgroundSlideshow() {
  refreshBgSlides();
  // Backenddan barcha mavjud fon rasmlari ro'yxatini yuklash
  fetch('/api/backgrounds')
    .then((res) => res.json())
    .then((data) => {
      if (data && data.images && data.images.length > 0) {
        const container = document.getElementById('slideshow-background');
        if (container) {
          container.innerHTML = '';
          data.images.forEach((imgUrl, idx) => {
            const img = document.createElement('img');
            img.className = `bg-slide ${idx === 0 ? 'active' : ''}`;
            img.src = `${imgUrl}?t=${Date.now()}`;
            img.alt = `Xorazmiy AI Background ${idx + 1}`;
            container.appendChild(img);
          });
          refreshBgSlides();
          console.log(`[SLIDESHOW] ${bgSlideElements.length} ta fon rasmi yuklandi:`, data.images);
        }
      }
    })
    .catch((err) => {
      console.warn('[SLIDESHOW] Fon rasmlarini olishda xatolik:', err);
    });
}

initBackgroundSlideshow();
setInterval(cycleBackground, BG_SLIDE_INTERVAL);

// 4. Soatni yangilash
function updateClock() {
  const now = new Date();
  clockEl.textContent = now.toTimeString().split(' ')[0];
}
setInterval(updateClock, 1000);
updateClock();

// 5. Oynalarni almashtirish (View Switcher)
let currentActiveView = 'idle';
let autoRevertTimer = null;

function switchView(viewName, autoRevertMs = 0) {
  currentActiveView = viewName;
  if (autoRevertTimer) {
    clearTimeout(autoRevertTimer);
    autoRevertTimer = null;
  }

  Object.keys(views).forEach((key) => {
    if (views[key]) views[key].classList.remove('active');
  });

  if (views[viewName]) {
    views[viewName].classList.add('active');
  } else {
    views.idle.classList.add('active');
  }

  // Belgilangan vaqtdan so'ng yana boshlang'ich tinch holatga qaytish
  if (autoRevertMs > 0 && viewName !== 'idle') {
    autoRevertTimer = setTimeout(() => {
      switchView('idle');
    }, autoRevertMs);
  }
}

// 6. WebSocket orqali Real-Time aloqa
let socket = null;

function connectWS() {
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${wsProtocol}//${window.location.host}/ws`;

  socket = new WebSocket(wsUrl);

  socket.onopen = () => {
    console.log('[WS] Chest Display ulandi');
    const dot = document.getElementById('system-status-dot');
    if (dot) dot.style.backgroundColor = '#10b981';
  };

  socket.onclose = () => {
    console.warn('[WS] Ulanish uzildi, 2s da qayta ulanadi...');
    const dot = document.getElementById('system-status-dot');
    if (dot) dot.style.backgroundColor = '#ef4444';
    setTimeout(connectWS, 2000);
  };

  socket.onerror = (err) => {
    console.error('[WS Xatolik]:', err);
  };

  socket.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      handleMessage(data);
    } catch (e) {
      console.error('Xabarni parsing qilishda xato:', e);
    }
  };
}

function handleMessage(data) {
  // 1. Datchiklar Telemetriyasi (Doimiy burchak widgeti uchun)
  if (data.sensors) {
    const rawT = data.sensors.temp !== undefined ? data.sensors.temp : data.sensors.temperature;
    const rawH = data.sensors.hum !== undefined ? data.sensors.hum : data.sensors.humidity;
    const t = rawT !== undefined ? `${rawT}°C` : '--°C';
    const h = rawH !== undefined ? `${rawH}%` : '--%';
    const p = data.sensors.pressure ? `${data.sensors.pressure} hPa` : '1013 hPa';
    const gasPpm = data.sensors.gas_ppm !== undefined ? data.sensors.gas_ppm : 45;
    const gasDetected = !!data.sensors.gas_detected;

    // Chap paneldagi doimiy datchik widgetlari
    if (miniTempEl) miniTempEl.textContent = t;
    if (miniHumEl) miniHumEl.textContent = h;

    const gasCardEl = document.getElementById('mini-gas-chip');
    if (gasDetected) {
      if (miniGasEl) {
        miniGasEl.textContent = `XAVF! (${gasPpm} ppm)`;
        miniGasEl.style.color = '#ef4444';
      }
      if (miniGasSvg) {
        miniGasSvg.classList.remove('icon-gas-safe');
        miniGasSvg.classList.add('icon-gas-danger');
      }
      if (gasCardEl) {
        gasCardEl.classList.add('gas-alert-card');
      }
      if (gasAlertBanner) gasAlertBanner.style.display = 'flex';

      if (fullGasEl) {
        fullGasEl.textContent = `${gasPpm} PPM`;
        fullGasEl.style.color = '#ef4444';
      }
      if (fullGasSvg) fullGasSvg.style.stroke = '#ef4444';
    } else {
      if (miniGasEl) {
        miniGasEl.textContent = `Toza (${gasPpm} ppm)`;
        miniGasEl.style.color = '#10b981';
      }
      if (miniGasSvg) {
        miniGasSvg.classList.remove('icon-gas-danger');
        miniGasSvg.classList.add('icon-gas-safe');
      }
      if (gasCardEl) {
        gasCardEl.classList.remove('gas-alert-card');
      }
      if (gasAlertBanner) gasAlertBanner.style.display = 'none';

      if (fullGasEl) {
        fullGasEl.textContent = `${gasPpm} PPM`;
        fullGasEl.style.color = '#10b981';
      }
      if (fullGasSvg) fullGasSvg.style.stroke = '#10b981';
    }

    // Katta modal ko'rsatkichlari (Grid View uchun)
    if (fullTempEl) fullTempEl.textContent = t;
    if (fullHumEl) fullHumEl.textContent = h;
    if (fullPressEl) fullPressEl.textContent = p;
  }

  // 2. Robot Holati tekshiruvi (IDLE ga qaytganda ekranni ham tinch rejimga o'tkazish)
  if (data.state) {
    const isIdle = data.state.includes('KUTISH') || data.state.includes('IDLE');
    if (isIdle && currentActiveView !== 'idle' && currentActiveView !== 'weather') {
      switchView('idle');
    }
  }

  // 3. Ekran Rejimlari
  switch (data.screen_mode) {
    case 'idle_presentation':
      switchView('idle');
      break;

    case 'listening':
    case 'wake_active':
      switchView('listening');
      break;

    case 'thinking':
      switchView('thinking');
      break;

    case 'speaking':
      switchView('speaking', 8000); // 8 soniyadan so'ng avto-qaytish
      if (data.payload && data.payload.text) {
        spokenTextEl.textContent = data.payload.text;
      }
      break;

    case 'vision_scanning':
      switchView('vision');
      if (visionStatusTextEl) {
        visionStatusTextEl.textContent = 'KAMERA FAOLLASHDI: SKANERLASH...';
      }
      if (cameraSnapshotEl) {
        cameraSnapshotEl.src = `/api/camera/stream?t=${Date.now()}`;
      }
      if (hudLaserEl) {
        hudLaserEl.style.display = 'block';
      }
      break;

    case 'vision_result':
      switchView('vision', 9000); // Natija 9 soniya ko'rsatilib yana qaytadi
      if (visionStatusTextEl) {
        visionStatusTextEl.textContent = 'AI VISION: OBYEKTLAR ANIQLANDI';
      }
      if (data.payload && data.payload.image_base64) {
        cameraSnapshotEl.src = data.payload.image_base64;
      }
      if (data.payload && data.payload.detected_objects && detectedTagsListEl) {
        detectedTagsListEl.innerHTML = '';
        data.payload.detected_objects.forEach((obj) => {
          const span = document.createElement('span');
          span.className = 'tag';
          span.textContent = obj.toUpperCase();
          detectedTagsListEl.appendChild(span);
        });
      }
      if (data.payload && data.payload.text && visionSpokenTextEl) {
        visionSpokenTextEl.textContent = data.payload.text;
      }
      break;

    // FOYDALANUVCHI TALABI:
    // Faqatgina mikrofon orqali so'ralganida ekranda aynan shu datchik katta qilib ko'rsatiladi
    // va bir necha soniya turib yana avtomatik default (slideshow) holatiga qaytadi!
    case 'weather_detail': {
      const payload = data.payload || {};
      const target = payload.target_sensor || 'all';
      const revertSec = payload.auto_revert_sec || 7;

      const rawT = (payload.temperature !== undefined) ? payload.temperature : (data.sensors && data.sensors.temp);
      const rawH = (payload.humidity !== undefined) ? payload.humidity : (data.sensors && data.sensors.hum);
      const rawG = (payload.gas_ppm !== undefined) ? payload.gas_ppm : (data.sensors && data.sensors.gas_ppm);
      const isGasDanger = !!(payload.gas_detected || (data.sensors && data.sensors.gas_detected));

      const tText = rawT !== undefined ? `${rawT}°C` : '24.0°C';
      const hText = rawH !== undefined ? `${rawH}%` : '45%';
      const gText = rawG !== undefined ? `${rawG} PPM` : '45 PPM';

      if (sensorSpotlightBox && sensorGridBox) {
        if (target === 'temperature') {
          sensorSpotlightBox.style.display = 'flex';
          sensorGridBox.style.display = 'none';
          sensorSpotlightBox.className = 'sensor-spotlight-card spotlight-temp';
          if (spotlightTitle) spotlightTitle.textContent = 'Xona Harorati';
          if (spotlightVal) spotlightVal.textContent = tText;
          if (spotlightSvg) {
            spotlightSvg.innerHTML = '<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/>';
          }
          const numT = parseFloat(rawT) || 24;
          let statusStr = "Mo'tadil (Optimal: 20°C - 26°C)";
          let barPct = 50;
          if (numT > 27) { statusStr = "Issiq daraja"; barPct = 85; }
          else if (numT < 19) { statusStr = "Salqin daraja"; barPct = 25; }
          if (spotlightStatusText) spotlightStatusText.textContent = statusStr;
          if (spotlightBarFill) spotlightBarFill.style.width = `${barPct}%`;

        } else if (target === 'humidity') {
          sensorSpotlightBox.style.display = 'flex';
          sensorGridBox.style.display = 'none';
          sensorSpotlightBox.className = 'sensor-spotlight-card spotlight-hum';
          if (spotlightTitle) spotlightTitle.textContent = 'Havo Namligi';
          if (spotlightVal) spotlightVal.textContent = hText;
          if (spotlightSvg) {
            spotlightSvg.innerHTML = '<path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/>';
          }
          const numH = parseFloat(rawH) || 45;
          const statusStr = (numH >= 35 && numH <= 65) ? "Qulay me'yor (40% - 60%)" : "Me'yordan farqli";
          if (spotlightStatusText) spotlightStatusText.textContent = statusStr;
          if (spotlightBarFill) spotlightBarFill.style.width = `${Math.min(100, Math.max(10, numH))}%`;

        } else if (target === 'gas') {
          sensorSpotlightBox.style.display = 'flex';
          sensorGridBox.style.display = 'none';
          if (spotlightSvg) {
            spotlightSvg.innerHTML = '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12h6"/><path d="M12 9v6"/>';
          }
          if (isGasDanger || (parseFloat(rawG) || 0) > 80) {
            sensorSpotlightBox.className = 'sensor-spotlight-card spotlight-gas-danger';
            if (spotlightTitle) spotlightTitle.textContent = 'Is Gazi & Tutun';
            if (spotlightVal) spotlightVal.textContent = gText;
            if (spotlightStatusText) spotlightStatusText.textContent = 'DIQQAT! ZARARLI GAZ ANIQLANDI!';
            if (spotlightBarFill) spotlightBarFill.style.width = '100%';
          } else {
            sensorSpotlightBox.className = 'sensor-spotlight-card spotlight-gas-safe';
            if (spotlightTitle) spotlightTitle.textContent = 'Havo Sifati (Is Gazi)';
            if (spotlightVal) spotlightVal.textContent = gText;
            if (spotlightStatusText) spotlightStatusText.textContent = "Havo toza va xavfsiz (Me'yorda)";
            const numG = parseFloat(rawG) || 45;
            if (spotlightBarFill) spotlightBarFill.style.width = `${Math.min(100, Math.max(15, (numG / 100) * 100))}%`;
          }

        } else {
          // 'all' yoki umumiy datchiklar ko'rinishi
          sensorSpotlightBox.style.display = 'none';
          sensorGridBox.style.display = 'flex';
        }
      }

      switchView('weather', revertSec * 1000);
      break;
    }

    default:
      break;
  }
}

// ==============================================================================
// 7. OYNANI KICHRAYTIRISH (MINIMIZE) VA WIFI SOZLAMALARI
// ==============================================================================
const btnMinimizeWindow = document.getElementById('btn-minimize-window');
const btnWifiModalOpen = document.getElementById('btn-wifi-modal-open');
const btnCloseWifiModal = document.getElementById('btn-close-wifi-modal');
const wifiModal = document.getElementById('wifi-modal');
const topWifiLabel = document.getElementById('top-wifi-label');

const wifiIndicatorDot = document.getElementById('wifi-indicator-dot');
const wifiStatusText = document.getElementById('wifi-status-text');
const wifiIpBadge = document.getElementById('wifi-ip-badge');
const btnRescanWifi = document.getElementById('btn-rescan-wifi');
const wifiNetworksList = document.getElementById('wifi-networks-list');
const wifiSsidInput = document.getElementById('wifi-ssid-input');
const wifiPassInput = document.getElementById('wifi-pass-input');
const btnConnectWifi = document.getElementById('btn-connect-wifi');
const btnOpenOsWifi = document.getElementById('btn-open-os-wifi');
const wifiResultMsg = document.getElementById('wifi-result-msg');

// Oynani kichraytirish (Minimize) tugmasi
if (btnMinimizeWindow) {
  btnMinimizeWindow.addEventListener('click', () => {
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    }
    fetch('/api/system/minimize', { method: 'POST' }).catch(() => {});
  });
}

// WiFi modalini ochish
if (btnWifiModalOpen && wifiModal) {
  btnWifiModalOpen.addEventListener('click', () => {
    wifiModal.style.display = 'flex';
    checkWifiStatus();
    scanWifiNetworks();
  });
}

// WiFi modalini yopish
if (btnCloseWifiModal && wifiModal) {
  btnCloseWifiModal.addEventListener('click', () => {
    wifiModal.style.display = 'none';
  });
}

// WiFi holatini tekshirish
function checkWifiStatus() {
  fetch('/api/system/wifi/status')
    .then((r) => r.json())
    .then((data) => {
      if (topWifiLabel) {
        if (data.connected && data.ssid) {
          topWifiLabel.textContent = data.ssid;
        } else {
          topWifiLabel.textContent = 'WiFi yo\'q';
        }
      }
      if (wifiIndicatorDot) {
        wifiIndicatorDot.className = `wifi-indicator-dot ${data.connected ? 'online' : 'offline'}`;
      }
      if (wifiStatusText) {
        wifiStatusText.textContent = data.connected
          ? `Ulandi: ${data.ssid}`
          : 'Ulanmagan (Offline)';
      }
      if (wifiIpBadge) {
        wifiIpBadge.textContent = data.ip ? `IP: ${data.ip}` : 'IP: --';
      }
    })
    .catch(() => {});
}

// Har 15 soniyada WiFi holatini yangilab turish
setInterval(checkWifiStatus, 15000);
checkWifiStatus();

// Tarmoqlarni qidirish (Scan)
function scanWifiNetworks() {
  if (!wifiNetworksList) return;
  wifiNetworksList.innerHTML = '<div class="wifi-empty-hint">Tarmoqlar qidirilmoqda... ⏳</div>';
  fetch('/api/system/wifi/scan')
    .then((r) => r.json())
    .then((data) => {
      if (!data.networks || data.networks.length === 0) {
        wifiNetworksList.innerHTML = '<div class="wifi-empty-hint">Mavjud WiFi tarmoqlari topilmadi</div>';
        return;
      }
      wifiNetworksList.innerHTML = '';
      data.networks.forEach((net) => {
        const item = document.createElement('div');
        item.className = 'wifi-network-item';
        item.innerHTML = `
          <span class="wifi-net-name">${net.ssid}</span>
          <span class="wifi-net-meta">${net.signal}% · ${net.security}</span>
        `;
        item.addEventListener('click', () => {
          document.querySelectorAll('.wifi-network-item').forEach((i) => i.classList.remove('selected'));
          item.classList.add('selected');
          if (wifiSsidInput) wifiSsidInput.value = net.ssid;
          if (wifiPassInput) {
            wifiPassInput.value = '';
            wifiPassInput.focus();
          }
        });
        wifiNetworksList.appendChild(item);
      });
    })
    .catch(() => {
      wifiNetworksList.innerHTML = '<div class="wifi-empty-hint">Tarmoqni qidirishda xatolik yuz berdi</div>';
    });
}

if (btnRescanWifi) {
  btnRescanWifi.addEventListener('click', scanWifiNetworks);
}

// WiFi ga ulanish
if (btnConnectWifi) {
  btnConnectWifi.addEventListener('click', () => {
    const ssid = wifiSsidInput ? wifiSsidInput.value.trim() : '';
    const password = wifiPassInput ? wifiPassInput.value.trim() : '';
    if (!ssid) {
      if (wifiResultMsg) {
        wifiResultMsg.textContent = 'Iltimos, avval tarmoqni tanlang!';
        wifiResultMsg.style.color = '#f59e0b';
      }
      return;
    }
    if (wifiResultMsg) {
      wifiResultMsg.textContent = `'${ssid}' ga ulanmoqda...`;
      wifiResultMsg.style.color = '#00f0ff';
    }
    fetch('/api/system/wifi/connect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ssid, password }),
    })
      .then((r) => r.json())
      .then((res) => {
        if (res.status === 'ok') {
          if (wifiResultMsg) {
            wifiResultMsg.textContent = res.message || 'Muvaffaqiyatli ulandi!';
            wifiResultMsg.style.color = '#10b981';
          }
          checkWifiStatus();
          setTimeout(() => {
            if (wifiModal) wifiModal.style.display = 'none';
          }, 2000);
        } else {
          if (wifiResultMsg) {
            wifiResultMsg.textContent = `Xatolik: ${res.message || "Ulanib bo'lmadi"}`;
            wifiResultMsg.style.color = '#ef4444';
          }
        }
      })
      .catch((err) => {
        if (wifiResultMsg) {
          wifiResultMsg.textContent = `Tarmoq xatosi: ${err.message}`;
          wifiResultMsg.style.color = '#ef4444';
        }
      });
  });
}

// Desktop WiFi sozlamalar oynasini ochish
if (btnOpenOsWifi) {
  btnOpenOsWifi.addEventListener('click', () => {
    fetch('/api/system/wifi/open-gui', { method: 'POST' }).catch(() => {});
    if (wifiResultMsg) {
      wifiResultMsg.textContent = 'Desktop tarmoq oynasi ochilmoqda...';
      wifiResultMsg.style.color = '#10b981';
    }
  });
}

// Boshlash
connectWS();
