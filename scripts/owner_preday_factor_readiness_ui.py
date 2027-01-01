"""Read-only visibility into incomplete normalized research points."""
HTML_BLOCK = """<details class="arc-factor-readiness" id="fpFactorReadiness"><summary id="fpFactorReadinessSummary">10項目の採点状況</summary><div id="fpFactorReadinessBody"></div></details>"""
JS_BLOCK = r"""
const FACTOR_MATERIAL_KEYS=['pedigree','draw_weight'];

let prestartMaterialReport=null;
const PRESTART_MATERIAL_LABELS={bodyWeight:'馬体重',weightChange:'前走からの増減',paddock:'パドック',bodyState:'馬体状態コード'};
function prestartMaterialValid(d){
 if(!d||d.version!=='owner-prestart-material-reference-1'||d.date!==todayJst()||
    d.researchOnly!==true||d.sourceTimestampVerified!==false||d.officialJraVerified!==false||
    d.formalScoreReady!==false||d.actualPurchase!==false||d.newProviderRequests!==0||
    !Array.isArray(d.races)||d.races.length<1||d.races.length>36||d.raceCount!==d.races.length)return false;
 if(typeof d.capturedAt!=='string'||!/^20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?\+09:00$/.test(d.capturedAt))return false;
 const at=Date.parse(d.capturedAt),age=Date.now()-at;
 if(!Number.isFinite(at)||age<0||age>=600000||
    new Date(at+9*3600000).toISOString().slice(0,10)!==d.date)return false;
 const found=new Set(),keys=['matchedRows',...Object.keys(PRESTART_MATERIAL_LABELS)];
 for(const r of d.races){
  const key=r?.track+'|'+r?.race,c=r?.counts;
  if(!r||!TRACKS.includes(r.track)||!Number.isInteger(r.race)||r.race<1||r.race>12||found.has(key)||
     !/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(r.time)||!Number.isInteger(r.field)||r.field<4||r.field>18||
     at>=Date.parse(d.date+'T'+r.time+':00+09:00')||!c||typeof c!=='object'||Array.isArray(c)||
     Object.keys(c).length!==keys.length||!keys.every(k=>Object.hasOwn(c,k)&&Number.isInteger(c[k])&&c[k]>=0&&c[k]<=r.field)||
     keys.slice(1).some(k=>c[k]>c.matchedRows)||c.weightChange>c.bodyWeight)return false;
  found.add(key);
 }
 return true;
}
function setPrestartMaterialReport(d){
 prestartMaterialReport=prestartMaterialValid(d)?d:null;
}
function usablePrestartMaterial(day){
 if(prestartMaterialReport?.date!==day||!prestartMaterialValid(prestartMaterialReport))return [];
 return prestartMaterialReport.races.filter(r=>markBeforeOff(r,day));
}
function prestartMaterialSummary(rows,key){
 if(!rows.length)return '直前資料・未照合';
 const n=rows.reduce((a,r)=>a+r.field,0),present=rows.reduce((a,r)=>a+r.counts[key],0);
 const full=rows.filter(r=>r.counts[key]===r.field).length;
 return full+'/'+rows.length+'R・'+present+'/'+n+'頭';
}
function appendPrestartMaterialDay(host,rows){
 if(!rows.length)return;
 const note=element('p','直前資料内の発走前R（サーバー取得 '+prestartMaterialReport.capturedAt.slice(11,16)+' JST・10分以内）。提供元の更新時刻・JRA公式値・採点は未確認。');
 note.className='arc-score-audit-note';host.append(note);
 host.append(auditTable(['直前資料','全頭揃ったR／対象R・頭数'],
  Object.entries(PRESTART_MATERIAL_LABELS).map(([k,label])=>[label,prestartMaterialSummary(rows,k)])));
}
function appendPrestartMaterialRace(host,day,row,field){
 // Match only an already validated, fresh numbered mail race; still not an
 // independently verified horse identity or official field.
 if(markState!=='fresh'||!field||row.field!==field)return;
 const r=usablePrestartMaterial(day).find(x=>x.track===row.track&&x.race===row.race&&x.time===row.time&&x.field===field);
 if(!r)return;
 const box=element('details');box.className='arc-prestart-material';
 box.append(element('summary','直前資料の確認（馬体重 '+r.counts.bodyWeight+'/'+field+'頭）'));
 const note=element('p','取得 '+prestartMaterialReport.capturedAt.slice(11,16)+' JST。場・R・時刻・頭数一致。項目の有無のみで正式点や買い目は変更しません。');
 note.className='arc-score-audit-note';box.append(note);
 box.append(auditTable(['資料','記録あり／全頭'],Object.entries(PRESTART_MATERIAL_LABELS).map(([k,label])=>[label,r.counts[k]+'/'+field+'頭'])));
 host.append(box);
}

function validFactorMaterials(row){
 if(!Object.hasOwn(row,'materialCoverage'))return true;
 const m=row.materialCoverage;
 return Boolean(m&&typeof m==='object'&&!Array.isArray(m)&&Object.keys(m).length===FACTOR_MATERIAL_KEYS.length&&
  FACTOR_MATERIAL_KEYS.every(k=>Object.hasOwn(m,k)&&Number.isInteger(m[k])&&m[k]>=0&&m[k]<=row.field));
}
function emptyMaterialCounts(){
 return Object.fromEntries(FACTOR_MATERIAL_KEYS.map(k=>[k,Object.fromEntries(['preday','daytime'].map(stage=>[stage,{races:0,complete:0,observed:0,field:0}]))]));
}
// Only count the same validated and pre-off matches used by the race audit.
// A relative mail index or an unverified PC rank is never a factor score.
function factorDayCoverage(day){
 const rows=markState==='fresh'?(usableMarkReport(day)?.races||[]):[];
 const eligible=rows.filter(row=>row.referenceAvailable&&row.preview&&markBeforeOff(row,day));
 const counts=Object.fromEntries(Object.keys(SCORE_AUDIT_WEIGHTS).map(k=>[k,{preday:0,daytime:0}]));
 const materials=emptyMaterialCounts();
 let matched=0;
 for(const row of eligible){
  const info=scoreForRace(row,day,row.field);
  if(!info)continue;
  matched++;
  for(const kind of ['preday','daytime']){
   const snapshot=info[kind];
   for(const k of snapshot?.factors||[])if(counts[k])counts[k][kind]++;
   if(snapshot?.materialCoverage&&validFactorMaterials(snapshot)){
    for(const k of FACTOR_MATERIAL_KEYS){
     const value=snapshot.materialCoverage[k],c=materials[k][kind];
     c.races++;c.complete+=Number(value===snapshot.field);c.observed+=value;c.field+=snapshot.field;
    }
   }
  }
 }
 return {eligible:eligible.length,matched,counts,materials};
}
function paintFactorReadiness(day){
 const host=$('fpFactorReadinessBody'),summary=$('fpFactorReadinessSummary');
 if(!host||!summary)return;
 const d=factorDayCoverage(day);
 summary.textContent='10項目の採点状況｜'+(d.matched?d.matched+'Rに参考点':'参考点待ち');
 host.replaceChildren();
 const note=element('p',day+'｜発走前・前日印資料とR・時刻・頭数が一致した参考点：'+
  (d.eligible?d.matched+'／'+d.eligible+'R':'照合可能な資料なし')+
  '。開催全体の受信数ではありません。正式採点・馬の同一性・JRA照合は未確認。');
 note.className='arc-score-audit-note';host.append(note);
 const rows=Object.entries(SCORE_AUDIT_WEIGHTS).map(([k,w])=>{
  const supported=Object.hasOwn(SCORE_WEIGHTS,k);
  const count=kind=>!supported?'資料未対応':!d.eligible?'—':d.counts[k][kind]+'R';
  return [SCORE_AUDIT_LABELS[k],(100*w/SCORE_AUDIT_TOTAL).toFixed(2),count('preday'),count('daytime')];
 });
 host.append(auditTable(['採点項目','配点','前日','当日'],rows));
 const msg=element('p','配点は合計100点に正規化。資料未対応は現在の参考点連携で受け取れない項目です。未評価を0点扱いしません。前情指数とPC相手補正は含めません。');
 msg.className='arc-score-audit-note';host.append(msg);
 const materialLabel=element('p','未採点項目の資料確認（全頭揃ったR／確認したR・資料あり頭数）');
 materialLabel.className='arc-score-audit-note';host.append(materialLabel);
 const fmt=c=>c.races?c.complete+'/'+c.races+'R・'+c.observed+'/'+c.field+'頭':'未確認';
 const materialRows=FACTOR_MATERIAL_KEYS.map(k=>[SCORE_AUDIT_LABELS[k],fmt(d.materials[k].preday),fmt(d.materials[k].daytime)]);
 const bodyRows=usablePrestartMaterial(day);
 materialRows.push(['馬体重（直前）','対象外',prestartMaterialSummary(bodyRows,'bodyWeight')]);
 host.append(auditTable(['資料','前日','当日'],materialRows));
 const explanation=element('p','血統・枠斤量は同じ研究資料内の項目有無だけを集計。採点・適性・実力の確認ではありません。馬体重は別の当日直前資料です。');
 explanation.className='arc-score-audit-note';host.append(explanation);
 appendPrestartMaterialDay(host,bodyRows);
}
// Conservative theoretical bounds for a rounded subtotal, not a prediction.
// Allow one hundredth for the two source rounding operations.
function factorScoreBounds(points,maximum){
 if(!Number.isFinite(points)||!Number.isFinite(maximum)||points<0||points>maximum||maximum<0||maximum>100)return null;
 const low=Math.max(0,Math.floor(points*100+1e-7)-1)/100;
 const high=Math.min(10000,Math.ceil((points+100-maximum)*100-1e-7)+1)/100;
 return {low,high};
}
function appendFactorMaterials(host,info){
 const format=(snapshot,k)=>snapshot?.materialCoverage&&validFactorMaterials(snapshot)
  ?snapshot.materialCoverage[k]+'/'+snapshot.field+'頭':'未確認';
 const note=element('p','資料有無の確認｜全頭分が揃っても採点済みではありません。馬体重は別の直前資料欄で確認。');
 note.className='arc-score-audit-note';host.append(note);
 host.append(auditTable(['未採点資料','前日','当日'],FACTOR_MATERIAL_KEYS.map(k=>
  [SCORE_AUDIT_LABELS[k],format(info.preday,k),format(info.daytime,k)])));
}
function appendFactorBounds(host,snapshot,frameField){
 const section=element('div');
 const note=element('p','未評価の配点：'+(100-snapshot.maximum).toFixed(2)+'点分。下の幅は残り項目が0〜満点を取る場合の理論範囲（丸め誤差も含む）です。予想点ではありません。');
 note.className='arc-score-audit-note';section.append(note);
 const rows=[...snapshot.horses].sort((a,b)=>b.points-a.points||a.number-b.number).map(h=>{
  const horse=element('td');horse.append(numberChip(h.number,frameField));
  const bound=factorScoreBounds(h.points,snapshot.maximum);
  return [horse,bound?bound.low.toFixed(2)+'〜'+bound.high.toFixed(2):'—'];
 });
 section.append(auditTable(['馬番','全項目採点時の理論範囲'],rows));
 host.append(section);
}
"""


def attach_factor_readiness(html, js, css):
    html_anchor = '<p class="hint" id="fpSummary" role="status">'
    day_anchor = 'syncOpponentLocal(day);'
    mark_anchor = "const day=markExpectedDay();\n const schedule=usableSokakuReport(day);"
    bounds_anchor = "note.className='arc-score-audit-note';details.append(note);\n host.append(details);"
    js_anchor = 'function render(){'
    validation_anchor = '   seen.add(key);\n   const weight=r.factors.reduce((n,f)=>n+SCORE_WEIGHTS[f],0);'
    read_anchor = "  const result=await response.json();\n  const mailDay=requestedDay||"
    mail_anchor = "  // GAS calendar and mark readers share a script lock."
    catch_anchor = "  serverForecast=null;chatAlpha=null;chatAlphaDay='';chatAlphaNext=0;++chatAlphaSeq;"
    main_race_anchor = 'appendScoreAudit(card,scoreInfo,current.date,r,frameField);'
    mark_race_anchor = 'appendScoreAudit(body,scoreInfo,day,row,frameField);'

    if html.count(html_anchor)!=1 or any(js.count(a)!=1 for a in
            (day_anchor,mark_anchor,bounds_anchor,js_anchor,validation_anchor,read_anchor,mail_anchor,catch_anchor,main_race_anchor,mark_race_anchor)):
        raise ValueError("owner factor-readiness integration anchors changed")
    html=html.replace(html_anchor,HTML_BLOCK+html_anchor,1)
    # Preserve the prior capability identifier while invalidating cached assets.
    html=html.replace('20270101-opponent-folder','20270101-opponent-folder-factor-readiness-materials-prestart')
    js=js.replace(js_anchor,JS_BLOCK+"\n"+js_anchor,1)
    js=js.replace(validation_anchor,"   if(!validFactorMaterials(r))throw Error('score material coverage');\n"+validation_anchor,1)
    js=js.replace(day_anchor,day_anchor+"\n paintFactorReadiness(day);",1)
    js=js.replace(mark_anchor,mark_anchor+"\n paintFactorReadiness(day);",1)
    js=js.replace(bounds_anchor,bounds_anchor.replace(" host.append(details);"," appendFactorBounds(details,active,frameField);\n appendFactorMaterials(details,info);\n host.append(details);"),1)
    js=js.replace(read_anchor,read_anchor.replace("  const mailDay", "  setPrestartMaterialReport(result?.prestartMaterialReference);\n  const mailDay"),1)
    js=js.replace(mail_anchor,"  paintFactorReadiness(mailDay);\n"+mail_anchor,1)
    js=js.replace(catch_anchor,catch_anchor+"\n  if(prestartMaterialReport){setPrestartMaterialReport(null);render();renderMarkReference();}",1)
    js=js.replace(main_race_anchor,main_race_anchor+"\n  appendPrestartMaterialRace(card,current.date,r,frameField);",1)
    js=js.replace(mark_race_anchor,mark_race_anchor+"\n appendPrestartMaterialRace(body,day,row,frameField);",1)
    css=css.replace(".arc-score-audit{",".arc-score-audit,.arc-factor-readiness,.arc-prestart-material{",1)
    css=css.replace(".arc-score-audit>summary{",".arc-score-audit>summary,.arc-factor-readiness>summary,.arc-prestart-material>summary{",1)
    return html,js,css
