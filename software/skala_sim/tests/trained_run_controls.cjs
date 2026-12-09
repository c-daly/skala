const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const live = process.argv.includes('--gazebo'), origin = 'http://localhost:'+(live?'18774':'18769');
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const ready = async () => {
      if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
      else await page.selectOption('#speed','64');
    };
    await page.goto(origin+'/?goal=marker');
    await ready();
    await page.locator('#startEpsilon').fill('80');
    await page.locator('#maxSteps').fill('12');
    await page.locator('#practice').click();
    await page.waitForFunction(()=>document.querySelector('#cameraStats').textContent.includes('6 generations') && !document.querySelector('#practice').disabled,null,{timeout:120000});
    const key = 'skala-camera-cem-v1-' + (live?'gazebo':'local') + '-rgb';
    const checkpoint = () => page.evaluate(key=>localStorage.getItem(key),key);
    const trained = await checkpoint();
    assert.ok(JSON.parse(trained).moves > 1000);
    assert.ok(await page.locator('#manualEpsilon').isChecked());
    assert.match(await page.locator('#nextEpsilon').textContent(),/^Manual start ε 80.000%/);
    await page.locator('#decayRate').fill('10000');
    await page.reload();
    await ready();
    assert.ok(await page.locator('#manualEpsilon').isChecked());
    assert.equal(await page.locator('#decayRate').inputValue(),'10000');
    await page.locator('#learning').uncheck();
    await page.locator('#maxSteps').fill('3');
    await page.locator('#targetX').fill('-2.1'); await page.locator('#targetY').fill('2.3');
    async function outcome() {
      await page.waitForFunction(()=> document.querySelector('#status').textContent === 'Timed out' || !document.querySelector('#notice').hidden,null,{timeout:60000});
      assert.equal(await page.locator('#notice').textContent(),'');
      const actions = await page.locator('#historyBody tr td:nth-child(3)').allTextContents();
      return actions.reverse().map(s=>Number(s.match(/ε ([\d.]+)%/)[1]));
    }
    await page.locator('#placeGoal').click();
    const manual = await outcome();
    assert.deepEqual(manual,[80,40,20]);
    await page.locator('#continueTimeout').check();
    await page.waitForFunction(()=>document.querySelector('#episodeLabel').textContent==='Marker 2');
    await page.locator('#continueTimeout').uncheck();
    const retry = await outcome();
    assert.deepEqual(retry,[10,10,10]);
    await page.locator('#perTrialDecay').check();
    const rates = {};
    for (const [rate,expected] of [[0,[80,80,80]],[.5,[80,47.6,28.3]],[2,[80,10,10]]]) {
      await page.locator('#decayRate').fill(String(rate));
      await page.locator('#placeGoal').click();
      rates[rate] = await outcome();
      assert.deepEqual(rates[rate],expected);
    }
    assert.equal(await checkpoint(),trained);
    await page.locator('#learning').check();
    await page.locator('#perTrialDecay').uncheck();
    await page.locator('#startEpsilon').fill('37.5');
    await page.locator('#decayRate').fill('1');
    await page.locator('#placeGoal').click();
    const learningRun = await outcome();
    assert.equal(learningRun[0],37.5);
    const before = JSON.parse(trained), after = JSON.parse(await checkpoint());
    assert.deepEqual(after.candidates[0].weights,before.policy);
    assert.equal(after.moves-before.moves,3);
    assert.equal(after.episodes-before.episodes,1);
    assert.equal(after.candidates[0].trials,1);
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({backend:live?'gazebo':'kinematic',trainingMoves:before.moves,manual,retry,rates,
      frozenCheckpointUnchanged:true,learningRun,addedMoves:after.moves-before.moves,addedTrials:after.episodes-before.episodes}));
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
