// Run against a disposable doorway worker. Each observation comes from its settled camera and lidar.
import assert from 'node:assert/strict';
import {ACTIONS, CONFIG} from '../gym/engine.mjs';
import {cameraDecision, newCameraPolicy, visualFeatures} from '../gym/camera-policy.mjs';
import {createMarkerMemory, observeMarkerMemory} from '../gym/marker-memory.mjs';
import {MarkerOdometry} from '../gym/marker-odometry.mjs';

const url = new URL(process.argv[2]);
assert.ok(['localhost','127.0.0.1'].includes(url.hostname) && url.port === '18781',
  'Use a disposable doorway worker on port 18781.');
async function api(name, body) {
  const response = await fetch(new URL('/api/gym/' + name, url), body && {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  });
  const result = await response.json();
  assert.ok(response.ok, result.error);
  return result;
}
const status = await api('state');
assert.ok(status.ready && !status.running && status.scenario === 'doorway' && status.marker_camera);
const {session} = await api('start', {});
try {
  let state = await api('configure', {session, reset:true});
  let seq = state.last_sequence;
  let memory, odometry, features, observation;
  const rows = [];
  function resetMemory() {
    memory = createMarkerMemory();
    odometry = new MarkerOdometry();
  }
  async function observe(action) {
    const frame = await api('camera', {session});
    frame.rgb = Buffer.from(frame.rgb, 'base64');
    const scan = state.discovery_scan;
    const {pose,localized} = odometry.observe(state.encoder_pose, scan, state.sensor_origin);
    features = visualFeatures(frame);
    observation = observeMarkerMemory(memory, {frame,input:'rgb',pose,localized,scan,features,action});
    rows.push({sequence:seq, action, localized, pose, knowledge:observation.knowledge,
      estimate:observation.target, bearing:observation.bearing, distance:observation.distance});
  }
  async function pulse(action) {
    state = await api('action', {session,sequence:++seq,...ACTIONS[action],duration:CONFIG.stepSeconds});
    await observe(action);
  }
  resetMemory();
  await api('place', {session,x:1.6,y:0});
  await observe();
  assert.equal(observation.knowledge,'never-seen','A target behind the wall must remain unknown.');
  assert.equal(observation.target,null);

  // Place a panel left of the robot. The calibration can be scored against this fixture coordinate.
  const placement = {x:0, y:1.3};
  await api('place', {session,...placement});
  resetMemory();
  await observe();
  assert.equal(observation.knowledge,'never-seen');
  for (let i=0; i<12 && !observation.target; i++) await pulse(2);
  assert.equal(observation.knowledge,'in-view');
  assert.ok(observation.target, 'At least one complete panel should supply a calibrated range.');
  const sighted = {...observation.target};
  const error = Math.hypot(sighted.x-placement.x,sighted.y-placement.y);
  assert.ok(error < .15, 'Camera landmark must agree with independently scored placement.');
  for (let i=0; i<8 && observation.knowledge === 'in-view'; i++) await pulse(2);
  assert.equal(observation.knowledge,'last-seen','A continued turn must move the panel out of view.');
  const lastSeen = {...observation.target};
  // Use a frozen comparison policy that always prefers to continue its left turn.
  const weights = newCameraPolicy().policy.fill(0);
  weights[6 + 2*7] = 1;
  const schedule = {startEpsilon:0}, choices = [];
  let previous;
  for (let i=0; i<8 && observation.knowledge !== 'in-view'; i++) {
    assert.deepEqual(observation.target,lastSeen);
    const baseline = cameraDecision(weights,features,previous,seq,()=>1,0,schedule);
    assert.equal(baseline.action,2);
    previous = cameraDecision(weights,features,previous,seq,()=>1,0,schedule,undefined,memory);
    choices.push({baseline:baseline.action,withMemory:previous.action});
    await pulse(previous.action);
  }
  assert.ok(choices.some(choice=>choice.withMemory !== choice.baseline));
  assert.equal(observation.knowledge,'in-view','Recall should bring the panel back into the native camera image.');
  console.log(JSON.stringify({world:'Gazebo doorway',input:'RGB and scan-registered track odometry',
    placement,firstEstimate:sighted,initialErrorM:error,lastSeen,choices,observations:rows},null,2));
} finally {
  await api('stop',{session});
}
