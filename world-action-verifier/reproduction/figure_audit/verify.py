"""Single offline command for the Figure 4 checks."""
from pathlib import Path
from hashlib import sha256
import subprocess,sys
root=Path(__file__).resolve().parent
if sys.version_info<(3,11):raise RuntimeError('Use Python 3.11 or later')
def digest():return {p.name:sha256(p.read_bytes()).hexdigest() for p in root.iterdir()
                     if p.is_file() and p.name not in ('verify.log','MANIFEST.sha256')}
before=digest()
for script in ('moments.py','grid.py','bounds.py','test_audit.py','make_view.py'):
    subprocess.run([sys.executable,'-B','-S',str(root/script)],check=True,timeout=90,cwd=root)
if digest()!=before:raise ValueError('changed evidence')
print('PASS · unchanged Figure 4 evidence. No PDF, network, model, or training required for this replay.')
