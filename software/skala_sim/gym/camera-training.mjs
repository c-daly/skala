// World construction and scoring are outside the policy's observation interface.
import {CONFIG, crossedMarker, explorationFloor, moveOnFloor, trialParameters} from './engine.mjs';
import {rayScan, targetIsFree} from './scenarios.mjs';
import {markerFrame} from './visible-app.mjs';
import {cameraDecision, cameraReward, trainingCandidate, finishTrainingTrial, randomStream, sensorSize, visualFeatures} from './camera-policy.mjs';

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

export function runCameraTrials(model, {episodes, seed, learn, layout = 'open', blind = false,
    wallStarts = false, floor = explorationFloor, policyOnly = false, layoutKnowledge = 'known', experienceAtStart, ...settings}) {
  const parameters = trialParameters(settings);
  parameters.decayOrigin = settings.decayOrigin;
  let reached = 0, moves = 0, totalReturn = 0;
  for (let episode = 0; episode < episodes; episode++) {
    const candidate = learn ? trainingCandidate(model, 'mixed-wall-' + layout + '-' + seed + '-' + floor, parameters) : null;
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
    } while (!targetIsFree(layout, pose));
    let target;
    do {
      const angle = sceneRandom() * Math.PI * 2;
      const maxRange = learn ? Math.min(2.25, .65 + model.generation * .1) : 2.25;
      const range = (learn ? .18 : .8) + sceneRandom() * (maxRange - (learn ? .18 : .8));
      target = {x:pose.x + range * Math.cos(angle), y:pose.y + range * Math.sin(angle)};
    } while (!targetIsFree(layout, target));
    const background = learn && candidate.trials % 2 === 1 ? backgroundImage(sceneRandom) : null;
    let score = 0, decision;
    for (parameters.steps = 0; parameters.steps < parameters.maxSteps; parameters.steps++) {
      const frame = markerFrame(layout, pose, target, sensorSize.width, sensorSize.height, background, layoutKnowledge !== 'known');
      if (blind) frame.rgb.fill(128);
      const scan = model.lidar ? rayScan(layout, pose) : undefined;
      decision = cameraDecision(policy, visualFeatures(frame, model.input), decision, experience + parameters.steps, actionRandom, floor, parameters, scan);
      const previous = pose;
      pose = moveOnFloor(layout, previous, decision.action);
      const arrived = crossedMarker(previous, pose, target);
      score += cameraReward(arrived, CONFIG.stepSeconds);
      moves++;
      if (learn) model.moves++;
      if (arrived) { reached++; break; }
    }
    if (learn) finishTrainingTrial(model, candidate, score);
    totalReturn += score;
  }
  return {episodes, reached, moves, totalReturn};
}
