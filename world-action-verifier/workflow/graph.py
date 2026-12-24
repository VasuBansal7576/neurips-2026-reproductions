"""Build a schema-v2 canvas with one shared candidate source and three independent interventions."""
import json
data=dict(schema_version='2',name='Forkyard · What can one move teach?',references=[],operators=[],subjects=[],edges=[])
def port(name,t):return dict(id=name,label=name,type=t)
def node(role,key,label,kind,inputs,output,default=None):
    d=dict(role=role,id=key,label=label,inputs=[port(*item) for item in inputs],outputs=[port('out',output)],data={})
    if role=='operator':d.update(kind='fn',fn=kind)
    else:d['asset_type']=output
    if role=='reference':d['data']['out']=default
    data[role+'s'].append(d)
def op(key,fn,label,sources,t='json'):
    node('operator',key,label,fn,[(k,v) for k,v,_ in sources],t)
    for target,kind,source in sources:edge(source,key,target,kind)
def edge(a,b,k,t):
    data['edges'].append(dict(id='e'+str(len(data['edges'])),from_node_id=a,from_port_id='out',to_node_id=b,to_port_id=k,type=t))
for key,label,t,value in [('board','Board 0–2735 · Try 342, 196 or 278','number',342),('action','Your move · 0 log, 1 left, 2 right, 3 forward, 4 pick up, 5 drop, 6 toggle, 7 swap','number',0),('challenge','Score on new task · key facing box','boolean',True)]:
    node('reference',key,label,None,[('in',t)],t,value)
op('menu','imagine','Imagine 32 changes + infer actions',[('case','number','board')])
for key,fn,label in [('W','wav','WAV · largest surprise'),('U','uncertainty','BALD · most uncertainty'),('L','alternative','Log or your move')]:
    op(key,fn,label,[('menu','json','menu')]+([('move','number','action')] if key=='L' else []))
    op(key+'step','observe','Execute '+key,[('pick','json',key)])
op('score','compare','Learn separately · same blind test',[(n,'json',k+'step') for n,k in zip(['left','right','other'],'WUL')]+[('challenge','boolean','challenge')])
for k,t,label in [('scoreboard','markdown','Scoreboard'),('atlas','image','Start and three futures')]:
    op(k,k,label,[('result','json','score')],t)
    node('subject',k+'out',label,None,[('in',t)],t)
    edge(k,k+'out','in',t)
open('workflow.json','w').write(json.dumps(data,indent=2)+'\n')
