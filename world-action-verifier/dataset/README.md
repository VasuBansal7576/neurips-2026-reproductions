---
pretty_name: Forkyard | Seven futures per MiniGrid board
license: mit
language:
- en
size_categories:
- 10K<n<100K
tags:
- arxiv:2604.01985
- neurips-2026
- active-learning
- counterfactuals
- synthetic
configs:
- config_name: default
  data_files:
  - split: train
    path: data/train.jsonl.gz
  - split: validation
    path: data/validation.jsonl.gz
  - split: test
    path: data/test.jsonl.gz
  - split: challenge
    path: data/challenge.jsonl.gz
dataset_info:
  features:
  - name: id
    dtype: string
  - name: group
    dtype: string
  - name: split
    dtype: string
  - name: board
    dtype: string
  - name: hand
    dtype: string
  - name: recorded
    dtype: int64
  - name: goal_event
    dtype: string
  - name: inferred
    dtype: int64
  - name: control
    dtype: bool
  - name: executed
    dtype: int64
  - name: changed
    dtype: bool
  - name: y0
    dtype: string
  - name: y1
    dtype: string
  - name: y2
    dtype: string
  - name: y3
    dtype: string
  - name: y4
    dtype: string
  - name: y5
    dtype: string
  - name: y6
    dtype: string
---

# Forkyard · Can two different actions teach the same lesson?

Each of **13,680 initial boards** has all seven independently checked successors. A policy records one action. A learned inverse proposes another. On the ordinary test split the actions differ on 893 of 1,197 non-control rows, but only 829 produce different visible outcomes. Those 64 exceptions matter when auditing a label source. Swap with an empty hand can look exactly like picking something up.

Use this dataset to test acquisition rules, measure redundant interventions or compare updates while holding a board fixed. [Run the experiment visually](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-workflow-forkyard-2604.01985) or [inspect the motivating paper reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-forkyard-2604.01985). This independent experiment uses new simulator states and newly trained small models. No author rows, checkpoints or model outputs are included.

## Try an action alias

From this repository, with Python 3.11.14 and the standard library, run the following.

```python
from boards import load, ACTIONS
r = next(r for r in load("test") if not r["control"]
         and r["recorded"] != r["inferred"] and not r["changed"])
print(r["id"], ACTIONS[r["recorded"]], ACTIONS[r["inferred"]])
assert r["y"+str(r["recorded"])] == r["y"+str(r["executed"])]
```

With Hugging Face Datasets use `load_dataset("Neurips-2026-MLIntern-Repro/neurips26-data-forkyard-2604.01985", split="challenge")`. Offline, `python validate.py` checks compressed hashes, regenerates all examples and independently grades **95,760** successors. `python validate.py --fail` substitutes the wrong turn and must exit nonzero. Run `python boards.py` in a fresh copy to rewrite the four files and hashes. Compressed bytes can differ across zlib builds.

## Reading a row

`board` contains the 16 interior cells in row-major order. The unprinted rim is wall. Dots are empty, > v < ^ point east, south, west and north. K, B and X are red key, ball and box. Lowercase means blue. The extra hand symbol is separate. Each y0–y6 is a successor board followed by the hand. In order, actions turn left, turn right, advance, pick up, drop, toggle and swap. Toggle recolors a key or ball and deposits cargo into a box. Box contents are invisible and never retrieved. Blocked moves do nothing. Identical tokens are interchangeable. Multiple objects of a kind are possible with cargo.

`recorded` comes from a stochastic policy biased toward feasible moves. The train-only conditional distribution over observed change types supplies one sampled `goal_event`. A classifier fitted on 200 train examples maps that event to the most frequent action, `inferred`. On every eighth board in each group, `control` forces `executed` to equal the record. Otherwise it equals the proposal. `changed` compares the two actual successors. The workflow draws 32 goals separately. It does not use this single proposal as its ranking.

**Blind evaluation** should pass only board and hand to an agent. Supply the same action menu to competing selectors. Keep successor columns and pair annotations in the scorer. The logged action is available to the replay comparator. Do not split individual successors. Avoid training on test or challenge examples. Train-set pair annotations are in-sample.

| Split | Layout groups | Boards | Identity controls | Other pairs | Actions differ | Outcomes differ |
|---|---:|---:|---:|---:|---:|---:|
| train | 114 | 8,208 | 1,026 | 7,182 | 5,465 | 5,121 |
| validation | 38 | 2,736 | 342 | 2,394 | 1,850 | 1,734 |
| test | 19 | 1,368 | 171 | 1,197 | 893 | 829 |
| challenge | 19 | 1,368 | 171 | 1,197 | 922 | 922 |

Each `group` is the lexicographically smallest sorted hexadecimal position set under all rotations and reflections, ignoring token identities. The four occupied interior squares must include adjacent squares. Shuffle the 190 eligible groups with seed 260401985 and allocate 6/2/1/1 per ten. Sample 72 distinct states per group with seed plus numeric group. IDs append the within-group index. The inverse uses seed plus 13. Goal draws use seed plus the hexadecimal ID without the dash. Challenge holds out **carrying a key while facing a box** everywhere else. The validator checks these constraints, disjoint orbits and unique initial board-plus-hand strings. Local contexts and successor states can recur. Resample groups, never individual actions.

## Scope and rights

Inspired by [World Action Verifier v2](https://arxiv.org/abs/2604.01985v2) and the public [MiniGrid implementation](https://github.com/world-action-verifier/wav_minigrid/tree/3c8c16ba14a4afbbdfb44fb8f9908b12973e9fa3). This is one-step synthetic data, with no people or behavioral records. Frequencies reflect the generator and its priors. It does not encode trajectory reachability, hidden box contents or general robot dynamics. MIT covers the original generator, independent checker and generated files only. Codex assisted development and testing. See DESIGN.md and counts.json.
