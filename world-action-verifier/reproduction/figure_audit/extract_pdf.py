"""Read only the two fixed arXiv PDFs. Optional source rebuild using pypdf 6.11.0."""
from pathlib import Path
from hashlib import sha256
import argparse,json,re
import pypdf
HERE=Path(__file__).resolve().parent
SOURCES=[
    ('1c65f9cda7b732f0df6244be193b68e5ded100ff6d557ac023cec234bf21e734',9,'05_active_learning.pdf'),
    ('32c90fb254a0a6078305b9036966a78f2e0ba3cfea8ee57f736cea73214d49a7',7,'05_active_learning_x.pdf')]
NAME=['Random','Uncertainty','Progress','Ours','Oracle']
def need(cond,reason):
    if not cond:raise ValueError(reason)
def panel(f,version):
    h,page,filename=SOURCES[version-1]
    need(sha256(f.read_bytes()).hexdigest()==h,'unexpected source PDF')
    p=pypdf.PdfReader(f).pages[page-1]
    objs=[v.get_object() for v in p['/Resources']['/XObject'].values()]
    def obj(name):
        single,=[m for m in objs if str(m.get('/PTEX.FileName')).endswith('/'+name)]
        raw=single.get_data()
        return raw.replace(b'\x00',b'').decode('latin-1'),sha256(raw).hexdigest()
    raw,art=obj(filename)
    legend,legend_sha=obj('00_legend_methods.pdf')
    def colors(s):
        rgb=re.findall(r'([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+rg\b',s)
        return list(dict.fromkeys(rgb))
    def words(s):
        return [''.join(re.findall(r'\(([^()]*)\)',b)) for b in re.findall(r'\[([^\[\]]*)\]\s*TJ',s)]
    need(colors(raw)==colors(legend) and len(colors(raw))==5,'color order')
    need(words(legend)==NAME,'legend')
    labels=words(raw)
    need(labels[0]=='Exploration Method' and labels[-1]=='Prediction Error','axes')
    ticks=labels[1:-1]
    need(ticks==(['0','1','2'] if version==1 else ['1.0','1.5','2.0']),'tick text')
    # Fixed-shape renderer. Keep all six plot decimals as strings for exact analysis.
    paths=[]
    for m in re.finditer(r'(?m)^(-?[.\d]+) (-?[.\d]+) m\n((?:-?[.\d]+ -?[.\d]+ l\n)+)',raw):
        rest=re.findall(r'(-?[.\d]+) (-?[.\d]+) l',m.group(3))
        paths.append([(m.group(1),m.group(2))]+rest)
    need([len(p) for p in paths]==[5,5]+[2]*7+[4]*5+[2]*15,'unexpected path shape')
    paths=paths[2:]  # page and axes backgrounds
    lines,axes,bars,stems,los,his=paths[:3],paths[3:7],paths[7:12],paths[12:17],paths[17:22],paths[22:27]
    need(all(a[1]==b[1] and float(b[0])-float(a[0])>200 for a,b in lines),'grid')
    y=[a[1] for a,b in lines]
    text_origins=re.findall(r'^1 0 -0 1 [\d.]+ ([\d.]+) cm$',raw,flags=re.M)[1:]
    need(len(text_origins)==3,'tick origins')
    offsets=[float(y1)-float(y2) for y1,y2 in zip(y,text_origins)]
    need(max(offsets)-min(offsets)<1.01e-6,'tick offsets')
    cells={}
    for name,(bl,br,tr,tl),((x,lo),(x1,hi)),lc,hc in zip(NAME,bars,stems,los,his):
        need(bl[0]==tl[0] and br[0]==tr[0] and bl[1]==br[1] and tr[1]==tl[1],'rectangle')
        need(x==x1 and abs(2*float(x)-float(bl[0])-float(br[0]))<2.01e-6,'whisker location')
        need(float(lo)<float(tl[1])<float(hi) and abs(float(lo)+float(hi)-2*float(tr[1]))<2.01e-6,'bar midpoint')
        for cap,v in ((lc,lo),(hc,hi)):
            need(cap[0][1]==cap[1][1]==v and abs(float(cap[0][0])-float(x)-4)<1e-6 and abs(float(cap[1][0])-float(x)+4)<1e-6,'whisker cap')
        cells[name]=dict(top=tr[1],lower=lo,upper=hi,base=bl[1],center=x)
    return dict(pdf_sha256=h,figure_sha256=art,legend_sha256=legend_sha,page=page,
                arxiv='https://arxiv.org/pdf/2604.01985v'+str(version),form=filename,
                labels=ticks,axis_y=y,text_y=text_origins,cells=cells)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pdf',nargs=2,type=Path)
    ap.add_argument('--emit',action='store_true')
    args=ap.parse_args()
    figs=[panel(f,i+1) for i,f in enumerate(args.pdf)]
    need(figs[0]['legend_sha256']==figs[1]['legend_sha256'],'changed labels')
    out=json.dumps(figs,indent=2)+'\n'
    if args.emit:print(out,end='')
    else:
        need((HERE/'coordinates.json').read_text()==out,'coordinate record mismatch')
        print('Both source PDFs and panel hashes, tick text, color order, 10 bars and 20 caps verified.')
