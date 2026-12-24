# What changed on the independent cohort?

The clearest difference from [v2 Table 1](https://arxiv.org/html/2605.30834v2#S5.T1) appears on **seen tasks against SAFE-MLP**. The paper reports a 2.9 percentage-point bACC lead for Hide-and-Seek (HnS). On the third-party cohort HnS trailed by **8.69 points**. That reverses the ordering by 11.59 points. HnS also trailed on wACC and TWA in all three partition averages.

The table below compares paired mean differences in **percentage points**. Each entry gives HnS minus the named comparator. Parentheses contain the three-partition sample SD of the paired differences. A positive gap favors HnS. The paper does not supply a paired SD and the individual reported SDs cannot determine it.

| Role and comparator | Paper Δ bACC | Independent Δ bACC | Paper Δ wACC | Independent Δ wACC | Paper Δ TWA | Independent Δ TWA |
|---|---:|---:|---:|---:|---:|---:|
| Seen, SAFE-MLP | +2.9 | −8.69 (1.59) | +3.4 | −8.78 (1.02) | +3.0 | −3.98 (3.61) |
| Seen, SAFE-LSTM | +18.2 | +4.16 (9.94) | +18.8 | +5.19 (8.56) | +6.7 | −3.23 (3.00) |
| Unseen, SAFE-MLP | +5.9 | −3.10 (14.86) | +8.7 | −2.30 (8.62) | +7.3 | +0.87 (9.59) |
| Unseen, SAFE-LSTM | +14.8 | −1.16 (14.79) | +16.2 | −1.70 (11.02) | +11.0 | −1.91 (5.80) |

## How stable is the ordering?

HnS trailed SAFE-MLP in **all nine seen partition-by-α cells** for both bACC and wACC. The bACC gaps ranged from −12.97 to −6.35 points. The three α settings reuse the same predictions. Counting nine cells describes the behavior across thresholds and partitions, without treating them as independent experiments.

**Unseen tasks were less stable.** Against SAFE-MLP the bACC gaps were +1.27, −19.66 and +9.08 points in partitions 0, 1 and 2. Omitting one partition at a time gave −5.29, +5.18 and −9.19 points. For every unseen comparison against either SAFE baseline the three leave-one-out means include both signs. The 450 unseen assignments cover seven distinct tasks and 350 distinct episodes. One cohort and three overlapping partitions limit any population claim.

## Why timing credit and balanced accuracy disagree

An alarm during a failure counts as a hit even at the final step. TWA gives that last-step hit zero timing credit. Both bACC and TWA also reward correct silence on successful runs. The following rates are averages over the same three α levels and three partitions. The last column assigns zero to missed failures and weights every failure equally inside a panel.

| Role | Detector | Failures detected | Successes without alarms | Mean failure timing credit |
|---|---|---:|---:|---:|
| Seen | HnS | 87.84% | 67.74% | 50.87% |
| Seen | SAFE-MLP | 90.43% | 82.53% | 44.04% |
| Seen | SAFE-LSTM | 67.71% | 79.55% | 45.52% |
| Unseen | HnS | 65.22% | 77.76% | 38.16% |
| Unseen | SAFE-MLP | 95.10% | 54.09% | 60.09% |
| Unseen | SAFE-LSTM | 72.87% | 72.43% | 47.31% |

On seen tasks the difference from SAFE-MLP in half-specificity was **−7.39 points**. Half-sensitivity contributed another −1.29 points to bACC. Earlier alarms on failures caught by both detectors contributed +3.69 points to TWA. After the credits for failures caught only by HnS (+1.15) and only by SAFE-MLP (−1.42), plus half-specificity, the TWA gap was −3.98 points.

On unseen tasks HnS's +0.87-point TWA advantage over SAFE-MLP came from **+11.84 points for correct silence** offsetting −10.97 points in failure timing credit. Of that timing difference, −1.27 points came from failures caught by both detectors. The remaining difference reflects failures only one caught. A higher TWA in this case does not show earlier warnings. Displayed components round separately.

## Which scoring conventions mattered?

The scientific comparison fixes all conventions before scoring. Five separate replays changed one convention each, using exactly the same saved predictions. The denominator below is 6,885 method-by-partition-by-α evaluation records. A changed first alarm includes a change between no alarm and an alarm. The [paired change counts](replay_changes.csv) retain these distinctions at panel level.

| One change | Different first actions | Different confusion cells | Largest change in a mean gap, points |
|---|---:|---:|---:|
| Strict > in place of ≥ | 0 | 0 | 0 |
| Zero-based timing credit | 0 | 0 | 0.029 |
| Native-window timing credit | 0 | 0 | 0 |
| Interpolation for calibration group A | 1,633 | 214 | 1.852 |
| Adjusted order statistic for group B | 2,109 | 285 | 3.492 |

In this cohort, every failure ended on a full four-action window. Dividing a one-based HnS window index by the number of windows therefore gives the same failure credit as dividing the corresponding action endpoint by the action count. That equivalence need not carry over to other cohorts. All 192 partial final windows occurred on successes, which still matter for calibration, training and false alarms. The primary uses valid-action means from the raw stream. Separately archived pooled features were never substituted.

The seen calibration sets had 16, 16 and 19 successes, leaving only 4, 4 and 5 trajectories for estimating the score profile. Both quantile variants changed the sign of the mean unseen bACC gap against SAFE-LSTM. The seen bACC gap against SAFE-MLP remained negative under every replay, ranging from −8.69 to −7.87 points.

### A separate check on partial final windows

The companion source audit compared independently pooled raw actions with the upstream four-action archive. After a float32 mean and a float16 cast, all 49,761 complete windows agreed. Of 192 short endings, 77 matched the valid-action mean. Repeating the last action to fill the remaining slots matched 192 of 192. This accounts for the archived bytes on this cohort. It cannot identify the original authors’ implementation. The independent fits always used the prespecified valid-action reduction.

The companion team also dropped partial endpoints for both calibration and alarm scoring on the **existing scores**. Mean HnS bACC rose by 0.2364 points on seen tasks and 0.8395 points on unseen tasks. Both means remained below SAFE-MLP. This is a check on scoring. A detector retrained with repeated final actions could behave differently. The separate protocol and evidence are in `controls/TAIL-PLAN.md`, `controls/README.md` and the ending summaries under `controls/results/` in the combined distribution.

## An objective-only check

Replacing the two-part HnS loss with uniform binary cross-entropy kept initialization, balanced draws, input, clock, optimizer, schedule and architecture matched. HnS led on all six metric means in this separate comparison. The bACC gains were +1.30 ± 10.99 points on seen tasks and +2.32 ± 7.16 points on unseen tasks. Both included reversals across partitions. This control tests a different question from the full SAFE comparison. Figure 4a of the paper uses a uniform margin loss, so its reported improvement is outside the scope of this control.

## Audit boundary

The two full runner logs match 7,800 epoch records, 31,200 optimizer steps and 12 completed fits. Primary and uniform runner commands took 33.76 and 5.33 minutes, respectively, on a single NVIDIA L4. These timings exclude provisioning and transfer. They are distinct from summed training epoch times and from provider bills. All 900 paired HnS and uniform epochs used identical trajectory draws. The independent arithmetic audit reconstructed calibration assignments, bands, first alarms and all metric cells from unpadded scalar outputs. All eight files of each main report matched the separately supplied grading copy byte for byte.

Use `verify.py` in the reproduction to check the released panel arithmetic. The companion paired-alarm dataset recovers the common and exclusive hit terms. `contributions.py` can regenerate it from a fresh private run. The public files support aggregate checks. Direct regrading of recorded individual alarms requires the private score series or a fresh authorized rerun. No trigger labels from a language model, annotation timestamp, threshold selected on unseen outcomes or provider checkpoint is used to grade these metrics.
