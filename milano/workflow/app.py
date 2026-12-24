"""Run an equal-count paired simulation from the released study weights."""
import os
from pathlib import Path

os.environ["GRADIO_ANALYTICS_ENABLED"]="False"
for name in ("VECLIB_MAXIMUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"):
    os.environ[name]="1"

import gradio as gr
from experiment import case_id, checked, branch, join, report
from figure import draw

ROOT=Path(__file__).resolve().parent


def choose(query: str) -> str:
    """Fit 21/42/63, angle label 1001–1016 and equal horizon 2–64."""
    key=case_id(query)
    checked()
    return key


def learned_map(case: str) -> str:
    return branch("learned",case)


def time_warp(case: str) -> str:
    return branch("warp",case)


def hide_mask(case: str) -> str:
    return branch("unmasked",case)


def align(learned: str, warp: str, diagnostic: str) -> str:
    return join(learned,warp,diagnostic)


def compare(case: str) -> str:
    return report(case_id(case))


def chart(case: str) -> str:
    return draw(case_id(case))


FUNCTIONS=[choose,learned_map,time_warp,hide_mask,align,compare,chart]
demo=gr.Workflow(graph=str(ROOT/"workflow.json"),bind=FUNCTIONS)

if __name__=="__main__":
    demo.launch(share=False)
