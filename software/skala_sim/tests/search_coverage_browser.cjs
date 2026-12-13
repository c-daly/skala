// Exercise coverage, trial resets and checkpoint isolation through the operator UI.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const url = new URL(process.argv[2] || 'http://localhost:18769/');
  assert.ok(['localhost', '127.0.0.1'].includes(url.hostname) && url.port === '18769',
    'This check runs exclusively in the lightweight gym.');
  url.search = 'goal=marker&layout=open';
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',
    args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const ui = id => page.locator('#' + id);
    const finished = () => page.waitForFunction(() => ['reached', 'timeout'].includes(document.querySelector('#status').dataset.state));
    const key = 'skala-camera-cem-v1-local-rgb';
    const augmented = key + '-search-coverage';
    await page.goto(url.href);
    const base = await page.evaluate(async key => {
      const {newCameraPolicy, trainingCandidate} = await import('./camera-policy.mjs');
      const model = newCameraPolicy(4321);
      model.policy.fill(0);
      model.policy[6 + 7*2] = 1; // Frozen control that pivots in a single spot.
      model.mean[6] = .75; model.spread[6] = .42;
      model.generation = 2; model.episodes = 385; model.moves = 1000;
      trainingCandidate(model, 'earlier-context').trials = 1;
      const saved = JSON.stringify(model);
      localStorage.setItem(key, saved);
      return saved;
    }, key);
    const stored = name => page.evaluate(name => localStorage.getItem(name), name);
    await page.reload();
    assert.equal(await ui('searchCoverage').isChecked(), false);
    await ui('searchCoverage').check();
    await page.waitForFunction(() => document.querySelector('#memoryNote').textContent.includes('inherited'));
    const extended = await stored(augmented), source = JSON.parse(base), inherited = JSON.parse(extended);
    for (const field of ['policy', 'mean', 'spread']) assert.deepEqual(inherited[field].slice(0,-1), source[field]);
    assert.equal(inherited.policy.at(-1), 0);
    assert.equal(inherited.generation, source.generation);
    assert.deepEqual(inherited.candidates, []);
    assert.ok(!inherited.context);
    assert.equal(await ui('recentActions').isChecked(), false);
    await ui('learning').uncheck();
    await ui('startEpsilon').fill('0');
    await ui('speed').selectOption('64');
    await ui('maxSteps').fill('40');
    async function place(x, y) {
      await ui('targetX').fill(String(x));
      await ui('targetY').fill(String(y));
      await ui('placeGoal').click();
    }
    await place(-2, 1);
    await finished();
    assert.equal(await ui('notice').textContent(), '');
    assert.equal(await ui('coverageKey').isVisible(), true);
    assert.match(await ui('coverageReading').innerText(), /cells seen this trial/);
    assert.match(await ui('resultsBody').innerText(), /RGB · searched areas/);
    const firstScan = async () => {
      const initial = await ui('historyBody').locator('tr').last().locator('td').first().innerText();
      const counts = initial.match(/(\d+) new \/ (\d+) seen cells/);
      assert.ok(counts && Number(counts[1]) > 0 && counts[1] === counts[2], initial);
      return Number(counts[1]);
    };
    const initialCells = await firstScan();
    const repeat = (await ui('historyBody').locator('tr').allTextContents()).some(row => row.includes(' 0 new /'));
    assert.ok(repeat, 'A completed turn should encounter previously viewed cells.');
    await ui('maxSteps').fill('1000');
    await ui('speed').selectOption('1');
    await place(-1.9, 1);
    await ui('pause').click();
    assert.equal(await ui('searchCoverage').isEnabled(), false);
    for (const sensor of ['lidar', 'camera', 'known']) {
      await ui('layoutKnowledge').selectOption(sensor);
      await page.waitForFunction(() => !document.querySelector('#layoutKnowledge').disabled);
      const reading = await ui('coverageReading').innerText();
      const counts = reading.match(/(\d+) cells seen this trial · (\d+) new in this view/);
      assert.ok(counts && Number(counts[1]) > 0 && counts[1] === counts[2], sensor + ' ' + reading);
    }
    await ui('speed').selectOption('64');
    await ui('maxSteps').fill('1');
    await place(-1.9, 1);
    await finished();
    await firstScan();
    assert.equal(await stored(augmented), extended);
    await ui('resetTimeout').check();
    await page.waitForFunction(() => document.querySelector('#notice').textContent.includes('back at the start'));
    assert.equal(await ui('coverageKey').isVisible(), false);
    assert.equal(await ui('coverageReading').isVisible(), false);
    await ui('resetTimeout').uncheck();
    await ui('practice').click();
    await page.waitForFunction(() => document.querySelector('#memoryNote').textContent.startsWith('Frozen evaluation ·'));
    assert.match(await ui('resultsBody').locator('tr').first().innerText(), /Frozen evaluation · RGB · searched areas/);
    assert.equal(await stored(augmented), extended);
    await ui('learning').check();
    await ui('practice').click();
    await page.waitForFunction(() => document.querySelector('#cameraStats').textContent.includes('8 generations') &&
      !document.querySelector('#practice').disabled, null, {timeout:180000});
    assert.match(await ui('resultsBody').locator('tr').first().innerText(), /mixed floors/);
    assert.equal(JSON.parse(await stored(augmented)).generation, 8);
    assert.equal(await stored(key), base);
    await page.reload();
    assert.equal(await ui('searchCoverage').isChecked(), true);
    await page.waitForFunction(() => document.querySelector('#cameraStats').textContent.includes('8 generations'));
    await ui('searchCoverage').uncheck();
    await page.waitForFunction(() => document.querySelector('#cameraStats').textContent.includes('2 generations'));
    for (const goal of ['baseline','waypoint']) {
      await ui('goalMode').selectOption(goal);
      assert.equal(await ui('searchCoverage').isVisible(), false);
      assert.equal(await ui('coverageReading').isVisible(), false);
    }
    // Isolate the effect of the learned coefficient from appearance, recent
    // outcomes and epsilon in an actual placed run.
    await page.evaluate(({augmented, extended}) => {
      const model = JSON.parse(extended);
      model.policy.fill(0);
      model.policy[model.policy.length-1] = 1;
      localStorage.setItem(augmented, JSON.stringify(model));
    }, {augmented, extended});
    await page.goto(url.href);
    await ui('searchCoverage').check();
    await ui('learning').uncheck();
    await ui('maxSteps').fill('1');
    await place(-2, 1);
    await finished();
    const decision = await ui('actionSource').innerText();
    assert.match(decision, /searched areas changed preference from A0 to A[1-7]/);
    assert.equal(await ui('recentActions').isChecked(), false);
    page.once('dialog', dialog => dialog.accept());
    await ui('clearMemory').click();
    await page.reload();
    await page.waitForFunction(() => document.querySelector('#cameraStats').textContent.includes('0 generations'));
    const cleared = JSON.parse(await stored(augmented));
    assert.equal(cleared.generation, 0);
    assert.notDeepEqual(cleared.policy.slice(0,-1), source.policy);
    assert.equal(await stored(key), base);
    url.searchParams.set('policy','wall');
    await page.goto(url.href);
    const wallKey = key + '-wall-example-search-coverage';
    await page.waitForFunction(key => localStorage.getItem(key) !== null, wallKey);
    const wall = await page.evaluate(async () => (await fetch('./wall-policy.json')).json());
    const wallCoverage = JSON.parse(await stored(wallKey));
    assert.deepEqual(wallCoverage.policy.slice(0, -1), wall.policy);
    assert.deepEqual(JSON.parse(await stored(augmented)), cleared);
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({initialCells, repeatedView:repeat, freshPlacement:true, sensorReset:true, timeoutReset:true,
      inheritedBase:true, inheritedWallExample:true, inheritedGenerations:2, trainedGenerations:6, frozenCheckpoint:true,
      basePolicyPreserved:true, clearStartsFresh:true, decision}));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
