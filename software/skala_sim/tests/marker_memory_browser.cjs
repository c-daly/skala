// Exercise the learned camera policy and trial-local landmark map through the gym.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome', args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const url = new URL(process.argv[2] || 'http://localhost:18769/');
    assert.ok(['localhost','127.0.0.1'].includes(url.hostname) && ['18769','18781'].includes(url.port),
      'Use the lightweight gym or the isolated Gazebo test worker on port 18781.');
    url.search = 'goal=marker&layout=doorway';
    const live = url.port === '18781';
    const key = 'skala-camera-cem-v1-' + (live ? 'gazebo' : 'local') + '-rgb';
    async function freshPage() {
      if (live) {
        const route = name => url.origin + '/api/gym/' + name;
        const state = await (await page.request.get(route('state'))).json();
        assert.ok(state.ready && !state.running && state.scenario === 'doorway');
        const claim = await page.request.post(route('start'), {data:{}});
        assert.ok(claim.ok());
        const {session} = await claim.json();
        try { assert.ok((await page.request.post(route('configure'), {data:{session,reset:true}})).ok()); }
        finally { assert.ok((await page.request.post(route('stop'), {data:{session}})).ok()); }
      }
      await page.goto(url.href);
      if (live) await page.waitForFunction(() => document.getElementById('backend').value === 'gazebo' &&
        !document.getElementById('placeGoal').disabled);
    }
    await freshPage();
    const checkpoint = await page.evaluate(async key => {
      const {newCameraPolicy} = await import('./camera-policy.mjs');
      const model = newCameraPolicy();
      model.policy.fill(0);
      model.policy[6 + 2*7] = 1; // Frozen policy always wants to turn left.
      const saved = JSON.stringify(model);
      localStorage.setItem(key, saved);
      return saved;
    }, key);
    await freshPage();
    const setting = page.getByLabel('Use recent action outcomes');
    assert.equal(await setting.isEnabled(), true);
    await setting.check();
    async function trial(x, y, steps) {
      await page.locator('#learning').uncheck();
      if (!live) await page.locator('#speed').selectOption('64');
      await page.locator('#maxSteps').fill(String(steps));
      await page.locator('#startEpsilon').fill('0');
      await page.locator('#targetX').fill(String(x));
      await page.locator('#targetY').fill(String(y));
      await page.locator('#placeGoal').click();
      await page.waitForFunction(() => ['timeout','reached'].includes(document.getElementById('status').dataset.state) ||
        !document.getElementById('notice').hidden, null, {timeout:180000});
      assert.equal(await page.locator('#notice').textContent(), '');
      return (await page.locator('#historyBody tr').allTextContents()).reverse();
    }
    const hidden = await trial(1.6, 0, 5);
    assert.ok(hidden.length === 5 && hidden.every(row => row.includes('Marker never seen')));
    assert.equal(await page.locator('#markerEstimateKey').isVisible(), false);
    assert.doesNotMatch(await page.locator('#markerReading').innerText(), /Trial map/);
    await freshPage();
    const search = await trial(.1, .85, 20);
    const firstSight = search.findIndex(row => row.includes('Marker in view'));
    const lost = search.findIndex((row,i) => i > firstSight && row.includes('Marker last seen'));
    const turnedBack = search.findIndex((row,i) => i >= lost && row.includes('remembered marker changed preference from A2'));
    const regained = search.findIndex((row,i) => i >= turnedBack && row.includes('Marker in view'));
    assert.ok(firstSight >= 0 && lost > firstSight && turnedBack >= lost && regained >= turnedBack, search.join('\n'));
    assert.equal(await page.locator('#markerEstimateKey').isVisible(), true);
    assert.match(await page.locator('#markerReading').innerText(), /Trial map \(/);
    assert.match(await page.locator('#resultsBody tr').first().innerText(), /Learned marker · RGB · recent outcomes/);
    assert.equal(await page.evaluate(key => localStorage.getItem(key), key), checkpoint);
    const next = await trial(1.6, 0, 1);
    assert.ok(next[0].includes('Marker never seen'));
    assert.equal(await page.locator('#markerEstimateKey').isVisible(), false);
    let stalledCommandChanged = null;
    if (!live) {
      await page.evaluate(key => {
        const model = JSON.parse(localStorage.getItem(key));
        model.policy.fill(0);
        model.policy[6] = 1; // Now the frozen image preference points straight into the wall.
        localStorage.setItem(key,JSON.stringify(model));
      }, key);
      await freshPage();
      const blocked = await trial(1.6, 0, 10);
      stalledCommandChanged = blocked.findIndex(row => row.includes('recent outcomes changed preference from A0')) + 1;
      assert.ok(stalledCommandChanged > 1, blocked.join('\n'));
      await page.locator('#maxSteps').fill('2');
      await page.locator('#practice').click();
      await page.waitForFunction(() => document.getElementById('memoryNote').textContent.startsWith('Frozen evaluation ·'));
      assert.match(await page.locator('#resultsBody tr').first().innerText(), /Frozen evaluation · RGB · recent outcomes/);
    }
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({hiddenMoves:hidden.length,firstSight:firstSight+1,lost:lost+1,
      changedDirection:turnedBack+1,reacquired:regained+1, stalledCommandChanged, freshPlacement:true, frozenCheckpoint:true}));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
