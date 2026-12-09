const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const live = process.argv.includes('--gazebo');
  const origin = 'http://localhost:' + (live ? '18774' : '18769');
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    await page.addInitScript(() => { Math.random = () => .999; });
    await page.goto(origin + '/?goal=marker');
    if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
    else await page.selectOption('#speed','64');
    await page.locator('#targetX').fill('-2.4'); await page.locator('#targetY').fill('2.4');
    await page.selectOption('#trialLayout','generate');
    await page.locator('#manualEpsilon').uncheck();
    const next = () => page.locator('#nextEpsilon').textContent();
    async function trial(count) {
      await page.locator('#maxSteps').fill(String(count));
      await page.locator('#placeGoal').click();
      await page.waitForFunction(n => document.querySelector('#trialMoves').textContent.endsWith(n+' / '+n) &&
        document.querySelector('#status').textContent === 'Timed out' || !document.querySelector('#notice').hidden, count,{timeout:90000});
      assert.equal(await page.locator('#notice').textContent(),'');
      if (live) await page.waitForFunction(async ()=>(await(await fetch('/api/gym/state')).json()).mode==='stopped');
      const labels = await page.locator('#historyBody tr td:nth-child(3)').allTextContents();
      return {first:labels.at(-1).match(/ε ([\d.]+)%/)[1], last:labels[0].match(/ε ([\d.]+)%/)[1],
        map:await page.locator('#scenario option:checked').textContent(), next:await next()};
    }
    await page.locator('#startEpsilon').fill('10');
    await trial(3);
    page.once('dialog', dialog=>dialog.accept());
    await page.locator('#clearMemory').click();
    await page.locator('#startEpsilon').fill('80');
    assert.match(await next(), /80.000% · 0 accumulated/);
    const first = await trial(24);
    assert.equal(first.first, '80.0');
    assert.match(first.next, /79.867% · 24 accumulated/);
    const second = await trial(3);
    assert.equal(second.first, '79.9');
    assert.notEqual(first.map,second.map);
    await page.locator('#learning').uncheck();
    await page.locator('#startEpsilon').fill('35');
    const edited = await trial(24);
    assert.equal(edited.first, '35.0');
    const frozen = await trial(3);
    assert.equal(frozen.first, '34.9');
    await page.locator('#perTrialDecay').check();
    const perTrial = await trial(3);
    assert.deepEqual([perTrial.first,perTrial.last],['35.0','10.0']);
    console.log(JSON.stringify({backend:live?'gazebo':'kinematic',first,second,edited,frozen,perTrial}));
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
