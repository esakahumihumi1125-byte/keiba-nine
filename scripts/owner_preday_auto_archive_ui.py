"""Automatically preserve existing server-authored research, only on a verified archive.

No forecast creation, provider reads, new storage, device writes or purchase.
The protected server endpoint rechecks its own clock and first-write semantics.
"""
HTML_BLOCK = '<p class="hint arc-auto-archive-watch" id="fpAutoArchiveStatus" role="status" hidden></p>'

PROGRESS_JS = r"""
// Per-race source status uses only the already validated, date-scoped projections.
// A current forecast or a successful fetch alone is not proof of a saved receipt.
function raceProgressMatch(report,day,row){
 if(report?.date!==day||!Number.isInteger(row.field)||row.field<1||row.field>18)return null;
 const rows=report.races.filter(r=>r.track===row.track&&r.race===row.race&&r.time===row.time&&r.field===row.field);
 return rows.length===1?rows[0]:null;
}
function raceProgressLabels(row,day){
 const sokaku=raceProgressMatch(usableSokakuReport(day),day,row);
 const mark=raceProgressMatch(usableMarkReport(day),day,row);
 const preview=mark?.sourceStage==='wakusoku'?'枠速': '前情';
 const preday=mark&&markState==='fresh'
   ?preview+'：'+(mark.referenceAvailable?'確認済':'受信・印未確認')
   :mark?preview+'：再確認':'前情：未確認';
 const before=markBeforeOff(row,day);
 const live=liveNotes?.date===day?liveNotes.races.filter(x=>x.track===row.track&&x.race===row.race&&x.time===row.time):[];
 const paddock=before&&live.length===1&&(
  Array.isArray(row.rank)?paddockComparison(row,live[0],day,currentJstTime()):
  row.preview?markPaddockReference(row,day,liveNotes,currentJstTime()):null);
 const final=before&&Number.isInteger(row.field)&&row.field>=1&&row.field<=18&&stageFinal(row,day);
 const fixed=Boolean(archiveProofFor(day)?.keys.has(watchRaceKey(row)))||
  (archiveReadVerified&&!archiveBusy&&archiveDay===day&&Date.now()<archiveNext&&archiveCoverageKeys.has(watchRaceKey(row)));
 return [
  '想確：'+(sokaku?'番組確認':stageEarly(row,day)?'先行参考':'未確認'),
  preday,
  '直前：'+(!before?'予定時刻経過':final?'最終参考':paddock?'パドック参考':'未確認'),
  '固定記録：'+(fixed?'R単位で確認':'未確認')
 ];
}
function raceProgressStatus(row,day){
 const node=element('span');node.className='arc-race-progress';
 node.setAttribute('aria-label','このレースの参考資料・保存確認状況（固定は表示中の予想との同一性を示しません）');
 for(const label of raceProgressLabels(row,day))node.append(element('span',label));
 return node;
}
"""

WATCH_JS = r"""
// Only monitor the available, already validated mail projections. Never infer
// a delivery failure, an official schedule or an absent race from partial data.
const DELIVERY_WATCH_MS=5*60000;
function watchRaceKey(row){return row.track+'|'+row.race;}
function watchRaceNames(rows){
 return TRACKS.flatMap(track=>{
  const numbers=rows.filter(r=>r.track===track).map(r=>r.race).sort((a,b)=>a-b);
  return numbers.length?[track+' '+numbers.map(n=>n+'R').join('・')]:[];
 }).join('／');
}
function watchNearOff(row,day,now){
 const left=Date.parse(day+'T'+row.time+':00+09:00')-now;
 return Number.isFinite(left)&&left>0&&left<=DELIVERY_WATCH_MS;
}
function watchPaddockReady(row,day){
 if(liveNotes?.date!==day||!markBeforeOff(row,day))return false;
 const rows=liveNotes.races.filter(r=>r.track===row.track&&r.race===row.race&&r.time===row.time);
 if(rows.length!==1)return false;
 const live=rows[0],n=live.paddock,clock=/^(?:[01]\d|2[0-3]):[0-5]\d$/;
 if(!clock.test(live.observedAt)||live.observedAt>currentJstTime())return false;
 const mins=t=>Number(t.slice(0,2))*60+Number(t.slice(3));
 const lead=mins(row.time)-mins(live.observedAt);
 return lead>=2&&lead<=30&&Array.isArray(n)&&n.length>=1&&n.length<=5&&
  new Set(n).size===n.length&&n.every(x=>Number.isInteger(x)&&x>=1&&x<=row.field);
}
function deliveryWatch(day,schedule,mark,now){
 const planned=schedule?.date===day?schedule.races:[],numbered=mark?.date===day?mark.races:[];
 const front=planned.filter(r=>markBeforeOff(r,day)),frontReport=mark?.date===day;
 const byMark=new Map(numbered.map(r=>[watchRaceKey(r),r]));
 const missing=[],frontConflicts=[];
 if(frontReport){
  for(const row of front){
   const matched=byMark.get(watchRaceKey(row));
   if(matched&&(matched.time!==row.time||matched.field!==row.field))frontConflicts.push(row);
   else if(!matched||matched.sourceStage==='wakusoku'||!matched.referenceAvailable)missing.push(row);
  }
 }
 const groups=new Map();
 for(const row of [...planned,...numbered]){
  const key=watchRaceKey(row);
  if(!groups.has(key))groups.set(key,[]);
  groups.get(key).push(row);
 }
 const near=[],ready=[],waiting=[],conflicts=[];
 if(day===todayJst()){
  for(const rows of groups.values()){
   if(!rows.some(r=>watchNearOff(r,day,now)))continue;
   const row=rows[0];
   near.push(row);
   if(rows.some(r=>r.time!==row.time||r.field!==row.field)){conflicts.push(row);continue;}
   if(stageFinal(row,day)||watchPaddockReady(row,day))ready.push(row);
   else waiting.push(row);
  }
 }
 return {total:front.length,frontReport,missing,frontConflicts,near,ready,waiting,conflicts};
}
function renderDeliveryWatch(){
 const node=$('fpDeliveryWatch');
 if(!node)return;
 node.hidden=true;node.replaceChildren();
 const day=markExpectedDay(),today=todayJst();
 if(!validDate(day)||day<today||isNewYearClosed(day))return;
 const schedule=usableSokakuReport(day);
 const mark=markState==='fresh'?usableMarkReport(day):null;
 if(!schedule?.available&&!mark?.available){
  if(day===today&&(markEnabled||sokakuDay===day)){
   node.append(element('p','受信監視：予定番組未確認。開催有無・配信状況を判定できません。'));
   node.hidden=false;
  }
  return;
 }
 const checked=deliveryWatch(day,schedule,mark,Date.now());
 if(checked.total){
  const confirmed=checked.total-checked.missing.length-checked.frontConflicts.length;
  const front=element('p',checked.frontReport?
   '前情印（想確の発走前 '+checked.total+'R）：確認 '+confirmed+'R'+
   (checked.missing.length?'／未確認 '+checked.missing.length+'R：'+watchRaceNames(checked.missing):'')+
   (checked.frontConflicts.length?'／時刻・頭数相違 '+checked.frontConflicts.length+'R：'+watchRaceNames(checked.frontConflicts):'')+
   '。枠速だけでは前情確認としません。':
   '前情印：想確の発走前 '+checked.total+'Rとの現在の照合は未確認。');
  front.className='arc-delivery-front';node.append(front);
 }
 if(day===today&&checked.near.length){
  const line=element('p','発走予定5分以内（受信番組） '+checked.near.length+'R｜直前参考あり '+checked.ready.length+'R'+
   (checked.waiting.length?'／直前参考未確認 '+checked.waiting.length+'R：'+watchRaceNames(checked.waiting):'')+
   (checked.conflicts.length?'／時刻・頭数相違で保留 '+checked.conflicts.length+'R：'+watchRaceNames(checked.conflicts):''));
  line.className=checked.waiting.length||checked.conflicts.length?'arc-delivery-warning':'arc-delivery-ready';node.append(line);
 }
 if(node.children.length){
  node.append(element('p','画面内の確認 '+currentJstTime()+'｜受信資料のみ。JRA公式時刻・開催全体・メール未着は断定しません。'));
  node.hidden=false;
 }
}
"""

WATCH_CSS = """
#fpDeliveryWatch{margin:7px 0;padding:7px 9px;border:1px solid #4c7797;border-radius:8px;background:#10283e;color:#e1eff9;font-size:12px;line-height:1.45;overflow-wrap:anywhere}
#fpDeliveryWatch p{margin:3px 0}
#fpDeliveryWatch p:last-child{font-size:11px;color:#b9cfe0}
#fpDeliveryWatch .arc-delivery-warning{color:#ffce8c;font-weight:800}
#fpDeliveryWatch .arc-delivery-ready{color:#b4e8c3;font-weight:700}
"""

PROGRESS_CSS = """
.arc-auto-archive-watch{margin:7px 0;padding:7px 9px;border:1px solid #4c7797;border-radius:8px;background:#10283e;color:#e1eff9;font-size:12px;line-height:1.5;overflow-wrap:anywhere}
.arc-race-progress{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px;flex:0 0 100%;width:100%;margin:5px 0 2px;box-sizing:border-box;min-width:0}
.card .heading .arc-race-progress>span,.arc-mark-race-heading .arc-race-progress>span{font-size:clamp(11px,3vw,13px);line-height:1.4;font-weight:600;color:#c5e3f7;background:#152e44;border:1px solid #365c79;border-radius:5px;padding:4px 6px;overflow-wrap:anywhere}
"""

JS_BLOCK = r"""
const AUTO_ARCHIVE_RETRY_MS=300000,AUTO_ARCHIVE_URGENT_RETRY_MS=60000;
let autoArchiveEnabled=false,autoArchiveBusy=false,autoArchiveAttemptDay='',autoArchiveAttemptAt=0;
let autoArchiveProof=null,autoArchiveReadDay='',autoArchiveReadAt=0,autoArchiveMessage='',autoArchiveMessageDay='';
function autoArchiveRows(day,forecast,today){
 if(!forecast||forecast.date!==day||!validDate(day)||!validDate(today)||
    ![0,1,2].includes((Date.parse(day)-Date.parse(today))/86400000))return [];
 return forecast.races.filter(r=>r.status==='買い候補');
}
function autoArchiveOff(day,row){return Date.parse(day+'T'+row.time+':00+09:00');}
function autoArchivePlan(day,forecast,covered,now,today){
 if(!Number.isFinite(now)||!(covered instanceof Set))return [];
 return autoArchiveRows(day,forecast,today).filter(r=>
   !covered.has(watchRaceKey(r))&&now<autoArchiveOff(day,r)).map(watchRaceKey);
}
function autoArchiveNear(day,forecast,covered,now,today){
 return autoArchiveRows(day,forecast,today).filter(r=>
  !covered.has(watchRaceKey(r))&&watchNearOff(r,day,now));
}
function autoArchiveEligible(day){
 const forecast=serverForecast;
 return autoArchiveEnabled&&forecast?.date===day&&current===forecast&&hasDisplayForecast()&&
  !readOnlySelection()&&!isNewYearClosed(day)&&
  [0,1,2].includes((Date.parse(day)-Date.parse(todayJst()))/86400000)&&
  (typeof document==='undefined'||document.visibilityState!=='hidden');
}
// Evidence is a complete, validated server read (or the server's
// first-write/read-back response), not a local candidate or queued request.
function archiveProofFor(day){
 const age=Date.now()-(autoArchiveProof?.at??0);
 return autoArchiveProof?.day===day&&autoArchiveProof.ready&&age>=0&&age<AUTO_ARCHIVE_RETRY_MS
  ?autoArchiveProof:null;
}
function startAutoArchiveRead(day){
 autoArchiveReadDay=day;autoArchiveReadAt=Date.now();autoArchiveProof=null;
}
function rememberAutoArchiveRead(day,data,keys){
 if(autoArchiveEnabled)autoArchiveProof={day,at:Date.now(),
  ready:data.archiveEnabled===true&&data.persistentStorageReady===true,keys:new Set(keys)};
}
function urgentAutoArchiveRead(day){
 const now=Date.now();
 if(!autoArchiveEligible(day)||autoArchiveReadDay!==day||
    now-autoArchiveReadAt<AUTO_ARCHIVE_URGENT_RETRY_MS||
    (autoArchiveProof?.day===day&&!autoArchiveProof.ready)||
    knownPredayConflicts(day,serverForecast).length)return false;
 return autoArchiveNear(day,serverForecast,archiveProofFor(day)?.keys||new Set(),now,todayJst()).length>0;
}
function autoArchiveStatus(day,message){
 autoArchiveMessage=message;autoArchiveMessageDay=day;
 const node=$('fpAutoArchiveStatus');
 if(!node)return;
 node.hidden=false;
 node.textContent=day+'｜'+message;
}
function clearAutoArchiveStatus(){
 autoArchiveMessage='';autoArchiveMessageDay='';
 const node=$('fpAutoArchiveStatus');
 if(node){node.hidden=true;node.textContent='';}
}
function noteAutoArchiveReadFailure(day){
 autoArchiveProof=null;
 if(autoArchiveEligible(day))autoArchiveStatus(day,'サーバー保存照合に失敗。固定状況は未確認、次の確認時に再照合します。');
 else clearAutoArchiveStatus();
}
function renderAutoArchiveStatus(){
 const node=$('fpAutoArchiveStatus'),day=markExpectedDay();
 if(!node)return;
 if(!autoArchiveEligible(day)){clearAutoArchiveStatus();return;}
 const rows=autoArchiveRows(day,serverForecast,todayJst()),proof=archiveProofFor(day),now=Date.now();
 const message=autoArchiveMessageDay===day?autoArchiveMessage:'';
 let line=day+'｜買い候補の固定確認：';
 if(!proof)line+='未確認（対象 '+rows.length+'R）。保存の有無は断定しません。';
 else{
  const absent=rows.filter(r=>!proof.keys.has(watchRaceKey(r)));
  const pending=absent.filter(r=>now<autoArchiveOff(day,r));
  const passed=absent.filter(r=>now>=autoArchiveOff(day,r));
  line+=(rows.length-absent.length)+'/'+rows.length+'R（R単位）。'+
   (pending.length?' 発走前の記録未確認 '+pending.length+'R：'+watchRaceNames(pending)+'。':'')+
   (passed.length?' 予定時刻経過・記録未確認 '+passed.length+'R：'+watchRaceNames(passed)+'。':'');
 }
 node.textContent=line+(message?' '+message:'')+' 記録は研究用・公式時刻未照合・初回保存のみ。';
 node.hidden=false;
}
function autoArchiveResult(data,day){
 if(!data||data.schema!=='keiba-nine-owner-server-receipt-v1'||data.archiveEnabled!==true||
    data.actualPurchase!==false||data.officialScheduleVerified!==false||
    typeof data.available!=='boolean'||!Number.isInteger(data.archiveRecordCount)||
    data.archiveRecordCount<0||data.archiveRecordCount>36||
    !Array.isArray(data.receipts)||data.receipts.length!==data.archiveRecordCount||
    data.available!==(data.receipts.length>0))throw Error('archive write result');
 const seen=new Set();
 for(const item of data.receipts){
  const p=item?.snapshot,k=p?.track+'|'+p?.race;
  if(!p||p.date!==day||!TRACKS.includes(p.track)||!Number.isInteger(p.race)||p.race<1||p.race>12||
     seen.has(k)||p.sourceKind!=='prestart-locked'||p.actualPurchase!==false||
     p.scheduleVerified!==false||p.predictionVerified!==false||
     !/^[0-9a-f]{64}$/.test(item.signature||'')||
     !Number.isFinite(Date.parse(p.lockedAt))||!Number.isFinite(Date.parse(p.scheduledOffAt))||
     Date.parse(p.lockedAt)>=Date.parse(p.scheduledOffAt)||
     !Array.isArray(p.trifectaTickets)||p.trifectaTickets.length<1||p.trifectaTickets.length>48||
     !Array.isArray(p.trioTickets)||p.trioTickets.length!==0)throw Error('archive receipt');
  const unique=new Set();
  for(const t of p.trifectaTickets){
   if(!Array.isArray(t)||t.length!==3||t.some(n=>!Number.isInteger(n)||n<1||n>18)||
      new Set(t).size!==3||unique.has(t.join('-')))throw Error('archive ticket');
   unique.add(t.join('-'));
  }
  seen.add(k);
 }
 return seen;
}
async function maybeAutoArchivePreday(day,data,covered){
 const forecast=serverForecast;
 if(!autoArchiveEligible(day)){clearAutoArchiveStatus();return;}
 if(data.archiveEnabled!==true||data.persistentStorageReady!==true){
  autoArchiveStatus(day,'自動固定は保留（サーバー保存未確認）。端末保存への切替はしません。');return;
 }
 const now=Date.now(),today=todayJst();
 const pending=autoArchivePlan(day,forecast,covered,now,today);
 if(!pending.length){
  autoArchiveStatus(day,'発走前の未固定買い候補はありません。確認済み固定記録 '+covered.size+'R（研究用）。');return;
 }
 // Existing endpoint archives by date, not an individual race.
 // A known programme discrepancy cannot be cleared by a failed mail refresh.
 if(knownPredayConflicts(day,forecast).length){
  autoArchiveStatus(day,'頭数・予定時刻の相違を確認。日単位の自動固定は保留（既存記録は変更しません）。');return;
 }
 const interval=autoArchiveNear(day,forecast,covered,now,today).length?AUTO_ARCHIVE_URGENT_RETRY_MS:AUTO_ARCHIVE_RETRY_MS;
 if(autoArchiveBusy||(autoArchiveAttemptDay===day&&now-autoArchiveAttemptAt<interval))return;
 autoArchiveBusy=true;
 autoArchiveAttemptDay=day;autoArchiveAttemptAt=now;
 autoArchiveStatus(day,'登録済み参考予想の未固定 '+pending.length+'Rを自動固定中。');
 try{
  const response=await fetch('/api/owner-freeze-preday',{
   method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'X-Keiba-Request':'private','Content-Type':'application/json','Accept':'application/json'},
   body:JSON.stringify({date:day,archiveRequired:true})});
  if(!response.ok)throw Error('archive save unavailable');
  const saved=autoArchiveResult(await response.json(),day);
  if(current!==forecast)return;
  // Archive response represents the complete day; a vanished previously
  // verified receipt is inconsistent, not a new trustworthy confirmation.
  if([...covered].some(key=>!saved.has(key))){autoArchiveProof=null;throw Error('archive discrepancy');}
  autoArchiveProof={day,at:Date.now(),ready:true,keys:saved};
  const confirmed=pending.filter(key=>saved.has(key)).length;
  autoArchiveStatus(day,'自動固定を確認 '+confirmed+'/'+pending.length+'R・固定記録 '+saved.size+
   'R（研究用、公式時刻未照合）。初回記録は上書きなし。実購入なし。');
 }catch(_){
  if(current===forecast)autoArchiveStatus(day,'自動固定は未確認。既存記録は維持し、次の確認時に再試行します。');
 }finally{autoArchiveBusy=false;}
}

"""


def attach_auto_archive(html, js, css):
    fn_anchor = 'async function loadArchiveFallback(autoRouteDay=null,calendar=null){'
    skip_anchor = (' if(hasDisplayForecast()&&current.races.length>=36){\n'
                   '  renderArchiveSelection();return;\n }\n')
    entry_anchor = '  basicReadVerified=true;\n'
    error_anchor = " }catch(_){archiveNotesSlots=[];archiveCards=[];host.replaceChildren();status.textContent=day+'の固定記録は未確認。';}"
    capability_anchor = "  setPrestartMaterialReport(result?.prestartMaterialReference);"
    reset_anchor = "  serverForecast=null;chatAlpha=null;chatAlphaDay='';chatAlphaNext=0;++chatAlphaSeq;"
    watch_html_anchor = '<div class="race-step" id="fpRaceStep" hidden>'
    watch_refresh_anchor = "  finally{ownerReadsBusy=false;}"
    throttle_anchor = " if(archiveDay===day&&Date.now()<archiveNext){"
    read_start_anchor = " archiveBusy=true;archiveDay=day;archiveNext=Date.now()+300000;"
    authored_anchor = "  card.append(head);\n  if(r.points>35){"
    mark_anchor = " heading.className='arc-mark-race-heading';body.append(heading);"
    if html.count(watch_html_anchor)!=1 or any(js.count(a)!=1 for a in
            (fn_anchor,skip_anchor,entry_anchor,error_anchor,capability_anchor,reset_anchor,authored_anchor,mark_anchor,watch_refresh_anchor,throttle_anchor,read_start_anchor)):
        raise ValueError("auto archive integration anchors changed")
    html=html.replace(watch_html_anchor,'<div id="fpDeliveryWatch" role="status" hidden></div>'+HTML_BLOCK+watch_html_anchor,1)
    js=js.replace(watch_refresh_anchor,"  finally{ownerReadsBusy=false;renderDeliveryWatch();renderAutoArchiveStatus();}",1)
    js=js.replace(throttle_anchor," if(archiveDay===day&&Date.now()<archiveNext&&!urgentAutoArchiveRead(day)){",1)
    js=js.replace(read_start_anchor,read_start_anchor+"\n startAutoArchiveRead(day);",1)
    # Same archive read even if all 36 live rows exist; missing archived rows
    # must not be inferred from a live/current forecast.
    js=js.replace(fn_anchor,PROGRESS_JS+"\n"+WATCH_JS+"\n"+JS_BLOCK+"\n"+fn_anchor,1)
    js=js.replace(authored_anchor,authored_anchor.replace("card.append(head);","head.append(raceProgressStatus(r,current.date));card.append(head);"),1)
    js=js.replace(mark_anchor,mark_anchor.replace("body.append(heading);","heading.append(raceProgressStatus(row,day));body.append(heading);"),1)
    css+=PROGRESS_CSS+WATCH_CSS
    js=js.replace(skip_anchor,skip_anchor.replace("if(hasDisplayForecast()", "if(!autoArchiveEnabled&&hasDisplayForecast()"),1)
    js=js.replace(capability_anchor,capability_anchor+"\n  autoArchiveEnabled=result?.autoArchiveEnabled===true; if(!autoArchiveEnabled){autoArchiveProof=null;clearAutoArchiveStatus();}",1)
    js=js.replace(reset_anchor,reset_anchor+"\n  autoArchiveEnabled=false;autoArchiveProof=null;clearAutoArchiveStatus();",1)
    js=js.replace(entry_anchor,entry_anchor+"  rememberAutoArchiveRead(day,data,seen);\n  await maybeAutoArchivePreday(day,data,seen);\n",1)
    js=js.replace(error_anchor,error_anchor.replace("status.textContent=", "noteAutoArchiveReadFailure(day);status.textContent="),1)
    html=html.replace("20270101-opponent-folder-factor-readiness-materials-prestart-breakdown",
                      "20270101-opponent-folder-factor-readiness-materials-prestart-breakdown-auto-archive-race-progress-delivery-watch-save-confirmation")
    return html,js,css
