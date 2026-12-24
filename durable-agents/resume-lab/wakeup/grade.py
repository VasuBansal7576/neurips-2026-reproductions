"""Independent read-only grading of the local native wake-up study. Python standard library."""
from __future__ import annotations
from collections import Counter
from datetime import datetime
from hashlib import sha256
from itertools import product, combinations_with_replacement
from pathlib import Path
import argparse,gzip,json,sys

ROOT=Path(__file__).resolve().parent
APPS=('blind-early','blind-late','revision-early','revision-late','clear-first','poll-all')
STOPS=('clean','stop')
SLOTS=('G','S','P')
ENGINES=('mastra','langgraph')
AUTH=('A','B','revoked','pending')
CHALLENGE=[()]+[((g,v),) for v in AUTH[:3] for g in SLOTS]+[
 (('G','A'),('S','revoked')), (('S','A'),('P','revoked')),
 (('G','revoked'),('S','B')), (('G','A'),('P','B')),
 (('G','A'),('S','B'),('P','A')), (('S','A'),('S','A'))]
BYTECODE=('plan.lock','PLAN.md','../package-lock.json','../package.json','matrix.ts','ledger.ts','worker.ts','study.ts','tsconfig.json','../tsconfig.json')
def need(b,m):
    if not b:raise ValueError(m)
def sha(b):return sha256(b).hexdigest()
def fetch(p):
    need(p.is_file() and not p.is_symlink(),str(p))
    return p.read_bytes()
def dedup(items):
    d=dict(items)
    need(len(d)==len(items),'duplicate JSON field')
    return d
def load(b):return json.loads(b,object_pairs_hook=dedup,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite value')))
def normalized(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def require_equal(actual,expected,where):
    need(normalized(actual)==normalized(expected),where)
def header(folder):
    receipt=load(fetch(folder/'receipt.json'))
    plan=load(fetch(ROOT/'plan.lock'))
    need(receipt['schema']==1 and datetime.fromisoformat(plan['utc'])<datetime.fromisoformat(receipt['began'])<=datetime.fromisoformat(receipt['ended']),'local chronology')
    require_equal(plan['sha256'],{f:sha(fetch(ROOT/f)) for f in ('PLAN.md','../package-lock.json','../package.json')},'plan version')
    require_equal(receipt['inputs'],{f:sha(fetch(ROOT/f)) for f in BYTECODE},'run sources')
    require_equal(receipt['versions'],load(fetch(ROOT/'../package.json'))['dependencies'],'dependency versions')
    need(set(receipt['observations'])==set(ENGINES),'engine set')
    for name,r in receipt['observations'].items():
        stages=r['stages']
        require_equal([(s['phase'],s['exit']) for s in stages],[('admit',0),('interrupt',87),('drain',0),('rescue',0)],'process control')
        for s in stages:
            if s['exit']==87:need(s['summary'] is None,'interrupted child returned')
            else:need(s['summary']['engine']==name and s['summary']['phase']==s['phase'] and s['summary']['checked']==192,'phase evidence')
            for file in ('application.db','workflow.db'):
                x=s['stores'][file]
                need(x['bytes']>0 and len(x['sha256'])==64 and all(c in '0123456789abcdef' for c in x['sha256']),'file evidence')
        # The claim-only dispatcher must not mutate the workflow database.
        for file in ('workflow.db','workflow.db-wal'):
            require_equal(stages[0]['stores'].get(file),stages[1]['stores'].get(file),'checkpoint changed during interruption')
    return receipt
def stream(folder,meta,engine,stage):
    data=fetch(folder/(engine+'-'+stage+'.json.gz'))
    ident=meta['observations'][engine]['streams'][stage]
    need(sha(data)==ident['gzip_sha256'],'compressed ledger digest')
    raw=gzip.decompress(data)
    need(sha(raw)==ident['sha256'] and len(raw)==ident['bytes'],'ledger digest')
    return load(raw)
def wake(history,app,condition):
    """Closed form for a single observation before any edit, no changes past review close."""
    if app=='poll-all':return True
    if condition=='stop' and app.endswith('-early'):return False
    if app.startswith('blind-'):return any(slot=='P' for slot,_ in history)
    return len(history)>0
def outcome(history):
    return history[-1][1] if history and history[-1][1] in {'A','B'} else None
def reconstruct(h,app,mode):
    events=CHALLENGE[h]
    rev=1;goal='pending';bit=1;log=[];effects=[]
    def step(phase,action,detail=''):
        log.append(dict(phase=phase,action=action,rev=rev,goal=goal,dirty=bit,detail=detail))
    def changes(g):
        nonlocal rev,goal,bit
        for slot,val in events:
            if slot==g:
                rev+=1;goal=val;bit=1
                step('interrupt' if g=='P' else 'admit','edit-'+g)
    def try_claim(phase):
        nonlocal bit
        ready=app=='poll-all' or bool(bit)
        step(phase,'eligible',str(ready).lower())
        if ready:
            if app.endswith('-early'):bit=0
            step(phase,'claim')
        return ready
    def run(phase):
        nonlocal bit
        step(phase,'manual' if phase=='rescue' else 'resume')
        address=outcome(events)
        if address:effects.append(dict(phase=phase,rev=rev,recipient=address))
        step(phase,'receive',address or 'none')
        bit=0
        step(phase,'done',address or 'none')
    def sample():
        return dict(id=f'report-{h:02}-{app}-{mode}',h=h,method=app,restart=mode,edits=events,log=list(log),effects=list(effects))
    step('admit','admit')
    if app=='clear-first':bit=0
    step('admit','read')
    changes('G')
    step('admit','suspend','1')
    changes('S')
    if app.startswith('blind-') or (app.startswith('revision-') and rev==1):bit=0
    step('admit','park')
    changes('P')
    if mode=='stop':try_claim('interrupt')
    step('drain','recover','waiting/1')
    resumed=try_claim('drain')
    need(wake(events,app,mode)==resumed,'protocol vs closed form')
    if resumed:run('drain')
    state='done' if resumed else 'waiting'
    step('drain','rescan',state)
    primary=sample()
    step('rescue','check',state+'/1')
    if not resumed:run('rescue')
    step('rescue','verify','done')
    return primary,sample()
def counts(expected,actual,woke,manual,restored):
    wrong=sum(recipient!=expected for recipient in actual)
    return dict(jobs=1,approved=int(expected is not None),exact=int(actual==([] if expected is None else [expected])),
        misses=int(expected is not None and expected not in actual),wrong=wrong,duplicates=max(0,len(actual)-1),
        resumes=int(woke),unnecessary=int(woke and expected is None),manual=int(manual),
        rescued=int(expected is not None and not actual and restored==[expected]))
def combine(groups):
    out=Counter()
    for g in groups:out.update(g)
    return dict(out)
def evaluate(primary,after):
    need(len(primary)==len(after)==192,'cohort size')
    result={app:{s:Counter() for s in STOPS} for app in APPS};patients=[]
    for pos,(h,app,mode) in enumerate(product(range(len(CHALLENGE)),APPS,STOPS)):
        x=primary[pos];y=after[pos]
        first,full=reconstruct(h,app,mode)
        require_equal(x,first,'native primary '+first['id'])
        require_equal(y,full,'native follow-up '+first['id'])
        need(x['log']==y['log'][:len(x['log'])],'edited pre-rescue history')
        woke=any(a['action']=='resume' for a in x['log'])
        manual=any(a['action']=='manual' for a in y['log'])
        expected=outcome(CHALLENGE[h]);actual=[v['recipient'] for v in x['effects']];restored=[v['recipient'] for v in y['effects']]
        z=counts(expected,actual,woke,manual,restored)
        result[app][mode].update(z)
        patients.append(dict(h=h,app=app,mode=mode,expected=expected,actual=actual,manual=manual,after=restored,
            log=[[r['phase'],r['action'],r['rev'],r['goal'],r['dirty'],r['detail']] for r in y['log']]))
    for k in result:result[k]['both']=combine(result[k].values())
    return dict(measured=result,histories=CHALLENGE,jobs=patients)
def histories():
    for n in range(5):
        for slots in combinations_with_replacement(SLOTS,n):
            for words in product(AUTH,repeat=n):
                yield tuple(zip(slots,words))
def model():
    # Independent bit-state simulation for the extended schedules. Read is always at revision 1.
    grouped={app:{m:Counter() for m in STOPS} for app in APPS}
    num=Counter();parts=Counter()
    for hist in histories():
        num[len(hist)]+=1
        approved=outcome(hist) is not None
        parts['any' if hist else 'quiet']+=1
        if approved:parts['approved']+=1
        for app in APPS:
            bit=app!='clear-first'
            read_rev=revision=1
            for s in SLOTS:
                for slot,v in hist:
                    if slot==s:bit=True;revision+=1
                if s=='S' and (app.startswith('blind') or app.startswith('revision') and revision==read_rev):bit=False
            for mode in STOPS:
                requested=app=='poll-all' or (bit and not (mode=='stop' and app.endswith('early')))
                need(requested==wake(hist,app,mode),'closed form in extended study')
                grouped[app][mode].update(dict(jobs=1,exact=int(not approved or requested),approved=int(approved),
                  misses=int(approved and not requested),resumes=int(requested),unnecessary=int(requested and not approved)))
    require_equal(list(num.values()),[1,12,96,640,3840],'schedule universe')
    return dict(histories=sum(num.values()),by_length=dict(num),groups=grouped,parts=dict(parts))
def grade(folder):
    r=header(folder);records={}
    for engine in ENGINES:
        records[engine]=evaluate(stream(folder,r,engine,'drain'),stream(folder,r,engine,'rescue'))
    require_equal(records[ENGINES[0]],records[ENGINES[1]],'different logical ledgers')
    return dict(**records[ENGINES[0]],engines=ENGINES,extended=model())
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path,nargs='?',default=ROOT/'evidence')
    p.add_argument('--save',type=Path,help='create a new result file')
    a=p.parse_args()
    report=grade(a.folder)
    if a.save:
        with a.save.open('x') as f:json.dump(report,f,separators=(',',':'),sort_keys=True);f.write('\n')
    if (ROOT/'evidence/results.json').is_file():
        require_equal(report,load(fetch(ROOT/'evidence/results.json')),'reference results')
    print('Each runtime with 192 jobs and a frozen pre-rescue ledger')
    for k,r in report['measured'].items():
        a,b,c=r['clean'],r['stop'],r['both']
        print(k,'misses',a['misses'],b['misses'],'wakes',c['resumes'],'unnecessary',c['unnecessary'],'rescued',c['rescued'])
    print('Model extension',report['extended']['histories'],'histories')
if __name__=='__main__':main()
