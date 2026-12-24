from app import demo,lab
from gradio.workflow_api import WorkflowExecutor
from pathlib import Path
import gradio,json
from PIL import Image
api=demo._api_endpoints
graph=api.get_graph()
print(gradio.__version__,api.api_names,len(graph.operators),len(graph.edges),flush=True)
def execute(board,move=0,challenge=True):
    return WorkflowExecutor(graph,api.callers).run_many(['scoreboardout','atlasout'],dict(board=board,action=move,challenge=challenge))
for i in [342,196,278,0,2735]:
    for new in [True,False]:
        md,path=execute(i,challenge=new)
        assert Image.open(path).size==(1040,1112)
        for method,row in lab.compare(i,'challenge' if new else 'test').items():
            assert f"{row['gain']:+.5f}" in md
        print(i,new,md.splitlines()[0])
        if i==342 and new:print(md)
assert 'Yours' in execute(342,5)[0]
try:execute(2736)
except Exception as e:assert '2735' in str(e)
else:raise ValueError('Invalid case accepted')
print('10 graph comparisons, custom move and out-of-bounds rejection passed')
