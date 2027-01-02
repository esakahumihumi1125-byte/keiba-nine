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
  // Fetch real authenticated WSGI responses, including the actual CSP and PNG.
  // setContent alone does not enforce production response headers.
  const delivered=JSON.parse(execFileSync('python',['-c',`import base64,json,sys
sys.path[:0]=["scripts","tests"]
from private_service import create_app
from test_private_service import SETTINGS,call
app=create_app(dict(SETTINGS,KEIBA_RENDER_PRIVATE_ONLY="1",KEIBA_RENDER_PREVIEW_ONLY="0"))
pages={}
for path in ("/","/owner-preday-forecast","/owner-100yen-review","/owner-win5"):
 p=call(app,path)
 assert p["status"]=="200 OK"
 pages[path]={"html":p["body"].decode(),"csp":p["headers"]["Content-Security-Policy"]}
asset=call(app,"/owner-brand-horse.png")
assert asset["status"]=="200 OK" and asset["headers"]["Content-Type"]=="image/png"
login=call(app,"/login",auth="")
login_css=call(app,"/login.css",auth="")
login_png=call(app,"/login-brand-horse-20261231.png",auth="")
assert login["status"]==login_css["status"]==login_png["status"]=="200 OK"
assert login_png["body"]==asset["body"]
print(json.dumps(dict(pages=pages,png=base64.b64encode(asset["body"]).decode(),login=dict(html=login["body"].decode(),css=login_css["body"].decode(),csp=login["headers"]["Content-Security-Policy"]))))`],{encoding:'utf8'}));
  const fixtureOrigin='https://arc-owner-fixture.invalid';
  const logoPath='/owner-brand-horse.png';
  const fulfillLogo=route=>route.fulfill({status:200,contentType:'image/png',body:Buffer.from(delivered.png,'base64')});
  const fixtureRoute=(route,body)=>{
    const url=new URL(route.request().url());
    if(url.origin!==fixtureOrigin)return route.abort();
    if(url.pathname===logoPath)return fulfillLogo(route);
    if(route.request().isNavigationRequest())return route.fulfill({status:200,contentType:'text/html',body});
    return route.abort();
  };
  const browser = await chromium.launch({headless:true});
  try {
    // Real production CSP test: do not inject CSS or JS and do not bypass CSP.
    const cspPage=await browser.newPage({viewport:{width:390,height:844},isMobile:true});
    await cspPage.route('**/*',route=>{
      const url=new URL(route.request().url());
      if(url.origin!==fixtureOrigin)return route.abort();
      if(url.pathname===logoPath)return fulfillLogo(route);
      const p=delivered.pages[url.pathname];
      if(p&&route.request().isNavigationRequest())return route.fulfill({
        status:200,contentType:'text/html; charset=utf-8',
        headers:{'Content-Security-Policy':p.csp},body:p.html});
      return route.abort();
    });
    for(const path of Object.keys(delivered.pages)){
      await cspPage.goto(fixtureOrigin+path);
      const imgs=cspPage.locator('img.arc-horse-mark,img.arc-brand-mark,img.arc-hero-horse');
      assert.ok(await imgs.count()>0,'horse is present at '+path);
      for(const img of await imgs.all()){
        assert.equal(await img.getAttribute('src'),logoPath);
        assert.equal(await img.evaluate(async el=>{await el.decode();return el.naturalWidth}),280,'CSP permits actual PNG at '+path);
      }
    }
    await cspPage.close();
    for (const width of [320, 375, 390, 430]) {
      // The actual unauthenticated sign-in HTML, CSS, CSP, and fixed PNG.
      const loginPage=await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      await loginPage.route('**/*',route=>{
        const url=new URL(route.request().url());
        if(url.origin!==fixtureOrigin)return route.abort();
        if(url.pathname==='/login-brand-horse-20261231.png')return fulfillLogo(route);
        if(url.pathname==='/login.css')return route.fulfill({status:200,contentType:'text/css; charset=utf-8',body:delivered.login.css});
        if(url.pathname==='/login'&&route.request().isNavigationRequest())return route.fulfill({
          status:200,contentType:'text/html; charset=utf-8',
          headers:{'Content-Security-Policy':delivered.login.csp},body:delivered.login.html});
        return route.abort();
      });
      await loginPage.goto(fixtureOrigin+'/login');
      const loginHorse=loginPage.locator('img.arc-brand-mark');
      assert.equal(await loginHorse.getAttribute('src'),'/login-brand-horse-20261231.png');
      assert.equal(await loginHorse.evaluate(async img=>{await img.decode();return img.naturalWidth}),280);
      assert.equal(await loginPage.locator('.arc-brand h1').textContent(),'ARC RACE');
      assert.equal(await loginPage.locator('.arc-brand-owner').textContent(),'OWNER');
      const loginMetrics=await loginPage.evaluate(()=>{
        const header=document.querySelector('.arc-brand').getBoundingClientRect();
        const title=document.querySelector('.arc-brand h1');
        const range=document.createRange();range.selectNodeContents(title);
        const word=range.getBoundingClientRect();
        const horse=document.querySelector('img.arc-brand-mark').getBoundingClientRect();
        return {width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,
          fits:word.left>=header.left&&word.right<=horse.left+1&&horse.right<=header.right+1,
          controls:[...document.querySelectorAll('input:not([type=hidden]),button')].map(e=>e.getBoundingClientRect().height)};
      });
      assert.ok(loginMetrics.scroll<=loginMetrics.width&&loginMetrics.fits,'login brand fits at '+width);
      assert.ok(loginMetrics.controls.length===3&&loginMetrics.controls.every(h=>h>=44),'login controls remain usable');
      await loginPage.screenshot({path:`${screenshotDir}/login-${width}.png`,fullPage:true});
      await loginPage.close();
      const page = await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      await page.route('**/*', route => fixtureRoute(route,html));
      await page.goto(fixtureOrigin+'/owner-preday-forecast');
      assert.deepEqual(await page.locator('.arc-owner-bottom a').allTextContents(), ['ホーム','予想','結果','設定']);
      assert.equal(await page.locator('.arc-owner-bottom a[aria-current=page]').textContent(), '予想');
      assert.equal(await page.locator('.arc-date-actions a[href="/owner-win5"]').count(), 1);
      const ownerHorse = await page.locator('img.arc-horse-mark').getAttribute('src');
      assert.equal(ownerHorse,logoPath);
      assert.equal(await page.locator('img.arc-horse-mark').evaluate(async img=>{await img.decode();return img.naturalWidth}),280);
      await page.evaluate(()=>{const tabs=document.querySelector('#fpRaceTabs');for(let i=1;i<=12;i++){const b=document.createElement('button');b.textContent=i+'R';tabs.append(b);}document.querySelector('#arcSaveArea').hidden=false;});
      await page.addStyleTag({content:css});
      const metrics = await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,raceRows:new Set([...document.querySelectorAll('#fpRaceTabs button')].map(e=>Math.round(e.getBoundingClientRect().top))).size,targets:[...document.querySelectorAll('.race-tabs button,.arc-owner-bottom a,#fpFreezeAll')].map(e=>e.getBoundingClientRect().height)}));
      assert.ok(metrics.scroll <= metrics.width, 'horizontal overflow at '+width);
      assert.equal(metrics.targets.length,17);
      assert.equal(metrics.raceRows,1,'1R–12R in a single row at '+width);
      assert.ok(metrics.targets.every(h=>h>=44), 'touch target too small at '+width);

      await page.screenshot({path:`${screenshotDir}/forecast-${width}.png`,fullPage:true});
      // Load the actual JS with an offline, validated preday mark fixture.
      // Browser check includes the real candidate table and formation, not only empty tabs.
      const markPage = await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      const day='2026-11-07';
      const markRows=['東京','京都'].flatMap(track=>Array.from({length:12},(_,i)=>({
        track,race:i+1,field:9,time:'12:00',receivedAt:'2026-11-06T06:30:00.000Z',
        referenceAvailable:true,status:'prestart_reference',
        preview:{first:[2,4],second:[2,4,5,1,3,6],third:[2,4,5,1,3,6],points:40,
          referenceOnly:true,formalScoreReady:false,actualPurchase:false}})));
      // Synthetic double-digit candidates on 1R reproduce the iPhone layout bug.
      // Keep the separate 11R score/color fixture unchanged.
      Object.assign(markRows[0],{field:18,preview:{...markRows[0].preview,
        first:[12,18],second:[12,18,10,1,3,7],third:[12,18,10,1,3,7]}});
      // Distinct score bands on the 12R fixture, sorted by horse number in the source.
      markRows[11].predayIndex={method:'preday-rating-midrank-percentile-v1',horses:[
        {number:1,index:69},{number:2,index:90},{number:3,index:59},
        {number:4,index:89},{number:5,index:79},{number:6,index:49}]};
      const markData={configured:true,available:true,reference:{
        schema:'arc-owner-preday-mark-reference-v1',date:day,sourceKind:'owner-private-preday-mark-reference',
        available:true,raceCount:24,venueCount:2,races:markRows,referenceCount:24,previewCount:24,
        referenceOnly:true,formalScoreReady:false,actualPurchase:false,existingReceiptsChanged:false,
        officialJraVerified:false,predictionReady:false,newJrdbApiRequests:0}};
      await markPage.route('**/*',route=>fixtureRoute(route,html));
      await markPage.goto('https://arc-owner-fixture.invalid/owner-preday-forecast?date='+day);
      await markPage.addStyleTag({content:css});
      const scoredRace={track:'東京',race:11,time:'12:00',field:9,factors:['training','pace'],
        maximum:44.76,materialCoverage:{pedigree:9,draw_weight:7},horses:Array.from({length:9},(_,i)=>({number:i+1,points:10+i}))};
      const scoreDoc={version:'owner-score-reference-1',policyVersion:'owner-100-normalized-20261224-v1',
        date:day,researchOnly:true,formalScoreReady:false,officialJraVerified:false,
        actualPurchase:false,newProviderRequests:0,available:true,
        preday:{capturedAt:'2026-11-06T06:30:00.000Z',races:[scoredRace]},
        daytime:{capturedAt:'2026-11-07T00:40:00.000Z',races:[
          {...scoredRace,materialCoverage:{pedigree:8,draw_weight:9},horses:scoredRace.horses.map(h=>({...h,points:h.points+2}))}]}};
      const prestartDoc={version:'owner-prestart-material-reference-1',date:day,capturedAt:day+'T09:55:00+09:00',
        raceCount:1,races:[{track:'東京',race:11,time:'12:00',field:9,
          counts:{matchedRows:9,bodyWeight:9,weightChange:8,paddock:9,bodyState:0}}],
        researchOnly:true,sourceTimestampVerified:false,officialJraVerified:false,formalScoreReady:false,
        actualPurchase:false,newProviderRequests:0};
      await markPage.evaluate(({markData,scoreDoc,prestartDoc})=>{
        const RealDate=Date;
        window.Date=class extends RealDate {
          constructor(...args){super(...(args.length?args:['2026-11-07T01:00:00Z']));}
          static now(){return RealDate.parse('2026-11-07T01:00:00Z');}
        };
        window.oddsCalls=0;
        window.fetch=async url=>{
          if(url.startsWith('/api/jra/selected-race-card-link?')){
            window.oddsCalls++;
            return {ok:true,json:async()=>({version:'owner-jra-race-link-resolver-1',date:markData.reference.date,track:'東京',race:12,officialLinkFound:true,
              officialRacecardUrl:'https://www.jra.go.jp/JRADB/accessD.html?CNAME=synthetic-test'})};
          }
          if(url.startsWith('/api/jra/selected-race-win-odds?')){
            window.oddsCalls++;
            return {ok:true,json:async()=>({version:'owner-jra-win-odds-v1',date:markData.reference.date,track:'東京',race:12,readAt:'10:00',
              displayOnly:true,officialFreshnessVerified:false,odds:[{number:2,odds:'3.2'},{number:4,odds:'12.3'}]})};
          }
          return {ok:true,json:async()=>url.startsWith('/api/owner-preday-forecast')
          ?{available:false,forecast:null,predayMarkReferenceEnabled:true,predayMailCalendarEnabled:false,scoreReferenceEnabled:true,prestartMaterialReference:prestartDoc}
          :url.startsWith('/api/owner-score-reference?')?scoreDoc
          :url.startsWith('/api/owner-preday-mark-reference?')?markData:{available:false}};};
      },{markData,scoreDoc,prestartDoc});
      const forecastJS=execFileSync('python',['-c','from scripts.owner_preday_forecast_ui import JS; print(JS)'],{encoding:'utf8'});
      await markPage.addScriptTag({content:forecastJS});
      await markPage.locator('.arc-mark-rank').waitFor({timeout:10000});
      const markMetrics=await markPage.evaluate(()=>({
        width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,
        raceRows:new Set([...document.querySelectorAll('#fpMarkRaces button')].map(e=>Math.round(e.getBoundingClientRect().top))).size,
        targets:[...document.querySelectorAll('#fpMarkRaces button')].map(e=>e.getBoundingClientRect().height)}));
      assert.ok(markMetrics.scroll<=markMetrics.width,'mark-reference horizontal overflow at '+width);
      const progress=markPage.locator('#fpMarkCard .arc-race-progress');
      assert.equal(await progress.count(),1,'per-race source status rendered');
      assert.deepEqual(await progress.locator(':scope > span').allTextContents(),
        ['想確：未確認','前情：確認済','直前：未確認','固定記録：未確認']);
      assert.ok(await progress.evaluate(el=>{
        const card=el.closest('article').getBoundingClientRect(),box=el.getBoundingClientRect();
        const badges=[...el.children];
        return box.left>=card.left-1&&box.right<=card.right+1&&badges.length===4&&
          badges.every(b=>{const r=b.getBoundingClientRect();return r.width>0&&r.left>=box.left-1&&
            r.right<=box.right+1&&b.scrollWidth<=b.clientWidth+1;});
      }),'source status must fit race card at '+width);
      assert.equal(markMetrics.raceRows,1);
      assert.ok(await markPage.locator('#fpMarkPanel').evaluate(p=>Boolean(p.compareDocumentPosition(document.querySelector('#fpArchiveDisplay')) & Node.DOCUMENT_POSITION_FOLLOWING)), 'current candidates appear before the research archive');
      assert.equal(markMetrics.targets.length,12);
      assert.ok(markMetrics.targets.every(h=>h>=44));
      const digitMetrics=await markPage.locator('#fpMarkCard .arc-horse-number').evaluateAll(nodes=>nodes.map(el=>{
        const box=el.getBoundingClientRect(),range=document.createRange();
        range.selectNodeContents(el);
        const rects=[...range.getClientRects()],td=el.closest('td'),cell=td?.getBoundingClientRect();
        const style=getComputedStyle(el);
        return {text:el.textContent,lines:rects.length,boxHeight:box.height,ranking:!!td,
          noWrap:style.whiteSpace==='nowrap',fits:rects.every(r=>r.left>=box.left-1&&r.right<=box.right+1&&r.top>=box.top-1&&r.bottom<=box.bottom+1),
          inCell:!cell||(box.left>=cell.left-1&&box.right<=cell.right+1)};
      }));
      assert.ok(digitMetrics.some(c=>c.ranking&&c.text==='12'),'two-digit rank fixture');
      assert.ok(digitMetrics.some(c=>!c.ranking&&c.text==='18'),'two-digit formation fixture');
      assert.ok(digitMetrics.every(c=>c.lines===1&&c.noWrap&&c.fits&&c.inCell),'horse numbers stay on one horizontal line at '+width);
      const rankHeights=digitMetrics.filter(c=>c.ranking).map(c=>Math.round(c.boxHeight));
      assert.equal(new Set(rankHeights).size,1,'same chip height for one and two digits at '+width);
      await markPage.screenshot({path:`${screenshotDir}/forecast-double-digit-${width}.png`,fullPage:true});
      await markPage.locator('#fpMarkRaces button').nth(10).click();
      assert.match(await markPage.locator('.arc-mark-race-heading').textContent(),/11R/);
      await markPage.locator('.arc-score-reference-note').waitFor({timeout:10000});
      assert.deepEqual(await markPage.locator('.arc-mark-rank tbody tr').first().locator('td').allTextContents(),['1着','2','本命','11.0','13.0','+2.0']);
      assert.match(await markPage.locator('.arc-score-reference-note').textContent(),/44.8点分/);
      const readiness=markPage.locator('#fpFactorReadiness');
      assert.match(await readiness.locator('summary').textContent(),/1Rに参考点/);
      await readiness.locator('summary').click();
      assert.equal(await readiness.locator('table').nth(0).locator('tbody tr').count(),10);
      assert.equal(await readiness.locator('table').nth(1).locator('tbody tr').count(),3);
      assert.equal(await readiness.locator('table').nth(2).locator('tbody tr').count(),4);
      assert.match(await readiness.locator('table').nth(2).textContent(),/馬体重.*1\/1R・9\/9頭/);
      assert.match(await readiness.locator('table').nth(1).textContent(),/血統.*1\/1R・9\/9頭.*0\/1R・8\/9頭/);
      assert.match(await readiness.textContent(),/血統.*資料未対応/);
      assert.ok(await markPage.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'expanded readiness overflow at '+width);
      await readiness.locator('summary').click();
      const prestart=markPage.locator('.arc-prestart-material');
      assert.match(await prestart.locator('summary').textContent(),/9\/9頭/);
      await prestart.locator('summary').click();
      assert.match(await prestart.textContent(),/前走からの増減.*8\/9頭/);
      assert.ok(await markPage.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'expanded prestart material overflow at '+width);
      await prestart.locator('summary').click();
      const audit=markPage.locator('.arc-score-audit');
      assert.equal(await audit.getAttribute('open'),null);
      await audit.locator('summary').click();
      assert.equal(await audit.locator('table').nth(0).locator('tbody tr').count(),10);
      assert.equal(await audit.locator('table').nth(1).locator('tbody tr').count(),9);
      assert.equal(await audit.locator('table').nth(2).locator('tbody tr').count(),9,'theoretical ranges for all horses');
      assert.match(await audit.locator('table').nth(3).textContent(),/血統.*9\/9頭.*8\/9頭/);
      assert.match(await audit.textContent(),/血統.*未評価/);
      assert.ok(await markPage.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'expanded score audit overflow at '+width);
      await audit.locator('summary').click();
      assert.ok(await markPage.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'score reference overflow at '+width);
      assert.match(await markPage.locator('.arc-mark-bet').textContent(),/40点.*4,000円/);
      for(const [number,frame,background] of [[2,2,'rgb(16, 20, 26)'],[4,4,'rgb(20, 92, 202)'],[5,5,'rgb(255, 212, 71)'],[1,1,'rgb(241, 245, 249)'],[3,3,'rgb(201, 29, 52)'],[6,6,'rgb(21, 126, 57)']]){
        const chips=markPage.locator('#fpMarkCard .arc-frame-'+frame).filter({hasText:new RegExp('^'+number+'$')});
        assert.ok(await chips.count()>=3,'same frame in ranking and formation');
        const colors=await chips.evaluateAll(items=>items.map(el=>getComputedStyle(el).backgroundColor));
        assert.ok(colors.every(color=>color===background),'actual frame color '+frame);
      }
      await markPage.screenshot({path:`${screenshotDir}/forecast-mark-${width}.png`,fullPage:true});
      await markPage.locator('#fpMarkRaces button').nth(11).click();
      assert.deepEqual(await markPage.locator('.arc-mail-grade').allTextContents(), ['S','A','B','C','D','E']);
      for(const grade of ['s','a','b','c','d','e'])assert.equal(await markPage.locator('.arc-mail-grade-'+grade).count(),1);
      assert.match(await markPage.locator('.arc-score-reference-note').textContent(),/C：60〜69／D：50〜59／E：49以下/);
      assert.match(await markPage.locator('.arc-mark-bet').textContent(),/40点.*4,000円/);
      const adaptiveCard=markPage.locator('.arc-adaptive-formation');
      assert.match(await adaptiveCard.textContent(),/2頭軸.*24点.*2,400円/);
      assert.equal(await markPage.locator('.arc-original-mail-formation').getAttribute('open'),null);
      assert.match(await adaptiveCard.textContent(),/発走前に固定された変更案のみ結果の参考比較対象/);
      assert.ok(await markPage.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'six grade layout at '+width);
      assert.equal(await markPage.evaluate(()=>window.oddsCalls),0,'no automatic odds requests');
      const beforeOdds=await markPage.locator('.arc-mark-bet').textContent();
      await markPage.getByRole('button',{name:'単勝オッズを確認（JRA）'}).click();
      await markPage.locator('.arc-win-odds-grid').waitFor({timeout:10000});
      assert.match(await markPage.locator('.arc-win-odds-grid').textContent(),/2番 3.2倍/);
      assert.match(await markPage.locator('.arc-win-odds-grid').textContent(),/4番 12.3倍/);
      assert.equal(await markPage.locator('.arc-mark-bet').textContent(),beforeOdds,'odds never modify formation');
      assert.equal(await markPage.evaluate(()=>window.oddsCalls),2);
      await markPage.locator('#fpMarkRaces button').nth(10).click();
      assert.equal(await markPage.locator('.arc-win-odds-grid').count(),0,'no cross-race odds');
      assert.ok(await markPage.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));
      await markPage.close();
      // Actual staged JS with synthetic Japanese candidate names, before horse numbers exist.
      const earlyPage=await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      const earlyNames=['テストカヴァリエール','テストヤブ','テストダイヤノット','テストトライアンフ','テストマイネル','テスト・アルリフラ'];
      const calendarData={configured:true,available:true,calendar:{
        schema:'arc-owner-sokaku-calendar-v1',date:day,sourceKind:'owner-private-sokaku-calendar',
        available:true,raceCount:24,venueCount:2,preparationOnly:true,actualPurchase:false,
        predictionReady:false,officialJraVerified:false,existingReceiptsChanged:false,newJrdbApiRequests:0,
        races:markRows.map(r=>({track:r.track,race:r.race,field:r.field,
          time:String(9+Math.floor((r.race-1)/2)).padStart(2,'0')+':'+((r.race-1)%2?'30':'00'),
          receivedAt:r.receivedAt,surface:'芝',distance:1600}))}};
      const stageData={available:true,stage:{schema:'arc-owner-stage-forecast-v1',date:day,
        early:[{track:'東京',race:5,time:'11:00',field:9,receivedAt:'2026-11-06T06:30:00.000Z',
          formation:{first:earlyNames.slice(0,2),second:earlyNames,third:earlyNames,points:40}}],
        final:[],earlyCount:1,finalCount:0,referenceOnly:true,formalScoreReady:false,
        officialJraVerified:false,actualPurchase:false,existingReceiptsChanged:false,newJrdbApiRequests:0}};
      await earlyPage.route('**/*',route=>fixtureRoute(route,html));
      await earlyPage.goto(fixtureOrigin+'/owner-preday-forecast?date='+day);
      await earlyPage.addStyleTag({content:css});
      await earlyPage.evaluate(({calendarData,stageData})=>{
        const RealDate=Date;
        window.Date=class extends RealDate {
          constructor(...args){super(...(args.length?args:['2026-11-07T01:55:00Z']));}
          static now(){return RealDate.parse('2026-11-07T01:55:00Z');}
        };
        window.fetch=async url=>({ok:!url.startsWith('/api/owner-preday-mark-reference?'),json:async()=>url.startsWith('/api/owner-preday-forecast')
          ?{available:false,forecast:null,predayMarkReferenceEnabled:true,sokakuCalendarEnabled:true,stageForecastEnabled:true}
          :url.startsWith('/api/owner-sokaku-calendar?')?calendarData
          :url.startsWith('/api/owner-stage-forecast?')?stageData:{available:false}});
      },{calendarData,stageData});
      await earlyPage.addScriptTag({content:forecastJS});
      await earlyPage.locator('#fpMarkRaces button').nth(4).click();
      await earlyPage.locator('.arc-stage-name-row').first().waitFor({timeout:10000});
      const watch=earlyPage.locator('#fpDeliveryWatch');
      await watch.locator('.arc-delivery-warning').waitFor({timeout:10000});
      assert.match(await watch.textContent(),/前情印：想確の発走前 16Rとの現在の照合は未確認/);
      assert.match(await watch.textContent(),/発走予定5分以内（受信番組） 2R｜直前参考あり 0R／直前参考未確認 2R：東京 5R／京都 5R/);
      assert.ok(await watch.evaluate(el=>{
        const box=el.getBoundingClientRect(),pageWidth=document.documentElement.clientWidth;
        return box.left>=0&&box.right<=pageWidth+1&&el.scrollWidth<=el.clientWidth+1&&
          [...el.querySelectorAll('p')].every(p=>p.scrollWidth<=p.clientWidth+1);
      }),'delivery watch text fits at '+width);
      const candidateTable=earlyPage.locator('.arc-stage-rank-names');
      assert.equal(await earlyPage.locator('#fpMarkCard [class*="arc-frame-"]').count(),0);
      assert.deepEqual(await candidateTable.locator('tbody .arc-stage-name-cell').allTextContents(),earlyNames);
      assert.deepEqual(await candidateTable.locator('tbody .arc-stage-candidate-chip').allTextContents(),earlyNames.map((_,i)=>'候'+(i+1)));
      assert.deepEqual(await candidateTable.locator('tbody td:nth-child(3)').allTextContents(),['本命','対抗','単穴','相手','相手','相手']);
      assert.ok((await candidateTable.locator('tbody td:nth-child(n+4)').allTextContents()).every(x=>x==='—'));
      assert.ok(await earlyPage.locator('.arc-stage-rank-names').evaluate(el=>Boolean(el.compareDocumentPosition(document.querySelector('.arc-stage-forecast'))&Node.DOCUMENT_POSITION_FOLLOWING)));
      const nameRows=earlyPage.locator('.arc-stage-name-row');
      assert.equal(await nameRows.count(),3);
      for(const [idx,names] of [earlyNames.slice(0,2),earlyNames,earlyNames].entries()){
        const chips=nameRows.nth(idx).locator('.arc-stage-candidate-chip');
        assert.deepEqual(await chips.allTextContents(),names.map(n=>'候'+(earlyNames.indexOf(n)+1)));
        assert.deepEqual(await chips.evaluateAll(nodes=>nodes.map(n=>n.title)),names);
      }
      const nameMetrics=await earlyPage.evaluate(()=>{
        const pageWidth=document.documentElement.clientWidth;
        return {width:pageWidth,scroll:document.documentElement.scrollWidth,
          chips:[...document.querySelectorAll('.arc-stage-name-row .arc-stage-candidate-chip')].map(el=>{
            const range=document.createRange();range.selectNodeContents(el);
            const b=el.getBoundingClientRect();return {lineCount:range.getClientRects().length,within:b.left>=0&&b.right<=pageWidth};
          }),
          nameCells:[...document.querySelectorAll('.arc-stage-name-cell')].map(el=>({fits:el.scrollWidth<=el.clientWidth})),
          formationRows:[...document.querySelectorAll('.arc-stage-horse-names')].map(el=>new Set([...el.children].map(c=>Math.round(c.getBoundingClientRect().top))).size)};
      });
      assert.ok(nameMetrics.scroll<=nameMetrics.width,'name-stage horizontal overflow at '+width);
      assert.equal(nameMetrics.chips.length,14);
      assert.ok(nameMetrics.chips.every(c=>c.lineCount===1&&c.within),'candidate IDs stay whole at '+width);
      assert.ok(nameMetrics.nameCells.every(c=>c.fits),'full names remain within candidate table cells at '+width);
      assert.ok(nameMetrics.formationRows.every(n=>n<=2),'compact formation at '+width);
      assert.match(await earlyPage.locator('.arc-stage-forecast small').textContent(),/馬番ではありません/);
      assert.match(await earlyPage.locator('.arc-stage-name-total').textContent(),/40点.*4,000円/);
      await earlyPage.screenshot({path:`${screenshotDir}/forecast-early-${width}.png`,fullPage:true});
      await earlyPage.close();
      // Real UI with synthetic server forecast and archive read-back. No actual
      // storage, receipt purchase or provider call is made by this browser.
      const savePage=await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      await savePage.route('**/*',route=>fixtureRoute(route,html));
      await savePage.goto(fixtureOrigin+'/owner-preday-forecast?date='+day);
      await savePage.addStyleTag({content:css});
      await savePage.evaluate(({day})=>{
        const RealDate=Date;
        window.Date=class extends RealDate {
          constructor(...args){super(...(args.length?args:[day+'T01:00:00Z']));}
          static now(){return RealDate.parse(day+'T01:00:00Z');}
        };
        const races=[1,2].map(race=>({track:'東京',race,time:race===1?'10:04':'10:05',course:'芝1400',field:9,
          rank:[1,2,3,4,5,6,7],first:[1,2],second:[1,2,3,4],third:[1,2,3,4,5,6,7],points:30,
          confidence:3,status:'買い候補',headNames:['テストA','テストB'],note:'テスト',
          provisional:true,jraOfficialConfirmed:false,fullFactorVerified:false}));
        const receipts=races.map(r=>({signature:'a'.repeat(64),snapshot:{date:day,track:r.track,race:r.race,
          sourceKind:'prestart-locked',actualPurchase:false,scheduleVerified:false,predictionVerified:false,
          lockedAt:day+'T09:59:00+09:00',scheduledOffAt:day+'T'+r.time+':00+09:00',
          trifectaTickets:[[1,2,3]],trioTickets:[]}}));
        let savePosts=0;
        window.fetch=async(url,options)=>{
          let result={available:false};
          if(url==='/api/owner-preday-forecast')result={available:true,autoArchiveEnabled:true,forecast:{
            schema:'keiba-nine-private-preday-review-v1',date:day,races,raceCount:races.length,
            sourceKind:'owner-private-authored-preday',predictionReady:false,officialJraVerified:false,purchased:false}};
          if(url.startsWith('/api/owner-archive-read?'))result={archiveEnabled:true,persistentStorageReady:true,
            available:false,raceCount:0,receipts:[],actualPurchase:false,officialScheduleVerified:false,captureAuditVerified:false,officialFeedConnected:false};
          if(url==='/api/owner-freeze-preday'){
            if(options.method!=='POST'||JSON.parse(options.body).archiveRequired!==true)throw Error('invalid archive request');
            savePosts++;window.savePosts=savePosts;
            result={schema:'keiba-nine-owner-server-receipt-v1',archiveEnabled:true,actualPurchase:false,
              officialScheduleVerified:false,available:true,archiveRecordCount:receipts.length,receipts};
          }
          return {ok:true,json:async()=>result};
        };
      },{day});
      await savePage.addScriptTag({content:forecastJS});
      const savedNotice=savePage.locator('#fpAutoArchiveStatus').filter({hasText:'固定確認：2/2R'});
      await savedNotice.waitFor({timeout:10000});
      assert.match(await savedNotice.textContent(),/自動固定を確認 2\/2R/);
      assert.match(await savePage.locator('#fpRaces .arc-race-progress').textContent(),/固定記録：R単位で確認/);
      assert.equal(await savePage.evaluate(()=>window.savePosts),1);
      assert.ok(await savedNotice.evaluate(el=>{
        const box=el.getBoundingClientRect(),v=document.documentElement.clientWidth;
        return box.left>=0&&box.right<=v+1&&el.scrollWidth<=el.clientWidth+1;
      }),'archive confirmation fits mobile width '+width);
      await savePage.close();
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
      assert.equal(await page.locator('img.arc-brand-mark').getAttribute('src'),ownerHorse);
      assert.equal(await page.locator('img.arc-brand-mark').evaluate(async img=>{await img.decode();return img.naturalWidth}),280);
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
      assert.equal(await page.locator('#integratedStudyRows tbody tr').count(),10);
      assert.match(await page.locator('#integratedStudyStatus').textContent(),/正式100点：未評価/);
      assert.ok(await page.locator('#integratedStudyRows').evaluate(n=>n.scrollWidth<=n.clientWidth+1),'10-factor panel fits mobile');
      await page.locator('#integratedStudyRaceDetail summary').click();
      assert.match(await page.locator('#integratedStudyRaces').textContent(),/研究保存記録はありません/);
      await page.locator('#integratedStudyRaceDetail summary').click();
      await page.locator('#integratedJraFactorDetails summary').click();
      assert.match(await page.locator('#integratedJraFactorStatus').textContent(),/参考比較は未実行/);
      assert.match(await page.locator('#integratedJraFactorSavedStatus').textContent(),/選択日 0R／累計 0R/);
      assert.equal(await page.locator('#integratedJraFactorLink').getAttribute('href'),'#jraResultCandidatePanel');
      await page.locator('#integratedJraFactorDetails summary').click();

      assert.equal(await page.locator('img.arc-horse-mark').getAttribute('src'),ownerHorse);
      assert.equal(await page.locator('#arcOfficialHero img.arc-hero-horse').getAttribute('src'),ownerHorse);
      assert.equal(await page.locator('#arcOfficialHero img.arc-hero-horse').evaluate(async img=>{await img.decode();return img.naturalWidth}),280);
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
      // New independent mail archive comparison, same race pair only.
      const selectedDay=new Date(Date.now()+9*3600000).toISOString().slice(0,10);
      // The existing one-race read is the ONLY read; denial stays pending.
      const jraReads=await page.evaluate(async day=>{
        document.getElementById('day').value=day;
        document.getElementById('jraResultTrack').value='東京';
        document.getElementById('jraResultRace').value='1';
        document.getElementById('jraResultUrl').value='';
        let reads=0;
        window.fetch=async url=>{
          if(!url.startsWith('/api/jra/result-auto-candidate?'))throw Error('Unexpected factor comparison read');
          reads++;
          return {ok:false,status:503,json:async()=>({code:'official_source_access_denied',officialJraVerified:false,settlementReady:false})};
        };
        await document.getElementById('jraResultCheck').onclick();
        return reads;
      },selectedDay);
      assert.equal(jraReads,1);
      assert.match(await page.locator('#integratedJraFactorStatus').textContent(),/保留 1R/);
      assert.match(await page.locator('#integratedJraFactorRows').textContent(),/JRA取得拒否/);
      assert.match(await page.locator('#jraResultStatus').textContent(),/取得を拒否/);

      await page.evaluate(day=>{
        document.getElementById('day').value=day;
        window.fetch=async url=>{
          if(!url.startsWith('/api/owner-mail-reference-review?'))throw Error('Unexpected mail comparison read');
          return {ok:true,json:async()=>({version:'arc-mail-reference-review-batch-v1',date:day,offset:0,
            archiveRevision:'a'.repeat(64),archiveRaceCount:2,savedCounts:{preday:2,final:1},nextOffset:null,
            sourceAccess:'available_or_unchecked',researchOnly:true,officialJraVerified:false,
            settlementReady:false,actualPurchase:false,changesExistingReceipts:false,newJrdbRequests:0,races:[
              {track:'阪神',race:1,preday:{points:4,status:'candidate_compared',candidateHit:true,candidateReturnedYen:2500,coverageReason:'hit',podiumCovered:3,paddockOutsidePodium:null,
                adaptive:{points:2,status:'candidate_compared',candidateHit:true,candidateReturnedYen:2500,coverageReason:'hit'}},
               final:{points:4,status:'candidate_compared',candidateHit:false,candidateReturnedYen:0,coverageReason:'candidate_missing',podiumCovered:1,paddockOutsidePodium:[7]}},
              {track:'阪神',race:2,preday:{points:4,status:'result_pending',candidateHit:null,candidateReturnedYen:null,coverageReason:null,podiumCovered:null,paddockOutsidePodium:null},final:null}
            ]})};
        };
      },selectedDay);
      await page.evaluate(async()=>{await document.getElementById('arcMailReview').onclick();});
      assert.deepEqual(await page.locator('.arc-paddock-row strong').allTextContents(),['100.0% (1/1R)','0.0% (0/1R)']);
      assert.match(await page.locator('#arcMailSummary').textContent(),/2,100円/);
      assert.match(await page.locator('#arcMailSummary').textContent(),/-400円/);
      assert.match(await page.locator('#arcMailPair').textContent(),/同じ1R/);
      assert.match(await page.locator('#arcMailSummary').textContent(),/ARC可変案 vs JRDB原案/);
      assert.match(await page.locator('#arcMailSummary').textContent(),/前情：変更案の保存 1R／同じRの比較 1R/);
      assert.match(await page.locator('#arcMailRows').textContent(),/可変 2点/);
      assert.match(await page.locator('#arcMailRows').textContent(),/候補馬漏れ/);
      const causeRow=page.locator('#arcMailSummary table').first().locator('tr').filter({hasText:'候補馬漏れ'});
      assert.deepEqual(await causeRow.locator('td').allTextContents(),['候補馬漏れ','0R','1R']);
      const coverageRow=page.locator('#arcMailSummary table').first().locator('tr').filter({hasText:'敗因分析対象'});
      assert.deepEqual(await coverageRow.locator('td').allTextContents(),['敗因分析対象','1R','1R']);
      const poolRow=page.locator('#arcMailSummary table tr').filter({hasText:'上位3頭の捕捉数が減少'});
      assert.deepEqual(await poolRow.locator('td').allTextContents(),['上位3頭の捕捉数が減少','1R']);
      const padRow=page.locator('#arcMailSummary table tr').filter({hasText:'パドック注目馬の候補漏れ（3着内）'});
      assert.deepEqual(await padRow.locator('td').allTextContents(),['パドック注目馬の候補漏れ（3着内）','1/1R']);
      assert.match(await page.locator('#arcMailRows').textContent(),/上位3頭中 3頭捕捉/);
      assert.match(await page.locator('#arcMailRows').textContent(),/候補外の注目馬：7番/);
      assert.equal(await page.locator('#arcMailRows tbody tr').count(),2);
      await page.locator('#arcMailDetails summary').click();
      const rowFilter=page.locator('#arcMailRaceFilter');
      const visibleReferenceRaces=page.locator('#arcMailRows tbody tr:not([hidden])');
      assert.equal(await visibleReferenceRaces.count(),2);
      assert.match(await page.locator('#arcMailRaceStatus').textContent(),/JRA結果ページ.*2\/2R.*確認済み固定記録/);
      assert.equal(await visibleReferenceRaces.first().locator('a').getAttribute('href'),'/owner-preday-forecast?date='+selectedDay+'&track='+encodeURIComponent('阪神')+'&race=1');
      await page.evaluate(()=>{window.filterReads=0;const original=window.fetch;window.fetch=(...args)=>{window.filterReads++;return original(...args);};});
      for(const [value,race] of [['pending',2],['result_pending',2],['missing',2],['miss',1],['paired',1]]){
        await rowFilter.selectOption(value);
        assert.equal(await visibleReferenceRaces.count(),1);
        assert.match(await visibleReferenceRaces.first().locator('td').first().textContent(),new RegExp('阪神'+race+'R'));
        assert.match(await page.locator('#arcMailRaceStatus').textContent(),/1\/2R/);
      }
      await rowFilter.selectOption('refund_pending');
      assert.equal(await visibleReferenceRaces.count(),0);
      assert.match(await page.locator('#arcMailRaceStatus').textContent(),/0\/2R/);
      await rowFilter.selectOption('all');
      assert.equal(await visibleReferenceRaces.count(),2);
      assert.equal(await page.evaluate(()=>window.filterReads),0,'race filtering requires no network requests');
      assert.ok(await rowFilter.evaluate(n=>n.getBoundingClientRect().height>=44));
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));
      assert.equal(await page.locator('#arcReferenceHero').isVisible(),false,'verified formal ledger takes priority');
      assert.equal(await page.locator('#arcOfficialHero').isVisible(),true);
      await page.evaluate(()=>document.getElementById('day').onchange());
      await page.locator('#arcOfficialHeroRefresh').click();
      await page.locator('#arcReferenceHero').waitFor({state:'visible'});
      assert.equal(await page.locator('#arcOfficialHero').isVisible(),false);
      assert.equal(await page.locator('#arcHeroPlan').inputValue(),'final-adaptive');
      assert.deepEqual(await page.locator('#arcReferenceHeroSummary .stat strong').allTextContents(),['−¥400','400円','0円','0.0%','0.0%（0/1R）']);
      assert.match(await page.locator('#arcReferenceHeroCoverage').textContent(),/保存 1R／照合 1R／未照合 0R/);
      await page.locator('#arcHeroPlan').selectOption('preday-adaptive');
      assert.deepEqual(await page.locator('#arcReferenceHeroSummary .stat strong').allTextContents(),['+¥2,300','200円','2,500円','1250.0%','100.0%（1/1R）']);
      assert.match(await page.locator('#arcReferenceHeroCoverage').textContent(),/保存 2R／照合 1R／未照合 1R/);
      await page.locator('#arcHeroPlan').selectOption('preday-original');
      assert.equal(await page.locator('#arcReferenceHeroSummary .stat strong').first().textContent(),'+¥2,100');
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));
      await page.screenshot({path:`${screenshotDir}/mail-reference-${width}.png`,fullPage:true});
      await page.evaluate(()=>document.getElementById('day').onchange());
      assert.equal(await page.locator('#arcReferenceHero').isVisible(),false);
      assert.equal(await page.locator('#arcOfficialHero').isVisible(),true);
      assert.equal(await page.locator('#arcReferenceHeroSummary .stat').count(),0);
      const olderDay=new Date(Date.now()+9*3600000-30*86400000).toISOString().slice(0,10);
      await page.evaluate(day=>{
        document.getElementById('day').value=day;
        document.getElementById('day').onchange();
        window.fetch=async url=>{
          if(url!=='/api/owner-mail-result-comparison?date='+day)throw Error('Unexpected result source');
          return {ok:true,json:async()=>({version:'arc-mail-result-comparison-v1',date:day,source:'jrdb_result_mail',
            researchOnly:true,officialJraVerified:false,settlementReady:false,actualPurchase:false,
            changesExistingReceipts:false,newJrdbRequests:0,savedCounts:{preday:1,final:1},races:[
             {track:'阪神',race:1,preday:{points:4,status:'candidate_compared',candidateHit:false,candidateReturnedYen:0},
               final:{points:4,status:'candidate_compared',candidateHit:true,candidateReturnedYen:2500}}
            ]})};
        };
      },olderDay);
      await page.locator('#arcMailResultReview').click();
      await page.locator('#arcReferenceHero').waitFor({state:'visible'});
      assert.equal(await page.locator('#arcReferenceHeroSummary .stat strong').first().textContent(),'+¥2,100');
      assert.match(await page.locator('#arcReferenceHeroCoverage').textContent(),/JRDB成績メール・JRA公式未照合/);
      assert.match(await page.locator('#arcMailSummary').textContent(),/分類のない旧記録は未分類/);
      assert.match(await page.locator('#arcFailureBreakdown .arc-failure-row').first().textContent(),/不的中 1R.*未分類 1R/);
      assert.match(await page.locator('#arcChangeDiagnostics').textContent(),/実可変案 0R／同一R照合 0R/);
      await page.locator('.arc-review-admin > summary').click();
      await page.locator('#factorJointDailyPanel > summary').click();
      assert.match(await page.locator('#factorJointDailyRows').textContent(),/次の通常照合時に結果を表示/);
      assert.ok(await page.locator('#factorJointDailyPanel > summary').evaluate(n=>n.getBoundingClientRect().height>=44));
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'daily joint panel fits mobile');
      assert.ok(await page.locator('#factorJointDaySave').isDisabled());
      await page.locator('#factorJointDailyPanel > summary').click();
      await page.locator('#factorJointArchivePanel > summary').click();
      assert.match(await page.locator('#factorJointArchiveStatus').textContent(),/端末保存 0日/);
      assert.match(await page.locator('#factorJointArchivePanel').textContent(),/発走前馬場状態別も比較/);
      assert.match(await page.locator('#factorJointArchivePanel').textContent(),/新形式は出走頭数・明記クラス別も蓄積/);
      assert.match(await page.locator('#factorJointArchivePanel').textContent(),/旧形式は取得済み条件のみ/);
      assert.ok(await page.locator('#factorJointArchiveVerify').isDisabled());
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'joint archive fits mobile');
      await page.locator('#factorJointArchivePanel > summary').click();
      await page.locator('#factorContributionArchivePanel > summary').click();
      assert.match(await page.locator('#factorContributionArchivePanel').textContent(),/発走前馬場状態・出走頭数・明記クラス別/);
      assert.match(await page.locator('#factorContributionArchivePanel').textContent(),/単独の同点率/);
      assert.match(await page.locator('#factorContributionArchivePanel').textContent(),/開催日順の前半・後半も比較/);
      assert.ok(await page.locator('#factorContributionArchiveVerify').isDisabled());
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'contribution archive fits mobile');
      await page.locator('#factorContributionArchivePanel > summary').click();
      await page.locator('.arc-review-admin > summary').click();
      // Weight study is accessible on the main result page and reads only existing local receipts.
      await page.locator('#factorWeightPanel > summary').click();
      assert.match(await page.locator('#factorWeightStatus').textContent(),/発走前保存 0R・0頭／照合 0R・0頭/);
      assert.equal(await page.locator('#factorWeightRows > details').count(),10);
      await page.locator('#factorWeightRows > details').first().locator('summary').click();
      assert.match(await page.locator('#factorWeightRows > details').first().textContent(),/調教.*研究 30点.*承認仕様 28.57点.*保存記録なし/);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));
      await page.locator('#factorWeightPanel > summary').click();
      const dayTransitions=page.locator('#arcStageTransitions .arc-failure-row');
      assert.match(await dayTransitions.nth(0).textContent(),/外れ→的中 1R／的中→外れ 0R/);
      assert.match(await dayTransitions.nth(1).textContent(),/候補漏れの変化は未集計/);
      await page.locator('#factorCalibrationPanel > summary').click();
      assert.match(await page.locator('#factorCalibrationStatus').textContent(),/端末の照合済 0R/);
      assert.equal(await page.locator('#factorCalibrationRows > details').count(),10);
      await page.locator('#factorCalibrationRows > details').first().locator('summary').click();
      assert.match(await page.locator('#factorCalibrationRows > details').first().textContent(),/調教.*比較 0\/0R.*誤差比較は10R・3日以上まで保留/);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'calibration detail fits mobile');
      await page.locator('#factorCalibrationPanel > summary').click();
      // Same-cohort analysis, independent of the hero's selected policy.
      assert.equal(await page.locator('#arcMailResultReview').isVisible(),false,'hide duplicate mail refresh');
      assert.equal(await page.locator('#arcReferenceHeroRefresh').textContent(),'成績メールで更新');
      assert.equal(await page.locator('#arcReferenceHeroSummary .arc-hit-count').textContent(),'（1/1R）');
      assert.match(await page.locator('#arcAnalysisStatus').textContent(),/同一R 1R/);
      assert.equal(await page.locator('#arcAnalysisTable tbody tr').count(),4);
      const baseRow=page.locator('#arcAnalysisTable tbody tr').first();
      assert.equal(await baseRow.locator('td').nth(2).textContent(),'4.0');
      assert.equal(await baseRow.locator('td').nth(3).textContent(),'0.0%');
      assert.equal(await baseRow.locator('td').nth(4).textContent(),'−400');
      await page.locator('#arcAnalysisCohort').selectOption('strict');
      assert.equal(await page.locator('#arcAnalysisTable tbody tr').count(),0,'no actual paired adaptive sample');
      assert.match(await page.locator('#arcStageTransitions').textContent(),/未集計/);
      assert.equal(await page.locator('#arcStageTransitionDetails').isVisible(),false);
      assert.match(await page.locator('#arcAnalysisNotes').textContent(),/未集計は0%ではありません/);
      await page.locator('#arcAnalysisCohort').selectOption('paired');
      await page.evaluate(day=>{
        window.weekReads=[];
        const previous=new Date(Date.parse(day)-86400000).toISOString().slice(0,10);
        const extra=new Date(Date.parse(day)-2*86400000).toISOString().slice(0,10);
        const plan=(points,hit)=>({points,status:'candidate_compared',candidateHit:hit,candidateReturnedYen:hit?2500:0,coverageReason:hit?'hit':'winner_missing',allocationStudy:{version:'arc-same-budget-allocation-1',status:'compared',cap200:{points:Math.ceil(points/2),candidateHit:hit,candidateReturnedYen:hit?2500*Math.min(points,2):0},cap300:{points:Math.ceil(points/3),candidateHit:hit,candidateReturnedYen:hit?2500*Math.min(points,3):0}}});
        window.fetch=async url=>{
          if(!url.startsWith('/api/owner-mail-result-comparison?date='))throw Error('Unexpected weekly source');
          const date=url.split('=')[1];window.weekReads.push(date);
          const races=date===previous?[{track:'阪神',race:1,preday:{...plan(4,false),adaptive:plan(2,true)},
             final:{...plan(4,true),adaptive:plan(2,false)}}]:
            date===extra?[{track:'阪神',race:1,preday:plan(4,true),final:null}]:[];
          return {ok:true,json:async()=>({version:'arc-mail-result-comparison-v1',date,source:'jrdb_result_mail',
            researchOnly:true,officialJraVerified:false,settlementReady:false,actualPurchase:false,
            changesExistingReceipts:false,newJrdbRequests:0,savedCounts:{preday:races.filter(r=>r.preday).length,final:races.filter(r=>r.final).length},races})};
        };
      },olderDay);
      await page.evaluate(async()=>{await document.getElementById('arcAnalysisWeek').onclick();});
      assert.equal(await page.evaluate(()=>window.weekReads.length),6,'reuse selected date, no duplicate reads');
      assert.match(await page.locator('#arcAnalysisStatus').textContent(),/取得 7\/7日・保存あり 3日/);
      assert.match(await page.locator('#arcAnalysisRangeCoverage').textContent(),/取得 7\/28日・保存あり 3日・保存なし 4日/);
      assert.equal(await page.locator('#arcAnalysisExtend28').isVisible(),true);
      await page.locator('#arcAnalysisTarget').selectOption('90');
      assert.match(await page.locator('#arcAnalysisRangeCoverage').textContent(),/取得 7\/90日/);
      assert.equal(await page.evaluate(()=>window.weekReads.length),6,'target selection is read-only until explicit action');
      await page.locator('#arcAnalysisTarget').selectOption('28');
      assert.equal(await page.locator('#arcAllocationRows details summary').count(),2,'monthly same-budget detail exists for both stages');
      assert.match(await page.locator('#arcAnalysisStatus').textContent(),/同一R 2R/);
      const breakdown=page.locator('#arcFailureBreakdown .arc-failure-row');
      assert.match(await breakdown.nth(0).textContent(),/保存 3R／照合 3R／保留 0R.*不的中 2R.*1着候補漏れ 1R.*未分類 1R/);
      assert.match(await breakdown.nth(1).textContent(),/保存 3R.*不的中 1R.*未分類 1R/);
      assert.match(await breakdown.nth(3).textContent(),/不的中 1R.*1着候補漏れ 1R.*未分類 0R/);
      const stages=page.locator('#arcStageTransitions .arc-failure-row');
      assert.match(await stages.nth(0).textContent(),/同一R 2R.*外れ→的中 2R／的中→外れ 0R/);
      assert.match(await stages.nth(1).textContent(),/同一R 2R.*外れ→的中 1R／的中→外れ 1R/);
      await page.locator('#arcStageTransitionDetails summary').click();
      await page.locator('#arcStageTransitionMethod').selectOption('arc');
      await page.locator('#arcStageTransitionFilter').selectOption('lost');
      const stageDay=new Date(Date.parse(olderDay)-86400000).toISOString().slice(5,10).replace('-','/');
      assert.equal(await page.locator('#arcStageTransitionRows strong').textContent(),stageDay+' 阪神1R');
      assert.equal(await page.locator('#arcStageTransitionRows a').getAttribute('href'),'/owner-preday-forecast?date='+new Date(Date.parse(olderDay)-86400000).toISOString().slice(0,10)+'&track='+encodeURIComponent('阪神')+'&race=1');
      assert.match(await page.locator('#arcStageTransitionRows').textContent(),/前情：的中 → 直前：1着候補漏れ.*前情 可変案／直前 可変案/);
      await page.locator('#arcStageTransitionMethod').selectOption('jrdb');
      await page.locator('#arcStageTransitionFilter').selectOption('gained');
      assert.equal(await page.locator('#arcStageTransitionRows strong').count(),2);
      const groupedCause=page.locator('#arcStageCauseFilter');
      assert.equal(await groupedCause.locator('option').count(),3);
      assert.match(await groupedCause.locator('option[value="unclassified>hit"]').textContent(),/未分類 → 的中（1R）/);
      assert.match(await groupedCause.locator('option[value="winner_missing>hit"]').textContent(),/1着候補漏れ → 的中（1R）/);
      await groupedCause.selectOption('winner_missing>hit');
      assert.equal(await page.locator('#arcStageTransitionRows strong').count(),1);
      assert.equal(await page.locator('#arcStageTransitionRows strong').textContent(),stageDay+' 阪神1R');
      await groupedCause.selectOption('unclassified>hit');
      assert.equal(await page.locator('#arcStageTransitionRows strong').textContent(),olderDay.slice(5).replace('-','/')+' 阪神1R');
      assert.match(await page.locator('#arcStageTransitionStatus').textContent(),/該当 1\/2R/);
      await page.locator('#arcStageTransitionFilter').selectOption('both_miss');
      assert.equal(await groupedCause.inputValue(),'all');
      assert.equal(await groupedCause.isDisabled(),true);
      assert.equal(await page.locator('#arcStageTransitionRows strong').count(),0);
      await page.locator('#arcStageTransitionFilter').selectOption('gained');
      assert.equal(await groupedCause.inputValue(),'all');
      assert.equal(await page.locator('#arcStageTransitionRows strong').count(),2);
      assert.ok(await groupedCause.evaluate(n=>n.getBoundingClientRect().height>=44));
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'cause filter fits mobile');
      assert.equal(await page.evaluate(()=>window.weekReads.length),6,'stage transition filters make no requests');
      const change=page.locator('#arcChangeDiagnostics .arc-failure-row');
      assert.match(await change.nth(0).textContent(),/実可変案 1R／同一R照合 1R.*JRDBのみ的中 0R／ARCのみ的中 1R/);
      assert.match(await change.nth(1).textContent(),/実可変案 1R／同一R照合 1R.*JRDBのみ的中 1R／ARCのみ的中 0R/);
      await page.locator('#arcFailureDetails summary').click();
      await page.locator('#arcFailureStage').selectOption('final');
      await page.locator('#arcFailureFilter').selectOption('original_only');
      const expectedDay=new Date(Date.parse(olderDay)-86400000).toISOString().slice(5,10).replace('-','/');
      assert.equal(await page.locator('#arcFailureDetailRows strong').textContent(),expectedDay+' 阪神1R');
      assert.equal(await page.locator('#arcFailureDetailRows a').getAttribute('href'),'/owner-preday-forecast?date='+new Date(Date.parse(olderDay)-86400000).toISOString().slice(0,10)+'&track='+encodeURIComponent('阪神')+'&race=1');
      assert.match(await page.locator('#arcFailureDetailRows').textContent(),/JRDB：的中 → ARC：1着候補漏れ（可変案）/);
      await page.locator('#arcFailureStage').selectOption('preday');
      await page.locator('#arcFailureFilter').selectOption('unclassified');
      assert.equal(await page.locator('#arcFailureDetailRows strong').textContent(),olderDay.slice(5).replace('-','/')+' 阪神1R');
      assert.match(await page.locator('#arcFailureDetailRows').textContent(),/原案を使用/);
      assert.equal(await page.evaluate(()=>window.weekReads.length),6,'filtering uses in-memory data only');
      const methods=page.locator('#arcAnalysisTable tbody tr');
      assert.deepEqual(await methods.nth(0).locator('td').allTextContents(),['前情 JRDB','0.0%0/2R','4.0','0.0%','−800']);
      assert.deepEqual(await methods.nth(1).locator('td').allTextContents(),['前情 ARC可変 1/2R','50.0%1/2R','3.0','416.7%','+1,900']);
      assert.deepEqual(await methods.nth(2).locator('td').allTextContents(),['直前 JRDB','100.0%2/2R','4.0','625.0%','+4,200']);
      assert.deepEqual(await methods.nth(3).locator('td').allTextContents(),['直前 ARC可変 1/2R','50.0%1/2R','3.0','416.7%','+1,900']);
      await page.locator('#arcAnalysisCohort').selectOption('strict');
      assert.match(await page.locator('#arcAnalysisStatus').textContent(),/同一R 1R（全2R中）/);
      assert.match(await stages.nth(0).textContent(),/同一R 1R.*外れ→的中 1R／的中→外れ 0R/);
      assert.match(await stages.nth(1).textContent(),/同一R 1R.*外れ→的中 0R／的中→外れ 1R/);
      assert.deepEqual(await methods.nth(1).locator('td').allTextContents(),['前情 ARC可変 1/1R','100.0%1/1R','2.0','1250.0%','+2,300']);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));
      await page.screenshot({path:`${screenshotDir}/analysis-${width}.png`,fullPage:true});
      // Daily archive is explicit and contains only derived day aggregates.
      await page.locator('#arcAllocationStudy > summary').click();
      await page.locator('#arcAllocationLocalArchive > summary').click();
      assert.match(await page.locator('#arcAllocationArchiveStatus').textContent(),/端末保存 0日/);
      assert.equal(await page.evaluate(()=>localStorage.getItem('arc-owner-allocation-daily-summary-v1')),null);
      await page.locator('#arcAllocationArchiveSave').click();
      assert.match(await page.locator('#arcAllocationArchiveStatus').textContent(),/端末保存 2日.*新規 2日/);
      const archiveRaw=await page.evaluate(()=>localStorage.getItem('arc-owner-allocation-daily-summary-v1'));
      assert.equal(JSON.parse(archiveRaw).days.length,2);
      assert.doesNotMatch(archiveRaw,/阪神|reviewDay|candidateReturnedYen|allocationStudy/);
      assert.match(await page.locator('#arcAllocationArchiveRows').textContent(),/前情・端末累計 2\/2R/);
      await page.locator('#arcAllocationArchiveSave').click();
      assert.match(await page.locator('#arcAllocationArchiveStatus').textContent(),/新規 0日／同一 2日/);
      assert.equal(await page.evaluate(()=>localStorage.getItem('arc-owner-allocation-daily-summary-v1')),archiveRaw);
      assert.equal(await page.evaluate(()=>window.weekReads.length),6,'archive performs no network calls');
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));
      await page.locator('#arcAllocationLocalArchive > summary').click();
      await page.locator('#arcAllocationStudy > summary').click();
      // Stop safely on an unavailable day and never count missing races as losses.
      await page.locator('#arcAnalysisCohort').selectOption('paired');
      await page.locator('#arcAnalysisDay').click();
      await page.evaluate(()=>{window.weekReads=[];window.fetch=async url=>{window.weekReads.push(url);return {ok:false,status:503};};});
      await page.evaluate(async()=>{await document.getElementById('arcAnalysisWeek').onclick();});
      assert.equal(await page.evaluate(()=>window.weekReads.length),1);
      assert.match(await page.locator('#arcAnalysisStatus').textContent(),/取得 1\/7日.*未取得日あり/);
      assert.match(await page.locator('#arcAnalysisStatus').textContent(),/同一R 1R/);
      await page.evaluate(()=>document.getElementById('day').onchange());
      assert.equal(await page.locator('#arcAnalysisTable tbody tr').count(),0);
      assert.equal(await page.locator('#arcMailResultReview').isVisible(),true);
      assert.equal(await page.locator('#arcFailureDetailRows .arc-failure-detail-row').count(),0);
      assert.match(await page.locator('#arcAllocationArchiveStatus').textContent(),/端末保存 2日/);
      assert.equal(await page.locator('#arcAllocationArchiveSave').isEnabled(),false);
      assert.equal(await page.locator('#arcFailureDetails').isVisible(),false);
      assert.equal(await page.locator('#arcStageTransitionRows').locator('strong').count(),0);
      assert.equal(await page.locator('#arcStageTransitionDetails').isVisible(),false);

      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));

      // Offline synthetic signed study: mocked signature response, never a real provider read.
      await page.locator('#signedCalibrationPanel > summary').click();
      await page.evaluate(async day=>{
        const factors=['training','recent','course_distance','pace','ground','pedigree','draw_weight','jockey_stable','rotation','body_condition'];
        const weights=[30,3,17,17,12,6,3,10,1,1],bands=['S','A','B','C','未評価'];
        const included=new Set([0,2,3,4]);
        const full=[[1,1,1,1],[1,0,1,1],[1,0,0,1],[1,0,0,0],[0,0,0,0]];
        const paceFull=[full[0],full[2],full[1],full[3],full[4]];
        const ungraded=[[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0],[4,1,2,3]];
        const pre=[],out=[];
        for(let i=0;i<11;i++){
          const d=new Date(Date.parse(day)-Math.floor(i/4)*86400000).toISOString().slice(0,10),date=d.replaceAll('-','');
          const meta={date,track:'阪神',race:i%4+1,runnerCount:4,policyVersion:'research-6',factorKeys:factors,
            researchOnly:true,officialJraVerified:false,formalScoreReady:false,actualPurchase:false};
          const signature=(i+1).toString(16).padStart(64,'0');
          pre.push({signature,snapshot:{...meta,version:'owner-factor-observation-lock-1',
            sourceKind:'same-request-seven-factor-research',status:'partial',
            capturedAt:d+'T02:00:00Z',scheduledOffAt:d+'T04:00:00Z',
            horses:Array.from({length:4},(_,h)=>({number:h+1,slots:weights.map((w,j)=>included.has(j)?
              [bands[j===3?[0,2,1,3][h]:h],Math.floor((3-h)*w/3)*10000]:['未評価',null])}))}});
          out.push({signature:(100+i).toString(16).padStart(64,'0'),snapshot:{...meta,
            version:'owner-factor-outcome-observation-1',sourceKind:'jrdb-tse-provisional-full-roster',
            prestartSignature:signature,observedAt:d+'T05:00:00Z',bands,
            counts:weights.map((_,j)=>included.has(j)?(j===3?paceFull:full):ungraded)}});
        }
        localStorage.setItem('keiba-nine-owner-factor-observations-v1',JSON.stringify(pre));
        localStorage.setItem('keiba-nine-owner-factor-outcomes-v1',JSON.stringify(out));
        window.bandReads=0;
        window.fetch=async(url,request)=>{
          if(url!=='/api/owner-verify-jra-factor-study'||request.method!=='POST')throw Error('Unexpected signed study read');
          window.bandReads++;
          const {records}=JSON.parse(request.body);
          return {ok:true,json:async()=>({version:'owner-jra-calibration-verification-1',researchOnly:true,
            officialJraVerified:false,formalScoreReady:false,actualPurchase:false,additionalProviderReads:0,
            records:records.map((item,index)=>{
              const ok=item.prestart.signature!==pre[10].signature;
              return {index,pairVerified:ok,prestartSignature:ok?item.prestart.signature:null,
              outcomeSignature:ok?item.outcome.signature:null,referenceStatus:ok?'missing':'invalid',
              referenceSignature:null,categories:null,courseContextStatus:ok?'missing':'invalid',courseContextSignature:null,courseContext:null};
            })})};
        };
        await document.getElementById('signedCalibrationVerify').onclick();
      },olderDay);
      assert.equal(await page.evaluate(()=>window.bandReads),1);
      assert.match(await page.locator('#signedCalibrationStatus').textContent(),/元記録 署名確認 10\/11R/);
      await page.locator('#arcFactorBandStudy > summary').click();
      await page.locator('#arcFactorBandCommon > summary').click();
      assert.match(await page.locator('#arcFactorBandCommon > summary').textContent(),/共通 10\/10R・3日/);
      const bandTraining=page.locator('#arcFactorBandCommon > details').first();
      await bandTraining.locator('summary').click();
      assert.match(await bandTraining.textContent(),/1着：S\/A 50.0% ／ B\/C 0.0%（差 \+50.0pt）/);
      assert.match(await bandTraining.textContent(),/3着内：S\/A 100.0% ／ B\/C 50.0%/);
      await page.locator('#arcFactorBandIndividual > summary').click();
      assert.equal(await page.locator('#arcFactorBandIndividual > details').count(),10);
      const ungradedBand=page.locator('#arcFactorBandIndividual > details').nth(5);
      await ungradedBand.locator('summary').click();
      assert.match(await ungradedBand.textContent(),/比較 0\/10R.*全頭評価なし 10R.*割合の表示は10R・3日以上まで保留/);
      assert.equal(await page.evaluate(()=>window.bandReads),1,'band review does not make additional requests');
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'band study fits mobile');
      await page.locator('#arcFactorJointStudy > summary').click();
      const jointItems=page.locator('#arcFactorJointStudy > details');
      assert.equal(await jointItems.count(),3);
      await jointItems.nth(0).locator('summary').click();
      assert.match(await jointItems.nth(0).textContent(),/全頭評価 0\/10R.*成績範囲は3群共通10R・3日以上まで保留/);
      await jointItems.nth(1).locator('summary').click();
      assert.match(await jointItems.nth(1).textContent(),/両方S\/A 10頭／片方のみ 20頭／両方B\/C 10頭/);
      assert.match(await jointItems.nth(1).textContent(),/3群共通 10\/10R・3日/);
      assert.match(await jointItems.nth(1).textContent(),/1着：両方 100.0%／片方 0.0%／両方B\/C 0.0%/);
      assert.match(await jointItems.nth(1).textContent(),/3着内：両方 100.0%／片方 100.0%／両方B\/C 0.0%/);
      assert.match(await jointItems.nth(1).textContent(),/件数が一意に定まるR 10\/10R/);
      assert.equal(await page.evaluate(()=>window.bandReads),1,'joint study reuses verified pairs');
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),'joint study fits mobile');

      const win5=JSON.parse(execFileSync('python',['-c','import json; from scripts.owner_win5_ui import HTML,CSS; print(json.dumps(dict(html=HTML,css=CSS)))'],{encoding:'utf8'}));
      const win5Page=await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true});
      await win5Page.route('**/*',route=>fixtureRoute(route,win5.html));
      await win5Page.goto(fixtureOrigin+'/owner-win5');
      await win5Page.addStyleTag({content:win5.css});
      assert.equal(await win5Page.locator('img.arc-horse-mark').getAttribute('src'),ownerHorse);
      assert.equal(await win5Page.locator('img.arc-horse-mark').evaluate(async img=>{await img.decode();return img.naturalWidth}),280);
      assert.ok(await win5Page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth));
      await win5Page.close();
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
