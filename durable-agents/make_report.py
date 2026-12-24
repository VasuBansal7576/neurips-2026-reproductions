from pathlib import Path
import json
base=Path(__file__).resolve().parent
d=json.loads((base/'results.json').read_text())
doc="""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Which steps survive?</title><style>
*{box-sizing:border-box}body{margin:0;font-family:var(--font-sans,system-ui,sans-serif);font-size:14px;line-height:1.45;color:var(--foreground,#1a2735);font-variant-numeric:tabular-nums}
p{margin:5px 0 11px}h1{font-size:21px;letter-spacing:-.55px;margin:0 0 5px;line-height:1.18}h2{font-size:15px;margin:0 0 8px}small,.sub{color:var(--muted-foreground,#475569);font-size:12px}
.controls,.group,header{display:flex;align-items:center;flex-wrap:wrap;gap:8px}.controls{justify-content:space-between;padding:8px 0 12px;border-bottom:1px solid var(--border,#ddd)}.group{gap:4px}button,select{font:inherit;font-size:13px;border:1px solid var(--border,#ddd);background:var(--card,#fff);color:inherit;padding:5px 9px;border-radius:6px;cursor:pointer}
button[aria-pressed=true]{background:var(--foreground,#192f3b);color:var(--background,#fff);border-color:transparent}
header{justify-content:space-between}section{padding:14px 0 12px;border-bottom:1px solid var(--border,#ddd)}.row{display:grid;align-items:center;grid-template-columns:98px 1fr 58px;gap:9px;font-size:13px;margin:6px 0}.row b{text-align:right}.rail{height:13px;background:var(--secondary,#e9edf2);border-radius:3px}.bar{height:100%;background:var(--chart-2,#057966);border-radius:3px}.bar.ends{background:var(--chart-1,#bd510b)}.bar.spaced{background:var(--chart-4,#7468a1)}.bar.uniform_expected{background:var(--muted-foreground,#718096)}
small{display:block;margin-top:9px}strong{font-weight:600}a{color:inherit}footer{font-size:12px;line-height:1.45;margin-top:10px;color:var(--muted-foreground,#475569)}
@media(max-width:440px){h1{font-size:19px}.row{grid-template-columns:93px 1fr 51px;gap:5px}}
</style></head><body><h1>Can you still find the step where the agent went wrong?</h1>
<p class="sub">Share of failed traces whose labeled error step survives a shorter history. Each policy keeps the same number of steps.</p>
<div class="controls"><div class="group" role="group" aria-label="Steps kept"><strong>Keep</strong> <button>2</button><button>4</button><button>8</button><button>16</button> steps</div><select aria-label="Trace subset"><option value="long">Only traces that need trimming</option><option value="all">All eligible traces</option></select></div>
<main aria-live="polite"></main>
<footer>Both ends keeps half from the start and half from the end. Even spacing includes both endpoints. Random is exact expected coverage. These groups differ in task, length and error placement. Keeping the step does not guarantee a correct diagnosis.<br><a href="https://huggingface.co/datasets/Leoxx/whowhen_pro">Who&amp;When Pro</a> · 3,587 text traces with single integer-step labels · Independent analysis</footer>
<script>
const rows=DATA;let k=4;const sel=document.querySelector('select');const buttons=[...document.querySelectorAll('button')];
function paint(){buttons.forEach(b=>b.setAttribute('aria-pressed',Number(b.textContent)===k));document.querySelector('main').innerHTML=Object.keys(rows).map(f=>{
const a=rows[f][k][sel.value],n=a.total;
let s='<section><header><h2>'+(f==='alfagent'?'ALFAgent':'smolagents')+'</h2><span class="sub">'+n.toLocaleString('en-US')+' traces · '+(f==='alfagent'?'30 steps each':'2–22 steps in full set')+'</span></header>';
for(const [id,label] of [['tail','Most recent'],['ends','Both ends'],['spaced','Even spacing'],['uniform_expected','Random']]){
let v=a[id]/n*100;
s+='<div class="row"><span>'+label+'</span><div class="rail"><div class="bar '+id+'" style="width:'+v+'%"></div></div><b>'+v.toFixed(1)+'%</b></div>'}
return s+'<small>Switching from most recent to both ends recovers <strong>'+a.ends_wins+'</strong> labeled steps and loses <strong>'+a.ends_losses+'</strong>.</small></section>'}).join('')}
buttons.forEach(b=>b.onclick=()=>{k=Number(b.textContent);paint()});sel.onchange=paint;paint()
</script></body></html>""".replace('DATA',json.dumps(d['who']))
(base/'chart.html').write_text(doc)
(base/'report.html').write_text(doc.replace('</style>','body{max-width:770px;margin:32px auto;padding:0 16px 32px}</style>'))
