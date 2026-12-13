import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import example from '../gym/wall-policy.json' with {type:'json'};
import {extendCameraPolicy, populationSize, trialsPerCandidate} from '../gym/camera-policy.mjs';
import {runCameraTrials} from '../gym/camera-training.mjs';
import {CONFIG} from '../gym/engine.mjs';
import {locateMarker} from '../gym/locate.mjs';
import {generateLayout, INNER_EDGE, SCENARIOS, wallRay} from '../gym/scenarios.mjs';

// This observer scores RGB images from both controllers, independently of the
// marker detector, estimated pose, searched-cell map, and policy decisions.
const spacing = .25;
const floorSamples = new Map();
function sampleFloor(layout) {
  if (floorSamples.has(layout)) return floorSamples.get(layout);
  const points = [];
  for (let x = -2.875; x < INNER_EDGE; x += spacing) {
    for (let y = -2.875; y < INNER_EDGE; y += spacing) {
      if (SCENARIOS[layout].walls.every(w => Math.abs(x-w.x)>w.w/2 || Math.abs(y-w.y)>w.h/2)) points.push({x,y});
    }
  }
  floorSamples.set(layout, points);
  return points;
}

function visiblePixel(frame) {
  for (let i = 0; i < frame.rgb.length; i+=3) {
    if (frame.rgb[i] === 224 && frame.rgb[i+1] === 24 && frame.rgb[i+2] === 224) return true;
  }
  return false;
}

function behindWall(layout, pose, target) {
  const dx = target.x-pose.x, dy = target.y-pose.y, d = Math.hypot(dx,dy);
  return wallRay(SCENARIOS[layout].walls,pose.x,pose.y,dx/d,dy/d) <= d;
}

// Count new, unobstructed floor sample centers within the calibrated image
// cone, using exact simulated pose and walls exclusively for measurement.
function observeFloor(layout, pose, frame, seen) {
  const c = Math.cos(pose.heading), s = Math.sin(pose.heading);
  const x = pose.x+c*frame.origin[0]-s*frame.origin[1], y = pose.y+s*frame.origin[0]+c*frame.origin[1];
  const halfWidth = frame.width/(2*frame.fx);
  const points = sampleFloor(layout);
  let added = 0;
  for (let i=0; i<points.length; i++) {
    if (seen[i]) continue;
    const dx = points[i].x-x, dy = points[i].y-y, forward = dx*c+dy*s;
    if (forward <= 0 || Math.abs(dy*c-dx*s) > forward*halfWidth) continue;
    const distance = Math.hypot(dx,dy);
    if (wallRay(SCENARIOS[layout].walls,x,y,dx/distance,dy/distance) > distance) {
      seen[i] = 1;
      added++;
    }
  }
  return added;
}

function measuredTrials(model, options) {
  const rows = [];
  let seen, lastPose;
  const totals = runCameraTrials(model, {...options,
    onFrame({episode, step, layout, pose, target, frame}) {
      const visible = visiblePixel(frame);
      if (!step) {
        const stratum = visible ? 'visible' : behindWall(layout,pose,target) ? 'occluded' : 'outOfView';
        rows.push({layout, start:{...pose}, target:{...target}, stratum, firstSight:null, confirmedSight:null, arrived:false, moves:0,
          searchMoves:0, pivots:0, redundantPivots:0, redundantRadians:0, initialArea:0, newArea:0});
        seen = new Uint8Array(sampleFloor(layout).length);
      }
      const row = rows[episode];
      // A clipped or distant marker can paint a pixel before enough of its
      // silhouette is visible for the mapped RGB detector to recognize it.
      if (row.confirmedSight === null && visible && locateMarker(frame,'magenta',{input:'rgb',mapped:true})) {
        row.confirmedSight = step;
      }
      if (row.firstSight === null) {
        const added = observeFloor(layout, pose, frame, seen);
        if (!step) row.initialArea = added*spacing**2;
        else {
          row.searchMoves++;
          row.newArea += added*spacing**2;
          const turn = pose.heading-lastPose.heading;
          const angle = Math.abs(Math.atan2(Math.sin(turn), Math.cos(turn)));
          if (angle > .16 && Math.hypot(pose.x-lastPose.x,pose.y-lastPose.y)<.08) {
            row.pivots++;
            if (added === 0) {
              row.redundantPivots++;
              row.redundantRadians += angle;
            }
          }
        }
        if (visible) row.firstSight = step;
      }
      lastPose = pose;
    },
    onMove({episode, arrived}) {
      rows[episode].moves++;
      rows[episode].arrived = arrived;
    },
  });
  assert.equal(rows.length, options.episodes);
  assert.equal(totals.reached, rows.filter(r => r.arrived).length);
  return {totals,rows};
}

function describe(rows, horizon) {
  const sum = f => rows.reduce((n,r) => n+f(r),0);
  const found = rows.filter(r=>r.firstSight !== null);
  const confirmed = rows.filter(r=>r.confirmedSight !== null);
  assert.ok(confirmed.every(r => r.firstSight !== null && r.confirmedSight >= r.firstSight));
  const searchMoves = sum(r=>r.searchMoves);
  return {trials:rows.length, sightings:found.length, detectorConfirmed:confirmed.length, arrivals:sum(r=>Number(r.arrived)),
    unseenArrivals:sum(r=>Number(r.firstSight === null && r.arrived)), moves:sum(r=>r.moves),
    meanCappedFirstSightSeconds:sum(r=>(r.firstSight ?? horizon)*CONFIG.stepSeconds)/rows.length,
    meanCappedDetectorSightSeconds:sum(r=>(r.confirmedSight ?? horizon)*CONFIG.stepSeconds)/rows.length,
    meanSecondsAmongFinders:found.length ? found.reduce((t,r)=>t+r.firstSight*CONFIG.stepSeconds,0)/found.length : null,
    searchMoves, turnsNearSamePlace:sum(r=>r.pivots), redundantTurns:sum(r=>r.redundantPivots),
    redundantTurnsPer100SearchMoves:searchMoves ? 100*sum(r=>r.redundantPivots)/searchMoves : null,
    redundantRotationDegrees:sum(r=>r.redundantRadians)*180/Math.PI,
    meanInitialVisibleSquareMetres:sum(r=>r.initialArea)/rows.length,
    newSquareMetresPerSearchMove:searchMoves ? sum(r=>r.newArea)/searchMoves : null};
}

// Copy every learned visual parameter from the shipped open-floor incumbent.
// The extra coefficient has its ordinary zero incumbent and fresh CEM spread.
function checkpoint(searchCoverage) {
  const m = searchCoverage ? extendCameraPolicy(example) : structuredClone(example);
  assert.equal(m.policy.length, example.policy.length + Number(searchCoverage));
  return m;
}

const controlled = {};
for (const searchCoverage of [false,true]) {
  const model = checkpoint(searchCoverage);
  model.policy.fill(0);
  model.policy[6+2*7] = 1; // A2, pivot left, on every image.
  if (searchCoverage) model.policy[model.policy.length-1] = 8;
  const limit = 75;
  const {rows} = measuredTrials(model, {episodes:1, seed:66, learn:false, layout:'doorway', searchCoverage,
    recentActions:false, layoutKnowledge:'known', policyOnly:true, maxSteps:limit});
  assert.equal(rows[0].stratum,'occluded');
  controlled[searchCoverage ? 'withNovelty' : 'pivotOnly'] = describe(rows,limit);
}
assert.ok(controlled.pivotOnly.redundantTurns > 40);
assert.ok(controlled.withNovelty.redundantTurns < controlled.pivotOnly.redundantTurns);
assert.ok(controlled.withNovelty.newSquareMetresPerSearchMove > controlled.pivotOnly.newSquareMetresPerSearchMove);

function generatedKey(seed) {
  const id = 'coverage-eval-' + seed;
  SCENARIOS[id] = generateLayout(seed);
  return id;
}

// Predetermine a balanced panel without running either measured controller.
// The class of a placement is a function only of its initial rendered image
// and wall line of sight. Each class retains the first qualifying scene seeds.
function heldOutPanel(model, layouts, perStratum) {
  const fixtures = [];
  for (const [index,layout] of layouts.entries()) {
    const counts = {outOfView:0,occluded:0,visible:0};
    for (let j=0; Math.min(...Object.values(counts))<perStratum; j++) {
      assert.ok(j < 5000);
      const seed = 431509 + index*982451 + j*5281;
      let stratum;
      runCameraTrials(model, {episodes:1,seed,learn:false,layout,maxSteps:1,onFrame:({step,pose,target,frame}) => {
        if (!step) stratum = visiblePixel(frame) ? 'visible' : behindWall(layout,pose,target) ? 'occluded' : 'outOfView';
      }});
      if (counts[stratum] < perStratum) {
        counts[stratum]++;
        fixtures.push({layout,seed,stratum});
      }
    }
  }
  return fixtures;
}

function experiment(trainSeed) {
  const sourceHashes = Object.fromEntries(['search-coverage.mjs','camera-policy.mjs','camera-training.mjs','marker-memory.mjs'].map(file=>
    [file,createHash('sha256').update(readFileSync(new URL('../gym/'+file,import.meta.url))).digest('hex')]));
  const trainMapSeeds = [3181,53749], evalMapSeeds = [79693,198119,317621,534697];
  const [a,b] = trainMapSeeds.map(generatedKey), evalMaps = evalMapSeeds.map(generatedKey);
  const trainingLayouts = [a,'open','doorway',b,'generated','offset'];
  const mapSignatures = [...trainingLayouts,...evalMaps].map(id=>JSON.stringify(SCENARIOS[id].walls));
  assert.equal(new Set(mapSignatures).size,mapSignatures.length);
  const trainSteps = 64, evalSteps = 100, generations = 3;
  const generationsStart = example.generation, withRecent = true;
  // The fixed per-trial epsilon schedule yields identical exploration draws
  // at the same step of a scene even after the arms accumulate different moves.
  const common = {recentActions:withRecent,layoutKnowledge:'lidar',perTrialDecay:true,startEpsilon:.2,floor:.1};
  const panel = heldOutPanel(checkpoint(false),evalMaps,6);
  const training = {}, results = {}, models = {};
  let firstFixtures;
  for (const flag of [false,true]) {
    const name = flag ? 'coverage' : 'baseline', model = checkpoint(flag);
    models[name] = model;
    const stats = measuredTrials(model,{...common,episodes:generations*populationSize*trialsPerCandidate,
      maxSteps:trainSteps,seed:trainSeed,learn:true,searchCoverage:flag,trainingLayouts});
    assert.equal(model.generation,generationsStart+generations);
    const fixtures = stats.rows.map(({layout,start,target})=>({layout,start,target}));
    if (!flag) firstFixtures = fixtures;
    else assert.deepEqual(fixtures,firstFixtures);
    training[name] = {totals:stats.totals,metrics:describe(stats.rows,trainSteps),
      byStart:Object.fromEntries(['visible','outOfView','occluded'].map(s=>[s,describe(stats.rows.filter(r=>r.stratum===s),trainSteps)])),
      endingGeneration:model.generation, ...(flag ? {learnedCoefficient:model.policy.at(-1)} : {})};
  }
  // Cross the frozen coverage-trained policy with its own coefficient disabled
  // to separate the immediate preference from changes in visual weights.
  const zero = structuredClone(models.coverage);
  zero.policy[zero.policy.length-1] = 0;
  const pairs = [];
  for (const [arm,model,flag] of [['baseline',models.baseline,false],['coverage',models.coverage,true],['zeroCoefficient',zero,true]]) {
    const frozen = JSON.stringify(model), rows = [];
    for (const {layout,seed,stratum} of panel) {
      const [row] = measuredTrials(model,{...common,searchCoverage:flag,layout,seed,
        maxSteps:evalSteps,episodes:1,learn:false}).rows;
      assert.equal(row.stratum,stratum);
      rows.push(row);
    }
    assert.equal(JSON.stringify(model),frozen);
    results[arm] = {all:describe(rows,evalSteps),
      byStart:Object.fromEntries(['visible','outOfView','occluded'].map(s=>[s,describe(rows.filter(r=>r.stratum===s),evalSteps)])),
      byLayout:Object.fromEntries(evalMaps.map(id=>[id,describe(rows.filter(r=>r.layout===id),evalSteps)]))};
    for (let i=0; i<rows.length; i++) {
      const {layout,start,target,firstSight,confirmedSight,arrived,moves,searchMoves,redundantPivots,newArea} = rows[i];
      pairs[i] ??= {...panel[i],start,target};
      assert.deepEqual([layout,start,target],[pairs[i].layout,pairs[i].start,pairs[i].target]);
      pairs[i][arm] = {firstSight,confirmedSight,arrived,moves,searchMoves,redundantPivots,newArea};
    }
  }
  return {configuration:{initialCheckpoint:'gym/wall-policy.json',initialGeneration:generationsStart,
    trainSeed,trainSteps,evalSteps,generations,trainingLayouts,trainMapSeeds,evalMapSeeds,
    evaluation:'First six distinct placement seeds in each initial visibility class per held-out layout.',
    sourceHashes, environment:'Lightweight kinematic floor, 0.5 s track commands, left/right encoder gains 1.04/0.96, ideal wall-range observations, rendered room surfaces and magenta panels.',
    sensors:'Every arm uses a 45 x 24 RGB controller, 36 lidar ranges for trial-local registration, and the recent state-action dictionary. The inherited image actor has no lidar score weights. The augmented actor adds one CEM-trained scalar for action-conditioned search novelty.',
    metric:'First sight is any rendered marker pixel; confirmed sight also requires locateMarker(mapped RGB) on that frame. Both include the terminal frame. Never-sighted trials receive the full time budget in capped means. A redundant turn rotates more than 0.16 rad within 0.08 m and adds zero unobstructed 0.25 m ground-truth floor sample centers. Search metrics stop at first pixel sighting.',
    common},controlled,training,evaluation:results,pairs};
}

const seedArgument = process.argv.slice(2).find(arg=>arg.startsWith('--train-seed='));
const trainSeed = seedArgument ? Number(seedArgument.slice('--train-seed='.length)) : 61217;
assert.ok(Number.isSafeInteger(trainSeed) && trainSeed >= 0 && trainSeed <= 0xffffffff, 'Invalid training seed.');
console.log(JSON.stringify(process.argv.includes('--experiment') ? experiment(trainSeed) : {controlled},null,2));
