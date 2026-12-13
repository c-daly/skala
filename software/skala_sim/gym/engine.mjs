// Kinematic training and learning from externally observed Gazebo transitions.
import {SCENARIOS, BODY_RADIUS, targetIsFree, sweptIsFree, usableScan, clearanceMask, SECTORS,
  rayScan, correctPoseFromScan, applyOdometry, makeObstacleMap, addScanToMap,
  detourFromScanMap, MeasuredSurfaceMap} from './scenarios.mjs';
import {cameraOffset, cameraRanges, markerFrame} from './visible-app.mjs';
import markerSpec from './markers.json' with {type:'json'};
export const DEFAULT_SEED = 7251;
export const CONFIG = Object.freeze({
  halfSize: 3, bodyRadius: BODY_RADIUS, arrivalRadius: markerSpec.arrival_radius_m, stepSeconds: 0.5,
  maxSteps: 160, startEpsilon: .20, trackSpacing: 0.286, timeCostPerSecond: 0.02,
});
export const ACTIONS = Object.freeze([
  [0.20, 0.20], [-0.20, -0.20], [-0.10, 0.10], [0.10, -0.10],
  [0, 0.20], [0.20, 0], [0, -0.20], [-0.20, 0],
].map(([left, right]) => Object.freeze({left, right})));

const BOUND = CONFIG.halfSize - CONFIG.bodyRadius;
const TAU = 2 * Math.PI;
const BEARINGS = 24;
const RANGE_EDGES = [0.3, 0.6, 1.2, 2.4];
const GOAL_BINS = BEARINGS * (RANGE_EDGES.length + 1);
const CLEARANCE_STATES = 1 + (1 << SECTORS.length); // No scan, or one of the measured sector masks.
const FIRST_UNSEEN_BIN = GOAL_BINS * CLEARANCE_STATES;
const BIN_COUNT = FIRST_UNSEEN_BIN + CLEARANCE_STATES;
const TEST_SEED = 0xabcdef12;
// Recent visits use estimated metres and radians in the current trial's map frame.
const REVISIT_DISTANCE = .02, REVISIT_ANGLE = 2 * Math.PI / 180;
export {samePose, sameSurroundings};

function wrap(angle) {
  return Math.atan2(Math.sin(angle), Math.cos(angle));
}

function random(stream) {
  stream.rng = (stream.rng + 0x6d2b79f5) >>> 0;
  let value = stream.rng;
  value = Math.imul(value ^ (value >>> 15), value | 1);
  value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
  return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
}

function row() {
  return Array(ACTIONS.length).fill(null);
}

function finitePoint(point) {
  return point && Number.isFinite(point.x) && Number.isFinite(point.y);
}

export function createAgent(seed = DEFAULT_SEED) {
  return {version: 2, seed: seed >>> 0, rng: seed >>> 0, moves: 0, cells: {}, totals: row()};
}

function validRow(values, version) {
  if (!Array.isArray(values) || values.length !== ACTIONS.length) return false;
  for (const s of values) {
    if (s === null) continue;
    if (!s || !Number.isSafeInteger(s.count) || s.count <= 0 ||
        ![s.dx, s.dy, s.turn].every(Number.isFinite)) return false;
    const measured = s.progressCount ?? s.count;
    if (!Number.isSafeInteger(measured) || measured < 0 || measured > s.count ||
        (measured ? !Number.isFinite(s.benefit) : s.benefit !== null)) return false;
    if (version === 1) continue;
    if (!Number.isSafeInteger(s.timedCount) || s.timedCount < 0 || s.timedCount > s.count) return false;
    if (s.timedCount === 0) {
      if (s.meanElapsedSeconds !== null || s.meanReward !== null) return false;
    } else if (!Number.isFinite(s.meanElapsedSeconds) || s.meanElapsedSeconds <= 0 || !Number.isFinite(s.meanReward)) {
      return false;
    }
  }
  return true;
}

export function restoreAgent(raw) {
  const agent = typeof raw === 'string' ? JSON.parse(raw) : raw;
  if (!agent || ![1, 2].includes(agent.version) || !Number.isInteger(agent.seed) ||
      !Number.isInteger(agent.rng) || !Number.isSafeInteger(agent.moves) || agent.moves < 0 ||
      !validRow(agent.totals, agent.version) || !agent.cells || typeof agent.cells !== 'object' ||
      Array.isArray(agent.cells) || !Object.entries(agent.cells).every(([key, values]) =>
        /^(0|[1-9]\d*)$/.test(key) && Number(key) < BIN_COUNT &&
        validRow(values, agent.version))) {
    throw new Error('Invalid waypoint movement memory.');
  }
  if (agent.version === 1) {
    // Old means describe displacement and progress. The action timings were never saved.
    const migrate = values => values.map(s => s && {...s, timedCount: 0, meanElapsedSeconds: null, meanReward: null});
    return {...agent, version: 2, totals: migrate(agent.totals),
      cells: Object.fromEntries(Object.entries(agent.cells).map(([bin, values]) => [bin, migrate(values)]))};
  }
  return agent;
}

export function trialParameters({maxSteps = CONFIG.maxSteps, startEpsilon = CONFIG.startEpsilon, perTrialDecay = false, decayRate = 1} = {}) {
  if (!Number.isSafeInteger(maxSteps) || maxSteps < 1) throw new Error('Moves per trial must be a positive whole number.');
  if (!Number.isFinite(startEpsilon) || startEpsilon < 0 || startEpsilon > 1) throw new Error('Starting ε must be between 0% and 100%.');
  if (typeof perTrialDecay !== 'boolean') throw new Error('Invalid ε decay mode.');
  if (!Number.isFinite(decayRate) || decayRate < 0) throw new Error('Decay rate must be a nonnegative number.');
  return {maxSteps, startEpsilon, perTrialDecay, decayRate};
}

export function createEpisode({seed = DEFAULT_SEED, start, trueStart, target, scenario = 'open', maxSteps, startEpsilon, perTrialDecay, decayRate, decayOrigin,
                              scan, localization, sensorOffset, obstacleMap, guided = false, layoutKnowledge = 'known', recentActions = false} = {}) {
  if (!Object.hasOwn(SCENARIOS, scenario)) throw new Error('Unknown training layout.');
  const unknown = layoutKnowledge !== 'known';
  const sampler = {rng: seed >>> 0};
  const point = () => {
    let p;
    do {
      p = {x: (random(sampler) * 2 - 1) * (BOUND - 0.15),
           y: (random(sampler) * 2 - 1) * (BOUND - 0.15)};
    } while (!targetIsFree(scenario, p));
    return p;
  };
  const pose = start ? {...start} : {...point(), heading: (random(sampler) * 2 - 1) * Math.PI};
  if (!finitePoint(pose) || !Number.isFinite(pose.heading)) throw new Error('Invalid start pose.');
  let goal = target;
  if (!goal) {
    do { goal = point(); } while (Math.hypot(goal.x - pose.x, goal.y - pose.y) < 0.4);
  }
  if (!finitePoint(goal) || (!unknown && !targetIsFree(scenario, goal))) throw new Error('The target must be on clear floor.');
  if (!unknown && !scan && !targetIsFree(scenario, trueStart ?? pose)) throw new Error('Starting pose is obstructed.');
  pose.heading = wrap(pose.heading);
  const distance = Math.hypot(goal.x - pose.x, goal.y - pose.y);
  const e = {
    scenario, guided, layoutKnowledge, rng: (sampler.rng ^ 0xa39f174b) >>> 0, pose, target: {x: goal.x, y: goal.y},
    ...trialParameters({maxSteps, startEpsilon, perTrialDecay, decayRate}), decayOrigin, steps: 0, distance, initialDistance: distance, elapsedSeconds: 0, totalReward: 0,
    status: distance <= CONFIG.arrivalRadius ? 'reached' : 'running',
    path: [{...pose}], transitions: [], last: null, recentActions, actionTable: recentActions ? new TrialActionTable(sameWaypointState) : null,
  };
  if (scenario !== 'open' || unknown) {
    if (layoutKnowledge !== 'camera' && scan !== undefined && !usableScan(scan)) throw new Error('Missing lidar measurements.');
    e.truePose = scan !== undefined && !trueStart ? null : {...(trueStart ?? pose)};
    e.odometry = {...pose};
    e.sensorOffset = layoutKnowledge === 'camera' ? cameraOffset : sensorOffset;
    e.scan = scan ?? simulatedScan(e, e.truePose);
    e.localization = localization ?? {method: unknown ? 'Wheel odometry' : 'Known starting pose', residual: null, correction: 0};
    if (unknown && e.truePose) {
      e.surfaceMap = new MeasuredSurfaceMap();
      e.localization = e.surfaceMap.observe(e.scan, e.odometry, e.sensorOffset, layoutKnowledge === 'camera');
    }
    e.obstacleMap = obstacleMap ?? makeObstacleMap();
    refreshGuide(e);
  }
  return e;
}

function simulatedScan(episode, truth) {
  if (episode.layoutKnowledge === 'camera') {
    return cameraRanges(markerFrame(episode.scenario, truth, null, 320, 184, undefined, true));
  }
  return rayScan(episode.scenario, truth, episode.sensorOffset);
}

function refreshGuide(e) {
  if (e.layoutKnowledge === 'known') addScanToMap(e.obstacleMap, e.pose, e.scan, e.sensorOffset);
  setRouteGuidance(e, e.guided);
}

export function setRouteGuidance(e, enabled) {
  e.guided = e.scenario !== 'open' && Boolean(enabled);
  e.guide = e.guided ? detourFromScanMap(e.obstacleMap, e.pose, e.target) : e.target;
}

function goalInBody(pose, target) {
  const dx = target.x - pose.x, dy = target.y - pose.y;
  const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
  return {x: c * dx + s * dy, y: -s * dx + c * dy};
}

function stateBin(angle, distance) {
  // Center bin zero on a straight-ahead target; wrap adjacent headings across -pi/pi.
  const bearing = (Math.round(angle * BEARINGS / TAU) + BEARINGS) % BEARINGS;
  let range = 0;
  while (range < RANGE_EDGES.length && distance >= RANGE_EDGES[range]) range++;
  return range * BEARINGS + bearing;
}

export function waypointState(pose, target, scan) {
  const goal = goalInBody(pose, target);
  const distance = Math.hypot(target.x - pose.x, target.y - pose.y);
  const bearing = Math.atan2(goal.y, goal.x);
  const bin = stateBin(bearing, distance);
  if (!scan) return {distance, bearing, bin};
  const mask = clearanceMask(scan);
  return {distance, bearing, bin: bin + GOAL_BINS * (mask + 1),
    blocked: SECTORS.filter((_, i) => mask & (1 << i))};
}

export function unseenMarkerState(scan) {
  const bin = FIRST_UNSEEN_BIN + (scan ? 1 + clearanceMask(scan) : 0);
  return {bin, ...describeBin(bin)};
}

export function describeBin(bin) {
  if (!Number.isInteger(bin) || bin < 0 || bin >= BIN_COUNT) {
    throw new RangeError('Unknown waypoint state bin.');
  }
  if (bin >= FIRST_UNSEEN_BIN) {
    const mask = bin - FIRST_UNSEEN_BIN - 1;
    return {kind:'unseen', blocked:mask < 0 ? null : SECTORS.filter((_, i) => mask & (1 << i))};
  }
  const range = Math.floor((bin % GOAL_BINS) / BEARINGS);
  const description = {
    minDistance: RANGE_EDGES[range - 1] ?? 0,
    maxDistance: RANGE_EDGES[range] ?? Infinity,
    bearing: wrap((bin % BEARINGS) * TAU / BEARINGS),
  };
  if (bin >= GOAL_BINS) {
    const mask = Math.floor(bin / GOAL_BINS) - 1;
    description.blocked = SECTORS.filter((_, i) => mask & (1 << i));
  }
  return description;
}

function record(table, action, dx, dy, turn, progress, elapsedSeconds, reward) {
  let s = table[action];
  if (!s) table[action] = s = {count: 0, dx: 0, dy: 0, turn: 0, benefit: 0,
    timedCount: 0, meanElapsedSeconds: null, meanReward: null};
  const priorProgressCount = s.progressCount ?? s.count;
  s.count++;
  s.dx += (dx - s.dx) / s.count;
  s.dy += (dy - s.dy) / s.count;
  s.turn += (turn - s.turn) / s.count;
  if (progress === null) {
    s.progressCount = priorProgressCount;
    if (!priorProgressCount) s.benefit = null;
  } else {
    const mean = s.benefit ?? 0;
    s.benefit = mean + (progress - mean) / (priorProgressCount + 1);
    if (s.progressCount !== undefined) s.progressCount++;
  }
  s.timedCount++;
  const elapsedMean = s.meanElapsedSeconds ?? 0, rewardMean = s.meanReward ?? 0;
  s.meanElapsedSeconds = elapsedMean + (elapsedSeconds - elapsedMean) / s.timedCount;
  s.meanReward = rewardMean + (reward - rewardMean) / s.timedCount;
}

export function rememberMove(agent, bin, action, before, after, progress, elapsedSeconds, reward) {
  const dx = after.x - before.x, dy = after.y - before.y;
  const c = Math.cos(before.heading), s = Math.sin(before.heading);
  const bodyX = dx * c + dy * s, bodyY = -dx * s + dy * c;
  const turn = wrap(after.heading - before.heading);
  record(agent.cells[bin] ??= row(), action, bodyX, bodyY, turn, progress, elapsedSeconds, reward);
  record(agent.totals, action, bodyX, bodyY, turn, progress, elapsedSeconds, reward);
  agent.moves++;
}

function predictedReward(local, aggregate, x, y, distance, detour) {
  const measured = local ?? aggregate;
  const gain = distance - Math.hypot(x - measured.dx, y - measured.dy);
  // A saved state's progress was measured toward the final goal. Only blend it
  // when predicting progress toward that same goal instead of a detour waypoint.
  const progress = local && !detour ? 0.85 * gain + 0.15 * local.benefit : gain;
  const duration = local?.meanElapsedSeconds ?? aggregate?.meanElapsedSeconds ?? CONFIG.stepSeconds;
  return progress - CONFIG.timeCostPerSecond * duration;
}

function samePose(a, b) {
  return Math.hypot(a.x-b.x, a.y-b.y) <= REVISIT_DISTANCE && Math.abs(wrap(a.heading-b.heading)) <= REVISIT_ANGLE;
}

function sameSurroundings(a, b) {
  if (a === b) return true;
  if (!a || !b || a.length !== b.length || clearanceMask(a) !== clearanceMask(b)) return false;
  // Also distinguish an opening within a sector that still contains another obstruction.
  for (let i = 0; i < a.length; i++) {
    const nearA = a[i] > 0 ? Math.min(a[i], 1) : 1;
    const nearB = b[i] > 0 ? Math.min(b[i], 1) : 1;
    if (Math.abs(nearA - nearB) > .15) return false;
  }
  return true;
}

function sameWaypointState(a, b) {
  return samePose(a.pose, b.pose) && Math.hypot(a.guide.x-b.guide.x, a.guide.y-b.guide.y) <= REVISIT_DISTANCE &&
    sameSurroundings(a.scan, b.scan);
}

const positionCell = 2 * REVISIT_DISTANCE;
const headingCells = 90, headingCell = TAU / headingCells;
function poseCellKey(x, y, heading) {
  return x + ',' + y + ',' + ((heading % headingCells + headingCells) % headingCells);
}

export class TrialActionTable {
  constructor(sameState) {
    this.sameState = sameState;
    this.cells = new Map();
    this.size = 0;
  }

  clear() {
    this.cells.clear();
    this.size = 0;
  }

  find(state) {
    const {x,y,heading} = state.pose;
    let best = null, bestDistance = Infinity;
    // Check only the pose cells touched by the matching tolerances, including across yaw wrap.
    const xMax = Math.floor((x + REVISIT_DISTANCE) / positionCell);
    const yMax = Math.floor((y + REVISIT_DISTANCE) / positionCell);
    const hMax = Math.floor((heading + REVISIT_ANGLE) / headingCell);
    for (let ix = Math.floor((x - REVISIT_DISTANCE) / positionCell); ix <= xMax; ix++) {
      for (let iy = Math.floor((y - REVISIT_DISTANCE) / positionCell); iy <= yMax; iy++) {
        for (let h = Math.floor((heading - REVISIT_ANGLE) / headingCell); h <= hMax; h++) {
          const bucket = this.cells.get(poseCellKey(ix, iy, h));
          if (!bucket) continue;
          for (const entry of bucket) {
            if (!this.sameState(entry.state, state)) continue;
            const pose = entry.state.pose;
            const distance = ((pose.x-x)/REVISIT_DISTANCE)**2 + ((pose.y-y)/REVISIT_DISTANCE)**2 +
              (wrap(pose.heading-heading)/REVISIT_ANGLE)**2;
            if (distance === 0) return entry;
            if (distance < bestDistance) { best = entry; bestDistance = distance; }
          }
        }
      }
    }
    return best;
  }

  record(state, action, stalled) {
    let entry = this.find(state);
    if (!entry) {
      const {x,y,heading} = state.pose;
      const key = poseCellKey(Math.floor(x/positionCell), Math.floor(y/positionCell), Math.floor(heading/headingCell));
      const bucket = this.cells.get(key) ?? [];
      // Keep the first observation fixed so noisy repeats cannot gradually move the state.
      entry = {state:structuredClone(state), actions:row()};
      bucket.push(entry);
      this.cells.set(key, bucket);
      this.size++;
    }
    const outcome = entry.actions[action] ??= {attempts:0, stalls:0};
    outcome.attempts++;
    if (stalled) outcome.stalls++;
  }

  costsFor(state) {
    const entry = this.find(state);
    return entry ? entry.actions.map(outcome => outcome ? outcome.attempts + outcome.stalls : 0) : null;
  }
}

function recallAction(agent, x, y, distance, scan, observedBin, detour, costs, minimumCost) {
  const offset = scan ? GOAL_BINS * (1 + clearanceMask(scan)) : 0;
  const here = agent.cells[observedBin ?? stateBin(Math.atan2(y, x), distance) + offset];
  let best = -1, high = -Infinity;
  for (let a = 0; a < ACTIONS.length; a++) {
    if (costs && costs[a] !== minimumCost) continue;
    const local = here?.[a];
    const measured = local || agent.totals[a];
    if (!measured) continue;
    const dx = x - measured.dx, dy = y - measured.dy;
    const remaining = Math.hypot(dx, dy);
    let value = predictedReward(local, agent.totals[a], x, y, distance, detour);
    if (remaining <= CONFIG.arrivalRadius) {
      // Arrival is an explicit termination criterion; prefer immediate arrival.
      value += 1;
    } else {
      const c = Math.cos(measured.turn), s = Math.sin(measured.turn);
      const nx = c * dx + s * dy, ny = -s * dx + c * dy;
      const next = detour ? null : agent.cells[stateBin(Math.atan2(ny, nx), remaining) + offset];
      let continuation = -Infinity;
      for (let b = 0; b < ACTIONS.length; b++) {
        const nearby = next?.[b];
        const effect = nearby || agent.totals[b];
        if (effect) continuation = Math.max(continuation, predictedReward(nearby, agent.totals[b], nx, ny, remaining, detour));
      }
      if (Number.isFinite(continuation)) value += 0.9 * continuation;
    }
    if (value > high) { best = a; high = value; }
  }
  return best;
}

// Sample once per autonomous command. Explicit motion probes and stop commands
// bypass policy selection. Frozen policies still explore at their saved experience.
export const explorationFloor = .10;
export function moveEpsilon(moves, floor = explorationFloor, {startEpsilon = CONFIG.startEpsilon, perTrialDecay, maxSteps, steps = 0, decayRate = 1, decayOrigin} = {}) {
  if (startEpsilon <= floor) return startEpsilon;
  if (perTrialDecay) {
    if (maxSteps === 1 || steps === 0 || decayRate === 0) return startEpsilon;
    const progress = steps * decayRate / (maxSteps - 1);
    return progress >= 1 ? floor : startEpsilon * (floor / startEpsilon) ** progress;
  }
  const weighted = decayOrigin ? decayOrigin.weighted + (moves - decayOrigin.moves)*decayRate : moves*decayRate;
  return Math.max(floor, startEpsilon * 2 ** (-Math.max(0,weighted) / 10000));
}

export function chooseMove(preferred, moves, draw = Math.random, floor = explorationFloor, schedule) {
  const epsilon = moveEpsilon(moves, floor, schedule);
  if (draw() < epsilon) return {action:Math.floor(draw() * ACTIONS.length), preferred, epsilon, source:'random'};
  return {action:preferred, preferred, epsilon, source:'policy'};
}

function waypointPreference(episode, agent, policy) {
  if (!['heuristic', 'random', 'learned'].includes(policy)) throw new Error('Unknown waypoint policy.');
  const guide = episode.guide ?? episode.target;
  const detour = guide !== episode.target;
  const {x, y} = goalInBody(episode.pose, guide);
  if (policy === 'heuristic') {
    const bearing = Math.atan2(y, x);
    if (Math.abs(bearing) < 0.20) return {preferred:0};
    return {preferred:bearing > 0 ? 2 : 3};
  }
  if (policy === 'random') return {preferred:Math.floor(random(episode) * ACTIONS.length)};
  const observed = episode.scan ? waypointState(episode.pose, episode.target, episode.scan).bin : undefined;
  const distance = detour ? Math.hypot(x,y) : episode.distance;
  const rank = (costs, minimum) => recallAction(agent, x, y, distance, episode.scan, observed, detour, costs, minimum);
  let preferred = agent.moves ? rank() : -1;
  if (preferred < 0) preferred = Math.floor(random(episode) * ACTIONS.length);
  if (!episode.actionTable?.size || episode.localization?.localized === false) return {preferred};
  const costs = episode.actionTable.costsFor({pose:episode.pose, guide, scan:episode.scan});
  if (!costs) return {preferred};
  const minimum = Math.min(...costs);
  if (costs[preferred] === minimum) return {preferred};
  let alternative = rank(costs, minimum);
  // Even a cold movement table can try a fresh action. Keep exploration's RNG stream intact.
  if (alternative < 0) {
    alternative = preferred;
    do { alternative = (alternative + 1) % ACTIONS.length; } while (costs[alternative] !== minimum);
  }
  return {preferred:alternative, recentAvoided:preferred};
}

export function preferredWaypointAction(episode, agent, policy = 'learned') {
  return waypointPreference(episode, agent, policy).preferred;
}

export function selectAction(episode, agent, {policy = 'learned', draw = () => random(episode)} = {}) {
  episode.experienceAtStart ??= agent.moves;
  const {preferred, recentAvoided} = waypointPreference(episode, agent, policy);
  episode.selectedMove = chooseMove(preferred, episode.experienceAtStart + episode.steps, draw, undefined, episode);
  if (recentAvoided !== undefined) episode.selectedMove.recentAvoided = recentAvoided;
  return episode.selectedMove.action;
}

export function observeStep(episode, agent, action, actualPose,
                            {train = false, scan, localization, contact, elapsedSeconds = CONFIG.stepSeconds} = {}) {
  if (episode.status !== 'running') return episode;
  if (!Number.isInteger(action) || action < 0 || action >= ACTIONS.length ||
      !finitePoint(actualPose) || !Number.isFinite(actualPose.heading)) {
    throw new Error('Invalid action or motion observation.');
  }
  if (episode.layoutKnowledge !== 'camera' && (episode.scenario !== 'open' || episode.layoutKnowledge === 'lidar') && !usableScan(scan)) throw new Error('Missing lidar measurements.');
  if (!Number.isFinite(elapsedSeconds) || elapsedSeconds <= 0) throw new Error('Expected a positive simulated action duration.');
  const state = waypointState(episode.pose, episode.target, episode.scan);
  const pose = {x: actualPose.x, y: actualPose.y, heading: wrap(actualPose.heading)};
  const nextState = waypointState(pose, episode.target, scan);
  const before = state.distance, after = nextState.distance;
  const progress = before - after;
  const timeCost = CONFIG.timeCostPerSecond * elapsedSeconds;
  const reward = progress - timeCost;
  if (train) rememberMove(agent, state.bin, action, episode.pose, pose, progress, elapsedSeconds, reward);
  if (localization?.method === 'Map relocalization') episode.actionTable?.clear();
  else if (episode.actionTable && episode.localization?.localized !== false && localization?.localized !== false) {
    episode.actionTable.record({pose:episode.pose, guide:episode.guide ?? episode.target, scan:episode.scan},
      action, samePose(episode.pose, pose));
  }
  episode.pose = pose;
  if (scan) {
    episode.scan = scan;
    refreshGuide(episode);
  }
  if (localization) episode.localization = localization;
  episode.distance = after;
  episode.elapsedSeconds += elapsedSeconds;
  episode.totalReward += reward;
  episode.steps++;
  episode.last = {step: episode.steps, state, action, ...ACTIONS[action], nextState,
    before, after, progress, elapsedSeconds, timeCost, reward, totalReward: episode.totalReward};
  if (episode.selectedMove?.action === action) episode.last.selection = episode.selectedMove;
  episode.selectedMove = null;
  if (contact !== undefined) episode.last.contact = contact;
  episode.transitions.push(episode.last);
  episode.path.push({...pose});
  if (after <= CONFIG.arrivalRadius) episode.status = 'reached';
  else if (episode.steps >= episode.maxSteps) episode.status = 'timeout';
  return episode;
}

export function stepEpisode(episode, agent, options = {}) {
  if (episode.status !== 'running') return episode;
  if (options.action !== undefined) episode.selectedMove = null;
  const action = options.action ?? selectAction(episode, agent, options);
  if (!Number.isInteger(action) || !ACTIONS[action]) throw new Error('Invalid track action.');
  const {left, right} = ACTIONS[action];
  if (episode.scenario !== 'open' || episode.layoutKnowledge !== 'known') {
    if (!episode.truePose) throw new Error('An external sensor episode needs measured steps.');
    let truth = episode.truePose, contact = false;
    for (let n = 0; n < 8; n++) {
      const previous = truth;
      const candidate = integrateTracks(truth, left, right, CONFIG.stepSeconds / 8);
      if (sweptIsFree(episode.scenario, truth, candidate)) truth = candidate;
      else {
        contact = true;
        truth = {...truth, heading: candidate.heading};
      }
      options.onMotion?.(previous, truth);
    }
    // Encoders integrate commanded track motion, including a fixed mismatch and slip on contact.
    const odometry = integrateTracks(episode.odometry, left * 1.04, right * .96, CONFIG.stepSeconds);
    const predicted = applyOdometry(episode.pose, episode.odometry, odometry);
    const scan = simulatedScan(episode, truth).map(v => v === null ? null : Math.round(v * 100) / 100);
    const localization = episode.surfaceMap ? episode.surfaceMap.observe(scan, odometry, episode.sensorOffset, episode.layoutKnowledge === 'camera') :
      correctPoseFromScan(episode.scenario, predicted, scan, episode.sensorOffset, episode.pose);
    if (!localization.localized && !episode.surfaceMap) throw new Error('Lidar could not place the robot on the map.');
    episode.odometry = odometry;
    episode.truePose = truth;
    return observeStep(episode, agent, action, localization.pose,
      {train: options.train, scan, localization, contact});
  }
  const speed = (left + right) / 2, rate = (right - left) / CONFIG.trackSpacing;
  const turn = rate * CONFIG.stepSeconds;
  const chord = rate === 0 ? speed * CONFIG.stepSeconds : 2 * speed * Math.sin(turn / 2) / rate;
  const direction = episode.pose.heading + turn / 2;
  const limit = value => Math.min(BOUND, Math.max(-BOUND, value));
  const actualPose = {x: limit(episode.pose.x + chord * Math.cos(direction)),
                      y: limit(episode.pose.y + chord * Math.sin(direction)),
                      heading: episode.pose.heading + turn};
  options.onMotion?.(episode.pose, actualPose);
  return observeStep(episode, agent, action, actualPose, options);
}

export function integrateTracks(pose, left, right, seconds) {
  const speed = (left + right) / 2, rate = (right - left) / CONFIG.trackSpacing;
  const turn = rate * seconds;
  const chord = rate === 0 ? speed * seconds : 2 * speed * Math.sin(turn / 2) / rate;
  const direction = pose.heading + turn / 2;
  return {x: pose.x + chord * Math.cos(direction), y: pose.y + chord * Math.sin(direction),
    heading: wrap(pose.heading + turn)};
}

export function moveOnFloor(layout, pose, action) {
  const {left, right} = ACTIONS[action];
  const next = integrateTracks(pose, left, right, CONFIG.stepSeconds);
  return sweptIsFree(layout, pose, next) ? next : {...pose, heading:next.heading};
}

// A differential-drive pulse follows a circular arc (a straight segment for equal tracks).
export function crossedMarker(from, to, marker) {
  const radius = CONFIG.arrivalRadius;
  if (Math.hypot(marker.x-from.x,marker.y-from.y) <= radius || Math.hypot(marker.x-to.x,marker.y-to.y) <= radius) return true;
  const dx = to.x-from.x, dy = to.y-from.y;
  const lengthSquared = dx*dx+dy*dy;
  if (!lengthSquared) return false;
  const turn = wrap(to.heading-from.heading);
  if (Math.abs(turn) < 1e-7) {
    const t = ((marker.x-from.x)*dx+(marker.y-from.y)*dy)/lengthSquared;
    return t > 0 && t < 1 && Math.hypot(from.x+t*dx-marker.x,from.y+t*dy-marker.y) <= radius;
  }
  const offset = .5/Math.tan(turn/2);
  const cx = (from.x+to.x)/2 - offset*dy, cy = (from.y+to.y)/2 + offset*dx;
  const angle = wrap(Math.atan2(marker.y-cy,marker.x-cx) - Math.atan2(from.y-cy,from.x-cx));
  return angle*turn >= 0 && Math.abs(angle) <= Math.abs(turn) &&
    Math.abs(Math.hypot(marker.x-cx,marker.y-cy)-Math.hypot(from.x-cx,from.y-cy)) <= radius;
}

function validateCount(n) {
  if (!Number.isSafeInteger(n) || n < 1) throw new Error('Episode count must be positive.');
}

function blankSummary() {
  return {episodes: 0, reached: 0, meanSteps: 0, meanFinalDistance: 0};
}

function addEpisode(summary, e) {
  summary.episodes++;
  if (e.status === 'reached') summary.reached++;
  summary.meanSteps += (e.steps - summary.meanSteps) / summary.episodes;
  summary.meanFinalDistance += (e.distance - summary.meanFinalDistance) / summary.episodes;
}

function sampleSeed(stream) {
  return Math.floor(random(stream) * 4294967296);
}

export function trainAgent(agent, {episodes = 100, seed, onEpisode, scenario = 'open', guided = false, train = true, layoutKnowledge, experienceAtStart, recentActions = false, ...settings} = {}) {
  validateCount(episodes);
  const stream = seed === undefined && train ? agent : {rng: (seed ?? agent.rng) >>> 0};
  const summary = blankSummary();
  for (let i = 0; i < episodes; i++) {
    const e = createEpisode({seed: sampleSeed(stream), scenario, guided, layoutKnowledge, recentActions, decayOrigin:settings.decayOrigin, ...trialParameters(settings)});
    if (experienceAtStart !== undefined) e.experienceAtStart = experienceAtStart;
    while (e.status === 'running') stepEpisode(e, agent, {train});
    if (experienceAtStart !== undefined) experienceAtStart += e.steps;
    addEpisode(summary, e);
    onEpisode?.(e);
  }
  return summary;
}

export function evaluateAgent(agent, {episodes = 60, seed = TEST_SEED, scenario = 'open', guided = false, layoutKnowledge, recentActions = false, ...settings} = {}) {
  validateCount(episodes);
  const stream = {rng: seed >>> 0};
  const result = {episodes, learned: blankSummary(), random: blankSummary(), heuristic: blankSummary()};
  for (let i = 0; i < episodes; i++) {
    const trial = sampleSeed(stream);
    for (const policy of ['learned', 'random', 'heuristic']) {
      const e = createEpisode({seed: trial, scenario, guided, layoutKnowledge, recentActions, ...trialParameters(settings)});
      while (e.status === 'running') stepEpisode(e, agent, {policy});
      addEpisode(result[policy], e);
    }
  }
  return result;
}
