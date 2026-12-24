"""Portable, strict JSON for evidence. Model state stays separate and local."""
from __future__ import annotations
from contextlib import contextmanager
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile


def encode(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")


def fingerprint(v):
    return sha256(encode(v)).hexdigest()


def digest(path):
    h=sha256()
    with Path(path).open("rb") as f:
        while block:=f.read(1<<20): h.update(block)
    return h.hexdigest()


def _bad_number(v):
    raise ValueError("nonfinite JSON value")


def _unique(items):
    result=dict(items)
    if len(result)!=len(items): raise ValueError("duplicate JSON field")
    return result


def decode(data):
    return json.loads(data,parse_constant=_bad_number,object_pairs_hook=_unique)


def read_json(path):
    return decode(Path(path).read_bytes())


@contextmanager
def writer(path):
    """Same-directory temp file and atomic commit. Never delete an input."""
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    out=tempfile.NamedTemporaryFile(dir=path.parent,delete=False,prefix=".writing-")
    try:
        with out:
            yield out
            out.flush()
            os.fsync(out.fileno())
        os.replace(out.name,path)
    finally:
        if os.path.exists(out.name): os.unlink(out.name)


def put(path,data):
    with writer(path) as out: out.write(data)
    return sha256(data).hexdigest()


def save_json(path,obj):
    return put(path,encode(obj)+b"\n")


def write_records(path,rows):
    with writer(path) as out:
        with gzip.GzipFile(filename="",fileobj=out,mode="wb",compresslevel=3,mtime=0) as z:
            for row in rows:
                z.write(encode(row)+b"\n")
    return digest(path)


def records(path):
    with gzip.open(path,"rb") as f:
        for line in f: yield decode(line)


def model_digest(model):
    h=sha256()
    for name,param in model.state_dict().items():
        value=param.detach().cpu().contiguous().numpy()
        h.update(encode([name,value.dtype.str,list(value.shape)]))
        h.update(memoryview(value).cast("B"))
    return h.hexdigest()


def pointer(directory,identity):
    head=read_json(directory/"head.json")
    if head["identity"]!=identity or head["slot"] not in ("a.pt","b.pt"):
        raise ValueError("checkpoint identity or slot mismatch")
    return head


def save_state(directory,identity,state):
    """Two slots. A failed write cannot invalidate the committed slot."""
    import torch
    prev=pointer(directory,identity) if (directory/"head.json").is_file() else {}
    slot="b.pt" if prev.get("slot")=="a.pt" else "a.pt"
    with writer(directory/slot) as file: torch.save(state,file)
    head=dict(slot=slot,identity=identity,epoch=len(state["epochs"]),sha256=digest(directory/slot))
    save_json(directory/"head.json",head)
    return head


def read_state(directory,identity):
    """Only for an operator's own verified checkpoints. Never load publisher code."""
    import torch
    head=pointer(directory,identity)
    path=directory/head["slot"]
    if digest(path)!=head["sha256"]:
        raise ValueError("checkpoint SHA256 mismatch")
    state=torch.load(path,map_location="cpu",weights_only=True)
    if len(state["epochs"])!=head["epoch"]:
        raise ValueError("checkpoint epoch mismatch")
    return state
