// Run with: node software/skala_sim/tests/waypoint_scenarios.mjs
import assert from 'node:assert/strict';
import {CONFIG, createAgent, createEpisode, describeBin, observeStep, restoreAgent, stepEpisode,
  preferredWaypointAction, trainAgent, waypointState} from '../gym/engine.mjs';
import {SCENARIOS, applyOdometry, correctPoseFromScan, rayScan, sweptIsFree,
  targetIsFree} from '../gym/scenarios.mjs';

const origin = {x: 0, y: 0, heading: 0};
const target = {x: 1.6, y: 0};
const dist = (p, q) => Math.hypot(p.x - q.x, p.y - q.y);
const doorwayScan = rayScan('doorway', origin);
assert.ok(Math.abs(doorwayScan[0] - .42) < 1e-12);
assert.deepEqual(waypointState(origin, target, doorwayScan).blocked, ['front']);
const state = waypointState(origin, target, doorwayScan);
assert.ok(state.bin >= 120);
assert.deepEqual(describeBin(state.bin).blocked, state.blocked);
assert.ok(!targetIsFree('doorway', {x: .5, y: 0}));
assert.ok(targetIsFree('doorway', {x: .5, y: 1.2}));
assert.ok(!sweptIsFree('doorway', origin, target));
assert.throws(() => createEpisode({scenario: 'doorway', target: {x: .5, y: 0}}), /clear floor/);
assert.throws(() => correctPoseFromScan('doorway', origin, Array(36).fill(null)), /lidar/);

// No truth argument enters localization. Use a deliberately wrong prior and a sensor
// displaced from the robot center, then assess the estimate against the known pose.
const offset = {x: .09, y: -.015, yaw: .10};
const prior = {x: .06, y: -.04, heading: .04, yaw: .04};
const measured = rayScan('doorway', origin, offset);
measured[8] = null;
const correction = correctPoseFromScan('doorway', prior, measured, offset);
assert.deepEqual(Object.keys(correction.pose).sort(), ['heading','x','y']);
assert.ok(dist(correction.pose, origin) < .012);
assert.ok(Math.abs(correction.pose.heading) < .01);
const advanced = applyOdometry({x: 1, y: 2, heading: Math.PI/2}, origin, {x: .3, y: 0, heading: 0});
assert.ok(dist(advanced, {x: 1, y: 2.3}) < 1e-10);

const emptyAgent = createAgent();
const impact = createEpisode({scenario: 'doorway', start: origin, target});
let contact = false;
for (let i = 0; i < 8; i++) {
  stepEpisode(impact, emptyAgent, {action: 0, train: true});
  contact ||= impact.last.contact;
  assert.ok(targetIsFree('doorway', impact.truePose));
}
assert.ok(contact && impact.truePose.x < .28);
assert.ok(impact.odometry.x - impact.truePose.x > .35);
assert.deepEqual(restoreAgent(JSON.stringify(emptyAgent)), emptyAgent);

// An external sensor episode consumes only its measured estimate and independently
// supplied next scan. No fabricated scans may stand in for a missing observation.
const external = createEpisode({scenario: 'doorway', start: origin, target, scan: doorwayScan});
assert.equal(external.truePose, null);
assert.throws(() => observeStep(external, emptyAgent, 0, origin), /lidar/);
observeStep(external, emptyAgent, 0, origin, {scan: doorwayScan});
assert.equal(external.last.progress, 0);
assert.equal(external.last.reward, -CONFIG.stepSeconds * CONFIG.timeCostPerSecond);

const agent = createAgent();
trainAgent(agent, {episodes: 20});
const frozen = JSON.stringify(agent);
const panels = [];
for (const scenario of ['doorway', 'offset']) {
  assert.ok(SCENARIOS[scenario].walls.length > 0);
  const run = (options, guideOnly = false) => {
    const e = createEpisode({scenario, ...options});
    let contacts = 0;
    while (e.status === 'running') {
      const action = guideOnly ? preferredWaypointAction(e, agent) : undefined;
      stepEpisode(e, agent, {action});
      assert.ok(targetIsFree(scenario, e.truePose));
      if (e.last.contact) contacts++;
    }
    return {arrived: e.status === 'reached', actualDistance: dist(e.truePose, e.target),
      estimatedDistance: e.distance, steps: e.steps, contacts,
      localizationError: dist(e.truePose,e.pose), rawOdometryError: dist(e.truePose,e.odometry)};
  };
  const unassistedCrossing = run({start: origin, target});
  // Isolate the guide's route from exploratory commands for the no-contact check.
  const crossing = run({start: origin, target, guided:true}, true);
  assert.ok(crossing.arrived && crossing.actualDistance < CONFIG.arrivalRadius);
  assert.equal(crossing.contacts, 0);
  const trials = Array.from({length:16}, (_, i) => run({seed:201+i, guided:true}));
  const average = key => trials.reduce((sum,t) => sum + t[key], 0) / trials.length;
  assert.ok(average('localizationError') < average('rawOdometryError'));
  panels.push({scenario, unassistedCrossing, guidedCrossing:crossing, guidedHeldOut: {firstSeed:201, trials:trials.length,
    reportedArrivals:trials.filter(t=>t.arrived).length,
    actualArrivals:trials.filter(t=>t.actualDistance <= CONFIG.arrivalRadius).length,
    contactAttempts:trials.reduce((s,t)=>s+t.contacts,0),
    meanTerminalPositionErrorM:average('localizationError'), meanTerminalOdometryErrorM:average('rawOdometryError')}});
}
assert.equal(JSON.stringify(agent), frozen);
console.log(JSON.stringify({environment:'Planar simulation; known initial pose and layout; lidar-matched odometry',
  motionTraining:'20 open-floor episodes, frozen; scope records whether programmed scan-derived routing was enabled', panels}, null, 2));
