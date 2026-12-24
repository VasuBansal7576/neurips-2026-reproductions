"""Offline unit tests, including a tiny exhaustive policy-tree oracle."""
import unittest
from itertools import product
from pathlib import Path
from leasebench import (Case,F,State,Planner,forward,replay,replace,load_json,
                        adaptive,legal,transition,rule)

class Checks(unittest.TestCase):
    def test_trace(self):
        base=Path(__file__).parent
        c=Case.load(load_json(base/"case.json"))
        data=load_json(base/"events.json")
        self.assertEqual(load_json(base/"replay.json"),__import__("json").loads(
            __import__("json").dumps(replay(c,data),default=str)))
        self.assertEqual(replay(c,data)["ticks"][2]["loss"],F(1461,2560))
        for i,field,value in ((1,"action","send"),(1,"accepted",True),
                              (0,"t",3),(0,"revision",True),(3,"revision",False),
                              (2,"accepted","false"),(5,"action","collect")):
            bad=data.copy()
            bad[i]=dict(data[i],**{field:value})
            with self.assertRaises(ValueError):
                replay(c,bad)

    def test_exhaustive_tree(self):
        # H=2, no revision/interruption. Independent complete enumeration.
        # After an accepted send permit an unrestricted second send.
        for ttl,g in product((1,2),(F(0),F(1,2),F(1))):
            c=Case(2,2,ttl,F(0),F(0),False,False,g,2)
            rows=[]
            for action in ("wait","collect","send"):
                p=F(1,2) if action=="send" else F(0)
                for if_ok,if_fail in product((False,True),repeat=2):
                    q=F(9,10) if action=="collect" else F(1,2)
                    et=p*(1 if ttl==2 else q*if_ok)+(1-p)*q*if_fail
                    rows.append(dict(ET=et,OW=p+g*(1-p)*q*if_fail,occupancy=(p+g*et)/(1+g)))
            for objective in ("ET","OW","occupancy"):
                value=max(x[objective] for x in rows)
                et=[x["ET"] for x in rows if x[objective]==value]
                r=Planner(c).score(objective)
                self.assertEqual((value,min(et),max(et)),(r[objective],r["ET_min"],r["ET_max"]))

    def test_decomposition(self):
        c=Case()
        p=Planner(c)
        out=forward(c,p.policy("eager"),p)
        self.assertEqual(out["regret"],F(22719,32768))
        self.assertEqual(sum(x["weighted_loss"] for x in out["decisions"]),out["regret"])

    def test_all_blocked(self):
        self.assertEqual(Planner(Case(h=F(1))).score("ET")["ET"],0)

    def test_repeat_after_expiry(self):
        c=Case(L=1,key=False)
        n=next(transition(c,State(3),"send"))[1]
        self.assertFalse(n.life)
        self.assertNotIn("send",legal(replace(c,key=True),n))
        self.assertTrue(next(transition(c,n,"send"))[1].repeat)

    def test_inputs(self):
        for kwargs in ({"d":F(3)},{"L":0},{"key":1},{"gamma":0.5}):
            with self.assertRaises(ValueError):
                Case(**kwargs)
        with self.assertRaises(ValueError):
            forward(Case(),lambda t,s:"invent")

    def test_switch(self):
        c=Case()
        for h,a in ((F(3,13),"collect"),(F(1,4),"send")):
            self.assertEqual(adaptive(c,h)(5,State(2)),a)

if __name__=="__main__":
    unittest.main()
