"""Owner-only, iPhone-friendly setup page for an OPTIONAL Gmail digest bridge.

UI never reads, renders, or stores credential values. Its code-copy endpoint
serves public Apps Script source; the owner must authorize Gmail and add Render
environment secrets in the providers' own UIs.
"""
HTML = r'''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#09172b"><title>競馬ナイン｜直前メールの自動連携</title><link rel="stylesheet" href="/owner-gmail-setup.css"></head><body><main><a href="/owner-preday-forecast">← 今日の予想へ戻る</a><h1>設定</h1><section><h2>本人用の管理メニュー</h2><p><a href="/">旧ホーム・詳細設定</a> ｜ <a href="/owner-backup">バックアップ</a> ｜ <a href="/owner-jvlink-compare">JRA-VAN連携</a> ｜ <a href="/my-scorecard">評価配点・採点</a></p></section><section><h2>自動化の設定状況</h2><p id="automationForecast" role="status">配信日を確認しています。</p><p id="automationMail" role="status">Gmail設定を確認しています。</p><p id="automationArchive" role="status">発走前保存の設定を確認しています。</p><p id="automationMissing" class="muted"></p><details><summary>Google Sheets保存の初回設定</summary><p>現行のApps Scriptで authorizeArcRaceSheets を実行し、Google Sheetsの利用許可を確認します。既に設定した署名鍵は変更しないでください。</p><p>Renderの環境変数には保存を有効にする設定、Apps ScriptのURL・トークン、独立した署名鍵が必要です。値はチャットやGitHubに貼らないでください。</p><p>設定完了と実際の保存・照合成功は別です。<a href="/owner-100yen-review">結果画面で保存状況を確認</a></p></details></section><h2>Gmail直前メール連携</h2><p class="intro">ChatGPTでは既にGmailを確認できます。ただし本人用アプリへの自動配信は別の許可が必要です。iPhoneでも初回設定ができます。</p><section><h2>接続状況</h2><p id="setupStatus" role="status">接続を確認しています。</p><button type="button" id="setupCheck">接続状況を再確認</button></section><section id="allocationSetup"><h2>自動連携の最終実行・配分検証</h2><p id="mailSyncStatus" role="status">最終実行：未確認</p><p id="allocationSetupStatus" role="status">配分検証：未確認</p><button type="button" id="allocationSetupCheck">自動連携の実行状況を確認</button><p class="muted">既存プロジェクトのCode.gsを<a href="#setupCopy">最新版へ置換</a>し、デプロイを管理→既存デプロイ→新バージョンに更新。URL・トークン・トリガーはそのまま。確認は直前メール定期処理の最終成功記録・GASの版・成績メール照合設定だけを取得し、メール本文・保存記録を読みません。直前メールの通常確認時間は9:00〜17:00（日本時間）です。最終実行記録は想確・前情・予想反映の成功を証明しません。</p><p><a href="/owner-100yen-review#arcAllocationStudy">結果画面で同額比較を確認</a></p></section><section><h2>① Gmailから読み込むコードをコピー</h2><p>次のボタンで最新版のGoogle Apps Scriptをコピーできます。既に連携済みの場合は、既存プロジェクトのCode.gsを置き換え、既存のウェブアプリを新バージョンに更新してください。新しいトークンや追加トリガーは不要です。成績メール照合を利用する場合のみ、保存後に enableArcResultMailReview を一度実行してください（結果画面でJRA公式とは別集計）。</p><button type="button" id="setupCopy">Apps Scriptコードをコピー</button><p id="copyStatus" role="status"></p><textarea id="setupCodeFallback" rows="6" readonly hidden aria-label="コピー用コード"></textarea><p><a href="https://script.google.com/home/projects/create" target="_blank" rel="noopener noreferrer">Google Apps Scriptを開く</a> （初回のみ新規作成）。連携済みの方は <a href="https://script.google.com/home" target="_blank" rel="noopener noreferrer">既存のApps Script</a> を開き、「デプロイを管理」から同じ配信URLを維持して新バージョンに更新。</p></section><section><h2>② Google側の許可（初回だけ）</h2><p>Apps Scriptで関数 <code>createKeibaBridgeToken</code> を実行し、続けて <code>installKeibaMailTrigger</code> を実行。自分のGmailを読む許可を与えます。</p><p>プロジェクト設定の「スクリプト プロパティ」で <code>KEIBA_BRIDGE_TOKEN</code> を確認してコピー。<strong>秘密トークンをこのチャットへ貼り付けないでな。</strong></p></section><section><h2>③ 配信URLを作る</h2><p>Apps Scriptの「デプロイ」→「新しいデプロイ」→「ウェブアプリ」。実行ユーザーは「自分」、アクセスできるユーザーは「全員」にする。発行された <code>/exec</code> で終わるURLを控える。</p><p class="warning">URL自体は外部からアクセスできますが、秘密トークンが一致しない限り情報は返しません。公開URLを使いたくなければ設定を中止して手動メモ運用のままにできます。</p></section><section><h2>④ Renderに2項目だけ登録</h2><p><a href="https://dashboard.render.com/web/srv-dbl61lijnfac73emrshg" target="_blank" rel="noopener noreferrer">本人用Renderの設定を開く</a> →「Environment」で次の2つを追加し、保存します。</p><p><code>KEIBA_MAIL_BRIDGE_URL</code> = ③のURL</p><p><code>KEIBA_MAIL_BRIDGE_TOKEN</code> = ②の秘密トークン</p><p class="warning">既存の環境変数は削除・上書きしないでな。秘密トークンはRenderに直接入力し、GitHubやチャットに送らないでください。</p></section><section><h2>連携が動くとどうなる？</h2><p>予想画面の表示中は約1分ごとにメールを確認します。想確の前評印から馬名の初期予想、前情で馬番つき予想、総合・パドックで最終参考予想を表示します。固定済みの予想・購入記録は上書きしません。発走後の新規最終予想は表示しません。</p><p class="muted">Googleのトリガー実行時刻にずれや制限があるため、必ず発走前に更新できる保証はありません。JRDBの利用条件にも従ってください。</p><p><a href="/owner-preday-forecast">今日の予想を見る</a></p></section><nav class="arc-owner-bottom" aria-label="本人用メニュー"><a href="/">ホーム</a><a href="/owner-preday-forecast">予想</a><a href="/owner-100yen-review">結果</a><a href="/owner-gmail-setup" aria-current="page">設定</a></nav></main><script src="/owner-gmail-setup.js" defer></script></body></html>'''
CSS = r'''*{box-sizing:border-box}html{color-scheme:dark}body{margin:0;background:#09172b;color:#eef4fb;font:15px/1.7 system-ui,sans-serif}main{max-width:670px;margin:0 auto;padding:20px 15px 50px}h1{font-size:24px;color:#f3d189}h2{font-size:18px;color:#ffdd95}a{color:#f2d181}section{margin:15px 0;background:#152e48;border:1px solid #5a7994;border-radius:13px;padding:15px}code{color:#f4db9d;overflow-wrap:anywhere;font-size:13px}button{padding:12px 16px;background:#f0ce7f;border:0;border-radius:10px;color:#18233b;font-weight:bold;font-size:16px}textarea{width:100%;background:#10263d;color:#ebf2fa;font:12px monospace;white-space:pre;overflow:auto}p{overflow-wrap:anywhere}.muted{color:#bfcfe1;font-size:13px}.warning{background:#2e2a24;border:1px solid #a48445;border-radius:9px;padding:10px;color:#ffe3ab}.intro{font-size:14px;color:#cddbec}'''
JS = r'''(()=>{'use strict';
const $=id=>document.getElementById(id);
async function checkAutomation(){
 try{
  const res=await fetch('/api/owner-automation-readiness',{
   credentials:'same-origin',cache:'no-store',
   headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
  if(!res.ok)throw Error('status');
  const d=await res.json();
  if(d?.version!=='owner-automation-readiness-1'||typeof d.mailConfigured!=='boolean'||
     typeof d.archiveConfigurationReady!=='boolean'||!['none','google_sheets','postgres'].includes(d.storageBackend)||
     d.liveConnectionVerified!==false||d.formalPredictionVerified!==false||d.externalRequests!==0||d.writes!==0||
     (d.forecastDate!==null&&!/^20\d{2}-\d{2}-\d{2}$/.test(d.forecastDate))||
     !Array.isArray(d.missingEnvironmentKeys)||d.missingEnvironmentKeys.length>6||
     d.missingEnvironmentKeys.some(k=>typeof k!=='string'||!/^KEIBA_[A-Z_]+$/.test(k)))throw Error('format');
  $('automationForecast').textContent='前日暫定予想の登録日：'+(d.forecastDate||'未登録')+'（正式自動採点は未接続）';
  $('automationMail').textContent='Gmail：'+(d.mailConfigured?'設定あり・実通信は下の接続状況で確認':'未設定');
  $('automationArchive').textContent='発走前のサーバー保存：'+(d.archiveConfigurationReady?'設定あり・保存動作は未確認':'設定が必要');
  $('automationMissing').textContent=d.missingEnvironmentKeys.length?'不足・要確認の設定名：'+d.missingEnvironmentKeys.join('、'):'';
 }catch(_){
  $('automationForecast').textContent='自動化の設定状況を確認できません。';
  $('automationMail').textContent='';$('automationArchive').textContent='';$('automationMissing').textContent='';
 }
}
async function check(){
 $('setupStatus').textContent='接続を確認しています…';
 try{
  const res=await fetch('/api/owner-live-notes',{
   credentials:'same-origin',cache:'no-store',
   headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
  if(!res.ok)throw Error('status');
  const data=await res.json(),sync=data?.sync;
  if(sync?.configured&&sync.status==='接続済み')
   $('setupStatus').textContent='Gmail自動連携：接続済み。前日予想への自動上書きはしません。';
  else if(sync?.configured){
   const reason={
    calendar:'本日のレース情報が未登録です。非開催日にも表示されるため、接続不良とは限りません。下の「自動連携の実行状況を確認」で別途確認できます。',
    rejected:'Google側でリクエストが拒否されました。新しいトークンと公開設定を確認してください。',
    http:'GoogleへのアクセスがHTTPエラーになりました。WebアプリURLと公開設定を確認してください。',
    http_401:'HTTP 401：Google側で未認証として拒否されました。「アクセスできるユーザー」が「全員」か確認してください。',
    http_403:'HTTP 403：Google側でアクセス拒否です。「アクセスできるユーザー」が「全員」か確認してください。',
    http_404:'HTTP 404：URLのデプロイが見つからないか、Google側で一時的に応答を取得できません。URLとデプロイ状態を確認してください。',
    http_405:'HTTP 405：GoogleでPOSTリクエストが受け付けられていません。デプロイとdoPost関数を確認してください。',
    http_429:'HTTP 429：Google側の要求回数制限です。追加操作せず時間をおいて確認してください。',
    http_5xx:'HTTP 5xx：Google側の処理に問題があります。設定を変えず、あとで再確認してください。',
    non_json:'Googleから予期しない応答が返りました。Webアプリの公開設定やURLを確認してください。',
    network:'Googleへの通信が失敗またはタイムアウトしました。再確認してください。',
    format:'Googleから受け取った情報が検証条件に合っていません。'
   };
   $('setupStatus').textContent='連携設定あり。'+(reason[sync.issue]||'データ取得に問題があり、再確認が必要です。');
  }
  else $('setupStatus').textContent='まだGmail自動連携は未設定です。ChatGPTのGmail接続とは別に初回設定が必要です。';
 }catch(_){$('setupStatus').textContent='接続状況を確認できません。本人用アプリにログインして再試行してください。';}
}
async function checkAllocation(){
 const button=$('allocationSetupCheck'),status=$('allocationSetupStatus'),mail=$('mailSyncStatus');
 button.disabled=true;status.textContent='配分検証版の応答を確認しています…';mail.textContent='最終実行記録を確認しています…';
 try{
  const res=await fetch('/api/owner-allocation-readiness',{
   credentials:'same-origin',cache:'no-store',
   headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
  if(!res.ok)throw Error('status');
  const d=await res.json(),verified=['ready','review_disabled'].includes(d?.status);
  const configured=d?.status!=='not_configured',unconfirmed=d?.status==='unconfirmed';
  if(d?.version!=='arc-allocation-readiness-v1'||
     !['ready','review_disabled','not_configured','unconfirmed'].includes(d.status)||
     d.bridgeRequests!==Number(configured)||d.newJrdbRequests!==0||d.researchOnly!==true||d.actualPurchase!==false||
     d.allocationVersion!==(verified?'arc-same-budget-allocation-1':null)||
     d.resultMailEnabled!==(verified?d.status==='ready':null)||
     ['gmailReads','archiveReads','writes'].some(k=>d[k]!==(unconfirmed?null:0)))throw Error('format');
  const code=d.mailSyncStatus??'legacy',stamp=d.mailLastCheck??null;
  const timeStates=['recent','stale','outside_window'];
  if(!['legacy','not_observed','recent','stale','outside_window','not_configured','unconfirmed'].includes(code)||
     (timeStates.includes(code)?(!verified||typeof stamp!=='string'||!/^20\d{2}-\d{2}-\d{2} (?:09|1[0-6]):[0-5]\d$/.test(stamp)):stamp!==null))throw Error('mail health');
  mail.textContent={
   recent:'最終実行：'+stamp+'（JST・5分以内の成功記録）',
   stale:'最終実行：'+stamp+'（JST・5分超経過。GASの実行状況を確認）',
   outside_window:'最終実行：'+stamp+'（JST・現在は通常確認時間外）',
   legacy:'最終実行：未確認（現在のGAS版は時刻を返しません）',
   not_observed:'最終実行：成功記録がまだ確認できません。',
   not_configured:'最終実行：Gmail連携未設定。',
   unconfirmed:'最終実行：通信または時刻の確認ができません。'
  }[code];
  status.textContent={
   ready:'新版の応答確認：成績メール照合ON。結果画面で実データの同額比較を確認できます（未照合は別）。',
   review_disabled:'新版の応答確認：成績メール照合OFF。利用する場合は既存GASで enableArcResultMailReview を実行してください。',
   not_configured:'Render側のGAS連携設定が確認できません。既存の接続設定を確認してください。',
   unconfirmed:'新版の応答を確認できません。旧GAS版または通信不良の可能性があります。既存デプロイの新バージョン反映を確認してください。'
  }[d.status];
 }catch(_){status.textContent='新版の応答を確認できませんでした。ログインと接続を確認してください。';mail.textContent='最終実行：確認できません。';}
 finally{button.disabled=false;}
}
async function copy(){
 const b=$('setupCopy');b.disabled=true;
 $('copyStatus').textContent='コピー用コードを確認中…';
 try{
  const r=await fetch('/api/owner-gmail-script-code',{
   credentials:'same-origin',cache:'no-store',
   headers:{'X-Keiba-Request':'private','Accept':'text/plain'}});
  if(!r.ok)throw Error('read');
  const code=await r.text();
  if(code.length<1000||code.length>98304||!code.includes('installKeibaMailTrigger'))
   throw Error('source');
  try{
   if(!navigator?.clipboard?.writeText)throw Error('unsupported');
   await navigator.clipboard.writeText(code);
   $('copyStatus').textContent='コピーできたで！ Google Apps Scriptのコード欄へ貼り付けてな。';
  }catch(_){
   const box=$('setupCodeFallback');box.hidden=false;box.value=code;box.focus();box.select();
   $('copyStatus').textContent='自動コピーできなかったので、下のコード欄を長押しして「コピー」を選んでな。';
  }
 }catch(_){$('copyStatus').textContent='コピー用コードを取得できません。GitHubのCode.gsからコピーしてください。';}
 finally{b.disabled=false;}
}
$('setupCopy').onclick=copy;$('allocationSetupCheck').onclick=checkAllocation;$('setupCheck').onclick=()=>{check();checkAutomation();};check();checkAutomation();
})();'''

# Approved OWNER navigation, settings only; no data or permission changes.
CSS += """\nmain{padding-bottom:calc(90px + env(safe-area-inset-bottom,0px))}.arc-owner-bottom{position:fixed;z-index:20;bottom:0;left:50%;transform:translateX(-50%);width:min(100%,670px);display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;padding:8px 8px calc(8px + env(safe-area-inset-bottom,0px));background:#081321;border-top:1px solid #365473}.arc-owner-bottom a{display:grid;place-items:center;min-height:44px;color:#c6d8ea;text-decoration:none;font-size:14px;border-radius:8px}.arc-owner-bottom a[aria-current=page]{background:#12549b;color:#e6f6ff;box-shadow:0 0 12px #278fff66}.arc-owner-bottom a:focus-visible{outline:2px solid #a8dfff;outline-offset:-2px}"""
