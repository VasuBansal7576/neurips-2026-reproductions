"""Forkyard • deterministic synthetic interiors. Python standard library."""
import itertools as it
import random,hashlib,json,gzip
from collections import Counter,defaultdict
from pathlib import Path

SEED=260401985
ACTIONS=('Left','Right','Forward','Pick up','Drop','Toggle','Swap')
EVENTS=('left','right','advance','take','drop','flip','deposit','exchange','still')
ARROWS='>v<^'
PER_GROUP=72
SPLITS=('train','validation','test','challenge')
def front(b):
    i=next(i for i,c in enumerate(b) if c in ARROWS)
    d=ARROWS.index(b[i])
    dx,dy=((1,0),(0,1),(-1,0),(0,-1))[d]
    x,y=i%4+dx,i//4+dy
    return i,y*4+x if 0<=x<4 and 0<=y<4 else None
def context(b,h):
    _,f=front(b)
    return (b[f].lower() if f is not None else '#')+str(int(h!='.'))
def step(b,h,a):
    if type(a)!=int or not 0<=a<7:raise ValueError('Unknown action')
    i,f=front(b)
    q=list(b)
    if a<2:q[i]=ARROWS[(ARROWS.index(b[i])+2*a-1)%4]
    elif f is not None:
        v=b[f]
        if v=='.':
            if a==2:q[i],q[f]='.',q[i]
            elif a==4:q[f],h=h,'.'
        elif a==6 or (a==3 and h=='.'):q[f],h=h,v
        elif a==5:
            if v.lower()=='x':h='.'
            else:q[f]=v.swapcase()
    return ''.join(q)+h
def event(b,h,out):
    q,k=out[:-1],out[-1]
    i,f=front(b)
    if b+h==out:return 'still'
    if b[i]!=q[i]:
        if q[i]=='.':return 'advance'
        return 'right' if (ARROWS.index(q[i])-ARROWS.index(b[i]))%4==1 else 'left'
    if b==q:return 'deposit'
    if q[f]=='.':return 'take'
    if b[f]=='.':return 'drop'
    if k==h:return 'flip'
    return 'exchange'
def orbit(cells):
    pairs=[(v%4,v//4) for v in cells]
    forms=[]
    for _ in range(4):
        for reflect in (False,True):
            forms.append(''.join(sorted(format(4*y+(3-x if reflect else x),'x') for x,y in pairs)))
        pairs=[(3-y,x) for x,y in pairs]
    return min(forms)
def groups():
    groups=defaultdict(list)
    for cells in it.combinations(range(16),4):
        if any(abs(i%4-j%4)+abs(i//4-j//4)==1 for i,j in it.combinations(cells,2)):
            groups[orbit(cells)].append(cells)
    ids=sorted(groups)
    random.Random(SEED).shuffle(ids)
    return [(s,g,groups[g]) for j,g in enumerate(ids) for s in [SPLITS[0 if j%10<6 else 1 if j%10<8 else j%10-6]]]
def generate():
    for split,key,geos in groups():
        r=random.Random(SEED+int(key,16))
        seen=set()
        while len(seen)<PER_GROUP:
            cells=list(r.choice(geos))
            r.shuffle(cells)
            b=['.']*16
            idx=cells.pop()
            b[idx]=r.choice(ARROWS)
            letters=list('kbx')
            r.shuffle(letters)
            for pos,ch in zip(cells,letters):b[pos]=r.choice((ch,ch.upper()))
            b=''.join(b)
            h=r.choice('......kKbBxX') if split!='challenge' else r.choice('kK')
            ctx=context(b,h)
            if (ctx[0]=='x' and h.lower()=='k')!=(split=='challenge'):continue
            if b+h in seen:continue
            seen.add(b+h)
            weights=[4,4,10 if ctx[0]=='.' else 1,8 if ctx[1]=='0' and ctx[0] in 'kbx' else 1,
                     7 if ctx=='.1' else 1,6 if ctx[0] in 'kbx' else 1,5 if ctx[0] in 'kbx' else 1]
            a=r.choices(range(7),weights)[0]
            yield dict(id=key+'-'+str(len(seen)).zfill(2),group=key,split=split,board=b,hand=h,recorded=a)
def fit(rows):
    train=[r for r in rows if r['split']=='train']
    prior=defaultdict(Counter)
    inverse=defaultdict(Counter)
    sample=random.Random(SEED+13).sample(train,200)
    for r in train:
        b,h,a=r['board'],r['hand'],r['recorded']
        e=event(b,h,step(b,h,a))
        prior[context(b,h)][e]+=1
    for r in sample:
        b,h,a=r['board'],r['hand'],r['recorded']
        e=event(b,h,step(b,h,a))
        inverse[e][a]+=1
    return prior,{e:max(range(7),key=lambda a:inverse[e][a]) for e in EVENTS},sample
def propose(prior,inv,b,h,seed,count):
    c=prior[context(b,h)]
    draws=random.Random(seed).choices(EVENTS,[c[e] for e in EVENTS],k=count)
    return [(e,inv[e]) for e in dict.fromkeys(draws)]
def pairs():
    rows=list(generate())
    prior,inv,_=fit(rows)
    for r in rows:
        b,h,a=r['board'],r['hand'],r['recorded']
        outcome=[step(b,h,j) for j in range(7)]
        g,p=propose(prior,inv,b,h,SEED+int(r['id'].replace('-',''),16),1)[0]
        same=int(r['id'][-2:])%8==0
        q=a if same else p
        yield dict(**r,goal_event=g,inferred=p,control=same,executed=q,
                   changed=outcome[q]!=outcome[a],**{'y'+str(j):y for j,y in enumerate(outcome)})
def load(split,root=Path(__file__).parent):
    if split not in SPLITS:raise ValueError(split)
    with gzip.open(root/'data'/f'{split}.jsonl.gz','rt') as f:
        for line in f:yield json.loads(line)
def write(root):
    import contextlib
    folder=root/'data'
    folder.mkdir(exist_ok=True,parents=True)
    with contextlib.ExitStack() as stack:
        files={s:stack.enter_context(gzip.GzipFile(str(folder/(s+'.jsonl.gz')),mode='wb',mtime=0)) for s in SPLITS}
        for row in pairs():files[row['split']].write((json.dumps(row,separators=(',',':'))+'\n').encode())
    (root/'SHA256SUMS').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  data/'+f.name+'\n' for f in sorted(folder.glob('*.jsonl.gz'))))
if __name__=='__main__':write(Path(__file__).parent)
