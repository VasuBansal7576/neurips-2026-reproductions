"""Build one browser-readable file from public examples. No server needed."""
import json
from load import ROOT,select

def build():
    rows=[['Smallest rollback',dict(suite='recovery',base=[],events=[
        dict(kind='change',key='A',version=2,route=None),
        dict(kind='restart'),dict(kind='change',key='A',version=1,route='Oak'),dict(kind='tick')])]]
    for arm in ('replay','delayed','ordered','duplicate'):
        rows.append(['20000 · '+arm,select('recovery',20000,arm)[0]])
    rows.append(['0 · two waves',select('development',0,'mix',5)[0]])
    rows.append(['8000 · 32 ticks',select('transfer',8000,'continual')[0]])
    template=(ROOT/'tools/inspect.template').read_text()
    (ROOT/'inspector.html').write_text(template.replace('__SAMPLES__',json.dumps(rows,separators=(',',':')).replace('<','\\u003c')))
if __name__=='__main__':build()
