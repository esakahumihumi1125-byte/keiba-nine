// Run with Playwright installed: node tests/owner_reference_mobile_browser.cjs
// Offline synthetic presentation fixture; never accesses owner records or APIs.
const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const assert = require('node:assert/strict');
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
      const metrics = await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,targets:[...document.querySelectorAll('.race-tabs button,.arc-owner-bottom a,#fpFreezeAll')].map(e=>e.getBoundingClientRect().height)}));
      assert.ok(metrics.scroll <= metrics.width, 'horizontal overflow at '+width);
      assert.equal(metrics.targets.length,17);
      assert.ok(metrics.targets.every(h=>h>=44), 'touch target too small at '+width);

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
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
