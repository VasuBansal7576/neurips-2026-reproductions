"""Adversarial checks for the release's second arithmetic reader."""
import csv,io,json,itertools,tempfile,unittest
from pathlib import Path
from check_summaries import check_envelopes,check_tails,credit,envelope,rows,HERE,METHODS
class TestSummaries(unittest.TestCase):
    def test_integer_order_statistic(self):
        # Exhaustive direct alarm search independently of the closed form.
        for m in range(1,6):
            for lengths in itertools.combinations_with_replacement(range(1,7),m):
                want=[max([0]+[3*(6-t) for t in range(1,7) if sum(n>=t for n in lengths)<=b])
                      for b in range(m+1)]
                self.assertEqual(credit(6,3,lengths),want)
    def test_non_neighboring_mixture(self):
        self.assertEqual(envelope([1,1,5,5,9,10]),[1,3,5,7,9,10])
    def mutate(self,source,table,alter,fn):
        with tempfile.TemporaryDirectory() as root:
            dst=Path(root)
            for name in ('alarm_comparison','time_envelopes','alarm_means','ending_panels','ending_means'):
                file=name+'.csv'
                if name!=table:
                    (dst/file).write_bytes((source/file).read_bytes())
                    continue
                data=rows(source,file)
                alter(data)
                with (dst/file).open('w',newline='') as f:
                    w=csv.DictWriter(f,fieldnames=list(data[0]))
                    w.writeheader();w.writerows(data)
            with self.assertRaisesRegex(ValueError,'credit|disagreement|ending coverage|tail'):
                fn(dst)
    def test_changed_values_fail(self):
        source=HERE/'results'
        if not (source/'ending_panels.csv').exists():
            source=HERE/'core-stats'
        methods=METHODS if source.name=='results' else METHODS[:4]
        check_envelopes(source)
        def tail(path):return check_tails(path,methods)
        tail(source)
        def change_curve(data):
            next(r for r in data if r['benefit']=='credit')['mixture']='0.6395781'
        self.mutate(source,'time_envelopes',change_curve,check_envelopes)
        self.mutate(source,'alarm_means',lambda a:a[1].update(credit_minus_by_task='0.7662841'),check_envelopes)
        self.mutate(source,'ending_panels',lambda a:a.pop(),tail)
        self.mutate(source,'ending_panels',lambda a:a[0].update(change_fp='1'),tail)
        self.mutate(source,'ending_means',lambda a:a[0].update(bACC='0.2604'),tail)
if __name__=='__main__':unittest.main()
