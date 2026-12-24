// Run with Playwright installed: node tests/owner_reference_mobile_browser.cjs
// Offline synthetic presentation fixture; never accesses owner records or APIs.
const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const screenshotDir = 'owner-mobile-screenshots';
fs.mkdirSync(screenshotDir, {recursive:true});
(async () => {
  const {html,css} = JSON.parse(execFileSync('python', ['-c', 'import json; from scripts.owner_preday_forecast_ui import HTML,CSS; print(json.dumps(dict(html=HTML,css=CSS)))'], {encoding:'utf8'}));
  const browser = await chromium.launch({headless:true});
  try {
    for (const width of [320, 375, 390, 430]) {
      const page = await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      await page.route('**/*', route => route.abort());
      await page.setContent(html);
      assert.deepEqual(await page.locator('.arc-owner-bottom a').allTextContents(), ['ホーム','予想','結果','設定']);
      assert.equal(await page.locator('.arc-owner-bottom a[aria-current=page]').textContent(), '予想');
      assert.equal(await page.locator('.arc-date-actions a[href="/owner-win5"]').count(), 1);
      assert.ok(await page.locator('.arc-horse-mark path').count() > 0);
      await page.evaluate(()=>{const tabs=document.querySelector('#fpRaceTabs');for(let i=1;i<=12;i++){const b=document.createElement('button');b.textContent=i+'R';tabs.append(b);}document.querySelector('#arcSaveArea').hidden=false;});
      await page.addStyleTag({content:css});
      const metrics = await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,raceRows:new Set([...document.querySelectorAll('#fpRaceTabs button')].map(e=>Math.round(e.getBoundingClientRect().top))).size,targets:[...document.querySelectorAll('.race-tabs button,.arc-owner-bottom a,#fpFreezeAll')].map(e=>e.getBoundingClientRect().height)}));
      assert.ok(metrics.scroll <= metrics.width, 'horizontal overflow at '+width);
      assert.equal(metrics.targets.length,17);
      assert.equal(metrics.raceRows,1,'1R–12R in a single row at '+width);
      assert.ok(metrics.targets.every(h=>h>=44), 'touch target too small at '+width);

      await page.screenshot({path:`${screenshotDir}/forecast-${width}.png`,fullPage:true});
      const settings = JSON.parse(execFileSync('python', ['-c', 'import json; from scripts.owner_gmail_setup_ui import HTML,CSS; print(json.dumps(dict(html=HTML,css=CSS)))'], {encoding:'utf8'}));
      await page.setContent(settings.html);
      await page.addStyleTag({content:settings.css});
      assert.deepEqual(await page.locator('.arc-owner-bottom a').allTextContents(), ['ホーム','予想','結果','設定']);
      assert.equal(await page.locator('.arc-owner-bottom a[aria-current=page]').textContent(), '設定');
      const settingsMetrics = await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,targets:[...document.querySelectorAll('.arc-owner-bottom a')].map(e=>e.getBoundingClientRect().height),position:getComputedStyle(document.querySelector('.arc-owner-bottom')).position}));
      assert.ok(settingsMetrics.scroll <= settingsMetrics.width, 'settings horizontal overflow at '+width);
      assert.equal(settingsMetrics.position,'fixed');
      assert.equal(settingsMetrics.targets.length,4);
      assert.ok(settingsMetrics.targets.every(h=>h>=44), 'settings touch target too small at '+width);
      // Render the actual private WSGI home with synthetic credentials, not a mock nav.
      const home = JSON.parse(execFileSync('python', ['-c', 'import sys,json; sys.path[:0]=["scripts","tests"]; from private_service import create_app; from test_private_service import SETTINGS,call; app=create_app(dict(SETTINGS,KEIBA_RENDER_PRIVATE_ONLY="1",KEIBA_RENDER_PREVIEW_ONLY="0")); print(json.dumps(dict(html=call(app,"/")["body"].decode(),css=call(app,"/app.css")["body"].decode())))'], {encoding:'utf8'}));
      await page.setContent(home.html);
      await page.addStyleTag({content:home.css});
      assert.deepEqual(await page.locator('.arc-owner-unified-nav a').allTextContents(), ['ホーム','予想','結果','設定']);
      assert.equal(await page.locator('.arc-owner-unified-nav a[aria-current=page]').textContent(), 'ホーム');
      const homeMetrics = await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,targets:[...document.querySelectorAll('.arc-owner-unified-nav a,.arc-owner-win5-shortcut')].map(e=>e.getBoundingClientRect().height),position:getComputedStyle(document.querySelector('.arc-owner-unified-nav')).position}));
      assert.ok(homeMetrics.scroll <= homeMetrics.width, 'home horizontal overflow at '+width);
      assert.equal(homeMetrics.position,'fixed');
      assert.equal(homeMetrics.targets.length,5);
      assert.ok(homeMetrics.targets.every(h=>h>=44), 'home touch target too small at '+width);

      // The actual result UI with an offline verified/awaiting fixture, not a screenshot.
      const resultPage = JSON.parse(execFileSync('python', ['-c', 'import json; from scripts.owner_100yen_review_ui import HTML,CSS,JS; print(json.dumps(dict(html=HTML,css=CSS,js=JS)))'], {encoding:'utf8'}));
      const review = JSON.parse(execFileSync('python', ['-c', `import json
from scripts.keiba_100yen_review import review_100yen
def p(track,race):
 return dict(date="2099-01-02",track=track,race=race,sourceKind="prestart-locked",actualPurchase=False,lockedAt="2099-01-01T20:00:00+09:00",scheduledOffAt="2099-01-02T10:00:00+09:00",trifectaTickets=[[1,2,3]])
def r(track,race,finish):
 return dict(date="2099-01-02",track=track,race=race,officialVerified=True,finish=finish,trifectaPer100Yen=12490,trioPer100Yen=1000)
print(json.dumps(review_100yen([p("阪神",1),p("阪神",2),p("阪神",3),p("京都",1)],[r("阪神",1,[1,2,3]),r("阪神",2,[4,8,2]),r("京都",1,[1,2,3])])))`], {encoding:'utf8'}));
      await page.setContent(resultPage.html);
      await page.addStyleTag({content:resultPage.css});
      await page.evaluate(review=>{
        window.fetch=async url=>({ok:true,json:async()=>url.startsWith('/api/owner-100yen-archived')?{available:true,archiveEnabled:true,review}:{available:false,archiveEnabled:false}});
      },review);
      await page.addScriptTag({content:resultPage.js});
      await page.evaluate(async()=>{document.getElementById('day').value='2099-01-02';await document.getElementById('load').onclick();});
      assert.equal(await page.locator('#summary .stat').count(),5);
      assert.equal(await page.locator('.arc-hero-horse').count(),1);
      assert.equal(await page.locator('.arc-review-admin .weekend-actions').count(),1);
      assert.deepEqual(await page.locator('.arc-paddock-row strong').allTextContents(),['未集計','未集計']);
      assert.equal(await page.locator('.arc-paddock-track[aria-hidden=true]').count(),2);
      const comparison=await page.locator('.arc-paddock-track').evaluateAll(nodes=>nodes.map(n=>({width:n.getBoundingClientRect().width,children:n.children.length})));
      assert.ok(comparison.every(n=>n.width>0&&n.children===0),'unknown comparison is visible but never plotted as a value');
      assert.ok(await page.locator('#day').evaluate(n=>n.getBoundingClientRect().height>=44));
      assert.ok(await page.locator('#load').evaluate(n=>n.getBoundingClientRect().height>=44));
      assert.deepEqual(await page.locator('#races thead th').allTextContents(),['R','確定着順','結果','収支']);
      assert.equal(await page.locator('#races tbody tr').count(),12);
      assert.equal(await page.locator('#races .arc-result-unrecorded').count(),9);
      assert.match(await page.locator('#races caption').textContent(),/開催有無は未確認/);
      assert.equal(await page.locator('#races td.arc-result-hit').count(),2);
      assert.equal(await page.locator('#races td.arc-result-miss').count(),2);
      assert.equal(await page.locator('#races tbody tr').nth(2).locator('td').nth(1).textContent(),'—');
      const resultMetrics=await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,targets:[...document.querySelectorAll('#arcResultTracks button,.arc-owner-bottom a')].map(e=>e.getBoundingClientRect().height)}));
      assert.ok(resultMetrics.scroll <= resultMetrics.width, 'result horizontal overflow at '+width);
      assert.ok(resultMetrics.targets.every(h=>h>=44),'result touch target too small at '+width);
      await page.getByRole('button',{name:'京都',exact:true}).click();
      assert.equal(await page.locator('#races tbody tr').count(),12);
      assert.equal(await page.locator('#races .arc-result-unrecorded').count(),11);
      assert.equal(await page.locator('#arcResultForecastLink').getAttribute('href'),'/owner-preday-forecast?date=2099-01-02&track='+encodeURIComponent('京都'));
      assert.equal(await page.locator('#arcResultCurrentLink').getAttribute('href'),'/owner-100yen-review?date=2099-01-02&track='+encodeURIComponent('京都'));
      await page.locator('#arcResultRace').selectOption('8');
      assert.equal(await page.locator('#races tbody tr[aria-current=true]').locator('td').first().textContent(),'8R');
      assert.equal(await page.locator('#arcResultForecastLink').getAttribute('href'),'/owner-preday-forecast?date=2099-01-02&track='+encodeURIComponent('京都')+'&race=8');
      assert.ok(await page.locator('#arcResultRace').evaluate(n=>n.getBoundingClientRect().height>=44));
      await page.getByRole('button',{name:'全場',exact:true}).click();
      assert.equal(await page.locator('#arcResultForecastLink').getAttribute('href'),'/owner-preday-forecast?date=2099-01-02');
      await page.getByRole('button',{name:'京都',exact:true}).click();
      await page.screenshot({path:`${screenshotDir}/results-${width}.png`,fullPage:true});
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
