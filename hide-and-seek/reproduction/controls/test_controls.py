"""Canaries for the controls. No access to trained scores. Temp folders self-delete."""
import unittest,tempfile,json,gzip,itertools,sys,csv,io
from pathlib import Path
import numpy as np
import landmark,scored
from timers import splitmap,read_source,STUDY,digest
sys.path.insert(0,str(STUDY))
from hns.spec import lock,partition
from hns.report import panels
from hns.metrics import rounded
from hns.grading import csv_bytes

class TestRanks(unittest.TestCase):
    def test_ties_and_orientation(self):
        # Exhaust all weak rankings on five items with up to three levels.
        x=np.array(list(itertools.product(range(3),repeat=5)))
        for label in itertools.product((0,1),repeat=5):
            if min(label)==max(label):continue
            y=np.array(label)
            pairs=[(i,j) for i,yi in enumerate(label) for j,yj in enumerate(label) if yi>yj]
            direct=[sum((2 if v[i]>v[j] else int(v[i]==v[j])) for i,j in pairs)/(2*len(pairs)) for v in x]
            calc=landmark.calc_auc(x,y)[0]
            np.testing.assert_array_equal(direct,calc)
            c=y.sum()
            if c==2:
                ranks=[(landmark.midrank(v)[y==1].sum()-c*(c+1)/2)/len(pairs) for v in x]
                np.testing.assert_array_equal(direct,ranks)

    def test_no_future_or_dead_case(self):
        for w in (1,4):
            def at(x,T=401):
                return {(t,k):v for t,k,v in landmark.read_prefixes(x,T,w)}
            base=[0]*((401+w-1)//w)
            for t in landmark.TIMES:
                x=base.copy();x[t//w-1]=2
                before=at(x)
                x[t//w:]=[100]*(len(x)-t//w)
                now=at(x)
                for key,v in before.items():
                    if key[0]<=t:self.assertEqual(v,now[key])
                self.assertEqual(now[t,'peak'],2)
                self.assertEqual(now[t,'current'],2)
                self.assertNotIn((t,'peak'),at(x[:t//w],t))
            for bad in (base[:-1],base+[4],[float('nan')]+base[1:]):
                self.assertRaises(ValueError,at,bad)

    def test_cluster_weights(self):
        y=np.array([1,1,0,0])
        def block(seq):
            x=np.array([seq,[1]*4,seq])
            return (y,np.stack([landmark.midrank(q) for q in x]),landmark.calc_auc(x,y)[1])
        a=block([1,1,0,0]);b=block([0,0,1,1])
        names=['first','timer','copy']
        r=landmark.two_level({0:[a],1:[a,b]},names,200)
        self.assertEqual(r['estimates']['first']['auc'],2/3)
        self.assertEqual(r['estimates']['first']['equal_task'],.75)
        self.assertEqual(r['estimates']['timer']['shuffle_p'],1)
        self.assertEqual(r['gaps']['copy']['bootstrap95'],[0.,0.])
        self.assertEqual(landmark.two_level({0:[a],1:[a,b]},names,200),r)
        self.assertRaises(ValueError,landmark.two_level,{0:[a,(1-y,a[1],a[2])]},names,5)

def artificial(root):
    # Reuse only durations and outcomes to stress the exact return-file schema.
    # An impossible perfect oracle, a fixed-task score and an inverted oracle.
    # Never create a fit, model or evidence receipt for these temporary canaries.
    roster=read_source(7)
    assign=splitmap(STUDY/'protocol/splits.csv')
    inv={};bykind={};results=[]
    for p in range(3):
        slots={}
        for m,w in [('hide_seek',4),('safe_mlp',1),('safe_lstm',1)]:
            rows=[]
            for q in roster:
                role=assign[p][q.key]
                if role=='train':continue
                value={'hide_seek':q.failure,'safe_mlp':q.task/10,'safe_lstm':1-q.failure}[m]
                s=[value]*((q.T+w-1)//w)
                rows.append(dict(partition=p,role=role,task=q.task,episode=q.episode,T=q.T,success=not q.failure,
                    method=m,arm='primary',width=w,scores=s))
            rel=f'primary/p{p}/{m}/scores.jsonl.gz'
            fp=root/rel
            fp.parent.mkdir(parents=True,exist_ok=True)
            with gzip.open(fp,'wt') as stream:
                for row in rows:stream.write(json.dumps(row)+'\n')
            inv[rel]=digest(fp.read_bytes())
            slots[m]=rows
        results.append(panels(slots,partition(p)))
    path=root/'reports/primary/main';path.mkdir(parents=True)
    source=dict(inventory=inv,cohort_sha256=lock()['cohort']['sha256'],canary_only=True)
    items={'alarms.csv':csv_bytes([row for group in results for row in group['alarms']]),
           'panels.csv':csv_bytes([rounded(row) for group in results for row in group['panels']]),
           'inputs.json':json.dumps(source).encode()}
    for name,content in items.items():(path/name).write_bytes(content)
    (path/'digests.json').write_text(json.dumps({name:digest(content) for name,content in items.items()}))
    return assign,path

class TestIntegration(unittest.TestCase):
    def test_artificial(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);assign,path=artificial(root)
            results=landmark.summarize(root,['primary'],assign)
            q=json.loads(results['landmark.json'])
            for name,auc in [('hide_seek',1),('safe_mlp',.5),('safe_lstm',0)]:
                self.assertEqual(q['estimates'][name]['auc'],auc)
                self.assertEqual(q['estimates'][name]['bootstrap95'],[auc,auc])
            self.assertEqual(len(list(csv.DictReader(io.StringIO(results['landmark_ranks.csv'])))),450)
            metrics=scored.scores(root,['primary'],assign)
            from make_certificate import counts,collapse
            from verify import verify
            from timers import simple
            # Check closed-form time frontiers and integer vote certificates
            # against actual threshold searches on an artificial panel.
            from contextlib import redirect_stdout
            inputs=results|metrics|counts(assign)|collapse(metrics|results)|simple(assign)
            for name,raw in inputs.items():(root/name).write_text(raw)
            with redirect_stdout(io.StringIO()):
                verify(root,['hide_seek','safe_mlp','safe_lstm'])
            for name,column in [('alarm_counts.csv','caught_100'),('pair_votes.csv','hide_seek'),('deadline_counts.csv','successes_at_420')]:
                data=list(csv.DictReader(io.StringIO(inputs[name])))
                data[0][column]='999999'
                (root/name).write_bytes(csv_bytes(data))
                self.assertRaises(ValueError,verify,root,['hide_seek','safe_mlp','safe_lstm'])
                (root/name).write_text(inputs[name])
            alarms=list(csv.DictReader(io.StringIO(metrics['alarm_comparison.csv'])))
            self.assertEqual(sum(row['method']=='hide_seek' for row in alarms),18)
            f=root/'primary/p0/safe_lstm/scores.jsonl.gz';f.write_bytes(f.read_bytes()+b'x')
            self.assertRaisesRegex(ValueError,'score substitution',landmark.at_risk,root,['primary'],assign)
            c=path/'alarms.csv'
            rows=list(csv.DictReader(io.StringIO(c.read_text())))
            rows[0]['native_window']='1';rows[0]['first_alarm']='5'
            c.write_bytes(csv_bytes(rows))
            self.assertRaisesRegex(ValueError,'changed model evidence',scored.readalarms,root,'primary')
            d=path/'digests.json';d.write_text(json.dumps(json.loads(d.read_bytes())|{'alarms.csv':digest(c.read_bytes())}))
            self.assertRaisesRegex(ValueError,'step alignment',scored.readalarms,root,'primary')
if __name__=='__main__':unittest.main()
