// Run with: node software/skala_sim/tests/waypoint_training.mjs
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {
  CONFIG, DEFAULT_SEED, createAgent, createEpisode, describeBin, evaluateAgent, observeStep,
  rememberMove, restoreAgent, selectAction, stepEpisode, trainAgent, unseenMarkerState, waypointState,
} from '../gym/engine.mjs';

const close = (a, b) => assert.ok(Math.abs(a-b) < 1e-12, `${a} differs from ${b}`);
const origin = {x:0, y:0, heading:0};
const unitGoal = {x:1, y:0};
const pivotMemory = createAgent();
const unseen = unseenMarkerState(null);
assert.notEqual(unseen.bin, unseenMarkerState(Array(36).fill(2)).bin);
rememberMove(pivotMemory, unseen.bin, 2, origin, {...origin, heading:.35}, null, .5, -.01);
const observed = waypointState(origin, unitGoal);
rememberMove(pivotMemory, observed.bin, 2, origin, {...origin, x:.01, heading:.35}, .01, .5, 0);
assert.equal(pivotMemory.moves, 2);
assert.equal(pivotMemory.cells[unseen.bin][2].benefit, null);
close(pivotMemory.totals[2].benefit, .01);
close(pivotMemory.totals[2].turn, .35);
assert.equal(pivotMemory.totals[2].progressCount, 1);
assert.deepEqual(restoreAgent(JSON.stringify(pivotMemory)), pivotMemory);
// Both good and poor moves must survive while the episode is still in progress.
const probe = createAgent();
const trial = createEpisode({start: {x: 0, y: 0, heading: 0}, target: {x: 1, y: 0}});
for (const [action, x] of [[0, 0.1], [1, 0]]) {
  observeStep(trial, probe, action, {x, y: 0, heading: 0}, {train: true});
}
assert.equal(trial.status, 'running');
assert.equal(probe.moves, 2);
assert.ok(probe.totals[0].benefit > 0 && probe.totals[1].benefit < 0);
close(trial.totalReward, -CONFIG.timeCostPerSecond);
const [forward, reverse] = trial.transitions;
assert.deepEqual(forward.state, {distance: 1, bearing: 0, bin: 48});
assert.equal(forward.left, .2);
assert.equal(forward.right, .2);
assert.equal(forward.totalReward, forward.reward);
assert.deepEqual(reverse.state, forward.nextState);
close(reverse.totalReward, -CONFIG.timeCostPerSecond);
// Turning toward +Y makes a waypoint on +X lie to the right, without closing distance.
observeStep(trial, probe, 2, {x: 0, y: 0, heading: Math.PI / 2});
assert.equal(trial.last.progress, 0);
assert.equal(trial.last.reward, -CONFIG.stepSeconds * CONFIG.timeCostPerSecond);
assert.equal(trial.last.nextState.bearing, -Math.PI / 2);
assert.equal(trial.last.nextState.bin, 66);
assert.equal(probe.moves, 2);

// All three routes arrive at exactly the same pose. A previously free pivot or
// reverse/forward pair now costs its active simulated duration.
const routes = {};
for (const [name, actions] of Object.entries({
  direct:[0,0,0,0], reverseAndReturn:[0,1,0,0,0,0], fourExtraPivots:[2,3,2,3,0,0,0,0],
})) {
  const e = createEpisode({start:origin, target:{x:.5,y:0}});
  for (const action of actions) stepEpisode(e, probe, {action});
  assert.equal(e.status, 'reached');
  close(e.pose.x,.4);
  close(e.elapsedSeconds, actions.length * CONFIG.stepSeconds);
  close(e.totalReward, .4 - CONFIG.timeCostPerSecond * e.elapsedSeconds);
  routes[name] = {moves:e.steps, elapsedSeconds:e.elapsedSeconds, progressM:.4, reward:e.totalReward};
}
assert.ok(routes.direct.reward > routes.reverseAndReturn.reward && routes.reverseAndReturn.reward > routes.fourExtraPivots.reward);
const stationary = createEpisode({start:origin, target:unitGoal});
observeStep(stationary, probe, 0, origin, {elapsedSeconds:2});
assert.equal(stationary.last.reward, -.04);
assert.equal(stationary.last.timeCost, .04);
const snapshot = JSON.stringify({stationary,probe});
for (const elapsedSeconds of [0,-1,null,NaN,Infinity]) {
  assert.throws(() => observeStep(stationary, probe, 0, origin, {train:true,elapsedSeconds}), /duration/);
}
assert.equal(JSON.stringify({stationary,probe}), snapshot);

// The two observed actions have identical displacement but take different
// amounts of simulated time. Both state-specific and aggregate recall must
// prefer the quicker action, including while steering toward a detour.
const timed = createAgent();
function teach(agent, start, action, end, elapsedSeconds) {
  const e = createEpisode({start,target:unitGoal});
  observeStep(e, agent, action, end, {train:true,elapsedSeconds});
}
teach(timed,origin,0,{...origin,x:.1},2.0);
teach(timed,origin,1,{...origin,x:.1},.5);
const choose = createEpisode({start:origin,target:unitGoal});
assert.equal(selectAction(choose,timed),1);
const general = restoreAgent(JSON.stringify(timed));
general.cells = {};
assert.equal(selectAction(choose,general),1);
choose.guide = {x:.9,y:.05};
assert.equal(selectAction(choose,timed),1);
assert.equal(selectAction(choose,general),1);
close(timed.totals[0].meanReward,.06);
close(timed.totals[1].meanReward,.09);

// Leave the two candidate first actions identical in immediate return. Make
// the next action slower on one branch; changing that timing flips the choice.
function chooseByContinuation(leftSeconds, rightSeconds) {
  const agent = createAgent();
  const left = {x:.025,y:0,heading:.35}, right = {...left,heading:-.35};
  teach(agent,origin,0,{...origin,x:-.2},.5);
  teach(agent,origin,2,left,.5);
  teach(agent,origin,3,right,.5);
  for (const [pose,seconds] of [[left,leftSeconds],[right,rightSeconds]]) {
    teach(agent,pose,0,{...pose,x:pose.x+.1*Math.cos(pose.heading),y:.1*Math.sin(pose.heading)},seconds);
  }
  return selectAction(createEpisode({start:origin, target:unitGoal}),agent);
}
assert.equal(chooseByContinuation(3,.5),3);
assert.equal(chooseByContinuation(.5,3),2);

// Legacy checkpoints retain all movement and raw progress observations.
// Timed means start counting on the first newly measured move.
const v1 = JSON.parse(JSON.stringify(timed)), bin = waypointState(origin,unitGoal).bin;
v1.version = 1;
for (const row of [v1.totals,...Object.values(v1.cells)]) {
  for (const stat of row) {
    if (!stat) continue;
    delete stat.timedCount; delete stat.meanElapsedSeconds; delete stat.meanReward;
  }
}
const migrated = restoreAgent(v1);
assert.equal(v1.version,1);
assert.equal(migrated.version,2);
assert.equal(migrated.totals[0].benefit,v1.totals[0].benefit);
assert.equal(migrated.cells[bin][0].meanReward,null);
assert.equal(migrated.cells[bin][0].meanElapsedSeconds,null);
assert.equal(migrated.cells[bin][0].timedCount,0);
teach(migrated,origin,0,{...origin,x:.2},1.5);
assert.equal(migrated.totals[0].count,2);
close(migrated.totals[0].benefit,.15);
assert.equal(migrated.cells[bin][0].timedCount,1);
close(migrated.cells[bin][0].meanReward,.17);
close(migrated.cells[bin][0].meanElapsedSeconds,1.5);
assert.deepEqual(restoreAgent(JSON.stringify(migrated)),migrated);
const damaged = structuredClone(migrated);
damaged.totals[0].timedCount = damaged.totals[0].count + 1;
assert.throws(() => restoreAgent(damaged), /Invalid/);

for (let bin = 0; bin < 120; bin++) {
  const {minDistance, maxDistance, bearing} = describeBin(bin);
  const distance = Number.isFinite(maxDistance) ? (minDistance + maxDistance) / 2 : minDistance + 1;
  const target = {x: distance * Math.cos(bearing), y: distance * Math.sin(bearing)};
  assert.equal(waypointState({x: 0, y: 0, heading: 0}, target).bin, bin);
}

const agent = createAgent(DEFAULT_SEED);
let observedEpisodes = 0, observedMoves = 0;
const training = trainAgent(agent, {episodes: 100, onEpisode(e) {
  observedEpisodes++;
  observedMoves += e.transitions.length;
  assert.equal(e.transitions.length, e.steps);
  assert.ok(e.steps <= CONFIG.maxSteps);
  assert.equal(e.transitions.at(-1), e.last);
  assert.equal(e.last.totalReward, e.totalReward);
  close(e.totalReward, e.initialDistance - e.distance - CONFIG.timeCostPerSecond * e.elapsedSeconds);
}});
assert.equal(observedEpisodes, 100);
assert.equal(observedMoves, agent.moves);
assert.ok(agent.moves > 0 && Object.keys(agent.cells).length > 0);
const saved = JSON.stringify(agent);
trainAgent(agent,{episodes:4,train:false});
assert.equal(JSON.stringify(agent),saved);
const restored = restoreAgent(saved);
const aggregate = restoreAgent(saved);
aggregate.cells = {}; // Keep every aggregate track effect, remove all state-specific entries.
const panels = [];
for (const options of [{seed: 0xabcdef12, episodes: 60}, {seed: 137081, episodes: 200}]) {
  const full = evaluateAgent(agent, options);
  const untrained = evaluateAgent(createAgent(DEFAULT_SEED), options);
  const ablated = evaluateAgent(aggregate, options);
  assert.deepEqual(evaluateAgent(restored, options), full);
  // Both cold policies have random preferences and the same exploration schedule.
  assert.deepEqual(untrained.learned, untrained.random);
  assert.deepEqual(ablated.random, full.random);
  assert.deepEqual(ablated.heuristic, full.heuristic);
  assert.ok(full.learned.reached > untrained.learned.reached);
  assert.ok(full.heuristic.reached > full.random.reached);
  panels.push({...options, learned: full.learned, actionEffectsOnly: ablated.learned,
    untrained: untrained.learned, random: full.random, heuristic: full.heuristic});
}
assert.equal(JSON.stringify(agent), saved);
assert.equal(JSON.stringify(restored), saved);
assert.deepEqual(aggregate.cells, {});

console.log(JSON.stringify({
  environment: 'Open-floor planar kinematics with exact pose',
  trainSeed: DEFAULT_SEED, training, movesRecorded: agent.moves,
  arrivalRadiusM: CONFIG.arrivalRadius, maxSteps: CONFIG.maxSteps,
  timeCostPerSecond: CONFIG.timeCostPerSecond, sameEndpointRoutes: routes,
  memorySha256: createHash('sha256').update(saved).digest('hex'),
  evaluationFrozen: true, checkpointReproduced: true, panels,
}, null, 2));
