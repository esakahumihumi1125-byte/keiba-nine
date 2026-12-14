"""Small additive UI for local JV-Data HR reference comparison.

Kept separate from the large forecast screen so the result-reference feature
can be reviewed and rolled back independently.  It reads one owner-selected
sanitized JSON file and existing signed browser receipts, but writes neither.
"""

JS = r"""(()=>{'use strict';
const anchor=document.getElementById('autoResearch6PayoffRows');
const dayInput=document.getElementById('autoDay');
if(!anchor||!dayInput||document.getElementById('autoResearch6HrReference'))return;
const STORAGE='keiba-nine-owner-research6-draft-receipts-v1';
const box=document.createElement('section');box.id='autoResearch6HrReference';
const title=document.createElement('h3');title.textContent='PC保存のHR払戻と参考照合';
const note=document.createElement('p');note.className='muted';
note.textContent='JRA-VAN HRの参考結果です。JRA公式サイトの確定照合・正式収支・実購入とは別です。';
const label=document.createElement('label');label.textContent='HR参考結果（JSON） ';
const file=document.createElement('input');file.type='file';
file.accept='.json,application/json';file.id='autoResearch6HrFile';label.append(file);
const button=document.createElement('button');button.type='button';
button.id='autoResearch6HrCheck';button.textContent='固定79点とHR参考結果を照合';
const status=document.createElement('p');status.className='muted';status.setAttribute('role','status');
status.textContent='未照合。人気・オッズは使用しません。';
const rows=document.createElement('div');rows.id='autoResearch6HrRows';
box.append(title,note,label,button,status,rows);anchor.after(box);
let sequence=0;
const yen=n=>n.toLocaleString('ja-JP')+'円';
function selectedDay(){return dayInput.value.replaceAll('-','');}
function receipts(day){
 if(!/^20\d{6}$/.test(day))throw Error('day');
 const raw=localStorage.getItem(STORAGE)||'[]';
 if(raw.length>2200000)throw Error('storage');
 const all=JSON.parse(raw);
 if(!Array.isArray(all)||all.length>360)throw Error('storage');
 const picked=[],seen=new Set();
 for(const item of all){
  const p=item&&item.snapshot;
  if(!p||typeof item.signature!=='string'||!/^[a-f0-9]{64}$/.test(item.signature)||
     p.version!=='owner-research6-draft-receipt-1'||typeof p.date!=='string'||
     !/^20\d{6}$/.test(p.date)||typeof p.track!=='string'||
     !Number.isInteger(p.race)||p.race<1||p.race>12)
   throw Error('receipt');
  if(p.date!==day)continue;
  const key=p.track+'|'+p.race;
  if(seen.has(key))throw Error('duplicate');
  seen.add(key);picked.push(item);
 }
 if(!picked.length||picked.length>36)throw Error('empty');
 return picked;
}
function line(text){const p=document.createElement('p');p.className='muted';p.textContent=text;return p;}
function reset(){sequence++;rows.replaceChildren();file.value='';
 status.textContent='未照合。人気・オッズは使用しません。';button.disabled=false;}
dayInput.addEventListener('change',reset);
button.addEventListener('click',async()=>{
 const seq=++sequence,day=selectedDay(),selected=file.files&&file.files[0];
 if(button.disabled)return;button.disabled=true;rows.replaceChildren();
 status.textContent='署名済み発走前記録とHR参考結果を照合中…';
 try{
  const signed=receipts(day);
  if(!selected||selected.size<2||selected.size>120000)throw Error('file');
  const hrReport=JSON.parse(await selected.text());
  const body=JSON.stringify({date:day,receipts:signed,hrReport});
  if(body.length>350000)throw Error('size');
  const response=await fetch('/api/owner-jvdata-hr-reference-review',{
   method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'X-Keiba-Request':'private','Content-Type':'application/json',
    'Accept':'application/json'},body});
  const report=await response.json();
  if(seq!==sequence||day!==selectedDay())return;
  if(!response.ok||report.version!=='owner-jvdata-hr-result-reference-1'||
     report.date!==day||report.raceCount!==signed.length||
     report.recordStructureVerified!==true||
     report.jvDataSourceAuthenticityVerified!==false||
     report.officialJraWebsiteVerified!==false||report.settlementReady!==false||
     report.changesExistingReceipts!==false||report.changesOfficialRoi!==false||
     report.actualPurchase!==false||report.oddsUsed!==false||
     report.popularityUsed!==false||!Array.isArray(report.races)||
     report.races.length!==signed.length)throw Error('report');
  const expected=new Map(signed.map(x=>[x.snapshot.track+'|'+x.snapshot.race,
                                        x.snapshot.amountYen]));
  const seen=new Set(),cards=[];let reviewed=0,pending=0,payout=0,refund=0,invested=0;
  for(const row of report.races){
   const key=row.track+'|'+row.race,amount=expected.get(key);
   if(seen.has(key)||!Number.isInteger(amount)||
      !['reference_result','pending'].includes(row.status))throw Error('race');
   seen.add(key);
   if(row.status==='reference_result'){
    if(row.investedYen!==amount||!Number.isSafeInteger(row.payoutYen)||row.payoutYen<0||
       !Number.isSafeInteger(row.refundYen)||row.refundYen<0||row.refundYen>amount||
       row.refundYen%100!==0||row.returnedYen!==row.payoutYen+row.refundYen||
       row.pendingStakeYen!==0)throw Error('amount');
    reviewed++;invested+=row.investedYen;payout+=row.payoutYen;refund+=row.refundYen;
    cards.push(line(row.track+' '+row.race+'R｜参考投資 '+yen(row.investedYen)+
      '／参考払戻 '+yen(row.payoutYen)+'／参考返還 '+yen(row.refundYen)));
   }else{
    if(row.investedYen!==null||row.returnedYen!==null||row.payoutYen!==null||
       row.refundYen!==null||row.pendingStakeYen!==amount)
     throw Error('pending');
    pending+=amount;cards.push(line(row.track+' '+row.race+'R｜結果保留 '+yen(amount)));
   }
  }
  const total=[...expected.values()].reduce((a,b)=>a+b,0);
  const returned=payout+refund;
  if(report.reviewedRaces!==reviewed||report.pendingRaces!==signed.length-reviewed||
     report.referenceReturnedYen!==returned||report.referencePayoutYen!==payout||
     report.referenceRefundYen!==refund||report.pendingStakeYen!==pending||
     report.grossStakeYen!==total||(pending?report.referenceRoiPercent!==null:
      !Number.isFinite(report.referenceRoiPercent)||
      Math.abs(report.referenceRoiPercent-returned*100/total)>.011))throw Error('summary');
  rows.replaceChildren(line('HR参考照合 '+reviewed+'R／保留 '+
    (signed.length-reviewed)+'R｜参考投資 '+yen(invested)+'／参考払戻 '+yen(payout)+'／参考返還 '+yen(refund)+
    '／参考回収率 '+(pending?'未確定':report.referenceRoiPercent.toFixed(1)+'%')),...cards);
  status.textContent='参考照合完了。既存記録と正式収支は変更していません。';
 }catch(_){if(seq===sequence){rows.replaceChildren();
  status.textContent='安全に照合できません。固定記録・正式収支は変更していません。';}}
 finally{if(seq===sequence)button.disabled=false;}
});
})();
"""
