// The operator sees only measured samples in the charts and camera overlay.
const el = id => document.getElementById(id);
const history = [];
const seconds = 10;

function trace(id, series, limit, color) {
  const canvas = el(id);
  const g = canvas.getContext('2d');
  const {width, height} = canvas;
  g.clearRect(0, 0, width, height);
  g.lineWidth = 1.5;
  g.strokeStyle = '#d8ddd5';
  g.beginPath();
  for (let i = 0; i <= seconds; i++) {
    const x = width * i / seconds;
    g.moveTo(x, 0);
    g.lineTo(x, height);
  }
  g.moveTo(0, height / 2);
  g.lineTo(width, height / 2);
  g.stroke();
  g.lineWidth = 4;
  g.strokeStyle = color;
  g.beginPath();
  let last;
  for (const sample of history) {
    const x = width * (1 - (history.at(-1)[0] - sample[0]) / seconds);
    const y = height * (.5 - .46 * sample[series] / limit);
    if (last === undefined || sample[0] - last > .7) g.moveTo(x, y);
    else g.lineTo(x, y);
    last = sample[0];
  }
  g.stroke();
}

export function measurements(state) {
  const {velocity, position} = state;
  const degrees = value => value * 180 / Math.PI;
  const fixed = (x, digits) => Number(x.toFixed(digits)).toFixed(digits);
  el('speed').textContent = velocity ? fixed(velocity[0], 3) : '—';
  el('yaw').textContent = velocity ? fixed(degrees(velocity[1]), 1) : '—';
  el('pan').textContent = position ? fixed(degrees(position[0]), 1) + '°' : '—';
  el('tilt').textContent = position ? fixed(degrees(position[1]), 1) + '°' : '—';
  const time = performance.now() / 1000;
  if (!velocity || (history.length && state.time < history.at(-1)[3])) history.length = 0;
  while (history.length && time - history[0][0] > seconds) history.shift();
  if (velocity) history.push([time, ...velocity, state.time]);
  trace('speedTrace', 1, state.max_linear || 1, '#23644a');
  trace('yawTrace', 2, state.max_angular || 1, '#ac492d');
}

async function camera() {
  const status = el('cameraState');
  try {
    if (document.hidden) return;
    const response = await fetch('/api/gym/camera', {cache:'no-store', signal:AbortSignal.timeout(4000)});
    if (!response.ok) throw Error();
    const {width, height, rgb} = await response.json();
    const data = atob(rgb);
    const canvas = el('feed');
    if (data.length !== 3 * width * height) throw Error();
    if (width !== canvas.width || height !== canvas.height) {
      canvas.width = width;
      canvas.height = height;
    }
    const ctx = canvas.getContext('2d');
    const frame = ctx.createImageData(width, height);
    for (let src = 0, dst = 0; src < data.length; dst += 4) {
      frame.data[dst] = data.charCodeAt(src++);
      frame.data[dst + 1] = data.charCodeAt(src++);
      frame.data[dst + 2] = data.charCodeAt(src++);
      frame.data[dst + 3] = 255;
    }
    ctx.putImageData(frame, 0, 0);
    status.textContent = 'Live camera';
    status.className = 'live';
    el('cameraSize').textContent = width + ' × ' + height;
  } catch {
    status.textContent = 'Camera unavailable';
    status.className = '';
    el('feed').getContext('2d').clearRect(0, 0, el('feed').width, el('feed').height);
  } finally {
    setTimeout(camera, document.hidden ? 600 : 120);
  }
}
camera();
