// Opt in on a disposable local Gazebo gym. No physical backend or network host is accepted.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const port = Number(process.argv[2]);
  assert(Number.isInteger(port) && port > 1024 && port < 65536, 'Specify a disposable Gazebo gym port');
  const base = 'http://127.0.0.1:' + port;
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome'});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:880}});
    page.setDefaultTimeout(9000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const read = async () => (await page.request.get(base + '/api/gym/controls')).json();
    const until = async check => {
      const deadline = Date.now() + 8000;
      let sample;
      while (Date.now() < deadline) {
        sample = await read();
        if (check(sample)) return sample;
        await page.waitForTimeout(60);
      }
      assert.fail('Timed out on ' + check + ' with ' + JSON.stringify(sample));
    };
    await page.goto(base);
    await page.click('#controlsLink');
    const stopped = s => s.mode === 'stopped' && !s.running && s.ready &&
      s.velocity.every(v => Math.abs(v) < .002);
    await page.waitForSelector('#cameraState.live');
    await until(stopped);
    const claim = async () => {
      await page.getByRole('button', {name:'Take control'}).waitFor();
      await page.click('#claim:enabled');
      await page.waitForSelector('#left_track:enabled');
    };
    const adjust = async (axis, value) => {
      const field = page.locator('#' + axis + '-value');
      await field.fill(String(value));
      await field.press('Enter');
    };
    const drive = async () => {
      await adjust('left_track', .04);
      await adjust('right_track', .09);
      await page.click('#go');
      return until(s => s.velocity[0] > .03 && s.velocity[1] > .08);
    };
    const post = (name, data) => page.request.post(base + '/api/gym/' + name, {data});
    // Give a poll the chance to see the old idle state during a slow claim.
    // If issued, deliver its response only after the session is granted.
    let starting = false;
    const idle = await read();
    let deliver;
    const completed = new Promise(resolve => { deliver = resolve; });
    await page.route('**/api/gym/start', async route => {
      starting = true;
      await page.waitForTimeout(350);
      starting = false;
      await route.continue();
    }, {times:1});
    const delayIdle = async route => {
      if (!starting) return route.continue();
      await completed;
      await route.fulfill({json:idle});
    };
    await page.route('**/api/gym/controls', delayIdle);
    const token = page.waitForResponse(r => r.url().endsWith('/api/gym/start'));
    try {
      await claim();
    } finally {
      deliver();
    }
    await page.waitForTimeout(300);
    await page.unroute('**/api/gym/controls', delayIdle);
    if (!await page.locator('#left_track').isEnabled()) {
      await post('stop', {session:(await (await token).json()).session});
      assert.fail('stale poll lost the new session');
    }
    const rival = await page.request.post(base + '/api/gym/start', {data:{control:'direct'}});
    assert.equal(rival.status(),409);
    await adjust('left_track', -.22);
    await adjust('right_track', .22);
    await page.click('#go');
    await page.waitForSelector('#notice.error');
    assert.equal((await read()).sequence,0);
    await page.click('#center');
    await until(s => s.sequence === 1 && s.position.every(n => Math.abs(n) < .01));
    const initial = await drive();
    await adjust('camera_pan', 10);
    await adjust('camera_tilt', -7);
    const aiming = await until(s => Math.abs(s.position[0] - .17) < .02 && Math.abs(s.position[1] + .12) < .02);
    assert(aiming.remaining_s < initial.remaining_s);
    assert(aiming.velocity[0] > .03);
    await page.click('#zero');
    await until(s => s.running && !s.remaining_s && Math.abs(s.velocity[0]) < .002);
    await drive();
    await page.keyboard.press('Escape');
    await until(stopped);
    // The ordinary marker calculations assume the neutral camera pose.
    const pulse = await (await post('start', {})).json();
    assert(pulse.session);
    try {
      assert((await read()).position.every(n => Math.abs(n) < .005), 'off-axis camera in pulse mode');
    } finally {
      await post('stop', {session:pulse.session});
    }
    await until(stopped);
    await claim();
    await drive();
    await page.evaluate(() => window.dispatchEvent(new Event('blur')));
    await until(stopped);
    await claim();
    await drive();
    await until(stopped); // UI polling and the camera feed cannot sustain travel.
    await page.waitForSelector('#left_track:disabled');
    await claim();
    await drive();
    await page.click('#brake');
    await until(stopped);
    // Hide an entire release and re-acquisition between two polls. The previous
    // operator must immediately lose the controls on seeing the new lease.
    const granted = page.waitForResponse(r => r.url().endsWith('/api/gym/start'));
    await claim();
    const first = await (await granted).json();
    let resume;
    const blocked = new Promise(resolve => { resume = resolve; });
    const pending = page.waitForRequest(r => r.url().endsWith('/api/gym/controls'));
    await page.route('**/api/gym/controls', async route => { await blocked; await route.continue(); });
    await pending;
    assert((await post('stop', {session:first.session})).ok());
    const second = await (await post('start', {control:'direct'})).json();
    try {
      assert(second.session && second.session !== first.session);
      resume();
      await page.waitForSelector('#left_track:disabled');
      await page.getByText('Another operator', {exact:true}).waitFor();
      assert.equal((await read()).running, true);
    } finally {
      resume();
      if (second.session) await post('stop', {session:second.session});
    }
    for (const width of [320, 390, 820, 1024, 1360]) {
      await page.setViewportSize({width,height:850});
      assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
    }
    assert.deepEqual(errors, []);
    console.log('Measured motion, camera, exclusive control, limits, zero, expiry, blur, Escape, stop and responsive layout passed.');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
