"""Recompute every panel, the 224 aggregates and malformed-table rejection."""
from pathlib import Path
from fractions import Fraction
import csv
import unittest
import copy
import itertools
from balance import ROOT,source,build,NAMES,ROLES,ALPHAS,PARTS
class Balance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT/'results/alarm_comparison.csv').open() as f:
            cls.x=[r for r in csv.DictReader(f) if r['method'] in {*NAMES,'hide_seek'}]
    def test_aggregate(self):
        with (ROOT/'results/score_balance.csv').open() as f:cached=list(csv.DictReader(f))
        signatures=set()
        for r in cached:
            key=tuple(r[k] for k in ('baseline','role','partition','alpha'))
            name,role,part,alpha=key
            self.assertNotIn(key,signatures)
            signatures.add(key)
            def matches(x):
                return x['role']==role and part in (x['partition'],'mean') and alpha in (x['alpha'],'mean')
            total=[]
            for k,method in [('hns','hide_seek'),('reference',name)]:
                rows=[u for u in self.x if u['method']==method and matches(u)]
                self.assertEqual(len(rows),int(r['settings']))
                def value(f):return sum(f(x) for x in rows)/len(rows)
                quiet=value(lambda s:1-Fraction(int(s['fp']),int(s['successes'])))
                detect=value(lambda s:1-Fraction(int(s['fn']),int(s['failures'])))
                timely=value(lambda s:2*Fraction(s['TWA'])-Fraction(int(s['tn']),int(s['successes'])))
                vector=[quiet,detect,timely,(timely+quiet)/2,(detect+quiet)/2]
                for t,x in zip(('specificity','recall','credit','timed','balanced'),vector,strict=True):
                    self.assertAlmostEqual(float(r[k+'_'+t]),float(x),places=11)
                total.append(vector)
            for j,k in [(0,'success_term'),(2,'failure_term')]:
                self.assertAlmostEqual(float(r[k]),float((total[0][j]-total[1][j])/2),places=11)
            self.assertAlmostEqual(float(r['gap_timed']),float(r['success_term'])+float(r['failure_term']),places=11)
        self.assertEqual(signatures,set(itertools.product(NAMES,ROLES,('mean',*PARTS),('mean',*ALPHAS))))
    def test_reject(self):
        self.assertRaises(ValueError,source,self.x[:-1])
        self.assertRaises(ValueError,source,self.x+[self.x[0]])
        for field,value in [('role','unknown'),('tp','-1'),('credit','NaN'),('credit','1.1'),('TWA','0.00001'),('bACC','0.00009')]:
            x=copy.deepcopy(self.x);x[3][field]=value
            self.assertRaises(ValueError,build,x)
if __name__=='__main__':unittest.main()
