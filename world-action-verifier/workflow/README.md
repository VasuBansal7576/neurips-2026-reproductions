---
title: Forkyard • One label, three futures
emoji: 🗝️
colorFrom: green
colorTo: blue
sdk: gradio
sdk_version: 6.33.0
python_version: "3.11"
app_file: app.py
license: mit
tags:
- arxiv:2604.01985
- neurips-2026
- workflow
- active-learning
---

# Which move would you pay to label?

The agent has one chance to improve its predictions. Keep **board 342** and the key-and-box test selected. WAV requests a toggle. The box takes the cargo. Uncertainty sampling requests a swap. The two boxes look identical and nothing visibly changes. One update helps and one hurts. Switch the test off and run again. The same swap now helps slightly.

Try **196** for a reversal across tasks, or **278** for two selectors that agree and still make things worse. These examples were selected after scoring. Enter your own move to replace the log comparator. Compare all three futures in the App, then open Workflow and press Run to inspect the actual branches. The triangle is the agent, the square with a latch is a box. Each tile diagram shows the playable interior. **Gain** is mean event log loss before minus loss after one update, in nats. The app always resets to the same 200-label model.

## Participant motivation

*Participant prompt only. Personally explain why you built this workflow and how another ML practitioner could use it. Replace this prompt before publication.*

## From the paper to a working decision

[World Action Verifier v2](https://arxiv.org/abs/2604.01985v2) proposes a future change, infers an action, then checks the forward prediction. The [separate Figure 4 reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-forkyard-2604.01985) studies what happens when a log supplies a different action. This workflow implements the decision with **new synthetic data and categorical models** so a visitor can change the label and run an entire update on CPU. The [Forkyard dataset](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-data-forkyard-2604.01985) and [agent trace](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-trace-forkyard-2604.01985) document the inputs and development.

1. A shared node draws 32 possible changes from the empirical next-event prior given the square ahead and whether the hand is full. It learns from the visible before and after states of 8,208 training boards. The inverse classifier learns event-to-action modes on 200 uniformly sampled logged labels. Repeated goals are collapsed in draw order.
2. WAV maximizes negative log probability of the proposed event given the inferred action. [BALD](https://arxiv.org/abs/1112.5745) maximizes mutual information between the categorical prediction and its parameters over **the same menu**. The Dirichlet posterior makes this exact via harmonic numbers. This differs from the release's MC dropout approximation and pool-wide logged-action ranking. Ties go to the first candidate. The log or your own choice is a separate intervention.
3. Each branch executes its action. The scorer takes one observation per branch, updates a separate posterior, and evaluates all seven actions on every board in a disjoint split. A deliberately small world model pools all portable objects together and only remembers whether the hand is full. Each context/action starts with one count per change class, then sees the same 200 labeled transitions. A flip and a deposit thus compete for probability. A label can increase the loss on a shifted population.
4. Only the comparison node receives the test choice. The selectors use no outcome columns or held-out scores. Two outputs share the same computation. The scoreboard reports losses and events, and the image renders actual successors. The unit is one visible change among nine categories, distinct from Figure 4 grid and carry loss.

## All 2,736 validation boards

The model resets for every decision. Each score averages 9,576 transitions. Positive gain helps. These are fixed synthetic populations.

| Blind test | WAV mean gain | BALD | Recorded | WAV better / tied / worse vs BALD |
|---|---:|---:|---:|---:|
| Mixed boards | .003977 | .004403 | .002164 | 43 / 2,242 / 451 |
| Key facing box | .000486 | .001801 | .001824 | 88 / 2,502 / 146 |

WAV hurts on 172 challenge updates. Of 2,736 decisions, 2,501 WAV updates leave challenge loss unchanged because the relevant model parameters do not change. For WAV minus BALD the descriptive 95% group-bootstrap intervals are [−.000501, −.000356] and [−.001695, −.000931]. Resample 38 validation geometry groups 5,000 times with seed 260402004, conditional on the same fitted model and targets. Neither interval measures variation across training seeds. Choice frequencies and gains depend on the synthetic generator and shared features. No claim about the paper follows from these numbers.

## Verify locally

Use Python 3.11.14 and `python -m pip install -r requirements.txt`. Run `python app.py` and open the local Gradio address. No external model, token or GPU is needed. Ignore the optional token field in the workflow editor. Gradio Workflow is a beta API pinned to 6.33.0.

- `python check.py` executes the schema-v2 graph with Gradio's WorkflowExecutor, two output subjects and the actual bound functions. The invalid board test intentionally produces a caught error. `python test_scoring.py` recomputes 18 updates label by label. `python graph.py` regenerates workflow.json.
- `python benchmark.py > benchmark.json` regenerates the report and benchmark.csv. The CSV contains every method, example and split. Data files match the standalone dataset. `boards.py` regenerates them with seed 260401985. The independent simulator and generation details are in the dataset repo.
- Local evidence includes [the executed canvas](proof/canvas.png), [desktop](proof/app.png), [mobile](proof/mobile.png) and [graph checks](proof/graph.log). Codex assisted the implementation and tests. Deployment and public access require separate verification.
