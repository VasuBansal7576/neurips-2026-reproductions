"""Verify the Open Artifact and optionally its byte-level correspondence to a study copy.

This script uses only the Python standard library. It performs no network calls.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
LABELS=(21,42,63)
LEDGER="lineage.json"
REGISTRATION="d0fe490a0652f8108296aad7cdaf051d3841347697ddc458f2ff12d842687daa"


def files():
    yield "score.py","src/score.py"
    for name in ("target.npy","unmasked.npy","milano_grid_corrected.npy"):
        yield "fields/"+name,"data/"+name
    for seed in LABELS:
        for name in (f"cfm-{seed}.npz",f"cfm-{seed}-fresh.npz",f"warp-{seed}.npz"):
            yield "runs/"+name,"results/"+name
        yield f"runs/warp-unmasked-{seed}.npz",f"diagnostics/warp-unmasked-{seed}.npz"
    yield "runs/warp-fresh.npz","results/warp-fresh.npz"


def sources():
    yield from ("PROTOCOL.md","results.json","diagnostics/sensitivity.json","data/source-audit.json",
                "results/source-comparison.json","src/analysis.py","src/diagnostics.py")
    for seed in LABELS: yield f"results/run-{seed}.json"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def local():
    result={dest:dict(study_path=src,sha256=digest(ROOT/dest)) for dest,src in files()}
    return dict(claim_id="2605.13063/table-1",paper_version="v1",
                evidence_files=result,index_sha256=digest(ROOT/"measurements.csv"))


def attach(view,study):
    for name,src in files():
        if digest(study/src)!=view["evidence_files"][name]["sha256"]:
            raise ValueError("Different file in study copy: "+src)
    evidence={src:digest(study/src) for src in sources()}
    if evidence["PROTOCOL.md"]!=REGISTRATION:raise ValueError("Changed study protocol")
    report=json.loads((study/"results.json").read_bytes())
    if report["claim_id"]!=view["claim_id"] or report["seeds"]!=list(LABELS):
        raise ValueError("Different experiment")
    for seed in LABELS:
        if report["provenance"]["reports_sha256"][str(seed)]!=evidence[f"results/run-{seed}.json"]:
            raise ValueError("Different study receipt")
        record=json.loads((study/f"results/run-{seed}.json").read_bytes())
        for name,expected in record["artifact_sha256"].items():
            file="runs/"+name
            if file in view["evidence_files"] and expected!=view["evidence_files"][file]["sha256"]:
                raise ValueError("Different worker output: "+file)
    return {**view,"study_evidence_sha256":evidence}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("study",type=Path,nargs="?",help="Optional path to the original reproduction directory")
    p.add_argument("--create",action="store_true",help="Initialize a missing ledger from a verified study")
    q=p.parse_args()
    view=local()
    if q.study:view=attach(view,q.study)
    ledger=ROOT/LEDGER
    if q.create:
        if not q.study:p.error("--create requires the original study")
        with ledger.open("x") as file:
            file.write(json.dumps(view,indent=2,sort_keys=True)+"\n")
    checks=json.loads(ledger.read_bytes())
    hashes=checks["study_evidence_sha256"]
    if set(hashes)!=set(sources()) or hashes["PROTOCOL.md"]!=REGISTRATION:raise ValueError("Unexpected study")
    if not q.study:del checks["study_evidence_sha256"]
    if view!=checks:raise ValueError("Dataset and recorded digests differ")
    print("PASS measurement index and",len(view["evidence_files"]),"artifact files")
    if q.study:print("PASS identical study files and",len(hashes),"original source, result and run checksums")
    else:print("Local check only. Supply a reproduction directory to compare the original outputs.")


if __name__=="__main__":main()
