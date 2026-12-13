// Exercise the same camera training and evaluation entry point used by the gym.
import assert from 'node:assert/strict';
import {newCameraPolicy} from '../gym/camera-policy.mjs';
import {runCameraTrials} from '../gym/camera-training.mjs';
import {MarkerOdometry} from '../gym/marker-odometry.mjs';
import {rayScan} from '../gym/scenarios.mjs';
import {cameraRanges, markerFrame} from '../gym/visible-app.mjs';

const pose = {x:-1, y:.3, heading:.5}, scan = rayScan('doorway', pose);
const odometry = new MarkerOdometry();
for (let move = 0; move < 5; move++) {
  // The encoder advances against a wall, but the measured ranges stay fixed.
  const registration = odometry.observe({...pose,x:pose.x+move*.1}, scan);
  assert.ok(registration.localized);
  assert.ok(Math.hypot(registration.pose.x, registration.pose.y) < .01);
}

const colors = markerFrame('open', pose, null, 180, 96);
for (let p = 0; p < colors.width*colors.height; p++) {
  // A strong red/green edge with the same luminance in both regions.
  const upper = p < colors.width*72;
  colors.rgb.set(upper ? [255, 0, 0] : [0, 76, 0], 3*p);
}
assert.ok(cameraRanges(colors).some(Number.isFinite));
assert.ok(cameraRanges(colors, 'gray').every(v => v === null));

// This frozen controller prefers a left pivot on every image. Seed 43 starts
// facing a marker on the near side. Seed 66 faces a marker behind the doorway wall.
function turningTrial(seed, input, recentActions, options = {}) {
  const model = newCameraPolicy(91317, input, options.layoutKnowledge === 'lidar');
  model.policy.fill(0);
  model.policy[6 + 2*7] = 1; // A2 bias.
  const trace = [];
  runCameraTrials(model, {episodes:1, seed, learn:false, layout:'doorway', recentActions,
    maxSteps:10, policyOnly:true, ...options, onMove:({observation,decision}) => {
      trace.push({state:observation?.knowledge, target:observation?.target, action:decision.action,
        memoryPreferred:decision.memoryPreferred});
    }});
  return trace;
}

let doorwayExample;
for (const input of ['rgb','gray']) {
  const trace = turningTrial(43, input, true);
  assert.equal(trace[0].state, 'in-view');
  assert.ok(Math.abs(trace[0].target.x - .861) < .09 && Math.abs(trace[0].target.y) < .09);
  const lost = trace.findIndex(row => row.state === 'last-seen');
  assert.ok(lost > 0 && lost < trace.length - 1);
  assert.deepEqual(trace[lost].target, trace[lost-1].target);
  assert.equal(trace[lost].action, 3);
  assert.equal(trace[lost].memoryPreferred, 3);
  assert.equal(trace[lost+1].state, 'in-view');
  assert.ok(turningTrial(43, input, false).every(row => row.action === 2));
  assert.ok(turningTrial(66, input, true).every(row => row.state === 'never-seen' && row.target === null));
  assert.ok(turningTrial(43, input, true, {blind:true}).every(row => row.target === null));
  const withLidar = turningTrial(43, input, true, {layoutKnowledge:'lidar'});
  assert.deepEqual(withLidar.slice(0,4).map(row=>row.state), ['in-view','in-view','last-seen','in-view']);
  assert.equal(withLidar[2].action,3);
  const cameraOnly = turningTrial(43, input, true, {layoutKnowledge:'camera'});
  assert.ok(cameraOnly.some(row => row.state === 'last-seen' && row.target));
  assert.ok(turningTrial(43, input, true, {layoutKnowledge:'camera',blind:true}).every(row => row.target === null));
  if (input === 'rgb') doorwayExample = trace.slice(0,lost+2);
}

const learning = newCameraPolicy();
function trainOne(recentActions) {
  runCameraTrials(learning, {episodes:1, seed:9, learn:true, recentActions, maxSteps:6});
  return learning.candidates.reduce((sum,candidate) => sum+candidate.trials, 0);
}
assert.equal(trainOne(false),1);
assert.equal(trainOne(true),1);
assert.equal(trainOne(true),2);
assert.equal(trainOne(false),1);

const trainingSeed = 91317, firstSceneSeed = 418391, episodes = 24;
const model = newCameraPolicy(trainingSeed, 'rgb');
runCameraTrials(model, {episodes:1152, seed:500, learn:true});
const frozen = JSON.stringify(model);
const panels = {};
for (const layout of ['open','doorway','offset']) {
  const results = {};
  for (const recentActions of [false,true]) {
    const arrived = [], summary = {inView:0,lastSeen:0,neverSeen:0,memoryOverrides:0,repeatOverrides:0};
    const totals = runCameraTrials(model, {episodes, seed:firstSceneSeed, learn:false, layout, recentActions,
      onMove:({episode,observation,decision,arrived:reached}) => {
        if (reached) arrived.push(episode);
        if (observation?.knowledge === 'in-view') summary.inView++;
        if (observation?.knowledge === 'last-seen') summary.lastSeen++;
        if (observation?.knowledge === 'never-seen') summary.neverSeen++;
        if (decision.memoryPreferred !== undefined) summary.memoryOverrides++;
        if (decision.recentAvoided !== undefined) summary.repeatOverrides++;
      }});
    results[recentActions ? 'enabled' : 'disabled'] = {totals,arrived,...(recentActions ? {summary} : {})};
  }
  const {enabled,disabled} = results;
  panels[layout] = {disabled:disabled.totals,enabled:enabled.totals,
    onlyWithMemory:enabled.arrived.filter(e=>!disabled.arrived.includes(e)).length,
    onlyWithoutMemory:disabled.arrived.filter(e=>!enabled.arrived.includes(e)).length, ...enabled.summary};
  assert.equal(enabled.summary.inView + enabled.summary.lastSeen + enabled.summary.neverSeen, enabled.totals.moves);
}
assert.equal(JSON.stringify(model),frozen);
console.log(JSON.stringify({training:{trainingSeed,input:'rgb',layout:'open',episodes:1152,trainingScenesSeed:500},
  pairedEvaluation:{firstSceneSeed,seedStride:5281,episodesPerLayout:episodes,maxSteps:160,
    settings:'Frozen image controller and matched exploration draws. Memory used robot-local lidar registration and estimated sighting coordinates.'},
  doorwayExample,panels},null,2));
