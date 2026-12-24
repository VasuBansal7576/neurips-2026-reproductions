"""Make a deterministic local distribution from an explicit set. Never package the directory tree."""
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
root=Path(__file__).resolve().parent
pilots='README.md check.py design.md make_report.py report.html results.json'.split()
lab="""PLAN.md PLAN.lock README.md REPLAY.md PROTOCOL-NOTES.md first-build.lock follow-up.lock
protocol.ts receiver.ts worker.ts run.ts verify.ts test.ts tsconfig.json package.json package-lock.json
grade.py test_grade.py report.py follow_up.py ui_checks.py report.css brief.html.in viewer.html.in
comparison.html index.html evidence/receipt.json evidence/clean-install-receipt.json evidence/clean-install.log
evidence/follow-up.json evidence/summary.json evidence/mastra.json.gz evidence/langgraph.json.gz""".split()
routing='README.md application.py application.json tables.json inversion.json pairs.py test_pairs.py source.py make_view.py view.template index.html ui-test.json'.split()
wake="""MULTI-PLAN.md ORDER-PLAN.md PLAN.md PROOF.md README.md build.py check-ui.js
grade.py index.html interactive.in latest.py ledger.ts matrix.ts multi.lock multi.py order.lock
order.py plan.lock receiver.py study.ts tsconfig.json validate.py worker.ts
evidence/langgraph-drain.json.gz evidence/langgraph-rescue.json.gz evidence/mastra-drain.json.gz
evidence/mastra-rescue.json.gz evidence/receipt.json evidence/results.json evidence/supplement.json""".split()
paths=sorted(pilots+['resume-lab/wakeup/'+x for x in wake]+['resume-lab/'+x for x in lab]+['paired-routing/'+x for x in routing])
items={}
for p in paths:
    file=root/p
    assert not file.is_symlink() and file.is_file()
    content=file.read_bytes()
    for fragment in [b'/Users/',b'/home/',b't3-thread:',b'BEGIN PRIVATE KEY',b'Bearer ',b'PRIVATE_TOKEN']:
        assert fragment not in content,(p,fragment)
    items[p]=content
items['SHA256SUMS']=''.join(f'{hashlib.sha256(b).hexdigest()}  {p}\n' for p,b in items.items()).encode()
out=root/'durable-agents.zip'
staging=out.with_suffix('.zip.part')
with ZipFile(staging,'x') as f:
    for p,b in items.items():
        info=ZipInfo(p,date_time=(2026,12,12,6,45,0))
        info.external_attr=0o100644<<16
        f.writestr(info,b,compress_type=ZIP_DEFLATED,compresslevel=6)
with ZipFile(staging) as f:
    assert len(f.namelist())==len(items)
    assert all(f.read(p)==b for p,b in items.items())
staging.replace(out)
print(f'{hashlib.sha256(out.read_bytes()).hexdigest()}  {out.name}')
