// Exercise a dedicated doorway test world with a frozen, kinematics-trained controller.
// Run with: node software/skala_sim/tests/waypoint_gazebo_route.mjs http://localhost:18770
import assert from 'node:assert/strict';
import {ACTIONS, CONFIG, createAgent, createEpisode, observeStep, selectAction, trainAgent} from '../gym/engine.mjs';
import {applyOdometry, correctPoseFromScan, SCENARIOS} from '../gym/scenarios.mjs';

const url = new URL(process.argv[2]);
assert.ok(['localhost', '127.0.0.1'].includes(url.hostname) && url.port === '18770',
  'Use the isolated test instance on port 18770.');
async function api(name, body) {
  const options = body && {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)};
  const response = await fetch(new URL('/api/gym/' + name, url), options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}
const agent = createAgent();
trainAgent(agent, {episodes:100});
const state = await api('state');
assert.ok(state.ready && !state.running && state.mode === 'stopped' && state.scenario === 'doorway');
const initial = await api('start', {});
const {session, sensor_origin: offset, scenario} = initial;
try {
  const wallX = SCENARIOS.doorway.walls[0].x;
  let scanTime = initial.scan_time;
  assert.ok(Number.isFinite(scanTime), 'Initial scan needs its matched odometry timestamp');
  let odom = initial.pose;
  let fit = correctPoseFromScan(scenario, odom, initial.scan, offset);
  assert.ok(fit.localized, 'The initial scan must establish a map pose');
  const start = fit.pose;
  const target = {x:start.x < wallX ? 1.6 : -1, y:0};
  const e = createEpisode({scenario, start, target, scan:initial.scan, sensorOffset:offset, localization:fit, guided:true});
  let crossingY = null;
  let activeSeconds = 0;
  while (e.status === 'running') {
    const action = selectAction(e, agent);
    const observed = await api('action', {session, sequence:e.steps + 1, ...ACTIONS[action], duration:CONFIG.stepSeconds});
    assert.ok(Number.isFinite(observed.elapsed) && observed.elapsed > 0, 'Expected measured Gazebo action time');
    activeSeconds += observed.elapsed;
    assert.ok(Number.isFinite(observed.scan_time) && observed.scan_time >= scanTime, 'Scan time moved backwards');
    scanTime = observed.scan_time;
    const previous = e.pose;
    fit = correctPoseFromScan(scenario, applyOdometry(previous, odom, observed.pose), observed.scan, offset, previous);
    assert.ok(fit.localized, 'The post-action scan must establish a map pose before scoring this action');
    odom = observed.pose;
    observeStep(e, agent, action, fit.pose, {scan:observed.scan, localization:fit, elapsedSeconds:observed.elapsed});
    if ((e.pose.x - wallX) * (previous.x - wallX) <= 0) crossingY = (previous.y + e.pose.y) / 2;
  }
  const progressM = e.initialDistance - e.distance;
  const timeCostM = e.transitions.reduce((sum, move) => sum + move.timeCost, 0);
  assert.ok(Math.abs(e.elapsedSeconds - activeSeconds) < 1e-8);
  assert.ok(Math.abs(e.totalReward - (progressM - timeCostM)) < 1e-8);
  const summary = {scenario, training:'100 kinematic open-floor episodes, then frozen',
    navigation:'scan-based route guide with learned track effects', start, target,
    status:e.status, moves:e.steps, estimatedFinal:e.pose, estimatedDistanceM:e.distance,
    crossingEstimatedYM:crossingY, lastScanResidualM:fit.residual, lastRewardM:e.last?.reward,
    activeSeconds, progressM, timeCostM, returnM:e.totalReward};
  console.log(JSON.stringify(summary, null, 2));
  assert.equal(e.status, 'reached');
  assert.ok(crossingY > .70 && crossingY < 1.90);
} finally {
  await api('stop', {session});
}
