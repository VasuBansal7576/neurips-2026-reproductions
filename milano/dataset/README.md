---
pretty_name: Milano single-disc coverage traces
language:
- en
license: other
license_name: odbl-1.0
license_link: https://opendatacommons.org/licenses/odbl/1-0/
size_categories:
- n<1K
tags:
- neurips-2026
- arxiv:2605.13063
- reproducibility
- time-series
- simulation
- conditional-flow-matching
configs:
- config_name: default
  data_files:
  - split: measurements
    path: measurements.csv
---

# Milano single-disc coverage traces

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-2605.13063-milano) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-repro-2605.13063-agent-trace)

An open benchmark for **recomputing spatial coverage and point violations from measured simulation outputs**. The [measurement index](measurements.csv) has 73 rows, each tied to an ordered trajectory and an exact scoring target. Together they contain 1,858,600 positions. The fresh-angle controls and the planner-input diagnostic come from this independent study of [Table 1, arXiv 2605.13063v1](https://arxiv.org/pdf/2605.13063v1#page=7). The event’s [assigned claim](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/papers/blob/main/data/p/2605.13063.json) compares OT-CFM +NFZ with time-warp on the same Milano target.

The collection lets other researchers change the scorer, test finite-sample sensitivity and inspect what happens if the planner is unaware of the disc. It includes the original results from the new runs and independent software to check them. It contains no real trajectories, individual telecom observations, geographic tracks or requests for user data.

## Start with one path

With the dataset directory available locally, install the single numerical dependency and run

```bash
python -m pip install -r requirements.txt
python verify.py
python verify.py --id primary-warp-21 --export warp-21.csv
python verify.py --id diagnostic-warp-21 --score-full-field
python test_integrity.py
python link_study.py
```

The full pass recalculates every statistic in the index, validates the PMF and all position digests, checks the metadata and reports the primary means and population SDs. The CSV option exports exact round-trippable x, y values, zero-based sample, cycle and within-cycle indices, and two indicators. It refuses to overwrite an existing file. The full-field option is an explicitly labelled extra calculation. Only the correlation target changes. The optional integrity tests use disposable copies to check single-point changes, input corruption, index consistency and lossless coordinate export.

The following is a complete example of scoring the learned fit with one additional angle draw.

```python
import numpy as np
from score import score

target = np.load("fields/target.npy", allow_pickle=False)
with np.load("runs/cfm-42-fresh.npz", allow_pickle=False) as f:
    assert f["seeds"][2] == 1003
    xy = f["pos"][2]
print(score(xy, target))
```

[The file ledger](lineage.json) records SHA-256 digests for the complete input, output and scoring files, the index and ten pieces of evidence from the study that produced the dataset. The [standalone reader](link_study.py) checks the files using the Python standard library. Run `python link_study.py /path/to/reproduction` with the source Space’s files to confirm the originating worker hashes and exact file identity. Digests verify consistency with a specific copy. They do not constitute a third-party timestamp or audit.

## Study design and roles

| Role | Trajectories | Positions | Interpretation |
|---|---:|---:|---|
| `primary` | 6 | 153,000 | Two arms × labels 21, 42, 63. These alone form the assigned comparison. |
| `diagnostic` | 3 | 76,800 | Time-warp with the disc hidden from planning. The score still uses the masked target. |
| `angle_control` | 64 | 1,628,800 | Sixteen additional angle labels for each of three trained maps and one shared analytical baseline. |

OT-CFM +NFZ uses 3,000 Adam updates at batch size 2,048, 12 hidden layers of width 256, penalty weight 5 and a 0.05 margin. The fixed hyperparameter follows Table 5. There was no new selection sweep. Learned paths have a discarded burn-in cycle, then 127 cycles × 200 samples. One common primary latent seed, 42, is used for all three fitted networks. Time-warp is analytical and has 64 excursions × 400 points. It interpolates timing from the field and draws starting angles. It has no fitted parameters.

Primary arm summaries average the three labels equally. A single fresh baseline draw for each of 1001…1016 serves as a reference for all three maps. Labels align tests without forcing equal directions or common random numbers. Many points retrace a path in reverse. Do not pool the samples as independent trials or count the 64 controls as independent fits.

## What the primary rows show

| Method | Coverage ρ | Positions in the disc (%) | Hits by label 21, 42, 63 | Positions per label |
|---|---:|---:|---:|---:|
| OT-CFM +NFZ | 0.867099 ± 0.001680 | 0.026247 ± 0.003712 | 6, 8, 6 | 25,400 |
| Time-warp | 0.795546 ± 0.015228 | 0.700521 ± 0.170250 | 236, 130, 172 | 25,600 |

These are means and population SDs across the three labels, with the same masked target for planning and scoring. The learned method improves both measures on these native paths. Every primary path enters the disc. Cutting the learned paths to their first 64 excursions and taking every other time-warp position gives 12,800 observations each. The corresponding mean correlations are 0.786511 and 0.795555. The sampled inside fractions remain lower for the learned method at 0.031250% versus 0.687500%.

Only the learned coverage mean falls within the study’s predeclared numerical band for Table 1. The overall numerical verdict is **inconclusive**. The separate diagnostic that hides the mask from the analytical planner gives 0.689418 mean coverage and 9.104167% inside, close to the reported 0.690 and 9.11%. It changes the planning information and cannot be used as the primary comparator.

## Fields and rows

[Original released activity](fields/milano_grid_corrected.npy) · [masked evaluation field](fields/target.npy) · [unmasked diagnostic field](fields/unmasked.npy) · [position arrays](runs/) · [NumPy scorer](score.py) · [membership and digest checks](verify.py).

Coordinates are dimensionless. x increases rightward and y upward on [−1, 1]². All arrays are numeric or short strings. The index is intended as a measurement table, with no machine-learning train/test split.

| Column | Meaning |
|---|---|
| `id`, `role`, `method` | Stable key, analysis role and algorithm |
| `fit_seed`, `angle_seed` | Training initialization, blank for the analytical arm, and evaluation-angle RNG seed |
| `plan_mask`, `score_mask` | 1 when the input to that step zeros the disc sites. Evaluation always uses 1. |
| `cycles`, `points_per_cycle`, `n` | Number of retained excursions, native points per excursion and total number of points |
| `histogram_n`, `outside_square` | In-square count for coverage and its complement |
| `inside`, `entries` | Sample count in the disc and number of contiguous groups of hits |
| `inside_pct`, `rho` | 100 × inside / n in percent, and Pearson correlation on the full grid |
| `path`, `draw_index` | NPZ file and zero-based angle index for a 3-D control array. Blank index selects a 2-D array. |
| `pos_sha256_le`, `target_sha256_le` | SHA-256 of C-contiguous float64 little-endian numeric payloads, without file headers |

Each primary and diagnostic NPZ contains `pos[N,2]`, `times[N]`, `domain`, `seed` and `method`. Times start at zero with nominal spacing 0.01. Fresh-angle NPZs contain `seeds[16]` and `pos[16,N,2]`, in angle order. The field files are 100 × 100 float64, indexed [y, x]. The target digest is `7c27abfec997102ff48514f618d5fa0e289deb1ac6880d17cc6a2e1c9faef7dc`.

## What each measurement means

The common target starts with [the authors’ deposited activity field](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/data/milano_grid_corrected.npy). A checksummed raw-data audit independently matched its values to the sum of all five activity channels during November 2013. The November–December window in Appendix F.4 gives a different distribution. This benchmark retains the release input. A reflected Gaussian of 1.5 cells precedes flooring at 10⁻¹², zeroing 73 endpoint-inclusive sites strictly within the disc and renormalizing.

For ρ, bin the positions on the square in 100 × 100 equal-width cells and exclude positions beyond the square. Smooth the histogram with the same Gaussian, normalize and compare all 10,000 entries with the target, including zero sites. The achieved histogram is never masked. A position counts inside when its Euclidean distance from (0.19, 0.03) is at most 0.10. The denominator includes out-of-square positions. Each native sample carries equal weight.

This simulation cannot certify continuous exclusion. The analytical planner samples within the unit circle, which excludes some target mass. The two arms have different path families and numbers of excursions. A location with zero target mass can still receive samples because of interpolation or jitter. The study concerns this field and this one disc only.

## Rights and attribution

Telecom Italia activity data [from BigDataChallenge contest](http://www.telecomitalia.com/tit/en/bigdatachallenge.html) · [original Harvard Dataverse release](https://doi.org/10.7910/DVN/EGZHFV) · [ODI Trento](http://theodi.fbk.eu/) · [Barlacchi et al. (2015)](https://www.nature.com/articles/sdata201555). The database and derivatives are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution and share-alike terms when reusing the database. The verification code is [MIT licensed](LICENSE). The [authors’ MIT notice](LICENSE-authors) accompanies the deposited input.

Credit the source paper by E. Aghazadeh, M. Malekzadeh, A. Ghasemi and H. Pishro-Nik, the original data providers and this independent simulation archive when using the measurements. This is separate from the authors’ releases.
