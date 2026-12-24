"""Validate the local design locks after moving the experiment to a reproduction root."""
from pathlib import Path
import hashlib,datetime as dt
HERE=Path(__file__).resolve().parent
TREE=HERE/'locked' if (HERE/'locked').is_dir() else HERE.parent
def verify():
    digests={}
    for stem in ('clock','landmark','overlap','in-panel','tail'):
        header,*rows=(HERE/(stem+'.lock')).read_text().strip().splitlines()
        dt.datetime.strptime(header,'%Y-%m-%dT%H:%M:%SZ')
        if len(rows)!=2:raise ValueError('lock count')
        for line in rows:
            value,key=line.split('  ',1)
            path=Path(key)
            if key.startswith('../../hide-seek-submission/independent/protocol/'):
                path=TREE/'protocol'/path.name
            else:
                if path.is_absolute() or '..' in path.parts:raise ValueError('unsafe link')
                path=HERE/path
            if hashlib.sha256(path.read_bytes()).hexdigest()!=value:raise ValueError('lock disagreement '+path.name)
            digests[path.name]=value
    if len(digests)!=10:raise ValueError('commitment coverage')
    return digests
if __name__=='__main__':print('Verified',len(verify()),'locked file digests. Local chronology only.')
