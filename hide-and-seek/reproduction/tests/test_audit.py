from dataclasses import replace
from pathlib import Path
import json
import tempfile
import unittest
from hns.audit import audit_result
from hns.grading import write_result
from hns.report import panels, summarize, layout
from hns.spec import partition
from hns.persist import digest,read_json,save_json
from tests.test_report import examples


class AuditTests(unittest.TestCase):
    def test_independent_math_every_replay(self):
        for replay in ("main","strict_crossing","window_clock","linear_A","zero_origin","finite_rank_AB"):
            with self.subTest(replay=replay),tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp)
                raw={s:{m:examples(s,m) for m in layout("primary")} for s in range(3)}
                groups=[panels(d,partition(s),replay) for s,d in raw.items()]
                write_result(folder,groups,"primary",replay,True,{"mode":"fixture"})
                receipt=audit_result(folder,raw,"primary",replay,True,{"mode":"fixture"})
                self.assertEqual(receipt["alarm_rows"],6885)
                self.assertEqual(receipt["panels"],54)
                self.assertEqual(receipt["score_series"],2610)

    def test_detect_mutation_even_with_updated_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            raw={s:{m:examples(s,m) for m in layout("primary")} for s in range(3)}
            groups=[panels(d,partition(s)) for s,d in raw.items()]
            write_result(folder,groups,"primary","main",True,{"mode":"fixture"})
            f=folder/"alarms.csv"
            t=f.read_text()
            self.assertIn("TP",t)
            f.write_text(t.replace("TP","FN",1))
            hashes=read_json(folder/"digests.json")
            hashes["alarms.csv"]=digest(f)
            save_json(folder/"digests.json",hashes)
            with self.assertRaisesRegex(ValueError,"confusion"):
                audit_result(folder,raw,"primary","main",True,{"mode":"fixture"})
