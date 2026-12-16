// Run with Playwright installed: node tests/owner_reference_mobile_browser.cjs
// Offline synthetic presentation fixture; never accesses owner records or APIs.
const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const assert = require('node:assert/strict');
(async () => {
  const css = execFileSync('python', ['-c', 'from scripts.owner_preday_forecast_ui import CSS; print(CSS)'], {encoding:'utf8'});
  const browser = await chromium.launch({headless:true});
  try {
    for (const width of [320, 375, 390, 430]) {
      const page = await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      await page.route('**/*', route => route.abort());
      await page.setContent('<meta name="viewport" content="width=device-width,initial-scale=1"><main><header class="arc-owner-brand"><div><strong>ARC RACE</strong><small>OWNER</small></div><svg class="arc-horse-mark"></svg><span>予想</span></header><section class="arc-primary-forecast"><div class="race-tabs">'+Array.from({length:12},(_,i)=>'<button>'+(i+1)+'R</button>').join('')+'</div><div class="card"><div class="bet">3連単フォーメーション</div></div><button id="fpFreezeAll">保存</button></section><nav class="arc-owner-bottom">'+['予想','WIN5','結果','設定'].map(x=>'<a>'+x+'</a>').join('')+'</nav></main>');
      await page.addStyleTag({content:css});
      const metrics = await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,targets:[...document.querySelectorAll('.race-tabs button,.arc-owner-bottom a,#fpFreezeAll')].map(e=>e.getBoundingClientRect().height)}));
      assert.ok(metrics.scroll <= metrics.width, 'horizontal overflow at '+width);
      assert.ok(metrics.targets.every(h=>h>=44), 'touch target too small at '+width);
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
