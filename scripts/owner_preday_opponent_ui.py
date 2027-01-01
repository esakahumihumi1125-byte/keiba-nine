"""Local, opt-in opponent reference in the normal owner prediction page.

The imported report is held only in browser memory. It is never passed into
formal score, candidate, receipt, result, network, or storage code.
Only an explicitly granted read-only folder handle may be remembered locally.
"""
HTML_BLOCK = """<details id="fpOpponentLocalPanel" class="arc-opponent-local">
<summary>対戦相手補正・PC参考順位</summary>
<p class="hint">開催日に一致するPCの相手補正JSONだけを自動表示。相手補正JSON専用フォルダを指定してください。フォルダ許可のみ端末に記憶し、JSON本体の送信・保存や正式採点への反映はしません。</p>
<button id="fpOpponentFolderConnect" type="button">自動読み込みフォルダを指定</button>
<button id="fpOpponentFolderForget" type="button" disabled>自動読み込みを解除</button>
<p class="hint" id="fpOpponentFolderStatus" role="status">フォルダ未設定</p>
<label for="fpOpponentLocalFile">相手補正JSON</label>
<input id="fpOpponentLocalFile" type="file" accept=".json,application/json">
<button id="fpOpponentLocalClear" type="button" disabled>参考資料を閉じる（当日停止）</button>
<p class="hint" id="fpOpponentLocalStatus" role="status">資料未選択</p>
<label for="fpOpponentLocalRace">資料内のレース</label>
<select id="fpOpponentLocalRace" disabled></select>
<div id="fpOpponentLocalPreview"></div>
</details>"""

CSS_BLOCK = """
.arc-opponent-local,.arc-opponent-race{border:1px solid #436784;border-radius:9px;padding:8px;margin:8px 0;background:#10263b;color:#e2edf7;min-width:0}
.arc-opponent-local>summary,.arc-opponent-race>summary{padding:8px 4px;color:#bde7ff;font-weight:800;cursor:pointer}
.arc-opponent-local input,.arc-opponent-local select,.arc-opponent-local button{display:block;width:100%;max-width:100%;margin:4px 0 8px;min-height:40px}
.arc-opponent-local label{font-size:12px;font-weight:700}
.arc-opponent-local input{font-size:12px}
.arc-opponent-race p,.arc-opponent-local p{font-size:12px;line-height:1.4;overflow-wrap:anywhere}
.arc-opponent-race .arc-score-audit-table td,.arc-opponent-local .arc-score-audit-table td{font-size:12px}
.arc-opponent-outside{color:#f2ca81;font-weight:700}
"""

JS_BLOCK = r"""
// JRDB venue codes are not in the UI's display order.
const OPPONENT_VENUES=['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'];
const OPPONENT_LOCAL_LIMIT=500000;
function validateOpponentLocalReport(report,day){
 const fail=()=>{throw Error('opponent_local_invalid');};
 const integer=(v,a,b)=>Number.isInteger(v)&&v>=a&&v<=b;
 const finite=v=>typeof v==='number'&&Number.isFinite(v)&&v>=-.25&&v<=1.25;
 if(!validDate(day)||!report||report.schema!=='arc-owner-opponent-shadow-v1'||
    report.target_date!==day||report.coefficient!==0.5||report.lookback_days!==365||
    report.minimum_history!==2||report.minimum_corrected_history!==2||
    report.prior_only!==true||report.research_only!==true||
    ['prestart_snapshot_verified','jra_official_verified','official_factor_weights_changed',
     'official_forecast_saved','purchase_or_return_calculated'].some(k=>report[k]!==false)||
    !Array.isArray(report.races)||report.races.length<1||report.races.length>48||
    report.program_races!==report.races.length||report.orphan_entry_races!==0||
    !integer(report.full_field_races,0,report.races.length))fail();
 const seen=new Set(),races=[];
 let full=0;
 for(const item of report.races){
  if(!item||typeof item.race_key!=='string'||
     !/^(?:0[1-9]|10)\d{2}[0-9a-f]{2}(?:0[1-9]|1[012])$/.test(item.race_key)||
     item.race_key.slice(2,4)!==day.slice(2,4)||
     !['research_full_field','history_incomplete','entry_integrity_hold'].includes(item.status)||
     item.full_field!==(item.status==='research_full_field')||
     !Array.isArray(item.runners)||item.runners.length>18)fail();
  const track=OPPONENT_VENUES[Number(item.race_key.slice(0,2))-1],
   race=Number(item.race_key.slice(-2)),key=track+'|'+race;
  if(seen.has(key))fail();seen.add(key);
  if(item.status==='entry_integrity_hold'){
   if(item.runners.length!==0||item.evaluated_horses!==0||item.score_changed_horses!==0||
      !(item.declared_horses===null||integer(item.declared_horses,4,99)))fail();
   races.push({track,race,key,field:null,status:item.status,runners:[]});continue;
  }
  const n=item.declared_horses;
  if(!integer(n,4,18)||item.runners.length!==n||
     !integer(item.evaluated_horses,0,n)||!integer(item.score_changed_horses,0,item.evaluated_horses))fail();
  const nums=item.runners.map(h=>h?.horse_number);
  if(nums.some(v=>!integer(v,1,18))||new Set(nums).size!==n)fail();
  let evaluated=0;
  for(const h of item.runners){
   const a=h.baseline_research_value,b=h.candidate_research_value;
   if(a===null&&b===null){
    if(h.baseline_rank_range!==null||h.candidate_rank_range!==null)fail();
   }else{
    if(!finite(a)||!finite(b))fail();evaluated++;
   }
   if(!item.full_field&&(h.baseline_rank_range!==null||h.candidate_rank_range!==null))fail();
  }
  if(evaluated!==item.evaluated_horses||item.full_field!==(evaluated===n))fail();
  if(item.full_field){
   full++;
   // Check the reported ranges from the complete numerical fields.
   // Never break a tied cutoff by horse number.
   for(const [valueKey,rankKey] of [['baseline_research_value','baseline_rank_range'],
                                     ['candidate_research_value','candidate_rank_range']]){
    const values=item.runners.map(h=>h[valueKey]);
    for(const h of item.runners){
     const range=h[rankKey],value=h[valueKey];
     if(!Array.isArray(range)||range.length!==2||
        range[0]!==1+values.filter(v=>v>value).length||
        range[1]!==values.filter(v=>v>=value).length)fail();
    }
   }
  }
  // Strip the license-derived individual values immediately. Only ranks and
  // coordinates remain in memory. No validated input is passed to the server.
  races.push({track,race,key,field:n,status:item.status,
   runners:item.full_field?item.runners.map(h=>({number:h.horse_number,
      before:h.baseline_rank_range.slice(),after:h.candidate_rank_range.slice()})):[]});
 }
 if(full!==report.full_field_races)fail();
 return {date:day,races,full};
}
function opponentRaceComparison(report,day,row,field,candidates){
 if(!report||report.date!==day||!row||!Number.isInteger(field)||field<4||field>18||
    !Array.isArray(candidates)||!candidates.length||new Set(candidates).size!==candidates.length||
    candidates.some(n=>!Number.isInteger(n)||n<1||n>field))return null;
 const found=report.races.find(r=>r.track===row.track&&r.race===row.race);
 if(!found||found.status!=='research_full_field'||found.field!==field||
    found.runners.length!==field)return null;
 // The existing owner data confirms a field count but has no stable horse ID.
 // Require a complete contiguous number set; never call it identity verified.
 const numbers=new Set(found.runners.map(h=>h.number));
 if(numbers.size!==field||Array.from({length:field},(_,i)=>i+1).some(n=>!numbers.has(n)))return null;
 return {race:found,definiteOutside:found.runners.filter(h=>h.after[1]<=3&&!candidates.includes(h.number)).map(h=>h.number).sort((a,b)=>a-b),
   possibleOutside:found.runners.filter(h=>h.after[0]<=3&&h.after[1]>3&&!candidates.includes(h.number)).map(h=>h.number).sort((a,b)=>a-b),
   candidates:[...candidates]};
}
const opponentRankLabel=r=>r[0]===r[1]?String(r[0]):r[0]+'〜'+r[1];
function opponentRankTable(race,comp=null){
 const headers=['馬番','補正前順位','補正後順位'];
 if(comp)headers.push('ARC参考候補');
 const rows=[...race.runners].sort((a,b)=>a.after[0]-b.after[0]||a.number-b.number).map(h=>{
  const horse=element('td');
  horse.append(numberChip(h.number,comp?race.field:null));
  const cells=[horse,opponentRankLabel(h.before),opponentRankLabel(h.after)];
  if(comp){
   const candidate=element('td',comp.candidates.includes(h.number)?'候補内':'候補外');
   if(!comp.candidates.includes(h.number)&&h.after[0]<=3)candidate.className='arc-opponent-outside';
   cells.push(candidate);
  }
  return cells;
 });
 return auditTable(headers,rows);
}
let opponentLocalDay='',opponentLocalReport=null,opponentLocalChoice='',opponentLocalGeneration=0,
 opponentLocalMessage='',opponentLocalSource='',opponentPausedDay='';
function paintOpponentLocal(){
 const status=$('fpOpponentLocalStatus'),selector=$('fpOpponentLocalRace'),
  preview=$('fpOpponentLocalPreview'),clear=$('fpOpponentLocalClear');
 if(!status||!selector||!preview||!clear)return;
 selector.replaceChildren();preview.replaceChildren();
 clear.disabled=!opponentLocalReport&&!opponentLocalMessage;
 if(!opponentLocalReport){
  selector.disabled=true;status.textContent=opponentLocalMessage||opponentLocalDay+'｜資料未選択。開催日が一致するJSONを選んでください。';return;
 }
 const report=opponentLocalReport;
 status.textContent=report.date+'｜'+(opponentLocalSource==='auto'?'自動読込':'手動読込')+'｜資料 '+report.races.length+'R、全頭評価 '+report.full+'R。ARCの照合済みレース数ではありません。';
 selector.disabled=false;
 if(!report.races.some(r=>r.key===opponentLocalChoice))
  opponentLocalChoice=(report.races.find(r=>r.status==='research_full_field')||report.races[0]).key;
 for(const race of report.races){
  const option=element('option',race.track+' '+race.race+'R'+(race.status==='research_full_field'?'':'（保留）'));
  option.value=race.key;selector.append(option);
 }
 selector.value=opponentLocalChoice;
 const race=report.races.find(r=>r.key===opponentLocalChoice);
 if(!race||race.status!=='research_full_field'){
  preview.append(element('p','全頭の評価・出走資料が揃わないため順位を表示しません。'));return;
 }
 preview.append(element('p','PC資料単独の参考順位。ARCの出走・馬の同一性・発走前取得時刻は未照合。'),
                opponentRankTable(race));
}
// Only the consented handle is persisted. Never persist JSON, quotes, ranks, or paths.
const OPPONENT_FOLDER_DB='arc-owner-opponent-folder-v1';
let opponentFolder=null,opponentFolderEpoch=0,opponentFolderStarted=false,
 opponentFolderBusy=null,opponentFolderFingerprint='',opponentFolderMessage='フォルダ未設定',
 opponentFolderRemember=Promise.resolve(),opponentFolderRememberFailed=false;
function opponentFolderSupported(){
 return typeof window!=='undefined'&&typeof window.showDirectoryPicker==='function';
}
function opponentFolderStore(action,handle){
 return new Promise((resolve,reject)=>{
  if(typeof indexedDB==='undefined'){reject(Error('storage unavailable'));return;}
  const open=indexedDB.open(OPPONENT_FOLDER_DB,1);
  open.onupgradeneeded=()=>open.result.createObjectStore('permission');
  open.onerror=()=>reject(open.error);
  open.onsuccess=()=>{
   const db=open.result;
   let tx,request;
   try{
    tx=db.transaction('permission',action==='get'?'readonly':'readwrite');
    const store=tx.objectStore('permission');
    request=action==='get'?store.get('folder'):action==='put'?store.put(handle,'folder'):store.delete('folder');
   }catch(e){db.close();reject(e);return;}
   tx.oncomplete=()=>{db.close();resolve(request.result);};
   tx.onabort=tx.onerror=()=>{db.close();reject(tx.error||Error('storage failed'));};
  };
 });
}
function rememberOpponentFolder(action,handle){
 // Serialize user decisions so a delayed write cannot undo an explicit disconnect.
 opponentFolderRemember=opponentFolderRemember.catch(()=>{}).then(()=>opponentFolderStore(action,handle));
 return opponentFolderRemember;
}
function paintOpponentFolder(){
 const connect=$('fpOpponentFolderConnect'),forget=$('fpOpponentFolderForget'),status=$('fpOpponentFolderStatus');
 if(!connect||!forget||!status)return;
 connect.disabled=!opponentFolderSupported();
 connect.textContent=opponentFolder?'アクセスを再許可・再読込':'自動読み込みフォルダを指定';
 forget.disabled=!opponentFolder;
 status.textContent=opponentFolderSupported()?opponentFolderMessage+(opponentFolderRememberFailed?'｜フォルダ記憶不可・この画面中のみ':'')+'｜開催日一致のJSONのみ。未作成の資料は自動生成されません。':'このブラウザはフォルダ自動読込に非対応。下のファイル選択を使用してください。';
}
async function readOpponentFile(selected,day){
 if(!selected||selected.size<1||selected.size>OPPONENT_LOCAL_LIMIT)throw Error('size');
 const text=await selected.text();
 if(text.length>OPPONENT_LOCAL_LIMIT)throw Error('size');
 return validateOpponentLocalReport(JSON.parse(text),day);
}
async function checkOpponentFolder(day){
 if(!opponentFolder||!validDate(day)||opponentLocalDay!==day||
    opponentPausedDay===day||opponentLocalSource==='manual')return;
 const generation=opponentLocalGeneration,epoch=opponentFolderEpoch,folder=opponentFolder;
 if(opponentFolderBusy?.generation===generation&&opponentFolderBusy?.epoch===epoch)return;
 const job={generation,epoch};opponentFolderBusy=job;
 const current=()=>opponentFolderEpoch===epoch&&opponentLocalGeneration===generation&&opponentLocalDay===day;
 const finish=(message,report=null,fingerprint='')=>{
  if(!current())return;
  const changed=opponentFolderMessage!==message||opponentLocalReport!==report;
  opponentFolderMessage=message;opponentFolderFingerprint=fingerprint;
  opponentLocalReport=report;opponentLocalSource=report?'auto':'';
  if(!report)opponentLocalChoice='';
  if(changed)render();else paintOpponentFolder();
 };
 try{
  const permission=await folder.queryPermission({mode:'read'});
  if(!current())return;
  if(permission!=='granted'){finish('フォルダアクセスの再許可が必要です');return;}
  const handle=await folder.getFileHandle('ARC_RACE_OPPONENT_'+day+'.json',{create:false});
  if(!current())return;
  const selected=await handle.getFile();
  if(!current())return;
  const fingerprint=day+'|'+selected.size+'|'+selected.lastModified;
  if(opponentLocalSource==='auto'&&opponentFolderFingerprint===fingerprint)return;
  const report=await readOpponentFile(selected,day);
  finish(day+'｜自動読込済み',report,fingerprint);
 }catch(e){
  finish(e?.name==='NotFoundError'?day+'｜該当JSON待ち（古い資料は使用しません）':
      day+'｜フォルダ・資料を確認してください。自動表示なし');
 }finally{if(opponentFolderBusy===job)opponentFolderBusy=null;}
}
function resetOpponentDocument(){
 ++opponentLocalGeneration;opponentLocalReport=null;opponentLocalChoice='';
 opponentLocalMessage='';opponentLocalSource='';opponentFolderFingerprint='';
 const file=$('fpOpponentLocalFile');if(file)file.value='';
}
function setupOpponentFolder(day){
 const connect=$('fpOpponentFolderConnect'),forget=$('fpOpponentFolderForget');
 if(!connect||!forget||!opponentFolderSupported()){paintOpponentFolder();return;}
 connect.onclick=async()=>{
  const epoch=++opponentFolderEpoch;const previous=opponentFolder;
  try{
   // The picker/request is invoked directly from this user gesture.
   const selected=previous||await window.showDirectoryPicker({mode:'read',id:'arc-opponent-folder'});
   const permission=previous?await previous.requestPermission({mode:'read'}):await selected.queryPermission({mode:'read'});
   if(epoch!==opponentFolderEpoch)return;
   opponentFolder=selected;opponentFolderRememberFailed=false;opponentPausedDay='';resetOpponentDocument();
   opponentFolderMessage=permission==='granted'?'指定フォルダを確認中':'アクセス再許可が必要です';
   render();
   // File contents never enter this store.
   checkOpponentFolder(opponentLocalDay);
   try{await rememberOpponentFolder('put',selected);}catch(_){
    if(epoch===opponentFolderEpoch){opponentFolderRememberFailed=true;paintOpponentFolder();}
   }
  }catch(_){
   if(epoch===opponentFolderEpoch){
    opponentFolderMessage='フォルダが選択されていません。必要なら再度指定してください';paintOpponentFolder();
   }
  }
 };
 forget.onclick=async()=>{
  const epoch=++opponentFolderEpoch;opponentFolder=null;opponentFolderRememberFailed=false;opponentPausedDay='';
  resetOpponentDocument();opponentFolderMessage='自動読み込み解除済み';render();
  try{await rememberOpponentFolder('delete');}
  catch(_){if(epoch===opponentFolderEpoch){opponentFolderMessage='この画面では解除済み。記憶削除に失敗したためブラウザのサイトデータも消してください';paintOpponentFolder();}}
 };
 if(!opponentFolderStarted){
  opponentFolderStarted=true;
  const epoch=opponentFolderEpoch;
  opponentFolderStore('get').then(handle=>{
   if(epoch!==opponentFolderEpoch||!handle||handle.kind!=='directory')return;
   opponentFolder=handle;opponentFolderMessage='記憶済みフォルダを確認中';paintOpponentFolder();
   checkOpponentFolder(opponentLocalDay);
  }).catch(()=>{});
  window.addEventListener('focus',()=>checkOpponentFolder(opponentLocalDay));
  window.setInterval(()=>{if(!document.hidden)checkOpponentFolder(opponentLocalDay);},60000);
 }
 paintOpponentFolder();
}
function syncOpponentLocal(day){
 const file=$('fpOpponentLocalFile'),clear=$('fpOpponentLocalClear'),selector=$('fpOpponentLocalRace');
 if(!file||!clear||!selector||!$('fpOpponentLocalStatus')||!$('fpOpponentLocalPreview'))return;
 const changedDay=opponentLocalDay!==day;
 if(changedDay){
  resetOpponentDocument();opponentLocalDay=day;opponentPausedDay='';
  if(opponentFolder)opponentFolderMessage=day+'｜該当資料を確認中';
 }
 selector.onchange=()=>{opponentLocalChoice=selector.value;paintOpponentLocal();};
 clear.onclick=()=>{
  resetOpponentDocument();opponentPausedDay=day;opponentLocalMessage='当日の参考資料を閉じました。再開するにはフォルダを再読込してください。';render();
 };
 file.onchange=async()=>{
  const selected=file.files?.[0],generation=++opponentLocalGeneration;
  opponentLocalReport=null;opponentLocalChoice='';opponentLocalSource='manual';opponentLocalMessage='読み込み中…';
  render();
  try{
   const report=await readOpponentFile(selected,day);
   if(generation!==opponentLocalGeneration||opponentLocalDay!==day)return;
   opponentLocalReport=report;opponentLocalMessage='';
  }catch(_){
   if(generation!==opponentLocalGeneration||opponentLocalDay!==day)return;
   opponentLocalReport=null;opponentLocalMessage='資料を表示できません。開催日・形式・500KB以内のJSONを確認してください。';
  }
  if(generation===opponentLocalGeneration&&opponentLocalDay===day)render();
 };
 setupOpponentFolder(day);
 paintOpponentLocal();
 if(changedDay)checkOpponentFolder(day);
}
function appendOpponentRaceReference(host,day,row,field,candidates){
 const comp=opponentRaceComparison(opponentLocalReport,day,row,field,candidates);
 if(!comp)return;
 const details=element('details');details.className='arc-opponent-race';
 details.append(element('summary','対戦相手補正の参考順位（PC資料・全'+field+'頭）'));
 const note=element('p','開催日・場・R・頭数と連続馬番の形式一致。馬の同一性・発走前取得時刻・JRA照合は未確認。候補・正式点・買い目は変更しません。');
 details.append(note);
 if(comp.definiteOutside.length)details.append(element('p','補正上位3頭・ARC候補外：'+comp.definiteOutside.join('・')+'番（確認用）'));
 if(comp.possibleOutside.length)details.append(element('p','同点で上位3頭の可能性・ARC候補外：'+comp.possibleOutside.join('・')+'番（確認用）'));
 details.append(opponentRankTable(comp.race,comp));
 host.append(details);
}
"""


def attach_opponent_local(html, js, css):
    """Attach only to the main authenticated owner forecast page."""
    html_anchor = '</section><details class="arc-admin" id="arcResearchSettings">'
    js_anchor = "function render(){"
    day_anchor = "const day=requestedDay||(hasDisplayForecast()?current.date:archiveCandidateDay());\n $('fpDay').value=day;"
    main_anchor = "appendScoreAudit(card,scoreInfo,current.date,r,frameField);"
    mark_anchor = "appendScoreAudit(body,scoreInfo,day,row,frameField);"
    if html.count(html_anchor)!=1 or any(js.count(a)!=1 for a in
            (js_anchor,day_anchor,main_anchor,mark_anchor)):
        raise ValueError("owner opponent integration anchors changed")
    html=html.replace(html_anchor,'</section>'+HTML_BLOCK+'<details class="arc-admin" id="arcResearchSettings">',1)
    html=html.replace('20270101-score-audit','20270101-opponent-folder')
    js=js.replace(js_anchor,JS_BLOCK+"\n"+js_anchor,1)
    js=js.replace(day_anchor,day_anchor+"\n syncOpponentLocal(day);",1)
    js=js.replace(main_anchor,main_anchor+"\n  appendOpponentRaceReference(card,current.date,r,frameField,stageCandidateOrder(latestStage?.formation||r));",1)
    js=js.replace(mark_anchor,mark_anchor+"\n appendOpponentRaceReference(body,day,row,frameField,(finalStage?.formation||pd?.revised||row.preview)?stageCandidateOrder(finalStage?.formation||pd?.revised||row.preview):null);",1)
    return html,js,css+CSS_BLOCK
