import os,tempfile,math,json
from pathlib import Path
os.environ['GRADIO_ANALYTICS_ENABLED']='False'
os.environ.setdefault('GRADIO_TEMP_DIR',str(Path(tempfile.gettempdir())/'forkyard-cache'))
import gradio as gr
from engine import Lab
from boards import ACTIONS
from render import hand,location,render
lab=Lab()
def integer(value,low,high):
    if type(value) not in (int,float) or not low<=value<=high or int(value)!=value:
        raise ValueError(f'Use a whole number from {low} to {high}.')
    return int(value)
def imagine(case:float):
    i=integer(case,0,len(lab.inputs)-1)
    return {'case':i,**lab.menu(i)}
def unpack(x):
    # Canvas passes JSON text, the server executor passes parsed objects.
    if isinstance(x,str):x=json.loads(x)
    if not isinstance(x,dict):raise ValueError('Expected a JSON object')
    return x
def wav(menu:dict):
    menu=unpack(menu)
    return dict(case=menu['case'],**lab.choose(menu,'WAV'))
def uncertainty(menu:dict):
    menu=unpack(menu)
    return dict(case=menu['case'],**lab.choose(menu,'BALD'))
def alternative(menu:dict,move:float):
    menu=unpack(menu)
    a=integer(move,0,7)
    return dict(case=menu['case'],action=a-1 if a else menu['recorded'],label='Yours' if a else 'Log')
def observe(pick:dict):
    pick=unpack(pick)
    i=integer(pick['case'],0,len(lab.inputs)-1)
    a=integer(pick['action'],0,6)
    return {**pick,**lab.execute(lab.inputs[i],a)}
def compare(left:dict,right:dict,other:dict,challenge:bool):
    left,right,other=map(unpack,(left,right,other))
    i=integer(left['case'],0,len(lab.inputs)-1)
    if right['case']!=i or other['case']!=i:raise ValueError('Branches require the same board')
    s=lab.menu(i)
    split='challenge' if challenge else 'test'
    labels=['WAV','BALD','Yours' if other.get('label')=='Yours' else 'Log']
    picks=[left,right,other]
    for pick in picks:integer(pick['action'],0,6)
    results=[lab.score(s,p,split) for p in picks]
    gain=max(r['gain'] for r in results)
    top=' + '.join(l for l,r in zip(labels,results) if r['gain']==gain)
    title=('Best gain' if gain>0 else 'Lowest loss')+' · '+top
    text=[f'## {title}',f"**{'Key facing box' if challenge else 'Mixed boards'}** · {results[0]['before_loss']:.5f} nats before · 9,576 tests",
          '| Choice | Action | Observed | After ↓ | Gain ↑ |','|:---|:---|:---|---:|---:|']
    for label,r in zip(labels,results):
        text.append(f"| {label} | {ACTIONS[r['action']]} | {r['event']} | {r['after_loss']:.5f} | {r['gain']:+.5f} |")
    goal=left.get('goal')
    if goal not in [p['goal'] for p in s['menu']]:raise ValueError('Unknown candidate')
    text+=[f"**WAV** sought *{goal}*. The forward model expected *{results[0]['prediction']}* and saw *{results[0]['event']}*.",
        f"Both selectors saw {len(s['menu'])} distinct goals. The log says **{ACTIONS[s['recorded']]}**. Each update starts fresh. Negative gain means the label made predictions worse.",
        f"**Board {i}** · {location(s['board'])}. Hand held {hand(s['hand'])}."]
    return dict(case=i,text='\n\n'.join(text[:2])+'\n\n'+'\n'.join(text[2:7])+'\n\n'+'\n\n'.join(text[7:]),
                labels=labels,rows=results)
def scoreboard(result:dict):
    result=unpack(result)
    return result['text']
def atlas(result:dict):
    result=unpack(result)
    i=integer(result['case'],0,len(lab.inputs)-1)
    s=lab.inputs[i]
    options=[integer(p['action'],0,6) for p in result['rows']]
    if len(options)!=3:raise ValueError('Three updates required')
    label='Yours' if result['labels'][-1]=='Yours' else 'Log'
    return render(i,s['board'],s['hand'],tuple((l,lab.execute(s,a)['after'],a) for l,a in zip(['WAV','BALD',label],options)))
BIND=[imagine,wav,uncertainty,alternative,observe,compare,scoreboard,atlas]
demo=gr.Workflow(graph='workflow.json',bind=BIND)
# Render the default example through the exact same endpoint on first visit.
entry=next(fn for fn in demo.fns.values() if fn.api_name=='scoreboard')
with demo:
    demo.load(entry.fn,inputs=entry.inputs,outputs=entry.outputs,api_visibility='private',show_progress='hidden')
CSS="""
.workflow-app-body{max-width:1180px!important;margin:auto!important;--primary-500:#02745d;--primary-600:#00634e}
.workflow-app-body h1{letter-spacing:-.04em;line-height:1.15!important}
.workflow-app-body h2{color:#06866e;letter-spacing:-.03em}
.workflow-app-body table{font-variant-numeric:tabular-nums;font-size:clamp(11px,1.3vw,15px)}
.workflow-app-body th,.workflow-app-body td{padding:6px 4px!important}
.workflow-app-body button.primary{background:#00674e!important;color:white!important}
.workflow-app-body .image-container{height:auto!important;max-height:none!important}
.workflow-app-body .image-container img{height:auto!important;max-height:650px!important;object-fit:contain!important}
 .workflow-app-body table {width:100%!important;border-collapse:collapse!important}
.workflow-app-body th,.workflow-app-body td{border-color:#8aada966!important;padding:9px 5px!important}
.workflow-app-body th{background:#69c3ae22!important}
.workflow-app-body .image-container{padding-top:32px!important;background:transparent!important}
.workflow-app-body input[type=checkbox]{accent-color:#04785d!important}
.workflow-app-body{padding:24px 0 80px!important}
@media(min-width:900px){
.workflow-app-body>.row{display:grid!important;grid-template-columns:minmax(365px,44%) 1fr;align-items:start;gap:12px 28px!important}
.workflow-app-body>.row>.column:last-child{display:contents!important}
.workflow-app-body>.row>.column:last-child>:first-child{grid-column:1;grid-row:2}
.workflow-app-body>.row>.column:last-child>:last-child{grid-column:2;grid-row:1 / span 2}
.workflow-app-body h1{font-size:36px!important;letter-spacing:-1.4px!important;margin-bottom:14px}
}
@media(max-width:460px){.workflow-app-body th,.workflow-app-body td{padding:6px 2px!important}}
"""
if __name__=='__main__':demo.launch(css=CSS,inbrowser=False,quiet=True,show_error=True)
