"""Verify source cells from a local arXiv v3 PDF. Requires pypdf 6.11.0 only for this step."""
from pathlib import Path
import hashlib, json, re, sys
import pypdf
HERE=Path(__file__).resolve().parent
def check(path):
    meta=json.loads((HERE/'tables.json').read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:
        raise ValueError('Expected 2605.06898v3 PDF at the documented digest')
    doc=pypdf.PdfReader(path)
    page=lambda k: re.sub(r'\s+', '',doc.pages[k-1].extract_text())
    def need(needle,text):
        if needle not in text:raise ValueError('Unmatched source field '+needle[:40])
    p66=page(66)
    need('exacttwo-sidedbinomialtest',p66)
    need('p=0.5overdecisiveitems',p66)
    t6=page(67).split('Table6:')[-1].split('Table7:')[0]
    t14=page(71).split('Table14:')[-1]
    for j,(effort,pair) in enumerate(meta['terminal_bench_1_1_gpt_5_4'].items()):
        for arm,(solves,cost,tok) in zip(meta['arm_order'],pair):
            name=arm.replace(' ','')
            need(f'{name}GPT-5.4default{effort}{solves}/80({solves/80*100:.1f}%)${cost}{tok}M',t6)
        need(f'{effort.title()}{(1,1,2)[j]}${pair[1][1]}$'+meta['codex_repriced_at_5_dollars'][j],t14)
    t18=page(73).split('Table18:')[-1]+page(74)
    for task,n,a,b,p in meta['medium']:
        for arm,(solves,cost,tok) in zip(meta['arm_order'],(a,b)):
            prefix=(task+arm).replace(' ','')
            # C.9 prints percentages separately. Bind exact numerators and denominators.
            pattern=re.escape(f'{prefix}{solves}/{n}')+r'\([0-9]+\.[0-9]%\)'+re.escape(f'${cost}{p}{tok}M')
            if not re.search(pattern,t18):raise ValueError('Table 18 '+task+' / '+arm)
    need('13Codex-onlyitems',t18)
    print('Verified the PDF digest, sign-test convention, 6 default system rows, 3 cost sensitivities, 8 paired rows, and independent AppWorld count.')
if __name__=='__main__':check(Path(sys.argv[1]))
