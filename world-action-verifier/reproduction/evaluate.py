"""Independent log-sum-exp score on author checkpoints and local retrainings."""
import sys,csv,json,hashlib,math
from pathlib import Path
import numpy as np
import torch
from source_audit import read,keys
from physics import advance
torch.set_num_threads(1)
if __name__=="__main__":torch.set_num_interop_threads(1)
def terms(pred,y,hand):
    # double precision, explicit correct-class gather, separate grid and hand channels
    cells=0.
    for j,channel in enumerate(('obj','col','state')):
        logits=pred['logits_'+channel].double()
        truth=torch.as_tensor(y[...,j],dtype=torch.long).unsqueeze(1)
        cells=cells+logits.logsumexp(1)-logits.gather(1,truth).squeeze(1)
    carry=torch.cat([pred['carried_col'],pred['carried_obj']],1).double()
    return torch.stack((cells.mean((1,2)),10*(carry-torch.as_tensor(hand)).square().sum(1)),1).numpy()
def test_terms():
    p={'logits_'+k:torch.zeros((2,n,6,6)) for k,n in [('obj',20),('col',10),('state',10)]}
    p.update(carried_obj=torch.zeros(2,1),carried_col=torch.tensor([[0.],[1.]]))
    t=terms(p,np.zeros((2,6,6,3)),np.array([[0,0],[3,1]]))
    assert np.allclose(t,[[math.log(2000),0],[math.log(2000),50]])
    assert not np.allclose(t[:,1],[0,25])
    p['logits_obj'][0,0,1,1]=3
    assert terms(p,np.zeros((2,6,6,3)),np.zeros((2,2)))[0,0]<t[0,0]
@torch.no_grad()
def predict(model,d):
    g,h,a,y,carry=d
    res=[]
    for i in range(0,len(a),64):
        ix=slice(i,i+64)
        batch=dict(frame=torch.Tensor(g[ix]),carried_obj=torch.Tensor(h[ix,1:]),carried_col=torch.Tensor(h[ix,:1]))
        pred=model(batch,mode='predict_with_action',gt_actions=torch.as_tensor(a[ix],dtype=torch.long))
        res.append(terms(pred,y[ix],carry[ix]))
    return np.concatenate(res)
def mask(values,universe):
    return np.array([k in universe for k in values])
def sid(d):
    return {j:set(keys(d,j)) for j in [2,5]}
def index(d,b,p,video):
    states,trans=keys(d,2),keys(d,5)
    return dict(states=states,trans=trans,no_base=~mask(trans,b[5]),no_shared=~mask(states,p[2]|b[2]),
                no_video=~mask(states,p[2]|b[2]|video),actions=d[2])
def metrics(info,raw,exposure):
    a=info['actions']
    loss=raw.sum(1)
    by=[loss[a==j].mean() for j in range(7)]
    held=info['no_shared']
    keep=info['no_video']
    return dict(n=len(loss),loss=loss.mean(),grid=raw[:,0].mean(),carry=raw[:,1].mean(),
                no_base=loss[info['no_base']].mean(),n_no_base=int(info['no_base'].sum()),
                no_shared=loss[held].mean(),n_no_shared=int(held.sum()),
                no_video=loss[keep].mean() if keep.any() else None,n_no_video=int(keep.sum()),
                macro=np.mean(by),action_means=by,
                action_carry=[raw[a==j,1].mean() for j in range(7)],
                action_grid=[raw[a==j,0].mean() for j in range(7)],
                seen_acquired=int(mask(info['trans'],exposure).sum()) if exposure is not None else None)
def exposure_for_round(pool,items):
    result=[]
    for item in items:
        i=item['index']
        a=item['executed']
        g,h=pool[0][i],pool[1][i]
        y,c=advance(g,h,a)
        assert hashlib.sha256(np.r_[y.ravel(),c].astype('<i2').tobytes()).hexdigest()==item['outcome']
        assert pool[2][i]==item['recorded']
        item['noop']=bool(np.array_equal(y,g) and np.array_equal(c,h))
        item['hand_changed']=bool(not np.array_equal(c,h))
        if item['proposal'] is not None:
            fy,fc=advance(g,h,item['proposal'])
            item['proposal_noop']=bool(np.array_equal(fy,g) and np.array_equal(fc,h))
        result.append(hashlib.sha256(np.r_[g.ravel(),h,a,y.ravel(),c].astype('<i2').tobytes()).digest())
    return result
def evaluate(root,save,only_author=False):
    test_terms()
    src=root/'source'
    sys.path.insert(0,str(src/'src'))
    from wav_minigrid.models import WorldModel
    data=src/'data'
    base=read(data/'random_selected_data.npz')
    pool=read(next(data.glob('*data_pool.npz')))
    with np.load(next(data.glob('*video_pretraing.npz'))) as f:
        video=set(keys([f['states'],f['carried']],2))
    ds=dict(archive=read(root/'historical.npz'),release=read(next(data.glob('*active_learning.npz'))))
    ix={k:index(d,sid(base),sid(pool),video) for k,d in ds.items()}
    outputs=save/'results'
    outputs.mkdir(parents=True,exist_ok=True)
    model=WorldModel((6,6,3),7).eval()
    out=[]
    for f in sorted((root/'afs').glob('*.pth')):
        checkpoint=torch.load(f,map_location='cpu',weights_only=True)
        model.load_state_dict(checkpoint['model_state_dict'],strict=True)
        row=dict(arm=checkpoint['strategy'],seed=checkpoint['seed'],reported=checkpoint['final_metrics'])
        for k,d in ds.items():row[k]=metrics(ix[k],predict(model,d),None)
        print(row['arm'],row['reported'],row['archive']['loss'],row['release']['loss'],flush=True)
        out.append(row)
    assert len(out)==5
    (outputs/'author.json').write_text(json.dumps(out,indent=2))
    if only_author:return
    runs=root/'run'
    per_row=outputs/'loss'
    per_row.mkdir(exist_ok=True)
    summaries=[]
    import shutil
    for done in sorted(runs.glob('*.done')):
        name=done.stem
        trace=json.loads((runs/f'{name}.json').read_text())
        exposure=set()
        with (runs/name/'active_learning_results.csv').open() as handle:
            records=list(csv.DictReader(handle))
        assert len(records)==6
        dest=outputs/'traces'
        dest.mkdir(exist_ok=True)

        for r,record in enumerate(records):
            assert int(record['Round'])==r and int(record['Labeled_Size'])==100*r
            if r:exposure.update(exposure_for_round(pool,trace['rounds'][r-1]))
            path=runs/f'{name}-{r}.pt'
            model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True),strict=True)
            row=dict(arm=trace['arm'],seed=trace['seed'],round=r,release_worker=float(record['Test_MSE']),
                     distinct_acquired=len(exposure),seconds_total=float(done.read_text()),checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            raw={k:predict(model,d) for k,d in ds.items()}
            for k in ds:row[k]=metrics(ix[k],raw[k],exposure)
            assert abs(row['release_worker']-row['release']['loss'])<1e-5
            np.savez_compressed(per_row/f'{name}-{r}.npz',**{k:v.astype('f') for k,v in raw.items()})
            print(name,r,row['archive']['loss'],row['release']['loss'],flush=True)
            summaries.append(row)
        (dest/f'{name}.json').write_text(json.dumps(trace,separators=(',',':')))
    (outputs/'scores.json').write_text(json.dumps(summaries,indent=1,allow_nan=False))
if __name__=='__main__':evaluate(Path(sys.argv[1]),Path(sys.argv[2]),'--author' in sys.argv)
