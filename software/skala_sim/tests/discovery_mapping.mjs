import assert from 'node:assert/strict';
import {ACTIONS, CONFIG, integrateTracks, moveOnFloor} from '../gym/engine.mjs';
import {MeasuredSurfaceMap, INNER_EDGE, SCENARIOS, applyOdometry, rayScan} from '../gym/scenarios.mjs';
import {cameraOffset,cameraRanges,markerFrame} from '../gym/visible-app.mjs';

function distanceToWall(point, layout) {
  let nearest = Math.min(Math.abs(Math.abs(point.x)-INNER_EDGE), Math.abs(Math.abs(point.y)-INNER_EDGE));
  for (const wall of SCENARIOS[layout].walls) {
    const x = Math.abs(point.x-wall.x)-wall.w/2, y = Math.abs(point.y-wall.y)-wall.h/2;
    nearest = Math.min(nearest, Math.abs(Math.min(Math.max(x,y),0) + Math.hypot(Math.max(x,0),Math.max(y,0))));
  }
  return nearest;
}
for (const layout of ['doorway','offset','generated']) {
  const map = new MeasuredSurfaceMap();
  let truth = {...SCENARIOS[layout].start}, odom = {...truth}, estimate;
  const repeat = (n,action) => Array(n).fill(action);
  const actions = [...repeat(70,0), ...repeat(18,2), ...repeat(15,1), ...repeat(18,3)];
  let accepted = 0;
  for (const action of [null,...actions]) {
    if (action !== null) {
      truth = moveOnFloor(layout,truth,action);
      const {left,right} = ACTIONS[action];
      odom = integrateTracks(odom,left*1.04,right*.96,CONFIG.stepSeconds);
    }
    estimate = map.observe(rayScan(layout,truth).map(r => Math.round(r*100)/100),odom);
    if (estimate.localized) accepted++;
  }
  const errors = [...map.occupied.values()].map(p=>distanceToWall(p,layout)).sort((a,b)=>a-b);
  const p95 = errors[Math.floor(errors.length*.95)];
  const poseError = Math.hypot(estimate.pose.x-truth.x,estimate.pose.y-truth.y);
  const uncorrectedError = Math.hypot(odom.x-truth.x,odom.y-truth.y);
  console.log(JSON.stringify({layout,observations:actions.length+1,accepted,cells:errors.length,p95,poseError,uncorrectedError}));
  assert.ok(p95 < .08 && poseError < .15 && accepted >= .95*(actions.length+1));
  if (layout === 'doorway') {
    const opening = [...map.occupied.values()].filter(p=>Math.abs(p.x-.5)<.13 && p.y>.82 && p.y<1.78);
    assert.deepEqual(opening,[]);
  }
}
// At the far side of a doorway a beam passes through a previously occupied cell.
const map = new MeasuredSurfaceMap(), pose = {x:0,y:0,heading:0};
const facingWall = {...pose, x:.3};
const frame = markerFrame('generated',facingWall,null,640,368,undefined,true);
const edges = cameraRanges(frame);
const ray = rayScan('generated',facingWall,cameraOffset)[0];
assert.ok(Math.abs(edges[0]-ray) < .025 && edges.filter(Number.isFinite).length <= 7);
assert.equal(cameraRanges({...frame,rgb:new Uint8Array(frame.rgb.length)}).filter(Number.isFinite).length,0);
const single = distance => [distance,...Array(35).fill(null)];
map.markReturns(pose, single(1));
map.markReturns(pose, single(2));
assert.equal(map.occupied.size,1);
assert.equal([...map.occupied.values()][0].x,2);

if (process.argv.includes('--gazebo')) {
  // The generated layout and reset pose are used only by the environment and scorer.
  async function post(path, body) {
    const response = await fetch('http://localhost:18774/api/gym/'+path, {method:'POST',
      headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
    const result = await response.json();
    assert.ok(response.ok, result.error);
    return result;
  }
  const {session} = await post('start',{});
  try {
    const start = await post('configure',{session,reset:true,layout:{seed:0,walls:SCENARIOS.generated.walls}});
    const native = new MeasuredSurfaceMap();
    let state = start, accepted = 0;
    const commands = [...Array(20).fill(0), ...Array(8).fill(2), ...Array(4).fill(1)];
    for (const command of [null,...commands]) {
      if (command !== null) {
        const {left,right} = ACTIONS[command];
        state = await post('action',{session,sequence:state.last_sequence+1,left,right,duration:CONFIG.stepSeconds});
      }
      const odom = applyOdometry(pose,start.encoder_pose,state.encoder_pose);
      const observation = native.observe(state.discovery_scan,odom,state.sensor_origin);
      if (observation.localized) accepted++;
    }
    const errors = [...native.occupied.values()].map(hit=>distanceToWall(hit,'generated')).sort((a,b)=>a-b);
    const p95 = errors[Math.floor(.95*errors.length)];
    console.log(JSON.stringify({backend:'gazebo',observations:commands.length+1,accepted,cells:errors.length,p95}));
    assert.ok(accepted >= (commands.length+1)*.9 && p95 < .10);
  } finally { await post('stop',{session}); }
}
