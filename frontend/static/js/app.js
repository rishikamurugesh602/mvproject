/**
 * app.js
 * Main application logic: camera, socket, UI state
 */

// ─── DOM refs ─────────────────────────────────────────────────────────────────
const video         = document.getElementById('videoFeed');
const poseCanvas    = document.getElementById('poseCanvas');
const skeletonCanvas= document.getElementById('skeletonCanvas');
const angleCanvas   = document.getElementById('angleGauge');
const traceCanvas   = document.getElementById('angleTrace');
const noCameraMsg   = document.getElementById('noCameraMsg');
const startCameraBtn= document.getElementById('startCameraBtn');
const recBadge      = document.getElementById('recBadge');

const repCountEl    = document.getElementById('repCount');
const calCountEl    = document.getElementById('calCount');
const formScoreEl   = document.getElementById('formScore');
const stageDisplayEl= document.getElementById('stageDisplay');
const stagePillEl   = document.getElementById('stagePill');
const angleValueEl  = document.getElementById('angleValue');
const formMeterFill = document.getElementById('formMeterFill');
const formMeterGlow = document.getElementById('formMeterGlow');
const formMeterPct  = document.getElementById('formMeterPct');
const feedbackList  = document.getElementById('feedbackList');
const exerciseGrid  = document.getElementById('exerciseGrid');
const pbList        = document.getElementById('pbList');
const muscleTags    = document.getElementById('muscleTags');
const sessionTimerEl= document.getElementById('sessionTimer');
const connectionDot = document.getElementById('connectionDot');
const connectionText= document.getElementById('connectionText');
const repFlash      = document.getElementById('repFlash');
const repModal      = document.getElementById('repModal');
const repModalNum   = document.getElementById('repModalNum');
const skelDetected  = document.getElementById('skelDetected');
const repBar        = document.getElementById('repBar');
const resetBtn      = document.getElementById('resetBtn');

// ─── State ────────────────────────────────────────────────────────────────────
let socket = null;
let stream = null;
let captureLoop = null;
let lastReps = 0;
let timerInterval = null;
let sessionStart = Date.now();
let exercises = {};
let currentExercise = 'squat';
let personalBests = {};
let formScore = 0;

// ─── Socket Setup ─────────────────────────────────────────────────────────────
function initSocket() {
  socket = io();

  socket.on('connect', () => {
    setConnectionStatus('connected', 'Connected');
  });

  socket.on('disconnect', () => {
    setConnectionStatus('disconnected', 'Disconnected');
  });

  socket.on('connected', (data) => {
    exercises = data.exercises || {};
    personalBests = data.personal_bests || {};
    currentExercise = data.current || 'squat';
    renderExerciseGrid();
    renderPBList();
  });

  socket.on('pose_data', (data) => {
    updateUI(data);
  });

  socket.on('exercise_changed', (data) => {
    currentExercise = data.exercise;
    document.querySelectorAll('.exercise-card').forEach(c => {
      c.classList.toggle('active', c.dataset.id === currentExercise);
    });
    updateMuscleTags(data.info?.muscles || []);
  });

  socket.on('session_reset', () => {
    lastReps = 0;
    sessionStart = Date.now();
    repCountEl.textContent = '0';
    calCountEl.textContent = '0.0';
    formScoreEl.textContent = '—';
    stageDisplayEl.textContent = '—';
    updateFormMeter(0, false);
    angleValueEl.textContent = '0°';
  });
}

function setConnectionStatus(state, text) {
  connectionDot.className = 'status-dot ' + (state === 'connected' ? 'connected' : state === 'error' ? 'error' : '');
  connectionText.textContent = text;
}

// ─── Camera ───────────────────────────────────────────────────────────────────
async function startCamera() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' },
      audio: false
    });
    video.srcObject = stream;
    video.onloadedmetadata = () => {
      video.play();
      poseCanvas.width = video.videoWidth;
      poseCanvas.height = video.videoHeight;
      noCameraMsg.classList.add('hidden');
      recBadge.style.display = 'flex';
      startCapture();
      startTimer();
    };
  } catch (e) {
    console.error('Camera error:', e);
    setConnectionStatus('error', 'Camera denied');
    noCameraMsg.querySelector('p').textContent = 'Camera access denied';
  }
}

function startCapture() {
  const captureCanvas = document.createElement('canvas');
  const captureCtx = captureCanvas.getContext('2d');

  captureLoop = setInterval(() => {
    if (!video.videoWidth || !socket) return;
    captureCanvas.width = 640;
    captureCanvas.height = 360;
    captureCtx.drawImage(video, 0, 0, 640, 360);
    const imageData = captureCanvas.toDataURL('image/jpeg', 0.6);
    socket.emit('frame', { image: imageData });
  }, 80); // ~12 fps to backend
}

// ─── UI Updates ───────────────────────────────────────────────────────────────
function updateUI(data) {
  if (!data) return;

  // Rep count
  const newReps = data.reps || 0;
  repCountEl.textContent = newReps;
  if (newReps > lastReps) {
    onRepComplete(newReps);
    lastReps = newReps;
  }

  // Rep bar (goal: 10 reps)
  const goal = 10;
  repBar.style.width = Math.min((newReps / goal) * 100, 100) + '%';

  // Calories
  calCountEl.textContent = (data.calories || 0).toFixed(1);

  // Stage
  const stage = data.stage || 'up';
  stageDisplayEl.textContent = stage.toUpperCase();
  stagePillEl.textContent = stage.toUpperCase();
  stagePillEl.className = 'stage-pill ' + stage;

  // Form score — only show when pose detected AND actively moving (reps > 0 or stage changed)
  formScore = data.form_score || 0;
  const hasGoodDetection = data.detected && data.landmarks && data.landmarks.length >= 20;
  const isActivelyExercising = hasGoodDetection && (data.reps > 0 || data.stage === 'down');
  if (isActivelyExercising) {
    formScoreEl.textContent = formScore + '%';
    updateFormMeter(formScore, true);
  } else if (!hasGoodDetection) {
    formScoreEl.textContent = '—';
    updateFormMeter(0, false);
  }

  // Angle
  const angle = data.primary_angle || 0;
  angleValueEl.textContent = Math.round(angle) + '°';
  drawAngleGauge(angleCanvas, angle);
  updateAngleTrace(traceCanvas, angle);

  // Pose overlay
  if (data.landmarks && data.landmarks.length > 0) {
    drawPoseOverlay(poseCanvas, data.landmarks, formScore);
    drawSkeletonPanel(skeletonCanvas, data.landmarks);
    skelDetected.textContent = 'Pose detected ✓';
    skelDetected.style.color = 'rgba(0,255,136,0.6)';
  } else {
    drawSkeletonPanel(skeletonCanvas, null);
    skelDetected.textContent = 'No pose detected';
    skelDetected.style.color = 'rgba(100,100,160,0.8)';
  }

  // Feedback
  if (data.feedback && data.feedback.length > 0) {
    renderFeedback(data.feedback);
  }
}

function updateFormMeter(score, active) {
  if (!active) {
    formMeterFill.style.width = '0%';
    formMeterGlow.style.left = '0%';
    formMeterPct.textContent = '—';
    return;
  }
  formMeterFill.style.width = score + '%';
  formMeterGlow.style.left = score + '%';
  formMeterPct.textContent = score + '%';
}

// ─── Feedback Renderer ────────────────────────────────────────────────────────
let lastFeedbackHash = '';
function renderFeedback(items) {
  const hash = items.map(f => f.type + f.msg).join('|');
  if (hash === lastFeedbackHash) return;
  lastFeedbackHash = hash;

  feedbackList.innerHTML = '';
  items.forEach(fb => {
    const div = document.createElement('div');
    div.className = 'feedback-item ' + (fb.type || 'info');
    const iconMap = { success: '✓', warning: '!', error: '✕', info: 'ℹ' };
    div.innerHTML = `
      <div class="fb-icon">${iconMap[fb.type] || 'ℹ'}</div>
      <div class="fb-text">
        <strong>${escapeHtml(fb.msg)}</strong>
        <span>${escapeHtml(fb.tip || '')}</span>
      </div>`;
    feedbackList.appendChild(div);
  });
}

function escapeHtml(str) {
  return (str || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

// ─── Rep Complete ─────────────────────────────────────────────────────────────
function onRepComplete(count) {
  // Flash on video
  repFlash.classList.remove('show');
  void repFlash.offsetWidth; // reflow
  repFlash.classList.add('show');

  // Side modal
  repModalNum.textContent = count;
  repModal.classList.remove('show');
  void repModal.offsetWidth;
  repModal.classList.add('show');

  setTimeout(() => {
    repFlash.classList.remove('show');
    repModal.classList.remove('show');
  }, 1200);

  // Update personal best
  if (!personalBests[currentExercise] || count > personalBests[currentExercise]) {
    personalBests[currentExercise] = count;
    renderPBList();
  }
}

// ─── Exercise Grid ────────────────────────────────────────────────────────────
function renderExerciseGrid() {
  exerciseGrid.innerHTML = '';
  Object.entries(exercises).forEach(([id, ex]) => {
    const card = document.createElement('div');
    card.className = 'exercise-card' + (id === currentExercise ? ' active' : '');
    card.dataset.id = id;
    card.innerHTML = `
      <span class="ex-icon">${ex.icon || '💪'}</span>
      <span class="ex-name">${ex.name}</span>`;
    card.addEventListener('click', () => selectExercise(id, ex));
    exerciseGrid.appendChild(card);
  });
  // update muscles for current
  if (exercises[currentExercise]) {
    updateMuscleTags(exercises[currentExercise].muscles || []);
  }
}

function selectExercise(id, ex) {
  currentExercise = id;
  socket.emit('set_exercise', { exercise: id });
  lastReps = 0;
  document.querySelectorAll('.exercise-card').forEach(c => {
    c.classList.toggle('active', c.dataset.id === id);
  });
  updateMuscleTags(ex.muscles || []);
  // clear feedback
  feedbackList.innerHTML = `
    <div class="feedback-item info">
      <div class="fb-icon">ℹ</div>
      <div class="fb-text"><strong>${ex.name} selected</strong><span>Get into position and start!</span></div>
    </div>`;
  lastFeedbackHash = '';
}

function updateMuscleTags(muscles) {
  muscleTags.innerHTML = '';
  muscles.forEach(m => {
    const tag = document.createElement('span');
    tag.className = 'muscle-tag';
    tag.textContent = m;
    muscleTags.appendChild(tag);
  });
}

// ─── Personal Bests ───────────────────────────────────────────────────────────
function renderPBList() {
  pbList.innerHTML = '';
  Object.entries(personalBests).forEach(([id, val]) => {
    const name = exercises[id]?.name || id;
    const item = document.createElement('div');
    item.className = 'pb-item';
    item.innerHTML = `<span class="pb-name">${name}</span><span class="pb-val">${val}</span>`;
    pbList.appendChild(item);
  });
}

// ─── Session Timer ────────────────────────────────────────────────────────────
function startTimer() {
  sessionStart = Date.now();
  clearInterval(timerInterval);
  timerInterval = setInterval(() => {
    const elapsed = Math.floor((Date.now() - sessionStart) / 1000);
    const m = String(Math.floor(elapsed / 60)).padStart(2, '0');
    const s = String(elapsed % 60).padStart(2, '0');
    sessionTimerEl.textContent = `${m}:${s}`;
  }, 1000);
}

// ─── Reset ────────────────────────────────────────────────────────────────────
resetBtn.addEventListener('click', () => {
  if (socket) socket.emit('reset_session', {});
  lastReps = 0;
  sessionStart = Date.now();
});

// ─── Canvas resize observer ───────────────────────────────────────────────────
const resizeObserver = new ResizeObserver(() => {
  if (video.videoWidth) {
    poseCanvas.width = video.offsetWidth;
    poseCanvas.height = video.offsetHeight;
  }
});
resizeObserver.observe(video);

// ─── Init ─────────────────────────────────────────────────────────────────────
startCameraBtn.addEventListener('click', startCamera);

window.addEventListener('load', () => {
  initSocket();
  // Auto-try camera
  setTimeout(startCamera, 500);
  // Draw empty state
  drawGhostSkeleton(skeletonCanvas.getContext('2d'), skeletonCanvas.width, skeletonCanvas.height);
  drawAngleGauge(angleCanvas, 0);
});