"""Complete offline check from public aggregate evidence. Python 3.11 or later."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys,subprocess,re
HERE=Path(__file__).resolve().parent

def inventory(root,pin):
    def need(q,msg):
        if not q:raise ValueError(msg)
    file=root/'MANIFEST.sha256'
    need(not file.is_symlink(),'unexpected temporal manifest')
    if pin:need(sha256(file.read_bytes()).hexdigest()==pin,'changed temporal manifest')
    rows=[t.split('  ',1) for t in file.read_text().splitlines()]
    expected={v:h for h,v in rows}
    need(len(expected)==len(rows) and len(expected)>=35,'temporal file list')
    for v,h in expected.items():
        need(not Path(v).is_absolute() and not set(v.split('/'))&{'','..','.','private','__pycache__'}
             and re.fullmatch(r'[a-zA-Z0-9_/.\-]+',v),'temporal member')
        q=root/v
        need(not q.is_symlink() and q.is_file() and q.resolve().is_relative_to(root.resolve()) and
             sha256(q.read_bytes()).hexdigest()==h,'temporal inventory mismatch '+v)
    return len(expected)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--pin',help='Optional SHA-256 of the distributed manifest')
    p.add_argument('--negative',action='store_true',help='Include deliberately corrupted inputs in memory')
    opt=p.parse_args()
    n=inventory(HERE,opt.pin)
    print('Matched',n,'sealed temporal files.',flush=True)
    project=str(opt.root.resolve())
    tests=[['clocks.py','--root',project],['refit/audit.py','--root',project],
           ['refit/rounding.py','--measured'],['receipt.py','--root',project],
           ['display.py','--root',project],['rank/compare.py','--root',project],
           ['rank/floor.py','--root',project]]
    if opt.negative:tests.append(['test_records.py','--root',project])
    for args in tests:
        subprocess.run([sys.executable,'-B','-E','-S',*args],cwd=HERE,timeout=180,check=True)
    print('Verified paired timing, training, aggregate evidence and resource receipts. Private scores are excluded.')

if __name__=='__main__':main()
