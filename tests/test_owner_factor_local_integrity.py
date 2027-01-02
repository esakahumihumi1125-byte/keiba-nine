"""Local factor record integrity: no provider requests or storage writes."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node needed for local record test")
class FactorLocalIntegrityTests(unittest.TestCase):
    def test_reject_corrupt_prestart_and_outcome_without_rewriting(self):
        src = (Path(__file__).resolve().parents[1] / "scripts" /
               "owner_100yen_review_ui.py").read_text(encoding="utf-8")
        js = src[src.index("const FACTOR_PRESTART_KEY="):
                 src.index("function totalsForFactorOutcomes(")]
        harness = r"""
const assert=require('node:assert/strict');
const storage=new Map();
const localStorage={getItem:k=>storage.get(k)??null,
 setItem:()=>{throw Error('Research integrity checks must be read-only');}};
""" + js + r"""
// Shape-only fixture. A hexadecimal placeholder is NOT a verified HMAC.
const sig='a'.repeat(64),day='20990101';
const p={version:'owner-factor-observation-lock-1',policyVersion:'research-6',
 date:day,track:'東京',race:1,capturedAt:'2099-01-01T09:00:00+09:00',
 scheduledOffAt:'2099-01-01T12:00:00+09:00',sourceKind:'same-request-seven-factor-research',
 status:'partial',factorKeys:FACTOR_OUTCOME_FACTORS,runnerCount:4,
 horses:Array.from({length:4},(_,i)=>({number:i+1,slots:Array.from({length:10},
  (_,j)=>j===0?['S',300000]:j===1?['C',0]:['未評価',null])})),
 researchOnly:true,formalScoreReady:false,officialJraVerified:false,actualPurchase:false};
const lock={snapshot:p,signature:sig};
function holdLock(value){
 const raw=JSON.stringify([value]);storage.set(FACTOR_PRESTART_KEY,raw);
 assert.throws(()=>factorPrestartIndex());assert.equal(storage.get(FACTOR_PRESTART_KEY),raw);
}
const change=fn=>{const item=structuredClone(lock);fn(item);return item;};
storage.set(FACTOR_PRESTART_KEY,JSON.stringify([lock]));
const pre=factorPrestartIndex();
assert.equal(pre.size,1);
assert.deepEqual(pre.values().next().value.snapshot.horses[0].slots[1],['C',0]);
const classLock=change(x=>{x.snapshot.version='owner-factor-observation-lock-2';x.snapshot.raceClass='1勝クラス'});
storage.set(FACTOR_PRESTART_KEY,JSON.stringify([classLock]));
assert.equal(factorPrestartIndex().values().next().value.snapshot.raceClass,'1勝クラス');
holdLock(change(x=>{x.snapshot.version='owner-factor-observation-lock-2';x.snapshot.raceClass='不明'}));
holdLock(change(x=>x.snapshot.raceClass='1勝クラス'));
holdLock(change(x=>x.snapshot.version='owner-factor-observation-lock-2'));
for(const edit of [
 x=>x.snapshot.horses[0].slots[4][1]=0,
 x=>x.snapshot.horses[0].slots[1][1]=1,
 x=>x.snapshot.horses[0].slots[6]=['A',10000],
 x=>x.snapshot.horses[0].slots[3]=['A',170001],
 x=>x.snapshot.horses[0].slots[2]=['A',null],
 x=>x.snapshot.horses[0].slots[0]=['未評価',null],
 x=>x.snapshot.horses.reverse(),
 x=>x.snapshot.horses[1].number=1,
 x=>x.snapshot.horses[0].privateExtra='invalid',
 x=>x.snapshot.status='complete',
 x=>x.extra='invalid',
 x=>x.snapshot.date='20990102',
 x=>x.snapshot.capturedAt='2099-01-01T09:00:00',
 x=>x.snapshot.capturedAt='2099-01-01T12:00:00+09:00',
 x=>x.snapshot.capturedAt='2098-12-20T09:00:00+09:00',
 x=>x.snapshot.scheduledOffAt='2099-01-01T12:00:00'
 ])holdLock(change(edit));
const outcome={snapshot:{version:'owner-factor-outcome-observation-1',policyVersion:'research-6',
 date:day,track:'東京',race:1,prestartSignature:sig,runnerCount:4,
 observedAt:'2099-01-01T13:00:00+09:00',factorKeys:FACTOR_OUTCOME_FACTORS,
 bands:FACTOR_OUTCOME_BANDS,counts:Array.from({length:10},(_,j)=>
  Array.from({length:5},(_,k)=>k===(j===0?0:j===1?3:4)?[4,1,2,3]:[0,0,0,0])),
 sourceKind:'jrdb-tse-provisional-full-roster',researchOnly:true,officialJraVerified:false,
 formalScoreReady:false,actualPurchase:false},signature:'b'.repeat(64)};
storage.set(FACTOR_PRESTART_KEY,JSON.stringify([lock]));
storage.set(FACTOR_OUTCOME_KEY,JSON.stringify([outcome]));
assert.equal(factorOutcomeHistory(factorPrestartIndex()).rows.length,1);
for(const edit of [
 x=>x.snapshot.observedAt='2099-01-01T13:00:00',
 x=>x.snapshot.observedAt='2099-01-01T11:59:00+09:00',
 x=>x.snapshot.race='1',
 x=>x.snapshot.date='20990102',
 x=>x.snapshot.counts[0][0][0]=3
 ]){
 const copy=structuredClone(outcome);edit(copy);
 const raw=JSON.stringify([copy]);storage.set(FACTOR_OUTCOME_KEY,raw);
 assert.throws(()=>factorOutcomeHistory(factorPrestartIndex()));
 assert.equal(storage.get(FACTOR_OUTCOME_KEY),raw);
}
"""
        subprocess.run(["node", "-e", harness], text=True, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
