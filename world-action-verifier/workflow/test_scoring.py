"""Independent full rescoring with fresh updates on every alternative."""
import math
from collections import Counter
from engine import Lab,features,bald
import boards as B
def check():
    lab=Lab()
    before={k:tuple(v) for k,v in lab.posterior.items()}
    assert abs(bald([1,1])-(math.log(2)-.5))<1e-12
    for i in (342,278,196):
        s=lab.menu(i)
        assert set(s)=={'case','id','board','hand','recorded','menu'}-{'case'}
        assert not any(k.startswith('y') for k in s)
        for split in ('test','challenge'):
            for m,v in lab.compare(i,split).items():
                params={k:list(z) for k,z in before.items()}
                def estimate(b,h,a):
                    key=features(b,h,a)
                    return params.setdefault(key,[1]*9)
                estimate(s['board'],s['hand'],v['action'])[B.EVENTS.index(v['event'])]+=1
                losses=[]
                for row in B.load(split):
                    b,h=row['board'],row['hand']
                    for a in range(7):
                        counts=estimate(b,h,a)
                        answer=B.event(b,h,row['y'+str(a)])
                        losses.append(math.log(sum(counts))-math.log(counts[B.EVENTS.index(answer)]))
                assert len(losses)==9576
                assert abs(v['after_loss']-math.fsum(losses)/9576)<1e-12
    assert all(tuple(lab.posterior[k])==v for k,v in before.items())
    print('Checked analytic BALD and 18 brute-force update scores against 172,368 individual labels.')
if __name__=='__main__':check()
