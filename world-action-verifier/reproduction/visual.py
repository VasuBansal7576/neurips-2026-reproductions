from pathlib import Path
from html import escape
import json
HERE=Path(__file__).resolve().parent
def bars(data,folder):
    methods=list(data['reported'])
    current=data['measured']['archive']['loss']['2']
    colors=['#965942','#30ae79','#db4e48','#de8209','#367daa']
    titles=['Random','Uncertainty','Progress','WAV inferred','Oracle']
    pieces=['<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="520" viewBox="0 0 1060 520" role="img" aria-label="Figure 4 middle comparison, two distinct scales">','<rect width="1060" height="520" fill="#fff"/>','<g font-family="system-ui,sans-serif" fill="#172d35" font-size="14">']
    for panel in range(2):
        origin=62+panel*525
        def txt(x,y,text,size=14,anchor='middle'):
            pieces.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}">{escape(str(text))}</text>')
        txt(origin,35,['Paper · visual estimates','Reconstruction · archive test'][panel],20,'start')
        txt(origin,60,['Plot window as printed · whisker meaning unknown','Full range · whiskers show sample SD'][panel],13,'start')
        bottom,top=410,91
        low,high=(0,max(2.2,max(current[m]['mean']+current[m]['sd'] for m in methods))*1.06) if panel else (1,2.15)
        def yy(v):return bottom-(v-low)*(bottom-top)/(high-low)
        for tick in ([1,1.5,2] if not panel else [high*i/4 for i in range(5)]):
            y=yy(tick)
            pieces.append(f'<path d="M{origin} {y}h450" stroke="#ccdadc"/>')
            txt(origin-8,y+5,round(tick,2),13,'end')
        for j,m in enumerate(methods):
            x=origin+45+j*90
            v=current[m]['mean'] if panel else data['reported'][m]
            err=current[m]['sd'] if panel else [.20,.15,.15,.08,.04][j]
            pieces.append(f'<rect x="{x-25}" width="50" y="{yy(v)}" height="{bottom-yy(v)}" fill="{colors[j]}"/><path d="M{x} {yy(v-err)}V{yy(v+err)}m-7 0h14M{x-7} {yy(v-err)}h14" stroke="#172d35" stroke-width="1.6"/>')
            txt(x,438,titles[j],12)
            txt(x,462,f'{v:.2f}',15)
    txt(530,500,'Prediction error ↓     /     Round 2     /     200 additional labels     /     5 seeds     /     Different y scales',14)
    pieces.append('</g></svg>')
    (folder/'results/fig4.svg').write_text(''.join(pieces))
def write(data,folder):
    bars(data,folder)
    out=(HERE/'exhibit.html.in').read_text().replace('/*DATA*/',json.dumps(data,separators=(',',':')))
    (folder/'index.html').write_text(out)
