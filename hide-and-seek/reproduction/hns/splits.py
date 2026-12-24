"""Immutable independent LIBERO-10 identities. Generation takes no labels or features."""
from __future__ import annotations
import csv
from dataclasses import dataclass, astuple
from hashlib import sha256
from io import StringIO
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPLIT_PATH=ROOT/"protocol"/"splits.csv"
# Last three items in legacy NumPy RandomState(seed).permutation(10).
HELD=((0,3,5),(5,7,8),(6,8,9))


@dataclass(frozen=True, order=True)
class Assignment:
    seed:int
    task:int
    episode:int
    role:str
    rank:int
    cal_order:int

    @property
    def key(self):
        return (self.task,self.episode)


def priority(domain,seed,task,episode):
    msg=f"hns-independent-v1/{domain}/{seed}/{task}/{episode}"
    return sha256(msg.encode("ascii")).digest()


def generate():
    rows=[]
    for seed,held in enumerate(HELD):
        for task in range(10):
            perm=sorted(range(50),key=lambda e:priority("episode",seed,task,e))
            for rank,ep in enumerate(perm):
                role="unseen" if task in held else ("train" if rank<30 else "cal" if rank<35 else "seen")
                order=int.from_bytes(priority("band",seed,task,ep)[:8],"big")
                rows.append(Assignment(seed,task,ep,role,rank,order))
    return sorted(rows)


def validate(rows):
    if sorted(rows)!=generate():
        raise ValueError("split identities, holdouts or calibration order differ from protocol")


def encode(rows):
    out=StringIO(newline="")
    writer=csv.writer(out,lineterminator="\n")
    writer.writerow(Assignment.__annotations__)
    writer.writerows(map(astuple,rows))
    return out.getvalue().encode("ascii")


def load(path=SPLIT_PATH):
    data=Path(path).read_bytes()
    rows=generate()
    if data!=encode(rows):
        raise ValueError("split bytes differ from the frozen protocol")
    return rows


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    if p.parse_args().write:
        with SPLIT_PATH.open("xb") as f:f.write(encode(generate()))
    print(sha256(encode(load())).hexdigest(), " protocol/splits.csv")
