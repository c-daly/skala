const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const live = process.argv.includes('--gazebo');
  const origin = 'http://localhost:' + (live ? '18774' : '18769');
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome', args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    const errors = [], sceneChanges = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('response', async response => {
      if (response.url().endsWith('/api/gym/configure') && response.ok()) sceneChanges.push(response.request().postDataJSON());
    });
    await page.addInitScript(() => { Math.random = () => .6; });
    await page.goto(origin + '/?goal=marker');
    await page.evaluate(async live => {
      const {newCameraPolicy} = await import('./camera-policy.mjs');
      const model = newCameraPolicy();
      model.policy.fill(0); // Always drives forward when exploration is suppressed in the test.
      model.moves = 121027;
      localStorage.setItem('skala-camera-cem-v1-' + (live ? 'gazebo' : 'local') + '-rgb', JSON.stringify(model));
    }, live);
    assert.equal(await page.locator('#maxSteps').inputValue(), '160');
    assert.equal(await page.locator('#startEpsilon').inputValue(), '20');
    assert.equal(await page.getByLabel('Decay ε per trial').isChecked(), false);
    const firstLimit = live ? 3 : 160;
    await page.getByLabel('Moves per trial').fill(String(firstLimit));
    await page.getByLabel('Starting ε (%)').fill('0');
    await page.reload();
    assert.equal(await page.locator('#maxSteps').inputValue(), String(firstLimit));
    assert.equal(await page.locator('#startEpsilon').inputValue(), '0');
    if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && document.querySelector('#scenario').value === 'generated');
    else await page.selectOption('#speed', '64');
    await page.locator('#learning').uncheck();
    await page.selectOption('#trialLayout','generate');
    await page.locator('#resetTimeout').check();
    await page.locator('#targetX').fill('0'); await page.locator('#targetY').fill('1.2');
    await page.locator('#placeGoal').click();
    await page.waitForFunction(()=>!document.querySelector('#notice').hidden, null, {timeout:60000});
    assert.match(await page.locator('#notice').textContent(), /back at the start/);
    assert.equal(await page.locator('#episodeLabel').textContent(), 'Marker 1');
    assert.match(await page.locator('#explorationStats').textContent(), /ε 0.0% · 0 of/);
    // Enable continuation after the first timeout AND its reset have already finished.
    await page.getByLabel('Moves per trial').fill('4');
    await page.getByLabel('Starting ε (%)').fill('80');
    await page.getByLabel('Decay ε per trial').check();
    await page.locator('#continueTimeout').check();
    await page.waitForFunction(()=>document.querySelector('#episodeLabel').textContent === 'Marker 2', null,{timeout:30000});
    assert.equal(await page.locator('#notice').textContent(), '');
    async function decayHistory() {
      const labels = await page.locator('#historyBody tr td:nth-child(3)').allTextContents();
      return labels.reverse().map(label => label.match(/ε ([\d.]+)%$/)[1]);
    }
    await page.waitForFunction(()=>document.querySelector('#status').textContent === 'Timed out');
    const secondTrial = await decayHistory();
    // Keep the checkbox on through another timeout and observe a third trial.
    await page.waitForFunction(()=>document.querySelector('#episodeLabel').textContent === 'Marker 3' || !document.querySelector('#notice').hidden, null,{timeout:60000});
    assert.equal(await page.locator('#notice').textContent(), '');
    await page.locator('#continueTimeout').uncheck();
    await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('back at the start'),null,{timeout:60000});
    const rows = await page.locator('#resultsBody tr').evaluateAll(rows => rows.map(row => [...row.cells].map(c=>c.textContent)));
    assert.equal(rows.length, 3);
    assert.ok(rows.every(row => row[1] === '0.00, 1.20' && row[3] === 'Timed out'));
    assert.deepEqual(rows.map(row => Number(row[4])), [4, 4, firstLimit]);
    assert.equal(new Set(rows.map(row => row[2])).size, 3);
    assert.match(await page.locator('#explorationStats').textContent(), /1 of 4 moves exploring · per trial · at floor/);
    const thirdTrial = await decayHistory();
    assert.deepEqual(secondTrial, ['80.0','40.0','20.0','10.0']);
    assert.deepEqual(thirdTrial, secondTrial);
    if (live) assert.deepEqual(sceneChanges.map(c => [!!c.layout,c.reset]), [[true,false],[false,true],[true,false],[true,true],[false,true]]);
    if (!live) {
      await page.selectOption('#trialLayout','saved');
      await page.locator('#placeGoal').click();
      await page.waitForFunction(()=>['open','doorway','offset'].includes(document.querySelector('#scenario').value));
      await page.goto(origin + '/?goal=marker');
      await page.selectOption('#trialLayout','fixed');
      await page.locator('#resetTimeout').uncheck();
      await page.locator('#learning').uncheck();
      await page.selectOption('#speed','64');
      await page.locator('#startEpsilon').fill('0');
      for (const entry of ['10k','10,000','1e4']) {
        await page.locator('#maxSteps').fill(entry);
        await page.locator('#maxSteps').press('Tab');
        assert.equal(await page.locator('#maxSteps').inputValue(), '10000');
      }
      await page.locator('#maxSteps').fill('0.41k');
      await page.locator('#targetX').fill('0'); await page.locator('#targetY').fill('2');
      await page.locator('#placeGoal').click();
      await page.waitForFunction(()=>document.querySelector('#status').textContent === 'Timed out');
      assert.equal(await page.locator('#trialMoves').textContent(), 'Trial moves · 410 / 410');
      const range = page.locator('#historyRange');
      assert.equal(await range.textContent(), '211–410 of 410');
      await page.locator('#olderMoves').click();
      assert.equal(await range.textContent(), '11–210 of 410');
      await page.locator('#olderMoves').click();
      assert.equal(await page.locator('#historyBody th').last().textContent(), '1');
      await page.locator('#newerMoves').click();
      assert.equal(await page.locator('#historyBody th').first().textContent(), '210');
      await page.locator('#latestMoves').click();
      assert.equal(await page.locator('#historyBody th').first().textContent(), '410');
    }
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({backend:live?'gazebo':'kinematic',rows,secondTrial,thirdTrial,reset:true}));
  } finally {await browser.close();}
})().catch(error => {console.error(error);process.exitCode=1;});
