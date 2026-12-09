const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

// Read-only world switches. Use an isolated browser profile and a recognizable checkpoint.
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome', args:['--no-sandbox']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const url = 'http://localhost:18773/?goal=marker';
    await page.goto(url);
    await page.evaluate(async () => {
      const {newCameraPolicy} = await import('./camera-policy.mjs');
      const model = newCameraPolicy();
      model.moves = 731;
      localStorage.setItem('skala-camera-cem-v1-gazebo-rgb', JSON.stringify(model));
    });
    await page.reload();
    async function check(layout) {
      await page.waitForFunction(layout =>
        document.querySelector('#backend').value === 'gazebo' &&
        !document.querySelector('#scenario').disabled &&
        document.querySelector('#scenario').value === layout &&
        document.querySelector('#memCount').textContent === '731 moves', layout, {timeout:15000});
      assert.equal(new URL(page.url()).origin, new URL(url).origin);
      assert.equal(await page.locator('#goalMode').inputValue(), 'marker');
    }
    await check('open');
    for (const layout of ['doorway','offset','generated','open']) {
      await page.selectOption('#scenario', layout);
      await page.waitForURL(u => u.searchParams.get('layout') === layout);
      await check(layout);
      await page.reload();
      await check(layout);
    }
    assert.deepEqual(errors, []);
    console.log('Saved and generated Gazebo floors retained port 18773, marker mode and the same checkpoint through reload.');
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode = 1;});
