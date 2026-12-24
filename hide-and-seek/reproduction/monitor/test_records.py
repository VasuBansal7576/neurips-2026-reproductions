"""Corruption checks on aggregate inputs. The actual files are only read."""
import argparse,copy,csv,gzip,json,sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(BASE),str(BASE/'refit')]
from clocks import inspect,data_csv,table
from refit.audit import history,measures,parse

def refuse(fn,*args):
    try:fn(*args)
    except (AssertionError,ValueError,KeyError,ArithmeticError,TypeError):return
    raise ValueError('accepted a corrupted record')


def checks(root,path,fixture):
    clock=table((BASE/'clock-cells.csv').read_bytes())
    intact=inspect(data_csv(clock),root)
    if intact!=(BASE/'clock-means.csv').read_bytes():raise ValueError('original timing controls')
    n=0
    for key in ('partition','condition','alpha','role','TP','FP','FN','TN','added','lost',
                'earlier','later','total_failure_lead','bACC','wACC','TWA'):
        bad=copy.deepcopy(clock)
        i=next(i for i,r in enumerate(bad) if r['condition']=='all')
        bad[i][key]='17'
        refuse(inspect,data_csv(bad),root)
        n+=1
    meta=json.loads((path/'run.json').read_bytes())
    epochs=parse(gzip.decompress((path/'updates.csv.gz').read_bytes()))
    cells=parse((path/'panels.csv').read_bytes())
    rules=history(meta,epochs,fixture)
    measures(root,cells,rules,fixture)
    for field,bad in [('anchor','0'*64),('runner','0'*64),('status','partial'),('synthetic',not fixture)]:
        refuse(history,{**meta,field:bad},epochs,fixture)
        n+=1
    for field,bad in [('draw_sha256','c'*64),('fit','x'),('epoch','0'),('batch','2'),
                      ('loss','0.13091932'),('epoch_s','-1'),('intra','1'),('l2','1'),
                      ('mean_proxy_onset','131'),('unique','256'),('extra','private columns')]:
        refuse(history,meta,[{**epochs[0],field:bad}]+epochs[1:],fixture)
        n+=1
    for field in ('fit','partition','role','alpha','setting','distinct_first','first_alarm','threshold_ties',
                  'first_ties','lost','added','earlier','later','TP','FN','TN','FP','failure_credit_num',
                  'failure_credit_den','bACC','wACC','TWA','TPR','TNR','episode'):
        bad='1001'
        if field in ('failure_credit_num','failure_credit_den'):bad='-1'
        refuse(measures,root,[{**cells[0],field:bad}]+cells[1:],rules,fixture)
        n+=1
    refuse(measures,root,cells[1:],rules,fixture)
    refuse(measures,root,[cells[1]]+cells[1:],rules,fixture)
    print(n+2,'deliberate record changes rejected.')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--root',type=Path,default=BASE.parent)
    a.add_argument('--evidence',type=Path,default=BASE/'refit/results')
    a.add_argument('--synthetic',action='store_true')
    args=a.parse_args()
    checks(args.root,args.evidence,args.synthetic)
