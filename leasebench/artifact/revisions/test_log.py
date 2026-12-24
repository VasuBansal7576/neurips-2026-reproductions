from pathlib import Path
import json
import unittest
from check_log import audit_ledger
from audit import audit


def sample():
    return json.loads((Path(__file__).parent/"fixtures/before_new_first_guarded.json").read_text())["receiver"]


class Ledger(unittest.TestCase):
    def test_actual(self):
        cases=json.loads((Path(__file__).parent/"results.json").read_text())["cases"]
        for r in cases:
            self.assertEqual(audit(r)["safe"],audit_ledger(r["receiver"])["safe"])

    def test_three_versions(self):
        x=sample()
        x["instructions"].append(dict(v=3,after_attempt=2))
        self.assertIn([0,"missing_current"],audit_ledger(x)["issues"])
        x["attempts"].append(dict(id=3,v=3,active=3,status="committed",receipt=2))
        x["effects"].append(dict(id=2,v=3,active=3,token="report/3"))
        self.assertTrue(audit_ledger(x)["safe"])
        x["attempts"].append(dict(id=4,v=3,active=3,status="committed",receipt=3))
        x["effects"].append(dict(id=3,v=3,active=3,token="accidental-new-key"))
        self.assertEqual(audit_ledger(x)["issues"],[[4,"repeat_version"]])

    def test_broken_references(self):
        for field,value in (("active",1),("receipt",7),("id",True)):
            x=sample()
            x["attempts"][0][field]=value
            with self.assertRaises(ValueError):
                audit_ledger(x)


if __name__=="__main__":
    unittest.main()
