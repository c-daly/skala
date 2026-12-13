import assert from 'node:assert/strict';
import {SearchCoverage} from '../gym/search-coverage.mjs';
import {renderScene} from '../gym/visible-scene.mjs';
import {cameraOffset, markerFrame} from '../gym/visible-app.mjs';
import {RAY_ANGLES, rayScan} from '../gym/scenarios.mjs';

const pose = {x:0,y:0,heading:0}, frame = renderScene([],45,24);
const scan = RAY_ANGLES.map(() => 3);
const observation = {frame,scan,pose,localized:true};
const map = new SearchCoverage();
const first = map.observe(observation);
assert.ok(first.available && first.newCells > 25 && first.newCells === first.totalCells);
assert.ok(first.views.left > .2 && first.views.right > .2);
assert.equal(first.actionNovelty.length,8);
assert.equal(map.observe(observation).newCells,0);
const afterTurn = map.observe({...observation,pose:{...pose,heading:Math.PI/9}});
assert.ok(afterTurn.newCells > 10 && afterTurn.views.right < .13 && afterTurn.views.left > .2);
for (let step=2; step<=18; step++) {
  map.observe({...observation,pose:{...pose,heading:step*Math.PI/9}});
}
const drift = map.observe({...observation,pose:{x:.035,y:-.025,heading:.018}});
assert.ok(drift.views.left < .12 && drift.views.right < .12, 'nearby repeated sweep');
assert.ok(drift.newCells < first.visibleCells * .10);
assert.ok(map.observe({...observation,pose:{x:.9,y:0,heading:0}}).newCells > 20, 'new vantage');
assert.equal(new SearchCoverage().observe(observation).newCells, first.newCells);

const wallX = .82;
const sensor = {x:-.12,y:.06,yaw:Math.PI/2};
function wallScan(offset) {
  return RAY_ANGLES.map(angle => {
    const c = Math.cos(angle + offset.yaw);
    return c > 0 ? Math.min(4,(wallX-offset.x)/c) : 4;
  });
}
const walled = new SearchCoverage();
const wall = walled.observe({...observation,sensorOffset:sensor,scan:wallScan(sensor)});
assert.ok(wall.available && wall.visibleCells < first.visibleCells / 3);
assert.ok(wall.frontClearance > .75 && wall.frontClearance < .83);
for (const p of walled.cells()) {
  assert.ok(p.x < wallX, 'space behind the wall stays unsearched');
  assert.ok(p.x > frame.origin[0]);
  assert.ok(Math.abs(p.y) < (p.x-frame.origin[0])*Math.tan(33*Math.PI/180));
}
const doorway = new SearchCoverage();
const atPartition = doorway.observe({localized:true,pose,scan:rayScan('doorway',pose),
  frame:markerFrame('doorway',pose,{x:1.3,y:0},45,24,undefined,true)});
assert.ok(atPartition.available && atPartition.views.left > atPartition.views.forward);
assert.ok([...doorway.cells()].every(p => p.x < .42));
const atOpening = {x:0,y:1.3,heading:0};
const openView = doorway.observe({localized:true,pose:atOpening,scan:rayScan('doorway',atOpening),
  frame:markerFrame('doorway',atOpening,{x:1.3,y:0},45,24,undefined,true)});
assert.ok(openView.newCells > atPartition.visibleCells);
assert.ok([...doorway.cells()].some(p => p.x > .58 && p.y > .7 && p.y < 1.9));

const half = RAY_ANGLES.map((_,i) => i<=3 ? 2.8 : null);
const partial = new SearchCoverage();
const halfView = partial.observe({...observation,scan:half,sensorOffset:cameraOffset});
assert.ok(halfView.available && halfView.visibleCells < first.visibleCells * .6);
assert.ok([...partial.cells()].every(p => p.y > 0), 'missing beams clear no cells');
assert.equal(halfView.views.right,null, 'unknown side is never certified as already seen');
const seven = RAY_ANGLES.map((_,i) => i<=3 || i>=33 ? 2.8 : null);
const camera = new SearchCoverage();
const cameraReading = {...observation,scan:seven,sensorOffset:cameraOffset};
assert.equal(camera.observe(cameraReading).views.left,null);
for (let i=1; i<18; i++) camera.observe({...cameraReading,pose:{...pose,heading:i*Math.PI/9}});
const swept = camera.observe(cameraReading);
assert.equal(swept.newCells,0);
assert.ok(swept.views.left !== null && swept.views.left < .12 && swept.views.right !== null && swept.views.right < .12);

const small = new SearchCoverage(), lowRes = renderScene([],15,9);
small.observe({...observation,frame:lowRes});
assert.ok([...small.cells()].length > 0);
assert.ok([...small.cells()].every(p => p.x-lowRes.origin[0] <= lowRes.fy*.22/3), 'detector resolution limits negative sightings');
for (const bad of [{localized:false},{pose:{x:NaN,y:0,heading:0}},{scan:[]},
  {frame:{...frame,rgb:undefined}},{frame:{...frame,rgb:new Uint8Array(frame.rgb.length)}},
  {cameraAvailable:false},{scan:scan.map(() => Infinity)}]) {
  const before = [...map.cells()].length;
  const state = map.observe({...observation,...bad});
  assert.equal(state.available,false);
  assert.ok(state.actionNovelty.every(value => value === null));
  assert.equal(state.newCells,0);
  assert.equal([...map.cells()].length,before);
}
console.log('Search coverage passed for calibrated field of view, occlusion, partial scans, repeat sweeps, motion and reset.');
