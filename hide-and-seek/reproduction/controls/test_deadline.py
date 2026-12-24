"""Independently test last alarms, including successes exactly at the deadline."""
import copy
import csv
from fractions import Fraction as F
import itertools
from pathlib import Path
import unittest
from deadline import D,TRIGGERS,LEAD,HERE,read,mode,measure,verify_one,summaries
from timers import Case

class TestDeadline(unittest.TestCase):
    def test_terminal_and_bound(self):
        # All 144 small fixtures. Include a successful run that lasts to 520.
        x=[Case(1,0,1,D),Case(1,1,1,D),Case(0,0,0,D),Case(0,1,0,D-1)]
        for a,b,c,d in itertools.product([None,1,420,516,519,520],[None,519,520],[None,1,516,520],[None,519]):
            pred=[a,b,c,d]
            for t in TRIGGERS:
                obs=measure(x,pred,t)
                orig={k.removeprefix('old_'):v for k,v in obs.items() if k.startswith('old_')}
                orig.update(failures=2,successes=2)
                before,after=verify_one(obs,orig)
                if t==D:
                    self.assertEqual(after['TWA']-before['TWA'],-F(c is None,4))
                    self.assertEqual(after['bACC']-before['bACC'],F(int(a is None)+int(b is None)-int(c is None),4))
                    self.assertEqual(after['recall100'],before['recall100'])
    def test_streaming(self):
        for trigger in TRIGGERS:
            for n in range(1,D+1):
                self.assertEqual(mode(None,trigger,n),trigger if trigger<=n else None)
                self.assertEqual(mode(n,trigger,n),min(n,trigger))
                self.assertEqual(mode(1,trigger,n),1)
    def test_malformed(self):
        p=HERE/'results';tab=read(p/'deadline_edits.csv')
        self.assertRaises(ValueError,summaries,p,tab[1:])
        self.assertRaises(ValueError,summaries,p,[*tab,tab[-1]])
        for key in ['newly_flagged_failures','caught_100','failure_actions_gained','lead_sum','old_fp','old_caught_0','TWA']:
            tmp=[dict(row) for row in tab];tmp[0][key]='9999'
            self.assertRaises(ValueError,summaries,p,tmp)
        self.assertRaises(ValueError,measure,[Case(0,0,1,519),Case(0,1,0,280)],[1,None],520)
    def test_no_alarm_alternative(self):
        cases=[Case(0,0,0,479),Case(0,1,1,520)]
        row=measure(cases,[None,None],520)
        self.assertEqual((row['bACC'],row['wACC'],row['TWA'],row['recall100']),(1.,1.,.5,0.))
if __name__=='__main__':unittest.main()
