---
pretty_name: Afterwrite • Corrections under memory pressure
license: mit
language:
- en
tags:
- synthetic
- agent-memory
- arxiv:2605.02199
- neurips-2026
size_categories:
- 1K<n<10K
configs:
- config_name: streams
  default: true
  data_files:
  - split: development
    path: data/streams-development.jsonl
  - split: grouped
    path: data/streams-grouped.jsonl
  - split: transfer
    path: data/streams-transfer.jsonl
  - split: recovery
    path: data/streams-recovery.jsonl
- config_name: origins
  data_files:
  - split: development
    path: data/origins-development.jsonl
  - split: grouped
    path: data/origins-grouped.jsonl
  - split: transfer
    path: data/origins-transfer.jsonl
  - split: recovery
    path: data/origins-recovery.jsonl
- config_name: waves_scores
  data_files:
  - split: development
    path: data/scores-development.jsonl.gz
  - split: grouped
    path: data/scores-grouped.jsonl.gz
- config_name: transfer_scores
  data_files:
  - split: transfer
    path: data/scores-transfer.jsonl.gz
- config_name: recovery_scores
  data_files:
  - split: recovery
    path: data/scores-recovery.jsonl.gz
---
# Afterwrite

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-afterwrite-2605.02199) · [Afterwrite tool](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/afterwrite-lab) · [Memory Post Office](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/memory-post-office) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/afterwrite-trace)

**Which memory should survive a restart?** A stop at revision 2 arrives first. An old route at revision 1 turns up after the checkpoint. A dispatcher that trusts arrival order quietly undoes the stop. A version check also fails if the stop’s record disappears under storage pressure.

This original, synthetic benchmark contains **3,091 distinct event streams**, 3,204 source occurrences and 935,472 policy-tick measurements. Only the streams are cases. The measurements are repeated evaluations. It grew out of reproducing [MemAudit, Figure 2](https://arxiv.org/abs/2605.02199v1), where preserving an invalidation and saving the replacement were different outcomes. Here each clock tick also tests what a recurring automation would actually send. All policies are scripted. No human logs, model outputs, deployed agents or credentials are included.

## Start in one minute

Download [inspector.html](inspector.html) and open the file locally. No server or install is needed. Step back across the restart, then jump to the next older delivery. The inspector includes a tiny illustrative fixture, four matched recovery schedules, a two-wave history and a 32-tick example. Load any released streams JSONL file, navigate by line, and download the selected trace as a Python-ready fixture. The two views in this inspector are unlimited-memory diagnostic views.

With the repository downloaded and Python 3.12.12, inspect one paired case, export it and compare policies.

```sh
python3.12 -B load.py
python3.12 -B load.py --export > sample.json
python3.12 -B tools/recovery.py sample.json --policy resident --budget 8
python3.12 -B tools/recovery.py sample.json --policy directory --budget 8
python3.12 -B load.py --split development --seed 0 --changed 5 --arm mix --export > waves.json
python3.12 -B tools/replay.py waves.json --policy guard --slots 4
```

The CLI examples write local scratch files only when redirected. The standard-library loader validates the event schema and content digest. Use the recovery loader for delayed inputs. The chronological loader intentionally rejects them.

```python
from load import select, scores
row, trace = select("recovery", 20000, "replay")
for result in scores("recovery", row["stream_id"]):
    if (result["budget"], result["width"], result["tick"]) == (8, 1, 2):
        print(result["policy"], result["done"], result["stale"])
```

Alternatively, from a local clone use `datasets.load_dataset(".", "streams", split="grouped")`. No remote dataset scripts are needed. The metadata names five configurations. [Schema and joining](SCHEMA.md) · [Digest and overlap audit](audit.json) · [License](LICENSE) · [File hashes](SHA256SUMS)

## What is a split?

| Release split | Seeds | Connected groups | Source occurrences | Distinct streams | Score rows |
|---|---:|---:|---:|---:|---:|
| development |24|16|288|264|54,912|
| grouped |192|163|2,304|2,215|460,720|
| transfer |100|100|100|100|358,400|
| recovery |128|128|512|512|61,440|

- **development and grouped.** Eight original tasks with a shared, immutable fallback profile. Two waves of changes to 2, 5 or 8 jobs. A job can be revoked, restored or rerouted. Four new unrelated jobs per wave arrive first, last, interleaved, or are omitted. Two ticks. Thirteen writers, four capacities, two route prices. Missing an override can resurrect a stale profile value.
- **transfer.** Thirty-two ticks with repeated revisions, returns to an earlier route and up to four extra jobs. Fourteen policies including a reader that ignores the guard. Same accounting as the waves.
- **recovery.** Six initially empty subscriptions. Every job activates then stops. Three restore to a new route. Four schedules share the same latest intent at both ticks. Ordered, delayed, replayed and duplicate deliveries surround a simulated restart. Six policies, five capacities, two prices for versions. Different cost and truth rules from the older suites. Never pool these scores with the profile experiments.

All cases have been made available for inspection, including the examples. No private or future unseen test set is claimed. For downstream comparisons freeze decisions on development, keep whole groups together and document prior exposure. Use group-level resampling, with paired policy differences on matching streams. Systematic generation templates and some prefixes recur even across disjoint groups. No claim of human-population representativeness follows.

## Why the split changed

The original dev seeds 0–15 were disjoint from test seeds 1000–1199. That did **not** ensure different inputs. Hashing the whole base and ordered events, with all seed and condition labels removed, found the following.

| Original set | Rows | Distinct | Repeated beyond first |
|---|---:|---:|---:|
| Dev |192|192|0|
| Test |2,400|2,305|95|
| 32-tick, seeds 8000–8099 |100|100|0|
| Recovery, seeds 20000–20127 |512|512|0|

In test, 75 trace identities occur twice and 10 three times. Of the 85 repeated identities, 84 span seeds. **18 test identities also occur in dev**, accounting for 24 test rows. All are two-change cases, eight each in first, last and no-extra schedules. No other split pair shares an exact stream. The initial audit expectation came from a prior check. The included build recomputes it from content.

[build.py](build.py) connects seeds transitively when they share any complete stream. The component ID is its smallest seed. Every variant, policy and tick for a seed stays together. Components touching dev, including all variants of eight linked test seeds, are assigned to development. The grouped split contains the remaining historical test components. Separate suites use disjoint seed ranges and are also checked for overlaps. Each canonical stream appears once and every original occurrence remains in `origins`. The builder checks that each repeated stream generated the same score block before retaining a single copy. Joining through origins restores the original multiplicity. Deduplicating without this join estimates a different quantity.

### Did it affect the original comparison?

At the second tick with five changed originals, four slots, eight interleaved extras and unit routes, none of the 200 primary streams matched dev. The historical guard minus latest difference is −2.675 stale sends and −3.265 successes. Removing exactly 24 test rows leaves the primary result unchanged. Excluding **all** linked components leaves 192 primary seeds in 163 groups. The differences become −2.682 [−2.789, −2.571] and −3.276 [−3.385, −3.168]. Guard completes exactly one fewer task than closed under all three filters. These intervals resample connected groups 5,000 times with replacement and retain seed weighting, Random(7193), sorted indices 124 and 4874. The historical study used seed resampling. This is a retrospective sensitivity analysis.

## Recovery result and counterexample

At eight storage units and a one-unit version, after replay of obsolete messages, the arrival-only writer made 3.000 stale sends on average. Paying for versions but trusting arrival yielded 2.445. Checking only resident versions yielded 2.031, despite zero stale sends on its paired ordered controls. A six-entry version directory prevented every stale send and completed two of three active tasks. A conservative fixed subset completed 1.984 with zero stale sends. Their paired completion gap was +0.016 [−0.094, +0.125]. It does not establish a clear advantage. [Paired analysis](RECOVERY.md) · [Prospective design](PROTOCOL.md)

The smallest rollback requires two deliveries to the same key with conflicting revisions. Add a two-unit unrelated route between the stop and restart. With only two units, retaining the route evicts the one-unit stop. When the old route returns, a resident check has no remembered version. Three units repair that particular trace. The assumption of an intact serialized checkpoint and trusted per-key version counters is important. Real clock races, corrupt checkpoints, malicious senders and hidden user intent are outside scope.

## Reproduce or verify

```sh
python3.12 -B load.py --check
python3.12 -B regenerate.py
```

The first command checks canonical identities, group separation, provenance counts, evaluation keys, action totals and capacity constraints. The second regenerates every stream and policy measurement with a single local Python process at a time. It rewrites data, the split audit and the inspector, and executes checks. Allow a few minutes and a writable working copy. No installation, token, API, network or accelerator is required. [Original plan](tools/PROTOCOL.md) · [Transfer plan](tools/LONG.md) · [Generation log](logs/rerun.log) · [Integrity comparison](logs/diff.log).

The first local Hub parse failed because mixed JSON and CSV configurations caused the JSON builder to parse CSV. The corrected release uses JSON Lines throughout, gzipped for scores. [Failed parser log](logs/02-parser-failure.log) · [Offline parser retest](logs/parser2.log). The optional compatibility check used datasets 5.2.0, PyArrow 26.0.1 and huggingface_hub 2.7.0. The hosted Viewer has not been tested.

## Origin, rights and limits

This release was generated locally with Codex from original synthetic templates. There are no conversations, paper text, author package data or third-party datasets in the records. [MIT](LICENSE) covers these data and the accompanying tools. Conceptual source — Nishant Bhargava and Rodrigo Sobral Barrento, *MemAudit*, arXiv 2605.02199v1, 2026. MemAudit's verified reproduction and this extension answer different questions.

Use the dataset for regression tests, diagnostics and paired policy comparisons. Do not rank broad memory quality from sends alone. Always-silent policies make no stale sends. Track successful actions, wrong sends, omissions and retained evidence separately. Key and version labels are synthetic conveniences. Physical storage bytes, model extraction, retrieval quality, tool side effects and safety of production systems are not established.
