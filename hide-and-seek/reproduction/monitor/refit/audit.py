"""Verify the public experiment with the standard library. Recover every reported contrast."""
from __future__ import annotations
from pathlib import Path
import csv,gzip,io,sys,statistics,math,re,argparse,itertools,json
from fractions import Fraction as F
from collections import defaultdict

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from replay import sha,CONTROL,MODES,ALPHAS,ROLES,METRICS,encode,rows_csv,need

RULES=['cycle','replace']
CLOCKS=['current','past']
LIB='127ba1fb36beca0f3de9a5ca947f1f595997e60fc74fb50b3f2e7df5573893dc'
SOURCE='2af7c762de10adcaed8684836e521f3ab4801a68e8afc77494c88e0545b0b6c1'
PROTOCOL='8d7b5e4c8c3df356a51e363aa8c7627b2e52c9b0c885d66983a120ab9915b5bf'
ORDER=['short','mlp','lstm','shared4_mlp']


def parse(s):
    reader=csv.DictReader(io.StringIO(s.decode()))
    need(reader.fieldnames and len(set(reader.fieldnames))==len(reader.fieldnames),'CSV header')
    vals=list(reader)
    need(vals and all(None not in v and None not in v.values() for v in vals),'CSV record')
    return vals


def sha_ok(x):
    return re.fullmatch('[a-f0-9]{64}',x) is not None


def trials(rules):
    return [f'{r}-{c}-p{s}' for r in rules for s in range(3) for c in CLOCKS]


def history(info,updates,fixture):
    need(info['synthetic'] is fixture,'fixture mismatch')
    ref=(HERE/'original.json').read_bytes()
    need(sha(ref)==info['anchor']==CONTROL and info['runner']==LIB,'control code')
    refs=json.loads(ref)
    status=info['status']
    need(status in ('complete','complete_cycle'),'partial fit block')
    rules=RULES if status=='complete' else RULES[:1]
    expected=trials(rules)
    need(set(info['fits'])==set(expected),'missing fits')
    vals=[info['fits'][name]['elapsed_s'] for name in expected[:6]]
    gate=info['timing_gate']
    floor=max(1.13*sum(vals),6*max(vals)*1.04)+12
    need(abs(floor-gate['required_s'])<1e-8 and gate['allow']==(len(rules)==2) and
         (gate['remaining_s'] is None or gate['allow']==(gate['remaining_s']>=floor)),'timing gate')
    if not fixture:
        env=info['environment']
        need(info['cohort']==SOURCE and info['protocol']=='a584655910d632fac1b08ce7da6c46d6506e52c6c91ae6ee0e8494b8293bb20a',
             'cohort and protocol')
        need(info['provider'] and env['accelerator']=='NVIDIA L4' and env['deterministic'] and not env['tf32'] and
             env['workspace']==':4096:8' and env['torch']=='2.8.0+cu128' and env['cuda']=='12.8' and
             env['numpy']=='2.2.6' and env['cudnn']==91002 and env['interop']==env['threads']==1,'hardware')
    n=2 if fixture else 300
    need(len(updates)==len(expected)*4*n,'update coverage')
    mirror={}
    for j,name in enumerate(expected):
        r=info['fits'][name]
        s=r['partition']
        need(name==f"{r['sampler']}-{r['clock']}-p{s}" and r['epochs']==n and r['updates']==n*4,'fit')
        need(all(sha_ok(r[k]) for k in ('initial','model','draws','epoch_log','predictions','score_content')),'digest')
        if not fixture:need(r['initial']==refs[str(s)]['initial'],'original initialization')
        sig=(r['initial'],r['draws'])
        need(sig==mirror.setdefault((r['sampler'],s),sig),'clock pairing')
        history=[]
        for i in range(n):
            offset=(j*n+i)*4
            batch=updates[offset:offset+4]
            for b,t in enumerate(batch):
                need(set(t)==set('fit epoch batch draw_sha256 unique epoch_s step_s loss inter intra l2 mean_proxy_onset'.split()),
                     'unexpected update fields')
                need(t['fit']==name and int(t['epoch'])==i+1 and int(t['batch'])==b+1,'update order')
                need(all(t[k]==batch[0][k] for k in ('unique','epoch_s','draw_sha256')),'epoch agreement')
                need(sha_ok(t['draw_sha256']) and 0<int(t['unique'])<=210,'draw summary')
                val=[float(t[k]) for k in 'loss inter intra l2 mean_proxy_onset epoch_s step_s'.split()]
                need(all(math.isfinite(v) and v>=0 for v in val),'telemetry')
                loss,base,intra,l2,onset,t0,t1=val
                need(abs(loss-base-.1*intra)<2e-6 and l2==0 and t0>0 and onset<=130
                     and (i>=(1 if fixture else 50) or intra==0),'objective identity')
            history.append(batch[0]['draw_sha256'])
        need(r['draws']==sha(encode(history)),'draw digest')
        if not fixture and r['sampler']=='cycle':need(refs[str(s)]['draws']==history,'900 matched draws')
    return rules


def index(root,fixture):
    if fixture:return {},{}
    prior=parse((root/'results/panels.csv').read_bytes())
    q={}
    den={}
    names={('primary','hide_seek'):'short',('primary','safe_mlp'):'mlp',
           ('primary','safe_lstm'):'lstm',('shared4','safe_mlp'):'shared4_mlp'}
    for row in prior:
        k=(row['arm'],row['method'])
        if row['replay']!='main' or k not in names:continue
        cell=int(row['partition']),row['role'],row['alpha']
        counts=int(row['failures']),int(row['successes'])
        need(counts==den.setdefault(cell,counts),'cohort counts')
        pos=('main',names[k],*cell)
        need(pos not in q,'original duplicated')
        q[pos]={x:float(row[x]) for x in METRICS}
    need(len(q)==72,'earlier table')
    return q,den


def measures(root,records,rules,fixture):
    q,den=index(root,fixture)
    expected=trials(rules)
    need(len(records)==24*len(expected),'full grid')
    first={}
    local={}
    stats=[]
    for row in records:
        need(set(row)==set(('fit partition role alpha setting distinct_first first_alarm threshold_ties first_ties '
              'lost added earlier later TP FN TN FP failure_credit_num failure_credit_den bACC wACC TWA TPR TNR').split()),
              'panel fields')
        f=row['fit']
        s=int(row['partition'])
        role=row['role']
        a=row['alpha']
        m=row['setting']
        need(f in expected and f.endswith('-p'+str(s)) and role in ROLES and a in ALPHAS and m in MODES,'panel key')
        label=(m,f[:-3],s,role,a)
        need(label not in q,'duplicate panel')
        v={k:int(t) for k,t in row.items() if k not in METRICS+('fit','role','alpha','setting')}
        need(min(v.values())>=0,'nonnegative counts')
        p=v['TP']+v['FN']
        n=v['TN']+v['FP']
        total=p+n
        need(p*n and total=={'seen':105,'unseen':150}[role] and
             (p,n)==den.setdefault((s,role,a),(p,n)),'class counts')
        lead=F(v['failure_credit_num'],v['failure_credit_den'])
        need(0<=lead<=v['TP'] and (fixture or ((lead*130).denominator==1 and
                                          lead<=F(129*v['TP'],130))),'action-clock credit')
        tpr=F(v['TP'],p)
        tnr=F(v['TN'],n)
        values=[(tpr+tnr)/2,F(v['TP']+v['TN'],total),(lead/p+tnr)/2,tpr,tnr]
        q[label]={k:float(x) for k,x in zip(METRICS,values,strict=True)}
        need(all(float(row[k])==q[label][k] for k in METRICS),'exact metrics')
        alarms=v['TP']+v['FP']
        d=v['distinct_first']
        need(d==first.setdefault(f,d) and 1<=d<=290,'first-position count')
        need(v['first_ties']<=min(v['first_alarm'],v['threshold_ties'])<=max(v['first_alarm'],v['threshold_ties'])
             <=alarms,'alarm bound')
        if m=='drop_first':need(v['first_alarm']==0,'disabled first')
        if m=='strict':need(v['threshold_ties']==0 and v['added']==0 and v['earlier']==0,'strictness')
        if d==1 and m!='drop_first':
            need(v['first_alarm'] in (0,total) and v['first_ties'] in (0,total),'constant score decision')
        local[label]=v
    for label,v in local.items():
        m,arm,s,role,a=label
        z=local[('main',arm,s,role,a)]
        before=z['TP']+z['FP']
        after=v['TP']+v['FP']
        both=before-v['lost']
        need(both==after-v['added'] and v['earlier']+v['later']<=both and
             v['added']+before<=sum(z[k] for k in ('TP','FN','TN','FP')),'paired transitions')
        if m=='main':need(v['earlier']+v['later']+v['added']+v['lost']==0,'self comparison')
    return q,first


def contrasts(q,rules,fixture=False):
    tests=[]
    variants=[f'{r}-{c}' for r in rules for c in CLOCKS]
    for c in variants:
        tests.append((c,{c:1}))
        if not fixture:
            for b in ORDER:
                tests.append((c+' minus '+b,{c:1,b:-1}))
    for r in rules:tests.append((r+' clock',{r+'-past':1,r+'-current':-1}))
    if len(rules)==2:
        for c in CLOCKS:tests.append((c+' sampler',{'replace-'+c:1,'cycle-'+c:-1}))
        tests.append(('clock by sampler',{'replace-past':1,'replace-current':-1,'cycle-past':-1,'cycle-current':1}))
    output=[]
    for m,role,k,(label,coef) in itertools.product(MODES,ROLES,METRICS,tests):
        def cell(s,a):
            # SAFE and the original training remain fixed under refit alarm diagnostics.
            # Calculate the same exact sum of the binary64 inputs on Python 3.11 and 3.12.
            # Keep the shipped 3.12 contrast table byte-identical across readers.
            return float(sum(F(w*q['main' if name in ORDER else m,name,s,role,a][k]) for name,w in coef.items()))
        raw=[cell(s,a) for s in range(3) for a in ALPHAS]
        part=[statistics.mean(raw[j:j+3]) for j in (0,3,6)]
        output.append(dict(setting=m,role=role,metric=k,contrast=label,p0=part[0],p1=part[1],p2=part[2],
                           mean=statistics.mean(part),sample_sd=statistics.stdev(part),
                           positive_panels=sum(x>0 for x in raw),negative_panels=sum(x<0 for x in raw)))
    return rows_csv(output)


def audit(path,root,fixture=False):
    need(sha((HERE.parent/'REFIT.md').read_bytes())==PROTOCOL,'protocol commitment')
    info=json.loads((path/'run.json').read_bytes())
    updates=parse(gzip.decompress((path/'updates.csv.gz').read_bytes()))
    rules=history(info,updates,fixture)
    q,first=measures(root,parse((path/'panels.csv').read_bytes()),rules,fixture)
    return contrasts(q,rules,fixture),dict(first_positions=first,updates=len(updates),fits=len(first))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=HERE.parents[1])
    ap.add_argument('--evidence',type=Path,default=HERE/'results')
    ap.add_argument('--synthetic',action='store_true')
    ap.add_argument('--write',action='store_true')
    opt=ap.parse_args()
    blob,summary=audit(opt.evidence,opt.root,opt.synthetic)
    out=opt.evidence/'contrasts.csv'
    if opt.write and not out.exists():out.write_bytes(blob)
    need(out.read_bytes()==blob,'contrast table')
    print(summary,len(blob.splitlines())-1,'contrasts and absolutes verified.')
