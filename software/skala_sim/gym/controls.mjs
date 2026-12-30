import { measurements } from './feedback.mjs';

const el = id => document.getElementById(id);
const axes = new Map();
const tracks = ['left_track', 'right_track'];
const head = ['camera_pan', 'camera_tilt'];
const labels = ['Left track', 'Right track', 'Pan', 'Tilt'];
let state, owner, claiming = false, generation = 0;
let warning = '';

async function api(name, data) {
  const options = data ? {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify(data), keepalive: name === 'stop',
  } : {cache:'no-store'};
  const response = await fetch('/api/gym/' + name, {...options, signal:AbortSignal.timeout(4000)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Control request failed');
  return result;
}

function addAxis(spec, label) {
  const name = spec.name;
  const camera = head.includes(name);
  const scale = camera ? 180 / Math.PI : 1;
  const digits = camera ? 1 : 4;
  const axis = el('axis').content.firstElementChild.cloneNode(true);
  const slider = axis.querySelector('[type=range]');
  const field = axis.querySelector('[type=number]');
  const low = +(spec.low[0] * scale).toFixed(digits);
  const high = +(spec.high[0] * scale).toFixed(digits);
  const pct = v => (100 * (v - low) / (high - low)) + '%';
  axis.querySelector('label').textContent = label;
  axis.querySelector('label').htmlFor = slider.id = name;
  field.id = name + '-value';
  field.setAttribute('aria-label', label + (camera ? ' in degrees' : ' in metres per second'));
  axis.querySelector('span').textContent = camera ? '°' : 'm/s';
  for (const input of [slider, field]) {
    input.title = low + ' to ' + high + (camera ? '°' : ' m/s');
    input.min = low;
    input.max = high;
    input.step = camera ? 0.1 : 0.0001;
  }
  slider.style.setProperty('--neutral', pct(0));
  function set(raw) {
    const next = +(raw * scale).toFixed(digits);
    slider.value = next;
    field.value = next;
    slider.style.setProperty('--lo', pct(Math.min(next, 0)));
    slider.style.setProperty('--hi', pct(Math.max(next, 0)));
  }
  function change(input) {
    if (!owner) return;
    if (input.value === '' || !input.validity.valid) {
      warning = label + ' must be between ' + low + ' and ' + high + '.';
      render();
      return;
    }
    warning = '';
    const value = +input.value / scale;
    set(value);
    if (camera) send({[name]: [value]});
    render();
  }
  slider.oninput = () => change(slider);
  field.onchange = () => change(field);
  field.required = true;
  field.onkeydown = e => { if (e.key === 'Enter') field.blur(); };
  axes.set(name, {set, slider, field});
  el(camera ? 'headFields' : 'driveFields').append(axis);
}

function stage(names, targets) {
  for (const name of names) axes.get(name).set(targets[name] ?? 0);
}

function ownerLabel() {
  if (owner) return 'You have control';
  if (claiming) return 'Requesting control…';
  if (state?.source === 'body') return 'Talos body session';
  if (state?.source) return 'Another operator';
  if (state && state.mode !== 'stopped') return state.mode + ' mode';
  return 'Available';
}

function render() {
  const ready = !!state?.ready;
  el('link').textContent = ready ? 'Live' : 'Waiting for feedback';
  el('link').className = ready ? 'live' : 'error';
  el('owner').textContent = !ready && !owner ? 'Standby' : ownerLabel();
  el('claim').disabled = claiming || (!owner && (!ready || state.mode !== 'stopped' || !!state.source));
  el('claim').textContent = owner ? 'Release' : 'Take control';
  for (const {slider, field} of axes.values()) field.disabled = slider.disabled = !owner;
  for (const id of ['zero','go','center','brake']) el(id).disabled = !owner;
  const remaining = state?.remaining_s ?? 0;
  const duration = state?.lease_s;
  el('lease').textContent = !ready ? 'No feedback' : remaining > 0 ? remaining.toFixed(1) + ' s left' :
    state.mode === 'gym' && !state.running ? 'Pulse session' :
    state.mode !== 'stopped' && state.mode !== 'gym' ? 'External control' : 'Tracks idle';
  el('remaining').style.width = (remaining ? 100 * remaining / duration : 0) + '%';
  el('go').textContent = (remaining > 0 ? 'Update' : 'Drive') + (duration ? ' · ' + duration + ' s' : '');
  el('target').textContent = remaining ? 'L ' + state.targets.left_track.toFixed(3) +
    '  R ' + state.targets.right_track.toFixed(3) + ' m/s' : 'Signed speeds · m/s';
  el('notice').className = warning ? 'error' : '';
  el('notice').textContent = warning || (owner
    ? 'Apply both track speeds together. Only a drive update renews travel. Stop releases control.'
    : state?.source ? 'Monitoring live. Wait for the current session to release control.'
    : 'Take control to set either track speed or aim the camera. The robot starts at rest.');
}

async function release(message = '') {
  const old = owner;
  owner = null;
  claiming = false;
  generation++;
  warning = message;
  if (axes.size) stage(tracks, {});
  render();
  if (!old) return;
  try {
    await api('stop', {session:old.token});
  } catch {
    if (!owner) {
      warning = 'Session ended without a stop acknowledgment. Check live motion before taking control.';
      render();
    }
  }
}

el('claim').onclick = async () => {
  if (owner) return release();
  const id = ++generation;
  warning = '';
  claiming = true;
  render();
  try {
    const {session, lease_tag} = await api('start', {control:'direct'});
    if (generation !== id || document.hidden) {
      await api('stop', {session});
      return;
    }
    owner = {token:session, tag:lease_tag, sequence:0, pending:{}, sending:false};
    stage(tracks, {});
    stage(head, Object.fromEntries(head.map((k,i) => [k, state.position[i]])));
  } catch (error) {
    if (generation === id) warning = error.message;
  } finally {
    if (generation === id) claiming = false;
    render();
  }
};

// One ordered request in flight. A drag replaces only the pending value for its axis.
async function send(changes) {
  const lease = owner;
  if (!lease) return;
  Object.assign(lease.pending, changes);
  if (lease.sending) return;
  lease.sending = true;
  try {
    while (lease === owner && Object.keys(lease.pending).length) {
      const command = lease.pending;
      lease.pending = {};
      await api('command', {session:lease.token, sequence:++lease.sequence, command});
    }
  } catch (error) {
    if (owner === lease) await release(error.message);
  } finally {
    lease.sending = false;
  }
}

el('go').onclick = () => {
  const fields = tracks.map(k => axes.get(k).field);
  if (!fields.every(f => f.value !== '' && f.reportValidity())) return;
  const [left, right] = fields.map(f => +f.value);
  const limits = state.actuators.find(a => a.name === 'left_track').constraints;
  if (Math.abs(left + right) / 2 > limits.mean_speed_max || Math.abs(left - right) > limits.track_difference_max) {
    warning = 'Check both tracks. Maximum mean speed ' + limits.mean_speed_max +
      ' m/s. Maximum difference ' + limits.track_difference_max.toFixed(4) + ' m/s.';
    render();
    return;
  }
  warning = '';
  send({left_track:[left], right_track:[right]});
};
el('zero').onclick = () => {
  stage(tracks, {});
  warning = '';
  send({left_track:[0], right_track:[0]});
};
el('center').onclick = () => {
  stage(head, {});
  warning = '';
  send({camera_pan:[0], camera_tilt:[0]});
};
el('brake').onclick = () => release();
const stop = () => { if (owner || claiming) release(); };
window.addEventListener('keydown', event => { if (event.key === 'Escape') stop(); });
window.addEventListener('blur', stop);
window.addEventListener('pagehide', stop);
document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });

async function poll() {
  const id = generation;
  try {
    // The server may still appear idle until start completes. A poll begun
    // here would belong to the new generation but contain the old lease.
    if (document.hidden || claiming) return;
    const next = await api('controls');
    if (generation !== id || claiming) return;
    state = next;
    if (!axes.size) [...tracks,...head].forEach((k,i) => addAxis(state.actuators.find(a=>a.name===k),labels[i]));
    el('clock').textContent = 'Gazebo · ' + state.time.toFixed(1) + ' s';
    if (owner && (!state.running || owner.tag !== state.lease_tag)) {
      owner = null;
      generation++;
      warning = 'Control ended. Check the live readings before taking control again.';
    }
    if (owner && !state.ready) await release('Control released after losing feedback.');
    if (!owner) {
      stage(tracks, state.targets);
      stage(head, state.running ? state.targets :
        Object.fromEntries(head.map((k,i) => [k, state.position?.[i] ?? 0])));
    }
    measurements(state.ready ? state : {});
    render();
  } catch {
    if (generation === id) {
      state = null;
      measurements({});
      el('clock').textContent = 'Gazebo';
      await release('Simulator unavailable. Waiting for fresh feedback.');
    }
  } finally {
    setTimeout(poll, document.hidden ? 500 : 120);
  }
}
poll();
