import assert from 'node:assert/strict';
import test from 'node:test';
import {cameraDecision, newCameraPolicy, restoreCameraPolicy, trainingCandidate} from '../gym/camera-policy.mjs';
import {createMarkerMemory} from '../gym/marker-memory.mjs';

const features = new Float32Array(30);
function choose(model, memory, epsilon = 0) {
  return cameraDecision(model.policy, features, null, 0, () => 0, 0, {startEpsilon:epsilon}, [1,2,3,4], memory);
}

test('paired candidates have identical initial camera and lidar perturbations with an independent search weight', () => {
  for (const lidar of [false,true]) {
    const base = newCameraPolicy(42, 'rgb', lidar);
    const extended = newCameraPolicy(42, 'rgb', lidar, true);
    assert.deepEqual(extended.policy.slice(0,-1), base.policy);
    assert.equal(extended.policy.at(-1), 0);
    trainingCandidate(base, 'doorway');
    trainingCandidate(extended, 'doorway', {searchCoverage:true});
    for (const [i, candidate] of extended.candidates.entries()) {
      assert.deepEqual(candidate.weights.slice(0,-1), base.candidates[i].weights);
    }
    assert.ok(extended.candidates.some(c => c.weights.at(-1) > 0));
    assert.ok(extended.candidates.some(c => c.weights.at(-1) < 0));
    assert.deepEqual(restoreCameraPolicy(JSON.stringify(base)), base);
    assert.deepEqual(restoreCameraPolicy(JSON.stringify(extended)), extended);
    assert.throws(() => restoreCameraPolicy(JSON.stringify({...extended,searchCoverage:false})));
  }
});

test('only a searching policy with usable coverage weights predicted new views before the exploration draw', () => {
  for (const lidar of [false,true]) {
    const model = newCameraPolicy(7, 'gray', lidar, true);
    model.policy.fill(0);
    const memory = createMarkerMemory({recentActions:false,searchCoverage:true});
    memory.observation = {knowledge:'never-seen',localized:true,
      search:{available:true,actionNovelty:[0,0,.75,.25,null,0,0,0]}};
    assert.equal(choose(model,memory).action, 0);
    model.policy[model.policy.length-1] = 1;
    const learned = choose(model,memory);
    assert.deepEqual([learned.searchBasePreferred,learned.searchPreferred,learned.action], [0,2,2]);
    assert.equal(choose(model,memory,1).source, 'random');
    memory.observation.search.actionNovelty = [null,.5,.5,null,null,null,null,null];
    assert.equal(choose(model,memory).action, 0, 'Equally informative supported moves supply no evidence against an unknown one.');
    for (const knowledge of ['last-seen','in-view']) {
      memory.observation.knowledge = knowledge;
      assert.equal(choose(model,memory).action, 0);
    }
    memory.observation.knowledge = 'never-seen';
    memory.observation.search.available = false;
    assert.equal(choose(model,memory).action, 0);
    assert.equal(choose(model,null).action, 0);
  }
});
