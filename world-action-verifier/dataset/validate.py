"""Independent grader via complex coordinates, explicit entity map and hand transfer."""
from pathlib import Path
from collections import Counter
import hashlib,json,sys,math
import boards
ROOT=Path(__file__).parent
def reference(board,held,action):
    objects={}
    for n,token in enumerate(board):
        p=complex(n%4,n//4)
        if token in 'kKbBxX':objects[p]=token
        if token in '>v<^':agent=p;heading={'>':1,'<':-1,'^':-1j,'v':1j}[token]
    destination=agent+heading
    if action==0:heading*=-1j
    elif action==1:heading*=1j
    elif 0<=destination.real<=3 and 0<=destination.imag<=3:
        item=objects.get(destination)
        if action==2 and item is None:agent=destination
        if action==3 and held=='.' and item:held=objects.pop(destination)
        if action==4 and held!='.' and not item:objects[destination],held=held,'.'
        if action==5 and item:
            if item in 'Xx':held='.'
            else:objects[destination]=dict(zip('kKbB','KkBb'))[item]
        if action==6 and item:
            cargo=held
            held=objects.pop(destination)
            if cargo!='.':objects[destination]=cargo
    objects[agent]={1:'>',-1:'<',1j:'v',-1j:'^'}[heading]
    return ''.join(objects.get(complex(x,y),'.') for y in range(4) for x in range(4))+held
def require(test,why):
    if not test:raise ValueError(why)
def verify(r):
    b,h=r['board'],r['hand']
    require(len(b)==16 and sorted(c.lower() for c in b if c in 'kKbBxX')==['b','k','x'] and
            sum(c in '>v<^' for c in b)==1 and h in '.kKbBxX','board')
    require(boards.orbit([i for i,c in enumerate(b) if c!='.'])==r['group'],'geometry')
    require((boards.context(b,h)[0]=='x' and h.lower()=='k')==(r['split']=='challenge'),'unseen task')
    for a in range(7):
        require(reference(b,h,a)==r['y'+str(a)],f"{r['id']} corrupt action {a}")
    r0=r['recorded']
    q=r['executed']
    require(q==(r0 if r['control'] else r['inferred']),'intervention')
    require(r['changed']==(r['y'+str(q)]!=r['y'+str(r0)]),'comparison')
def validate():
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        digest,path=line.split()
        require(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,'checksum')
    seen=set()
    groups={}
    counts={}
    generated={r['id']:r for r in boards.pairs()}
    for split in boards.SPLITS:
        c=Counter()
        for r in boards.load(split):
            verify(r)
            require(generated.pop(r['id'])==r and r['split']==split,'regeneration')
            require(groups.setdefault(r['group'],split)==split,'layout collision')
            k=r['board']+r['hand']
            require(k not in seen,'initial state repeated')
            seen.add(k)
            c['rows']+=1
            c['outcomes']+=7
            c['groups']=sum(s==split for s in groups.values())
            if r['control']:
                require(not r['changed'],'control failed')
                c['identity']+=1
            else:
                c['natural']+=1
                c['action_diff']+=int(r['inferred']!=r['recorded'])
                c['outcome_diff']+=int(r['changed'])
                c['proposal_noop']+=int(r['y'+str(r['executed'])]==k)
        counts[split]=dict(c)
    require(not generated,'missing examples')
    print(json.dumps(counts,indent=2))
if __name__=='__main__':
    if '--fail' in sys.argv:
        r=next(boards.load('test'))
        r['y0']=r['y1']
        verify(r)
    else:validate()
