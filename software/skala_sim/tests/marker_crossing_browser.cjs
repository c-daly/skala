const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const live = process.argv.includes('--gazebo'), origin = 'http://localhost:'+(live?'18774':'18769');
  async function post(path, body) {
    const r = await fetch(origin+'/api/gym/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    assert.ok(r.ok);
    return r.json();
  }
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',args:['--no-sandbox']});
  try {
    for (const goal of ['marker','baseline']) for (const [x,y,status,steps] of [
      [.05,.116,'Arrived',1], [.05,.135,'Timed out',1], [0,0,'Arrived',0]]) {
      if (live) {
        const {session}=await post('start',{});
        try { await post('configure',{session,reset:true}); } finally { await post('stop',{session}); }
      }
      const page = await browser.newPage();
      await page.addInitScript(()=>{ Math.random=()=>0; }); // Select one straight forward pulse.
      await page.goto(origin+'/?goal='+goal);
      if (live) await page.waitForFunction(()=>document.querySelector('#backend').value==='gazebo'&&!document.querySelector('#backend').disabled);
      await page.selectOption('#layoutKnowledge','lidar');
      await page.locator('#learning').uncheck();
      await page.locator('#startEpsilon').fill('100'); await page.locator('#maxSteps').fill('1');
      await page.locator('#targetX').fill(String(x)); await page.locator('#targetY').fill(String(y));
      await page.locator('#placeGoal').click();
      await page.waitForFunction(()=>['Arrived','Timed out'].includes(document.querySelector('#status').textContent)||!document.querySelector('#notice').hidden);
      assert.equal(await page.locator('#notice').textContent(),'');
      assert.equal(await page.locator('#status').textContent(),status);
      assert.equal(await page.locator('#trialMoves').textContent(),'Trial moves · '+steps+' / 1');
      assert.equal(await page.locator('#pathKey').textContent(),'Actual robot path');
      assert.equal(await page.locator('#resultsBody tr').count(),1);
      if (live) await page.waitForFunction(async ()=>(await(await fetch('/api/gym/state')).json()).mode==='stopped');
      console.log(JSON.stringify({backend:live?'gazebo':'kinematic',goal,x,y,status,steps}));
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
