"""One-label acquisition with a categorical world model, a learned change prior and an inverse."""
from collections import Counter,defaultdict
from functools import lru_cache
from math import log,fsum
import boards as B

def features(board,hand,a):
    # Deliberate capacity limit. All movable objects share one response table.
    front,busy=B.context(board,hand)
    return ('object' if front in 'kbx' else front,busy,a)
def harmonic(n):return fsum(1/i for i in range(1,n+1))
def bald(alpha):
    # Exact posterior MI for a categorical distribution under a Dirichlet posterior.
    t=sum(alpha)
    return fsum((n/t)*(harmonic(n)-log(n/t)) for n in alpha)-harmonic(t)
class Lab:
    def __init__(self):
        train=list(B.load('train'))
        self.prior,self.inverse,initial=B.fit(train)
        self.posterior=defaultdict(lambda:[1]*len(B.EVENTS))
        for r in initial:
            a=r['recorded']
            b,h=r['board'],r['hand']
            e=B.event(b,h,r['y'+str(a)])
            self.posterior[features(b,h,a)][B.EVENTS.index(e)]+=1
        # No successors or answers enter the query API.
        self.inputs=[{k:r[k] for k in ('id','board','hand','recorded')} for r in B.load('validation')]
    def menu(self,index):
        s=self.inputs[index]
        b,h=s['board'],s['hand']
        draw=B.propose(self.prior,self.inverse,b,h,B.SEED+int(s['id'].replace('-',''),16),32)
        return dict(**s,menu=[dict(goal=g,action=a) for g,a in draw])
    def choose(self,s,method):
        ranking=[]
        for choice in s['menu']:
            a=choice['action']
            alpha=self.posterior[features(s['board'],s['hand'],a)]
            if method=='WAV':value=-log(alpha[B.EVENTS.index(choice['goal'])]/sum(alpha))
            elif method=='BALD':value=bald(alpha)
            else:raise ValueError('Unknown strategy')
            ranking.append(dict(**choice,score=value))
        return max(ranking,key=lambda x:x['score'])
    def execute(self,s,a):
        b,h=s['board'],s['hand']
        after=B.step(b,h,a)
        truth=B.event(b,h,after)
        key=features(b,h,a)
        alpha=self.posterior[key]
        return dict(action=a,event=truth,after=after,prediction=B.EVENTS[max(range(len(alpha)),key=alpha.__getitem__)],
                    surprise=-log(alpha[B.EVENTS.index(truth)]/sum(alpha)))
    @lru_cache(None)
    def target(self,split):
        if split not in ('test','challenge'):raise ValueError(split)
        counts=defaultdict(Counter)
        total=0
        for r in B.load(split):
            for a in range(7):
                b,h=r['board'],r['hand']
                e=B.event(b,h,r['y'+str(a)])
                counts[features(b,h,a)][B.EVENTS.index(e)]+=1
                total+=1
        return counts,total
    def nll(self,split,update=None):
        counts,n=self.target(split)
        def loss(key):
            alpha=self.posterior[key].copy()
            if update and key==update[0]:alpha[update[1]]+=1
            return fsum(-num*log(alpha[j]/sum(alpha)) for j,num in counts[key].items())
        return fsum(map(loss,counts))/n
    def score(self,s,pick,split):
        row=self.execute(s,pick['action'])
        if 'after' in pick:
            if pick['after']!=row['after'] or pick['event']!=row['event']:raise ValueError('Bad observed label')
            row={k:pick[k] for k in row}
        update=(features(s['board'],s['hand'],pick['action']),B.EVENTS.index(row['event']))
        before=self.nll(split)
        after=self.nll(split,update)
        return {**pick,**row,'before_loss':before,'after_loss':after,'gain':before-after}
    def compare(self,index,split):
        s=self.menu(index)
        picks={m:self.choose(s,m) for m in ('WAV','BALD')}
        picks['Log']=dict(action=s['recorded'])
        return {m:self.score(s,p,split) for m,p in picks.items()}
