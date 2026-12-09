const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
(async () => {
  const url = new URL(process.argv[2] || 'http://localhost:18769/?goal=marker');
  assert.ok(['127.0.0.1','localhost'].includes(url.hostname) && ['18769','18774','18775'].includes(url.port));
  const live = url.port !== '18769';
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome', args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/locate.mjs', route => route.fulfill({contentType:'text/javascript',
      body:'export function locateMarker() { throw new Error("Programmed detector entered the learned policy"); }'}));
    await page.goto(url.href);
    if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
    await page.waitForFunction(()=>document.querySelector('#practice').textContent === 'Train camera policy');
    await page.locator('#practice').click();
    await page.waitForFunction(()=>document.querySelector('#cameraStats').textContent.includes('6 generations') && !document.querySelector('#practice').disabled, null, {timeout:180000});
    const training = await page.locator('#memoryNote').textContent();
    await page.reload();
    if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
    await page.waitForFunction(()=>document.querySelector('#cameraStats').textContent.includes('6 generations'));
    const saved = await page.locator('#memCount').textContent();
    const start = live ? (await (await fetch(url.origin+'/api/gym/state')).json()).pose : {x:0,y:0,heading:0};
    await page.locator('#learning').uncheck();
    if (!live) await page.locator('#speed').selectOption('64');
    await page.locator('#targetX').fill('0.6'); await page.locator('#targetY').fill('0.9');
    await page.locator('#placeGoal').click();
    await page.waitForFunction(()=>['Arrived','Timed out'].includes(document.querySelector('#status').textContent) || !document.querySelector('#notice').hidden,null,{timeout:300000});
    const result = await page.locator('#resultsBody tr').first().allTextContents();
    console.log(JSON.stringify({backend:live?'gazebo':'kinematic',start,training,saved,result,notice:await page.locator('#notice').textContent(),errors}));
    assert.equal(result.length,1); assert.ok(result[0].includes('Learned marker'));
    assert.equal(await page.locator('#memCount').textContent(), saved);
    assert.ok((await page.locator('#historyBody').textContent()).includes('Camera frame'));
    const history = page.locator('#historyBody tr');
    const actions = await history.locator('td:nth-child(3)').allTextContents();
    const explored = actions.filter(label => label.includes('ε exploration')).length;
    const stats = await page.locator('#explorationStats').textContent();
    assert.ok(stats.includes(explored + ' of ' + actions.length + ' moves exploring'));
    assert.ok(actions[0].includes(await page.locator('#actionSource').textContent()));
    assert.deepEqual(errors,[]);
    page.once('dialog', dialog=>dialog.accept()); await page.locator('#clearMemory').click();
    await page.reload();
    await page.waitForFunction(()=>document.querySelector('#cameraStats').textContent.includes('0 generations'));
    assert.equal(await page.locator('#memCount').textContent(),'0 moves');
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1});
