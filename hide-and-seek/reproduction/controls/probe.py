from source import *
SEC='raw-pro/feature-test/detector-features/libero-10/task_000'
def run():
    log=[];findings=[]
    packed=File(entry('dtw-features-1step','s7.npz'),log)
    pi,tail=layout(packed,n=8192)
    off=small(packed,pi['offsets.npy'],tail=tail)
    key=small(packed,pi['key.npy'],tail=tail)
    src={ch:vector(packed,pi[ch+'.npy']) for ch in ['hns','safe']}
    for ep in range(2):
        file=File(entry(SEC,'episode_%04d.npz'%ep),log)
        di,t=layout(file)
        ix,=np.flatnonzero((key==[0,ep]).all(axis=1))
        steps=int(off[ix+1]-off[ix])
        fields={s:small(file,di[s+'.npy'],tail=t).item() for s in ('env_seed','task_id','episode_idx','success','num_steps_wait','max_steps')}
        print('episode',ep,steps,fields,flush=True)
        assert fields['env_seed']==7 and fields['task_id']==0 and fields['episode_idx']==ep
        for ch in ['safe','hns']:
            pos,shape=vector(file,di[ch+'_hidden.npy'])
            assert shape==((steps,3,4096) if ch=='safe' else (steps,4096))
            width=3 if ch=='safe' else 1
            for i in (0,steps//2,steps-1):
                raw=np.frombuffer(file.read(pos+8192*width*i,8192*width),dtype='<f2').reshape(width,-1)
                merged=np.frombuffer(packed.read(src[ch][0]+8192*(i+int(off[ix])),8192),dtype='<f2')
                assert np.isfinite(raw).all() and np.isfinite(merged).all()
                hits=[j for j,vec in enumerate(raw) if vec.tobytes()==merged.tobytes()]
                mean=np.array_equal(raw.astype('f4').mean(axis=0).astype('<f2'),merged)
                print(ep,ch,i,hits,'equal to mean',mean,flush=True)
                findings.append(dict(episode=ep,steps=steps,channel=ch,row=i,exact=hits,mean=mean,fields=fields))
    (HERE/'probe.json').write_text(json.dumps(dict(repo=REPO,revision=REV,results=findings,ranges=log),indent=2)+'\n')
if __name__=='__main__':run()
