"""Instrument the locked author worker. Run from reproduce.py after source verification."""
import os,sys,hashlib,time,json,random,copy,inspect
from pathlib import Path
import numpy as np,torch
from physics import advance
from torch.utils.data import DataLoader,default_collate
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
source=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2])
out.mkdir(exist_ok=True,parents=True)
sys.path[:0]=[str(source/'src'),str(source/'exps')]
import wm_active_learning as w
import wav_minigrid.al_utils as al
assert str(w.DEVICE)=='cpu'
al.tqdm=lambda it,**kw: it
import wav_minigrid.utils as u
u.tqdm=al.tqdm
methods=['WAV','Fixed','Inferred','Random','Uncertainty','Progress','Hard-Oracle','RLIR']
# Preserve the worker's RandomSampler and torch generator consumption, collate once.
class Packed:
    def __init__(self,d):
        self.n=len(d)
        self.data=default_collate([d[i] for i in range(self.n)])
    def __len__(self):return self.n
    def __getitems__(self,idx):return {k:v[idx] for k,v in self.data.items()}
def packed(d,**kw):
    return DataLoader(Packed(d),collate_fn=lambda x:x,**kw) if kw.get('shuffle') else DataLoader(d,**kw)
w.DataLoader=packed
# Capture proposed actions/scores before the release discards them. Single audited insertion.
src=inspect.getsource(al.select_and_collect_consistency_data)
point='    new_collected_data = []'
assert src.count(point)==1
exec(src.replace(point,'    capture(ranked,action_cache)\n'+point),al.__dict__)
pool=w.MiniGridDynamicsDataset(w.DATA_PATH)
def label(i,a):
    g,h=advance(pool.states[i].numpy(),pool.carried[i].numpy(),a)
    return g,h
def fingerprint(g,h):
    return hashlib.sha256(np.r_[g.ravel(),h].astype('<i2').tobytes()).hexdigest()
def record(ids,proposed=None,scores=None):
    assert len(ids)==len(set(ids))==100 and not seen.intersection(ids)
    seen.update(ids)
    data=[]
    trace=[]
    for idx in ids:
        i=int(idx)
        rec=int(pool.actions[i])
        p=proposed[i] if proposed else None
        a=p if arm in ('Fixed','Inferred') else rec
        g,h=label(i,a)
        y=fingerprint(g,h)
        recorded=fingerprint(pool.next_states[i].numpy(),pool.next_carried[i].numpy())
        assert fingerprint(*label(i,rec))==recorded
        trace.append(dict(index=i,recorded=rec,proposal=p,executed=a,score=scores[i] if scores else None,
                          outcome=y,alt_changed=(fingerprint(*label(i,p))!=recorded if p is not None else None)))
        data.append(dict(state=pool.states[i].numpy(),carried=pool.carried[i].numpy(),action=a,next_state=g,next_carried=h))
    rounds.append(trace)
    return data
def query(*args,**kw):
    result=al.query_strategy(*args,**kw)
    record(result[0])
    return result
w.query_strategy=query
def wav(**kw):
    found={}
    def capture(ranked,actions):
        found.update(proposed=actions,scores={i:v for v,i in ranked})
    al.capture=capture
    ids,data=al.select_and_collect_consistency_data(**kw)
    if arm=='Fixed':
        ref=json.loads((out/f'WAV-{seed}.json').read_text())['rounds'][len(rounds)]
        ids=[l['index'] for l in ref]
        found=dict(proposed={l['index']:l['proposal'] for l in ref},scores={l['index']:l['score'] for l in ref})
    real=record(ids,**found)
    return ids,data if arm=='WAV' else real
w.select_and_collect_consistency_data=wav
def checkpoint(model,method,r,n):
    assert n==r*100
    torch.save(model.state_dict(),out/f'{name}-{r}.pt')
    stream=hashlib.sha256(torch.random.get_rng_state().numpy().tobytes()).hexdigest()
    streams.append(stream)
    print('time',round(time.monotonic()-start,3),'s',name,r,flush=True)
    (out/f'{name}.json').write_text(json.dumps(dict(arm=arm,seed=seed,rounds=rounds,streams=streams),separators=(',',':')))
def run(s,m):
    global name,seed,arm,seen,rounds,start,streams
    arm,seed=m,s
    name=f'{arm}-{seed}'
    if (out/f'{name}.done').exists():return
    start=time.monotonic()
    seen,rounds,streams=set(),[],[]
    w.SEED=seed
    w.STRATEGIES=['WAV' if arm in methods[:3] else arm]
    w.SAVE_DIR=str(out/name)
    w.run_active_learning(on_round_end=checkpoint)
    (out/f'{name}.done').write_text(str(time.monotonic()-start))
if __name__=='__main__':
    if '--smoke' in sys.argv:
        w.NUM_ROUNDS=1
        w.EPOCHS_FIRST_ROUND=w.INVERSE_MODEL_EPOCHS_PER_ROUND=1
        for m in methods: run(52,m)
    else:
        for s in range(52,57):
            for m in methods:run(s,m)
