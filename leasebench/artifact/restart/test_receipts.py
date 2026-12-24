import json
import unittest
from pathlib import Path
from audit_receipts import audit

ROOT=Path(__file__).resolve().parent

def sample():
    return json.loads((ROOT/"protected.json").read_text())

class Audit(unittest.TestCase):
    def test_grid(self):
        records=json.loads((ROOT/"result.json").read_text())["cases"]
        self.assertEqual(len(records),16)
        for r in records:
            final=r["runs"][-1]
            ledger={k:final[k] for k in ("effects","attempts")}
            events=final["messages"][-1]["events"]
            accepted=[e for e in events if e["accepted"]]
            self.assertEqual(len(accepted),1)
            logical={"accepted":bool(accepted),"request":"report-v1","handoff":4}
            result=audit(logical,ledger)
            self.assertFalse(result["acknowledgment_mismatch"])
            self.assertEqual(result["duplicate"],not r["protected"] and r["cut"]=="after_commit")
            self.assertEqual(result["valid_at_handoff"],r["policy"]=="gate")
            self.assertEqual(result["reused"],int(r["protected"] and r["cut"]=="after_commit"))

    def test_missing_ack(self):
        data=sample()
        data["logical"]["accepted"]=False
        self.assertTrue(audit(**data)["acknowledgment_mismatch"])

    def test_expired(self):
        data=sample()
        data["logical"]["handoff"]=5
        self.assertFalse(audit(**data)["valid_at_handoff"])

    def test_corrupt(self):
        for table,key,value in (("attempts","receipt",10),("attempts","inserted",0),
                        ("attempts","id",2),("effects","expires",1),("effects","request","other")):
            data=sample()
            data["ledger"][table][0][key]=value
            with self.assertRaises(ValueError):
                audit(**data)

if __name__=="__main__":
    unittest.main()
