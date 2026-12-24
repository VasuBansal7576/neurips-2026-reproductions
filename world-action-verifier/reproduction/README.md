---
title: Forkyard • Which action taught the model?
emoji: 🧭
colorFrom: green
colorTo: indigo
sdk: static
app_file: index.html
license: mit
tags:
- arxiv:2604.01985
- neurips2026-repro
- active-learning
- minigrid
---

# Which action taught the world model?

[World Action Verifier v2](https://arxiv.org/abs/2604.01985v2) · [Assigned claim](https://neurips-2026-mlintern-repro-papers.static.hf.space/index.html#2604.01985) · [Workflow](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-workflow-forkyard-2604.01985) · [Open dataset](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-data-forkyard-2604.01985) · [Codex trace](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-trace-forkyard-2604.01985)

**Historical verdict · Inconclusive.** The assigned comparison is prediction error versus acquisition method in Figure 4 middle, page 7. Algorithm 1 executes the action inferred from an imagined future. The [assigned release](https://github.com/world-action-verifier/wav_minigrid/blob/3c8c16ba14a4afbbdfb44fb8f9908b12973e9fa3/src/wav_minigrid/al_utils.py#L922-L947) ranks examples using that action and then executes the recorded one. The branch discrepancy was known from an [earlier public effort](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-wav-2604.01985/blob/main/README.md). This study measures the difference with a matched intervention.

**Changing the executed action reversed the comparison with Random.** On the recovered test, recorded WAV scored **0.962** against Random's **1.233** after two rounds. Keeping the chosen indices and proposals fixed but executing those proposals raised loss to **9.864**. Letting acquisition adapt brought it down to **5.355**. The direction of both interventions held in all five seeds and on both tests. The close contest with Uncertainty depends on the test file. Recorded WAV trails it by 0.018 on the archive and leads it by 0.018 on the release. Both paired intervals include zero.

The [historical test recovered from Git](https://github.com/world-action-verifier/wav_minigrid/tree/3452f18f9bd75d424f64c183135da573ac05f48c/data) has the reported 10,368 rows. The [June maintainer correction](https://github.com/world-action-verifier/wav_minigrid/issues/1#issuecomment-4760601485) supports the balanced test and clarifies that final video training used 25,000 transitions. Across 46 commits only a 28,035-row exploration pool was recovered, against 28,273 in Table 2. No run manifest authenticates the plotting inputs, action path and historical seeds together. These are matched **reconstructions** under pinned release choices. None settles the original ranking under its exact historical conditions.

## Paper versus measured

Lower loss is better. Common base of 200 labeled transitions plus 100 acquisitions per round. The primary comparison is **round two** at 200 additional labels. All measurements are mean ± sample SD over five matched seeds. Archive and release columns rescore the *same* checkpoints. Last column averages rounds 1–5 within each seed first. Plot estimates use the local protocol's visual readings (about ±0.01 resolution) and map the paper's WAV bar to the adaptive branch specified by Algorithm 1. The separate [PDF coordinate check](figure_audit/README.md) reports more precise readings. No plot values are inferred for the extra arms.

| Strategy | Paper ≈ | Archive R2 | Δ vs plot | Release R2 | Release R1–5 |
|---|---:|---:|---:|---:|---:|
| Random | 1.86 | 1.233 ± 0.309 | -0.627 | 1.353 ± 0.332 | 1.220 ± 0.165 |
| Uncertainty | 1.55 | 0.944 ± 0.088 | -0.606 | 1.102 ± 0.063 | 1.027 ± 0.045 |
| Progress † | 1.5 | 1.241 ± 0.147 | -0.259 | 1.188 ± 0.136 | 0.978 ± 0.046 |
| WAV · inferred, adaptive | 1.32 | 5.355 ± 0.149 | +4.035 | 6.800 ± 0.160 | 6.393 ± 0.229 |
| Oracle † | 1.3 | 0.891 ± 0.033 | -0.409 | 0.982 ± 0.069 | 0.861 ± 0.046 |
| WAV · recorded | — | 0.962 ± 0.067 | — | 1.084 ± 0.096 | 0.924 ± 0.028 |
| WAV · inferred, fixed | — | 9.864 ± 0.991 | — | 14.265 ± 1.208 | 12.685 ± 1.331 |
| RLIR | — | 1.108 ± 0.149 | — | 1.293 ± 0.166 | 1.078 ± 0.115 |

† Oracle sees all remaining true outcomes to rank the largest errors. Progress sees true losses too, first ranking current errors and then the drop from an exponential moving average. Both and Uncertainty mix in 30% random selections. Uncertainty uses five dropout samples. Random is uniform. RLIR is the release's inverse-action loss comparator. Training counts match, access to unselected labels does not. Only training interactions count toward the reported budget.

![Round two comparison with explicitly separate vertical scales](results/fig4.svg)

## What changed when the move changed?

The recorded run supplies a list of indices and proposals each round. Fixed replay locks both, then executes the proposals. The adaptive run uses the proposals too, retraining its own models and choosing again. The comparison holds the world-model start, data order, training schedule and random streams fixed. All three paths end each round with identical Torch RNG states. Fixed and adaptive are identical through the first intervention. In round two alone, adaptive and recorded selections share **0 of 500** indices across the five seeds. Pool rows can represent repeated states.

Across the first two rounds, **454 of 1,000** logged actions differed from the proposal. Every disagreement changed the successor. Of the 454, 210 were logged toggles paired with proposed drops and 98 were the reverse. Fixed replay introduced 328 no-ops, including **all 116 toggles** and 212 of 228 drops. Every logged transition changed state. The adaptive path spent 728 of 1,000 labels on drops and none on toggles.

The gap is concentrated in **the hand**. The archive grid component rose from 0.048 to 0.057 in fixed replay. The weighted hand component rose from 0.914 to 9.806. On held-out toggles alone, the latter increased from 0.468 to 42.809. Action composition and no-op counts are exploratory diagnostics. They are consistent with missing useful examples of object transfer but do not identify a unique mechanism.

Each row below is the first mean minus the second. Positive values favor the second. Counts are the number of positive paired differences. Intervals are descriptive two-sided 95% t intervals with four degrees of freedom. They condition on these datasets and starting weights. Five paired seeds do not quantify uncertainty from new pretraining runs, layouts or testing populations. See the [dated local protocol](PROTOCOL.md) for the decision rule and prior knowledge. Neither source parity nor a falsification verdict follows from a nonzero gap.

| First minus second | Archive Δ [95% CI] | > 0 | Release Δ [95% CI] | > 0 |
|---|---:|---:|---:|---:|
| WAV · inferred, fixed − WAV · recorded | +8.902 [+7.690, +10.114] | 5/5 | +13.180 [+11.711, +14.649] | 5/5 |
| WAV · inferred, adaptive − WAV · recorded | +4.393 [+4.186, +4.600] | 5/5 | +5.715 [+5.492, +5.939] | 5/5 |
| WAV · inferred, fixed − WAV · inferred, adaptive | +4.509 [+3.284, +5.733] | 5/5 | +7.465 [+5.976, +8.954] | 5/5 |
| Random − WAV · inferred, adaptive | -4.122 [-4.523, -3.720] | 0/5 | -5.447 [-5.882, -5.011] | 0/5 |
| Uncertainty − WAV · inferred, adaptive | -4.411 [-4.618, -4.204] | 0/5 | -5.697 [-5.857, -5.538] | 0/5 |
| Progress † − WAV · inferred, adaptive | -4.114 [-4.402, -3.826] | 0/5 | -5.612 [-5.882, -5.342] | 0/5 |
| Oracle † − WAV · inferred, adaptive | -4.463 [-4.654, -4.273] | 0/5 | -5.817 [-5.979, -5.656] | 0/5 |
| Random − WAV · recorded | +0.271 [-0.105, +0.648] | 5/5 | +0.269 [-0.144, +0.682] | 4/5 |
| Uncertainty − WAV · recorded | -0.018 [-0.207, +0.171] | 2/5 | +0.018 [-0.119, +0.155] | 2/5 |
| Progress † − WAV · recorded | +0.279 [+0.095, +0.463] | 5/5 | +0.103 [-0.076, +0.282] | 3/5 |
| Oracle † − WAV · recorded | -0.070 [-0.165, +0.025] | 1/5 | -0.102 [-0.241, +0.036] | 1/5 |

## Exposure and sensitivity

5,043 of the 10,368 archive rows match a pool transition exactly, and 132 match a base example. Matching a candidate need not mean it was acquired. These deterministic transitions can recur across episodes. There is no master row mapping. The ledger counts test rows matching actual acquired transitions, separately from base exposure. Each ID is used at most once per run. Some acquisitions teach identical transitions.

| Archive R2 | Full | No exact base | Disjoint starts | Equal actions | Grid | Carry × 10 |
|---|---:|---:|---:|---:|---:|---:|
| Random | 1.233 | 1.249 | 1.066 | 1.231 | 0.038 | 1.196 |
| Uncertainty | 0.944 | 0.956 | 0.901 | 0.943 | 0.036 | 0.908 |
| Progress † | 1.241 | 1.256 | 1.190 | 1.231 | 0.048 | 1.193 |
| WAV · inferred, adaptive | 5.355 | 5.424 | 6.187 | 5.476 | 0.057 | 5.298 |
| Oracle † | 0.891 | 0.903 | 0.997 | 0.886 | 0.049 | 0.843 |
| WAV · recorded | 0.962 | 0.974 | 1.120 | 0.956 | 0.048 | 0.914 |
| WAV · inferred, fixed | 9.864 | 9.990 | 13.000 | 10.294 | 0.057 | 9.806 |
| RLIR | 1.108 | 1.122 | 1.266 | 1.124 | 0.037 | 1.071 |

“No exact base” keeps 10,236 archive rows. “Disjoint starts” keeps 5,211 rows whose initial grid and hand occur in neither base nor pool. Equal weighting averages the seven action means. These masks are used only for evaluation. The stricter current-video filter leaves the same rows in this audit. See [split history, checkpoint checks and limitations](HISTORY.md).

At round two, 160–204 archive test rows per seed match an acquired recorded-WAV label, versus 80–87 for adaptive WAV. Recorded WAV's 200 acquisitions represent only 106–124 distinct transitions per seed. On disjoint starts, recorded WAV's 1.120 trails Random's 1.066. The much larger cost of switching actions persists. Dropping the three base matches on the release yields 1.092 recorded, 14.364 fixed and 6.847 adaptive over 431 examples.

The all-round release mean tells a different story from round two. Recorded WAV averaged 0.924 against 1.027 for Uncertainty, 0.978 for Progress and 1.220 for Random. It still trailed the label-privileged Oracle (0.861). This is a release summary, outside the assigned endpoint.

## Reproduce it locally

Use Python 3.11.14. Install the dependencies once with `python -m pip install -r requirements.lock`. This lock captures the Apple Silicon CPU environment. The largest absolute difference between the independent score and release worker across all 240 snapshots was 4.09 × 10⁻⁷. Run from the repository root without Python optimization flags.

```bash
python reproduce.py
```

The default offline path validates 40 complete selection traces, 20,000 label events and 240 pairs of row-loss arrays. It recalculates the component and total means, checks worker agreement and pairing, and regenerates results.json, CSVs, the figure and interactive exhibit. The exclusions and subgroup scores use saved summaries from the original data pass. `python reproduce.py --fail` deliberately duplicates an index in memory and must exit nonzero with `broken label budget`. The offline replay does not retrain.

For a full fresh CPU run use **`python reproduce.py --fetch --full`**. It needs Git and public access to the author repository only for initial acquisition. Run `python reproduce.py --fetch` in advance to prepare the local cache. With that cache and the environment in place, `python reproduce.py --full` runs offline. It verifies 25 input hashes, checks physics, runs the release worker with instrumentation, trains all arms and scores every checkpoint. New results go to `.local/report`. Use a fresh, trusted cache directory with `--cache PATH` for independent reruns. Completed arm/seed pairs in an existing cache are reused. Keep the cache private, including checkpoints and downloaded author files. Use `python control.py .local` to check the optimized loader and analytic loss fixtures, and `python provenance.py .local` for historical source headers.

The [instrumented trainer](train.py) hooks the authors' worker without copying its code into the public package. It captures proposals at selection time, substitutes independently simulated labels for the two proposal arms and caches training samples before batching. A separate [numerical evaluator](evaluate.py) consumes just the current state and action. It uses float64 log-sum-exp to score object, color and state, sums the three cross-entropies and averages over 36 cells. It adds 10 times the sum of squared color and object ID residuals in the hand, then averages over rows. The legacy Test_MSE label obscures this mixed metric. [Independent physics](physics.py) matched all recorded pool rows and every one of 196,245 pool-state/action pairs under the authors' deposit oracle. Hidden box contents cannot be recovered.

**Compute and scope.** Apple M4, 16 GB shared memory, one CPU worker, seeds 52–56, five rounds, Adam 0.0001, batch 64, 300 world-model epochs per round, 50 inverse epochs for WAV variants and RLIR. Pretrained starts are shared. Model pretraining itself was not rerun. Acquisition and fine-tuning took **8.44 elapsed hours** summed over the 40 runs including slowdowns on a shared machine. CPU priority was lowered during the run. No GPU, Modal, paid compute or external inference services. Cross-platform and version differences can change samples and final weights. No equality with historical RNG draws is claimed.

## Audit trail and extensions

- [Raw measurements](results/scores.json), [per-seed losses and exposures](results/rounds.csv), [paired estimates](results/paired.csv), [action-specific checks](results/actions.csv), [choice overlap](results/disagreement.csv), [training transcript](logs/training.log), [independent evaluation](logs/evaluation.log) and [source inventory](inputs.json). In results/loss, each NPZ contains archive and release arrays in source row order, with unweighted grid and weighted hand columns stored as float32. The reported aggregation is float64. The results/traces files preserve indices, action choices, scores for WAV, SHA-256 successor fingerprints, no-op indicators and RNG hashes.
- [Post hoc consistency study](figure_audit/index.html) and [proof notes](figure_audit/README.md) from the coordinating research session. These are conditional constraints on two published drawings. They neither recover seed logs nor establish that any observation was dropped. Run `cd figure_audit && python -B -S verify.py` for its offline checks.
- Forkyard's synthetic Workflow and Open Artifact are independent demonstrations. They use new board groups and small categorical models. Their outcomes are excluded from this comparison.
- Codex assisted source recovery, code, data generation, testing, analysis and presentation. The logs retain failures, including a profiling filename collision, and redact private paths. External code and data remain with the original authors. The license in this repository applies to original contributions only.
