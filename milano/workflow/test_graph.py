"""Test the complete graph and in-process Gradio endpoint. No listening server."""
from __future__ import annotations
import asyncio
import json
import sys
from pathlib import Path

from app import demo, ROOT, FUNCTIONS, choose, learned_map, time_warp, hide_mask, align
from experiment import run, checked, analytical, case_id, METHODS
from make_graph import build
from gradio.workflow_api import WorkflowGraph, WorkflowExecutor
from PIL import Image
import numpy as np


def fail(fn,*args):
    try:
        fn(*args)
    except (TypeError,ValueError):
        return
    raise AssertionError("The graph accepted an out-of-range or mismatched input")


def test():
    spec=(ROOT/"workflow.json").read_text()
    assert json.loads(spec)==build()
    graph=WorkflowGraph.from_json(spec)
    functions={f.__name__:f for f in FUNCTIONS}
    assert len(functions)==7
    assert all(node["kind"]=="fn" and node["fn"] in functions for node in build()["operators"])
    for case in ("","1","21 42 1","42 1017 3","63 1001 65","22 1001 3","A 1001 7","21 1001 2x",
                 "63 1002 64 "+" "*100):
        fail(case_id,case)
    print("PASS graph bindings, input ranges, canonical integers and bounded inputs")
    if "--structure-only" in sys.argv:
        return
    checked()
    def call(data,*_):
        result=functions[data[0]](*json.loads(data[1]))
        return json.dumps([result])
    runner=WorkflowExecutor(graph,{"fn":call})
    for key in ("21 1001 16","42 1008 2","63 1016 64"):
        result,image=runner.run_many(["summary","visual"],{"case":key})
        assert "Learned advantage" in result and "Diagnostic only" in result
        with Image.open(image) as pic:
            assert pic.size==(1060,568)
        print("Graph output",key)
        print(result)
        for which in METHODS:
            obs,p=run(which,key)
            assert obs["after"]["n"]==int(key.split()[-1])*200
            assert obs["before"]["n"]==len(p)-200
            assert obs["after"]["inside"]>=obs["before"]["inside"]
        print("PASS agreement with real training outputs at the selected control")
    k=choose("21   1001  16")
    fail(align,learned_map(k),time_warp("42 1008 2"),hide_mask(k))
    z=json.loads(time_warp(k))
    z["after"]["rho"]*=.9
    fail(align,learned_map(k),json.dumps(z),hide_mask(k))
    print("PASS refuses cross-case branches and altered metrics")
    endpoint=next(i for i,f in demo.fns.items() if f.api_name=="paired_results")
    text,frame=asyncio.run(demo.process_api(endpoint,["21 1001 16"]))["data"]
    assert "3,200 points" in text and "fit 21" in text
    with Image.open(frame["path"]) as x:
        assert x.size==(1060,568)
    print("PASS registered Gradio endpoint with real text and image postprocessing")


if __name__=="__main__":
    test()
