import assert from 'node:assert/strict';
import {randomStream} from '../gym/camera-policy.mjs';
import {BODY_RADIUS, SCENARIOS, sweptIsFree, targetIsFree, wallRay} from '../gym/scenarios.mjs';
import {detectGoal, markerFrame, nextPlacement} from '../gym/visible-app.mjs';

const random = randomStream(45367), samples = 256;
for (const layout of Object.keys(SCENARIOS)) {
  const start = SCENARIOS[layout].start;
  let beyondOldRange = 0;
  for (let i = 0; i < samples; i++) {
    const goal = nextPlacement(layout, start, random);
    assert.ok(targetIsFree(layout, goal));
    const range = Math.hypot(goal.x - start.x, goal.y - start.y);
    assert.ok(range >= .8);
    if (range > 2.2) beyondOldRange++;
  }
  assert.ok(beyondOldRange > 0, layout);
  for (const constant of [0, .5, .999]) {
    const goal = nextPlacement(layout, start, () => constant);
    assert.ok(targetIsFree(layout, goal));
    assert.ok(Math.hypot(goal.x - start.x, goal.y - start.y) >= .8);
  }
}

const {walls} = SCENARIOS.doorway;
const wallX = walls[0].x, clearance = walls[0].w / 2 + BODY_RADIUS;
const gapY = (walls[0].y + walls[0].h / 2 + walls[1].y - walls[1].h / 2) / 2;
for (const [startX, farX] of [[0, 1.5], [1.5, 0]]) {
  const start = {x:startX, y:0, heading:0};
  const nearDoor = {x:startX, y:gapY}, farDoor = {x:farX, y:gapY};
  let near = 0, across = 0, hidden = 0, verifiedCamera = false;
  for (let i = 0; i < samples; i++) {
    const goal = nextPlacement('doorway', start, random);
    if (Math.sign(goal.x - wallX) === Math.sign(startX - wallX)) near++;
    else if (Math.abs(goal.x - wallX) > clearance) {
      across++;
      // Verify a body-clear path through the physical opening for every far-side sample.
      assert.ok(sweptIsFree('doorway', start, nearDoor));
      assert.ok(sweptIsFree('doorway', nearDoor, farDoor));
      assert.ok(sweptIsFree('doorway', farDoor, goal));
      const dx = goal.x - start.x, dy = goal.y - start.y, range = Math.hypot(dx,dy);
      if (wallRay(walls, start.x, start.y, dx/range, dy/range) >= range) continue;
      hidden++;
      if (!verifiedCamera && Math.hypot(goal.x - farDoor.x, goal.y - farDoor.y) > .8) {
        const facing = {...start, heading:Math.atan2(dy, dx)};
        const afterDoor = {...farDoor, heading:Math.atan2(goal.y - farDoor.y, goal.x - farDoor.x)};
        assert.deepEqual(markerFrame('doorway', facing, goal), markerFrame('doorway', facing, null));
        assert.ok(detectGoal(markerFrame('doorway', afterDoor, goal), afterDoor));
        verifiedCamera = true;
      }
    }
  }
  assert.ok(near > 0 && across > 0 && hidden > 0 && verifiedCamera);
  console.log(JSON.stringify({startX, samples, near, across, hidden}));
}
