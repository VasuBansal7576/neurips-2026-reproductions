import copy
import unittest
from lease_data import rows,validate,validate_block,no_duplicates,validate_matched


class Data(unittest.TestCase):
    def test_complete(self):
        validate()

    def test_branch_mutations(self):
        runs=list(rows("matched_runs"))
        calls=list(rows("dispatches"))
        for field,bad in (("safe",False),("ledger_sha256","invalid"),("ET","0"),("prefix_id","another"),
                          ("slots",10),("used",8),("restored",True),("repeat",True)):
            changed=copy.deepcopy(runs)
            changed[0][field]=bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_matched(changed,calls)
        for field,bad in (("tick",4),("request",2),("ack",False),("receipt",19),("case_id","missing")):
            changed=copy.deepcopy(calls)
            changed[0][field]=bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_matched(runs,changed)
        with self.assertRaises(ValueError):
            validate_matched(runs[:-1],calls)

    def test_wrong_partition(self):
        with self.assertRaises(ValueError):
            validate_block(list(rows("conditions","heavy")),list(rows("outcomes","heavy")),"0")

    def test_corruptions(self):
        events=list(rows("outcomes","clear"))
        cells=list(rows("conditions","clear"))
        for k,v in (("ET_min","1"),("regret","1"),("tokens","40"),("cell",1001),("policy","gate")):
            alt=copy.deepcopy(events)
            alt[0][k]=v
            with self.assertRaises(ValueError):
                validate_block(cells,alt,"0")
        with self.assertRaises(ValueError):
            validate_block(cells,events[:-1]+[events[0]],"0")

    def test_bad_split_and_duplicates(self):
        with self.assertRaises(ValueError):
            list(rows("outcomes","unseen"))
        with self.assertRaises(ValueError):
            no_duplicates([("score",1),("score",2)])


if __name__=="__main__":
    unittest.main()
