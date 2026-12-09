import assert from 'node:assert/strict';
import {cameraAction, cameraDecision, newCameraPolicy, cameraReward, restoreCameraPolicy, visualFeatures} from '../gym/camera-policy.mjs';
import {ACTIONS, moveEpsilon, trialParameters} from '../gym/engine.mjs';
import {markerFrame, detectGoal} from '../gym/visible-app.mjs';
import {runCameraTrials} from '../gym/camera-training.mjs';
assert.equal(cameraReward(false,.5), -.01);
assert.equal(cameraReward(true,.5), .99);
assert.deepEqual([0, 10000, 20000, 100000].map(n => moveEpsilon(n)), [.2, .1, .1, .1]);
const perRun = trialParameters({maxSteps:4, startEpsilon:.8, perTrialDecay:true});
for (const moves of [0, 121027]) {
  const curve = [0,1,2,3].map(steps => moveEpsilon(moves + steps, undefined, {...perRun,steps}));
  assert.deepEqual(curve.map(e => Math.round(e * 100)), [80,40,20,10]);
}
assert.equal(moveEpsilon(121027, undefined, {...perRun,maxSteps:1}), .8);
assert.equal(moveEpsilon(121027, undefined, {...perRun,steps:2,startEpsilon:0}), 0);
assert.equal(moveEpsilon(10000, undefined, {startEpsilon:.8}), .4);
assert.throws(()=>trialParameters({maxSteps:0}));
assert.throws(()=>trialParameters({maxSteps:1.5}));
assert.throws(()=>trialParameters({startEpsilon:1.01}));
assert.throws(()=>trialParameters({decayRate:-1}));
assert.throws(()=>trialParameters({decayRate:Infinity}));
const slowerAfterTraining = {startEpsilon:.8,decayRate:.5,decayOrigin:{moves:5000,weighted:10000}};
assert.equal(moveEpsilon(5000,undefined,slowerAfterTraining),.4);
assert.equal(moveEpsilon(25000,undefined,slowerAfterTraining),.2);
assert.equal(moveEpsilon(25000,undefined,{...slowerAfterTraining,decayRate:0}),.4);
const quickBatch = runCameraTrials(newCameraPolicy(), {episodes:3,seed:418391,learn:false,...perRun});
assert.equal(quickBatch.moves, 12);
const pose = {x:0, y:0, heading:0};
const visible = markerFrame('open', pose, {x:1, y:0});
assert.ok(detectGoal(visible, pose));
const features = visualFeatures(visible);
const alwaysForward = newCameraPolicy().policy.fill(0);
assert.equal(cameraAction(alwaysForward, features, 0, 100000, () => .1), 0);
for (const index of ACTIONS.keys()) {
  const draws = [.099, (index + .5) / ACTIONS.length];
  assert.equal(cameraAction(alwaysForward, features, 0, 100000, () => draws.shift()), index);
}
// A policy can choose the same command indefinitely. Each exploratory draw only
// chooses this move and the very next command returns to the policy.
let decision;
for (let step = 0; step < 160; step++) {
  decision = cameraDecision(alwaysForward, features, decision, 100000 + step, () => .99);
  assert.equal(decision.action, 0);
  assert.equal(decision.source, 'policy');
}
const drawSequence = [.001, .999, .9];
decision = cameraDecision(alwaysForward, features, decision, 100000, () => drawSequence.shift());
assert.deepEqual([decision.action, decision.source], [7, 'random']);
decision = cameraDecision(alwaysForward, features, decision, 100001, () => drawSequence.shift());
assert.deepEqual([decision.action, decision.source], [0, 'policy']);
const panel = {episodes:100,seed:418391,learn:false};
const checks = [];
for (const input of ['rgb','gray']) {
 for (const seed of [91317,7031,20903]) {
  const model = newCameraPolicy(seed,input);
  const initial = runCameraTrials(model,panel);
  const training = runCameraTrials(model,{episodes:1152,seed:500,learn:true});
  assert.equal(model.generation,6);
  assert.equal(model.moves,training.moves);
  const frozen = JSON.stringify(model);
  assert.deepEqual(restoreCameraPolicy(frozen),model);
  const layouts = {};
  for (const layout of ['open','doorway','offset']) layouts[layout] = runCameraTrials(model,{...panel,layout});
  const blind = runCameraTrials(model,{...panel,blind:true});
  assert.equal(JSON.stringify(model),frozen);
  checks.push({input, seed, initial, training, layouts, blind});
 }
}
console.log(JSON.stringify(checks,null,2));
for (const input of ['rgb','gray']) {
  const runs = checks.filter(c=>c.input === input);
  assert.ok(runs.reduce((sum,c)=>sum + c.layouts.open.reached - Math.max(c.initial.reached,c.blind.reached),0) > 0);
}
