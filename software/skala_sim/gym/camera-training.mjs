// World construction and scoring are outside the policy's observation interface.
import {ACTIONS, CONFIG, crossedMarker, explorationFloor, integrateTracks, moveOnFloor, trialParameters} from './engine.mjs';
import {rayScan, SCENARIOS, targetIsFree} from './scenarios.mjs';
import {cameraOffset, cameraRanges, markerFrame} from './visible-app.mjs';
import {cameraDecision, cameraReward, trainingCandidate, finishTrainingTrial, randomStream, sensorSize, visualFeatures} from './camera-policy.mjs';
import {createMarkerMemory, observeMarkerMemory} from './marker-memory.mjs';
import {MarkerOdometry} from './marker-odometry.mjs';

export {moveOnFloor as cameraMotion};

// Vary the colors of distant surfaces and the floor across training scenes.
// Appearance is sampled independently of the action, target and score.
function backgroundImage(random) {
  const {width, height} = sensorSize;
  const image = new Uint8Array(width * height * 3);
  for (let band = 0; band < 3; band++) {
    const brightness = 80 + 100 * random();
    const color = Array.from({length:3}, () => brightness * (.72 + .56 * random()));
    for (let i = Math.floor(band * height / 3) * width; i < Math.floor((band + 1) * height / 3) * width; i++) {
      image.set(color, i * 3);
    }
  }
  return image;
}

function wallStart(random) {
  const angle = Math.floor(random() * 4) * Math.PI / 2;
  const normal = 2.68 + .15 * random(), tangent = (random() - .5) * 4.6;
  return {x:normal*Math.cos(angle)-tangent*Math.sin(angle), y:normal*Math.sin(angle)+tangent*Math.cos(angle),
    heading:angle+(random()-.5)*Math.PI/2};
}

// Sample opposite sides of one partition. The robot must leave its initial
// line of sight to see around the end, even if it starts facing the marker.
function acrossPartition(layout, random) {
  const walls = SCENARIOS[layout].walls;
  for (let attempt = 0; attempt < 48 && walls.length; attempt++) {
    const wall = walls[Math.floor(random() * walls.length)];
    const horizontal = wall.w > wall.h;
    const normal = horizontal ? 'y' : 'x', tangent = horizontal ? 'x' : 'y';
    const side = random() < .5 ? 1 : -1;
    const span = Math.max(wall.w, wall.h), halfWidth = Math.min(wall.w, wall.h) / 2;
    const along = (random() - .5) * span * .85;
    const point = direction => ({[normal]:wall[normal] + direction * (halfWidth + .3 + random()*.5),
      [tangent]:wall[tangent] + along});
    const pose = point(side), target = point(-side);
    if (!targetIsFree(layout, pose) || !targetIsFree(layout, target)) continue;
    pose.heading = Math.atan2(target.y - pose.y, target.x - pose.x) + (random()-.5)*.5;
    return {pose, target};
  }
  return null;
}

export function runCameraTrials(model, {episodes, seed, learn, layout = 'open', blind = false,
    wallStarts = false, floor = explorationFloor, policyOnly = false, layoutKnowledge = 'known', experienceAtStart,
    recentActions = false, searchCoverage = false, trainingLayouts, onMove, onFrame, ...settings}) {
  const parameters = trialParameters(settings);
  parameters.decayOrigin = settings.decayOrigin;
  parameters.recentActions = recentActions;
  parameters.searchCoverage = searchCoverage;
  // Six paired CEM scenes cover near targets, targets behind the camera, and
  // targets across partitions. Placed runs and frozen evaluation use one floor.
  const floors = learn && (trainingLayouts ?? (searchCoverage ? [layout,'open','doorway',layout,'generated','offset'] : null));
  if (floors && (!floors.length || floors.some(id => !SCENARIOS[id]))) throw new Error('Unknown training floor.');
  const curriculum = floors ? '-mixed-search-' + floors.map(id => id + (SCENARIOS[id].seed ?? '')).join(',') : '';
  let reached = 0, moves = 0, totalReturn = 0;
  for (let episode = 0; episode < episodes; episode++) {
    const cohort = 'mixed-wall-' + layout + '-' + seed + '-' + floor +
      (recentActions || searchCoverage ? '-' + layoutKnowledge : '') + curriculum;
    const candidate = learn ? trainingCandidate(model, cohort, parameters) : null;
    const sceneLayout = floors ? floors[candidate.trials % floors.length] : layout;
    const sceneSeed = learn ? seed + model.generation * 8137 + candidate.trials * 5281 : seed + episode * 5281;
    const sceneRandom = randomStream(sceneSeed);
    // Match exploration draws and decay across candidates on the same scene.
    const actionRandom = policyOnly ? () => 1 : randomStream(sceneSeed ^ 0x6a09e667);
    const experience = experienceAtStart !== undefined ? experienceAtStart + moves : learn ? model.generationStartMoves : model.moves;
    const policy = candidate?.weights ?? model.policy;
    let pose;
    do {
      pose = wallStarts || (learn && candidate.trials % 3 === 2) ? wallStart(sceneRandom) :
        {x:(sceneRandom()-.5)*3, y:(sceneRandom()-.5)*3, heading:sceneRandom()*Math.PI*2};
    } while (!targetIsFree(sceneLayout, pose));
    let target;
    do {
      const angle = sceneRandom() * Math.PI * 2;
      const maxRange = learn ? Math.min(2.25, .65 + model.generation * .1) : 2.25;
      const range = (learn ? .18 : .8) + sceneRandom() * (maxRange - (learn ? .18 : .8));
      target = {x:pose.x + range * Math.cos(angle), y:pose.y + range * Math.sin(angle)};
    } while (!targetIsFree(sceneLayout, target));
    if (floors && candidate.trials % 3 === 1) {
      pose.heading = Math.atan2(pose.y-target.y, pose.x-target.x) + (sceneRandom()-.5)*Math.PI/2;
    }
    if (floors && candidate.trials % 3 === 2) {
      const hidden = acrossPartition(sceneLayout, sceneRandom);
      if (hidden) ({pose, target} = hidden);
    }
    const background = learn && candidate.trials % 2 === 1 ? backgroundImage(sceneRandom) : null;
    const memory = recentActions || searchCoverage ? createMarkerMemory({recentActions,searchCoverage}) : null;
    const odometry = memory ? new MarkerOdometry() : null;
    const cameraMap = layoutKnowledge === 'camera';
    let encoder = {x:0,y:0,heading:0};
    let score = 0, decision;
    for (parameters.steps = 0; parameters.steps < parameters.maxSteps; parameters.steps++) {
      const frame = markerFrame(sceneLayout, pose, target, sensorSize.width, sensorSize.height, background, layoutKnowledge !== 'known');
      if (blind) frame.rgb.fill(128);
      onFrame?.({episode, step:parameters.steps, layout:sceneLayout, pose, target, frame, previousAction:decision?.action});
      const scan = model.lidar || (memory && !cameraMap) ? rayScan(sceneLayout, pose) : undefined;
      const features = visualFeatures(frame, model.input);
      let observation;
      if (memory) {
        // The policy always sees the same pooled input. Floor-edge ranges need
        // more vertical pixels than that input provides in camera discovery.
        const mapFrame = cameraMap ? markerFrame(sceneLayout, pose, target, 180, 96, undefined, true) : frame;
        if (blind && cameraMap) mapFrame.rgb.fill(128);
        const ranges = cameraMap ? cameraRanges(mapFrame, model.input) : scan;
        const registration = odometry.observe(encoder, ranges, cameraMap ? cameraOffset : undefined, cameraMap);
        observation = observeMarkerMemory(memory, {frame:mapFrame, input:model.input, pose:registration.pose, scan:ranges,
          features, action:decision?.action, localized:registration.localized,
          sensorOffset:cameraMap ? cameraOffset : undefined, cameraAvailable:!blind});
      }
      decision = cameraDecision(policy, features, decision, experience + parameters.steps, actionRandom, floor, parameters,
        model.lidar ? scan : undefined, memory);
      const previous = pose;
      pose = moveOnFloor(sceneLayout, previous, decision.action);
      if (memory) {
        const {left,right} = ACTIONS[decision.action];
        encoder = integrateTracks(encoder, left*1.04, right*.96, CONFIG.stepSeconds);
      }
      const arrived = crossedMarker(previous, pose, target);
      onMove?.({episode, step:parameters.steps, observation, decision, arrived});
      score += cameraReward(arrived, CONFIG.stepSeconds);
      moves++;
      if (learn) model.moves++;
      if (onFrame && (arrived || parameters.steps+1 === parameters.maxSteps)) {
        const last = markerFrame(sceneLayout, pose, target, sensorSize.width, sensorSize.height, background, layoutKnowledge !== 'known');
        if (blind) last.rgb.fill(128);
        onFrame({episode, step:parameters.steps+1, layout:sceneLayout, pose, target, frame:last, previousAction:decision.action});
      }
      if (arrived) { reached++; break; }
    }
    if (learn) finishTrainingTrial(model, candidate, score);
    totalReturn += score;
  }
  return {episodes, reached, moves, totalReturn};
}
