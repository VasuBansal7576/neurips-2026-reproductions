"""Optional acquisition to an operator-owned private folder. No weights or pickle."""
import argparse,json,sys,os,tempfile
from pathlib import Path
import hashlib
ROOT=Path(__file__).resolve().parents[2]
if not (ROOT/'hns').is_dir():ROOT=Path(__file__).resolve().parents[1]/'locked'
sys.path.insert(0,str(ROOT))
def run(dest,extras):
    from acquire import fetch,additional,manifest
    from hns.data import mapped
    dest.mkdir(exist_ok=False,parents=True,mode=0o700)
    path=dest/'s7.npz'
    record={'base':fetch('base',path,lambda:None)}
    base=mapped(path)
    for key in extras:record[key]=additional(key,dest,base,lambda:None)
    (dest/'source.json').write_text(json.dumps(record,sort_keys=True,indent=2)+'\n')
    print('Verified private source',record['base']['sha256'])
    if 'last' in record:print('Last-labelled NPY',record['last']['index_check']['npy_sha256'])
if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--private',type=Path)
    p.add_argument('--download',action='store_true')
    p.add_argument('--pooled-check',action='store_true')
    p.add_argument('--last-labelled',action='store_true');a=p.parse_args()
    extras=(['hns'] if a.pooled_check else [])+(['last'] if a.last_labelled else [])
    pins=json.loads((Path(__file__).parent/'inputs.json').read_bytes())
    print('Source payload bytes',sum(pins['files'][key]['size'] for key in ['base']+extras))
    if a.download:
        if a.private is None:p.error('choose a new folder outside the public package')
        dest=a.private.resolve()
        if dest.is_relative_to(ROOT):p.error('keep the download private')
        run(dest,extras)
    else:print('Dry. Nothing downloaded.')
