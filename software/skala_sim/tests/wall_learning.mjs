import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {newCameraPolicy} from '../gym/camera-policy.mjs';
import {runCameraTrials} from '../gym/camera-training.mjs';

const example = JSON.parse(readFileSync(new URL('../gym/wall-policy.json', import.meta.url)));
const comparison = [];
for (const seed of [91317, 7031, 20903]) {
  for (const floor of [.05, .10, .15]) {
    const model = newCameraPolicy(seed, 'rgb');
    runCameraTrials(model, {episodes:1152, seed:500, learn:true, floor});
    const panel = {episodes:100, seed:418391, learn:false, policyOnly:true, floor};
    const wall = runCameraTrials(model, {...panel, wallStarts:true});
    const center = runCameraTrials(model, panel);
    comparison.push({seed, floor, wall:wall.reached, center:center.reached});
    if (seed === example.seed && floor === .1) assert.deepEqual(model, example);
  }
}
console.log(JSON.stringify(comparison));
