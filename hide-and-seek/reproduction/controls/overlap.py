"""Post-metadata audit for exact matches across complete pooled numeric streams."""
from itertools import combinations
from collections import Counter
import argparse,hashlib,json,os
from pathlib import Path
from timers import HERE,SEEDS,read_source,need,digest
def episode(t):
    return min(range(50),key=lambda i:digest(f'hns-w4-coincidence/v1/{t}/{i}'.encode()))
def compare_lengths(source):
    groups=[SEEDS[:5],SEEDS[5:]]
    def same(seq):
        return [v[0] for v in zip(*(source[i] for i in seq),strict=True) if len(set(v))==1]
    table=[]
    for a,b in combinations(SEEDS,2):
        equal=same([a,b])
        table.append(dict(left=a,right=b,group='within' if any(a in q and b in q for q in groups) else 'across',
                       successes_matching=sum(not x.failure for x in equal),records_matching=len(equal)))
    return dict(pairs=table,blocks=[dict(seeds=list(block),successes_matching=sum(not x.failure for x in same(block)),
                all_50_agree=[i for i in range(10) if sum(x.task==i for x in same(block))==50]) for block in groups])
def acquire(dest):
    from panels import window,vector,np
    attempts=[];all_rows=[]
    for seed in [7,101,505,606]:
        out=dest/f'{seed}.json'
        if out.exists():continue
        store=[];ranges=[]
        file,start,ix,d,desc=window('hns',seed,ranges)
        check=json.loads((HERE/'index'/f'check-{seed}.json').read_bytes())
        need(desc==check['structure'] and ranges==check['ranges'][:2],'pinned source differs')
        pos,shape=vector(file,ix['z.npy'],start)
        need(shape==(int(d['offsets'][-1]),4096),'width')
        src={(q.task,q.episode):q for q in read_source(seed)}
        for j,(t,e) in enumerate(zip(d['task_id'],d['episode_idx'],strict=True)):
            q=src[int(t),int(e)]
            need((q.T+3)//4==int(d['n_windows'][j]) and q.failure==int(d['label'][j]),'episode clock')
        for t in range(10):
            e=episode(t)
            id_,=np.flatnonzero((d['episode_idx']==e)&(d['task_id']==t))
            left,right=map(int,d['offsets'][id_:id_+2])
            need(0<=left<right<=shape[0] and right-left<=130,'position')
            hasher=hashlib.sha256()
            for i in range(left,right,128):
                length=min(128,right-i)*8192
                content=file.read(pos+i*8192,length)
                need(len(content)==length and any(content),'empty feature')
                hasher.update(content)
            store.append(dict(task=t,episode=e,windows=right-left,sha256=hasher.hexdigest()))
        with out.open('x') as f:json.dump(dict(seed=seed,rows=store,ranges=ranges),f,sort_keys=True)
        print('Checked 10 complete streams in panel',seed,flush=True)
def combined(records,source):
    index={};read=0;n=0
    for seed in (7,101,505,606):
        data=json.loads((records/f'{seed}.json').read_bytes())
        need(data['seed']==seed and len(data['rows'])==10,'row count')
        for r in data['rows']:
            t,e=r['task'],r['episode']
            need(e==episode(t) and 0<=t<10 and (seed,t) not in index,'sample changed')
            q=source[seed][t*50+e]
            need(q.key==(t,e) and r['windows']==(q.T+3)//4 and len(bytes.fromhex(r['sha256']))==32,'key or clock')
            index[seed,t]=r['sha256']
        read+=sum(r[2] for r in data['ranges']);n+=len(data['ranges'])
    need(len(index)==40 and read<44000000,'audit size')
    pairs=[]
    for a,b in combinations([7,101,505,606],2):
        matches=[t for t in range(10) if index[a,t]==index[b,t]]
        pairs.append(dict(first=a,second=b,matched_tasks=matches,matched_count=len(matches)))
    controls=[index[a,t]==index[b,u] for (a,t),(b,u) in combinations(sorted(index),2) if t!=u]
    return dict(metadata=compare_lengths(source),feature_comparison=pairs,negative_pairs=len(controls),
                negative_matches=sum(controls),range_count=n,bytes_read=read,stream_count=len(index),
                commitment=digest(json.dumps(sorted(index.items()),separators=(',',':')).encode()))
if __name__=='__main__':
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--download-sample',action='store_true');cli.add_argument('--write',action='store_true')
    cli.add_argument('--private',type=Path,default=HERE/'local-sample')
    a=cli.parse_args()
    src={s:read_source(s) for s in SEEDS}
    if a.download_sample:
        a.private.mkdir(exist_ok=True,parents=True)
        acquire(a.private)
    if not a.private.exists():
        print('No vector access. Metadata only.',compare_lengths(src)['blocks']);raise SystemExit
    res=combined(a.private,src)
    dest=HERE/'results/overlap.json'
    if a.write:
        with dest.open('x') as f:json.dump(res,f,sort_keys=True,indent=2);f.write('\n')
    need(res==json.loads(dest.read_text()),'overlap results differ')
    print(res['bytes_read'],res['negative_matches'],res['feature_comparison'])
