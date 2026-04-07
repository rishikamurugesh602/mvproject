/**
 * pose_renderer.js
 * Draws MediaPipe skeleton overlay on the video canvas and
 * a clean stick-figure skeleton in the side panel.
 */

const CONNECTIONS = [
  // Face
  [0,1],[1,2],[2,3],[3,7],[0,4],[4,5],[5,6],[6,8],
  // Torso
  [11,12],[11,23],[12,24],[23,24],
  // Left arm
  [11,13],[13,15],[15,17],[15,19],[15,21],[17,19],
  // Right arm
  [12,14],[14,16],[16,18],[16,20],[16,22],[18,20],
  // Left leg
  [23,25],[25,27],[27,29],[27,31],[29,31],
  // Right leg
  [24,26],[26,28],[28,30],[28,32],[30,32],
];

const KEY_CONNECTIONS = [
  [11,13],[13,15], // left arm
  [12,14],[14,16], // right arm
  [11,12],         // shoulders
  [11,23],[12,24], // torso
  [23,24],         // hips
  [23,25],[25,27], // left leg
  [24,26],[26,28], // right leg
];

// Angle trace buffer
const angleTraceBuffer = [];
const TRACE_MAX = 120;

/**
 * Draw pose skeleton on overlay canvas
 */
function drawPoseOverlay(canvas, landmarks, formScore) {
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  if (!landmarks || landmarks.length === 0) return;

  const w = canvas.width;
  const h = canvas.height;

  // Score-based color
  let color = '#00ff88';
  let glowColor = 'rgba(0,255,136,0.6)';
  if (formScore < 60) { color = '#ff3366'; glowColor = 'rgba(255,51,102,0.6)'; }
  else if (formScore < 80) { color = '#ffaa00'; glowColor = 'rgba(255,170,0,0.6)'; }

  // Draw connections
  ctx.save();
  ctx.shadowBlur = 6;
  ctx.shadowColor = glowColor;
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.globalAlpha = 0.8;

  for (const [a, b] of KEY_CONNECTIONS) {
    const lmA = landmarks[a];
    const lmB = landmarks[b];
    if (!lmA || !lmB) continue;
    if (lmA.vis < 0.4 || lmB.vis < 0.4) continue;
    ctx.beginPath();
    ctx.moveTo(lmA.x * w, lmA.y * h);
    ctx.lineTo(lmB.x * w, lmB.y * h);
    ctx.stroke();
  }

  // Draw joint dots
  ctx.shadowBlur = 10;
  for (const [a, b] of KEY_CONNECTIONS) {
    [a, b].forEach(i => {
      const lm = landmarks[i];
      if (!lm || lm.vis < 0.4) return;
      ctx.beginPath();
      ctx.arc(lm.x * w, lm.y * h, 4, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();
    });
  }

  ctx.restore();
}

/**
 * Draw minimal stick figure skeleton in side panel
 */
function drawSkeletonPanel(canvas, landmarks) {
  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (!landmarks || landmarks.length === 0) {
    ctx.fillStyle = 'rgba(100,100,160,0.15)';
    ctx.fillRect(0, 0, w, h);
    drawGhostSkeleton(ctx, w, h);
    return;
  }

  ctx.fillStyle = 'rgba(10,10,25,0.4)';
  ctx.fillRect(0, 0, w, h);

  const pad = 20;
  // Find bounding box
  const visible = landmarks.filter(lm => lm.vis > 0.3);
  if (visible.length < 5) { drawGhostSkeleton(ctx, w, h); return; }

  const xs = visible.map(l => l.x);
  const ys = visible.map(l => l.y);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);

  const scaleX = (w - pad*2) / (maxX - minX || 1);
  const scaleY = (h - pad*2) / (maxY - minY || 1);
  const scale = Math.min(scaleX, scaleY);

  const offX = pad + ((w - pad*2) - (maxX - minX) * scale) / 2;
  const offY = pad;

  function project(lm) {
    return [
      offX + (lm.x - minX) * scale,
      offY + (lm.y - minY) * scale
    ];
  }

  // Draw bone connections
  ctx.save();
  ctx.strokeStyle = 'rgba(0,255,136,0.5)';
  ctx.lineWidth = 1.5;
  ctx.lineCap = 'round';

  for (const [a, b] of KEY_CONNECTIONS) {
    const lmA = landmarks[a], lmB = landmarks[b];
    if (!lmA || !lmB || lmA.vis < 0.3 || lmB.vis < 0.3) continue;
    const [ax, ay] = project(lmA);
    const [bx, by] = project(lmB);
    ctx.beginPath();
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, by);
    ctx.stroke();
  }

  // Draw joints
  const jointIndices = [11,12,13,14,15,16,23,24,25,26,27,28];
  for (const i of jointIndices) {
    const lm = landmarks[i];
    if (!lm || lm.vis < 0.3) continue;
    const [x, y] = project(lm);
    ctx.beginPath();
    ctx.arc(x, y, 3, 0, Math.PI * 2);
    ctx.fillStyle = '#00ff88';
    ctx.fill();
  }

  // Head
  const nose = landmarks[0];
  if (nose && nose.vis > 0.3) {
    const [nx, ny] = project(nose);
    ctx.beginPath();
    ctx.arc(nx, ny, 8, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(0,255,136,0.6)';
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }

  ctx.restore();
}

/**
 * Ghost skeleton (no detection)
 */
function drawGhostSkeleton(ctx, w, h) {
  ctx.save();
  ctx.strokeStyle = 'rgba(100,100,160,0.2)';
  ctx.lineWidth = 1.5;
  ctx.lineCap = 'round';

  // Simple stick figure
  const cx = w / 2;
  const sy = 20;

  // Head
  ctx.beginPath();
  ctx.arc(cx, sy + 10, 10, 0, Math.PI * 2);
  ctx.stroke();

  // Body
  ctx.beginPath(); ctx.moveTo(cx, sy+20); ctx.lineTo(cx, sy+65); ctx.stroke();
  // Arms
  ctx.beginPath(); ctx.moveTo(cx-25, sy+35); ctx.lineTo(cx+25, sy+35); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx-25, sy+35); ctx.lineTo(cx-18, sy+55); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx+25, sy+35); ctx.lineTo(cx+18, sy+55); ctx.stroke();
  // Legs
  ctx.beginPath(); ctx.moveTo(cx, sy+65); ctx.lineTo(cx-18, sy+95); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx, sy+65); ctx.lineTo(cx+18, sy+95); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx-18, sy+95); ctx.lineTo(cx-14, sy+120); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx+18, sy+95); ctx.lineTo(cx+14, sy+120); ctx.stroke();

  ctx.restore();
}

/**
 * Draw angle gauge (semicircle)
 */
function drawAngleGauge(canvas, angle) {
  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  const cx = w / 2;
  const cy = h - 10;
  const r = 65;

  // Background arc
  ctx.beginPath();
  ctx.arc(cx, cy, r, Math.PI, 0, false);
  ctx.strokeStyle = 'rgba(255,255,255,0.06)';
  ctx.lineWidth = 10;
  ctx.lineCap = 'round';
  ctx.stroke();

  // Value arc
  const fraction = Math.min(angle / 180, 1);
  let color = '#00ff88';
  if (angle < 60) color = '#3399ff';
  else if (angle > 150) color = '#ffaa00';

  ctx.beginPath();
  ctx.arc(cx, cy, r, Math.PI, Math.PI + fraction * Math.PI, false);
  ctx.strokeStyle = color;
  ctx.lineWidth = 10;
  ctx.lineCap = 'round';
  ctx.shadowColor = color;
  ctx.shadowBlur = 8;
  ctx.stroke();
  ctx.shadowBlur = 0;

  // Tick marks
  ctx.strokeStyle = 'rgba(255,255,255,0.15)';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 180; i += 30) {
    const rad = Math.PI + (i / 180) * Math.PI;
    const inner = r - 6;
    const outer = r + 2;
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(rad) * inner, cy + Math.sin(rad) * inner);
    ctx.lineTo(cx + Math.cos(rad) * outer, cy + Math.sin(rad) * outer);
    ctx.stroke();
  }
}

/**
 * Draw scrolling angle trace
 */
function updateAngleTrace(canvas, angle) {
  angleTraceBuffer.push(angle);
  if (angleTraceBuffer.length > TRACE_MAX) angleTraceBuffer.shift();

  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (angleTraceBuffer.length < 2) return;

  // Grid lines
  ctx.strokeStyle = 'rgba(255,255,255,0.05)';
  ctx.lineWidth = 0.5;
  [30, 60, 90, 120, 150].forEach(v => {
    const y = h - (v / 180) * h;
    ctx.beginPath();
    ctx.moveTo(0, y); ctx.lineTo(w, y);
    ctx.stroke();
  });

  // Trace line
  ctx.beginPath();
  ctx.strokeStyle = '#00ff88';
  ctx.lineWidth = 1.5;
  ctx.shadowColor = 'rgba(0,255,136,0.5)';
  ctx.shadowBlur = 4;

  angleTraceBuffer.forEach((val, i) => {
    const x = (i / (TRACE_MAX - 1)) * w;
    const y = h - (val / 180) * h;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  // Fill under curve
  ctx.shadowBlur = 0;
  ctx.lineTo(w, h);
  ctx.lineTo(0, h);
  ctx.closePath();
  ctx.fillStyle = 'rgba(0,255,136,0.05)';
  ctx.fill();
}