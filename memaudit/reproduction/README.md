---
title: MemAudit • Where corrections disappear
emoji: 🗂️
colorFrom: green
colorTo: yellow
sdk: static
app_file: index.html
pinned: false
license: mit
short_description: Recompute 4000 exact optima and inspect every Figure 2 writer
tags:
- arxiv:2605.02199
- neurips-2026
- reproducibility
---
# Where corrections disappear

[Afterwrite tool](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/afterwrite-lab) · [Correction benchmark](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/afterwrite-benchmark) · [Memory Post Office](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/memory-post-office) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/afterwrite-trace)

**Verified** for the fixed 500-seed synthetic sweep in [Bhargava & Barrento, MemAudit, arXiv 2605.02199v1](https://arxiv.org/abs/2605.02199v1), §4 p. 5 and Figure 2 p. 6. All four restricted means round to the printed values. Density-only preserves no invalidation on any of the 1,500 tight-budget trials. The result depends on which messages arrive first. A separate order test below quantifies that dependence.

[Assigned claim](https://neurips-2026-mlintern-repro-papers.static.hf.space/index.html#2605.02199) · [Local analysis plan](PROTOCOL.md) · [Machine-readable comparisons](results.json) · [Raw outcomes](results/outcomes.jsonl) · [Regenerated packages](results/packages.jsonl) · [Run log](logs/clean.log)

## Run offline

Download the Space files. From the repository root, use stock CPython 3.12.12, without optimization flags. No installation, API, training, model or network is needed.

```sh
python3.12 -B reproduce.py
```

This runs tests, rebuilds all inputs, solves both frontiers, replays the writers, checks the release, resamples the seeds and replaces the result files and plot. The full first sweep took 62 seconds on Apple M4, 16 GiB, macOS 26.2 arm64. Allow a few minutes. [Environment](logs/environment.log) · [Dockerfile](Dockerfile) · [First sweep](logs/02-sweep.log). Docker is optional and was not used. The button in the static Space separately enumerates 4,000 optima on the saved numerical inputs. The full Python run also checks the policies.

## Paper versus reproduction

Each number is a mean of 500 per-seed utility ratios. Higher is better. The numerator is the value of the selected store, the denominator is full exact OPT for the same package and budget. Invalidations and current replacements each have two possible units per package. They are separate measures, with partial credit allowed.

| Budget | Paper no-tombstone OPT | Reproduced | Difference | 95% bootstrap | Density-only | Density invalidations | GVT invalidations |
|---:|---:|---:|---:|---|---:|---:|---:|
|2|0.523|0.522619|−0.000381|0.517618–0.527226|0.263682|0|2|
|4|0.654|0.653923|−0.000077|0.650079–0.657264|0.349371|0|2|
|8|0.689|0.689101|+0.000101|0.687570–0.690605|0.361237|0|2|
|16|0.815|0.814757|−0.000243|0.814348–0.815147|0.651683|2|2|

Section 4 gives the tight-budget density range 0.264–0.361. Our unrounded endpoints differ from the printed endpoints by −0.000318 and +0.000237. It reports zero invalidations there and GVT mass 2.00 throughout, both matched exactly. No tight-budget restricted mean exceeds 0.9, no density mean exceeds 0.8 and no tight density store contains even partial invalidation evidence. None of the specified falsifiers fired.

![Rebuilt budget sweep showing near-optimal GVT, the restricted frontier, four other writers, exact OPT and seed bootstrap bands](results/figure2.svg)

[All 28 paper and code comparisons](COMPARISON.md) include pointwise intervals, differences and evidence masses. The six solid lines were also measured from the **original PDF** at the four x coordinates. The largest absolute distance between our means and these geometric estimates is under 0.00000014. That is a rendering check. Only the section text supplies the printed targets above. The paper does not print numerical intervals. Rebuilding the released percentile procedure gave the same endpoints as its code within 1e-10. Bands are very narrow at this scale.

## Identifying the correct experiment

The claim card said no source was found. A prior feasibility pilot located the [authors’ MIT release](https://github.com/nishant7309/memaudit-artifact-neurips26/tree/30ac39f10356213bca0c3309ef13b5bd2c99aff2). That pilot already matched the rounded numbers and explored 35 schedules. This is a source-informed independent reimplementation, with prior knowledge of those findings. Pilot code and pilot output never enter the computation.

- Follow the release’s [exact-small instructions](https://github.com/nishant7309/memaudit-artifact-neurips26/blob/30ac39f10356213bca0c3309ef13b5bd2c99aff2/REPRODUCIBILITY.md#exact-small-benchmark). The runner routes base to `evaluate.generate_synthetic_instance`. The similarly named `generator.generate_instance` builds a different package. We use 3 normal facts, 2 old preferences, 2 corrections, seeds 0–499, 25 candidates per seed. Mean total candidate cost is 81.534. Fractions .01, .02, .05, .10 and .20 round to 1, 2, 4, 8 and 16. We evaluate the four nondegenerate budgets in the task. Cost is the benchmark's integer charge, independent of actual string length.
- [New implementation](model.py) draws from an independent table of representations using the same Python RNG sequence. One hundredth of fidelity times one hundredth of weight equals one utility tick of 0.0001. The objective sums each weight times the clipped sum of its covered fractions. Old facts earn small positive historical credit. At most one choice per group is allowed. No-tombstone removes **both** tombstones and compound updates. Raw corrections and summaries can still partly encode invalidity.
- **Certificate.** A depth-first traversal branches on discard or one write from every experience. It prunes only when positive spending exceeds 16. Each leaf maps to exactly one store. It records the maximum at every exact spend and two-bit mask of validity types present. Maximizing over permitted masks and spends ≤ B is an upper bound by exhaustion. Every reported witness reaches that bound. Each certificate gives integer upper ticks, feasible leaf count and number of maximizing stores. Check with [experiment.py](experiment.py), [tests](test_model.py) or the independent [JavaScript search](check.js).
- **Cross-check.** [audit.py](audit.py) verifies [Git blob hashes](reference/pin.json) before importing the pinned subset. All 500 package records match field by field. It reruns the release’s branch-and-bound and writers and checks 14,000 rows, including feasibility, selected cost, utility, denominator, ratios and invalid/current/stale masses. All heuristic selections match. There were 187 alternative tied optimal ID sequences, saved alongside the new witnesses. A separate Node run checked all 4,000 values ([log](logs/05-js.log)). We did not rerun the paper's separate MILP audit.
- Density-only inserts the affordable item with the best positive marginal gain per cost **within each arrival**, without eviction. GVT sweeps zero and every affordable singleton density, admits by marginal density, then chooses highest raw marginal within the group. It selects the best completed run, preferring lower cost on ties. Fact-only and summary-only instead greedily search all remaining groups of that type. Recency scans raw spans backwards. These comparisons mix different information access. GVT uses oracle utility and a full-package grid.
- **Uncertainty.** Resample 500 seeds with replacement 1,000 times using Random(0), sharing draws across methods and budgets. Report sorted mean indices 24 and 975, zero-based, matching the release. These are pointwise intervals for variability across synthetic draws. The finite 500-seed means themselves are known. No population of users was sampled.

## Extension • when does density lose the correction?

Change only arrival order. Give each preference its own old-before-correction dependency. Leave the three facts unconstrained. Enumerating all 7! / 4 legal schedules yields the following counts **on every seed**. The optimum is unchanged because a store's feasibility and score do not depend on arrival. These are constructed schedules with equal weight for the diagnostic, without a model for real conversations.

| B | Neither | Just one | Both | Mean ratio over orders | Paired change from fixed order, 95% interval |
|---:|---:|---:|---:|---:|---|
|2|1260|0|0|0.13265|−0.13103 [−0.13379, −0.12800]|
|4|1140|0|120|0.23473|−0.11464 [−0.11687, −0.11237]|
|8|576|0|684|0.46371|+0.10247 [0.10097, 0.10403]|
|16|0|0|1260|0.65168|0 [0, 0]|

The pilot kept the three facts in order and both pairs in one chain. Its 31 of 35 favorable schedules at B=8 replicate. Relaxing those extra constraints lowers the share from 88.6% to 54.3%. Some legal schedules spend early slots on low-weight old preferences and do worse than the original. We average schedules **within seed** before paired resampling. Treating 2.52 million correlated schedule outcomes as independent would exaggerate precision.

**Why no single marker?** A normal fact’s atomic density is at least 0.5 and its summary at most (0.7 × 1.4 + 0.5 × 0.35)/3 = 0.385. Raw spans fare worse. Old preferences also favor two-slot facts. On corrections, marker density is at least 2, above the joint maximum 5/3 and every other alternative. Thus every non-correction costs two when accepted. A first accepted marker costs one, leaving an odd balance. Other facts cannot use its last slot, so the second marker fits too. For correction positions a < d, one-indexed, there are 12(a−1)(d−3) labeled schedules with those positions. Assign the two correction labels, choose distinct earlier originals and permute the three facts. Summing over a > B/2 counts zero-marker schedules, independently checked in [orders.py](orders.py). The second marker never encodes a replacement. Even at B=16 density spends 12, leaves four unused and records **zero** replacements.

[Schedule map](results/schedules.json) maps each order string to the pilot flag and four selection masks in budget order. Bit j selects group j, using its atomic fact or correction marker. Join these masks and budget to [per-seed store scores](results/order_outcomes.csv) to recover all schedules losslessly. General writer replay checks every order on seed 0 plus a rotating schedule subset on other seeds.

### Separate mechanisms

| Intervention, fixed chronology | B2 | B4 | B8 | B16 |
|---|---:|---:|---:|---:|
|Exact, remove only markers|0.523|0.683|1.000|1.000|
|Exact, remove only joint updates|1.000|0.851|0.784|0.815|
|Global greedy density|1.000|0.851|0.784|0.652|
|Threshold grid, then density|1.000|0.768|0.784|0.652|
|Value within group, no gate|0.264|0.349|0.352|0.374|
|GVT, gate then value|1.000|0.997|0.958|0.985|

At budget eight, removing markers alone costs nothing on these seeds. Combined updates account for the remaining frontier gain. A density gate recovers both invalidations but still no replacements at that budget. Switching its within-group choice to raw value raises mean replacement mass to 1.704. This isolates admission timing from how much of an admitted correction survives. None of these findings measures retrieval, tool use, a learned writer, or live-agent performance.

## Provenance

The public [claim](https://neurips-2026-mlintern-repro-papers.static.hf.space/index.html#2605.02199), [v1 PDF](https://arxiv.org/pdf/2605.02199v1) and [release](https://github.com/nishant7309/memaudit-artifact-neurips26/tree/30ac39f10356213bca0c3309ef13b5bd2c99aff2) define this target. [paper.json](paper.json) records input SHA-256s and vector coordinates. Optional [extraction check](extract_lines.py) takes the hashed v1 PDF as its argument and uses PyMuPDF 2.2. [JavaScript check](verify_browser.py) optionally uses Node 26.13.0. Neither is needed for the offline Python run. Dependencies for the primary experiment are entirely standard-library.

Independent implementation, analyses, figures and interface developed with Codex. The MIT-licensed release subset in [reference](reference/) retains [the authors’ notice](reference/LICENSE), also applicable to their package templates. New files use [MIT](LICENSE). No paper PDF is redistributed. The companion Afterwrite benchmark and Memory Post Office lesson are separate builds. The paper verification stands on its own.
