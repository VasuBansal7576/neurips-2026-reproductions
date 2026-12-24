"""Independent snapshot per validation case. Resample held-together layout orbits."""
import csv,json,random,statistics as st
from collections import defaultdict
from engine import Lab
from boards import SEED
def report(lab):
    output={}
    with open('benchmark.csv','w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['split','index','case','method','action','event','gain_nats'])
        for split in ('test','challenge'):
            pairs=[]
            for i,s in enumerate(lab.inputs):
                p=lab.compare(i,split)
                for m,v in p.items():w.writerow([split,i,s['id'],m,v['action'],v['event'],v['gain']])
                pairs.append(p)
            stats={}
            for m in ('WAV','BALD','Log'):
                g=[r[m]['gain'] for r in pairs]
                stats[m]=dict(mean=st.mean(g),helps=sum(x>0 for x in g),hurts=sum(x<0 for x in g),flat=g.count(0))
            for m in ('BALD','Log'):
                groups=defaultdict(list)
                diff=[]
                for i,r in enumerate(pairs):
                    d=r['WAV']['gain']-r[m]['gain']
                    diff.append(d)
                    groups[lab.inputs[i]['id'].split('-')[0]].append(d)
                v=[st.mean(g) for g in groups.values()]
                rng=random.Random(SEED+19)
                boot=sorted(st.fmean(rng.choices(v,k=len(v))) for _ in range(5000))
                stats['WAV minus '+m]=dict(delta=st.mean(diff),n_groups=len(v),interval=[boot[124],boot[4874]],
                    wins=sum(x>0 for x in diff),ties=diff.count(0),losses=sum(x<0 for x in diff))
            stats['start']=lab.nll(split)
            stats['examples']={}
            for name,fn in [('help',lambda r:r['WAV']['gain']-r['BALD']['gain']),
                            ('hurt',lambda r:-r['WAV']['gain']),
                            ('switch',lambda r:r['WAV']['gain']-r['Log']['gain']),
                            ('tie',lambda r:int(r['WAV']['action']==r['BALD']['action']))]:
                stats['examples'][name]=max(range(len(pairs)),key=lambda i:fn(pairs[i]))
            output[split]=stats
    return output
if __name__=='__main__':
    scores=report(Lab())
    print(json.dumps(scores,indent=2))
