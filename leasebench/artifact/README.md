---
title: LeaseBench
emoji: ⏱️
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
pinned: false
license: mit
short_description: Replay stale writes in LangGraph, Mastra and SQLite
tags:
  - neurips-2026
  - arxiv:2605.06145
  - reinforcement-learning
  - evaluation
  - langgraph
  - mastra
---

# LeaseBench · Can a retry undo a correction?

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-leasebench-2605.06145) · [LeaseBench dataset](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/leasebench-benchmark) · [River explainer](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/same-river-three-answers) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/leasebench-trace)

**The new destination was written exactly once. The old destination was written exactly once. The report still ended up at the old destination.**

Open [the recovery lab](index.html#matched) and press **Resume A**. Both workers have the same pending job. One receiver uses a key per immutable instruction. The other also checks the active instruction in the write transaction. Inspect the receipt sequence, toggle an executor, or give the system just one remaining dispatch slot.

[Failure JSON](comparison/fixtures/minimal-version-before_new.json) · [Guarded JSON](comparison/fixtures/minimal-guard-before_new.json) · [Bring your own log](comparison/LEDGER.md) · [Exact results](comparison/results.json) · [Download CSV](comparison/matched_runs.csv) · [Full design and commands](comparison/README.md)

## Try it in one command

From the tool root, use the Python standard library on a POSIX host.

```sh
python3 -B comparison/replay.py
```

This intentionally kills two local worker processes at a controlled boundary, restarts them from SQLite and verifies the failure and its guarded control. No report leaves the machine. Add `--restore` to roll the workflow database back after the correction commits. Add `--recorded --engine mastra` for recorded Mastra evidence with no SDK install.

To fail a CI check on an unsafe log, run `python3 -B comparison/ledger.py comparison/fixtures/minimal-version-before_new.json`. The supplied failure returns **1**, the guarded case returns **0**, malformed evidence returns **2**. For verification of the complete expected matrix, run `python3 -B comparison/audit.py --suite comparison/records`. A suite pass includes the intended negative controls.

## What the local experiment shows

Three scripted implementations used real checkpoints with LangGraph 1.3.2, Mastra core 1.89.0 and a minimal durable SQLite executor. A shared receiver simulated all external effects. No live services, LLM agents or human choices were evaluated.

| Application logic | Safe schedules per executor | Repeated versions | Stale commits | Overwrites of a valid correction |
|---|---:|---:|---:|---:|
| Unconditional write | 2/11 | 5 | 8 | 4 |
| Version key | 7/11 | 0 | 4 | 2 |
| Version key with transactional authority check | 11/11 | 0 | 0 | 0 |

Counts are schedules exhibiting each event. The core includes 11 schedules. Two additional one-slot schedules expose a limit. Retrying stale A spends the final slot even when the guard rejects it. Giving the slot to B delivers the correction and leaves A pending. Both facts matter if the service keeps running tomorrow.

Each executor produced the same physical ledger for each of the 39 receiver and schedule combinations. The 117 records branch from 18 real process kills plus nine clean starts. They are dependent counterfactuals. The SDKs are responsible for the persisted step and input. The receiver policies, forced rollback, retries and budget are controlled by the application. [Default recovery observations and limitations](comparison/EVIDENCE.md) · [All dispatches](comparison/dispatches.csv).

![Receiver outcomes on all 13 schedules under three policies](comparison/matrix.svg)

Open the [all-schedule table](index.html#match-matrix) to replay any row. The [figure generator](comparison/matrix.py) checks every displayed outcome against all three executor records.

**A worker-side permission check can also go stale.** Run `python3 -B comparison/atomicity.py` to place a withdrawal between a check and a write. This [separate two-connection test](comparison/ATOMICITY.md) shows both what a transaction fixes and why an already committed effect can survive withdrawal.

## From the proof to an engineering check

The assigned finite construction from [Modirshanechi et al., Proposition 4.1](https://arxiv.org/abs/2605.06145v2) separates three optimal policies for occupancy, an exact deadline and a discounted first hit. The reproduction verifies the organizer's absorbing fixture exactly. This tool asks what those goals measure when a valid result can be lost.

In the opening example, four post-transition observations change from `0010` to `0011` with the guard. The first-hit score stays 169/400. Deadline validity goes from 0 to 1. Discounted occupancy goes from 1183/8000 to 169/400. A different order ends at B while concealing a stale write. The [path calculation](comparison/README.md) and side-effect ledger answer different questions. The four-tick tests are original extensions and carry no weight in the paper verdict.

The [policy lab](index.html#grid) has **864 exact simulations** with tight budgets, expiring receipts, interruptions, lost evidence and goal revisions. Import normalized actions, compare six policies and an exploratory rule, or supply your own scheduler in Python. The separate benchmark dataset also contains paired outcomes, optimal tie ranges, deadline changes, calibration stress and recorded workflow histories. The required research-session trace belongs to a different dataset.

## Earlier pending-instruction study

**Compare [the failing ledger](revisions/fixtures/before_new_first_version.json) with [the passing ledger](revisions/fixtures/before_new_first_guarded.json).** A report was going to A. The process stopped, the user changed the destination to B, and B committed before the old workflow resumed. Each version was delivered at most once. The older request still overwrote B.

Run these commands separately from the tool root. The failing fixture returns 1. The guarded fixture returns 0. Invalid evidence returns 2.

```sh
python3 -B revisions/audit.py revisions/fixtures/before_new_first_version.json
python3 -B revisions/audit.py revisions/fixtures/before_new_first_guarded.json
```

Use [the general CI ledger check](revisions/check_log.py) for your own ordered receiver records. It supports more than two instruction versions. [Normalization and exit codes](revisions/README.md).

The [21-case recovery suite](revisions/README.md) crosses the exit point, arrival order and receiver policy. A key shared across revisions suppressed three of four valid changes. A key per version accepted all four changes but let stale writes through in two of four revised cases. A receiver that checked the active version within its write transaction passed all four. The nine unchanged controls passed. These are deterministic local LangGraph runs. [Importable fixtures](revisions/results.json) · [Independent validator](revisions/audit.py) · [Run log](revisions/run.log).

## Test a restart after a committed side effect

In [16 local LangGraph cases](restart/README.md), all 12 forced exits resumed with the same logical events as their uninterrupted controls. The external receiver still recorded two duplicate cases. Both involved a crash after commit but before the graph saved the acknowledgment. A stable ID plus receiver-side deduplication prevented both. Sending before the lease could cover handoff still failed in all eight eager cases.

Use the [ledger auditor](restart/audit_receipts.py) with the [duplicate example](restart/duplicate.json) to test exactly this failure mode. It needs only the standard library. The [recorded results](restart/result.json) include each attempt and commit. The optional process-level rerun uses [separately pinned dependencies](restart/requirements.txt). The core 864-condition study remains a simulation.

## Run the policy simulator

Open `index.html` locally or run the following from a copy of this directory with CPython 3.9.6, the reference interpreter.

```sh
python3 leasebench.py case.json --trace events.json
python3 leasebench.py case.json --policy eager
python3 leasebench.py case.json --policy adaptive
python3 -m unittest -v
python3 build_grid.py
```

The last command regenerates the local score table `grid.js`. Python returns exact rational strings. The page rounds that table and independently plans trace actions using floating point. Use Python as the reference, including for strict JSON validation. Paste only scrubbed normalized events. To avoid hosted page telemetry open a local copy.

**Example.** In [case 615](case.json), an accepted send at tick 3 expires after tick 4. An interruption has already occurred. The evidence survived. A version change can still arrive before tick 4. Even before knowing the future, sending at 3 offers 33/128 probability of a valid result at 6 under optimal continuation. Waiting offers 2121/2560. A successful send looks good at tick 3 and costs 1461/2560 in conditional handoff probability. See the [events](events.json) and [full replay](replay.json).

For the eager policy across **all** histories of this case, ever accepted is 76521/81920, handoff is 5523/40960 and regret is 22719/32768. The largest contribution comes from sending prepared evidence at tick 2, an observation reached with probability 9/16. Waiting then improves the conditional value by 1461/2560, contributing 13149/40960 to total regret. See [ranked decisions](diagnosis.json).

## Test your policy

```python
from leasebench import Case, Planner, forward, legal, load_json

case = Case.load(load_json("case.json"))
oracle = Planner(case)

def schedule(t, s):
    # An example deployment rule with a fixed two-tick reserve.
    if s.life or "send" not in legal(case, s):
        return "wait"
    if t < case.H - 1:
        return "wait"
    return "send"

audit = forward(case, schedule, oracle)
print(audit["metrics"], audit["regret"])
print(audit["decisions"][:2])
```

Supply a pure callback of tick and observed state. It is called only when unblocked. Do not call actual tools from a callback. The evaluator revisits states and combines equivalent histories. Stateful, stochastic or hidden-history policies require a richer state or a different evaluator. Input JSON never executes callbacks.

For each reachable unblocked observation, Q is the probability of current validity at H after one specified action followed by optimal choices. The local loss is max Q minus the chosen Q. Taking expectations over transitions telescopes the optimal value differences. Consequently **sum of reach × loss = optimal handoff probability − policy handoff probability**. The evaluator checks that identity exactly. Independent decisions on a single observed path have no such guarantee. A trace is a diagnostic, not an estimate of your policy's success rate.

## Instrument a durable workflow

At a Mastra step boundary or a LangGraph node boundary, emit the following fields from the application and external receipt ledger. Use a fixed service window to define one tick. Keep the wall-clock tick and consumed budget outside retryable node state. Record blocked windows explicitly. Collapse only events that fit the one-action model. Avoid inferring success from a node returning normally.

| Normalized field | Record from the application |
|---|---|
| `t` | Integer 1 through H, contiguous, including skipped opportunities |
| `revision` | Boolean for an observed goal-version change before this action |
| `blocked` | Boolean for an unavailable tick, which forces wait |
| `action` | `collect` prepares evidence, `send` attempts a side effect, `wait` does neither |
| `accepted` | Boolean from the external service confirming a fresh accepted delivery during this tick |

Provide a JSON array with exactly these keys per row, as in `events.json`. Strip user identifiers, payloads, tokens, addresses and raw prompts. Resolve ambiguous commits in the external ledger first. An unknown commit is not a rejection. Do not apply the model if an attempt can remain unresolved across ticks or the receipt ledger cannot be recovered.

## Model contract

`case.json` requires all nine fields. H, B, L and revision are integers in [1,24]. Use small horizons for interactive work. The grid uses H of 4 or 6. h, d and gamma are rational **strings** in [0,1]. durable and key are booleans. If revision exceeds H no revision occurs.

1. At the start of `revision`, the goal version changes with probability d, clearing evidence, lease and version lock. An independent interruption with probability h can then block the tick. Evidence survives a block iff durable. External effects, counters and time always survive.
2. `budget` starts at B. Wait is free. Collect costs one token and sets `ready`. Recollecting while ready is disallowed. A send costs one token and consumes readiness, succeeding with probability 9/10 if ready or 1/2 otherwise. Random outcomes are independent conditional on state and action. No early termination.
3. An acceptance is valid for L ticks including this one. `life` at decision time counts valid ticks remaining including now. A failed renewal preserves the prior expiry. `accepted` in policy state means any prior acceptance on this version, unlike the per-event flag. When key is true further sends for this version are disallowed even after expiry. Attempts after a known rejection remain legal. A lock is an abstraction of a service contract.
4. `hit` remembers any acceptance even across revisions. `repeat` remembers multiple successful sends on any single version, including intentional renewal. ET measures current validity after tick H. OW scores the first hit at t by gamma^(t−1). Occupancy weights every valid tick by gamma^(t−1) divided by the sum of those weights. `tokens` is expected work. All other displayed outcome columns are probabilities. The synthetic input has no private data.

The ET, OW and occupancy planners know the model and minimize work on ties, then prefer wait, collect, send. `Planner.score` additionally reports the least and greatest handoff probabilities across all primary ties. Fast sends on opportunity. Eager prepares first if two ticks and tokens remain. Gate permits preparation but waits to send until the expiry can cover H. Each of these rules skips valid and locked deliveries.

Adaptive is an exploratory modification of gate. With two ticks left, a lease of at least two, no further revision, an available unprepared send and two tokens, try sending twice if the estimated block rate exceeds 3/13. Compare .5 + .25(1−h) for retrying with .9(1−h) for preparation. The page and CLI use the true h. Pass your own estimate via `adaptive(case, estimate)` to stress calibration. With true rates the switch improves 576 grid cases and ties in 288. Adding ¼ to the estimate and clipping causes 56 losses against gate, up to 15 percentage points. No claim of optimality outside the stated comparison.

## Reuse and limits

MIT for the original code and synthetic data. Built with Codex. This model abstracts delivery, evidence and interruption into single ticks. It does not price side effects, simulate communication delays, infer causal effects from external traces or guarantee exactly-once execution. Calibrate the model separately before using it to inform a production decision. The companion reproduction is **One goal, three optimal policies**, arXiv 2605.06145v2.

