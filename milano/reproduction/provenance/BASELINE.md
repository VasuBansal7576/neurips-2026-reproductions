# Why does the comparator move?

The registered comparison gives the time-warp planner the same masked field used by OT-CFM +NFZ. That produces materially higher coverage and fewer hits than the baseline printed in [v1, Table 1](https://arxiv.org/pdf/2605.13063v1#page=7). This note tests whether different information at planning and evaluation could explain the gap.

## One change, same draw

The input switch affects how much time the analytical curve spends near the disc. The scoring switch changes the target used for correlation. The test of whether a point lies inside the disc is identical in all four cells. Each row below covers labels 21, 42 and 63. SD is the population SD across labels. One analytical plan yields the two scoring rows.

| Planning input | Scoring field | Coverage ρ | Inside (%) |
|---|---|---:|---:|
| Masked | Masked, primary | 0.795546 ± 0.015228 | 0.700521 ± 0.170250 |
| Masked | Unmasked | 0.713236 ± 0.013147 | 0.700521 ± 0.170250 |
| Unmasked | Masked | 0.689418 ± 0.038968 | 9.104167 ± 1.347203 |
| Unmasked | Unmasked | 0.857470 ± 0.015362 | 9.104167 ± 1.347203 |
| Paper Table 1 | Single disc | 0.690 ± 0.04 | 9.11 ± 1.4 |

Holding the scoring field fixed at masked, giving the planner the disc increases ρ by 0.106128 and lowers the inside percentage by 8.403646 points. With unmasked planning the mean deviations from the paper are −0.000582 in ρ and −0.005833 percentage points. These small residuals survive rounding at the paper’s precision. Close agreement does not recover the exact historical procedure.

[Measured matrix](../diagnostics/sensitivity.json) · [calendar and mask log](../logs/18-calendar-and-mask.log) · [independent scorer](../src/score.py) · [geometric checks](../src/diagnostics.py). The two-by-two expansion was specified after the first masked/unmasked contrast. Only the masked/masked row enters the registered comparison.

## Other measurements on the same path

Compare [Tables 7 and 8, Appendix N.1](https://arxiv.org/pdf/2605.13063v1#page=41) with re-scoring against the fixed masked field. These values refer to the same simulated trajectories and are correlated with the two main outcomes.

| Single-disc time-warp mean | Paper | Masked planner | Unmasked planner |
|---|---:|---:|---:|
| Occupancy L1 | 0.662 | 0.625848 | 0.661092 |
| Fourier discrepancy | 0.023 | 0.015869 | 0.022958 |
| Deepest penetration | 0.098 | 0.020852 | 0.097747 |
| Entries | 49.3 | 45.3333 | 49.3333 |
| Dwell under the evaluator’s time scaling (s) | 233 | 17.933 | 233.067 |
| Inside polyline length, normalized | 8.38 | 7.23859 | 8.37388 |

[Per-seed measurements and SD](../results/appendix-check.json) · [calculation](../src/appendix_check.py). Fourier diagnostics use the evaluator’s eight modes per axis and its elapsed-interval normalization. Dwell follows the evaluator’s 0.1 seconds per point convention. This is a secondary consistency check. No physical mission or energy model was tested.

## Does a printed trajectory distinguish the hypotheses?

[Figure 10, page 45](https://arxiv.org/pdf/2605.13063v1#page=45) labels the time-warp panel as seed 21. The panel itself reports 54 entries and 10.17% inside. The matched baseline has 52 entries and 0.921875%. The unmasked plan has 54 and 10.1640625%. These figures motivated a direct spatial check. The [raster protocol](FIGURE-CHECK.md) was written after seeing scalar scores and before computing overlaps. It compares shapes **away from the disc**, excludes the origin and labels and fits no alignment or model parameters.

| Planning input | Seed | Fraction of observed foreground within 3 px of path | Reverse fraction |
|---|---:|---:|---:|
| Masked | 21 | 5,354 / 18,056 = 29.65% | 2,044 / 4,834 = 42.28% |
| Unmasked | 21 | 17,765 / 18,056 = 98.39% | 4,275 / 4,298 = 99.46% |
| Masked | 42 | 32.58% | 45.86% |
| Masked | 63 | 44.02% | 53.37% |
| Unmasked | 42 | 34.41% | 46.02% |
| Unmasked | 63 | 38.87% | 53.31% |

Changing the foreground threshold from 32 to 20 or 44 and distance tolerance from 3 to 2 or 4 pixels leaves the unmasked seed-21 result above 90% in every combination. All other seed/input cases remain below 50%. Anti-aliasing, foreground extraction and overlapping points limit interpretation. The [numeric overlap file](../results/figure-check.json) contains all 54 measurements. [Re-run instructions](../REPRODUCE.md) use the published PDF locally. The paper raster is not redistributed.

## Source history and alternatives

* The [May 2 change](https://github.com/EhsanAghazadeh/uav_ot_cfm/commit/5c068fe90342deec1613fe3dc8d6b18ae1a3d2df) wired optional masking through planning and evaluation. [A second change](https://github.com/EhsanAghazadeh/uav_ot_cfm/commit/6afb59a65c475ec68476c5a92eb3bde195183e2d) brought the generator to its 25,600-sample setting.
* The [May 4 adapter change](https://github.com/EhsanAghazadeh/uav_ot_cfm/commit/f66392218c897e901cda0406aca5b722f0d6b882) introduced the quadratic radius and extended angle interval. The [evaluation change](https://github.com/EhsanAghazadeh/uav_ot_cfm/commit/f504e936a0ae2bb5d748942e88f3825ac22fe6ca) set the single-disc scoring mask in the evaluation scripts.
* On May 7, the [individual launcher](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/4a6ee5d68d3993d9d15fda465d119e6c36dad01d/scripts/run_nonuniform_erg.sh) generated unmasked trajectories with 64 excursions, 200 samples per leg and native time step 0.1. The [shared masked launcher](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/4a6ee5d68d3993d9d15fda465d119e6c36dad01d/scripts/run_baselines_nfz_masked.sh) had an exploratory disc at (0.3, 0.3), radius 0.3. The timestamp increment changes neither positions nor the two main statistics. Paths and output directories differ. The presence of these files cannot establish which result was used.
* In the [November Table 1 launcher](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/scripts/run_baselines_nfz_masked.sh#L38-L65) the single-disc branch explicitly supplies (0.19, 0.03), radius 0.10, and enables the mask. [Evaluation](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/scripts/table1_eval.sh#L35-L54) uses masked target scoring. The analytical adapter and target loader in May and November differ only in import paths.
* The [older-adapter and alternate-disc controls](../results/adapter-check.json) use the same scoring field. Replanning and scoring with the two calendar months named in F.4 gives 0.791194 ± 0.015797 and 0.645833 ± 0.131401% inside. The date window alone does not recover the printed comparator. No learned map was trained on that alternate field.

The specific unmasked-plan/masked-score combination explains several features of the published numbers and image. Original run logs, checkpoints and command histories for the paper were unavailable. This is evidence about reproducibility of the released setup. It cannot identify a cause or attribute intent.
