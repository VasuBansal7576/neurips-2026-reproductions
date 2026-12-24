---
pretty_name: LeaseBench — deadline policies and restart ledgers
license: mit
language:
  - en
size_categories:
  - 10K<n<100K
tags:
  - neurips-2026
  - arxiv:2605.06145
  - reinforcement-learning
  - evaluation
  - synthetic
  - langgraph
  - mastra
  - fault-injection
configs:
  - config_name: outcomes
    default: true
    data_files:
      - split: clear
        path: data/outcomes/clear.jsonl
      - split: heavy
        path: data/outcomes/heavy.jsonl
      - split: intermittent
        path: data/outcomes/intermittent.jsonl
  - config_name: conditions
    data_files:
      - split: clear
        path: data/conditions/clear.jsonl
      - split: heavy
        path: data/conditions/heavy.jsonl
      - split: intermittent
        path: data/conditions/intermittent.jsonl
  - config_name: adaptive
    data_files:
      - split: clear
        path: data/adaptive/clear.jsonl
      - split: heavy
        path: data/adaptive/heavy.jsonl
      - split: intermittent
        path: data/adaptive/intermittent.jsonl
  - config_name: deadline
    data_files:
      - split: clear
        path: data/deadline/clear.jsonl
      - split: heavy
        path: data/deadline/heavy.jsonl
      - split: intermittent
        path: data/deadline/intermittent.jsonl
  - config_name: restarts
    data_files:
      - split: audit
        path: data/restarts/audit.jsonl
  - config_name: revisions
    data_files:
      - split: audit
        path: data/revisions/audit.jsonl
  - config_name: attempts
    data_files:
      - split: audit
        path: data/attempts/audit.jsonl
  - config_name: effects
    data_files:
      - split: audit
        path: data/effects/audit.jsonl
  - config_name: logical
    data_files:
      - split: restart
        path: data/logical/restart.jsonl
  - config_name: replies
    data_files:
      - split: audit
        path: data/replies/audit.jsonl
  - config_name: matched_runs
    data_files:
      - split: audit
        path: data/matched_runs/audit.jsonl
  - config_name: dispatches
    data_files:
      - split: audit
        path: data/dispatches/audit.jsonl
---

# LeaseBench · Goal validity under interruption

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-leasebench-2605.06145) · [LeaseBench lab](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/leasebench-lab) · [River explainer](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/same-river-three-answers) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/leasebench-trace)

**A workflow can recover and still undo a correction.** Run `before_new`. The pending job for A stops. The user changes the destination to B. B commits first. On restart the version-key receiver writes A exactly once, overwriting B. With a transactional guard B survives. Both receivers earn the same first-hit score, 169/400. Only the guard passes the deadline.

Start with [the matched results](data/matched_runs/audit.jsonl), [dispatch records](data/dispatches/audit.jsonl) and [the fixed design](source/comparison/PROTOCOL.md). They cover LangGraph, Mastra and a small SQLite executor. The static tool Space adds a replay interface. This dataset also contains original exact policy evaluations and two earlier local LangGraph studies. All workflows were scripted. Use it to compare scheduling rules, test a receiver implementation or build a regression check. The [paper](https://arxiv.org/abs/2605.06145v2) motivated the distinction between discounted occupancy, first arrival and validity at a deadline. These workflow data are an independent extension. No paper measurements, personal messages, model outputs, external dispatches or agent session logs are included.

## Read a failure

From this dataset directory, use Python's standard library.

```python
from lease_data import rows

cases = [r for r in rows("matched_runs") if r["schedule"] == "before_new"
         and r["engine"] == "mastra" and r["policy"] in {"version", "guard"}]
for c in cases:
    log = [d["status"] for d in rows("dispatches") if d["case_id"] == c["case_id"]]
    print(c["policy"], log, c["validity"], c["OW"], c["ET"])
# version ['no_tx', 'committed', 'committed'] 0010 169/400 0
# guard   ['no_tx', 'committed', 'rejected']  0011 169/400 1
```

To compare objectives without choosing the most convenient continuation, give every first-hit maximizer the best handoff tie break.

```python
from fractions import Fraction
from statistics import mean
from lease_data import rows

saved = {r["cell"] for r in rows("conditions") if r["durable"]}
loss = [Fraction(r["best_tie_regret"]) for r in rows("outcomes")
        if r["cell"] in saved and r["policy"] == "OW"]
print(len(loss), round(100 * float(mean(loss)), 2))  # 432, 24.89 percentage points
```

With Hugging Face Datasets installed, `load_dataset(".", name="outcomes", split="heavy")` from a local copy reads one partition. See [viewer test](test_viewer.py) and [pinned viewer environment](viewer-requirements.txt). The data files are plain JSON Lines. The dependency-free [loader](lease_data.py) verifies file digest, schema and cardinality. Exact rationals are reduced strings including integer strings. Read them with `fractions.Fraction`.

## Twelve linked tables

| Configuration | Rows | Unit and key |
|---|---:|---|
| conditions | 864 | One finite environment per `cell` |
| outcomes | 5,184 | One `cell, policy` pair, six per environment |
| adaptive | 2,592 | One `cell, error` pair, three assumed block rates before clipping |
| deadline | 864 | One `cell, policy` pair, paired surprise-shortening arms for H=6 |
| restarts | 16 | One original restart `case_id`, prefix r- |
| revisions | 21 | One interrupted-instruction `case_id`, prefix v- |
| attempts | 62 | One receiver transaction per `case_id, attempt` including reuse and rejection |
| effects | 45 | One actual commit per `case_id, receipt` |
| logical | 64 | Four workflow events per original restart, keyed by `case_id, t` |
| replies | 33 | Replies observed by the graph in revision cases, keyed by `case_id, attempt` |
| matched_runs | 117 | One `engine, policy, schedule` branch, `case_id` prefix m- |
| dispatches | 279 | One issued dispatch per matched `case_id, tick`, including interrupted attempts |

**10,141 linked rows** comprise 9,745 previous rows and 396 new rows. The 864 simulated environments, 37 earlier recovery cases and 117 matched continuations are different units. Rows within them are dependent. The viewer defaults to `outcomes`. The twelve configurations and 20 JSONL partitions appear in the card metadata. [Field types](schemas.json) · [Counts and repeat audit](stats.json) · [Field definitions](SCHEMA.md).

### Splits, repeats and leakage

All simulations were examined during development. There is **no unseen test set**. The descriptive partitions are `clear` (h=0), `intermittent` (h=1/4) and `heavy` (h=1/2). Split membership is defined by the condition, before joining policies. Each partition contains 288 cells, 1,728 primary policy rows, 864 adaptive rows and 288 deadline pairs. Each contains complete comparisons across budget, horizon, lease, storage, revision risk, key and discount. Recovery experiments are kept intact in `audit`, with original tick logs named `restart` in the logical configuration. Keep every record belonging to a case together. Match synthetic tables only by `cell` and workflow evidence only by `case_id` plus within-case IDs.

There are no duplicate full rows within a table. Removing the cell and policy labels gives 1,401 distinct primary eight-score vectors. The other 3,783 rows repeat vectors. These repetitions are meaningful, for example a storage switch cannot affect an uninterrupted job. Counts of distinct vectors are 309, 563 and 529 in clear, intermittent and heavy. Zero full score vectors cross the three partitions. A single score or subset can coincide. Without `case_id` there are 16 unique attempt records, 9 unique effect records, 6 unique original tick records and 15 unique revision reply records. These repeated structures are retained to keep the join and controls intact.

The new study has **18 distinct killed prefixes** plus nine clean starts. A prefix is shared by all continuations of one executor, receiver and cut. Each before cut has seven continuations and each after cut has five. All are in `audit`. Keep `prefix_id` together and match executors and policies by `schedule`. There are 29 distinct complete receiver ledgers, with 88 repeated occurrences across the 117 continuations. The 279 dispatch rows have 32 distinct patterns after removing `case_id`. Some schedules deliberately revisit examples in the two earlier studies. No train or test boundary is asserted between studies. The counts describe a designed experiment, with no implied independent trials or production frequencies.

The tables expose optimal scores, policy identities, outcome labels and receipt histories. Do not feed those columns to an agent as pre-decision features. For a blinded extension, generate new dynamics and sealed outcomes, freeze policies first, and group related interventions before partitioning. A row-wise random split here would conflate related outcomes with independent cases.

## What the results mean

- In 432 durable cells the deadline optimum exceeds even the most favorable first-hit and occupancy optima by **24.89 and 28.14 percentage points** on average. These are exact equal-weight design contrasts rounded for display. No sampling intervals apply. The adaptive rule is exploratory and the same grid was used to design and assess it.
- All 12 deliberate exits in the original 16-case test reproduced the uninterrupted logical history. Two unprotected post-commit retries produced duplicate physical effects. A logical replay cannot establish exactly-once delivery.
- In the 21-case revision study, nine unchanged controls passed. Each receiver has four revised cases. Sharing one report key suppressed three valid replacements. Giving each version its own key admitted two stale writes. One was masked by a later correct write. An active-version check inside the receiver transaction avoided both failures in all four. No claim is made about parallel races, unseen failures or a framework defect.
- In the new [matched experiment](source/comparison/results.json), all three executors produced the same receiver ledger in each of 39 matched settings. Per executor, the unprotected receiver passed 2 of 11 core schedules, a version key passed 7 and a transactional guard passed 11. The version key allowed four stale commits including two overwrites despite zero duplicate versions. In two additional one-slot cases per policy, retrying the old request missed B even with the guard. Scheduling B instead succeeded and left A pending. No SDK ranking follows. The same application receiver and scripted schedule were used everywhere.
- For the specific 18 stale restores, the operator explicitly replaced workflow storage with the older backup. This removed the new job from workflow storage while the external receipt survived. Compare `before_restore` with `before_new` and `after_restore` with `after_new`. These pairs isolate the injected rollback. The two missing-checkpoint and retained-checkpoint branches have the same ledger within each pair.

![All thirteen matched schedules and physical outcomes](source/comparison/matrix.svg)

The [matrix generator](source/comparison/matrix.py) reconstructs the figure from the audited histories. Run `python3 -B source/comparison/matrix.py` to verify the SVG or add `--write` to recreate it.

### Reproduce and audit

**One offline command** from the dataset root, `python3 -B build.py --solve`, regenerates all viewer records. It recomputes the exact simulation in a temporary directory, checks it against the frozen inputs, verifies the raw receiver histories, and materializes the JSONL and metadata. `python3 -B build.py` skips the simulation recomputation and imports the same hash-checked snapshots. `python3 -B test_data.py -v` checks the release manifest, group boundaries, complete factorial coverage, optimal ties, joins and corrupted-input controls. Checksums detect changed bytes, not authorship. [All release file hashes except the manifest itself](SHA256SUMS) · [Frozen input hashes](SOURCE.sha256).

To repeat actual process terminations use CPython 3.12.12, SQLite 3.50.4 and the [pinned graph packages](source/restart/requirements.txt) in a dedicated environment. After installation run `python -B build.py --graphs`. The two experiments run in disposable copies. They must match the recorded JSON including environment fields exactly. Use `--solve --graphs` together for both. A cold dependency install needs public package access. No hosted computation, model inference or API secrets are used.

For the new matched extension, `python3 -B source/comparison/audit.py --suite source/comparison/records` validates all 117 continuations against an independently specified operation table. To generate fresh native workflows, follow the [matched rerun instructions](source/comparison/README.md). These optional process tests are separate from rebuilding the viewer and from the assigned paper verification.

## Sources and rights

Release 3, 12 December 2026. The research used local Apple M4 CPU execution with 16 GiB shared memory. The reference simulation used CPython 3.9.6. Scripted workflow runs used LangGraph 1.3.2 with langgraph-checkpoint-sqlite 3.2.0. The matched study also used Mastra core 1.89.0 with libSQL adapter 1.34.0, Node 26.13.0 and a minimal SQLite implementation. The code and original synthetic data are released under [MIT](LICENSE). The paper and external packages retain their own rights. No third-party SDK code is bundled. See [dependency notices](source/comparison/README.md). Cite Alireza Modirshanechi, Benjamin Eysenbach, Peter Dayan and Eric Schulz, [*Unifying Goal-Conditioned RL and Unsupervised Skill Learning via Control-Maximization*, v2](https://arxiv.org/abs/2605.06145v2), Section 4 and Appendix D.1, for the motivating objectives. Cite LeaseBench and the dataset revision for the workflow data. Built with Codex.

Original design records and source evidence are bundled for independent inspection. [Simulation](source/PROTOCOL.md) · [adaptive follow-up](source/FOLLOWUP.md) · [initial process experiment](source/restart/PROTOCOL.md) · [revision protocol](source/revisions/PROTOCOL.md) · [first restart records](source/restart/result.json) · [revision records](source/revisions/results.json). The initial simulation and graph fixtures were already development examples when packaging began. No out-of-sample or human-usability evidence is claimed.
