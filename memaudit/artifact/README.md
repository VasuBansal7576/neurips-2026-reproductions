---
title: Afterwrite • Memory regression lab
emoji: 📬
colorFrom: yellow
colorTo: green
sdk: static
app_file: index.html
license: mit
pinned: false
short_description: Replay corrections and catch stale scheduled actions locally
tags:
- arxiv:2605.02199
- neurips-2026
- benchmark
- agent-memory
---
# Afterwrite

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-afterwrite-2605.02199) · [Correction benchmark](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/afterwrite-benchmark) · [Memory Post Office](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/memory-post-office) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/afterwrite-trace)

A local test bench for recurring tasks that read from a saved profile. When memory fills, can an old route silently become active again? Replay an annotated stream through a writer, inspect every decision, reduce a failure, or compare a real application's exported actions with what its saved records support. Everything runs locally in standard Python.

**Why this exists.** In the [MemAudit Figure 2](https://arxiv.org/abs/2605.02199v1) reproduction, a density writer at budget 16 retained both invalidations but neither replacement. A record that blocks an obsolete route, one that stores a usable replacement and a dispatcher that uses that replacement are three different things. Afterwrite scores each. It introduces an immutable profile, mutable overrides and scheduled actions. These are new assumptions. All published outcomes below come from scripted policies on synthetic events. No framework, hosted model or live dispatch service was exercised.

## New · Can you trust a quiet inbox?

[Try the two inboxes](corrections/index.html) · [Results and counterexample](corrections/README.md) · [Local integration](corrections/SCHEMA.md) · [Frozen protocol](corrections/PROTOCOL.md)

A recurring job stays active until cancelled. At the deadline, a stop might be in transit. The new four-job test scores the **same simulated action** against the customer's latest issued instruction and the latest instruction actually received. It charges the serialized bytes for versions, receipt bits and trays. Try the six-byte boundary case first.

```sh
python3.12 -B corrections/probe.py --case corrections/hidden-stop.json --policy priority
python3.12 -B corrections/run.py
```

Across 48 matched evaluation lineages at dispatch three, version checks prevented 1.229 inbox-stale actions per four jobs when two revisions were reversed. A receipt requirement prevented 26 sends after unseen cancellations but withheld the same 26 valid jobs under unchanged permission. Even a fresh receipt can be wrong when a second update is in transit. The two-message example demonstrates this separately. All 11 interventions, eight writers, negative controls, byte snapshots and paired intervals are included in this Space. The earlier datasets, budgets and verdict are unchanged.

## Start with a lost stop

[Open the local stream inspector](inspector.html) or choose **Inspect a stream** in the Space. A stop arrives before an old route. Step past the restart. Compare the route a last-arrival writer would use with the highest version actually delivered. Download the case and run it with the bounded policies.

[New paired restart study](revisions/README.md) · [Minimal counterexample](revisions/rollback.json) · [Repair cost](revisions/eviction.json)

Across 128 synthetic replay pairs, checking versions only while their records survived still produced 2.031 stale sends at budget eight. A six-entry version directory prevented stale actions and left two slots for three live routes. Its completion advantage over a simpler fixed subset was inconclusive. This separate model accepts delayed revisions and uses no profile fallback. The original chronological API still refuses out-of-order events.

## Quick start

Download the Space files. Use CPython 3.12.12 from the repository root. No package install or network access is needed.

```sh
python3.12 -B replay.py example.json --policy latest --slots 2
python3.12 -B replay.py example.json --policy guard --slots 2 --fail-stale
python3.12 -B replay.py example.json --plugin example_policy.py --slots 2
python3.12 -B replay.py example.json --policy latest --slots 2 --minimize
python3.12 -B score_export.py example.json snapshots.json --slots 2
```

[Example stream](example.json) · [Plugin](example_policy.py) · [Detailed replay](results/example-report.json) · [Observed-action fixture](snapshots.json) · [Scored fixture](results/snapshot-report.json) · [Reduced failure](failure.json)

At tick one, a two-slot latest-by-key writer knows the replacement folder and the cancellation. Two later goals evict both overrides. At tick two the dispatcher falls back to **two stale defaults**. The reducer deletes events until no one further deletion preserves a valid failing trace with original version labels. The base stays fixed. This is deletion minimal and may have a different stale key from the first failure. Use `--fail-stale` for a nonzero exit on stale or unknown sends. Also set your own completion floor before adopting a policy. Always doing nothing passes a stale-only check.

## Your own data or policy

[Integration guide](INTEGRATION.md) covers the event schema, a Python callback interface, and a language-independent export path for checkpoints and recorded tool calls. Only run plugins you trust. The callbacks run in the current Python process. Keep production data local. Use nonidentifying IDs and dry runs.

For every tick, score each known key once. The target is the last accepted route, or silence if revoked. A clock tick is the only trigger. No key or expected action is supplied at read time. Scores count actions rather than words or similarities. A wrong route on an active key and a send after revocation each count as one stale send. Unknown-key sends are reported separately. Silent cancellation is behaviorally correct even when the stop marker is missing.

## Run the original chronological and restart studies offline

```sh
python3.12 -B reproduce.py
```

Runs seven chronological tests, six recovery tests, the original development, test and long-stream studies, the new recovery study and example exports. It regenerates the results and the static explorer data. Before the recovery extension the two clean runs took 81 and 68 seconds on an Apple M4 with 16 GiB and macOS 26.2 arm64 while the reproduction ran alongside. [Environment](logs/environment.log) · [Full output](logs/clean.log) · [Clean comparison](logs/check-clean.log) · [Tests](test_replay.py) · [Export checks](test_export.py). An optional Dockerfile is supplied. The experiments ran natively.

## Did a guard help?

[Plan written before development](PROTOCOL.md) · [Generator](generate.py) · [Scoring](replay.py) · [All means](results/test_means.csv) · [Raw rows](results/test.csv.gz) · [Inputs](results/test.jsonl) · [Contrasts](results.json)

A profile contains eight old recurring routes. Each of two waves changes the same 2, 5 or 8 keys, with an independent 35% chance of revocation at each event. A later route can restore a revoked key. Four unrelated new goals arrive per wave first, last or randomly interleaved while preserving within-list order. Another condition has no extras. The latter isolates capacity pressure and also changes the number of tasks due. Budgets are 2/4/8/16 slots. A route costs one or two slots. A stop costs one and a combined record costs their sum. The shared base is immutable and outside the mutable budget. There is no free access to the history.

The **guard** coalesces repeated keys. While possible it protects every override of the original profile, evicting unrelated goals first. Before it would forget any original override, it disables fallback permanently. This state costs one slot. The writer can now discard explicit stops and use remaining slots for routes. **Closed** simply disables fallback for the entire experiment, a rule fixed in advance with no mutable bit.

The primary comparison uses the final tick, five changed originals, interleaved extras, four slots and one per route. All methods see the same 200 distinct primary streams from the historical test partition. There are 16 known keys per tick, averaging 14.32 active and 1.68 revoked. Each cell below is a mean count. “Markers” counts explicit latest invalidations on five changed keys. “Routes” counts latest saved replacement records on changed active keys. Neither includes a fallback.

| Policy | Correct sends ↑ | Stale sends ↓ | Missing active ↓ | Correct stops ↑ | Markers | Routes |
|---|---:|---:|---:|---:|---:|---:|
|Original profile|3.000|5.000|8.000|0|0|0|
|Silent|0|0|14.320|1.680|0|0|
|Append until full|4.745|4.245|6.725|0.285|0|0|
|FIFO|6.265|2.675|6.325|0.735|0.735|1.590|
|Latest by key|6.265|2.675|6.325|0.735|0.735|1.590|
|Stops first|5.330|2.115|6.885|1.670|1.670|1.215|
|Routes only|7.000|3.140|5.860|0|0|1.860|
|Mask changes|4.675|2.675|7.915|0.735|2.325|0|
|Joint|5.180|3.510|6.750|0.560|1.490|0.930|
|Protected|5.680|1.000|8.000|1.320|1.320|2.680|
|Closed|4.000|0|10.320|1.680|0|1.860|
|Guard|3.000|0|11.320|1.680|0|1.415|
|Guard with free bit|4.000|0|10.320|1.680|0|1.860|

**The free availability hypothesis fails.** Against latest, guard changes stale sends by −2.675 [−2.790, −2.560] and correct sends by −3.265 [−3.365, −3.160]. Against protected, the changes are −1 [−1, −1] and −2.680 [−2.810, −2.545]. Against closed it prevents no additional stale sends and loses exactly one successful task on every seed. Waiving the bit cost removes this one-task deficit here.

There is a structural reason. With five distinct changed defaults and four slots, any policy that relies on unmodified fallback for every absent key and uses only individual overrides must expose at least one obsolete default. Each override covers at most one key. Protected attains that one-error lower bound here. A global fallback switch changes the reader's behavior. Once charged for it, the guarded writer can store at most three unit routes.

**Pressure and chronology.** Moving the extra goals first, interleaving them or moving them last gives 1.000, 2.675 and 5.000 stale sends for latest. The same keys change in each case. With only two originals changed, interleaved extras and four slots, guard completes 9.275 tasks versus 4.000 for closed, both with zero stale sends. Across all 96 final-tick settings, guard completes more tasks than closed in 41, fewer in 49 and the same number in six. These counts describe the chosen grid. The settings reuse seeds. They are neither independent trials nor an estimate of deployment prevalence.

### Why the guard can still fail in a system

For every possible prefix in this model, either each changed default still has its latest override, or fallback is disabled. Before locking, each update replaces the record for that key and overflow removes only non-default keys. The first threatened loss of a default override sets the lock before dispatch. After locking, an update first deletes the prior route and only current routes can remain. A missing record therefore leads to silence. This induction also requires ordered inputs, atomic writes and a reader that honors the lock. Tests exhaust 1,296 length-four streams over two originals, six resource pairs and four ticks, checking actions against an independent target after every prefix.

An additional [long-stream plan](LONG.md) tests 100 new trajectories, seeds 8000–8099, 32 ticks, repeated changes and returns to a previous value. Each trajectory contributes its own mean. At four slots with unit routes, latest averages 3.868 stale sends. Guard has zero but completes 3.313 versus 3.588 for closed, a paired loss of 0.276 [0.219, 0.327]. Ignoring the lock with the **same writer** restores 4.584 stale sends per tick [4.486, 4.676]. This ablation breaks an assumption of the proof. [Long inputs](results/long.jsonl) · [Tick rows](results/long.csv.gz) · [Summary](results/long_summary.json) · [Code](longitudinal.py)

### Correction to the historical split description

The old test seeds were disjoint from development. Some complete event streams repeated. A new content audit found 2,305 distinct test streams among 2,400 inputs. Eighteen matched development, affecting 24 test rows, all two-change scenarios. The five-change primary estimate is unchanged when removing just those rows. Grouping whole seed families that share any stream and removing all development-linked components leaves 192 primary seeds. Guard minus latest changes from −2.675 to −2.682 stale and from −3.265 to −3.276 correct sends. Guard minus closed remains exactly −1 correct send. The original results remain available unchanged. Use the companion Afterwrite dataset’s grouped partitions for reuse. All released cases have been inspected or made public for reuse and do not constitute a fresh blind evaluation.

### Scope and inference

Development seeds 0–15 were separate. Historical test seeds 1000–1199 produced 2,400 input streams, 2,496 condition-by-tick cells and 499,200 scored rows. The additional transfer test contains 358,400 rows including the reader ablation. Bootstrap intervals use 5,000 paired seed resamples with replacement, indices 124 and 4874 after sorting, RNG 7193 for the main experiment and 431 for transfer. They quantify generator variability. Secondary comparisons are descriptive. The `positive` and `negative` fields in results.json mean positive and negative numerical differences even for metrics where less is preferable.

Full-key labels, recurring schedules, equal task importance and exact annotations simplify deployment. Versions are assumed causal. Reordering independent tasks is allowed. Late or missing messages, partial writes, races, learned extraction, relevance, action costs, concurrent users, privacy deletion and whether a particular framework actually consults fallback are outside the model. No claim of live-agent safety follows. An always-closed policy may be preferable under sustained pressure. Explicitly measure omission costs before choosing.

Original tool and synthetic data, developed with Codex. [MIT license](LICENSE). The conceptual starting point is Nishant Bhargava and Rodrigo Sobral Barrento, *MemAudit*, arXiv 2605.02199v1 (2026).
