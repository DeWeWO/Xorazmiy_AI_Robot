// XORAZMIY AI ROBOT - Chest Display Frontend Client (Senior Grade)

// 1. Ekran Panellari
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
const stateTagEl = document.getElementById('current-state-tag');
const spokenTextEl = document.getElementById('spoken-text');
const miniTempEl = document.getElementById('mini-temp');
const miniHumEl = document.getElementById('mini-hum');
const slideTempEl = document.getElementById('slide-temp');
const slideHumEl = document.getElementById('slide-hum');
const slidePressEl = document.getElementById('slide-press');
const fullTempEl = document.getElementById('full-temp');
const fullHumEl = document.getElementById('full-hum');
const fullPressEl = document.getElementById('full-press');

// Vision elementlari
const cameraSnapshotEl = document.getElementById('camera-snapshot');
const visionStatusTextEl = document.getElementById('vision-status-text');
const visionSpokenTextEl = document.getElementById('vision-spoken-text');
const detectedTagsListEl = document.getElementById('detected-tags-list');
const hudLaserEl = document.getElementById('hud-laser');

// 3. Soat va Vaqt
function updateClock() {
  const now = new Date();
  clockEl.textContent = now.toTimeString().split(' ')[0];
}
setInterval(updateClock, 1000);
updateClock();

// 4. Ekranni Almashtirish (View Switcher)
let currentActiveView = 'idle';

function switchView(viewName) {
  currentActiveView = viewName;
  Object.keys(views).forEach(key => {
    if (views[key]) views[key].classList.remove('active');
  });

  if (views[viewName]) {
    views[viewName].classList.add('active');
  } else {
    views.idle.classList.add('active');
  }

  // Karusel boshqaruvi: Faqat IDLE rejimida aylanadi
  if (viewName === 'idle') {
    startCarousel();
  } else {
    stopCarousel();
  }
}

// 5. Futuristik Taqdimot Karuseli (Presentation Carousel Engine)
const slides = document.querySelectorAll('.slide');
const dots = document.querySelectorAll('.carousel-dots .dot');
const progressBar = document.getElementById('carousel-progress-bar');
let currentSlideIndex = 0;
let carouselTimer = null;
let progressTimer = null;
const SLIDE_DURATION = 7000; // 7 soniya
let progressStartTime = 0;

function showSlide(index) {
  slides.forEach((s, idx) => {
    s.classList.toggle('active', idx === index);
  });
  dots.forEach((d, idx) => {
    d.classList.toggle('active', idx === index);
  });
  currentSlideIndex = index;
}

function nextSlide() {
  let nextIdx = (currentSlideIndex + 1) % slides.length;
  showSlide(nextIdx);
  resetProgress();
}

function prevSlide() {
  let prevIdx = (currentSlideIndex - 1 + slides.length) % slides.length;
  showSlide(prevIdx);
  resetProgress();
}

function goToSlide(index) {
  showSlide(index);
  resetProgress();
}

function resetProgress() {
  progressStartTime = Date.now();
  if (progressBar) progressBar.style.width = '0%';
}

function startCarousel() {
  stopCarousel();
  resetProgress();

  progressTimer = setInterval(() => {
    const elapsed = Date.now() - progressStartTime;
    const pct = Math.min((elapsed / SLIDE_DURATION) * 100, 100);
    if (progressBar) progressBar.style.width = `${pct}%`;

    if (elapsed >= SLIDE_DURATION) {
      nextSlide();
    }
  }, 50);
}

function stopCarousel() {
  if (progressTimer) {
    clearInterval(progressTimer);
    progressTimer = null;
  }
  if (progressBar) progressBar.style.width = '0%';
}

// Boshlang'ich karuselni ishga tushirish
startCarousel();

// 6. WebSocket Ulanishi va Boshqaruvi
let socket = null;

function connectWS() {
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${wsProtocol}//${window.location.host}/ws`;

  socket = new WebSocket(wsUrl);

  socket.onopen = () => {
    console.log('[WS] Chest Display serverga ulandi');
    document.getElementById('system-status-dot').style.backgroundColor = '#10b981';
    document.getElementById('online-badge').textContent = 'ONLINE';
    document.getElementById('online-badge').style.borderColor = '#10b981';
    document.getElementById('online-badge').style.color = '#10b981';
  };

  socket.onclose = () => {
    console.warn('[WS] Ulanish uzildi, 2s da qayta ulanadi...');
    document.getElementById('system-status-dot').style.backgroundColor = '#ef4444';
    document.getElementById('online-badge').textContent = 'RECONNECT';
    document.getElementById('online-badge').style.borderColor = '#ef4444';
    document.getElementById('online-badge').style.color = '#ef4444';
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
  // 1. Robot Holatini Yangilash
  if (data.state) {
    stateTagEl.textContent = data.state;
    const isIdle = data.state.includes('KUTISH') || data.state.includes('IDLE');
    document.querySelectorAll('.dev-btn').forEach(btn => {
      btn.disabled = !isIdle;
      btn.style.opacity = isIdle ? '1' : '0.5';
      btn.style.cursor = isIdle ? 'pointer' : 'not-allowed';
    });
  }

  // 2. Datchiklar Telemetriyasi (Harorat, Namlik, Is Gazi)
  if (data.sensors) {
    const rawT = data.sensors.temp !== undefined ? data.sensors.temp : data.sensors.temperature;
    const rawH = data.sensors.hum !== undefined ? data.sensors.hum : data.sensors.humidity;
    const t = `${rawT}°C`;
    const h = `${rawH}%`;
    const p = data.sensors.pressure ? `${data.sensors.pressure} hPa` : '1013 hPa';
    const gasPpm = data.sensors.gas_ppm !== undefined ? data.sensors.gas_ppm : 45;
    const gasDetected = !!data.sensors.gas_detected;

    miniTempEl.textContent = t;
    miniHumEl.textContent = `${rawH}% RH`;
    
    const miniGasEl = document.getElementById('mini-gas');
    const miniGasIconEl = document.getElementById('mini-gas-icon');
    const fullGasEl = document.getElementById('full-gas');
    const gasAlertBanner = document.getElementById('gas-alert-banner');

    if (gasDetected) {
      if (miniGasEl) { miniGasEl.textContent = 'XAVFLI GAZ!'; miniGasEl.style.color = '#ef4444'; }
      if (miniGasIconEl) miniGasIconEl.textContent = '🔴';
      if (fullGasEl) { fullGasEl.textContent = `${gasPpm} PPM (XAVF!)`; fullGasEl.style.color = '#ef4444'; }
      if (gasAlertBanner) gasAlertBanner.style.display = 'flex';
    } else {
      if (miniGasEl) { miniGasEl.textContent = 'Havo toza'; miniGasEl.style.color = '#10b981'; }
      if (miniGasIconEl) miniGasIconEl.textContent = '🟢';
      if (fullGasEl) { fullGasEl.textContent = `${gasPpm} PPM`; fullGasEl.style.color = '#00f0ff'; }
      if (gasAlertBanner) gasAlertBanner.style.display = 'none';
    }

    if (slideTempEl) slideTempEl.textContent = t;
    if (slideHumEl) slideHumEl.textContent = h;
    if (slidePressEl) slidePressEl.textContent = p;

    if (fullTempEl) fullTempEl.textContent = t;
    if (fullHumEl) fullHumEl.textContent = h;
    if (fullPressEl) fullPressEl.textContent = p;
  }

  // 3. Ekran Rejimlari
  switch (data.screen_mode) {
    
    // A) IDLE / Slaydlar Karuseli
    case 'idle_presentation':
      switchView('idle');
      break;

    // B) Tinglash (Listening Waves)
    case 'listening':
      switchView('listening');
      break;

    // C) O'ylash (Thinking Core)
    case 'thinking':
      switchView('thinking');
      break;

    // D) Gapirish (Speaking / Subtitle)
    case 'speaking':
      switchView('speaking');
      if (data.payload && data.payload.text) {
        spokenTextEl.textContent = data.payload.text;
      }
      break;

    // E) Kamera Skanerlash (1.0s Oldindan Ochilish)
    case 'vision_scanning':
      switchView('vision');
      if (visionStatusTextEl) {
        visionStatusTextEl.textContent = 'KAMERA FAOLLASHDI: 1.0s SKANERLASH REJIMI...';
      }
      if (visionSpokenTextEl) {
        visionSpokenTextEl.textContent = 'Kamera faollashtirildi. 1 soniyadan so\'ng kadr olinadi...';
      }
      // Jonli oqim yoki yangilangan kadr
      if (cameraSnapshotEl) {
        cameraSnapshotEl.src = `/api/camera/stream?t=${Date.now()}`;
      }
      if (hudLaserEl) {
        hudLaserEl.style.display = 'block';
      }
      break;

    // F) Kamera Tahlili Natijasi (TTS Tugaguncha Ochiq Turadi!)
    case 'vision_result':
      switchView('vision');
      if (visionStatusTextEl) {
        visionStatusTextEl.textContent = '🟢 AI VISION ANALYZED: OBYEKTLAR ANIQLANDI';
      }
      
      // Olingan surat
      if (data.payload && data.payload.image_base64) {
        cameraSnapshotEl.src = data.payload.image_base64;
      }
      
      // Aniqlangan obyektlar teglari
      if (data.payload && data.payload.detected_objects && detectedTagsListEl) {
        detectedTagsListEl.innerHTML = '';
        data.payload.detected_objects.forEach(obj => {
          const span = document.createElement('span');
          span.className = 'tag';
          span.textContent = `📍 ${obj.toUpperCase()}`;
          detectedTagsListEl.appendChild(span);
        });
      }

      // Robot gapirayotgan subtitr
      if (data.payload && data.payload.text && visionSpokenTextEl) {
        visionSpokenTextEl.textContent = data.payload.text;
      }
      break;

    // G) Datchiklar Batafsil
    case 'weather_detail':
      switchView('weather');
      break;

    default:
      switchView('idle');
      break;
  }
}

// 7. Dasturchi va Ko'rgazma Interaktiv Test Funksiyalari
function triggerWake() {
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ action: 'wake' }));
  }
}

function askQuestion(query) {
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ action: 'ask', query: query }));
  }
}

function triggerGesture(name) {
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ action: 'gesture', name: name }));
  }
}

function setEye(state) {
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ action: 'eye', state: state }));
  }
}

// Boshlash
connectWS();
