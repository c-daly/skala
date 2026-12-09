// Set WAYPOINT_GYM_URL to a dedicated test instance when using --gazebo.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

function numberShown(value) {
  const match = value.replace(/−/g, '-').match(/[+-]?\d+(?:\.\d+)?/);
  assert.ok(match, `Expected a numeric readout: ${value}`);
  return Number(match[0]);
}

// Read the published transition in one frame. A running gym can advance between locator calls.
function inspectorSnapshot() {
  const read = id => document.getElementById(id).innerText;
  const cells = [...document.querySelectorAll('#historyBody tr:first-child > *')];
  return {
    episode: read('episodeLabel'), step: read('steps'), action: read('actionId'),
    before: read('stateBeforeRange'), beforeAngle: read('stateBeforeBearing'), beforeBin: read('beforeBin'),
    after: read('distance'), afterAngle: read('bearing'), afterBin: read('afterBin'),
    left: read('left'), right: read('right'), progress: read('moveProgress'), timeCost: read('moveTimeCost'),
    duration: read('moveDuration'), reward: read('reward'), episodeReturn: read('episodeReturn'), elapsed: read('elapsed'),
    row: cells.map(cell => cell.innerText),
  };
}

function checkTransition(sample, actions) {
  assert.match(sample.action, /^A\d+$/);
  const command = actions[numberShown(sample.action)];
  assert.ok(command);
  assert.equal(numberShown(sample.left), command.left);
  assert.equal(numberShown(sample.right), command.right);
  assert.ok(Math.abs(numberShown(sample.beforeAngle)) <= 180);
  assert.ok(Math.abs(numberShown(sample.afterAngle)) <= 180);
  assert.ok(numberShown(sample.beforeBin) >= 0);
  assert.ok(numberShown(sample.afterBin) >= 0);
  const delta = numberShown(sample.before) - numberShown(sample.after);
  assert.ok(Math.abs(delta - numberShown(sample.progress)) <= .0016);
  assert.ok(numberShown(sample.duration) > 0);
  assert.ok(Math.abs(.02 * numberShown(sample.duration) - numberShown(sample.timeCost)) <= .0007);
  assert.ok(Math.abs(delta - numberShown(sample.timeCost) - numberShown(sample.reward)) <= .0021,
    `Displayed progress, active time cost and reward disagree: ${JSON.stringify(sample)}`);
  assert.equal(numberShown(sample.row[0]), numberShown(sample.step));
  assert.ok(sample.row[2].includes(sample.action));
  assert.equal(numberShown(sample.row[4]), numberShown(sample.progress));
  assert.equal(numberShown(sample.row[5]), numberShown(sample.timeCost));
  assert.equal(numberShown(sample.row.at(-1)), numberShown(sample.reward));
  assert.ok(Number.isFinite(numberShown(sample.episodeReturn)));
}

async function mapPosition(field, point) {
  const {width, height} = await field.boundingBox();
  const scale = (width - 2 * Math.max(22, width * .055)) / 6;
  return {x:width/2 + point.x*scale, y:height/2 - point.y*scale};
}

function lidarPixels(canvas) {
  const {width, height} = canvas;
  const data = canvas.getContext('2d').getImageData(0, 0, width, height).data;
  const latest = [], previous = [];
  for (let i = 0; i < data.length; i += 4) {
    const r = data[i], g = data[i + 1], b = data[i + 2];
    if (r === 255 && g === 191 && b === 94) latest.push(i / 4);
    else if (r === 117 && g === 175 && b === 207) previous.push(i / 4);
  }
  return {width, latest, previous};
}

async function exerciseObstacles(page, origin, live, actions) {
  const {SCENARIOS, sweptIsFree} = await import('../gym/scenarios.mjs');
  const field = page.locator('#floor');
  const selector = page.locator('#scenario');
  let scenarios = ['doorway', 'offset'];
  let sensorInput;
  let livePose;
  if (live) {
    await page.waitForFunction(() => document.getElementById('backendLabel').textContent.includes('Gazebo'));
    const state = await (await page.request.get(origin + '/api/gym/state')).json();
    assert.ok(state.ready && !state.running && state.mode === 'stopped', 'Isolated Gazebo must be ready and idle');
    assert.ok(scenarios.includes(state.scenario), 'Start the isolated Gazebo with an obstacle world');
    assert.equal(state.pose_source, 'track odometry');
    assert.equal(state.scan.length, 36);
    assert.ok(state.scan.filter(v => Number.isFinite(v) && v > 0).length >= 6);
    sensorInput = {poseSource:state.pose_source, ranges:state.scan.length};
    livePose = state.pose;
    scenarios = [state.scenario];
  }
  const outcomes = [];
  for (const name of scenarios) {
    if (!live) {
      await selector.selectOption(name);
      await page.locator('#speed').selectOption('32');
    }
    assert.equal(await selector.inputValue(), name);
    const initialHits = await field.evaluate(lidarPixels);
    assert.ok(initialHits.latest.length > 0, 'Initial lidar hits must appear before any waypoint');
    assert.equal(initialHits.previous.length, 0, 'A new floor must clear earlier scans');
    const poseSource = await page.locator('#poseSource').innerText();
    assert.match(poseSource, /lidar.*odometry/i);
    const wall = SCENARIOS[name].walls[0];
    const inside = await mapPosition(field, wall);
    const outside = await mapPosition(field, {x:wall.x + wall.w/2 + .19, y:wall.y + .07});
    // A visible solid wall should fill pixels inside its footprint and leave free space outside it.
    const colors = await field.evaluate((canvas, points) => points.map(({x,y}) => {
      const ratio = canvas.width/canvas.clientWidth;
      return [...canvas.getContext('2d').getImageData(Math.round(x*ratio),Math.round(y*ratio),1,1).data];
    }), [inside, outside]);
    assert.notDeepEqual(colors[0], colors[1]);
    assert.equal(colors[0][3], 255);
    await field.click({position:inside});
    assert.match(await page.locator('#notice').innerText(), /clearance|wall|obstacle/i);
    assert.equal(numberShown(await page.locator('#steps').innerText()), 0);

    const start = livePose ?? SCENARIOS[name].start;
    const primary = name === 'doorway' ? [.19, .23] : [-.35, .4];
    const offsets = [primary, [-.3, 0], [0, -.3], [.3, 0], [0, .3]];
    const goal = offsets.map(([dx,dy]) => ({x:start.x + dx, y:start.y + dy}))
      .find(point => sweptIsFree(name, start, point));
    assert.ok(goal, 'Expected a short unobstructed test move near the current pose');
    await field.click({position:await mapPosition(field, goal)});
    await page.waitForFunction(() => {
      const rows = document.getElementById('historyBody').rows;
      return [...rows].some(row => /[+−-]0\.(?!000)\d+/.test(row.lastElementChild.innerText)) ||
        !document.getElementById('notice').hidden;
    }, undefined, {timeout:45000});
    assert.equal(await page.locator('#notice').innerText(), '');
    // Capture the entire newest sensor/action record in one render.
    const motion = await page.evaluate(inspectorSnapshot);
    checkTransition(motion, actions);
    assert.ok(numberShown(motion.beforeBin) >= 120 && numberShown(motion.afterBin) >= 120);
    const sensor = await page.locator('#scanSummary').innerText();
    assert.match(sensor, /nearest lidar return.*sectors.*scan fit residual/i);
    assert.ok(numberShown(sensor) > 0);
    const afterMotion = await field.evaluate(lidarPixels);
    const initial = new Set(initialHits.latest);
    const fixedPixels = afterMotion.previous.filter(pixel => initial.has(pixel)).length;
    assert.ok(fixedPixels > 0, 'Some initial hits must retain their map pixels as the robot moves');
    assert.ok(afterMotion.latest.some(pixel => !initial.has(pixel)), 'The next scan must sample new positions');
    if (live) {
      await page.waitForFunction(() => ['Arrived', 'Timed out'].includes(document.getElementById('status').textContent)
        || !document.getElementById('notice').hidden, undefined, {timeout:200000});
      assert.equal(await page.locator('#notice').innerText(), '');
      await page.waitForFunction(async () => (await (await fetch('/api/gym/state')).json()).mode === 'stopped');
    } else if (await page.locator('#pause').isEnabled()) {
      await page.locator('#pause').click();
      const stopped = await page.evaluate(inspectorSnapshot);
      await page.waitForTimeout(650);
      const paused = await page.evaluate(inspectorSnapshot);
      assert.equal(paused.step, stopped.step);
      assert.equal(paused.elapsed, stopped.elapsed);
      assert.equal(paused.episodeReturn, stopped.episodeReturn);
    }
    outcomes.push({scenario:name, target:goal, poseSource, sensorInput, motion, sensor,
      fixedPixels, status:await page.locator('#status').innerText()});
  }
  return outcomes;
}

async function main() {
  const live = process.argv.includes('--gazebo');
  const origin = process.env.WAYPOINT_GYM_URL || 'http://localhost:18769';
  if (live) {
    assert.ok(process.env.WAYPOINT_GYM_URL && !['18768','18771','18772'].includes(new URL(origin).port),
      'Set WAYPOINT_GYM_URL to the isolated Gazebo test instance before driving a target.');
  }
  const {ACTIONS} = await import('../gym/engine.mjs');
  const browser = await chromium.launch({executablePath: process.env.CHROME_BIN || '/usr/bin/google-chrome',
    headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage']});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 850}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(origin);
    const inspector = page.locator('#inspector');
    await inspector.waitFor({state:'visible'});
    assert.ok((await inspector.boundingBox()).y < page.viewportSize().height, 'Inspector should be visible on entry');
    if (process.argv.includes('--obstacles')) {
      const scenarios = await exerciseObstacles(page, origin, live, ACTIONS);
      assert.deepEqual(errors, []);
      console.log(JSON.stringify({backend: live ? 'Gazebo' : 'Kinematic', scenarios}));
      return;
    }
    let practice;
    if (live) {
      await page.waitForFunction(() => document.querySelector('#backendLabel').textContent.includes('Gazebo'));
      const {ready, mode, running} = await (await page.request.get(origin + '/api/gym/state')).json();
      assert.ok(ready && mode === 'stopped' && !running, 'The isolated Gazebo drive must be ready and idle');
    } else {
      const active = page.waitForFunction(() => {
        const label = document.getElementById('episodeLabel').textContent;
        const match = /Practice target\s+(\d+)\s*\/\s*100/i.exec(label);
        return match && Number(match[1]) < 100 && document.querySelector('#historyBody tr') ? label : false;
      }, undefined, {polling:'raf'});
      const [activeLabel] = await Promise.all([active, page.locator('#practice').click()]);
      await page.waitForFunction(() => document.querySelector('#memoryNote').textContent.includes('Practice finished'));
      practice = await page.evaluate(inspectorSnapshot);
      checkTransition(practice, ACTIONS);
      assert.match(practice.episode, /Practice target\s+100\s*\/\s*100/i);
      assert.ok(Math.abs(numberShown(await page.locator('#batchReturn').innerText())) < 8);
      practice.activeLabel = await activeLabel.jsonValue();
      const trainedCount = await page.locator('#memCount').innerText();
      await page.reload();
      assert.equal(await page.locator('#memCount').innerText(), trainedCount);
      await page.locator('#savedExperience[open] #memoryBody tr').first().waitFor({state:'visible'});
      const records = await page.locator('#memoryBody tr').allTextContents();
      assert.ok(records.length > 0);
      const saved = () => page.evaluate(() => localStorage.getItem('skala-waypoint-memory-v2-local'));
      const checkpoint = await saved();
      assert.ok(checkpoint);
      await page.locator('#learning').uncheck();
      await page.locator('#practice').click();
      await page.waitForFunction(() => !document.getElementById('practice').disabled);
      assert.equal(await saved(), checkpoint);
      assert.equal(await page.locator('#memCount').innerText(), trainedCount);
      await page.reload();
      await page.locator('#learning').uncheck();
      await page.setViewportSize({width: 390, height: 844});
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
        'Mobile telemetry tables should fit or scroll within their containers');
      await page.setViewportSize({width: 1280, height: 850});
      await page.locator('#speed').selectOption('64');
    }
    const field = page.locator('#floor');
    const pose = live ? (await (await page.request.get(origin + '/api/gym/state')).json()).pose : {x:0,y:0};
    const target = {x: pose.x + (pose.x > 1 ? -.5 : .5), y: pose.y + (pose.y > 1 ? -.18 : .18)};
    await field.click({position: await mapPosition(field, target)});
    await page.waitForFunction(() => {
      const state = document.querySelector('#status').textContent;
      return ['Arrived','Timed out'].includes(state) || !document.querySelector('#notice').hidden;
    }, undefined, {timeout: 180000});
    const result = await page.evaluate(() => {
      const text = id => document.getElementById(id).textContent;
      return {backend:text('backendLabel'), status:text('status'), steps:text('steps'), distance:text('distance'),
        elapsed:text('elapsed'), saved:text('memCount'), notice:text('notice'), speed:text('modeNote')};
    });
    const inspected = await page.evaluate(inspectorSnapshot);
    checkTransition(inspected, ACTIONS);
    assert.match(inspected.episode, /waypoint/i);
    const selectedX = Number(await page.locator('#targetX').inputValue());
    const selectedY = Number(await page.locator('#targetY').inputValue());
    const initialDistance = Math.hypot(selectedX - pose.x, selectedY - pose.y);
    assert.ok(Math.abs(initialDistance - numberShown(inspected.after) - .02 * numberShown(inspected.elapsed)
      - numberShown(inspected.episodeReturn)) <= .011, 'Visible episode return must include all active simulation time');
    if (!live) assert.equal(numberShown(inspected.elapsed), numberShown(inspected.step) * .5);
    console.log(JSON.stringify({target, ...result, inspected, practice}));
    assert.equal(result.notice, '');
    assert.equal(result.status, 'Arrived');
    assert.ok(parseFloat(result.distance) <= .125);
    assert.ok(parseInt(result.steps) > 0);
    assert.deepEqual(errors, []);
    if (live) {
      await page.waitForFunction(async () => (await (await fetch('/api/gym/state')).json()).mode === 'stopped');
    }
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
