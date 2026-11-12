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
const miniGasIconEl = document.getElementById('mini-gas-icon');
const gasAlertBanner = document.getElementById('gas-alert-banner');

// Katta datchik modal elementlari
const fullTempEl = document.getElementById('full-temp');
const fullHumEl = document.getElementById('full-hum');
const fullGasEl = document.getElementById('full-gas');
const fullGasBox = document.getElementById('full-gas-box');
const fullGasIcon = document.getElementById('full-gas-icon');
const fullPressEl = document.getElementById('full-press');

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

    // Burchakdagi doimiy kichik widget
    if (miniTempEl) miniTempEl.textContent = t;
    if (miniHumEl) miniHumEl.textContent = h;

    if (gasDetected) {
      if (miniGasEl) {
        miniGasEl.textContent = 'XAVFLI GAZ!';
        miniGasEl.style.color = '#ef4444';
      }
      if (miniGasIconEl) miniGasIconEl.textContent = '🔴';
      if (gasAlertBanner) gasAlertBanner.style.display = 'flex';

      if (fullGasEl) {
        fullGasEl.textContent = `${gasPpm} PPM`;
        fullGasEl.style.color = '#ef4444';
      }
      if (fullGasIcon) fullGasIcon.textContent = '⚠️';
    } else {
      if (miniGasEl) {
        miniGasEl.textContent = 'Havo toza';
        miniGasEl.style.color = '#10b981';
      }
      if (miniGasIconEl) miniGasIconEl.textContent = '🟢';
      if (gasAlertBanner) gasAlertBanner.style.display = 'none';

      if (fullGasEl) {
        fullGasEl.textContent = `${gasPpm} PPM`;
        fullGasEl.style.color = '#10b981';
      }
      if (fullGasIcon) fullGasIcon.textContent = '🍃';
    }

    // Katta modal ko'rsatkichlari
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
        visionStatusTextEl.textContent = '🟢 AI VISION: OBYEKTLAR ANIQLANDI';
      }
      if (data.payload && data.payload.image_base64) {
        cameraSnapshotEl.src = data.payload.image_base64;
      }
      if (data.payload && data.payload.detected_objects && detectedTagsListEl) {
        detectedTagsListEl.innerHTML = '';
        data.payload.detected_objects.forEach((obj) => {
          const span = document.createElement('span');
          span.className = 'tag';
          span.textContent = `📍 ${obj.toUpperCase()}`;
          detectedTagsListEl.appendChild(span);
        });
      }
      if (data.payload && data.payload.text && visionSpokenTextEl) {
        visionSpokenTextEl.textContent = data.payload.text;
      }
      break;

    // FOYDALANUVCHI TALABI:
    // Faqatgina mikrofon orqali so'ralganida ekranda datchiklar katta qilib ko'rsatiladi
    // va 7 soniya turib yana avtomatik default (slideshow) holatiga qaytadi!
    case 'weather_detail':
      switchView('weather', 7000);
      break;

    default:
      break;
  }
}

// Boshlash
connectWS();
