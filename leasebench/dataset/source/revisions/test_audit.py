import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from audit import audit,verify_all,load

BASE=Path(__file__).resolve().parent
records=load(BASE/"results.json")["cases"]


def case(mode="version",order="old_first",cut="before"):
    return copy.deepcopy(next(x for x in records if (x["mode"],x["order"],x["cut"])==(mode,order,cut)))


class Checks(unittest.TestCase):
    def test_all(self):
        self.assertEqual(len(verify_all(records)),21)
        for r in records:
            if r["order"]=="unchanged" or r["mode"]=="guarded":
                self.assertTrue(audit(r)["safe"])

    def test_final_masks_stale(self):
        res=audit(case())
        self.assertTrue(res["final_current"])
        self.assertEqual(res["stale_writes"],1)
        self.assertFalse(res["safe"])

    def test_suppression_and_overwrite(self):
        self.assertTrue(audit(case("slot",cut="after"))["missing_current"])
        late=audit(case("version","new_first"))
        self.assertFalse(late["missing_current"])
        self.assertFalse(late["final_current"])

    def test_tampering(self):
        for path,value in [(("logical",0,"code"),0),(("logical",1,"pending"),[]),
             (("logical",1,"reply","receipt"),2),(("receiver","effects",0,"active"),1),
             (("receiver","effects",1,"id"),True),(("receiver","instructions",1,"after_attempt"),1),
             (("receiver","attempts",0,"v"),2),(("receiver","effects"),[]),
             (("receiver","attempts",0,"status"),"reused")]:
            c=case()
            x=c
            for key in path[:-1]:
                x=x[key]
            x[path[-1]]=value
            with self.assertRaises(ValueError):
                audit(c)
        with self.assertRaises(ValueError):
            verify_all(records[:-1]+[records[0]])

    def test_exit_codes(self):
        for text,code in ((json.dumps(case("guarded")),0),(json.dumps(case()),1),
                          ('{"cut":1,"cut":2}',2),('{"mode":"slot"}',2)):
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/"case.json"
                p.write_text(text)
                proc=subprocess.run([sys.executable,"-B",str(BASE/"audit.py"),str(p)],capture_output=True)
                self.assertEqual(proc.returncode,code,proc.stderr)


if __name__=="__main__":
    unittest.main()
