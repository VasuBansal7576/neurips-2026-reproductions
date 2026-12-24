"""Regenerate the private 5,000-record index with bounded public HTTP range reads."""
import argparse,os,sys,tempfile,subprocess,shutil
from source_proof import ROOT,sha,json,check,channel,need
def main(folder,extra):
    if not __debug__:raise RuntimeError('run without -O')
    expected=json.loads((ROOT/'source-proof.json').read_text())
    need(sha((ROOT/'source-files.json').read_bytes())==expected['catalogue_sha256'],'changed source catalogue')
    target=folder/'index'
    need(not target.exists(),'use a fresh folder, index already exists')
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.clock-',dir=folder) as path:
        tmp=type(ROOT)(path)
        for name in ('source.py','probe.py','source-files.json','panels.py','map_files.py','corroborate.py'):
            shutil.copyfile(ROOT/name,tmp/name)
        def run(*cmd):
            p=subprocess.run([sys.executable,'-B',*cmd],cwd=tmp,timeout=540,
                 stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            if p.returncode:
                print('Private pull failed.',cmd[0],'The pin, network, access or dependencies need review.',file=sys.stderr)
                raise RuntimeError('required source check unavailable')
        run('panels.py','index')
        run('corroborate.py')
        need(check(tmp)==expected['timing'],'timing proof')
        if extra:
            run('probe.py')
            run('panels.py','map')
            need(channel(tmp)==expected['alignment'],'feature probes')
        need(not target.exists(),'index appeared')
        (tmp/'index').rename(target)
        print('Verified 10 paired metadata sources, 5,000 records.'+(' Rechecked labelled channels.' if extra else ''))
        print('The local index contains episode outcomes. Keep it private.')
if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--download-index',action='store_true',help='access the public source and create the local index')
    p.add_argument('--probes',action='store_true',help='add small fixed-position channel comparisons')
    p.add_argument('--dest',type=type(ROOT),default=ROOT)
    a=p.parse_args()
    if a.download_index:main(a.dest,a.probes)
    else:print('No download. Add --download-index for the small pinned metadata retrieval.')
