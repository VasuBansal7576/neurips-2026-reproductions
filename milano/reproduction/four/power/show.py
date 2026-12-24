"""Build or audit the offline power comparison. Standard library only."""
import csv,json,argparse
from bound import need,certify,HERE
def display():
    with (HERE/'comparison.csv').open() as h:
        rows=[r for r in csv.DictReader(h) if r['scale']=='200']
    values={}
    for r in rows:
        key=r['path']
        cell=values.setdefault(key,{})
        label=r['equation']+'_'+r['clock']
        need(label not in cell,'duplicate')
        cell[label]=[float(r[k]) for k in ('power','power_sd','extension','energy','per_distance')]
    body=dict(bounds=certify(),table=json.loads((HERE/'table.json').read_bytes()),values=values)
    need(len(values)==7 and all(len(q)==6 for q in values.values()),'reader coverage')
    return (HERE/'view.template').read_text().replace('@@DATA@@',json.dumps(body,sort_keys=True,allow_nan=False,separators=(',',':')))
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--write',action='store_true')
    args=ap.parse_args();s=display();p=HERE/'index.html'
    if args.write:p.write_text(s)
    need(s==p.read_text(),'offline power chart')
    print('PASS comparison view.')
