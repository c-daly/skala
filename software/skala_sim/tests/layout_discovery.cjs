const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const live = process.argv.includes('--gazebo');
  const origin = 'http://localhost:' + (live ? '18774' : '18769');
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e=>errors.push(e.message));
    await page.route('**/camera-policy.mjs', async route => {
      const response = await route.fetch(), source = await response.text();
      const signature = 'export function cameraDecision(policy, features, previous, moves, draw = Math.random, floor, schedule, scan) {';
      assert.ok(source.includes(signature));
      await route.fulfill({response,body:source.replace(signature,signature +
        "\nif (['placement','target','truePose','pose'].some(k=>k in schedule)) throw Error('Marker location leaked to policy');")});
    });
    await page.route('**/scenarios.mjs', async route => {
      const response = await route.fetch(), source = await response.text();
      const signature = 'export function correctPoseFromScan(scenario, predicted, scan, offset = centered, previousPose = null) {';
      assert.ok(source.includes(signature));
      await route.fulfill({response,body:source.replace(signature,signature +
        "\nif (document.querySelector('#layoutKnowledge').value !== 'known') throw Error('Hidden layout used for localization');")});
    });
    await page.goto(origin + '/?goal=marker' + (live ? '' : '&layout=generated'));
    if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
    else await page.selectOption('#speed','32');
    for (const goal of ['marker','waypoint']) for (const sensor of ['lidar','camera']) {
      await page.selectOption('#goalMode', goal);
      await page.selectOption('#layoutKnowledge', sensor);
      await page.waitForFunction(()=>!document.querySelector('#layoutKnowledge').disabled);
      const cells = () => page.locator('#scanSummary').textContent();
      assert.match(await cells(), /0 occupied cells/);
      if (sensor === 'camera') {
        assert.ok(await page.locator('#camera').isVisible());
        assert.match(await page.locator('#cameraReading').textContent(), /Current view/);
      }
      await page.locator('#maxSteps').fill('4');
      await page.locator('#startEpsilon').fill('0');
      await page.locator('#targetX').fill('0'); await page.locator('#targetY').fill('1.2');
      await page.locator('#placeGoal').click();
      await page.waitForFunction(()=>document.querySelector('#status').textContent === 'Timed out' || !document.querySelector('#notice').hidden, null,{timeout:60000});
      assert.equal(await page.locator('#notice').textContent(), '');
      await page.waitForFunction(()=>!document.querySelector('#layoutKnowledge').disabled);
      const state = await cells();
      if (sensor === 'lidar') assert.match(state, /[1-9]\d* occupied cells/);
      else {
        assert.ok(await page.locator('#camera').isVisible());
        assert.match(await page.locator('#cameraReading').textContent(), /After move 4/);
        assert.match(state, /[1-9]\d* occupied cells|0 occupied cells.*Insufficient matching surfaces/);
      }
      assert.equal(await page.locator('#placedKey').isVisible(), goal === 'marker');
      if (goal === 'marker') {
        assert.match(await page.locator('#placedKey').textContent(), /0.00, 1.20/);
        const pixel = await page.locator('#floor').evaluate(canvas=>{
          const size = canvas.clientWidth, ratio = canvas.width / size;
          const scale = (size - 2*Math.max(22,size*.055))/6;
          return [...canvas.getContext('2d').getImageData(Math.round(canvas.width/2),
            Math.round((size/2-1.2*scale)*ratio),1,1).data].slice(0,3);
        });
        assert.deepEqual(pixel, [239,98,219]);
      }
      assert.match(await page.locator('#poseSource').textContent(), /odometry · no prior map/);
      console.log(JSON.stringify({backend:live?'gazebo':'kinematic', goal, sensor, state,
        moves:await page.locator('#trialMoves').textContent()}));
      if (live) await page.waitForFunction(async ()=>(await(await fetch('/api/gym/state')).json()).mode==='stopped');
    }
    for (const goal of ['waypoint','marker']) {
      await page.selectOption('#goalMode',goal);
      await page.selectOption('#layoutKnowledge','lidar');
      await page.locator('#maxSteps').fill('24');
      if (!live) await page.selectOption('#speed','4');
      await page.locator('#placeGoal').click();
      await page.waitForFunction(()=>document.querySelector('#trialMoves').textContent.includes('3 / 24'));
      await page.selectOption('#layoutKnowledge','camera');
      await page.waitForFunction(()=>document.querySelector('#cameraReading').textContent.includes('After move') &&
        document.querySelector('#scanSummary').textContent.startsWith('Camera') && !document.querySelector('#layoutKnowledge').disabled);
      assert.ok(await page.locator('#camera').isVisible());
      const switched = Number((await page.locator('#trialMoves').textContent()).match(/(\d+) \/ 24/)[1]);
      assert.ok(switched >= 3);
      await page.waitForFunction(n=>parseInt(document.querySelector('#cameraReading').textContent.match(/After move (\d+)/)?.[1]) > n,switched);
      assert.match(await page.locator('#scanKey').textContent(), /camera/);
      const summary = await page.locator('#scanSummary').textContent();
      assert.ok(Number(summary.match(/(\d+) current returns/)[1]) <= 7);
      assert.equal(await page.locator('#notice').textContent(), '');
      console.log(JSON.stringify({backend:live?'gazebo':'kinematic',goal,switch:'lidar to camera',move:switched,summary,
        preview:await page.locator('#cameraReading').textContent()}));
      await page.locator('#pause').click();
      if (live) await page.waitForFunction(async ()=>(await(await fetch('/api/gym/state')).json()).mode==='stopped',null,{timeout:90000});
    }
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
