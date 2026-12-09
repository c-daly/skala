// A visual motor policy trained from episodic returns by the cross-entropy method.
// The same encoder and controller are used for training and live camera frames.
import {ACTIONS, CONFIG, chooseMove} from './engine.mjs';

const columns = 5, width = 45, height = 24;
const dimensions = columns * 6;
export const sensorSize = {width, height};

export function randomStream(seed) {
  return () => {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}

// Both pooled statistics use within-row contrast so a uniform surface has the
// same representation under different colors of illumination.
// All three channels receive identical treatment. No reference color or panel size.
export function visualFeatures(frame, input = 'rgb') {
  const feature = new Float32Array(dimensions);
  const rowColors = new Float32Array(width * 3);
  for (let y = 0; y < height; y++) {
    const mean = [0, 0, 0];
    const row = Math.floor((y + .5) * frame.height / height) * frame.width;
    for (let x = 0; x < width; x++) {
      const pos = 3 * (row + Math.floor((x + .5) * frame.width / width));
      const gray = input === 'gray' ? .2126 * frame.rgb[pos] + .7152 * frame.rgb[pos+1] + .0722 * frame.rgb[pos+2] : 0;
      for (let c = 0; c < 3; c++) {
        const value = (input === 'gray' ? gray : frame.rgb[pos+c]) / 85;
        rowColors[3 * x + c] = value; mean[c] += value / width;
      }
    }
    for (let x = 0; x < width; x++) {
      const offset = Math.floor(x * columns / width) * 6;
      for (let c = 0; c < 3; c++) {
        const value = rowColors[3 * x + c] - mean[c];
        feature[offset + c] = Math.max(feature[offset + c], value);
        feature[offset + 3 + c] += value / (height * width / columns);
      }
    }
  }
  return feature;
}

const filterSize = 6, inputs = columns + 2, weights = filterSize + ACTIONS.length * inputs;
export const populationSize = 32, trialsPerCandidate = 6;
const elites = 6;
const vector = (n, value) => Array(n).fill(value);
const initialSeed = 91317;

function sample(mean, spread, random) {
  return mean.map((v, i) => {
    const z = Math.sqrt(-2 * Math.log(Math.max(1e-12, random()))) * Math.cos(2 * Math.PI * random());
    return v + spread[i] * z;
  });
}

export function newCameraPolicy(seed = initialSeed, input = 'rgb', lidar = false) {
  const size = lidar ? weights + ACTIONS.length * 4 : weights;
  const mean = vector(size, 0), spread = vector(size, 1);
  return {version:1, seed, input, ...(lidar ? {lidar:true} : {}), moves:0, episodes:0, generation:0, mean, spread,
    policy:sample(mean, spread, randomStream(seed)), candidates:[]};
}

export function restoreCameraPolicy(json) {
  const m = JSON.parse(json);
  const size = m?.lidar === true ? weights + ACTIONS.length * 4 : weights;
  const validWeights = a => Array.isArray(a) && a.length === size && a.every(Number.isFinite);
  if (!m || m.version !== 1 || !['gray','rgb'].includes(m.input) || ![m.seed,m.moves,m.episodes,m.generation].every(n => Number.isSafeInteger(n) && n >= 0) ||
      !validWeights(m.mean) || !validWeights(m.spread) || m.spread.some(x => x <= 0) || !validWeights(m.policy) ||
      !Array.isArray(m.candidates) || m.candidates.length > populationSize ||
      !m.candidates.every(c => validWeights(c.weights) && Number.isInteger(c.trials) && c.trials >= 0 &&
        c.trials <= trialsPerCandidate && Number.isFinite(c.score))) throw new Error('Invalid camera checkpoint.');
  return m;
}

// One trainable color filter is shared across the image. Each track action has
// its own learned weight on each horizontal field and its own bias.
export function cameraDecision(policy, features, previous, moves, draw = Math.random, floor, schedule, scan) {
  const previousAction = previous?.action ?? -1;
  const fields = new Float64Array(columns);
  for (let i = 0; i < columns; i++) {
    let activation = 0;
    for (let c = 0; c < filterSize; c++) activation += policy[c] * features[i * filterSize + c];
    fields[i] = Math.tanh(activation);
  }
  let best = 0, maxScore = -Infinity;
  const sectors = [0,0,0,0];
  if (policy.length > weights && scan) {
    for (let i=0; i<scan.length; i++) {
      const sector = Math.round(i * 4 / scan.length) % 4;
      if (scan[i] > 0) sectors[sector] = Math.max(sectors[sector], 1 / (1 + scan[i]));
    }
  }
  for (let action = 0; action < ACTIONS.length; action++) {
    const start = filterSize + action * inputs;
    let score = policy[start];
    for (let i = 0; i < columns; i++) score += policy[start + i + 1] * fields[i];
    if (previousAction === action) score += policy[start + inputs - 1];
    if (policy.length > weights) for (let i=0; i<4; i++) score += policy[weights + action*4 + i] * sectors[i];
    if (score > maxScore) { maxScore = score; best = action; }
  }
  return chooseMove(best, moves, draw, floor, schedule);
}

export function cameraAction(policy, features, previousAction = -1, moves = 0, draw = Math.random, floor, schedule) {
  return cameraDecision(policy, features, {action:previousAction}, moves, draw, floor, schedule).action;
}

export function cameraReward(arrived, elapsed) {
  return (arrived ? 1 : 0) - CONFIG.timeCostPerSecond * elapsed;
}

export function trainingCandidate(model, context, {maxSteps = CONFIG.maxSteps, startEpsilon = CONFIG.startEpsilon, perTrialDecay = false, decayRate = 1} = {}) {
  // The default context key also identifies older checkpoints.
  if (maxSteps !== CONFIG.maxSteps || startEpsilon !== CONFIG.startEpsilon) context += '-moves-' + maxSteps + '-epsilon-' + startEpsilon;
  if (perTrialDecay) context += '-per-trial';
  if (decayRate !== 1) context += '-rate-' + decayRate;
  // Changing the evaluation conditions starts a fresh cohort. Retain the
  // incumbent and distribution, whose weights came from complete generations.
  if (model.context !== context || !Number.isSafeInteger(model.generationStartMoves)) {
    model.candidates = [];
    model.context = context;
  }
  if (!model.candidates.length) {
    model.generationStartMoves = model.moves;
    const random = randomStream(model.seed + (model.generation + 1) * 98719);
    model.candidates.push({weights:model.policy.slice(), trials:0, score:0});
    while (model.candidates.length < populationSize) {
      model.candidates.push({weights:sample(model.mean, model.spread, random), trials:0, score:0});
    }
  }
  return model.candidates.find(c => c.trials < trialsPerCandidate);
}

export function finishTrainingTrial(model, candidate, score) {
  candidate.trials++; candidate.score += score; model.episodes++;
  if (model.candidates.some(c => c.trials < trialsPerCandidate)) return;
  model.candidates.sort((a,b) => b.score - a.score);
  if (model.candidates[0].score === model.candidates.at(-1).score) {
    model.generation++; model.candidates = [];
    return;
  }
  const winners = model.candidates.slice(0, elites);
  model.policy = winners[0].weights.slice();
  for (let i = 0; i < model.mean.length; i++) {
    const mean = winners.reduce((sum,c) => sum + c.weights[i], 0) / elites;
    const variance = winners.reduce((sum,c) => sum + (c.weights[i] - mean) ** 2, 0) / elites;
    model.mean[i] = .2 * model.mean[i] + .8 * mean;
    model.spread[i] = Math.max(.12, .2 * model.spread[i] + .8 * Math.sqrt(variance));
  }
  model.generation++; model.candidates = [];
}
