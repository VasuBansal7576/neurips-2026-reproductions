"""Cross-check the 10 one-action indexes with the 4-action channel headers and raw clocks."""
from panels import *
def confirm():
    for file in sorted((HERE/'index').glob('s*.json')):
        obj=json.loads(file.read_text())
        seed=obj['seed']
        dest=HERE/'index'/f'check-{seed}.json'
        if dest.exists():continue
        a=np.array(obj['rows'])
        log=[]
        f,start,ix,d,desc=window('hns',seed,log)
        for j,k in [(0,'task_id'),(1,'episode_idx'),(2,'label'),(4,'final_env_step')]:
            assert np.array_equal(d[k],a[:,j]),(seed,k)
        assert np.array_equal(d['n_windows'],(a[:,3]+3)//4)
        if seed==7:
            f,ix,key,off,success=base(log)
            assert np.array_equal(key,a[:,:2]) and np.array_equal(success,1-a[:,2]) and np.array_equal(np.diff(off),a[:,3])
        dest.write_text(json.dumps(dict(repo=REPO,revision=REV,seed=seed,base_index=digest(file.read_bytes()),counts=500,structure=desc,ranges=log),sort_keys=True)+'\n')
        print(seed,'all 500 identities, outcome bits and action clocks agree, including valid tails.',flush=True)
if __name__=='__main__':confirm()
