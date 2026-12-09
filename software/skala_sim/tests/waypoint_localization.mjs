// Run with: node software/skala_sim/tests/waypoint_localization.mjs
import assert from 'node:assert/strict';
import {createAgent, createEpisode, stepEpisode} from '../gym/engine.mjs';
import {correctPoseFromScan, rayScan} from '../gym/scenarios.mjs';

const distance = (p,q) => Math.hypot(p.x-q.x, p.y-q.y);
const angle = (p,q) => Math.abs(Math.atan2(Math.sin(p.heading-q.heading), Math.cos(p.heading-q.heading)));

// The stopped offset world supplied these measured ranges and raw track pose.
// Independently sampled simulator truth scores the recovered pose after the fit.
const scan = [
  .2242, .2624, .3243, .4348, .7180, 1.9755, 1.9782, 2.0392, 2.1736, 2.3978, 2.8059, 3.4683,
  4.6491, 5.9138, .9189, .9202, 5.9200, 3.7329, 2.7705, 5.5180, 4.7753, 4.3396, 4.0672, 3.9441,
  1.9040, .7076, .4347, .3227, .2585, .2237, .2033, .1905, .1847, .1850, .1907, .2033,
];
const odometry = {x:-2.285735, y:-2.794781, heading:-2.166497};
const mount = {x:.008, y:0, yaw:0};
const recovered = correctPoseFromScan('offset', odometry, scan, mount);
const truth = {x:.976458, y:-2.759336, heading:-.955630};
assert.ok(recovered.localized && distance(recovered.pose,truth) < .025 && angle(recovered.pose,truth) < .025);
const outside = {x:2.7, y:-4.64, heading:1.1};
const doorway = {x:-1.3, y:.3, heading:.9};
const reacquired = correctPoseFromScan('doorway', outside, rayScan('doorway',doorway));
assert.ok(reacquired.localized && distance(reacquired.pose,doorway) < .025 && angle(reacquired.pose,doorway) < .025);

// A symmetric square has four indistinguishable poses. An accepted prior resolves
// a single-step encoder jump; a lost robot with only these ranges must report ambiguity.
const square = {x:1, y:1.5, heading:.7};
const sameScan = rayScan('open',square);
const alias = {x:-square.y, y:square.x, heading:square.heading + Math.PI/2};
const ambiguous = correctPoseFromScan('open',outside,sameScan);
assert.ok(ambiguous.ambiguous && !ambiguous.localized && ambiguous.pose === null);
const exactUntrustedAlias = correctPoseFromScan('open',alias,sameScan);
assert.ok(exactUntrustedAlias.ambiguous && !exactUntrustedAlias.localized && exactUntrustedAlias.pose === null);
const continuous = correctPoseFromScan('open',alias,sameScan,undefined,square);
assert.ok(continuous.localized && distance(continuous.pose,square) < .025 && angle(continuous.pose,square) < .025);
const bad = correctPoseFromScan('doorway',outside,Array(36).fill(.8));
assert.ok(!bad.localized && !bad.ambiguous && bad.pose === null);

// The tracks continue to turn into a fixed wall for 120 pulses. Each measured
// scan must still register at the stopped body's pose throughout contact.
const episode = createEpisode({scenario:'doorway', start:{x:0,y:0,heading:0}, target:{x:1.6,y:0}});
const agent = createAgent();
let contacts = 0, maxError = 0, maxAngle = 0;
for (let i = 0; i < 120; i++) {
  stepEpisode(episode,agent,{action:0});
  if (episode.last.contact) contacts++;
  maxError = Math.max(maxError,distance(episode.pose,episode.truePose));
  maxAngle = Math.max(maxAngle,angle(episode.pose,episode.truePose));
}
assert.ok(contacts > 110 && maxError < .025 && maxAngle < .02);
console.log(JSON.stringify({liveReplay:{rawErrorM:distance(odometry,truth), recoveredErrorM:distance(recovered.pose,truth)},
  contact:{moves:episode.steps, contacts, maxErrorM:maxError, maxHeadingErrorRad:maxAngle},
  rejectedAmbiguousScan:ambiguous.ambiguous, rejectedBadScan:!bad.localized}, null, 2));
