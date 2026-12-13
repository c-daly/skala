import assert from 'node:assert/strict';
import test from 'node:test';
import {cameraDecision, cameraReward, newCameraPolicy, randomStream, visualFeatures} from '../gym/camera-policy.mjs';
import {ACTIONS} from '../gym/engine.mjs';
import {createMarkerMemory, observeMarkerMemory} from '../gym/marker-memory.mjs';
import {rayScan, targetIsFree} from '../gym/scenarios.mjs';
import {markerFrame} from '../gym/visible-app.mjs';

const origin = {x:0,y:0,heading:0}, ahead = {x:1,y:.1};
const frozen = newCameraPolicy().policy.fill(0);
function observe(memory, pose, panel, {input = 'rgb', action, localized = true, scan, frame} = {}) {
  frame ??= markerFrame('open',pose,panel,180,96);
  const features = visualFeatures(frame,input);
  return observeMarkerMemory(memory,{frame,input,pose,scan,features,action,localized});
}
function choose(memory, schedule = {startEpsilon:0}, draw = () => 1) {
  return cameraDecision(frozen,memory.observation.features,null,0,draw,undefined,schedule,undefined,memory);
}

test('a camera fix survives occlusion and produces the appropriate relative turn on either side', () => {
  for (const input of ['rgb','gray']) {
    const memory = createMarkerMemory();
    assert.equal(observe(memory,origin,null,{input}).knowledge,'never-seen');
    // Fix in a rotated, translated map frame to exercise both camera extrinsics and pose.
    const start = {x:-1,y:.4,heading:Math.PI/2}, goal = {x:-1.1,y:1.4};
    const seen = observe(memory,start,goal,{input});
    assert.equal(seen.knowledge,'in-view');
    assert.ok(Math.hypot(seen.target.x-goal.x, seen.target.y-goal.y) < .04);
    assert.equal(choose(memory).action,0);
    for (const sign of [-1,1]) {
      const pose = {x:-1,y:.6,heading:Math.PI/2 + sign*Math.PI/2};
      const lost = observe(memory,pose,goal,{input,action:sign > 0 ? 2 : 3});
      assert.equal(lost.knowledge,'last-seen');
      assert.deepEqual(lost.target,seen.target);
      assert.ok(Math.abs(lost.distance-Math.hypot(goal.x-pose.x,goal.y-pose.y)) < .04);
      assert.equal(Math.sign(lost.bearing), -sign);
      assert.equal(choose(memory).action,sign > 0 ? 3 : 2);
    }
    const relocalized = observe(memory,start,{x:-1.18,y:1.55},{input});
    assert.equal(relocalized.knowledge,'in-view');
    assert.ok(Math.hypot(relocalized.target.x+1.18,relocalized.target.y-1.55)<.05);
    assert.equal(choose(memory).action,0, 'visible steering returns to the learned image scores');
  }
});

test('unreliable localization suspends map guidance and preserves an already registered landmark', () => {
  const memory = createMarkerMemory();
  const seen = observe(memory,origin,ahead);
  observe(memory,origin,ahead,{action:0});
  const alternative = choose(memory).preferred;
  assert.notEqual(alternative,0);
  const away = {...origin,heading:Math.PI/2};
  const lost = observe(memory,away,null,{localized:false,action:2});
  assert.equal(lost.bearing,null);
  assert.deepEqual(lost.target,seen.target);
  assert.equal(choose(memory).action,0);
  assert.equal(observe(memory,away,null,{action:0}).knowledge,'last-seen');
  assert.equal(choose(memory).action,3);
  observe(memory,origin,ahead,{action:3});
  assert.equal(choose(memory).preferred,alternative,'returning to the same map recovers the trusted stall');
  const reset = createMarkerMemory();
  assert.equal(observe(reset,away,null).knowledge,'never-seen');
  assert.equal(choose(reset).action,0);
});

test('a wall screens the first sighting and can subsequently hide an already mapped panel', () => {
  const memory = createMarkerMemory();
  const panel = {x:1.6,y:1.3}, doorway = {x:0,y:1.3,heading:0};
  const wall = {x:0,y:0,heading:Math.atan2(panel.y, panel.x)};
  function view(pose, action) {
    const frame = markerFrame('doorway',pose,panel,180,96,undefined,true);
    return observe(memory,pose,null,{action,frame,scan:rayScan('doorway',pose)});
  }
  assert.equal(view(wall).knowledge,'never-seen');
  const seen = view(doorway,0);
  assert.ok(seen.target && seen.knowledge === 'in-view');
  const behindWall = view(wall,1);
  assert.equal(behindWall.knowledge,'last-seen');
  assert.deepEqual(behindWall.target,seen.target);
  assert.equal(view(doorway,0).knowledge,'in-view');
});

test('an unprojectable sighting is distinct from never having seen the target', () => {
  const memory = createMarkerMemory();
  const edge = {x:.6,y:.32};
  const partial = observe(memory,origin,edge);
  assert.equal(partial.knowledge,'in-view');
  assert.equal(partial.target,null);
  const lost = observe(memory,origin,null);
  assert.equal(lost.knowledge,'last-seen');
  assert.equal(lost.distance,null);
  assert.equal(choose(memory).action,0);
  assert.ok(observe(memory,origin,ahead).target);
});

test('unknown, in-view and remembered states keep separate outcomes at the same pose', () => {
  const memory = createMarkerMemory();
  observe(memory,origin,null);
  observe(memory,origin,null,{action:0});
  assert.equal(choose(memory).recentAvoided,0);
  const seen = observe(memory,origin,ahead,{action:1});
  assert.equal(seen.knowledge,'in-view');
  assert.equal(choose(memory).preferred,0);
  observe(memory,origin,null,{action:0});
  assert.equal(choose(memory).preferred,0,'a stalled in-view approach does not count while reacquiring');
  observe(memory,origin,null,{action:0});
  assert.equal(choose(memory).recentAvoided,0);
});

test('recent outcomes track sampled commands, revisits and local lidar while preserving productive repeats', () => {
  const memory = createMarkerMemory(), scan = Array(36).fill(2);
  observe(memory,origin,null,{scan});
  observe(memory,origin,null,{scan,action:1});
  assert.equal(choose(memory).preferred,0,'logging sampled reverse does not penalize preferred forward');
  observe(memory,origin,null,{scan,action:0});
  const afterStall = choose(memory);
  assert.equal(afterStall.recentAvoided,0);
  assert.ok(afterStall.preferred > 1);
  const random = choose(memory,{startEpsilon:1},()=>0);
  assert.equal(random.action,0);
  assert.equal(random.source,'random');
  const changed = scan.slice(); changed[0]=.3;
  observe(memory,origin,null,{scan:changed});
  assert.equal(choose(memory).preferred,0,'different lidar surroundings');
  const advance = createMarkerMemory();
  observe(advance,origin,null,{scan});
  observe(advance,{...origin,x:.1},null,{scan,action:0});
  assert.equal(choose(advance).preferred,0,'forward is still useful at a new position');
  observe(advance,origin,null,{scan,action:1});
  assert.equal(choose(advance).recentAvoided,0,'forward and reverse returned to the earlier state');
  assert.equal(cameraReward(false,.5),-.01);
  assert.equal(cameraReward(true,.5),.99);
});

test('a long return to the same search state retains each earlier action and its outcome', () => {
  const memory = createMarkerMemory();
  const reverse = 1;
  function at(x, action) {
    const pose = {...origin,x};
    observe(memory,pose,null,{action,scan:rayScan('doorway',pose)});
  }
  at(0);
  for (let action = 0; action < ACTIONS.length; action++) {
    if (action !== reverse) at(0,action);
  }
  for (let step = 1; step <= 18; step++) at(-.1*step,reverse);
  for (let step = 17; step > 0; step--) at(-.1*step,0);
  at(-.005,0);
  assert.equal(memory.observation.knowledge,'never-seen');
  assert.equal(choose(memory).preferred,reverse,'reverse led away while all other commands stalled');
  observe(memory,origin,ahead,{scan:rayScan('doorway',origin)});
  assert.equal(choose(memory).preferred,0,'a sighted marker changes the state at this same spot');
  const fresh = createMarkerMemory();
  observe(fresh,origin,null,{scan:rayScan('doorway',origin)});
  assert.equal(choose(fresh).preferred,0,'a new trial starts without the previous attempts');
});

test('grayscale uses observable brightness and shape; featureless views and walls alone supply no landmark', () => {
  const memory = createMarkerMemory();
  const rgb = markerFrame('open',origin,ahead,180,96);
  const gray = {...rgb,rgb:rgb.rgb.slice()};
  for (let i=0;i<gray.rgb.length;i+=3) {
    const intensity = Math.round(.2126*rgb.rgb[i]+.7152*rgb.rgb[i+1]+.0722*rgb.rgb[i+2]);
    gray.rgb.fill(intensity,i,i+3);
  }
  const fromGray = observe(memory,origin,null,{frame:gray,input:'gray'});
  const converted = observe(createMarkerMemory(),origin,null,{frame:rgb,input:'gray'});
  assert.deepEqual(fromGray.target,converted.target);
  assert.ok(fromGray.target);
  assert.equal(observe(createMarkerMemory(),origin,null,{frame:gray}).target,null,'gray pixels contain no magenta chroma');
  const p={...origin,heading:Math.PI/2};
  const lowRes=markerFrame('doorway',p,{x:0,y:.86},45,24,undefined,true);
  assert.ok(observe(createMarkerMemory(),p,null,{frame:lowRes,input:'gray'}).target);
  const rand = randomStream(440);
  for (const layout of ['open','doorway','offset']) for (let i=0;i<50;i++) {
    let pose;
    do pose={x:5*rand()-2.5,y:5*rand()-2.5,heading:rand()*Math.PI*2}; while (!targetIsFree(layout,pose));
    const empty=markerFrame(layout,pose,null,135,72,undefined,true);
    const obs=observe(createMarkerMemory(),pose,null,{frame:empty,input:'gray',scan:rayScan(layout,pose)});
    assert.equal(obs.knowledge,'never-seen');
  }
});
