"""Recover action clocks only from feature indexes. Do not access third-party trained models or scores."""
from map_files import *
from probe import SEC
import csv
def window(kind,seed,log):
    section=folder(kind,seed)
    meta=entry(section,'windows.tar')
    f=File(meta,log)
    start,length,name=next(t for t in offset(f.read(0,8192)) if t[-1].endswith('.npz'))
    # The last 13 KB include only the final edge of the feature array and numeric metadata.
    ix,tail=layout(f,start,length,n=13500)
    data={}
    for k in ['offsets','task_id','episode_idx','label','n_windows','final_env_step']:
        item=ix[k+'.npy']
        assert item.header_offset>=length-len(tail)
        data[k]=npy(tail[item.header_offset-length:],item,True)
    n=data['n_windows']; off=data['offsets']
    assert all(x.shape==(500,) for k,x in data.items() if k!='offsets')
    assert off.shape==(501,) and off[0]==0 and (n>0).all() and np.array_equal(np.diff(off),n)
    assert set(data['label'].tolist())=={0,1}
    assert set(zip(*[data[k].tolist() for k in ('task_id','episode_idx')]))=={(t,e) for t in range(10) for e in range(50)}
    step=data['final_env_step']
    action=step-9-data['label'].astype(int)
    assert np.all(action>0) and np.all(action<=520)
    assert np.array_equal(n,((action+3)//4) if kind=='hns' else action)
    item=ix['z.npy']
    assert item.file_size==128+int(off[-1])*8192 and item.compress_type==0
    desc=dict(path=f.path,start=start,length=length,member=name,arrays={k:dict(crc=f'{i.CRC:08x}',size=i.file_size,offset=i.header_offset) for k,i in ix.items()})
    return f,start,ix,data,desc
def base(log):
    p=File(entry('dtw-features-1step','s7.npz'),log)
    ix,tail=layout(p,n=8192)
    keys=small(p,ix['key.npy'],tail=tail)
    off=small(p,ix['offsets.npy'],tail=tail)
    labels=small(p,ix['success.npy'],tail=tail)
    assert np.array_equal(keys,np.array([(a,b) for a in range(10) for b in range(50)]))
    return p,ix,keys,off,labels
def maps():
    log=[];results=[];meta={}
    p,ip,keys,off,y=base(log)
    for kind in ('last','mean','hns'):
        f,start,ix,d,desc=window(kind,7,log)
        assert np.array_equal(np.stack([d['task_id'],d['episode_idx']],axis=1),keys)
        assert np.array_equal(d['label'],~y)
        assert np.array_equal(d['final_env_step']-9-(~y),np.diff(off))
        meta[kind]=desc
        pos,shape=vector(f,ix['z.npy'],start)
        print(kind,shape,desc['arrays']['z.npy'],flush=True)
        if kind=='hns':continue
        assert np.array_equal(d['offsets'],off)
        for ep in range(2):
            raw=File(entry(SEC,'episode_%04d.npz'%ep),log)
            di,_=layout(raw)
            basepos,s=vector(raw,di['safe_hidden.npy'])
            for t in (0,s[0]//2,s[0]-1):
                a=raw.read(basepos+t*8192*3,8192*3)
                v=f.read(pos+8192*(int(off[ep])+t),8192)
                matched=[j for j in range(3) if a[j*8192:j*8192+8192]==v]
                print(kind,ep,t,matched,flush=True)
                results.append(dict(series=kind,episode=ep,step=t,match=matched))
    (HERE/'mapping.json').write_text(json.dumps(dict(repo=REPO,revision=REV,results=results,structure=meta,ranges=log),indent=2)+'\n')
def cohorts():
    path=HERE/'index'
    path.mkdir(exist_ok=True)
    for seed in (7,101,202,303,404,505,606,707,808,909):
        dst=path/f's{seed}.json'
        if dst.exists():continue
        log=[]
        for k in ('mean','last'):
            try:f,start,ix,d,desc=window(k,seed,log)
            except (ValueError,KeyError,RuntimeError,StopIteration,AssertionError,urllib.error.HTTPError) as exc:
                print(seed,k,'blocked',type(exc).__name__,getattr(exc,'code',None));continue
            rows=list(zip(*(d[k].tolist() for k in ('task_id','episode_idx','label','n_windows','final_env_step'))))
            print(seed,k,len(rows),'valid',flush=True)
            dst.write_text(json.dumps(dict(repo=REPO,revision=REV,seed=seed,kind=k,fields=['task','episode','failure','actions','final_env_step'],rows=rows,structure=desc,ranges=log))+'\n')
            break
if __name__=='__main__':
    if sys.argv[1]=='map':maps()
    if sys.argv[1]=='index':cohorts()
