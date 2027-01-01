"""Synthetic, owner-only validation; no provider files."""
from datetime import date, timedelta
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from owner_jrdb_professional_course_validation import (
    ResidualCohort, Study, keys, course_effect, METHODS, PROFESSIONAL, AuditError,
)
from owner_jrdb_integrated_validation import report, markdown
from test_owner_jrdb_body_weight_validation import archive

TODAY=date(2024,6,1)
COURSE=("06","1",1600)
ENTRY={"jockey_cd":"00123","trainer_cd":"00456"}

class ProfessionalCourseTests(unittest.TestCase):
    def cohort(self):
        c=ResidualCohort()
        for i in range(30):
            c.append(TODAY-timedelta(days=60),i,f"h{i}",F(1,2))
        return c

    def test_shrink_excludes_subject_and_requires_support(self):
        c=self.cohort()
        self.assertEqual(c.effect(TODAY,"new"),F(1,4))
        self.assertIsNone(c.effect(TODAY,"h0"))
        c.append(TODAY-timedelta(days=1),30,"h0",F(-1))
        self.assertIsNone(c.effect(TODAY,"h0"))
        self.assertIsNone(c.effect(TODAY+timedelta(days=366),"new"))

    def test_same_day_and_future_rejected(self):
        c=self.cohort()
        c.append(TODAY,31,"h31",F(1))
        with self.assertRaises(AuditError):
            c.effect(TODAY,"new")
        with self.assertRaises(AuditError):
            c.effect(TODAY-timedelta(days=1),"new")

    def test_codes_and_role_surface_separation(self):
        self.assertEqual(keys(TODAY,COURSE,ENTRY),(("jockey",123,"1"),("trainer",456,"1")))
        self.assertEqual(keys(TODAY,None,ENTRY),(None,None))
        self.assertEqual(keys(TODAY,COURSE,{"jockey_cd":"0","trainer_cd":True}),(None,None))

    def test_course_strict_prior_and_near_boundary(self):
        def p(days,surface,distance,adjusted):
            return (TODAY-timedelta(days=days),("05",surface,distance),F(0),adjusted)
        past=[p(1,"1",1400,F(1)),p(2,"1",1800,F(1)),
              p(3,"1",1801,F(0)),p(365,"2",1600,F(0))]
        self.assertEqual(course_effect(TODAY,COURSE,past),F(1,3))
        self.assertEqual(course_effect(TODAY,COURSE,past+[p(0,"1",1600,F(0)),
                 p(-1,"1",1600,F(0)),p(366,"1",1600,F(0)),p(4,"1",1600,None)]),F(1,3))
        self.assertIsNone(course_effect(TODAY,COURSE,past[:3]))
        self.assertIsNone(course_effect(TODAY,None,past))

    def test_common_professional_fields_and_joint_effect(self):
        s=Study((2024,))
        j,t=keys(TODAY,COURSE,ENTRY)
        s.cohorts[j]=self.cohort()
        a=s.pairs(TODAY,"new",COURSE,ENTRY,[],F(1,2))
        self.assertTrue(all(a[m][1] is None for m in PROFESSIONAL))
        for i in range(30):
            s.update(TODAY-timedelta(days=1),i,f"h{i}",(t,),F(-1,2))
        a=s.pairs(TODAY,"new",COURSE,ENTRY,[],F(1,2))
        self.assertEqual(a["jockey"],(F(1,2),F(21,40)))
        self.assertEqual(a["trainer"],(F(1,2),F(19,40)))
        self.assertEqual(a["jockey_trainer"],(F(1,2),F(1,2)))
        self.assertIsNone(a["course_distance"][1])
        self.assertTrue(all(v[1] is None for v in s.pairs(TODAY,"new",COURSE,ENTRY,[],None).values()))

    def test_full_field_same_sample_and_report_privacy(self):
        s=Study((2024,))
        rows=[({m:(F(i),F(i)) for m in METHODS},i) for i in range(1,5)]
        s.observe(TODAY,rows,4)
        s.observe(TODAY,rows[:3],4)
        ref={2024:{"available":{"opponent":{"eligible":2}}}}
        r=s.summarize(ref)
        for m in METHODS:
            self.assertEqual(r["pooled"][m]["compared"],1)
            self.assertEqual(r["pooled"][m]["missing"],1)
            self.assertEqual(r["screens"][m]["screen"],"資料量保留")
        self.assertFalse(r["formal_score_ready"])
        self.assertNotIn("00123",str(r))

    def test_integrated_annual_reconciliation_and_earlier_unchanged(self):
        initial=report(archive)
        later=report(archive,range(2022,2027))
        old=initial["professional_course_research"]
        new=later["professional_course_research"]
        for y in (2022,2023,2024):
            self.assertEqual(old["annual"][y],new["annual"][y])
        for m in METHODS:
            self.assertEqual(new["pooled"][m]["eligible"],later["pooled"]["available"]["opponent"]["eligible"])
        self.assertIn("騎手・厩舎・コース距離",markdown(later))
        self.assertNotIn("synthetic-",str(new))

if __name__=="__main__":
    unittest.main()
