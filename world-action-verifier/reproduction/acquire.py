"""Read only allowlisted Git objects from the public repository. Never copy them into the public bundle."""
from pathlib import Path
import subprocess,hashlib,json,sys
HERE=Path(__file__).resolve().parent
URL='https://github.com/world-action-verifier/wav_minigrid.git'
RELEASE='3c8c16ba14a4afbbdfb44fb8f9908b12973e9fa3'
ARCHIVE='3452f18f9bd75d424f64c183135da573ac05f48c'
AFS='59ecb2e884971a11e884014cbe05fa6bea97d58b'
files=json.loads((HERE/'inputs.json').read_text())
def fetch(root):
    root.mkdir(exist_ok=True,parents=True)
    repo=root/'history.git'
    if not repo.exists():
        subprocess.run(['git','-c','credential.helper=','clone','--bare',URL,str(repo)],check=True)
    def get(*args):return subprocess.check_output(['git','--git-dir='+str(repo),*args])
    for rel,digest in files.items():
        if rel.startswith('source/'):spec=RELEASE+':'+rel[7:]
        elif rel.startswith('afs/'):spec=AFS+':checkpoints/afs_test_checkpoints/'+rel[4:]
        else:spec=ARCHIVE+':'+next(k[7:] for k in files if k.endswith('for_active_learning.npz'))
        data=get('cat-file','blob',spec)
        if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Source digest mismatch '+rel)
        target=root/rel
        target.parent.mkdir(exist_ok=True,parents=True)
        target.write_bytes(data)
    print('Verified',len(files),'input hashes')
    for item in get('rev-list','--objects',RELEASE).decode().splitlines():
        if item.endswith(('data_pool.npz','test_set_for_active_learning.npz')):print(item)
    print('Reachable revisions',get('rev-list','--count',RELEASE).decode().strip())
def verify(root):
    for rel,digest in files.items():
        if hashlib.sha256((root/rel).read_bytes()).hexdigest()!=digest:raise ValueError('Source digest mismatch '+rel)
if __name__=='__main__':fetch(Path(sys.argv[1]))
