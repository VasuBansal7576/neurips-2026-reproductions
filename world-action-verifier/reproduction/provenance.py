"""Post-design source check only. Uses local bare Git cache, reads NPY headers and hashes."""
import subprocess,sys,zipfile,io,ast,struct,hashlib,json
from pathlib import Path
from acquire import RELEASE,ARCHIVE
JUNE='94c218eeac5e32f23f8dc22ee89e02ef33ef8e77'
def inspect(cache):
    def git(*args):return subprocess.check_output(['git','--git-dir='+str(cache/'history.git'),*args])
    out={}
    for rev in (ARCHIVE,JUNE,RELEASE):
        out[rev]={}
        for path in git('ls-tree','-r','--name-only',rev).decode().splitlines():
            if not path.endswith(('_video_pretraing.npz','_data_pool.npz','_test_set_for_active_learning.npz','/pretrained_video_model.pth')):continue
            blob=git('rev-parse',rev+':'+path).decode().strip()
            data=git('cat-file','blob',blob)
            item={'git_blob':blob,'sha256':hashlib.sha256(data).hexdigest()}
            if path.endswith('npz'):
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    with z.open('states.npy') as f:
                        if f.read(8)!=b'\x93NUMPY\x01\x00':raise ValueError('Expected npy v1')
                        item['rows']=ast.literal_eval(f.read(struct.unpack('<H',f.read(2))[0]).decode())['shape'][0]
            out[rev][path]=item
    return out
if __name__=='__main__':print(json.dumps(inspect(Path(sys.argv[1])),indent=2))
