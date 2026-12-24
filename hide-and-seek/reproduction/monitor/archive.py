"""Verify the older workshop artifact without importing, extracting or executing source files."""
from pathlib import Path
import ast
import hashlib
import json
import zipfile
import argparse
from collections import Counter

HERE=Path(__file__).resolve().parent
ZIP='29822ff9ea67ba90ede33db31c45b033dc894bfe0d018b4fb8a90cb13f344e55'


def need(ok,msg):
    if not ok:raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def names(obj):
    return {n.name for n in ast.walk(obj) if isinstance(n,(ast.FunctionDef,ast.ClassDef))}


def graph(obj):
    return [x for x in ast.walk(obj) if isinstance(x,ast.Call)]


def inventory(path,first=False):
    need(path.stat().st_size<100000,'unexpected archive size')
    if first:need(sha(path.read_bytes())==ZIP,'source ZIP')
    with zipfile.ZipFile(path,'r') as z:
        entries=z.infolist()
        need(len(set(z.namelist()))==len(entries)==9 and sum(x.file_size for x in entries)==30685,
             'expected nine modules and 30,685 bytes')
        sources={}
        members={}
        for item in entries:
            k=item.filename
            need(k.startswith('hide_and_seek/') and k.endswith('.py') and '..' not in k
                 and all(c.isalnum() or c in '_./' for c in k),'module path')
            src=z.read(k)
            sources[k[14:]]=src.decode('utf8')
            members[k]=dict(length=len(src),sha256=sha(src))
    trees={}
    failures={}
    for k,text in sources.items():
        try:
            trees[k]=ast.parse(text)
        except SyntaxError as e:
            failures[k]=e.lineno
    need(failures=={'model/lstm.py':44,'train.py':84},'parse locations')
    for k,line in failures.items():
        lines=sources[k].splitlines()
        original=lines[line-1]
        if line==44:
            need(original.strip()=='=', 'model parse marker')
            lines[line-1]=''
        else:
            need(original.endswith(',e'),'loss parse marker')
            lines[line-1]=original[:-1]
        trees[k]=ast.parse('\n'.join(lines))
    train=trees['train.py']
    model=trees['model/lstm.py']
    func=trees['utils/conformal/functional_predictor.py']
    allnames=set().union(*(names(node) for node in trees.values()))
    referenced={x.id for node in trees.values() for x in ast.walk(node)
                if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Load)}
    missing=['BaseModel','Config','RolloutDataset','_masked_topk_mean','load_rollouts','split_rollouts']
    imports={a.asname or a.name for tr in trees.values() for node in ast.walk(tr)
             if isinstance(node,(ast.ImportFrom,ast.Import)) for a in node.names}
    need(set(missing)<=referenced-(allnames|imports),'unresolved code')
    call={x.lineno:x for x in graph(model)}
    # n constant zeros prepended, then n consecutive positions beginning at t.
    pad=call[45]
    need(len(pad.args)==2 and ast.unparse(pad.args[1])=='(0, 0, n, 0)' and
         {kw.arg:kw.value.value for kw in pad.keywords}=={'mode':'constant','value':0},'prefix')
    sub=next(a for a in ast.walk(model) if isinstance(a,ast.Subscript) and a.lineno==49)
    sl=sub.slice.elts[1]
    need(isinstance(sl,ast.Slice) and sl.lower.id=='t' and ast.unparse(sl.upper)=='t + n'
         and sl.step is None,'exclusive end')
    definitions={f.name:f for f in train.body if isinstance(f,ast.FunctionDef)}
    training_call=next(c for c in graph(train) if isinstance(c.func,ast.Name) and c.func.id=='train_epoch')
    entry=definitions['train_epoch']
    extra_args=sorted({k.arg for k in training_call.keywords}-{a.arg for a in entry.args.args})
    need(len(entry.args.args)==2 and len(training_call.args)==4 and extra_args==['epoch_idx'],'arguments')
    outputs={}
    for name in ('compute_inter_loss','compute_intra_peak_gap_loss'):
        fn=definitions[name]
        returns=[r for r in ast.walk(fn) if isinstance(r,ast.Return)]
        need(len(returns)==1 and isinstance(returns[0].value,ast.Name),'single tensor')
        assign=next(node for node in ast.walk(entry) if isinstance(node,ast.Assign)
                    and isinstance(node.value,ast.Call) and ast.unparse(node.value.func)==name)
        need(isinstance(assign.targets[0],ast.Tuple) and len(assign.targets[0].elts)==2,'tuple expected')
        outputs[name]=[returns[0].lineno,assign.lineno]
    loaders=[n for n in ast.walk(definitions['main']) if isinstance(n,ast.Assign)
             and isinstance(n.value,ast.Call) and ast.unparse(n.value.func)=='DataLoader']
    need(sorted(n.lineno for n in loaders)==[243,250] and
         len({ast.unparse(n.targets[0]) for n in loaders})==1,'loader assignments')
    loop=next(q for q in ast.walk(train) if isinstance(q,ast.For) and q.lineno==232)
    need(loop.body[-1].lineno==250 and not any(isinstance(k,(ast.Continue,ast.Break,ast.Return))
         for k in ast.walk(loop)), 'generic loader is outside the branch')
    sampler=next(n for n in train.body if isinstance(n,ast.ClassDef) and 'Sampler' in n.name)
    draws=[x for x in graph(sampler) if ast.unparse(x.func)=='np.random.choice']
    need(len(draws)==2 and all(any(k.arg=='replace' and k.value.value is True
                                   for k in c.keywords) for c in draws),'two replacement draws')
    need(any(ast.unparse(c.func)=='np.random.shuffle' for c in graph(sampler)),'shuffle')
    q=next(c for c in graph(func) if c.lineno==152 and ast.unparse(c.func)=='np.quantile')
    need(ast.unparse(q.args[1])=='1 - alpha' and not q.keywords,'one-sided interpolation')
    return dict(zip_as_downloaded=ZIP,files=members,syntax_errors=failures,unresolved_examples=missing,
                loss_return_and_call=outputs,loader_assignments=[243,250],
                training_call=dict(arguments=4,parameters=2,extra_keywords=extra_args),
                windows=dict(left_pad=16,first_real_zero_based=16,exclusive=True),
                calibration=dict(predictor='functional',upper_quantile_line=152,tfunc_lines=[191,218]))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('zip',type=Path)
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    report=inventory(a.zip,a.write)
    out=HERE/'archive.json'
    if a.write:
        with out.open('x') as f:f.write(json.dumps(report,indent=2,sort_keys=True)+'\n')
    need(json.loads(out.read_text())==report,'member commitments')
    print('Verified nine members, two parse locations, call structure, finite-history slice, two samplers and upper calibration.')
    print('Same ZIP envelope:',sha(a.zip.read_bytes())==ZIP)
