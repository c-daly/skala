// Exercise the user-facing Start run button using a fresh lightweight gym tab.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

function targetStatus(page) {
  return page.evaluate(async () => {
    const {SCENARIOS, sweptIsFree, targetIsFree} = await import('./scenarios.mjs');
    const layout = document.getElementById('scenario').value;
    const point = {x:document.getElementById('targetX').valueAsNumber, y:document.getElementById('targetY').valueAsNumber};
    return {...point,clear:targetIsFree(layout, point),direct:sweptIsFree(layout, SCENARIOS[layout].start, point)};
  });
}

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',
    args:['--no-sandbox', '--disable-dev-shm-usage']});
  const outcomes = [];
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    for (const [mode, layout, width, height] of [['waypoint','doorway',1280,800], ['marker','generated',375,667]]) {
      await page.setViewportSize({width,height});
      await page.goto('http://localhost:18769/?goal=' + mode + '&layout=' + layout + '&seed=9');
      await page.waitForFunction(() => !document.getElementById('placeGoal').disabled);
      const start = page.getByRole('button',{name:'Start run',exact:true});
      assert.equal(await start.count(), 1);
      const bounds = await start.boundingBox();
      assert.ok(bounds && bounds.y >= 0 && bounds.y + bounds.height <= height &&
        bounds.x >= 0 && bounds.x + bounds.width <= width);
      const goal = await targetStatus(page);
      assert.ok(goal.clear && Math.hypot(goal.x,goal.y) > .12);
      if (mode === 'waypoint') assert.ok(goal.direct);
      await start.click();
      await page.waitForFunction(() => document.getElementById('historyBody').rows.length > 0);
      outcomes.push({mode,layout,width,height,buttonTop:bounds.y,target:goal,firstMove:await page.locator('#actionId').innerText()});
    }

    // Place a marker at (1.6, 0) across the wall on the first pair of draws in each new document.
    await page.addInitScript(() => {
      const draws = [(1.6 / 2.95 + 1) / 2, .5], random = Math.random;
      Math.random = () => draws.length ? draws.shift() : random();
    });
    for (const mode of ['marker','baseline']) {
      const initial = mode === 'baseline' ? 'waypoint' : mode;
      await page.goto('http://localhost:18769/?goal=' + initial + '&layout=doorway');
      if (mode !== initial) await page.selectOption('#goalMode',mode);
      await page.waitForFunction(() => !document.getElementById('placeGoal').disabled);
      const goal = await targetStatus(page);
      assert.deepEqual(goal, {x:1.6,y:0,clear:true,direct:false});
      await page.locator('#placeGoal').click();
      await page.waitForFunction(() => document.getElementById('historyBody').rows.length > 0);
      assert.match(await page.locator('#placedKey').textContent(), /1\.60, 0\.00/);
      outcomes.push({mode,layout:'doorway',target:goal,firstMove:await page.locator('#actionId').innerText()});
    }
    await page.goto('http://localhost:18769/?goal=waypoint&layout=doorway');
    const x = page.locator('#targetX'), y = page.locator('#targetY');
    assert.ok(Number(await x.inputValue()) < .27);
    await x.fill('.5'); await y.fill('0');
    await page.selectOption('#goalMode','marker');
    await page.waitForFunction(() => !document.getElementById('placeGoal').disabled);
    assert.equal(Number(await x.inputValue()), .5);
    await page.selectOption('#scenario','open');
    await page.selectOption('#scenario','doorway');
    await page.locator('#placeGoal').click();
    assert.match(await page.locator('#notice').innerText(), /clearance/);
    assert.equal(Number(await x.inputValue()), .5);
    assert.equal(await page.locator('#historyBody tr').count(), 0);
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({outcomes,explicitBlockedTargetPreserved:true}));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
