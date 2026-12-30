"""Explicit local aggregate-only saves; synthetic inputs, no network or writes to receipts."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_100yen_review_ui import HTML, JS


class AllocationArchiveTests(unittest.TestCase):
    def test_local_archive_preserves_first_day_and_aggregate_only(self):
        self.assertIn('id="arcAllocationArchiveSave" disabled',HTML)
        self.assertIn('本人が保存を押したときだけ',HTML)
        if not shutil.which("node"):
            self.skipTest("node unavailable")
        validators=JS[JS.index("const mailCoverageLabels="):JS.index("function mailValue(")]
        metrics=JS[JS.index("function allocationStudyMetrics("):JS.index("function allocationStudyMonths(")]
        archive=JS[JS.index("const ALLOCATION_ARCHIVE_KEY="):JS.index("function renderAllocationArchive(")]
        last="};\nfunction renderMethodAnalysis("
        handler=JS[JS.index("$('arcAllocationArchiveSave').onclick="):JS.index(last,JS.index("$('arcAllocationArchiveSave').onclick="))+2]
        dates=JS[JS.index("function methodRangeDates("):JS.index("$('arcAnalysisTarget').onchange=")]
        valid_day=JS[JS.index("function validDay("):JS.index("let resultReportsRequest=")]
        harness=r"""
const assert=require('node:assert/strict');
const today='2026-12-31',mailStages=['preday','final'],JRA_TRACKS=new Set(['京都','阪神']);
const storage=new Map([['existing-prestart-secret','unchanged']]);let writes=0;
const localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>{writes++;storage.set(k,v);}};
const controls=new Map(),$=id=>{if(!controls.has(id))controls.set(id,{disabled:false,value:''});return controls.get(id);};
let methodScope='week',methodWeek=null,methodDay=null,lastNote='';
const renderAllocationArchive=(_,note)=>lastNote=note;
"""+valid_day+validators+metrics+dates+archive+handler+r"""
const hit={points:4,status:'candidate_compared',candidateHit:true,candidateReturnedYen:1000,
 allocationStudy:{version:'arc-same-budget-allocation-1',status:'compared',
 cap200:{points:2,candidateHit:true,candidateReturnedYen:2000},
 cap300:{points:2,candidateHit:true,candidateReturnedYen:3000}}};
const miss={points:4,status:'candidate_compared',candidateHit:false,candidateReturnedYen:0,
 allocationStudy:{version:'arc-same-budget-allocation-1',status:'compared',
 cap200:{points:2,candidateHit:false,candidateReturnedYen:0},
 cap300:{points:2,candidateHit:false,candidateReturnedYen:0}}};
const pending={points:4,status:'result_pending',candidateHit:null,candidateReturnedYen:null};
const legacy={...hit};delete legacy.allocationStudy;
const row=(day,race,preday,final)=>({reviewDay:day,track:'京都',race,preday,final});
const report={day:'2026-12-31',source:'jrdb_result_mail',completed:5,withRecords:4,rows:[
 row('2026-12-31',1,hit,hit), // Current day never freezes.
 row('2026-12-30',1,hit,miss),row('2026-12-30',2,pending,hit),
 row('2026-12-29',1,legacy,pending), // No compatible comparison.
 row('2026-12-28',1,miss,hit)
]};
assert.equal(writes,0);
const {records,skipped}=allocationArchiveDays(report);
assert.equal(skipped,3);
assert.deepEqual(records.map(d=>d.date),['2026-12-30','2026-12-28']);
assert.equal(records[0].preday.n,1);assert.equal(records[0].preday.holds.pending,1);
assert.equal(records[0].final.n,2);
assert.equal(validAllocationArchiveDay(records[0]),true);
assert.equal(validAllocationArchiveDay({...records[0],tickets:[1,2,3]}),false);
assert.equal(validAllocationArchiveDay({...records[0],date:today}),false);
let bad=structuredClone(records[0]);bad.preday.returned[1]=2001;
assert.equal(validAllocationArchiveDay(bad),false);
bad=structuredClone(records[0]);bad.preday.holds.pending=0;
assert.equal(validAllocationArchiveDay(bad),false);
assert.throws(()=>allocationArchiveDays({...report,source:'jra_result_page'}));
assert.throws(()=>allocationArchiveDays({...report,rows:[...report.rows,report.rows[1]]}));
assert.throws(()=>allocationArchiveDays({...report,withRecords:3}));
assert.throws(()=>allocationArchiveDays({...report,rows:[...report.rows,row('2026-12-25',1,hit,hit)]}));
assert.equal(readAllocationArchive().days.length,0);
assert.equal(writes,0);
$('day').value=report.day;methodWeek=report;
$('arcAllocationArchiveSave').disabled=true;$('arcAllocationArchiveSave').onclick();
assert.equal(writes,0);
$('arcAllocationArchiveSave').disabled=false;$('arcAnalysisWeek').disabled=true;
$('arcAllocationArchiveSave').onclick();assert.equal(writes,0);
$('arcAnalysisWeek').disabled=false;
$('arcAllocationArchiveSave').onclick();
assert.equal(writes,1);assert.match(lastNote,/新規 2日/);
const first=storage.get(ALLOCATION_ARCHIVE_KEY);
assert.ok(!/京都|tickets|reviewDay|candidateReturnedYen|allocationStudy|existing-prestart-secret/.test(first));
assert.equal(storage.get('existing-prestart-secret'),'unchanged');
assert.deepEqual(readAllocationArchive().days.map(d=>d.date),['2026-12-28','2026-12-30']);
const total=totalAllocationArchive(readAllocationArchive().days,'preday');
assert.equal(total.n,2);assert.equal(total.saved,3);assert.equal(total.stake,800);
assert.deepEqual(total.returned,[1000,2000,3000]);
assert.deepEqual(total.hits,[1,1,1]);
$('arcAllocationArchiveSave').onclick();
assert.equal(writes,1);assert.match(lastNote,/同一 2日/);
const changed=structuredClone(report);changed.rows[1].preday=miss;methodWeek=changed;
$('arcAllocationArchiveSave').onclick();
assert.equal(writes,1);assert.match(lastNote,/差分あり 1日/);
assert.equal(storage.get(ALLOCATION_ARCHIVE_KEY),first);
// Corrupt storage is held, never replaced or discarded.
storage.set(ALLOCATION_ARCHIVE_KEY,'{"version":"bad","days":[]}');
assert.throws(()=>readAllocationArchive());
$('arcAllocationArchiveSave').onclick();
assert.equal(writes,1);assert.equal(storage.get(ALLOCATION_ARCHIVE_KEY),'{"version":"bad","days":[]}');
storage.set(ALLOCATION_ARCHIVE_KEY,first);
const original=readAllocationArchive().days;
const dup={version:ALLOCATION_ARCHIVE_VERSION,days:[original[0],original[0]]};
storage.set(ALLOCATION_ARCHIVE_KEY,JSON.stringify(dup));
assert.throws(()=>readAllocationArchive());
"""
        result=subprocess.run(["node","-e",harness],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__=="__main__":
    unittest.main()
