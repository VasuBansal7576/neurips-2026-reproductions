"""Storage semantics on the 192 incomplete blocks. Compact private match log only."""
import argparse,collections,json,os,hashlib
from pathlib import Path
from timers import HERE,need,read_source,digest
RULES=('valid_mean','last_pad','zero_pad','last_four','tile','last_only')
def operations(x,k):
    import numpy as np
    need(x.shape==(4,4096) and k in (1,2,3),'shape')
    a=x[-k:].astype('f4')
    choices=[a,np.concatenate((a,np.repeat(a[-1:],4-k,axis=0))),np.pad(a,[(0,4-k),(0,0)]),
             x.astype('f4'),a[np.arange(4)%k],a[-1:]]
    return [b.mean(0).astype('<f2') for b in choices]
def acquire(folder):
    from panels import base,window,vector
    import numpy as np
    folder.mkdir(exist_ok=True,mode=0o700)
    probes=[]
    raw,ix,keys,offset,success=base(probes)
    start,shape=vector(raw,ix['hns.npy'])
    arc,head,items,idx,ref=window('hns',7,probes)
    basepos,dim=vector(arc,items['z.npy'],head)
    end=idx['offsets']
    need(ref==json.loads((HERE/'index/check-7.json').read_bytes())['structure'],'pooled layout')
    need(shape==(199409,4096) and dim==(49953,4096),'channel shape')
    need(np.array_equal(keys,np.column_stack((idx['task_id'],idx['episode_idx']))) and
         np.array_equal(success,~idx['label'].astype(bool)) and np.array_equal(np.diff(end),(np.diff(offset)+3)//4),'IDs or offsets')
    calls=folder/'ranges.json'
    if calls.exists():need(json.loads(calls.read_bytes())==probes,'header changed')
    else:calls.write_text(json.dumps(probes,sort_keys=True))
    j=0
    for i,n in enumerate(np.diff(offset)):
        r=int(n)%4
        if not r:continue
        need(success[i],'a failure has a partial tail')
        f=folder/f'case-{i}.json'
        j+=1
        if f.is_file():continue
        raw_data=raw.read(start+(int(offset[i+1])-4)*8192,32768)
        archived=arc.read(basepos+(int(end[i+1])-1)*8192,8192)
        x=np.frombuffer(raw_data,'<f2').reshape(4,-1)
        y=np.frombuffer(archived,'<f2')
        need(np.isfinite(x).all() and np.isfinite(y).all(),'bad numerical data')
        rules={}
        for label,value in zip(RULES,operations(x,r),strict=True):
            rules[label]=dict(byte_equal=value.tobytes()==archived,value_equal=bool(np.array_equal(value,y)),
                error=float(np.abs(value.astype('f4')-y.astype('f4')).max()))
        entry=dict(id=i,k=r,rules=rules,ranges=probes[-2:])
        with f.open('x') as fp:json.dump(entry,fp,sort_keys=True)
        if j%32==0:print('Measured',j,'/ 192',flush=True)
def summary(folder):
    data=[]
    for i,q in enumerate(read_source(7)):
        if q.T%4==0:continue
        v=json.loads((folder/f'case-{i}.json').read_text())
        need(v['id']==i and v['k']==q.T%4 and not q.failure,'location')
        need([x[2] for x in v['ranges']]==[32768,8192] and set(v['rules'])==set(RULES),'incomplete probes')
        data.append(v)
    need(len(data)==192,'short endings')
    groups={}
    for k in (1,2,3,'all'):
        items=[x for x in data if k=='all' or k==x['k']]
        counts={}
        for rule in RULES:
            results=[x['rules'][rule] for x in items]
            counts[rule]=dict(matches=sum(v['byte_equal'] for v in results),numeric_matches=sum(v['value_equal'] for v in results),
                max_abs=max(v['error'] for v in results))
        groups[str(k)]=dict(count=len(items),rules=counts)
    valid=groups['all']['rules']['valid_mean']
    need(valid['numeric_matches']==77 and valid['max_abs']==.8125,'different from independent reduction')
    return dict(totals=groups,range_bytes=len(data)*40960+sum(t[2] for t in json.loads((folder/'ranges.json').read_text())),
              commitment=digest(json.dumps(data,sort_keys=True,separators=(',',':')).encode()))
if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--download',action='store_true')
    p.add_argument('--write',action='store_true');p.add_argument('--local',type=Path,default=HERE/'local-tail')
    a=p.parse_args()
    if a.download:acquire(a.local)
    elif not a.local.exists():print('Optional --download makes bounded range reads. No request sent.');raise SystemExit
    checked=summary(a.local)
    path=HERE/'results/ending_checks.json'
    if a.write:
        with path.open('x') as fp:json.dump(checked,fp,indent=2,sort_keys=True);fp.write('\n')
    need(checked==json.loads(path.read_bytes()),'check changed')
    print(checked['totals']['all'])
