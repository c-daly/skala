// Verify the waypoint experiment through the lightweight gym's normal controls.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',
    args:['--no-sandbox', '--disable-dev-shm-usage']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('http://localhost:18769/?goal=waypoint&layout=doorway');
    const checkpointKey = 'skala-waypoint-memory-v2-local';
    const checkpoint = await page.evaluate(async key => {
      const {createAgent, trainAgent} = await import('./engine.mjs');
      const agent = createAgent();
      trainAgent(agent, {episodes:20});
      const saved = JSON.stringify(agent);
      localStorage.setItem(key, saved);
      return saved;
    }, checkpointKey);
    const setting = page.getByLabel('Use recent action outcomes');
    const lastResult = page.locator('#resultsBody tr:first-child td:first-child');
    const waitForTimeout = () => page.waitForFunction(() => document.getElementById('status').dataset.state === 'timeout');
    async function startAtWall(speed) {
      await page.locator('#learning').uncheck();
      await page.fill('#maxSteps','5');
      await page.fill('#startEpsilon','0');
      await page.selectOption('#speed',speed);
      await page.fill('#targetX','1.6');
      await page.fill('#targetY','0');
      await page.locator('#placeGoal').click();
    }

    await page.reload();
    assert.equal(await setting.isChecked(), false);
    await startAtWall('1');
    await setting.check();
    await waitForTimeout();
    assert.equal(await lastResult.textContent(), 'Waypoint');
    assert.doesNotMatch(await page.locator('#historyBody').textContent(), /recent outcomes/);
    const baselineActions = await page.locator('#historyBody tr td:nth-child(3)').evaluateAll(cells =>
      cells.map(cell => cell.firstChild.textContent));
    assert.deepEqual(baselineActions, Array(5).fill('A0'));

    await page.reload();
    assert.equal(await setting.isChecked(), true);
    await startAtWall('64');
    await waitForTimeout();
    assert.equal(await lastResult.textContent(), 'Waypoint · recent outcomes');
    const decision = await page.locator('#actionSource').textContent();
    assert.match(decision, /Policy · recent outcomes changed preference from A0 to A[1-7]/);
    assert.ok((await page.locator('#historyBody tr').first().textContent()).includes(decision));

    await page.locator('#continueTimeout').check();
    await page.waitForFunction(() => document.getElementById('episodeLabel').textContent === 'Waypoint 2');
    await page.locator('#continueTimeout').uncheck();
    await waitForTimeout();
    const retry = await lastResult.textContent();
    assert.equal(retry, 'Waypoint · recent outcomes');
    assert.doesNotMatch(await page.locator('#historyBody tr').last().textContent(), /recent outcomes/);

    await page.locator('#practice').click();
    await page.waitForFunction(() => document.getElementById('memoryNote').textContent.startsWith('Practice finished'));
    const practiceRows = await page.locator('#resultsBody tr td:first-child').allTextContents();
    assert.deepEqual(practiceRows, Array(100).fill('Practice · recent outcomes'));
    for (const mode of ['marker','baseline']) {
      await page.selectOption('#goalMode', mode);
      await page.waitForFunction(() => !document.getElementById('goalMode').disabled);
      assert.equal(await setting.isVisible(), true);
      assert.equal(await setting.isEnabled(), true);
      assert.match(await page.locator('#recentActionsSettings').innerText(),
        mode === 'marker' ? /where the camera saw the marker/ : /After the programmed search/);
    }
    await page.selectOption('#goalMode','waypoint');
    await page.waitForFunction(() => !document.getElementById('goalMode').disabled);
    assert.equal(await setting.isVisible(), true);
    assert.equal(await setting.isEnabled(), true);
    assert.equal(await setting.isChecked(), true);
    assert.equal(await page.evaluate(key => localStorage.getItem(key), checkpointKey), checkpoint);
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({baselineActions, decision, retry, practiceTrials:practiceRows.length,
      checkpointUnchanged:true, markerModesEnableSetting:true}));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
