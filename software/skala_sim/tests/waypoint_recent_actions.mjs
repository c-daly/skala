// Run with: node software/skala_sim/tests/waypoint_recent_actions.mjs
import assert from 'node:assert/strict';
import {CONFIG, createAgent, createEpisode, stepEpisode, trainAgent} from '../gym/engine.mjs';

const trainingSeeds = [7251, 19383, 60493];
const firstSceneSeed = 81001, scenesPerLayout = 48;
const distance = (p, q) => Math.hypot(p.x - q.x, p.y - q.y);
const yawDistance = (p, q) => Math.abs(Math.atan2(Math.sin(p.heading-q.heading), Math.cos(p.heading-q.heading)));

function run(agent, options, recentActions) {
  const episode = createEpisode({...options, recentActions});
  const start = {...episode.pose}, target = {...episode.target};
  const moves = [];
  let repeatedStalls = 0, productiveRepeats = 0;
  while (episode.status === 'running') {
    // The policy only sees its usual observations. Physical pose scores both arms independently.
    const before = episode.truePose ?? episode.pose;
    stepEpisode(episode, agent);
    const after = episode.truePose ?? episode.pose;
    const {action, selection, reward, progress, timeCost} = episode.last;
    assert.ok(Math.abs(reward - (progress - timeCost)) < 1e-10);
    const stalled = distance(before, after) < .005 && yawDistance(before, after) < .02;
    if (stalled && moves.slice(-12).some(prior => prior.stalled && prior.action === action &&
          distance(before, prior.before) <= .02 && yawDistance(before, prior.before) <= Math.PI/90))
      repeatedStalls++;
    if (action === moves.at(-1)?.action && distance(before, target) - distance(after, target) >= .005)
      productiveRepeats++;
    moves.push({before, action, stalled, explored:selection.source === 'random'});
  }
  const finalDistance = distance(episode.truePose ?? episode.pose, target);
  return {start, target, moves, summary:{
    arrived:finalDistance <= CONFIG.arrivalRadius, reportedArrival:episode.status === 'reached',
    activeSeconds:episode.elapsedSeconds, finalDistance, repeatedStalls, productiveRepeats,
  }};
}

function pair(agent, options) {
  const before = run(agent, options, false), after = run(agent, options, true);
  assert.deepEqual(before.start, after.start);
  assert.deepEqual(before.target, after.target);
  for (let i = 0; i < Math.min(before.moves.length, after.moves.length); i++) {
    const a = before.moves[i], b = after.moves[i];
    assert.equal(a.explored, b.explored);
    if (a.explored) assert.equal(a.action, b.action);
  }
  return {baseline:before.summary, recentActions:after.summary};
}

function totals(runs) {
  const sum = key => runs.reduce((n, result) => n + result[key], 0);
  return {arrivals:sum('arrived'), reportedArrivals:sum('reportedArrival'),
    meanActiveSeconds:sum('activeSeconds') / runs.length, repeatedStalls:sum('repeatedStalls'),
    productiveRepeats:sum('productiveRepeats')};
}

function summarize(pairs) {
  const both = pairs.filter(({baseline:a, recentActions:b}) => a.arrived && b.arrived);
  const meanCommonArrivalTime = arm => both.length ?
    both.reduce((sum, p) => sum + p[arm].activeSeconds, 0) / both.length : null;
  return {pairs:pairs.length,
    baseline:totals(pairs.map(p => p.baseline)), recentActions:totals(pairs.map(p => p.recentActions)),
    arrivedOnlyWithBaseline:pairs.filter(({baseline:a, recentActions:b}) => a.arrived && !b.arrived).length,
    arrivedOnlyWithRecentActions:pairs.filter(({baseline:a, recentActions:b}) => !a.arrived && b.arrived).length,
    bothArrived:both.length, meanSecondsWhenBothArrived:{
      baseline:meanCommonArrivalTime('baseline'), recentActions:meanCommonArrivalTime('recentActions'),
    }};
}

const byLayout = {open:[], doorway:[], offset:[]};
const arrivalsBySeed = [];
let examples;
for (const seed of trainingSeeds) {
  const agent = createAgent(seed);
  trainAgent(agent, {episodes:20, recentActions:false});
  const checkpoint = JSON.stringify(agent), layouts = {};
  if (!examples) {
    const direct = {start:{x:0,y:0,heading:0}, target:{x:1.6,y:0}, startEpsilon:0};
    examples = {
      open:pair(agent,{...direct,scenario:'open'}),
      blocked:pair(agent,{...direct,scenario:'doorway'}),
      guided:pair(agent,{...direct,scenario:'doorway',guided:true}),
    };
    assert.deepEqual(examples.open.baseline, examples.open.recentActions);
    assert.ok(examples.open.baseline.arrived && examples.open.baseline.productiveRepeats > 0);
    assert.ok(examples.blocked.recentActions.repeatedStalls < examples.blocked.baseline.repeatedStalls);
    assert.ok(examples.guided.baseline.arrived && examples.guided.recentActions.arrived);
  }
  for (const [scenario, panel] of Object.entries(byLayout)) {
    const pairs = Array.from({length:scenesPerLayout}, (_, i) => pair(agent, {scenario,seed:firstSceneSeed+i}));
    panel.push(...pairs);
    layouts[scenario] = [totals(pairs.map(p=>p.baseline)).arrivals,totals(pairs.map(p=>p.recentActions)).arrivals];
  }
  arrivalsBySeed.push({seed, arrivalsBaselineThenRecent:layouts});
  assert.equal(JSON.stringify(agent), checkpoint);
}

console.log(JSON.stringify({
  environment:'Kinematic, known layout, same frozen agent in each pair. Obstacle worlds use lidar-matched track odometry.',
  training:{episodes:20, layout:'open', trainingSeeds, recentActions:false},
  panels:{firstSceneSeed, scenesPerLayout, programmedGuidance:false,
    exploration:'Normal schedule. Scene and random decisions match by step within a pair.',
    maxMoves:CONFIG.maxSteps, simulatedSecondsPerMove:CONFIG.stepSeconds},
  metrics:{
    arrivals:'Terminal physical position within the waypoint radius. Reported arrivals use the controller pose.',
    meanActiveSeconds:'All trials, including timeouts.',
    repeatedStalls:'A stalled action previously stalled within 12 moves at the same physical pose (2 cm, 2 degrees). Stall is <5 mm translation and <0.02 rad rotation.',
    productiveRepeats:'Consecutive identical actions closing physical distance to the waypoint by at least 5 mm on this move.',
  },
  noExplorationExamples:examples, arrivalsBySeed,
  results:Object.fromEntries(Object.entries(byLayout).map(([layout,pairs]) => [layout,summarize(pairs)])),
}, null, 2));
