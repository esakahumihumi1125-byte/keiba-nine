"""Local-only comparison of owner research ranks with current ARC preview.

The official ten-factor score is not available in the current contract.
This optional panel uses only the already validated two-factor preview,
and a user-selected local shadow JSON. It never makes a server request,
stores a file, changes a score, or verifies horse identities.
"""

HTML_BLOCK = """<details id="autoOpponentComparisonPanel">
<summary>相手関係補正・順位比較（研究用）</summary>
<p class="muted">PCで作成した相手関係の研究JSONを選ぶと、同じ日・競馬場・R・全頭の馬番が揃うレースだけ、調教・近走の暫定順位と比較します。正式100点の採点・買い目は変更しません。ファイルは端末内でのみ読み込みます。</p>
<label for="autoOpponentComparisonFile">研究JSON</label>
<input id="autoOpponentComparisonFile" type="file" accept=".json,application/json">
<button id="autoOpponentComparisonRun" type="button" class="button" disabled>順位を比較</button>
<p id="autoOpponentComparisonStatus" class="muted" role="status">当日のARC資料取得後にファイルを選択してください。</p>
<pre id="autoOpponentComparisonRows" style="white-space:pre-wrap"></pre>
</details>
"""

JS_BLOCK = r"""
// All input is local and ephemeral. Only coordinates and horse numbers
// match; same horse identity and as-of timestamp remain unverified.
function compareOpponentShadow(report,arc,day){
 const venues=['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'];
 const fail=()=>{throw Error('opponent_comparison_invalid');};
 const integer=(x,a,b)=>Number.isInteger(x)&&x>=a&&x<=b;
 if(typeof day!=='string'||!/^20\d{6}$/.test(day))fail();
 const iso=day.slice(0,4)+'-'+day.slice(4,6)+'-'+day.slice(6,8);
 if(!report||report.schema!=='arc-owner-opponent-shadow-v1'||report.target_date!==iso||
    report.coefficient!==0.5||report.lookback_days!==365||report.minimum_history!==2||
    report.minimum_corrected_history!==2||report.prior_only!==true||report.research_only!==true||
    ['prestart_snapshot_verified','jra_official_verified','official_factor_weights_changed',
     'official_forecast_saved','purchase_or_return_calculated'].some(k=>report[k]!==false)||
    !Array.isArray(report.races)||report.races.length>48||
    report.program_races!==report.races.length||report.orphan_entry_races!==0||
    !integer(report.full_field_races,0,report.races.length))fail();
 if(!arc||!Array.isArray(arc.races)||!arc.tenFactorPreview||
    arc.tenFactorPreview.overallPredictionReady!==false||
    !Array.isArray(arc.tenFactorPreview.races)||
    arc.raceCount!==arc.races.length||arc.races.length>48||
    arc.tenFactorPreview.races.length!==arc.races.length)fail();
 const coord=r=>r.track+'|'+r.race;
 const source=new Map(),ten=new Map();
 for(const r of arc.races){
  if(!r||!venues.includes(r.track)||!integer(r.race,1,12)||
     !Array.isArray(r.runners)||r.runners.length>18||source.has(coord(r)))fail();
  const numbers=r.runners.map(h=>h?.number);
  if(numbers.some(n=>!integer(n,1,18))||new Set(numbers).size!==numbers.length)fail();
  source.set(coord(r),{race:r,numbers});
 }
 for(const r of arc.tenFactorPreview.races){
  if(!r||ten.has(coord(r))||!source.has(coord(r))||!Array.isArray(r.horses)||
     r.overallReady!==false||r.fullTenFactorCount!==0)fail();
  const nums=r.horses.map(h=>h?.number),actual=source.get(coord(r)).numbers;
  if(r.runnerCount!==nums.length||nums.length!==actual.length||
     new Set(nums).size!==nums.length||nums.some(n=>!actual.includes(n))||
     r.horses.some(h=>h.score!==null||h.overallRank!==null||h.verifiedFactorCount!==0))fail();
  ten.set(coord(r),r);
 }
 function checkRanks(rows,n,valueKey,rankKey){
  // Validate the complete tied groups; do not break ties by horse number.
  const byRange=new Map();
  for(const h of rows){
   const v=h[valueKey],r=h[rankKey];
   if(typeof v!=='number'||!Number.isFinite(v)||v<-.25||v>1.25||
      !Array.isArray(r)||r.length!==2||!integer(r[0],1,n)||!integer(r[1],r[0],n))fail();
   const k=r.join('|');
   if(!byRange.has(k))byRange.set(k,{range:r,score:v,count:0});
   const g=byRange.get(k);
   if(g.score!==v)fail();
   g.count++;
  }
  const groups=[...byRange.values()].sort((x,y)=>x.range[0]-y.range[0]);
  let next=1,prev=Infinity;
  for(const g of groups){
   if(g.range[0]!==next||g.range[1]-g.range[0]+1!==g.count||g.score>prev)fail();
   next=g.range[1]+1;prev=g.score;
  }
  if(next!==n+1)fail();
 }
 const seen=new Set(),rows=[];
 let fullInput=0,matched=0,compared=0,historyHold=0,rosterHold=0,arcHold=0,notInArc=0;
 for(const item of report.races){
  if(!item||typeof item.race_key!=='string'||
     !/^(?:0[1-9]|10)\d{2}[0-9a-f]{2}(?:0[1-9]|1[012])$/.test(item.race_key)||
     item.race_key.slice(2,4)!==day.slice(2,4)||
     !['research_full_field','history_incomplete','entry_integrity_hold'].includes(item.status)||
     typeof item.full_field!=='boolean'||item.full_field!==(item.status==='research_full_field')||
     !Array.isArray(item.runners)||item.runners.length>99)fail();
  const track=venues[Number(item.race_key.slice(0,2))-1],
   race=Number(item.race_key.slice(-2)),key=track+'|'+race;
  if(seen.has(key))fail();seen.add(key);
  if(item.status==='entry_integrity_hold'){
   if(item.runners.length!==0||item.evaluated_horses!==0||item.score_changed_horses!==0)fail();
   historyHold++;continue;
  }
  const n=item.declared_horses;
  if(!integer(n,4,99)||item.runners.length!==n||
     !integer(item.evaluated_horses,0,n)||!integer(item.score_changed_horses,0,item.evaluated_horses))fail();
  const localNums=item.runners.map(h=>h?.horse_number);
  if(localNums.some(x=>!integer(x,1,99))||new Set(localNums).size!==n)fail();
  if(!item.full_field){
   if(item.evaluated_horses===n||item.runners.some(h=>
     h.baseline_rank_range!==null||h.candidate_rank_range!==null))fail();
   historyHold++;continue;
  }
  fullInput++;
  if(item.evaluated_horses!==n)fail();
  checkRanks(item.runners,n,'baseline_research_value','baseline_rank_range');
  checkRanks(item.runners,n,'candidate_research_value','candidate_rank_range');
  const ar=source.get(key),tr=ten.get(key);
  if(!ar||!tr){notInArc++;continue;}
  if(ar.numbers.length!==n||localNums.some(num=>!ar.numbers.includes(num))){
   rosterHold++;continue;
  }
  matched++;
  if(ar.race.status!=='provisional_draft'||tr.horses.some(h=>
    h.provisionalScoreReady!==true||!integer(h.provisionalPoints33,0,33))){
   arcHold++;continue;
  }
  const values=tr.horses.map(h=>h.provisionalPoints33);
  const byNum=new Map(tr.horses.map(h=>[h.number,h.provisionalPoints33]));
  const result=item.runners.map(h=>{
   const v=byNum.get(h.horse_number);
   const provisional=[1+values.filter(x=>x>v).length,values.filter(x=>x>=v).length];
   return {number:h.horse_number,provisional,baseline:h.baseline_rank_range.slice(),
           candidate:h.candidate_rank_range.slice()};
  }).sort((a,b)=>a.number-b.number);
  // A tie crossing the cut is "possible", never a forced top-three pick.
  const definiteOverlap=result.filter(h=>h.provisional[1]<=3&&h.candidate[1]<=3).length;
  const possibleOverlap=result.filter(h=>h.provisional[0]<=3&&h.candidate[0]<=3).length;
  rows.push({track,race,definiteOverlap,possibleOverlap,runners:result});compared++;
 }
 if(fullInput!==report.full_field_races||
    report.races.length!==historyHold+notInArc+rosterHold+arcHold+compared||
    matched!==arcHold+compared)fail();
 return {rows,matched,compared,historyHold,rosterHold,arcHold,notInArc,
         formalScoreReady:false,horseIdentityVerified:false,prestartSnapshotVerified:false};
}
let opponentComparisonGeneration=0;
function resetOpponentComparison(){
 opponentComparisonGeneration++;
 const file=$('autoOpponentComparisonFile'),button=$('autoOpponentComparisonRun'),
  status=$('autoOpponentComparisonStatus'),output=$('autoOpponentComparisonRows');
 if(!file||!button||!status||!output)return;
 file.value='';button.disabled=true;output.textContent='';
 status.textContent='当日のARC資料取得後にファイルを選択してください。';
}
function setupOpponentComparison(){
 resetOpponentComparison();
 const file=$('autoOpponentComparisonFile'),button=$('autoOpponentComparisonRun'),
  status=$('autoOpponentComparisonStatus'),output=$('autoOpponentComparisonRows');
 if(!file||!button||!status||!output)return;
 const data=latestDisplayedReport,day=latestDisplayedDay;
 if(!data||!data.raceCount)return;
 status.textContent='研究JSONを選択してください。正式100点は未評価です。';
 file.onchange=()=>{
  opponentComparisonGeneration++;
  output.textContent='';button.disabled=!file.files?.length;
  status.textContent='ファイルは端末内でのみ比較します。';
 };
 button.onclick=async()=>{
  const generation=++opponentComparisonGeneration;
  output.textContent='';button.disabled=true;
  try{
   const selected=file.files?.[0];
   if(!selected||selected.size<1||selected.size>500000)throw Error('invalid_file');
   const text=await selected.text();
   if(text.length>500000||generation!==opponentComparisonGeneration||
      latestDisplayedReport!==data||latestDisplayedDay!==day)return;
   const result=compareOpponentShadow(JSON.parse(text),data,day);
   const lines=['比較可能 '+result.compared+'R／座標・全頭馬番一致 '+result.matched+'R',
    '履歴不足・入力保留 '+result.historyHold+'R／馬番不一致 '+result.rosterHold+
    'R／ARC暫定評価不足 '+result.arcHold+'R／ARC対象外 '+result.notInArc+'R',
    '調教・近走の暫定順位 → 過去走の補正前 → 相手補正後（同点は範囲）',
    '同一馬の識別子と発走前時刻は未照合。正式100点・買い目・記録は変更なし。'];
   const label=r=>r[0]===r[1]?String(r[0]):r[0]+'〜'+r[1];
   for(const race of result.rows){
    lines.push('',race.track+' '+race.race+'R｜上位3頭の共通候補：確定'+
      race.definiteOverlap+'頭・同点含む可能性'+race.possibleOverlap+'頭');
    for(const h of race.runners)lines.push(h.number+'番　'+label(h.provisional)+' → '+label(h.baseline)+' → '+label(h.candidate));
   }
   output.textContent=lines.join('\n');
   status.textContent=result.compared?'研究順位の比較完了（公式評価ではありません）。':'全頭比較の条件を満たすRがありません。';
  }catch(_){
   if(generation===opponentComparisonGeneration){
    output.textContent='';status.textContent='日付・形式・対象Rを確認できません。元の予想は変更していません。';
   }
  }finally{
   if(generation===opponentComparisonGeneration)button.disabled=!file.files?.length;
  }
 };
}
"""

def attach_opponent_comparison(html, js):
    """Opt-in panel with strict anchors; never silently attach to wrong UI."""
    marker = '<p id="autoFactorCaptureStatus"'
    setup = 'latestDisplayedReport=body;latestDisplayedDay=day;'
    reset = "latestDisplayedReport=null;latestDisplayedDay='';"
    function = "function render(input,day){"
    if html.count(marker) != 1 or js.count(setup) != 1 or js.count(function) != 1 or not js.count(reset):
        raise ValueError("opponent comparison integration anchors changed")
    html = html.replace(marker, HTML_BLOCK + marker, 1)
    js = js.replace(function, JS_BLOCK + "\n" + function, 1)
    js = js.replace(setup, setup + "setupOpponentComparison();", 1)
    js = js.replace(reset, reset + "resetOpponentComparison();")
    return html, js
