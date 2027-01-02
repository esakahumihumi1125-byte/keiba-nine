"""Pure paired reference failure transitions; no real records or provider calls."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node needed for paired failure test")
class OwnerStageCauseTests(unittest.TestCase):
    def test_exact_categories_and_unknowns(self):
        src = (Path(__file__).resolve().parents[1] / "scripts" /
               "owner_100yen_review_ui.py").read_text(encoding="utf-8")
        select = src[src.index("function methodSelect("):src.index("function resetMethodAnalysis(")]
        label = src[src.index("const mailCoverageLabels="):src.index("const mailCoverageKeys=")]
        failure = src[src.index("function failureLabel("):src.index("function failureDetailRows(")]
        logic = src[src.index("function stageTransitionRows("):src.index("function stageSigned(")]
        js = """
const assert=require('node:assert/strict');
""" + select + label + failure + logic + """
const plan=(reason)=>({points:4,status:'candidate_compared',
 candidateHit:reason==='hit',candidateReturnedYen:reason==='hit'?2500:0,
 ...(reason===undefined?{}:{coverageReason:reason})});
const row=(race,pre,fin)=>({reviewDay:'2026-12-19',track:'阪神',race,preday:pre,final:fin});
const rows=[
 row(1,plan('candidate_missing'),plan('winner_missing')),
 row(2,plan('winner_missing'),plan('winner_missing')),
 row(3,plan('winner_missing'),plan('order_missing')),
 row(4,plan('multiple_results'),plan('candidate_missing')),
 row(5,plan(undefined),plan(undefined)),
 row(6,plan('candidate_missing'),plan('winner_missing')),
 row(7,plan('order_missing'),plan('hit')),
 row(8,plan('hit'),plan('candidate_missing')),
 row(9,plan('hit'),plan('hit')),
 row(10,plan('candidate_missing'),{points:4,status:'refund_pending',candidateHit:null,candidateReturnedYen:null}),
 row(11,{...plan('candidate_missing'),adaptive:plan('hit')},plan('winner_missing'))
];
const previous=JSON.stringify(rows);
const original=stageTransitionRows(rows,false);
assert.equal(original.length,10);
assert.deepEqual(stageBothMissSummary(original),{same:1,changed:4,unknown:2,total:7});
assert.deepEqual(stageBothMissSummary(stageTransitionRows(rows,true)),{same:1,changed:3,unknown:2,total:6});
const misses=stageTransitionFilter(rows,false,'both_miss');
const groups=stageCauseGroups(misses);
assert.equal(groups.reduce((n,g)=>n+g.count,0),7);
assert.deepEqual(groups[0],{key:'candidate_missing>winner_missing',label:'候補馬漏れ → 1着候補漏れ',count:3});
assert.ok(groups.some(g=>g.key==='multiple_results>candidate_missing'));
assert.ok(groups.some(g=>g.key==='unclassified>unclassified'));
assert.equal(stageCauseGroups(stageTransitionFilter(rows,false,'gained'))[0].key,'order_missing>hit');
assert.equal(stageCauseGroups(stageTransitionFilter(rows,false,'lost'))[0].key,'hit>candidate_missing');
assert.equal(stageCauseGroups([]).length,0);
assert.equal(JSON.stringify(rows),previous);
const selection={value:'all',disabled:false,children:[],replaceChildren(){this.children=[];this.value='';},append(n){this.children.push(n);}};
const $=()=>selection,el=(tag,text)=>({textContent:text,value:''});
assert.equal(stageCauseOptions(misses,false),'all');
assert.equal(selection.children.length,groups.length+1);
selection.value='candidate_missing>winner_missing';
assert.equal(stageCauseOptions(misses,true),'candidate_missing>winner_missing');
assert.equal(stageCauseOptions([],true),'all');
assert.equal(selection.disabled,true);
"""
        subprocess.run(["node","-e",js],check=True,capture_output=True,text=True)


if __name__ == "__main__":
    unittest.main()
