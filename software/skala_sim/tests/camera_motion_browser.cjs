const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const live = process.argv.includes('--gazebo');
  const origin = 'http://localhost:' + (live ? '18774' : '18769');
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome', args:['--no-sandbox']});
  try {
    for (const goal of ['marker','baseline']) {
      const page = await browser.newPage();
      await page.goto(origin + '/?goal=' + goal);
      if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
      await page.evaluate(async ({live}) => {
        const {newCameraPolicy} = await import('./camera-policy.mjs');
        const model = newCameraPolicy();
        model.policy.fill(0); model.policy[6 + 2 * 7] = 1; // Fixed pivot for the camera test.
        localStorage.setItem('skala-camera-cem-v1-' + (live ? 'gazebo' : 'local') + '-rgb', JSON.stringify(model));
      }, {live});
      await page.reload();
      if (live) await page.waitForFunction(()=>document.querySelector('#backend').value === 'gazebo' && !document.querySelector('#backend').disabled);
      await page.locator('#learning').uncheck();
      await page.locator('#maxSteps').fill('3'); await page.locator('#startEpsilon').fill('0');
      const start = live ? (await (await fetch(origin + '/api/gym/state')).json()).pose : {x:0,y:0,heading:0};
      // Put the panel in view immediately, including for the baseline's driving phase.
      await page.locator('#targetX').fill((start.x + Math.cos(start.heading)).toFixed(3));
      await page.locator('#targetY').fill((start.y + Math.sin(start.heading)).toFixed(3));
      await page.evaluate(() => {
        window.testFrames = [];
        const caption = document.querySelector('#cameraReading'), canvas = document.querySelector('#camera');
        new MutationObserver(() => {
          if (!caption.textContent.includes('After move')) return;
          const {data} = canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height);
          let sum = 0;
          for (let i = 0; i < data.length; i += 4) sum = (Math.imul(sum, 31) + data[i] + data[i+1] + data[i+2]) >>> 0;
          window.testFrames.push({caption:caption.textContent, sum});
        }).observe(caption, {childList:true});
      });
      await page.locator('#placeGoal').click();
      await page.waitForFunction(()=>document.querySelector('#cameraReading').textContent.includes('After move 3') ||
        !document.querySelector('#notice').hidden, null, {timeout:45000});
      assert.equal(await page.locator('#notice').textContent(), '');
      if (live) await page.waitForFunction(async () => (await (await fetch('/api/gym/state')).json()).mode === 'stopped');
      const frames = await page.evaluate(()=>window.testFrames);
      assert.deepEqual(frames.map(f=>Number(f.caption.match(/After move (\d+)/)[1])), [0,1,2,3]);
      assert.ok(new Set(frames.map(f=>f.sum)).size > 1);
      if (goal === 'baseline') assert.match(await page.locator('#markerStatus').textContent(), /Marker sighted/);
      console.log(JSON.stringify({backend:live?'gazebo':'kinematic',goal,frames}));
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exitCode=1;});
