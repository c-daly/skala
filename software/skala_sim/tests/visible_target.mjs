import assert from 'node:assert/strict';
import markers from '../gym/markers.json' with {type: 'json'};
import {detectGoal, markerFrame, nextPlacement} from '../gym/visible-app.mjs';
import {locateMarker} from '../gym/locate.mjs';
import {makeScene, renderScene, scoreLocation} from '../gym/visible-scene.mjs';

let seed = 145933;
function random() {
  seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
  return seed / 2 ** 32;
}

const colors = Object.keys(markers.colors);
let maxError = 0;
for (let i = 0; i < 100; i++) {
  const scene = makeScene(random), frame = renderScene(scene);
  for (const color of colors) {
    const estimate = locateMarker(frame, color);
    assert.ok(estimate);
    const grade = scoreLocation(scene, color, estimate);
    assert.ok(grade.located, JSON.stringify({scene, color, estimate, grade}));
    maxError = Math.max(maxError, grade.error);
  }
}
const panel = {color: 'magenta', forward: 1.5, left: 0};
for (const scene of [
  [], [{...panel, color: 'cyan'}], [{...panel, left: 4}], [{...panel, left: .9}],
  [panel, {...panel, left: .4}], [panel, {...panel, color: 'cyan', forward: 1}],
]) assert.equal(locateMarker(renderScene(scene), 'magenta'), null);
assert.equal(scoreLocation([panel], 'magenta', {forward: 1.5, left: 0.3}).located, false);
console.log(JSON.stringify({seed: 145933, targets: 300, maxErrorM: maxError, negativeFrames: 6}));


const pose = {x:0, y:0, heading:Math.PI / 2};
const goal = {x:-0.18, y:1.3};
const detected = detectGoal(markerFrame('open', pose, goal), pose);
assert.ok(detected && Math.hypot(detected.target.x - goal.x, detected.target.y - goal.y) < .04);
assert.equal(detectGoal(markerFrame('open', {...pose, heading:-Math.PI / 2}, goal), pose), null);
const facingWall = {x:0, y:0, heading:0};
const hiddenLeft = markerFrame('open', facingWall, {x:-1, y:1});
const hiddenRight = markerFrame('open', facingWall, {x:-1, y:-1});
assert.deepEqual(hiddenLeft, hiddenRight);
assert.equal(detectGoal(hiddenLeft, facingWall), null);
assert.equal(detectGoal(markerFrame('doorway', facingWall, {x:1.5,y:0}), facingWall), null);
for (const layout of ['open', 'doorway', 'offset']) {
  for (let i = 0; i < 30; i++) {
    const next = nextPlacement(layout, facingWall, random);
    const aimed = {...facingWall, heading:Math.atan2(next.y, next.x)};
    assert.ok(Math.hypot(next.x, next.y) >= .79);
    assert.ok(detectGoal(markerFrame(layout, aimed, next), aimed));
  }
}
console.log('Verified off-axis, behind-camera, wall-occluded, and 90 visible respawn placements.');
