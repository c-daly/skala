// Check the search map against settled sensors in a disposable native doorway world.
import assert from 'node:assert/strict';
import {ACTIONS, CONFIG} from '../gym/engine.mjs';
import {createMarkerMemory, observeMarkerMemory} from '../gym/marker-memory.mjs';
import {MarkerOdometry} from '../gym/marker-odometry.mjs';

const url = new URL(process.argv[2]);
assert.ok(['localhost','127.0.0.1'].includes(url.hostname) && url.port === '18781');
async function api(name, body) {
  const response = await fetch(new URL('/api/gym/' + name,url), body && {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  });
  const result = await response.json();
  assert.ok(response.ok, result.error);
  return result;
}
const status = await api('state');
assert.ok(status.ready && !status.running && status.scenario === 'doorway' && status.marker_camera);
const {session} = await api('start',{});
try {
  let state = await api('configure',{session,reset:true});
  await api('place',{session,x:1.6,y:0});
  let sequence = state.last_sequence;
  const options = {recentActions:false,searchCoverage:true};
  const memory = createMarkerMemory(options), odometry = new MarkerOdometry();
  const history = [];
  let firstCells;
  // Scan left from the central partition. The fixed panel remains hidden across the wall.
  for (let step=0; step<=7; step++) {
    if (step) state = await api('action',{session,sequence:++sequence,...ACTIONS[2],duration:CONFIG.stepSeconds});
    const frame = await api('camera',{session});
    frame.rgb = Buffer.from(frame.rgb,'base64');
    const scan = state.discovery_scan, sensorOffset = state.sensor_origin;
    const {pose,localized} = odometry.observe(state.encoder_pose,scan,sensorOffset);
    const inputs = {frame,scan,sensorOffset,pose,localized};
    const {search,knowledge,target} = observeMarkerMemory(memory,inputs);
    assert.equal(knowledge,'never-seen');
    assert.equal(target,null);
    const repeated = observeMarkerMemory(memory,inputs).search;
    assert.equal(repeated.newCells,0);
    assert.equal(repeated.totalCells,search.totalCells);
    if (!step) {
      firstCells = [...memory.coverage.cells()];
      assert.ok(firstCells.every(p => p.x < .5),'A head-on view may not mark floor behind the partition.');
    }
    history.push({step,localized,available:search.available,searched:search.totalCells,newCells:search.newCells,
      repeatedFrameNewCells:repeated.newCells});
  }
  const supported = history.filter(row => row.available && row.newCells > 0);
  assert.ok(supported.length >= 2,'Turning should reveal independently supported new space.');
  assert.ok(history.at(-1).searched > firstCells.length);
  assert.ok([...memory.coverage.cells()].every(p=>!(p.x>.56 && Math.abs(p.y)<.45)),
    'The region directly behind the central partition must remain unsearched.');
  const fresh = createMarkerMemory(options);
  assert.equal([...fresh.coverage.cells()].length,0);
  console.log(JSON.stringify({world:'Gazebo doorway',placement:{x:1.6,y:0},firstCells:firstCells.length,
    finalSearchedCells:history.at(-1).searched,freshTrialCells:[...fresh.coverage.cells()].length,history},null,2));
} finally {
  await api('stop',{session});
}
