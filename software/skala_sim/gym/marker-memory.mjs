import {ACTIONS, CONFIG, TrialActionTable, samePose, sameSurroundings} from './engine.mjs';
import {locateMarker} from './locate.mjs';
import {SearchCoverage} from './search-coverage.mjs';

export function createMarkerMemory({recentActions = true, searchCoverage = false} = {}) {
  return {seen:false, target:null, observation:null,
    actionTable:recentActions ? new TrialActionTable(sameMarkerState) : null,
    coverage:searchCoverage ? new SearchCoverage() : null};
}

// A camera frame and a pose in the robot's own map are the only sources of a
// landmark. A fresh memory starts a new placement or a new map coordinate frame.
export function observeMarkerMemory(memory, {frame, input = 'rgb', pose, scan, sensorOffset, features, action,
    localized = true, cameraAvailable = true}) {
  localized = localized && [pose?.x, pose?.y, pose?.heading].every(Number.isFinite);
  const found = cameraAvailable && frame ? locateMarker(frame, 'magenta', {input, mapped:true}) : null;
  if (found) memory.seen = true;
  if (localized && Number.isFinite(found?.forward)) {
    const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
    memory.target = {x:pose.x + c * found.forward - s * found.left,
      y:pose.y + s * found.forward + c * found.left};
  }
  const target = memory.target;
  let bearing = null, distance = null;
  if (localized && target) {
    const dx = target.x - pose.x, dy = target.y - pose.y;
    distance = Math.hypot(dx, dy);
    const angle = Math.atan2(dy, dx) - pose.heading;
    bearing = Math.atan2(Math.sin(angle), Math.cos(angle));
  }
  const previous = memory.observation;
  if (memory.actionTable && localized && previous?.localized && Number.isInteger(action) && ACTIONS[action]) {
    memory.actionTable.record(previous, action, samePose(previous.pose, pose));
  }
  const search = memory.coverage?.observe({frame, pose, scan, sensorOffset, localized, cameraAvailable});
  memory.observation = {knowledge:found ? 'in-view' : memory.seen ? 'last-seen' : 'never-seen',
    target, bearing, distance, box:found?.box ?? null, localized,
    ...(search ? {search} : {}),
    pose:localized ? {...pose} : null, scan:scan?.slice(), features:features?.slice()};
  return memory.observation;
}

function sameMarkerState(a, b) {
  if (a.knowledge !== b.knowledge || !samePose(a.pose,b.pose) || !sameSurroundings(a.scan,b.scan)) return false;
  if (Boolean(a.target) !== Boolean(b.target) ||
      (a.target && Math.hypot(a.target.x-b.target.x, a.target.y-b.target.y) > .15)) return false;
  const left = a.features, right = b.features;
  if (!left || !right) return left === right;
  return left.length === right.length && left.every((value, i) => Math.abs(value-right[i]) <= .15);
}

// Only an out-of-view landmark supplies a steering preference. On reacquisition
// the learned visual scores take over. All preferences precede epsilon sampling.
export function markerPreference(memory, scores, imagePreferred) {
  const state = memory.observation;
  let preferred = imagePreferred;
  if (!state?.localized || !memory.actionTable) return {preferred};
  const changes = {};
  if (state.knowledge === 'last-seen' && state.distance > CONFIG.arrivalRadius) {
    if (Math.abs(state.bearing) > .2) preferred = state.bearing > 0 ? 2 : 3;
    else {
      const front = state.scan?.[0];
      if (!(front > 0 && front < .35)) preferred = 0;
    }
    if (preferred !== imagePreferred) {
      changes.cameraPreferred = imagePreferred;
      changes.memoryPreferred = preferred;
    }
  }
  const costs = memory.actionTable.costsFor(state);
  if (!costs) return {preferred, ...changes};
  const lowest = Math.min(...costs);
  if (costs[preferred] > lowest) {
    changes.recentAvoided = preferred;
    let best = -Infinity;
    for (let i = 0; i < scores.length; i++) {
      if (costs[i] === lowest && scores[i] > best) { best = scores[i]; preferred = i; }
    }
  }
  return {preferred, ...changes};
}
