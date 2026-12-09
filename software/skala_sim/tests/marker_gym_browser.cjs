// Run against the kinematic server or an isolated Gazebo test world.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const url = new URL(process.argv[2] || 'http://localhost:18769/?goal=marker');
  const live = url.port === '18774';
  assert.ok(['localhost','127.0.0.1'].includes(url.hostname) && (live || url.port === '18769'));
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',
    headless:true, args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    await page.addInitScript(() => {
      let seed = 13245;
      Math.random = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
    });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const {createAgent, trainAgent} = await import('../gym/engine.mjs');
    const agent = createAgent(); trainAgent(agent, {episodes:100});
    const key = 'skala-waypoint-memory-v2-' + (live ? 'gazebo' : 'local');
    await page.goto(url.href);
    await page.evaluate(([key, agent]) => localStorage.setItem(key, JSON.stringify(agent)), [key, agent]);
    await page.reload();
    if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
    else await page.locator('#speed').selectOption('32');
    await page.locator('#goalMode').selectOption('baseline');
    await page.locator('#learning').uncheck();
    const start = live ? (await (await fetch(url.origin + '/api/gym/state')).json()).pose : {x:0,y:0,heading:0};
    const options = [1.25, -1.25, 2.15, -2.15, Math.PI].map(turn => ({
      x:start.x + 1.1 * Math.cos(start.heading + turn), y:start.y + 1.1 * Math.sin(start.heading + turn)}));
    const firstPoint = options.find(p => Math.max(Math.abs(p.x), Math.abs(p.y)) < 2.6);
    assert.ok(firstPoint, 'Expected an off-axis placement on the floor');
    const firstX = String(Number(firstPoint.x.toFixed(3)));
    await page.locator('#targetX').fill(firstX); await page.locator('#targetY').fill(firstPoint.y.toFixed(3));
    await page.locator('#respawn').check();
    await page.locator('#placeGoal').click();
    await page.waitForFunction(()=>/Search turns [1-9]/.test(document.querySelector('#markerStatus').textContent),null,{timeout:60000});
    await page.waitForFunction(()=>/Markers reached 1/.test(document.querySelector('#markerStatus').textContent),null,{timeout:180000});
    const first = await page.locator('#markerStatus').textContent();
    const firstState = await page.locator('#historyBody tr:last-child td').first().textContent();
    assert.match(firstState, /marker unseen/);
    assert.doesNotMatch(firstState, /\d\s*m|°/);
    await page.waitForFunction(x=>document.querySelector('#targetX').value !== x, firstX,{timeout:30000});
    await page.locator('#respawn').uncheck();
    await page.waitForFunction(()=>/Markers reached 2/.test(document.querySelector('#markerStatus').textContent),null,{timeout:240000});
    const second = await page.locator('#markerStatus').textContent();
    const moves = await page.locator('#steps').textContent();
    assert.ok(parseInt(moves) > 0);
    assert.equal(await page.locator('#historyBody tr').count(), parseInt(moves));
    if (/Search turns [1-9]/.test(second)) assert.ok((await page.locator('#historyBody').textContent()).includes('Searching'));
    await page.waitForTimeout(1100);
    assert.equal(await page.locator('#status').textContent(), 'Arrived');
    const resultRows = page.locator('#resultsBody tr');
    assert.equal(await resultRows.count(), 2);
    assert.equal(await resultRows.first().locator('td').nth(3).textContent(), 'Arrived');
    assert.equal(Number(await resultRows.first().locator('td').nth(4).textContent()), parseInt(moves));
    assert.equal(Number(await resultRows.first().locator('td').nth(5).textContent()), Number(second.match(/Search turns (\d+)/)[1]));
    assert.equal(parseInt((await page.locator('#memCount').textContent()).replaceAll(',', '')), agent.moves);
    page.once('dialog', d => d.dismiss());
    await page.locator('#clearMemory').click();
    assert.notEqual(await page.locator('#memCount').textContent(), '0 moves');
    page.once('dialog', d => d.accept());
    await page.locator('#clearMemory').click();
    await page.reload();
    if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
    assert.equal(await page.locator('#memCount').textContent(), '0 moves');
    assert.equal(await resultRows.count(), 2);
    assert.equal(await page.evaluate(k => JSON.parse(localStorage.getItem(k)).moves, key), 0);
    if (!live) {
      await page.goto(url.origin + '/?goal=baseline&layout=doorway');
      await page.locator('#speed').selectOption('64');
      await page.locator('#targetX').fill('1.2'); await page.locator('#targetY').fill('0');
      await page.locator('#placeGoal').click(); // The wall hides the marker for the entire sweep.
      await page.waitForFunction(() => document.querySelector('#status').textContent === 'Marker unseen');
      const moves = parseInt(await page.locator('#steps').textContent());
      assert.ok(moves > 1);
      assert.equal(await page.locator('#historyBody tr').count(), moves);
      assert.equal(await page.locator('#memCount').textContent(), moves + ' moves');
      assert.equal(await resultRows.first().locator('td').nth(3).textContent(), 'Marker unseen');
      const turns = Number(await resultRows.first().locator('td').nth(5).textContent());
      await page.reload();
      assert.equal(await page.locator('#memCount').textContent(), moves + ' moves');
      const saved = await page.evaluate(k => JSON.parse(localStorage.getItem(k)), key);
      const pivot = saved.totals[2];
      assert.equal(pivot.count + (saved.totals[3]?.count ?? 0), turns);
      assert.ok(turns < moves && pivot.turn > 0);
      assert.equal(saved.totals.reduce((sum, stat) => sum + (stat?.count ?? 0), 0), moves);
      assert.equal(pivot.benefit, null); assert.equal(pivot.progressCount, 0);
      assert.match(await page.locator('#memoryStateLabel').textContent(), /Marker unseen/);
      console.log(JSON.stringify({searchTurns:turns, savedMoves:saved.moves, meanReward:pivot.meanReward}));
    }
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({url:url.href,first,second,lastApproach:moves,clearPersisted:true}));
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
