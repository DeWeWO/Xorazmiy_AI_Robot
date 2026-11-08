// XORAZMIY AI ROBOT - Chest Display Frontend Client
const views = {
  idle: document.getElementById('view-idle'),
  listening: document.getElementById('view-listening'),
  thinking: document.getElementById('view-thinking'),
  speaking: document.getElementById('view-speaking'),
  vision: document.getElementById('view-vision'),
  weather: document.getElementById('view-weather'),
};

const clockEl = document.getElementById('clock-display');
const stateTagEl = document.getElementById('current-state-tag');
const spokenTextEl = document.getElementById('spoken-text');
const miniTempEl = document.getElementById('mini-temp');
const miniHumEl = document.getElementById('mini-hum');
const fullTempEl = document.getElementById('full-temp');
const fullHumEl = document.getElementById('full-hum');
const fullPressEl = document.getElementById('full-press');
const cameraSnapshotEl = document.getElementById('camera-snapshot');
const detectedTagsListEl = document.getElementById('detected-tags-list');

// Soatni yangilash
function updateClock() {
  const now = new Date();
  clockEl.textContent = now.toTimeString().split(' ')[0];
}
setInterval(updateClock, 1000);
updateClock();

// Ekranni almashtirish funksiyasi
function switchView(viewName) {
  Object.keys(views).forEach(key => {
    if (views[key]) views[key].classList.remove('active');
  });

  if (views[viewName]) {
    views[viewName].classList.add('active');
  } else {
    views.idle.classList.add('active');
  }
}

// WebSocket ulanishi
let socket = null;

function connectWS() {
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${wsProtocol}//${window.location.host}/ws`;

  socket = new WebSocket(wsUrl);

  socket.onopen = () => {
    console.log('[WS] Chest Display serverga ulandi');
    document.getElementById('system-status-dot').style.backgroundColor = '#10b981';
  };

  socket.onclose = () => {
    console.warn('[WS] Ulanish uzildi, qayta ulanmoqda...');
    document.getElementById('system-status-dot').style.backgroundColor = '#ef4444';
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
  // Holat yorlig'ini yangilash
  if (data.state) {
    stateTagEl.textContent = data.state;
    const isIdle = data.state.includes('KUTISH') || data.state.includes('IDLE');
    document.querySelectorAll('.dev-btn').forEach(btn => {
      btn.disabled = !isIdle;
      btn.style.opacity = isIdle ? '1' : '0.5';
      btn.style.cursor = isIdle ? 'pointer' : 'not-allowed';
    });
  }

  // Datchiklar ma'lumoti
  if (data.sensors) {
    const t = `${data.sensors.temperature}°C`;
    const h = `${data.sensors.humidity}% RH`;
    miniTempEl.textContent = t;
    miniHumEl.textContent = h;
    if (fullTempEl) fullTempEl.textContent = t;
    if (fullHumEl) fullHumEl.textContent = h;
    if (fullPressEl && data.sensors.pressure) {
      fullPressEl.textContent = `${data.sensors.pressure} hPa`;
    }
  }

  // Ekran rejimlari
  switch (data.screen_mode) {
    case 'idle_presentation':
      switchView('idle');
      break;

    case 'listening':
      switchView('listening');
      break;

    case 'thinking':
      switchView('thinking');
      break;

    case 'speaking':
      switchView('speaking');
      if (data.payload && data.payload.text) {
        spokenTextEl.textContent = data.payload.text;
      }
      break;

    case 'vision_result':
      switchView('vision');
      if (data.payload && data.payload.image_base64) {
        cameraSnapshotEl.src = data.payload.image_base64;
      }
      if (data.payload && data.payload.detected_objects) {
        detectedTagsListEl.innerHTML = '';
        data.payload.detected_objects.forEach(obj => {
          const span = document.createElement('span');
          span.className = 'tag';
          span.textContent = obj;
          detectedTagsListEl.appendChild(span);
        });
      }
      break;

    case 'weather_detail':
      switchView('weather');
      break;

    default:
      switchView('idle');
      break;
  }
}

connectWS();

// Dasturchi test boshqaruv funksiyalari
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

