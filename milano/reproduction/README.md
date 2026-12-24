---
title: Milano · Coverage and exclusion
emoji: 🟠
colorFrom: green
colorTo: blue
sdk: static
app_file: index.html
pinned: false
license: mit
tags:
- neurips-2026
- arxiv:2605.13063
- reproducibility
- conditional-flow-matching
- simulation
---

# Milano coverage under a shared exclusion mask

[73 trajectory records](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-repro-2605.13063-milano-traces) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-repro-2605.13063-agent-trace)

An independent test of **Table 1, Milano single disc** in [Ergodic Trajectory Design by Learned Pushforward Maps](https://arxiv.org/pdf/2605.13063v1#page=7) by Aghazadeh et al. The [assigned claim](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/papers/blob/main/data/p/2605.13063.json) asks whether OT-CFM +NFZ covers the common target better than time-warp while placing fewer sampled points inside the disc.

**Verdict — inconclusive for the joint numerical claim.** OT-CFM +NFZ achieved higher coverage and fewer sampled violations in all three pairs under the released sampling rules. Only its coverage mean fell inside the predeclared tolerance. The analytical planner also avoided most violations when it received the same masked target, narrowing both printed gaps.

| Method | Metric | Paper, mean ± SD | Measured, mean ± SD | Measured − paper | Within band |
|---|---|---:|---:|---:|---|
| OT-CFM +NFZ | Coverage ρ | 0.865 ± 0.001 | 0.867099 ± 0.001680 | +0.002099 | Yes |
| OT-CFM +NFZ | Inside (%) | 0.011 ± 0.010 | 0.026247 ± 0.003712 | +0.015247 | No |
| Time-warp | Coverage ρ | 0.690 ± 0.04 | 0.795546 ± 0.015228 | +0.105546 | No |
| Time-warp | Inside (%) | 9.11 ± 1.4 | 0.700521 ± 0.170250 | −8.409479 | No |

Measured SDs use the population convention across three labels, as in the released evaluator. The last column applies the [registered comparison rule](PROTOCOL.md). For each metric its absolute mean discrepancy must be within one combined observed and reported SD, plus half a unit in the printed mean’s last place. This is a descriptive tolerance chosen for this study. The mean coverage gain was 0.071553 against a combined SD of 0.015320. The mean reduction was 0.674274 percentage points against a combined SD of 0.170290. With both paths limited to 64 excursions and 12,800 positions, the coverage ordering reversed slightly (0.786511 versus 0.795555). The lower sampled violation rate persisted (0.031250% versus 0.687500%).

[Open the interactive viewer](index.html) · [Full-precision results](results.json) · [Run logs including failures](logs/README.md) · [Rerun guide](REPRODUCE.md) · [Code and paper compared](provenance/PAPER-CODE.md)

### Two follow-up checks

**Which map did time-warp see?** With four exclusion zones, our implementation closely recovers the printed scores and 99.61% of the tested Figure 11 pixels when the planner sees those zones. With one zone, the closest match comes from planning without the exclusion. In both cases we hold the scoring mask fixed. [Compare the paths](four/index.html) · [Test design, counts and limitations](four/README.md)

**Which power does the table report?** The software offers three readings. On the four-zone time-warp paths its headline gives 555.3 W, close to the printed 555 W. Extending the trip at 30 m/s as described in Appendix N.4 gives 485.2 W. Four reported averages exceed a mathematical upper bound under that cap even with the software formula. [Compare all three readings](four/power/index.html) · [Check the bound](four/power/README.md)

Both checks are secondary. They do not recover the historical commands or change the assigned verdict. To verify all saved paths and calculations with NumPy, run `python -B four/verify_maps.py` after the main replay.

## Verify a result

For a fast offline check with Python 3.12 and NumPy 2.2.6, run `python reproduce.py replay`. It re-scores saved positions, checks run completeness and verifies [results.json](results.json) against recomputed values. Open [index.html](index.html) with its adjacent `site/` directory to explore maps, download coordinates, change the sample count or inspect coverage and the hit denominator. The viewer uses an independent [JavaScript scorer](site/score.js).

To repeat the complete experiment, start in a clean copy on a suitable machine. The [exact Linux lock](requirements.lock) targets x86-64 and CUDA 12.8. The default starts all three fits from scratch, including transport assignment.

```bash
python -m pip install -r requirements.lock
python reproduce.py
```

The experiment uses the original full batch and step count. It writes to a new run directory. The [entry point](reproduce.py) also supports reuse of the recorded assignment banks and a small checkpoint verification. [Actual execution and costs](provenance/COMPUTE.md) cover the CPU preparation, one L4 at a time, separate data audit and failed pilot exports. No account or network access is required for the offline experiment after installation.

## What was measured?

| Label | Method | Coverage ρ | Inside / all | Inside (%) | Outside square | Hit excursions |
|---:|---|---:|---:|---:|---:|---:|
| 21 | OT-CFM +NFZ | 0.864884 | 6 / 25,400 | 0.023622 | 82 | 3 / 127 |
| 21 | Time-warp | 0.797177 | 236 / 25,600 | 0.921875 | 0 | 26 / 64 |
| 42 | OT-CFM +NFZ | 0.868952 | 8 / 25,400 | 0.031496 | 88 | 4 / 127 |
| 42 | Time-warp | 0.813328 | 130 / 25,600 | 0.507812 | 0 | 18 / 64 |
| 63 | OT-CFM +NFZ | 0.867460 | 6 / 25,400 | 0.023622 | 62 | 3 / 127 |
| 63 | Time-warp | 0.776134 | 172 / 25,600 | 0.671875 | 0 | 24 / 64 |

Coverage is Pearson correlation over all 10,000 grid cells. Positions outside [−1,1]² are excluded from the histogram only. The achieved histogram is Gaussian-smoothed and normalized, including mass in target-zero cells. The disc test counts every sampled point at distance ≤ 0.10 from (0.19, 0.03), divided by **all** positions. A single learned hit is 0.003937%. Counts are more informative than rounded percentages at that scale.

No primary run achieved strict exclusion. The learned fits placed 6, 8 and 6 points inside the disc. A separate [post-hoc check](provenance/UNCERTAINTY.md#additional-queries-between-samples) found 7 further incursions at 34 deliberately selected points between recorded samples. The selection depends on the observed geometry. Those queries enter neither primary score.

The paired differences are descriptive. Training labels index initialization and minibatches for OT-CFM. Its evaluation directions use the same seed 42 across fits. Time-warp labels index independent angular draws. The common target is identical. The random streams differ. A repeated visit on the return leg does not add an independent observation. [Sampling and uncertainty](provenance/UNCERTAINTY.md) reports individual differences, descriptive intervals, 16 fresh angle draws per fit, an equal-excursion comparison and an alternative 50 × 50 evaluation.

## What changes the comparison?

**Which field went into the planner?** Both primary methods used [the masked target](data/target.npy). Its construction smooths a 100 × 100 activity grid, sets 73 sites strictly inside the disc to zero and renormalizes. In a separate diagnostic, hiding the mask from time-warp while keeping it in the scorer gives **ρ = 0.689418 ± 0.038968 and 9.104167 ± 1.347203% inside**. These are close to the printed comparator. In the seed-21 panel of Figure 10, 98.39% of selected foreground pixels away from the disc lie within three pixels of that diagnostic trajectory, versus 29.65% for the matched plan. [Other seeds, reverse overlaps, Tables 7 and 8, and code history](provenance/BASELINE.md) support an input discrepancy as a possible explanation. They cannot establish how the original runs were produced. The diagnostic has no role in the verdict.

**Which activity period?** The authors’ [released grid](data/milano_grid_corrected.npy) matches a five-channel November 2013 sum to numerical precision. Appendix F.4 describes November and December. An [audit of the original data](data/README.md) verified the 62 source files by name, size and Harvard Dataverse digest. Including December shifts 3.67% of normalized mass before masking. All primary runs use the deposited input. Only the analytical comparator was replanned on the two-month field.

**Which settings?** The organizer card predates the [author release](https://github.com/EhsanAghazadeh/uav_ot_cfm/tree/c3f104b2c6dd0ce262f0a01da4b6b843f0716124). Independent training follows its 12 × 256 SiLU model, 3,000 Adam updates with 2,048 pairs each and the selected λ = 5. We did not repeat the weight selection sweep. Time-warp uses the released analytical CDF construction with no fitted parameters. The released coupling uses normalized costs and ε = 0.05, a different stopping rule from Appendix F.2, and a 0.05 training margin beyond the scored radius. The primary evaluator uses the actual 100 × 100 grid despite Appendix F.3’s 50 × 50 description. The [method audit](provenance/PAPER-CODE.md) records the choices and their sources.

## Evidence and scope

* [Protocol](PROTOCOL.md) and [checksum](protocol.sha256) locked locally at 00:29:49 UTC on December 12, 2026 before fitting or scoring. [Primary code](src/experiment.py) · [independent scorer](src/score.py) · [reference compatibility check](logs/24-reference.log) · [checkpoint check](logs/25-checkpoint.log).
* [Learned-arm appendix and image checks](provenance/LEARNED-RESULTS.md), [geometric sensitivity](diagnostics/sensitivity.json) and [additional excursion controls](diagnostics/excursions.json) are separate from the decision. This offline simulation tests sampled occupancy on one static field. It does not establish continuous exclusion, a physical-system guarantee, an energy tradeoff, or performance on other settings.
* An independent dataset contains the measured paths, both fields, the 73-row index and a standalone NumPy verifier. The native research session is a separate privacy-reviewed dataset. The study identifies code and logging failures along with successful runs.

Code is [MIT licensed](LICENSE). The authors’ [notice](LICENSE-authors) accompanies the source references. Telecom Italia activity is [from BigDataChallenge contest](http://www.telecomitalia.com/tit/en/bigdatachallenge.html) via [Harvard Dataverse](https://doi.org/10.7910/DVN/EGZHFV) and [ODI Trento](http://theodi.fbk.eu/). Database material and derivatives carry the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [Attribution and data scope](data/README.md).
