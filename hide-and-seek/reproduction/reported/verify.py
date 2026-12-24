"""Validate the duration and warning arguments from the supplemental files."""
from pathlib import Path
from hashlib import sha256
import argparse,subprocess,sys

ROOT=Path(__file__).resolve().parent
def inventory():
    return {f.name:sha256(f.read_bytes()).hexdigest() for f in ROOT.iterdir()
            if f.is_file() and f.name!='MANIFEST.sha256'}

def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--quick',action='store_true',help='Check the certificates and view without rerunning the optimizer and exhaustive tests.')
    p.add_argument('--with-counts',action='store_true',help='Require the linked independent-study log files.')
    opt=p.parse_args()
    if not __debug__ or sys.version_info<(3,11):
        raise ValueError('Use standard Python 3.11 or later, without -O.')
    expected=inventory()
    manifest=ROOT/'MANIFEST.sha256'
    if manifest.exists():
        registered=[k.split('  ',1) for k in manifest.read_text().splitlines()]
        if len(registered)!=len(expected) or {f:h for h,f in registered}!=expected:
            raise ValueError('reported-score inventory mismatch')
    def launch(*cmd):
        subprocess.run([sys.executable,'-B','-E','-S',*cmd],cwd=ROOT,check=True,timeout=90)
    launch('proof.py')
    if not opt.quick:
        for f in ['clock.py','timing.py','test_bounds.py']:
            launch(f)
    launch('show.py')
    counts=ROOT.parent/'controls/results'
    if opt.with_counts or counts.is_dir():
        launch('example.py',str(counts))
    else:
        print('Standalone mode. Independent fit-count check requires the sibling controls/results directory.')
    if inventory()!=expected:
        raise ValueError('evidence changed')
    print('PASS reported timing supplement.')
if __name__=='__main__':
    run()
