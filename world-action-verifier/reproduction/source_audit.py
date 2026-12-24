"""Audit archived files without copying their contents into the report."""
from pathlib import Path
import numpy as np
import json,sys,hashlib
from collections import Counter
from physics import advance
def read(file):
    with np.load(file,allow_pickle=False) as f:
        return [f[k].reshape((-1,*shape)).astype(np.int16) for k,shape in zip(
           ['states','carried','actions','next_states','next_carried'],[(6,6,3),(2,),(),(6,6,3),(2,)])]
def keys(d,n):
    t=np.column_stack([a.reshape(len(a),-1) for a in d[:n]]).astype('<i2')
    return [hashlib.sha256(row.tobytes()).digest() for row in t]
def audit(root,target):
    sys.path.insert(0,str(root/'source/src'))
    from wav_minigrid.evaluate_generation import MiniGridPhysicsOracle
    oracle=MiniGridPhysicsOracle()
    src=root/'source/data'
    data={k:read(next(src.glob(p))) for k,p in [('release','*active_learning.npz'),('pool','*data_pool.npz'),('base','random_selected_data.npz')]}
    data['archive']=read(root/'historical.npz')
    out={}
    for k,d in data.items():
        g,h,a,ng,nh=d
        fail=Counter()
        changed=Counter()
        disagreement=Counter()
        for i,x in enumerate(a):
            x=int(x)
            nextg,nexth=advance(g[i],h[i],x)
            if not np.array_equal(nextg,ng[i]) or not np.array_equal(nexth,nh[i]):fail[x]+=1
            if not np.array_equal(g[i],ng[i]) or not np.array_equal(h[i],nh[i]):changed[x]+=1
            if k=='pool':
                for b in range(7):
                    y,c,o=oracle.step(g[i],*h[i],b)
                    mine,hand=advance(g[i],h[i],b)
                    if not np.array_equal(y,mine) or list(hand)!=[c,o]:disagreement[b]+=1
        info=out[k]=dict(n=len(a),actions=np.bincount(a).tolist(),deposit_errors=dict(fail),
                         changed=dict(changed),vs_author_on_all_actions=dict(disagreement) if k=='pool' else None)
        for n,label in [(2,'state'),(3,'state_action'),(5,'transition')]:
            ids=keys(d,n)
            info[label+'_unique']=len(set(ids))
            for base in ['base','pool','release']:
                universe=set(keys(data[base],n))
                info[label+'_in_'+base]=sum(i in universe for i in ids)
        print(k,info,flush=True)
    json.dump(out,open(target,'w'),indent=2)
    assert not out['pool']['deposit_errors'] and not out['pool']['vs_author_on_all_actions']
if __name__=='__main__':audit(Path(sys.argv[1]),sys.argv[2])
