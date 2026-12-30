import { CONFIG, DEFAULT_SEED, createAgent, createEpisode, describeBin, observeStep, restoreAgent,
  chooseMove, crossedMarker, explorationFloor, integrateTracks, moveEpsilon, moveOnFloor, rememberMove, selectAction, stepEpisode, trainAgent, trialParameters, unseenMarkerState, waypointState, ACTIONS } from './engine.mjs';
import {cameraOffset, cameraRanges, drawObservation, markerFrame, nextPlacement} from './visible-app.mjs';
import {INNER_EDGE, SCENARIOS, SECTORS, MeasuredSurfaceMap, applyOdometry, clearanceMask, correctPoseFromScan,
  clearPoint, generateLayout, savedLayouts, rayScan, scanEndpoints, sweptIsFree, targetIsFree, usableScan} from './scenarios.mjs';
import {connectWorld, requestWorld} from './world-api.mjs';
import {MarkerOdometry} from './marker-odometry.mjs';
import {createMarkerMemory, observeMarkerMemory} from './marker-memory.mjs';

const byId = id => document.getElementById(id);
const canvas = byId('floor');
const ctx = canvas.getContext('2d');
const playback = byId('speed');
const toggleLearning = byId('learning');
const targetX = byId('targetX');
const targetY = byId('targetY');
const limit = CONFIG.halfSize - CONFIG.bodyRadius;
let backend = 'local';
const params = new URLSearchParams(location.search);
const wallExample = params.get('policy') === 'wall';
if (wallExample) toggleLearning.checked = false;
let scenario = Object.hasOwn(SCENARIOS, params.get('layout')) ? params.get('layout') : 'open';
const livePorts = {open:'18768', doorway:'18771', offset:'18772', generated:'18778'};
if (scenario === 'generated' && params.has('seed')) SCENARIOS.generated = generateLayout(Number(params.get('seed')) >>> 0);
const trialLayout = byId('trialLayout'), resetTimeout = byId('resetTimeout'), continueTimeout = byId('continueTimeout');
const knowledgeControl = byId('layoutKnowledge');
let knowledge = 'known';
try {
  const saved = sessionStorage.getItem('skala-layout-knowledge');
  if (['lidar','camera'].includes(saved)) knowledge = saved;
} catch {}
knowledgeControl.value = knowledge;
byId('cameraPanel').open = knowledge === 'camera';
const maxSteps = byId('maxSteps'), startEpsilon = byId('startEpsilon'), perTrialDecay = byId('perTrialDecay');
const decayRate = byId('decayRate');
const manualEpsilon = byId('manualEpsilon');
const recentActions = byId('recentActions');
const searchCoverage = byId('searchCoverage');
const parametersKey = 'skala-trial-parameters';
let parameters = trialParameters();
try {
  const saved = sessionStorage.getItem(parametersKey);
  if (saved) parameters = trialParameters(JSON.parse(saved));
} catch { /* Use defaults for an unavailable or invalid saved setting. */ }
maxSteps.value = parameters.maxSteps;
perTrialDecay.checked = parameters.perTrialDecay;
decayRate.value = parameters.decayRate;
startEpsilon.value = Number((parameters.startEpsilon * 100).toPrecision(15));
function readParameters(report = true) {
  const entry = maxSteps.value.trim();
  const number = entry.match(/^(\+?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?)(k?)$/i);
  const limit = number ? Number(number[1].replaceAll(',', '')) * (number[2] ? 1000 : 1) : NaN;
  maxSteps.setCustomValidity(Number.isSafeInteger(limit) && limit >= 1 ? '' : 'Enter a positive whole move count, such as 10000 or 10k.');
  for (const field of [maxSteps, startEpsilon, decayRate]) {
    if (!field.validity.valid) {
      if (report) field.reportValidity();
      return null;
    }
  }
  parameters = trialParameters({maxSteps:limit, startEpsilon:startEpsilon.valueAsNumber / 100, perTrialDecay:perTrialDecay.checked, decayRate:decayRate.valueAsNumber});
  return {...parameters, decayOrigin:decayOrigin(parameters.startEpsilon),
    recentActions:recentActions.checked, searchCoverage:learnedMarker() && searchCoverage.checked};
}
maxSteps.addEventListener('change', () => {
  if (readParameters()) maxSteps.value = String(parameters.maxSteps);
});
for (const field of [maxSteps, startEpsilon, perTrialDecay, decayRate]) {
  field.addEventListener('input', () => {
    if (!readParameters(false)) return;
    try { sessionStorage.setItem(parametersKey, JSON.stringify(parameters)); } catch {}
    update();
  });
}
for (const control of [trialLayout, resetTimeout, continueTimeout, manualEpsilon, recentActions, searchCoverage]) {
  const key = 'skala-placed-trials-' + control.id;
  try {
    const saved = sessionStorage.getItem(key);
    if (saved !== null) {
      if (control === trialLayout) control.value = ['saved','generate'].includes(saved) ? saved : 'fixed';
      else control.checked = saved === 'true';
    }
  } catch { /* Controls also work without browser storage. */ }
  control.addEventListener('change', () => {
    try { sessionStorage.setItem(key, control === trialLayout ? control.value : String(control.checked)); } catch {}
  });
}
let worldConnection = null;
const goalMode = byId('goalMode');
goalMode.value = ['marker','baseline'].includes(params.get('goal')) ? params.get('goal') : 'waypoint';
const learnedMarker = () => goalMode.value === 'marker';
const cameraInput = byId('cameraInput');
cameraInput.value = params.get('input') === 'gray' ? 'gray' : 'rgb';
let learner, trainer, cameraModel, cameraKey, cameraDirty = false;
let vision, markerRun = null, arrivals = 0, repeatAt = null;
let operatorGoal = null;
let storageGood = true;
let episode = null;
let pose = {...SCENARIOS[scenario].start};
let targetEdited = false;
let connecting = location.port !== '18769';
let agent = loadAgent();
let savedMoves = agent.moves;
let paused = false;
let busy = false;
let practicing = false;
let attempt = 0;
let budget = 0;
let lastFrame = null;
let revision = 0;
let session = null;
let remoteState = null;
let lastOdom = null;
let lastScanTime = null;
let localization = null;
let pendingAction = false;
let pendingIndex = null;
let savedAt = 0;
let transform;
let batch = null;
let historyEpisode = null;
let historyLength = 0;
let historyExplored = 0;
const historyPageSize = 200;
let pinnedHistoryEnd = null, renderedHistoryEnd = 0;
const resultsKey = 'skala-gym-trial-results-v1';
const recordedTrials = new WeakSet();
let results = [], resultsChanged = true;
try {
  const stored = JSON.parse(sessionStorage.getItem(resultsKey));
  if (Array.isArray(stored)) results = stored.filter(row => Array.isArray(row) && [8,9].includes(row.length))
    .slice(0,100).map(row => row.length === 8 ? [...row,'—'] : row);
} catch { /* The results table also works in memory. */ }
let memoryView = '';
let scanFrames = [];
const explorationKey = 'skala-exploration-schedule-v1';
let accumulated = {start:null, moves:0};
try {
  const saved = JSON.parse(sessionStorage.getItem(explorationKey));
  if (Number.isFinite(saved?.start) && Number.isSafeInteger(saved.moves) && saved.moves >= 0) accumulated = saved;
} catch {}
function explorationExperience(start = parameters.startEpsilon) {
  return accumulated.start === start ? accumulated.moves : 0;
}
function decayOrigin(start) {
  const moves = explorationExperience(start);
  return {moves, weighted:accumulated.start === start ? accumulated.weighted ?? moves : 0};
}
function saveExperience(start, moves, rate = 1) {
  const origin = decayOrigin(start);
  const weighted = moves ? Math.min(Number.MAX_SAFE_INTEGER, origin.weighted + (moves-origin.moves)*rate) : 0;
  accumulated = {start, moves, weighted};
  try { sessionStorage.setItem(explorationKey, JSON.stringify(accumulated)); } catch {}
}
let surfaceMap = new MeasuredSurfaceMap();
let surveyOdometry = null, surveyRegistration = null, visualScan = null, previewPose = null;
let changingSensor = false, idleTruth = null;
const retainedScans = 32;

function captureScan(frames, ranges, acquisitionPose, offset, estimate, source = 'lidar', mapped = null) {
  if (changingSensor || !Array.isArray(ranges) || (source === 'lidar' && !usableScan(ranges)) || frames.at(-1)?.ranges === ranges) return;
  if (knowledge !== 'known') {
    if (source !== knowledge || !(episode || markerRun || batch?.sample)) return;
    if (mapped) surfaceMap = mapped;
    surveyRegistration = mapped ? estimate : surfaceMap.observe(ranges, acquisitionPose, offset, source === 'camera');
    frames.length = 0;
    acquisitionPose = surveyRegistration.pose;
    pose = acquisitionPose;
    if (!surveyRegistration.localized) return;
  }
  const points = scanEndpoints(acquisitionPose, ranges, offset).filter(Boolean);
  frames.push({ranges, points, estimate, source});
  if (frames.length > retainedScans) frames.shift();
}
function displayedScans() { return batch?.sample ? batch.scanFrames : scanFrames; }
function resetFloorScans() {
  episode?.actionTable?.clear();
  if (markerRun?.markerMemory) resetMarkerFrame(markerRun);
  scanFrames = [];
  surfaceMap = new MeasuredSurfaceMap();
  surveyRegistration = visualScan = previewPose = null;
  surveyOdometry = {...pose};
  lastScanTime = null;
  if (knowledge === 'known' && scenario !== 'open' && backend === 'local') captureScan(scanFrames, rayScan(scenario, pose), pose);
}
function sensedScan(data) {
  if (knowledge === 'camera') return visualScan ?? Array(36).fill(null);
  return knowledge === 'lidar' ? data?.discovery_scan ?? data?.scan : data?.scan;
}
function captureEpisode(view, frames = scanFrames) {
  captureScan(frames, view.scan, view.pose, view.sensorOffset, view.localization,
    view.layoutKnowledge === 'camera' ? 'camera' : 'lidar', view.surfaceMap);
}

function readCameraCheckpoint(name) {
  try {
    const saved = localStorage.getItem(name);
    return saved ? learner.restoreCameraPolicy(saved) : null;
  } catch {
    notice('A saved camera checkpoint could not be loaded.');
    return null;
  }
}
async function loadCamera() {
  learner ??= await import('./camera-policy.mjs');
  trainer ??= await import('./camera-training.mjs');
  const coverage = searchCoverage.checked;
  const example = wallExample && cameraInput.value === 'rgb' && knowledge !== 'lidar' ? (await import('./wall-policy.json', {with:{type:'json'}})).default : null;
  const baseKey = 'skala-camera-cem-v1-' + backend + '-' + cameraInput.value + (example ? '-wall-example' : '') +
    (knowledge === 'known' ? '' : '-discover-' + knowledge);
  const name = baseKey + (coverage ? '-search-coverage' : '');
  if (cameraKey === name) return false;
  saveCamera();
  cameraKey = name;
  cameraDirty = false;
  cameraModel = readCameraCheckpoint(name);
  if (cameraModel) return false;
  const base = coverage ? readCameraCheckpoint(baseKey) ?? example : example;
  if (base) cameraModel = coverage ? learner.extendCameraPolicy(base) : structuredClone(base);
  else cameraModel = learner.newCameraPolicy(undefined, cameraInput.value, knowledge === 'lidar', coverage);
  cameraDirty = coverage;
  saveCamera();
  return coverage && !!base;
}
function saveCamera() {
  if (!cameraModel || !cameraDirty) return;
  try { localStorage.setItem(cameraKey, JSON.stringify(cameraModel)); cameraDirty = false; }
  catch { notice('Camera learning is available in this tab. Browser storage could not be updated.'); }
}
function key(version = 2) { return 'skala-waypoint-memory-v' + version + '-' + backend; }
function loadAgent() {
  try {
    const text = localStorage.getItem(key()) ?? localStorage.getItem(key(1));
    if (text) return restoreAgent(JSON.parse(text));
  } catch {
    storageGood = false;
  }
  return createAgent(DEFAULT_SEED);
}
function save(force = false) {
  if (force) saveCamera();
  if (agent.moves === savedMoves) return;
  if (!force && performance.now() - savedAt < 1500) return;
  savedAt = performance.now();
  try {
    localStorage.setItem(key(), JSON.stringify(agent));
    savedMoves = agent.moves;
    storageGood = true;
  } catch {
    storageGood = false;
    byId('memoryNote').textContent = 'Learning is held for this tab. Browser storage is unavailable.';
  }
}
function notice(message = '') {
  byId('notice').textContent = message;
  byId('notice').hidden = !message;
}
function setMemoryNote(message) {
  byId('memoryNote').textContent = storageGood ? message : 'Browser storage is unavailable or could not be restored.';
}
function memoryLocation() {
  return backend === 'gazebo' ? 'Saved in this browser for this Gazebo world.' :
    'Saved in this browser across kinematic layouts.';
}
function floorLimit() { return limit; }
function suggestTarget() {
  if (targetEdited) return;
  if (goalMode.value !== 'waypoint') {
    try {
      const physical = backend === 'gazebo' ? remoteState?.observer_pose : idleTruth;
      const marker = nextPlacement(scenario, physical ?? pose);
      targetX.value = marker.x; targetY.value = marker.y;
    } catch (error) {
      targetX.value = targetY.value = '';
      notice(error.message);
    }
    return;
  }
  for (const turn of [0, Math.PI / 2, -Math.PI / 2, Math.PI]) {
    const heading = pose.heading + turn;
    for (const distance of [1, .5, .25]) {
      const x = Number((pose.x + distance * Math.cos(heading)).toFixed(2));
      const y = Number((pose.y + distance * Math.sin(heading)).toFixed(2));
      if (!sweptIsFree(scenario, pose, {x, y})) continue;
      targetX.value = x; targetY.value = y;
      return;
    }
  }
  targetX.value = SCENARIOS[scenario].start.x;
  targetY.value = SCENARIOS[scenario].start.y;
}
function signed(value, digits) {
  const formatted = Math.abs(value).toFixed(digits);
  return (Number(formatted) === 0 ? '' : value < 0 ? '−' : '+') + formatted;
}
const degrees = radians => signed(radians * 180 / Math.PI, 0) + '°';
const metres = value => value.toFixed(3) + ' m';
const seconds = value => value.toFixed(2) + ' s';
byId('timeRate').textContent = CONFIG.timeCostPerSecond.toFixed(2) + ' m';
function putReward(element, value) {
  element.textContent = Number.isFinite(value) ? signed(value, 3) + (learnedMarker() ? ' pts' : ' m') : '—';
  element.dataset.sign = value > 0 ? 'positive' : value < 0 ? 'negative' : '';
}
function showState(state, rangeId, bearingId, binId) {
  if (state?.kind === 'image') {
    byId(rangeId).textContent = state.marker ? markerKnowledgeLabel(state.marker) : 'Camera observation';
    byId(bearingId).textContent = Number.isFinite(state.marker?.bearing) ?
      metres(state.marker.distance) + ' · ' + degrees(state.marker.bearing) : 'Frame ' + state.frame;
    byId(binId).textContent = state.search?.available ? state.search.newCells + ' new camera cells' : 'Camera policy';
    byId(binId).title = state.search ? searchReading(state.search, state.marker) : '';
    return;
  }
  const known = Number.isFinite(state?.distance);
  const unseen = state?.kind === 'unseen';
  byId(rangeId).textContent = known ? metres(state.distance) : unseen ? 'Marker unseen' : '—';
  byId(bearingId).textContent = known ? degrees(state.bearing) : unseen ? 'Range and bearing unknown' : '—';
  byId(binId).textContent = known ? (markerRun ? 'Estimated · State ' : 'State ') + state.bin :
    unseen ? searchClearance(state) : 'State —';
  byId(binId).title = known ? describeBucket(state.bin) : 'Goal bearing and range are unknown.';
}
function searchClearance(state) {
  return state.blocked === null ? 'No lidar input' : state.blocked.length ? state.blocked.join(', ') + ' blocked' : 'Lidar sectors clear';
}
function addCell(row, text, detail) {
  const cell = row.insertCell();
  cell.textContent = text;
  if (detail) {
    const extra = document.createElement('span');
    extra.textContent = detail;
    cell.append(extra);
  }
  return cell;
}
function selectionLabel(selection) {
  if (!selection) return '';
  let source = selection.source === 'policy' ? 'Policy' : 'ε exploration · random draw · policy A' + selection.preferred;
  if (Number.isInteger(selection.searchPreferred)) source += ' · searched areas changed preference from A' +
    selection.searchBasePreferred + ' to A' + selection.searchPreferred;
  if (Number.isInteger(selection.memoryPreferred)) source += ' · remembered marker changed preference from A' +
    selection.cameraPreferred + ' to A' + selection.memoryPreferred;
  return Number.isInteger(selection.recentAvoided) ? source + ' · recent outcomes changed preference from A' +
    selection.recentAvoided + ' to A' + selection.preferred : source;
}
function searchReading(search, marker) {
  const total = search.totalCells + ' cells seen this trial';
  if (!search.available) return total + ' · Camera coverage unavailable for this frame.';
  const frame = total + ' · ' + search.newCells + ' new in this view';
  if (marker?.knowledge !== 'never-seen') return frame;
  const views = Object.entries(search.views).filter(([, fraction]) => Number.isFinite(fraction));
  return views.length ? frame + ' · Predicted new view ' + views.map(([side, fraction]) =>
    side + ' ' + Math.round(fraction * 100) + '%').join(', ') : frame;
}
function historyRow(move) {
  const row = document.createElement('tr');
  const number = document.createElement('th');
  number.scope = 'row'; number.textContent = move.step;
  row.append(number);
  const cellForState = state => state?.kind === 'image' ? addCell(row, 'Camera frame ' + state.frame, state.marker &&
    markerKnowledgeLabel(state.marker) + (state.search?.available ? ' · ' + state.search.newCells + ' new / ' + state.search.totalCells + ' seen cells' : '')) : state?.kind === 'unseen' ? addCell(row, 'Searching · marker unseen', searchClearance(state)) :
    state ? addCell(row, metres(state.distance) + ' · ' + degrees(state.bearing), (markerRun ? 'Estimated · State ' : 'State ') + state.bin) : addCell(row, '—');
  cellForState(move.state);
  const label = selectionLabel(move.selection);
  addCell(row, 'A' + move.action, signed(move.left, 2) + ' / ' + signed(move.right, 2) + ' m/s' +
    (label ? ' · ' + label + ' · ε ' + (100 * move.selection.epsilon).toFixed(1) + '%' : ''));
  cellForState(move.nextState);
  putReward(row.insertCell(), move.progress);
  addCell(row, learnedMarker() ? move.timeCost.toFixed(3) + ' pts' : metres(move.timeCost), seconds(move.elapsedSeconds));
  putReward(row.insertCell(), move.reward);
  return row;
}
function recordResult(run, kind, target, searchTurns = 0) {
  if (!run || recordedTrials.has(run)) return;
  const outcome = run.phase === 'lost' ? 'Marker unseen' : {reached:'Arrived', timeout:'Timed out'}[run.status];
  if (!outcome) return;
  recordedTrials.add(run);
  const floor = SCENARIOS[scenario].label + (backend === 'gazebo' ? ' · Gazebo' : ' · Kinematic');
  const aim = target.x.toFixed(2) + ', ' + target.y.toFixed(2);
  const pivots = run.transitions.filter(move => move.left === -move.right && move.left !== 0).length;
  recordRow([kind + trialMemoryLabel(run), aim, floor, outcome, run.steps, searchTurns, seconds(run.elapsedSeconds),
    signed(run.totalReward, 3) + (run.camera ? ' pts' : ' m'), pivots]);
}
function trialMemoryLabel(settings) {
  return (settings.recentActions ? ' · recent outcomes' : '') + (settings.searchCoverage ? ' · searched areas' : '');
}
function recordRow(values) {
  results.unshift(values);
  if (results.length > 100) results.pop();
  resultsChanged = true;
}
function showResults() {
  if (!resultsChanged) return;
  byId('resultsBody').replaceChildren(...results.map(values => {
    const tr = document.createElement('tr');
    for (const value of values) addCell(tr, value);
    return tr;
  }));
  byId('resultsEmpty').hidden = results.length > 0;
  try { sessionStorage.setItem(resultsKey, JSON.stringify(results)); } catch { /* Keep results for this page. */ }
  resultsChanged = false;
}
function renderHistory(view) {
  const body = byId('historyBody');
  const moves = view?.transitions ?? [];
  if (view !== historyEpisode) {
    body.replaceChildren(); historyEpisode = view; historyLength = historyExplored = renderedHistoryEnd = 0;
    pinnedHistoryEnd = null;
  }
  for (let i = historyLength; i < moves.length; i++) {
    if (moves[i].selection?.source === 'random') historyExplored++;
  }
  historyLength = moves.length;
  const end = pinnedHistoryEnd ?? moves.length;
  const start = Math.max(0, end - historyPageSize);
  if (end !== renderedHistoryEnd) {
    if (end < renderedHistoryEnd || renderedHistoryEnd <= start) {
      body.replaceChildren();
      renderedHistoryEnd = start;
    }
    const fragment = document.createDocumentFragment();
    for (let i = end - 1; i >= renderedHistoryEnd; i--) fragment.append(historyRow(moves[i]));
    body.prepend(fragment);
    while (body.rows.length > end - start) body.lastElementChild.remove();
    renderedHistoryEnd = end;
  }
  byId('historyEmpty').hidden = moves.length > 0;
  byId('historyPages').hidden = moves.length <= historyPageSize;
  byId('olderMoves').disabled = start === 0;
  byId('newerMoves').disabled = byId('latestMoves').disabled = pinnedHistoryEnd === null;
  byId('historyRange').textContent = (start + 1) + '–' + end + ' of ' + moves.length;
  return historyExplored;
}
byId('olderMoves').addEventListener('click', () => {
  pinnedHistoryEnd = Math.max(1, renderedHistoryEnd - historyPageSize);
  renderHistory(historyEpisode);
});
byId('newerMoves').addEventListener('click', () => {
  const next = renderedHistoryEnd + historyPageSize;
  pinnedHistoryEnd = next >= historyLength ? null : next;
  renderHistory(historyEpisode);
});
byId('latestMoves').addEventListener('click', () => {
  pinnedHistoryEnd = null;
  renderHistory(historyEpisode);
});
function describeBucket(bin) {
  const description = describeBin(bin);
  if (description.kind === 'unseen') return 'Marker unseen · ' + searchClearance(description);
  const {minDistance, maxDistance, bearing, blocked} = description;
  const range = Number.isFinite(maxDistance) ? minDistance + '–' + maxDistance + ' m' : minDistance + '+ m';
  return 'State ' + bin + ' · ' + range + ' · ' + degrees(bearing) +
    (blocked ? ' · ' + (blocked.length ? blocked.join(', ') + ' blocked' : 'clear') : '');
}
function renderMemory(state) {
  const bins = Object.keys(agent.cells);
  byId('savedStateCount').textContent = bins.length + (bins.length === 1 ? ' state' : ' states');
  byId('memoryLink').textContent = bins.length ? 'Saved experience (' + bins.length + ')' : 'Saved experience';
  if (!byId('savedExperience').open) return;
  const selector = byId('memoryState');
  const signature = [backend, agent.moves, state?.bin, selector.value].join('/');
  if (memoryView === signature) return;
  memoryView = signature;
  const picked = selector.value;
  selector.replaceChildren(new Option('Automatic', 'auto'));
  for (const bin of bins) selector.add(new Option(describeBucket(Number(bin)), bin));
  selector.value = bins.includes(picked) ? picked : 'auto';
  selector.disabled = bins.length === 0;
  byId('savedEmpty').hidden = bins.length > 0;
  let bin = selector.value;
  if (bin === 'auto') {
    const visits = key => agent.cells[key].reduce((sum, action) => sum + (action?.count || 0), 0);
    bin = agent.cells[state?.bin] ? String(state.bin) : bins.reduce((best, key) =>
      best === null || visits(key) > visits(best) ? key : best, null);
  }
  byId('memoryStateLabel').textContent = bin === null ? '' : describeBucket(Number(bin));
  const body = byId('memoryBody'); body.replaceChildren();
  if (bin === null) return;
  agent.cells[bin].forEach((stat, id) => {
    if (!stat) return;
    const row = body.insertRow();
    const th = document.createElement('th'); th.scope = 'row'; th.textContent = 'A' + id; row.append(th);
    addCell(row, signed(ACTIONS[id].left, 2) + ' m/s'); addCell(row, signed(ACTIONS[id].right, 2) + ' m/s');
    addCell(row, String(stat.count), stat.timedCount < stat.count ? stat.timedCount + ' timed' : '');
    putReward(row.insertCell(), stat.benefit);
    addCell(row, stat.timedCount ? seconds(stat.meanElapsedSeconds) : '—');
    putReward(row.insertCell(), stat.meanReward);
  });
}
function renderInspector(remote) {
  const view = batch?.sample ?? episode ?? markerRun;
  const move = view?.last;
  const current = view?.target ? waypointState(view.pose, view.target, view.scan) : markerRun?.observation;
  const before = move ? move.state : current;
  showState(before, 'stateBeforeRange', 'stateBeforeBearing', 'beforeBin');
  showState(move?.nextState ?? null, 'distance', 'bearing', 'afterBin');
  byId('actionId').textContent = move ? 'A' + move.action : '—';
  byId('actionSource').textContent = selectionLabel(move?.selection);
  const nextSchedule = {...parameters,decayOrigin:decayOrigin(parameters.startEpsilon)};
  const schedule = view ?? nextSchedule;
  const epsilon = move?.selection?.epsilon ?? moveEpsilon(view?.experienceAtStart ?? explorationExperience(), undefined, schedule);
  const exploratory = renderHistory(view);
  const decay = schedule.perTrialDecay ? 'per trial' : 'accumulated experience';
  const atFloor = epsilon <= Math.min(explorationFloor, schedule.startEpsilon);
  byId('explorationStats').textContent = (move ? 'Last move · ε ' : 'First move · ε ') + (100 * epsilon).toFixed(1) + '% · ' + exploratory + ' of ' + (view?.steps ?? 0) +
    ' moves exploring · ' + decay + (atFloor ? ' · at floor' : '');
  const accumulatedMoves = explorationExperience();
  const nextEpsilon = moveEpsilon(accumulatedMoves, undefined, nextSchedule);
  byId('nextEpsilon').textContent = manualEpsilon.checked ?
    'Manual start ε ' + (100*parameters.startEpsilon).toFixed(3) + '% · Automatic retry ε ' + (100*nextEpsilon).toFixed(3) + '%' :
    'Next trial starts at ε ' + (100*nextEpsilon).toFixed(3) + '% · ' +
    (parameters.perTrialDecay ? 'per-trial reset' : accumulatedMoves.toLocaleString() + ' accumulated moves');
  byId('left').textContent = move ? signed(move.left, 2) + ' m/s' : '—';
  byId('right').textContent = move ? signed(move.right, 2) + ' m/s' : '—';
  putReward(byId('reward'), move?.reward);
  putReward(byId('moveProgress'), move?.progress);
  byId('moveTimeCost').textContent = move ? (learnedMarker() ? move.timeCost.toFixed(3) + ' pts' : metres(move.timeCost)) : '—';
  byId('moveDuration').textContent = move ? seconds(move.elapsedSeconds) : '—';
  putReward(byId('episodeReturn'), view?.totalReward);
  byId('steps').textContent = (view?.steps ?? 0) + ' moves';
  byId('trialMoves').hidden = !view;
  if (view) byId('trialMoves').textContent = 'Trial moves · ' + view.steps.toLocaleString() + ' / ' +
    view.maxSteps.toLocaleString() + (view.recentActions ? ' · using recent action outcomes' : '') +
    (view.searchCoverage ? ' · using searched areas' : '');
  byId('elapsed').textContent = seconds(view?.elapsedSeconds ?? 0);
  byId('episodeLabel').textContent = batch?.sample ? 'Practice target ' + batch.index + ' / 100' :
    view ? (markerRun ? 'Marker ' : 'Waypoint ') + attempt : 'No active waypoint';
  byId('emptyTrace').hidden = !!move && pendingIndex === null;
  byId('emptyTrace').textContent = pendingIndex !== null ? 'Gazebo is executing A' + pendingIndex + '.' :
    view ? view.status === 'reached' ? 'This waypoint is already within the arrival radius.' :
    'Waiting for the first completed move.' : markerRun ? 'Goal bearing and distance become available when the marker is seen.' : 'Choose a goal on the floor or start practice to inspect a move.';
  const preview = byId('savedPreview');
  preview.hidden = learnedMarker() || !!move || agent.moves === 0;
  if (!preview.hidden) {
    let most = null;
    for (const [bin, actions] of Object.entries(agent.cells)) {
      actions.forEach((entry, action) => {
        if (entry && (!most || entry.count > most.count)) most = {bin, action, ...entry};
      });
    }
    if (most) preview.textContent = 'Most observed saved move · state ' + most.bin + ' · A' + most.action +
      ' · ' + most.count + (most.count === 1 ? ' observation' : ' observations') +
      (most.benefit === null ? ' · marker unseen, progress unknown' : ' · mean progress ' + signed(most.benefit, 3) + ' m') +
      (most.timedCount ? ' · mean reward ' + signed(most.meanReward, 3) + ' m (' + most.timedCount + ' timed).' :
        ' · duration unrecorded.');
    else preview.hidden = true;
  }
  byId('batchSummary').hidden = !batch?.sample;
  const latestScan = displayedScans().at(-1);
  const uncertain = remote && scenario !== 'open' && !localization?.localized;
  const scan = uncertain ? remoteState?.scan : latestScan?.ranges;
  const scanNote = byId('scanSummary');
  scanNote.hidden = knowledge === 'known' && scenario === 'open';
  byId('scanKey').hidden = byId('pastScanKey').hidden = byId('guideNote').hidden = scanNote.hidden;
  if (!scanNote.hidden) {
    const near = scan?.filter(value => Number.isFinite(value) && value > 0);
    const estimate = uncertain ? localization : latestScan?.estimate;
    const mask = scan && clearanceMask(scan);
    const blocked = scan && SECTORS.filter((_, i) => mask & (1 << i));
    const clearance = blocked?.length ? blocked.join(', ') + ' blocked' : 'clear';
    scanNote.textContent = near?.length ? 'Nearest lidar return ' + metres(Math.min(...near)) +
      (blocked ? ' · sectors ' + clearance : '') +
      (Number.isFinite(estimate?.residual) ? ' · scan fit residual ' + metres(estimate.residual) : '') +
      (uncertain ? ' · position uncertain, current hits omitted from map' : '') :
      'Waiting for a lidar scan.';
    const guide = view?.guide;
    const guided = view ? view.guided : byId('guided').checked;
    byId('guideNote').textContent = guided ? 'Programmed lidar detour guidance enabled' +
      (guide && guide !== view.target ? ' · steering via (' + guide.x.toFixed(2) + ', ' +
        guide.y.toFixed(2) + ') m.' : '.') + ' Progress is measured toward the selected waypoint.' :
      'Track policy uses the selected waypoint directly. Programmed detour guidance is off.';
    if (knowledge !== 'known') {
      const current = surveyRegistration?.returns ?? 0;
      scanNote.textContent = (knowledge === 'camera' ? 'Camera floor edges' : 'Lidar') +
        ' · ' + surfaceMap.occupied.size + ' occupied cells · ' + current + ' current returns' +
        (surveyRegistration && !surveyRegistration.localized ? ' · Insufficient matching surfaces to place this observation' : '');
      byId('guideNote').hidden = true;
    }
  }
  if (batch?.sample) {
    byId('batchProgress').textContent = batch.reached + ' reached / ' + batch.index + ' completed';
    putReward(byId('batchReturn'), batch.total / batch.index);
  }
  if (!learnedMarker()) renderMemory(before);
}
function update() {
  if (!batch) {
    if (markerRun) recordResult(episode ?? markerRun, markerRun.camera ? 'Learned marker · ' + markerRun.input : 'Marker baseline', markerRun.placement, markerRun.camera ? '—' : markerRun.turns);
    else if (episode) recordResult(episode, 'Waypoint', episode.target);
  }
  showResults();
  const remote = backend === 'gazebo';
  const searching = markerRun?.phase === 'search';
  const markerMode = goalMode.value !== 'waypoint';
  const cameraMode = learnedMarker(), moves = cameraMode ? (cameraModel?.moves ?? 0) : agent.moves;
  const active = searching || episode?.status === 'running';
  const state = busy ? 'switching' : practicing ? 'practicing' : paused && active ? 'paused' :
    searching ? 'searching' : markerRun?.phase === 'lost' ? 'lost' : episode?.status ?? markerRun?.status ?? 'idle';
  const states = {idle:'Ready', running:'Running', reached:'Arrived', timeout:'Timed out', paused:'Paused', switching:'Waiting', practicing:'Practicing', searching:'Looking', lost:'Marker unseen'};
  byId('status').textContent = states[state] ?? state;
  byId('status').dataset.state = state;
  byId('pause').disabled = busy || practicing || !active;
  byId('pause').textContent = paused ? 'Resume run' : 'Pause run';
  byId('practice').disabled = (remote && !cameraMode) || busy || practicing || (active && (!paused || cameraMode));
  byId('clearMemory').disabled = busy || practicing || (!moves && !accumulated.moves) || (active && cameraMode);
  byId('goalMode').disabled = busy || practicing || pendingAction;
  knowledgeControl.disabled = busy || practicing;
  byId('markerControls').hidden = !markerMode;
  recentActions.disabled = busy || practicing;
  byId('searchCoverageSettings').hidden = !cameraMode;
  searchCoverage.disabled = !cameraMode || connecting || active || busy || practicing || pendingAction;
  byId('recentWaypointNote').hidden = markerMode;
  byId('recentMarkerNote').hidden = !cameraMode;
  byId('recentBaselineNote').hidden = !markerMode || cameraMode;
  byId('cameraPanel').hidden = !markerMode && knowledge !== 'camera';
  byId('camera').hidden = !previewPose;
  if (!previewPose) byId('cameraReading').textContent = 'Waiting for a camera observation.';
  byId('cameraInputRow').hidden = !cameraMode;
  cameraInput.disabled = active || busy || practicing;
  byId('placedKey').hidden = !markerMode;
  const placed = operatorGoal?.kind === 'marker' ? operatorGoal : null;
  byId('pathKey').textContent = markerRun?.operatorPath.length && !batch ? 'Actual robot path' : knowledge === 'known' ? 'Path' : 'Estimated path';
  byId('placedKey').lastChild.textContent = placed ? 'Placed marker (' + placed.x.toFixed(2) + ', ' + placed.y.toFixed(2) + ') m · operator view' : 'Placed marker · operator view';
  byId('goalKey').parentElement.hidden = cameraMode;
  byId('goalKey').textContent = markerMode ? 'Camera estimate' : 'Waypoint';
  byId('placeGoal').disabled = connecting || busy || practicing;
  byId('placeGoal').textContent = active ? 'Start new run' : 'Start run';
  byId('mapHint').textContent = markerMode ? 'Click to place the marker and start a run' : 'Click a waypoint to start a run';
  byId('practice').textContent = cameraMode ? (toggleLearning.checked ? 'Train camera policy' : 'Evaluate camera policy') : markerMode ? 'Practice 100 waypoints' : 'Practice 100 targets';
  byId('markerStatus').textContent = (markerRun?.message ?? 'Place a marker to start.') +
    (markerRun ? (markerRun.camera ? ' · In-place turns ' : ' · Search turns ') + markerRun.turns + ' · Markers reached ' + arrivals : '');
  const sighting = markerRun?.observation?.marker;
  const markerReading = byId('markerReading');
  markerReading.hidden = !sighting || !!markerRun?.timeoutReset;
  byId('markerEstimateKey').hidden = markerReading.hidden || !sighting?.target;
  if (!markerReading.hidden) {
    markerReading.textContent = markerKnowledgeLabel(sighting) + (sighting.target ?
      ' · Trial map (' + sighting.target.x.toFixed(2) + ', ' + sighting.target.y.toFixed(2) + ') m' : '') +
      (sighting.localized ? '' : ' · Robot position uncertain');
  }
  const search = markerRun?.observation?.search;
  const coverageReading = byId('coverageReading');
  coverageReading.hidden = !cameraMode || !searchCoverage.checked || !search || !!markerRun?.timeoutReset;
  byId('coverageKey').hidden = coverageReading.hidden || !search?.totalCells;
  if (!coverageReading.hidden) coverageReading.textContent = searchReading(search, sighting);
  byId('practice').hidden = remote && !cameraMode;
  byId('savedExperience').hidden = byId('memoryLink').hidden = byId('waypointScoring').hidden = cameraMode;
  byId('cameraScoring').hidden = byId('cameraStats').hidden = !cameraMode;
  byId('cameraStats').textContent = 'CEM · ' + (cameraModel?.generation ?? 0) + ' generations · ' + (cameraModel?.episodes ?? 0) + ' training trials' +
    (cameraMode && cameraModel?.searchCoverage ? ' · learned search weight ' + signed(cameraModel.policy.at(-1), 2) : '');
  byId('backend').disabled = practicing || busy;
  const switchWorld = remote && (Object.values(livePorts).includes(location.port) || location.port === '18773');
  const gazeboLink = byId('gazeboLink');
  byId('controlsLink').hidden = !remote;
  gazeboLink.hidden = remote || location.port !== '18769';
  if (!gazeboLink.hidden) {
    const destination = new URL('/', location.origin);
    destination.port = '18773';
    destination.searchParams.set('layout', scenario);
    destination.searchParams.set('goal', goalMode.value);
    gazeboLink.href = destination.href;
  }
  byId('scenario').disabled = practicing || busy || (remote && !switchWorld);
  byId('scenario').value = scenario;
  byId('scenario').querySelector('[value="generated"]').textContent = SCENARIOS.generated.label;
  byId('guidanceRow').hidden = cameraMode || scenario === 'open' || knowledge !== 'known';
  byId('guideNote').hidden = cameraMode || scenario === 'open';
  byId('guided').disabled = practicing || busy;
  toggleLearning.disabled = busy || practicing || (cameraMode && active);
  playback.disabled = remote;
  byId('backendLabel').textContent = remote ? 'Gazebo lab · world pose' : 'Kinematic simulation';
  byId('poseSource').textContent = scenario === 'open' ? 'Simulator pose' : 'Lidar scan match + odometry · known map';
  if (remote && scenario !== 'open') byId('backendLabel').textContent = 'Gazebo · lidar + odometry';
  if (knowledge !== 'known') {
    byId('poseSource').textContent = (knowledge === 'camera' ? 'Camera' : 'Lidar') + ' + wheel odometry · no prior map';
    byId('backendLabel').textContent = remote ? 'Gazebo · sensor discovery' : 'Kinematic · sensor discovery';
  }
  if (markerRun?.markerMemory) {
    byId('poseSource').textContent = 'Marker map · ' + (knowledge === 'camera' ? 'camera' : 'lidar') + ' + track odometry';
    byId('backendLabel').textContent = remote ? 'Gazebo · marker mapping' : 'Kinematic · marker mapping';
  }
  byId('scanKey').lastChild.textContent = knowledge === 'camera' ? 'Current camera floor edges' : 'Latest lidar hits';
  byId('scanKey').firstElementChild.className = knowledge === 'camera' ? 'key camera-edge' : 'key lidar';
  byId('pastScanKey').firstElementChild.className = knowledge === 'camera' ? 'key camera-surface' : 'key past-lidar';
  byId('pastScanKey').lastChild.textContent = knowledge === 'known' ? 'Previous hits' : 'Mapped ' + knowledge + ' hits';
  const modeNote = byId('modeNote');
  modeNote.hidden = !remote;
  if (remote) {
    const rtf = remoteState?.real_time_factor;
    modeNote.textContent = 'Gazebo controls the simulation clock.' +
      (Number.isFinite(remoteState?.requested_rate) ? ' Requested ' + remoteState.requested_rate + '×.' : '') +
      (Number.isFinite(rtf) ? ' Measured pace ' + rtf.toFixed(1) + '×.' : '');
  }
  renderInspector(remote);
  if (cameraMode) byId('guideNote').hidden = true;
  byId('memCount').textContent = moves.toLocaleString() + ' moves';
  byId('mapHint').hidden = !!(batch?.sample || episode || markerRun || operatorGoal);
  targetX.min = targetY.min = String(-floorLimit());
  targetX.max = targetY.max = String(floorLimit());
  draw();
}

function draw() {
  const displayed = batch?.sample ?? episode;
  const physical = !batch && (markerRun?.timeoutReset ? (backend === 'gazebo' ? remoteState?.observer_pose : pose) : markerRun?.operatorPath.at(-1));
  const robotPose = physical || batch?.sample?.pose || pose;
  const showRobot = physical || knowledge !== 'known' || backend !== 'gazebo' || scenario === 'open' || localization?.localized;
  const size = canvas.clientWidth;
  if (!size) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 3);
  const pixels = Math.round(size * dpr);
  if (canvas.width !== pixels || canvas.height !== pixels) {
    canvas.width = pixels;
    canvas.height = pixels;
  }
  ctx.setTransform(pixels / size, 0, 0, pixels / size, 0, 0);
  ctx.clearRect(0, 0, size, size);
  const pad = Math.max(22, size * .055);
  const scale = (size - 2 * pad) / (2 * CONFIG.halfSize);
  const center = size / 2;
  transform = {center, scale};
  const px = x => center + x * scale;
  const py = y => center - y * scale;
  const line = (x1,y1,x2,y2) => {
    ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke();
  };
  const origin = markerRun?.operatorPath[markerRun?.memoryOriginIndex];
  // The operator view aligns the robot's local coverage grid with the floor.
  if (!byId('coverageKey').hidden && origin && !batch) {
    const width = markerRun.observation.search.cellSize;
    ctx.save();
    ctx.beginPath(); ctx.rect(pad, pad, size - 2*pad, size - 2*pad); ctx.clip();
    ctx.translate(px(origin.x), py(origin.y)); ctx.rotate(-origin.heading); ctx.scale(scale, -scale);
    ctx.fillStyle = '#59998866';
    for (const cell of markerRun.markerMemory.coverage.cells()) ctx.fillRect(cell.x-width/2, cell.y-width/2, width, width);
    ctx.restore();
  }
  ctx.lineWidth = 1;
  ctx.font = Math.max(9, Math.round(size / 57)) + 'px ui-monospace,monospace';
  for (let n = -3; n <= 3; n += .5) {
    ctx.strokeStyle = n === 0 ? '#61705d' : Number.isInteger(n) ? '#3f4b40' : '#313b33';
    line(px(n),pad,px(n),size-pad);
    line(pad,py(n),size-pad,py(n));
    if (Number.isInteger(n)) {
      ctx.fillStyle = '#a3af9f';
      ctx.textAlign = 'center'; ctx.fillText(n, px(n), size-pad+15);
      ctx.textAlign = 'right'; ctx.fillText(n, pad-7, py(n)+3);
    }
  }
  if (knowledge === 'known' && scenario !== 'open') {
    // The inner face of each perimeter wall is also visible to the lidar.
    const thickness = (CONFIG.halfSize - INNER_EDGE) * scale;
    ctx.lineWidth = thickness;
    ctx.strokeStyle = '#8c9d85';
    const inner = INNER_EDGE * scale;
    ctx.strokeRect(center - inner - thickness / 2, center - inner - thickness / 2,
      2 * inner + thickness, 2 * inner + thickness);
  }
  for (const wall of knowledge === 'known' ? SCENARIOS[scenario].walls : []) {
    const x = px(wall.x - wall.w / 2), y = py(wall.y + wall.h / 2);
    ctx.fillStyle = '#8c9d85'; ctx.strokeStyle = '#c4d3bc'; ctx.lineWidth = 1;
    ctx.fillRect(x, y, wall.w * scale, wall.h * scale);
    ctx.strokeRect(x, y, wall.w * scale, wall.h * scale);
  }
  if (!changingSensor && (scenario !== 'open' || knowledge !== 'known')) {
    if (knowledge !== 'known') {
      ctx.fillStyle = knowledge === 'camera' ? '#bfa3e6' : '#75afcf';
      const width = Math.max(2, .045*scale);
      for (const hit of surfaceMap.occupied.values()) ctx.fillRect(px(hit.x)-width/2, py(hit.y)-width/2, width, width);
    }
    const scans = displayedScans();
    for (const frame of scans) {
      const latest = showRobot && frame === scans.at(-1);
      ctx.fillStyle = latest ? '#ffbf5e' : '#75afcf';
      const dot = latest ? 3.5 : 2;
      for (const point of frame.points) {
        if (frame.source === 'camera') {
          ctx.strokeStyle = '#ead4fc'; ctx.lineWidth = 2;
          line(px(point.x)-2,py(point.y),px(point.x)+2,py(point.y));
        } else ctx.fillRect(px(point.x) - dot / 2, py(point.y) - dot / 2, dot, dot);
      }
    }
    const guide = displayed?.guided && displayed.guide;
    if (showRobot && guide && guide !== displayed.target) {
      ctx.strokeStyle = '#ffd391'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(px(guide.x), py(guide.y), 4, 0, Math.PI * 2); ctx.stroke();
    }
  }
  const path = physical ? markerRun.operatorPath : displayed?.path;
  if (path?.length) {
    ctx.beginPath(); ctx.moveTo(px(path[0].x), py(path[0].y));
    for (const point of path.slice(1)) ctx.lineTo(px(point.x), py(point.y));
    ctx.strokeStyle = '#a7c891'; ctx.lineWidth = 2; ctx.stroke();
  }
  const target = displayed?.target ?? (operatorGoal?.kind === 'waypoint' ? operatorGoal : null);
  if (target) {
    ctx.strokeStyle = '#596557'; ctx.lineWidth = 1; ctx.setLineDash([3,5]);
    if (showRobot) line(px(robotPose.x),py(robotPose.y),px(target.x),py(target.y));
    ctx.setLineDash([]);
    const x = px(target.x), y = py(target.y), radius = Math.max(6, scale * CONFIG.arrivalRadius);
    ctx.strokeStyle = '#ff9075'; ctx.fillStyle = '#f8795430'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(x,y,radius,0,Math.PI*2); ctx.fill(); ctx.stroke();
    line(x-radius-4,y,x-radius+1,y); line(x+radius-1,y,x+radius+4,y);
    line(x,y-radius-4,x,y-radius+1); line(x,y+radius-1,x,y+radius+4);
  }
  if (operatorGoal?.kind === 'marker' && !batch) {
    const x = px(operatorGoal.x), y = py(operatorGoal.y);
    ctx.strokeStyle = '#ef62db'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(x, y, scale*CONFIG.arrivalRadius, 0, 2*Math.PI); ctx.stroke();
    ctx.fillStyle = '#ef62db';
    ctx.fillRect(x-4,y-4,8,8);
  }
  // The learner's map has its origin at the first camera pose. Only the operator
  // overlay uses this display transform, never the policy or its remembered point.
  const estimate = markerRun?.observation?.marker?.target;
  if (estimate && origin && !markerRun.timeoutReset && !batch) {
    const c = Math.cos(origin.heading), s = Math.sin(origin.heading);
    const x = px(origin.x + c*estimate.x - s*estimate.y), y = py(origin.y + s*estimate.x + c*estimate.y);
    ctx.strokeStyle = '#65d9eb'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(x,y-7); ctx.lineTo(x+7,y); ctx.lineTo(x,y+7); ctx.lineTo(x-7,y); ctx.closePath(); ctx.stroke();
  }
  if (!showRobot) return;
  ctx.save();
  ctx.translate(px(robotPose.x), py(robotPose.y)); ctx.rotate(-robotPose.heading);
  const robot = Math.max(8, scale * .15);
  ctx.fillStyle = '#d8dfcf'; ctx.fillRect(-robot*.8, -robot*.82, robot*1.55, robot*.32);
  ctx.fillRect(-robot*.8, robot*.5, robot*1.55, robot*.32);
  ctx.fillStyle = '#ec8061'; ctx.fillRect(-robot*.64,-robot*.46,robot*1.29,robot*.92);
  ctx.strokeStyle = '#fff3d7'; ctx.lineWidth = 1.5;
  line(0,0,robot*1.25,0); line(robot*.87,-robot*.24,robot*1.25,0); line(robot*.87,robot*.24,robot*1.25,0);
  if (physical) { ctx.fillStyle = '#fff3d7'; ctx.beginPath(); ctx.arc(0,0,2,0,2*Math.PI); ctx.fill(); }
  ctx.restore();
}

function api(path, payload, keepalive = false) {
  return (worldConnection?.request ?? requestWorld)(path, payload, keepalive);
}

function saveLayoutUrl() {
  const url = new URL(location.href);
  url.searchParams.set('layout', scenario);
  url.searchParams.set('goal', goalMode.value);
  if (scenario === 'generated' && SCENARIOS.generated.seed !== undefined) url.searchParams.set('seed', SCENARIOS.generated.seed);
  else url.searchParams.delete('seed');
  history.replaceState(null, '', url);
}

async function switchGazeboLayout(layout) {
  const port = layout === 'open' ? '18773' : livePorts[layout];
  const next = await connectWorld(port);
  try {
    const state = await next.request('state');
    if (!state.ready || (state.scenario ?? 'open') !== layout) throw new Error('The selected Gazebo layout is not ready.');
    if (goalMode.value !== 'waypoint' && !state.marker_camera) throw new Error('This Gazebo layout needs its camera-enabled build.');
    await releaseSession();
    save(true);
    worldConnection?.close();
    worldConnection = next;
    remoteState = state;
    if (state.layout_spec) SCENARIOS.generated = state.layout_spec;
  } catch (error) { next.close(); throw error; }
  scenario = layout;
  markerRun = episode = batch = repeatAt = null;
  idleTruth = operatorGoal = null;
  localization = lastOdom = lastScanTime = null;
  pose = {...SCENARIOS[layout].start};
  paused = false; arrivals = budget = 0;
  resetFloorScans();
  saveLayoutUrl();
  updateRemotePose(remoteState);
}
function localizationError(message) {
  localization = {...localization, localized:false};
  return new Error(message);
}
function measuredPose(data) {
  const p = data.pose;
  const heading = p?.heading ?? p?.yaw;
  if (![p?.x,p?.y,heading].every(Number.isFinite)) throw localizationError('Gazebo pose is unavailable.');
  return {x:p.x, y:p.y, heading};
}
function updateRemotePose(data) {
  if (knowledge !== 'known') {
    const encoder = data.encoder_pose ?? (data.pose_source === 'track odometry' ? data.pose : null);
    if (!encoder) throw localizationError('Waiting for track odometry from the discovery world.');
    surveyOdometry = lastOdom ? applyOdometry(surveyOdometry ?? pose, lastOdom, encoder) : {...encoder};
    pose = surfaceMap.odom ? applyOdometry(surfaceMap.pose, surfaceMap.odom, surveyOdometry) : {...surveyOdometry};
    lastOdom = encoder;
    if (knowledge === 'lidar' && (data.scan_time !== lastScanTime || lastScanTime === null) && (episode || markerRun)) {
      captureScan(scanFrames, sensedScan(data), surveyOdometry, data.sensor_origin);
      lastScanTime = data.scan_time;
    }
    localization = surveyRegistration ?? {localized:false, method:'Wheel odometry', pose};
    return;
  }
  const odom = measuredPose(data);
  if (scenario === 'open') { pose = odom; localization = null; return; }
  if (!usableScan(data.scan)) {
    localization = null;
    throw localizationError('Waiting for a full lidar scan before localizing.');
  }
  if (Number.isFinite(data.scan_time) && lastScanTime !== null) {
    if (data.scan_time === lastScanTime && localization?.localized) return;
    if (data.scan_time < lastScanTime) {
      lastOdom = null;
      resetFloorScans();
    }
  }
  const predicted = lastOdom ? applyOdometry(pose, lastOdom, odom) : odom;
  const start = SCENARIOS[scenario].start;
  // These isolated worlds spawn at a known pose. Use that anchor only with
  // untouched launch odometry and no completed pulse in the current session.
  const atStart = data.last_sequence === 0 && odom.x === start.x &&
    odom.y === start.y && odom.heading === start.heading;
  const prior = lastOdom ? pose : atStart ? start : null;
  localization = correctPoseFromScan(scenario, predicted, data.scan, data.sensor_origin, prior);
  if (!localization.localized) {
    throw localizationError(localization.ambiguous ? 'This lidar scan fits several places on the map. Skala’s position is uncertain.' :
      'This lidar scan does not match the map closely enough to locate Skala.');
  }
  if (localization.method === 'Map relocalization') episode?.actionTable?.clear();
  pose = localization.pose;
  captureScan(scanFrames, data.scan, pose, data.sensor_origin, localization);
  lastOdom = odom;
  lastScanTime = data.scan_time ?? null;
}
function simulatedFrame(truth, marker, width, height) {
  return markerFrame(scenario, truth, marker, width, height, undefined, knowledge !== 'known');
}
function measureVisualScan(frame) {
  if (knowledge !== 'camera') return;
  visualScan = cameraRanges(frame);
  captureScan(scanFrames, visualScan, surveyOdometry ?? pose, cameraOffset, null, 'camera');
  localization = surveyRegistration;
}
function markerScan(run) {
  if (knowledge === 'camera') return visualScan;
  if (backend === 'gazebo') return sensedScan(remoteState);
  return scenario !== 'open' || knowledge === 'lidar' ? rayScan(scenario, run.truePose) : null;
}
async function releaseSession() {
  if (!session) return;
  try {
    const data = await api('stop', {session});
    session = null; remoteState = data;
    if (data.pose) {
      try { updateRemotePose(data); }
      catch (error) { notice(error.message); }
    }
  } catch (error) {
    if (error.status === 409) session = null;
    else throw error;
  }
}
async function claimSession() {
  const data = await api('start', {});
  session = data.session; remoteState = data;
  if (!session) throw new Error('Gazebo did not return control of the drive.');
  try {
    if (data.layout_spec) SCENARIOS.generated = data.layout_spec;
    updateRemotePose(data);
  } catch (error) {
    await releaseSession();
    throw error;
  }
}
function startDrive(target, previous, trueStart, settings) {
  episode = createEpisode({...settings, seed:DEFAULT_SEED + attempt, start:{...pose}, target, scenario, layoutKnowledge:knowledge,
    guided:knowledge === 'known' && scenario !== 'open' && byId('guided').checked,
    trueStart:backend === 'local' ? trueStart : undefined,
    scan:backend === 'gazebo' ? sensedScan(remoteState) : undefined,
    sensorOffset:backend === 'gazebo' ? remoteState.sensor_origin : undefined, localization,
    obstacleMap:previous?.obstacleMap});
  pose = episode.pose;
  episode.experienceAtStart = settings.decayOrigin?.moves ?? explorationExperience(settings.startEpsilon);
  if (backend === 'local') captureEpisode(episode);
  else if (knowledge === 'lidar') updateRemotePose(remoteState);
}

function sampleMarkerMotion(run, physical, previous = run.operatorPath.at(-1) ?? physical) {
  if (!physical) return;
  if (backend === 'local' && crossedMarker(previous, physical, run.placement)) run.touched = true;
  const last = run.operatorPath.at(-1);
  if (!last || last.x !== physical.x || last.y !== physical.y || last.heading !== physical.heading) run.operatorPath.push({...physical});
}
function markerContact(run) {
  if (backend === 'gazebo') {
    sampleMarkerMotion(run, remoteState.observer_pose);
    return remoteState.marker_reached;
  }
  sampleMarkerMotion(run, run.phase === 'drive' ? episode.truePose ?? episode.pose : run.truePose);
  return run.touched;
}
function acceptActionState(data) {
  remoteState = data;
  try { updateRemotePose(data); }
  catch (error) {
    // Physical arrival is conclusive even if the final scan cannot localize the robot.
    if (!markerRun || !data.marker_reached) throw error;
  }
}
function finishMarkerArrival(run) {
  if (run.phase === 'reached') return;
  run.status = run.phase = 'reached';
  if (episode) episode.status = 'reached';
  run.message = 'Reached the placed marker.';
  arrivals++;
  repeatAt = byId('respawn').checked ? performance.now() + 900 : null;
}
function checkMarkerArrival() {
  if (markerContact(markerRun)) finishMarkerArrival(markerRun);
  else if (episode.status === 'reached') {
    episode.status = episode.steps >= episode.maxSteps ? 'timeout' : 'running';
  }
}

async function gazeboCamera(token) {
  const frame = await api('camera', session ? {session} : undefined);
  if (token !== revision) return null;
  frame.rgb = Uint8Array.from(atob(frame.rgb), c => c.charCodeAt(0));
  return frame;
}
async function currentCameraFrame(truth, token) {
  if (backend === 'gazebo') return gazeboCamera(token);
  const placement = markerRun?.placement ?? (operatorGoal?.kind === 'marker' ? operatorGoal : null);
  return simulatedFrame(truth ?? pose, placement, 320, 184);
}
async function refreshIdleCamera() {
  if (knowledge !== 'camera' || episode || markerRun) return;
  const token = revision;
  const image = await currentCameraFrame(idleTruth, token);
  if (image && token === revision) showCameraFrame(null, image, null);
}
function showCameraFrame(run, frame, step, box, reset = false) {
  const previous = reset ? null : previewPose;
  const source = backend === 'gazebo' ? 'Gazebo camera' : 'Kinematic camera';
  const turn = previous ? pose.heading - previous.heading : 0;
  const motion = previous ? ' · Moved ' + metres(Math.hypot(pose.x - previous.x, pose.y - previous.y)) +
    ' · Turned ' + degrees(Math.atan2(Math.sin(turn), Math.cos(turn))) : '';
  byId('cameraReading').textContent = source + (reset ? ' · After timeout reset' : step == null ? ' · Current view' : ' · After move ' + step) + motion;
  previewPose = {...pose};
  drawObservation(byId('camera'), frame, box, run?.camera && cameraModel.input === 'gray');
  byId('camera').hidden = false;
}
async function lookForMarker(token) {
  const run = markerRun;
  const arrived = markerContact(run);
  if (arrived) finishMarkerArrival(run);
  const image = backend === 'gazebo' ? await gazeboCamera(token) : simulatedFrame(run.truePose, run.placement);
  if (!image) return;
  measureVisualScan(image);
  if (arrived) {
    showCameraFrame(run, image, run.steps);
    if (backend === 'gazebo') await releaseSession();
    return;
  }
  const found = vision.detectGoal(image, pose);
  if (!found) {
    const scan = markerScan(run);
    run.observation = unseenMarkerState(scan);
    if (run.last) run.last.nextState = run.observation;
  }
  showCameraFrame(run, image, run.steps, found?.box);
  if (found) {
    startDrive(found.target, run.previous, run.truePose, {...trialParameters(run),decayOrigin:run.decayOrigin,recentActions:run.recentActions});
    if (run.last) run.last.nextState = waypointState(pose, episode.target, episode.scan);
    episode.steps = run.steps;
    episode.experienceAtStart = run.experienceAtStart;
    episode.transitions.push(...run.transitions);
    episode.last = run.last;
    episode.elapsedSeconds = run.elapsedSeconds;
    episode.totalReward = run.totalReward;
    run.previous = null;
    run.phase = 'drive';
    run.message = 'Marker sighted. Driving toward the last camera estimate.';
    checkMarkerArrival();
    if (episode.status === 'running' && episode.steps >= run.maxSteps) episode.status = 'timeout';
  } else if (run.steps >= run.maxSteps) {
    run.phase = run.status = 'timeout';
    run.message = 'Move limit reached during marker search.';
  } else if (Math.abs(run.swept) >= 2 * Math.PI || run.steps >= 48) {
    run.phase = 'lost';
    run.message = 'Search ended without a detection. Place the marker in clear view.';
  } else {
    run.message = 'Scanning for the magenta marker.';
  }
  if (backend === 'gazebo' && (episode?.status === 'timeout' || run.phase === 'timeout' || run.phase === 'reached' || run.phase === 'lost')) await releaseSession();
}

function markerKnowledgeLabel(observation) {
  return {'never-seen':'Marker never seen', 'in-view':'Marker in view', 'last-seen':'Marker last seen'}[observation.knowledge];
}

function resetMarkerFrame(run) {
  run.markerMemory = createMarkerMemory({recentActions:run.recentActions, searchCoverage:run.searchCoverage});
  run.markerOdometry = new MarkerOdometry();
  run.markerEncoder = {x:0,y:0,heading:0};
  run.memoryOriginIndex = Math.max(0, run.operatorPath.length - 1);
  if (run.observation?.marker) run.observation = {kind:'image',frame:run.steps + 1};
}

function registerMarkerFrame(run, frame, action) {
  const camera = knowledge === 'camera';
  const encoder = backend === 'gazebo' ? remoteState.encoder_pose ?? (remoteState.pose_source === 'track odometry' ? remoteState.pose : null) : run.markerEncoder;
  const scan = camera ? cameraRanges(frame, cameraModel.input) : (run.lidarScan ??
    (backend === 'gazebo' ? remoteState.discovery_scan : rayScan(scenario, run.truePose)));
  const offset = camera ? cameraOffset : backend === 'gazebo' ? remoteState.sensor_origin : undefined;
  const registered = run.markerOdometry.observe(encoder, scan, offset, camera);
  return observeMarkerMemory(run.markerMemory, {frame,input:cameraModel.input,features:run.features,
    pose:registered.pose, localized:registered.localized, scan, sensorOffset:offset, action});
}

async function observeCamera(run, token, action) {
  let frame;
  if (backend === 'gazebo') {
    frame = await gazeboCamera(token);
    if (!frame) return;
  } else {
    frame = simulatedFrame(run.truePose, run.placement, knowledge === 'camera' ? 320 : learner.sensorSize.width,
      knowledge === 'camera' ? 184 : learner.sensorSize.height);
  }
  measureVisualScan(frame);
  if (knowledge === 'lidar') {
    run.lidarScan = markerScan(run);
    if (!usableScan(run.lidarScan)) throw new Error('Waiting for the lidar observation.');
    if (backend === 'local' || !scanFrames.length) captureScan(scanFrames, run.lidarScan, surveyOdometry ?? pose, remoteState?.sensor_origin);
  }
  run.features = learner.visualFeatures(frame, cameraModel.input);
  run.pose = {...pose};
  if (run.path.length) run.path[run.path.length-1] = {...pose};
  run.observation = {kind:'image',frame:run.steps + 1};
  const sighting = run.markerMemory && registerMarkerFrame(run, frame, action);
  if (sighting) {
    const {knowledge,target,bearing,distance,localized} = sighting;
    run.observation.marker = {knowledge,target,bearing,distance,localized};
    if (sighting.search) run.observation.search = sighting.search;
  }
  showCameraFrame(run, frame, run.steps, sighting?.box);
}

async function cameraStep() {
  const token = revision, run = markerRun;
  pendingAction = true;
  try {
    const state = run.observation;
    const {maxSteps, startEpsilon, perTrialDecay, steps} = run;
    const selection = learner.cameraDecision(run.weights, run.features, run.last?.selection, run.experienceAtStart + steps,
      Math.random, undefined, {maxSteps,startEpsilon,perTrialDecay,steps,decayRate:run.decayRate,decayOrigin:run.decayOrigin}, run.lidarScan,run.markerMemory);
    const action = selection.action;
    const {left,right} = ACTIONS[action];
    let elapsed = CONFIG.stepSeconds, arrived;
    if (backend === 'gazebo') {
      const data = await api('action', {session, sequence:remoteState.last_sequence + 1, left, right, duration:elapsed});
      if (token !== revision) return;
      acceptActionState(data); elapsed = data.elapsed;
      arrived = markerContact(run);
    } else {
      run.truePose = moveOnFloor(scenario, run.truePose, action);
      surveyOdometry = integrateTracks(surveyOdometry ?? pose, left*1.04, right*.96, elapsed);
      if (run.markerMemory) run.markerEncoder = integrateTracks(run.markerEncoder, left*1.04, right*.96, elapsed);
      pose = knowledge === 'known' ? {...run.truePose} : {...surveyOdometry};
      arrived = markerContact(run);
      if (knowledge === 'known' && scenario !== 'open') captureScan(scanFrames, rayScan(scenario, pose), pose);
    }
    run.steps++; run.elapsedSeconds += elapsed;
    saveExperience(run.startEpsilon, run.experienceAtStart + run.steps, run.decayRate);
    if (left === -right && left !== 0) run.turns++;
    const reward = learner.cameraReward(arrived, elapsed);
    run.totalReward += reward; run.pose = {...pose}; run.path.push({...pose});
    run.last = {step:run.steps, state, action, selection, left, right, nextState:null, progress:null,
      timeCost:CONFIG.timeCostPerSecond * elapsed, elapsedSeconds:elapsed, reward, totalReward:run.totalReward};
    run.transitions.push(run.last);
    if (run.candidate) {
      cameraModel.moves++; cameraDirty = true;
      if (run.steps % 16 === 0) saveCamera();
    }
    if (arrived || run.steps >= run.maxSteps) {
      if (arrived) finishMarkerArrival(run);
      else { run.status = run.phase = 'timeout'; run.message = 'Move limit reached.'; }
      if (run.candidate) {
        learner.finishTrainingTrial(cameraModel, run.candidate, run.totalReward);
        cameraDirty = true;
      }
      saveCamera();
      await observeCamera(run, token, action);
      if (token !== revision) return;
      run.last.nextState = run.observation;
      if (backend === 'gazebo') await releaseSession();
    } else {
      await observeCamera(run, token, action);
      if (token === revision) run.last.nextState = run.observation;
    }
  } catch (error) {
    if (token === revision) {
      paused = true; notice(error.message);
      if (session) await releaseSession();
    }
  } finally { pendingAction = false; update(); }
}

async function practiceCamera() {
  if (practicing || busy || episode?.status === 'running') return;
  const settings = readParameters();
  if (!settings) return;
  practicing = true; update();
  try {
    await loadCamera();
    const train = toggleLearning.checked;
    const count = train ? 6 * learner.populationSize * learner.trialsPerCandidate : 100;
    let reached = 0, totalMoves = 0, totalReturn = 0;
    for (let i = 0; i < count; i += 12) {
      const n = Math.min(12, count-i);
      const experience = explorationExperience(settings.startEpsilon);
      const stats = trainer.runCameraTrials(cameraModel, {...settings, experienceAtStart:experience, episodes:n, seed:train ? 500 : 238422 + i * 5281,
        learn:train, layout:scenario, layoutKnowledge:knowledge});
      saveExperience(settings.startEpsilon, experience + stats.moves, settings.decayRate);
      if (train) cameraDirty = true;
      reached += stats.reached;
      totalMoves += stats.moves; totalReturn += stats.totalReturn;
      setMemoryNote((train ? 'Training' : 'Evaluating') + ' in the lightweight gym · ' + (i+n) + ' / ' + count);
      update();
      await new Promise(resolve => setTimeout(resolve, 0));
    }
    if (train) saveCamera();
    recordRow([(train ? 'CEM training · ' : 'Frozen evaluation · ') + cameraInput.selectedOptions[0].textContent +
      trialMemoryLabel(settings), 'Batch', SCENARIOS[scenario].label + (train && settings.searchCoverage ? ' + mixed floors' : '') + ' · Kinematic',
      reached + ' / ' + count + ' arrived', totalMoves, '—', seconds(totalMoves * CONFIG.stepSeconds),
      signed(totalReturn, 3) + ' pts','—']);
    setMemoryNote((train ? 'Training' : 'Frozen evaluation') + ' · ' + reached + ' arrivals in ' + count + ' trials.');
  } catch (error) { notice(error.message); }
  finally { practicing = false; update(); }
}

async function searchTurn() {
  const token = revision, run = markerRun;
  const actingAgent = agent, train = toggleLearning.checked;
  pendingAction = true;
  try {
    const before = {...pose};
    const selection = chooseMove(2, run.experienceAtStart + run.steps, Math.random, undefined, run);
    const action = selection.action;
    const {left, right} = ACTIONS[action];
    let elapsed = CONFIG.stepSeconds;
    if (backend === 'gazebo') {
      const data = await api('action', {session, sequence:remoteState.last_sequence + 1,
        left, right, duration:CONFIG.stepSeconds});
      if (token !== revision) return;
      acceptActionState(data);
      elapsed = data.elapsed;
    } else {
      run.truePose = moveOnFloor(scenario, run.truePose, action);
      surveyOdometry = integrateTracks(surveyOdometry ?? pose, left*1.04, right*.96, elapsed);
      pose = knowledge === 'known' ? moveOnFloor(scenario, pose, action) : {...surveyOdometry};
      if (knowledge === 'lidar' || (knowledge === 'known' && scenario !== 'open')) captureScan(scanFrames, rayScan(scenario, run.truePose), pose);
    }
    const turn = pose.heading - before.heading;
    run.swept += Math.atan2(Math.sin(turn), Math.cos(turn));
    if (left === -right && left !== 0) run.turns++;
    const timeCost = CONFIG.timeCostPerSecond * elapsed;
    run.steps++; run.elapsedSeconds += elapsed; run.totalReward -= timeCost;
    saveExperience(run.startEpsilon, run.experienceAtStart + run.steps, run.decayRate);
    run.last = {step:run.steps, action, selection, left, right, state:run.observation, nextState:null, progress:null,
      timeCost, elapsedSeconds:elapsed, reward:-timeCost, totalReward:run.totalReward};
    run.transitions.push(run.last);
    if (train && agent === actingAgent) {
      rememberMove(agent, run.observation.bin, action, before, pose, null, elapsed, -timeCost);
      save();
    }
    await lookForMarker(token);
    if (token === revision && run.phase !== 'search') save(true);
  } catch (error) {
    if (token === revision) {
      paused = true; notice(error.message);
      if (backend === 'gazebo') await releaseSession();
    }
  } finally { pendingAction = false; update(); }
}
function changeLocalLayout(layout) {
  scenario = layout;
  episode = batch = markerRun = repeatAt = null;
  idleTruth = null;
  operatorGoal = null;
  paused = false; budget = 0; pose = {...SCENARIOS[layout].start};
  resetFloorScans();
  saveLayoutUrl();
}
async function configureTrial(reset, layout = null) {
  if (backend === 'gazebo') {
    if (!remoteState?.can_configure) throw new Error('This world needs the updated trial-reset service.');
    remoteState = await api('configure', {session, reset, layout});
    if (remoteState.layout_spec) SCENARIOS.generated = remoteState.layout_spec;
    resetFloorScans(); localization = lastScanTime = null;
    if (reset) {
      pose = {...SCENARIOS[scenario].start};
      surveyOdometry = {...pose};
      lastOdom = knowledge === 'known' ? measuredPose(remoteState) : remoteState.encoder_pose;
    }
    // A rendered lidar frame can lag a successful change to wall geometry.
    // Accept the new scene only once the measured scan fits its map.
    const deadline = performance.now() + 3000;
    for (;;) {
      try { updateRemotePose(remoteState); break; }
      catch (error) {
        if (scenario === 'open' || performance.now() >= deadline) throw error;
        await new Promise(resolve => setTimeout(resolve, 100));
        remoteState = await api('state');
      }
    }
  } else {
    if (layout) SCENARIOS.generated = layout;
    if (reset) pose = {...SCENARIOS[scenario].start};
    resetFloorScans();
  }
  if (layout) saveLayoutUrl();
}
async function setWaypoint(x,y, {reset = false, automatic = false, fromMap = false} = {}) {
  if (connecting || busy || practicing) return;
  const settings = readParameters();
  if (!settings) return;
  const freshSchedule = !automatic && manualEpsilon.checked;
  if (freshSchedule) settings.decayOrigin = {moves:0,weighted:0};
  if (![x,y].every(v => Number.isFinite(v) && Math.abs(v) <= floorLimit())) {
    notice('Select a target within ±' + floorLimit() + ' m on both axes.');
    return;
  }
  if (trialLayout.value === 'fixed' && !targetIsFree(scenario, {x, y})) {
    notice('Choose open floor with enough clearance for Skala.');
    return;
  }
  notice(); ++revision;
  busy = true; update();
  try {
    let next = scenario;
    if (trialLayout.value === 'saved') {
      const choices = savedLayouts.filter(layout => targetIsFree(layout, {x,y}));
      if (!choices.length) throw new Error('No saved layout has clearance at this target.');
      next = choices[Math.floor(Math.random() * choices.length)];
    } else if (trialLayout.value === 'generate') next = 'generated';
    if (next === scenario && (episode ?? markerRun)?.timeoutReset) reset = false;
    if (next !== scenario) {
      if (backend === 'gazebo') await switchGazeboLayout(next);
      else changeLocalLayout(next);
    }
    if (backend === 'gazebo') {
      await releaseSession();
      await claimSession();
    }
    let previous = batch?.sample ?? episode ?? markerRun ?? (idleTruth && {truePose:idleTruth});
    idleTruth = null;
    if (previous?.timeoutReset) previous = null;
    let layout = null;
    if (trialLayout.value === 'generate') {
      for (let i = 0; i < 100; i++) {
        const candidate = generateLayout(crypto.getRandomValues(new Uint32Array(1))[0]);
        if (clearPoint(candidate, {x,y}) && (reset || clearPoint(candidate, pose, false, .28))) { layout = candidate; break; }
      }
      if (!layout) throw new Error('Could not generate a clear floor for this target and robot.');
    }
    if (reset || layout) {
      await configureTrial(reset, layout);
      previous = null; batch = null;
    }
    if (batch?.sample) { pose = {...previous.pose}; scanFrames = batch.scanFrames; }
    batch = null;
    ++attempt; episode = null; repeatAt = null;
    markerRun = null;
    previewPose = null;
    if (knowledge !== 'known') resetFloorScans();
    if (goalMode.value !== 'waypoint') {
      vision ??= await import('./visible-app.mjs');
      if (backend === 'gazebo') {
        await api('place', {session, x, y});
        remoteState = await api('state');
        updateRemotePose(remoteState);
      }
      operatorGoal = {kind:'marker',x,y};
      markerRun = {...settings, phase:'search', placement:{x,y}, truePose:{...(previous?.truePose ?? pose)}, experienceAtStart:settings.decayOrigin.moves,
        previous, operatorPath:[], touched:false, swept:0, turns:0, steps:0, elapsedSeconds:0, totalReward:0, transitions:[],
        last:null, message:'Looking for the magenta marker.'};
      if (learnedMarker()) {
        await loadCamera();
        const cohort = knowledge !== 'known' ? 'discovery-' + knowledge : trialLayout.value === 'fixed' ? scenario : trialLayout.value;
        const candidate = toggleLearning.checked ? learner.trainingCandidate(cameraModel, 'interactive-' + cohort, settings) : null;
        Object.assign(markerRun, {camera:true, input:cameraInput.selectedOptions[0].textContent, phase:'camera', previous:null, pose:{...pose}, path:[{...pose}], status:'running',
          candidate, weights:candidate?.weights ?? cameraModel.policy,
          message:'Driving from camera observations.'});
        if (markerRun.recentActions || markerRun.searchCoverage) resetMarkerFrame(markerRun);
        episode = markerRun;
        if (markerContact(markerRun)) {
          markerRun.candidate = null;
          markerRun.totalReward = learner.cameraReward(true, 0);
          finishMarkerArrival(markerRun);
        }
        await observeCamera(markerRun, revision);
      } else await lookForMarker(revision);
    } else {
      const image = knowledge === 'camera' ? (backend === 'gazebo' ? await gazeboCamera(revision) :
        simulatedFrame(previous?.truePose ?? pose, null, 320, 184)) : null;
      if (image) measureVisualScan(image);
      startDrive({x,y}, previous, previous?.truePose, settings);
      operatorGoal = {kind:'waypoint',x,y};
      if (image) {
        if (backend === 'gazebo') measureVisualScan(image);
        showCameraFrame(episode, image, 0);
      }
    }
    if (freshSchedule) saveExperience(settings.startEpsilon, 0);
    paused = false; budget = 0; lastFrame = null;
    if (fromMap) targetEdited = true;
    targetX.value = Number(x.toFixed(3)); targetY.value = Number(y.toFixed(3));
    if (backend === 'gazebo' && episode && episode.status !== 'running') await releaseSession();
  } catch (error) { paused = true; notice(error.message); if (session) await releaseSession(); }
  finally { busy = false; update(); }
}
canvas.addEventListener('click', event => {
  const box = canvas.getBoundingClientRect();
  if (transform) setWaypoint((event.clientX-box.left-transform.center)/transform.scale,
    (transform.center-(event.clientY-box.top))/transform.scale, {fromMap:true});
});
byId('waypointForm').addEventListener('submit', event => {
  event.preventDefault(); setWaypoint(targetX.valueAsNumber, targetY.valueAsNumber);
});
for (const field of [targetX, targetY]) field.addEventListener('input', () => { targetEdited = true; });
function finishedStep() {
  pose = episode.pose;
  saveExperience(episode.startEpsilon, episode.experienceAtStart + episode.steps, episode.decayRate);
  if (markerRun?.phase === 'drive') {
    checkMarkerArrival();
    if (backend === 'local') {
      const frame = simulatedFrame(episode.truePose ?? pose, markerRun.placement);
      showCameraFrame(markerRun, frame, episode.steps);
    }
  }
  if (backend === 'local') {
    captureEpisode(episode);
    if (!markerRun && knowledge === 'camera') showCameraFrame(episode, simulatedFrame(episode.truePose, null, 320, 184), episode.steps);
  }
  if (toggleLearning.checked) save(episode.status !== 'running');
  update();
}
async function remoteStep() {
  const token = revision;
  const actingAgent = agent;
  pendingAction = true;
  const train = toggleLearning.checked;
  try {
    const index = selectAction(episode, agent, {policy:'learned',train});
    pendingIndex = index; update();
    const {left,right} = ACTIONS[index];
    const data = await api('action', {session, sequence:remoteState.last_sequence+1, left,right,duration:CONFIG.stepSeconds});
    if (token !== revision) return;
    acceptActionState(data);
    if (!Number.isFinite(data.elapsed) || data.elapsed <= 0) throw new Error('Gazebo did not report action duration.');
    let image = null;
    if (markerRun || knowledge === 'camera') {
      try { image = await gazeboCamera(token); }
      catch (error) { if (!markerRun || !data.marker_reached) throw error; }
    }
    if (token !== revision) return;
    if (image) measureVisualScan(image);
    observeStep(episode, agent, index, pose, {train:train && actingAgent === agent, scan:sensedScan(data), localization, elapsedSeconds:data.elapsed});
    finishedStep();
    if (image) {
      showCameraFrame(markerRun, image, episode.steps);
    }
    if (episode.status !== 'running') await releaseSession();
  } catch (error) {
    if (token === revision) {
      paused = true; notice(error.message);
      try { await releaseSession(); } catch { /* The drive also has a command timeout. */ }
    }
  } finally { pendingAction = false; pendingIndex = null; update(); }
}
async function handleTimeout(run) {
  const target = markerRun?.placement ?? run.target;
  if (continueTimeout.checked && target) {
    run.timeoutHandled = true;
    await setWaypoint(target.x, target.y, {reset:resetTimeout.checked, automatic:true});
    return;
  }
  busy = true; ++revision; update();
  try {
    if (backend === 'gazebo') { await releaseSession(); await claimSession(); }
    await configureTrial(true);
    run.timeoutReset = true;
    if (markerRun) {
      const image = backend === 'gazebo' ? await gazeboCamera(revision) :
        simulatedFrame(pose, markerRun.placement, markerRun.camera ? learner.sensorSize.width : undefined,
          markerRun.camera ? learner.sensorSize.height : undefined);
      if (image) showCameraFrame(markerRun, image, run.steps, null, true);
    }
    if (backend === 'gazebo') await releaseSession();
    notice('Trial timed out. Skala is back at the start.');
  } catch (error) {
    run.timeoutHandled = true;
    notice(error.message);
    if (session) await releaseSession().catch(() => {});
  } finally { busy = false; update(); }
}
for (const control of [continueTimeout, resetTimeout, trialLayout, maxSteps, startEpsilon, perTrialDecay, decayRate]) {
  control.addEventListener('change', () => {
    const run = episode ?? markerRun;
    if (run) run.timeoutHandled = false;
  });
}
function frame(now) {
  const delta = lastFrame === null ? 0 : Math.min((now-lastFrame)/1000,.15);
  lastFrame = now;
  const run = episode ?? markerRun;
  const timedOut = run?.status === 'timeout' || markerRun?.phase === 'lost';
  const timeoutAction = continueTimeout.checked || (resetTimeout.checked && !run?.timeoutReset);
  if (!batch && !busy && !pendingAction && !practicing && !document.hidden && timedOut && timeoutAction && !run.timeoutHandled) {
    run.timeoutAt ??= now;
    if (now - run.timeoutAt >= 900) void handleTimeout(run);
  } else if (!busy && !pendingAction && !practicing && !document.hidden && repeatAt !== null && now >= repeatAt) {
    repeatAt = null;
    if (byId('respawn').checked && markerRun?.phase === 'reached') {
      try {
        const next = nextPlacement(scenario, markerRun.operatorPath.at(-1) ?? pose);
        void setWaypoint(next.x, next.y, {automatic:true});
      } catch (error) { notice(error.message); }
    }
  } else if (!busy && !paused && !pendingAction && !document.hidden && markerRun?.phase === 'search') {
    budget += delta * Number(playback.value);
    if (backend === 'gazebo' || budget >= CONFIG.stepSeconds) {
      budget = 0; void searchTurn();
    }
  } else if (!busy && !paused && !pendingAction && markerRun?.camera && episode.status === 'running' && !document.hidden) {
    budget += delta * Number(playback.value);
    if (backend === 'gazebo' || budget >= CONFIG.stepSeconds) {
      budget = 0; void cameraStep();
    }
  } else if (!markerRun?.camera && !busy && !paused && episode?.status === 'running' && !document.hidden) {
    if (backend === 'gazebo') {
      if (!pendingAction && session) void remoteStep();
    } else {
      budget += delta * Number(playback.value);
      while (budget >= CONFIG.stepSeconds && episode.status === 'running') {
        budget -= CONFIG.stepSeconds;
        try {
          stepEpisode(episode, agent, {policy:'learned', train:toggleLearning.checked,
            onMotion:markerRun ? (from,to) => sampleMarkerMotion(markerRun,to,from) : undefined});
        } catch (error) {
          paused = true;
          notice(error.message);
          update();
          break;
        }
        finishedStep();
      }
    }
  }
  requestAnimationFrame(frame);
}
async function togglePause(reason = '') {
  if (busy || (episode?.status !== 'running' && markerRun?.phase !== 'search')) return;
  batch = null; busy = true; ++revision; update();
  try {
    if (paused && backend === 'gazebo') {
      await releaseSession();
      await claimSession();
      if (markerRun?.camera) {
        episode.pose = {...pose}; await observeCamera(markerRun, revision); paused = false; notice(); return;
      }
      if (markerRun?.phase === 'search') {
        await lookForMarker(revision);
        paused = false; notice(); return;
      }
      // An interrupted pulse has no learned reward. Resume from the settled pose.
      episode.pose = {...pose};
      if (knowledge === 'camera') measureVisualScan(await gazeboCamera(revision));
      if (scenario !== 'open' || knowledge !== 'known') { episode.scan = sensedScan(remoteState); episode.localization = localization; }
      episode.path.push({...pose});
      episode.distance = Math.hypot(episode.target.x - pose.x, episode.target.y - pose.y);
      if (episode.distance <= CONFIG.arrivalRadius) episode.status = 'reached';
      if (markerRun?.phase === 'drive') checkMarkerArrival();
      if (episode.status !== 'running') await releaseSession();
    } else if (backend === 'gazebo') await releaseSession();
    paused = !paused;
    budget = 0; lastFrame = null; notice(reason);
  } catch (error) { paused = true; notice(error.message); }
  finally { busy = false; update(); }
}
byId('pause').addEventListener('click', () => togglePause());
byId('practice').addEventListener('click', async () => {
  if (learnedMarker()) { await practiceCamera(); return; }
  if (practicing || backend !== 'local' || (episode?.status === 'running' && !paused)) return;
  const settings = readParameters();
  if (!settings) return;
  if (markerRun) { markerRun = null; repeatAt = null; episode = null; }
  practicing = true;
  batch = {index:0, reached:0, total:0, sample:null};
  const train = toggleLearning.checked;
  update();
  try {
    for (let i = 0; i < 100; i += 5) {
      trainAgent(agent, {...settings, experienceAtStart:explorationExperience(settings.startEpsilon), episodes:5, scenario, train, layoutKnowledge:knowledge, guided:knowledge === 'known' && scenario !== 'open' && byId('guided').checked,
        seed:DEFAULT_SEED + agent.moves + i,
        onEpisode(completed) {
          saveExperience(settings.startEpsilon, completed.experienceAtStart + completed.steps, settings.decayRate);
          recordResult(completed, 'Practice', completed.target);
          batch.index++;
          if (completed.status === 'reached') batch.reached++;
          batch.total += completed.totalReward;
          batch.sample = completed;
        }
      });
      // Each practice sample starts a separate simulated run.
      batch.scanFrames = [];
      captureEpisode(batch.sample, batch.scanFrames);
      setMemoryNote('Practicing · ' + (i+5) + ' of 100 targets'); update();
      await new Promise(resolve => setTimeout(resolve, 60));
    }
    save(true);
    if (!paused || episode?.status !== 'running') {
      episode = batch.sample; pose = episode.pose; scanFrames = batch.scanFrames; paused = false;
    }
    setMemoryNote('Practice finished · reached ' + batch.reached + ' of 100 training targets.');
  } catch (error) { notice(error.message); }
  finally { practicing = false; update(); }
});
byId('backend').addEventListener('change', async event => {
  const next = event.target.value;
  if (busy || practicing || next === backend) return;
  ++revision; busy = true; update();
  try {
    await releaseSession();
    const state = next === 'gazebo' ? await api('state') : null;
    save(true); backend = next; remoteState = state;
    markerRun = null; repeatAt = null; idleTruth = operatorGoal = null; arrivals = 0;
    if (state?.marker_default && !params.has('goal')) goalMode.value = 'marker';
    if (state?.layout_spec) SCENARIOS.generated = state.layout_spec;
    if (state && !state.marker_camera) goalMode.value = 'waypoint';
    scenario = state ? (state.scenario ?? 'open') : scenario;
    localization = lastOdom = lastScanTime = null;
    pose = {...SCENARIOS[scenario].start};
    resetFloorScans();
    agent = loadAgent(); savedMoves = agent.moves;
    byId('savedExperience').open = !!agent.moves;
    batch = null; memoryView = ''; byId('memoryState').value = 'auto';
    episode = null; paused = false; budget = 0;
    const auto = playback.querySelector('option[value="gazebo"]');
    if (state) {
      if (!auto) playback.add(new Option('Gazebo clock', 'gazebo'));
      playback.value = 'gazebo';
    } else { auto?.remove(); playback.value = '4'; }
    if (learnedMarker()) await loadCamera();
    setMemoryNote(memoryLocation());
    if (state?.pose && (scenario === 'open' || usableScan(state.scan))) updateRemotePose(state);
    await refreshIdleCamera();
    notice(state && !state.ready ? 'Waiting for a fresh Gazebo pose. Set a waypoint when the world is running.' : '');
    suggestTarget();
  } catch (error) { paused = true; event.target.value = backend; notice(error.message); }
  finally { busy = false; update(); }
});
byId('scenario').addEventListener('change', async event => {
  const next = event.target.value;
  if (!SCENARIOS[next] || next === scenario || busy || practicing) return;
  notice(); busy = true; ++revision;
  try {
    if (backend === 'gazebo') {
      await switchGazeboLayout(next);
    } else {
      if (next === 'generated') SCENARIOS.generated = generateLayout(crypto.getRandomValues(new Uint32Array(1))[0]);
      changeLocalLayout(next);
    }
    suggestTarget();
  } catch (error) { notice(error.message); }
  finally { busy = false; update(); }
});
knowledgeControl.addEventListener('change', async () => {
  if (knowledgeControl.disabled) return;
  const next = knowledgeControl.value;
  busy = changingSensor = true;
  byId('cameraPanel').open = next === 'camera';
  update();
  try {
    // Let the acknowledged pulse finish on its original policy and move counter.
    while (pendingAction) await new Promise(resolve => setTimeout(resolve, 20));
    const token = ++revision;
    const active = episode?.status === 'running' || markerRun?.phase === 'search';
    const truth = (episode ?? markerRun)?.timeoutReset ? pose : episode?.truePose ?? markerRun?.truePose ?? idleTruth ?? pose;
    knowledge = next;
    try { sessionStorage.setItem('skala-layout-knowledge', knowledge); } catch {}
    if (!active) {
      idleTruth = {...truth};
      episode = markerRun = batch = repeatAt = null;
      paused = false;
    }
    if (knowledge === 'known' && backend === 'local') pose = {...truth};
    localization = null;
    lastOdom = backend === 'gazebo' && knowledge !== 'known' ? remoteState?.encoder_pose : null;
    resetFloorScans();
    changingSensor = false;
    update();
    if (backend === 'gazebo') {
      remoteState = await api('state');
      updateRemotePose(remoteState);
    }
    if (learnedMarker()) await loadCamera();
    if (active && markerRun?.camera) {
      // The result spans two input models and cannot score a single candidate.
      markerRun.candidate = null;
      markerRun.weights = cameraModel.policy;
      markerRun.lidarScan = null;
      markerRun.message = 'Sensor changed. Candidate training resumes next trial.';
      await observeCamera(markerRun, token);
    } else if (active && markerRun?.phase === 'search') {
      await lookForMarker(token);
    } else {
      const image = knowledge === 'camera' ? await currentCameraFrame(truth, token) : null;
      if (image && active) measureVisualScan(image);
      if (active) {
        const fresh = createEpisode({...trialParameters(episode), start:pose, target:episode.target, scenario,
          layoutKnowledge:knowledge, guided:knowledge === 'known' && byId('guided').checked,
          trueStart:backend === 'local' ? truth : undefined,
          scan:backend === 'gazebo' ? sensedScan(remoteState) : undefined,
          sensorOffset:remoteState?.sensor_origin, localization});
        for (const key of ['layoutKnowledge','pose','truePose','odometry','scan','surfaceMap','sensorOffset','localization','obstacleMap','guide','guided'])
          episode[key] = fresh[key];
        if (backend === 'local') captureEpisode(episode);
      }
      if (image) showCameraFrame(episode, image, active ? episode.steps : null);
    }
    notice();
  } catch (error) { paused = true; notice(error.message); }
  finally { changingSensor = busy = false; budget = 0; lastFrame = null; update(); }
});
document.addEventListener('visibilitychange', () => {
  lastFrame = null;
  if (document.hidden) {
    save(true);
    if (backend === 'gazebo' && !paused && !busy && (episode?.status === 'running' || markerRun?.phase === 'search')) {
      void togglePause('Gazebo paused when this tab was hidden. Select Resume run to continue this trial.');
    }
  }
});
window.addEventListener('pagehide', () => {
  save(true);
  if (session) api('stop', {session}, true).catch(() => {});
});
byId('respawn').addEventListener('change', () => {
  repeatAt = byId('respawn').checked && markerRun?.phase === 'reached' ? performance.now() + 900 : null;
});
goalMode.addEventListener('change', async () => {
  if (goalMode.value !== 'waypoint' && backend === 'gazebo' && !remoteState?.marker_camera && scenario !== 'open') {
    goalMode.value = 'waypoint';
    notice('This running world predates the marker camera. Relaunch this layout for Gazebo marker trials, or open the same floor in the lightweight gym.');
    const link = document.createElement('a'), url = new URL('/', location.href);
    url.port = '18769'; url.search = new URLSearchParams({goal:'marker',layout:scenario});
    link.href = url.href; link.textContent = SCENARIOS[scenario].label; link.target = '_blank'; link.rel = 'noopener';
    byId('notice').append(' ', link);
    return;
  }
  busy = true; ++revision; repeatAt = null; update();
  try {
    await releaseSession();
    if (goalMode.value !== 'waypoint' && backend === 'gazebo' && !remoteState?.marker_camera) {
      await switchGazeboLayout('open');
    }
    if (learnedMarker()) await loadCamera();
    idleTruth = (episode ?? markerRun)?.timeoutReset ? {...pose} : episode?.truePose ?? markerRun?.truePose ?? idleTruth;
    operatorGoal = null;
    markerRun = episode = batch = null; paused = false; budget = 0; arrivals = 0;
    resetFloorScans();
    await refreshIdleCamera();
    notice();
    suggestTarget();
  } catch (error) { paused = true; notice(error.message); }
  finally { busy = false; update(); }
});
function resetLearnedMoves() {
  agent = createAgent(DEFAULT_SEED); savedMoves = 0; memoryView = '';
  byId('memoryState').value = 'auto';
  setMemoryNote('Movement memory cleared.');
  update();
}
byId('clearMemory').addEventListener('click', () => {
  if (!window.confirm('Clear all learned moves for this simulator in this browser?')) return;
  saveExperience(parameters.startEpsilon, 0);
  if (episode?.status === 'running' || markerRun?.phase === 'search') {
    const run = episode ?? markerRun;
    run.experienceAtStart = -run.steps;
    run.decayOrigin = {moves:0,weighted:0};
  }
  if (learnedMarker()) { cameraModel = learner.newCameraPolicy(undefined, cameraInput.value, knowledge === 'lidar', searchCoverage.checked); cameraDirty = true; saveCamera(); setMemoryNote('Camera policy reset to its untrained weights.'); update(); return; }
  resetLearnedMoves();
  try {
    localStorage.setItem(key(), JSON.stringify(agent));
    localStorage.removeItem(key(1));
  } catch { notice('Moves cleared in this tab. Browser storage could not be updated.'); }
});
window.addEventListener('storage', event => {
  if (event.key === cameraKey && event.newValue && !markerRun?.camera && !practicing) {
    try { cameraModel = learner.restoreCameraPolicy(event.newValue); update(); } catch { /* Invalid peer checkpoint. */ }
  }
  if (event.key !== key() || !event.newValue) return;
  try { if (JSON.parse(event.newValue).moves === 0) resetLearnedMoves(); } catch { /* Invalid checkpoint. */ }
});
toggleLearning.addEventListener('change', update);
manualEpsilon.addEventListener('change', update);
async function changeCameraPolicy() {
  const inherited = await loadCamera();
  const input = cameraInput.selectedOptions[0].textContent;
  setMemoryNote(inherited ? 'Searched-area policy inherited the ' + input + ' camera weights. Search weight starts at zero.' :
    input + (searchCoverage.checked ? ' searched-area' : '') + ' policy loaded.');
  update();
}
cameraInput.addEventListener('change', changeCameraPolicy);
searchCoverage.addEventListener('change', changeCameraPolicy);
if (learnedMarker() && !connecting) loadCamera().then(update).catch(error => notice(error.message));
new ResizeObserver(draw).observe(canvas);
byId('memoryLink').addEventListener('click', () => { byId('savedExperience').open = true; });
byId('savedExperience').addEventListener('toggle', () => update());
byId('memoryState').addEventListener('change', () => update());
byId('guided').addEventListener('change', () => update());
setMemoryNote(memoryLocation());
byId('savedExperience').open = !!agent.moves;
suggestTarget();
update();
requestAnimationFrame(frame);
if (location.port === '18769') refreshIdleCamera().then(update).catch(error => notice(error.message));
// Only the ROS bridge page advertises the optional live Gazebo interface.
if (location.port !== '18769') {
  (async () => {
    const layout = params.get('layout');
    if (Object.hasOwn(livePorts, layout) && [...Object.values(livePorts),'18773'].includes(location.port)) {
      worldConnection = await connectWorld(layout === 'open' ? '18773' : livePorts[layout]);
    }
    const state = await api('state');
    if (state.backend === 'gazebo') {
      byId('backendRow').hidden = false;
      byId('backend').value = 'gazebo';
      byId('backend').dispatchEvent(new Event('change'));
    }
  })().catch(() => {
    worldConnection?.close(); worldConnection = null;
    notice('Gazebo is unavailable. The kinematic model is active.');
  }).finally(() => {
    connecting = false;
    if (!busy && backend === 'local' && learnedMarker()) loadCamera().then(update).catch(error => notice(error.message));
    update();
  });
}
