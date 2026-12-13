// A visual motor policy trained from episodic returns by the cross-entropy method.
// The same encoder and controller are used for training and live camera frames.
import {ACTIONS, CONFIG, chooseMove} from './engine.mjs';
import {markerPreference} from './marker-memory.mjs';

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
const lidarWeights = ACTIONS.length * 4;
export const populationSize = 32, trialsPerCandidate = 6;
const elites = 6;
const vector = (n, value) => Array(n).fill(value);
const initialSeed = 91317;

function sample(mean, spread, random, searchRandom) {
  return mean.map((v, i) => {
    // Preserve matched camera and lidar perturbations in coverage-on/off experiments.
    const draw = searchRandom && i === mean.length - 1 ? searchRandom : random;
    const z = Math.sqrt(-2 * Math.log(Math.max(1e-12, draw()))) * Math.cos(2 * Math.PI * draw());
    return v + spread[i] * z;
  });
}

export function newCameraPolicy(seed = initialSeed, input = 'rgb', lidar = false, searchCoverage = false) {
  const size = weights + (lidar ? lidarWeights : 0) + (searchCoverage ? 1 : 0);
  const mean = vector(size, 0), spread = vector(size, 1);
  const policy = sample(mean, spread, randomStream(seed));
  if (searchCoverage) policy[size-1] = 0;
  return {version:1, seed, input, ...(lidar ? {lidar:true} : {}), ...(searchCoverage ? {searchCoverage:true} : {}),
    moves:0, episodes:0, generation:0, mean, spread, policy, candidates:[]};
}

// A new search experiment can inherit the current vision policy. A partially
// scored cohort cannot be compared to candidates evaluated with an extra input.
export function extendCameraPolicy(base) {
  const model = newCameraPolicy(base.seed, base.input, base.lidar, true);
  model.policy = [...base.policy, 0];
  model.mean = [...base.mean, 0];
  model.spread = [...base.spread, 1];
  model.moves = base.moves;
  model.episodes = base.episodes;
  model.generation = base.generation;
  return model;
}

export function restoreCameraPolicy(json) {
  const m = JSON.parse(json);
  const size = weights + (m?.lidar === true ? lidarWeights : 0) + (m?.searchCoverage === true ? 1 : 0);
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
export function cameraDecision(policy, features, previous, moves, draw = Math.random, floor, schedule, scan, memory) {
  const previousAction = previous?.action ?? -1;
  const fields = new Float64Array(columns);
  for (let i = 0; i < columns; i++) {
    let activation = 0;
    for (let c = 0; c < filterSize; c++) activation += policy[c] * features[i * filterSize + c];
    fields[i] = Math.tanh(activation);
  }
  let best = 0, maxScore = -Infinity;
  const hasLidar = policy.length >= weights + lidarWeights;
  const hasCoverage = policy.length === weights + (hasLidar ? lidarWeights : 0) + 1;
  const state = memory?.observation;
  const novelty = hasCoverage && state?.knowledge === 'never-seen' && state.search?.available
    ? state.search.actionNovelty : null;
  // Unknown rays convey no preference. Center on the supported predictions so a
  // missing range does not rank a possible new viewpoint as fully searched.
  const supported = novelty?.filter(Number.isFinite);
  const meanNovelty = supported?.length ? supported.reduce((sum,n) => sum+n,0) / supported.length : 0;
  let baseBest = 0, baseMax = -Infinity;
  const scores = memory ? new Float64Array(ACTIONS.length) : null;
  const sectors = [0,0,0,0];
  if (hasLidar && scan) {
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
    if (hasLidar) for (let i=0; i<4; i++) score += policy[weights + action*4 + i] * sectors[i];
    if (novelty) {
      if (score > baseMax) { baseMax = score; baseBest = action; }
      // One learned coefficient transfers the value of seeing new area across moves and maps.
      if (Number.isFinite(novelty[action])) score += policy[policy.length-1] * (novelty[action] - meanNovelty);
    }
    if (scores) scores[action] = score;
    if (score > maxScore) { maxScore = score; best = action; }
  }
  if (!memory) return chooseMove(best, moves, draw, floor, schedule);
  const {preferred, ...changes} = markerPreference(memory, scores, best);
  return {...chooseMove(preferred, moves, draw, floor, schedule), ...changes,
    ...(novelty && baseBest !== best ? {searchBasePreferred:baseBest, searchPreferred:best} : {})};
}

export function cameraAction(policy, features, previousAction = -1, moves = 0, draw = Math.random, floor, schedule) {
  return cameraDecision(policy, features, {action:previousAction}, moves, draw, floor, schedule).action;
}

export function cameraReward(arrived, elapsed) {
  return (arrived ? 1 : 0) - CONFIG.timeCostPerSecond * elapsed;
}

export function trainingCandidate(model, context, {maxSteps = CONFIG.maxSteps, startEpsilon = CONFIG.startEpsilon, perTrialDecay = false, decayRate = 1, recentActions = false, searchCoverage = false} = {}) {
  // The default context key also identifies older checkpoints.
  if (maxSteps !== CONFIG.maxSteps || startEpsilon !== CONFIG.startEpsilon) context += '-moves-' + maxSteps + '-epsilon-' + startEpsilon;
  if (perTrialDecay) context += '-per-trial';
  if (decayRate !== 1) context += '-rate-' + decayRate;
  if (recentActions) context += '-marker-memory';
  if (searchCoverage) context += '-search-coverage';
  // Changing the evaluation conditions starts a fresh cohort. Retain the
  // incumbent and distribution, whose weights came from complete generations.
  if (model.context !== context || !Number.isSafeInteger(model.generationStartMoves)) {
    model.candidates = [];
    model.context = context;
  }
  if (!model.candidates.length) {
    model.generationStartMoves = model.moves;
    const seed = model.seed + (model.generation + 1) * 98719;
    const random = randomStream(seed);
    const searchRandom = model.searchCoverage ? randomStream(seed ^ 0x6c449df3) : undefined;
    model.candidates.push({weights:model.policy.slice(), trials:0, score:0});
    while (model.candidates.length < populationSize) {
      model.candidates.push({weights:sample(model.mean, model.spread, random, searchRandom), trials:0, score:0});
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
