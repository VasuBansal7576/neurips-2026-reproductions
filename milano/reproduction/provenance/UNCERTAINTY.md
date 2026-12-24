# How sensitive is the comparison to sampling?

The primary unit for uncertainty is a seed label. The reported SD describes variability across three labels, with divisor three as in the released code. Positions share directions and retrace earlier points. Pooling all positions as independent Bernoulli trials would manufacture precision.

## Primary differences

Both differences are oriented so positive values favor OT-CFM +NFZ. Coverage gain is learned minus time-warp. Violation reduction is time-warp minus learned in percentage points.

| Paired label | Coverage gain | Violation reduction (pp) |
|---:|---:|---:|
| 21 | +0.067707 | +0.898253 |
| 42 | +0.055625 | +0.476316 |
| 63 | +0.091326 | +0.648253 |

| Statistic | Coverage gain | Violation reduction (pp) |
|---|---:|---:|
| Mean | +0.071553 | +0.674274 |
| Population SD of differences | 0.014827 | 0.173235 |
| Sample SD of differences | 0.018159 | 0.212168 |
| Descriptive 95% t interval | [0.026444, 0.116662] | [0.147219, 1.201330] |
| Combined SD of the methods | 0.015320 | 0.170290 |
| Sum of SDs of the methods | 0.016908 | 0.173961 |
| Mean exceeds combined SD | Yes | Yes |
| Mean exceeds sum of SDs | Yes | Yes |
| Positive pairs | 3 / 3 | 3 / 3 |

Combined SD is √(s₁² + s₂²), using each method’s measured population SD. The sum of SDs is an additional conservative comparison. The intervals use the sample SD of the three paired differences, a multiplier of 4.302653 for two degrees of freedom and a standard error of sample SD divided by √3. They are descriptive, assume exchangeable differences and are very uncertain with three observations. Even three wins out of three permit only 1/8 as the smallest one-sided probability in an independent fair-sign test. No formal significance is claimed. The [protocol](../PROTOCOL.md) makes the directional check and the four numerical checks separate.

| Method | Metric | Measured − reported | Absolute tolerance | Compatible |
|---|---|---:|---:|---|
| OT-CFM +NFZ | Coverage ρ | +0.002099 | 0.002455 | Yes |
| OT-CFM +NFZ | Inside (%) | +0.015247 | 0.011167 | No |
| Time-warp | Coverage ρ | +0.105546 | 0.043301 | No |
| Time-warp | Inside (%) | −8.409479 | 1.415314 | No |

Tolerance is the root sum of squared reported and observed SDs plus half a unit at the precision of the paper’s mean. This is a scale comparison, with no multiple-testing or probabilistic interpretation. [Full numerical output](../results.json) retains values before rounding.

## Change the observation rule

| Sample rule | Method | ρ, mean ± SD | Inside (%), mean ± SD |
|---|---|---:|---:|
| Native | OT-CFM +NFZ | 0.867099 ± 0.001680 | 0.026247 ± 0.003712 |
| Native | Time-warp | 0.795546 ± 0.015228 | 0.700521 ± 0.170250 |
| 64 excursions, 12,800 positions | OT-CFM +NFZ | 0.786511 ± 0.003083 | 0.031250 ± 0.000000 |
| 64 excursions, 12,800 positions | Time-warp | 0.795555 ± 0.015072 | 0.687500 ± 0.187934 |
| Native positions, 50 × 50 grid | OT-CFM +NFZ | 0.903067 ± 0.002232 | 0.026247 ± 0.003712 |
| Native positions, 50 × 50 grid | Time-warp | 0.848979 ± 0.014834 | 0.700521 ± 0.170250 |

The native learned path retains 127 × 200 = 25,400 positions after dropping one excursion. Time-warp retains 64 × 400 = 25,600. The equal rule keeps the first 64 learned excursions and every other analytical point. The 50 × 50 check keeps the paths intact, sums 2 × 2 blocks of the same target and smooths achieved counts with a 1.5-bin Gaussian at this new resolution. It changes the physical width of the kernel in normalized coordinates. The direct point test is independent of binning. Coarsening the grid reduced the mean coverage gap to +0.054088. Equalizing excursions and counts changed it to −0.009044, smaller in magnitude than the analytical method’s across-label SD. Three labels provide little evidence of a dependable advantage for either method under this rule.

## Change the evaluation angles

These rows hold each fitted model fixed and vary only the sampled directions. The 16 labels 1001 through 1016 are shared across models and the analytical reference. Each native row summarizes all 16 measurements. A zero-hit draw can still contain an unsampled crossing.

| Fixed method or model | ρ, mean ± SD | ρ range | Inside %, mean ± SD | Inside % range | Zero hits / 16 |
|---|---:|---:|---:|---:|---:|
| OT-CFM 21 | 0.87593 ± 0.01841 | [0.83399, 0.90910] | 0.01378 ± 0.00762 | [0.00000, 0.03150] | 1 |
| OT-CFM 42 | 0.87654 ± 0.01746 | [0.83307, 0.90731] | 0.01673 ± 0.01177 | [0.00000, 0.03937] | 2 |
| OT-CFM 63 | 0.87977 ± 0.01745 | [0.83706, 0.90854] | 0.01969 ± 0.01335 | [0.00000, 0.04724] | 1 |
| Time-warp | 0.82260 ± 0.03241 | [0.78125, 0.90455] | 0.74023 ± 0.16086 | [0.46875, 1.07812] | 0 |

| Fit | Comparison | Higher ρ / 16 | Lower inside / 16 | Both / 16 |
|---:|---|---:|---:|---:|
| 21 | Native | 15 | 16 | 15 |
| 21 | Equal count | 6 | 16 | 6 |
| 42 | Native | 15 | 16 | 15 |
| 42 | Equal count | 5 | 16 | 5 |
| 63 | Native | 15 | 16 | 15 |
| 63 | Equal count | 6 | 16 | 6 |

Every time-warp draw is reused across the three fit rows. The labels do not force the two generators to consume the same random numbers. These draws cannot turn three independent fits into 48. [All primary and fresh results](../results.json) · [secondary equal-count results](../diagnostics/excursions.json).

## Where does the native gap come from?

This [separately specified check](EXCURSIONS.md) applies the equal-count control to every fresh draw. For ρ, add the change from extending the learned prefix to its full length, the equal-count gap, and the difference between the even-sampled analytical trace and its full version. For violations use the negative percentage as utility, so positive again favors the learned arm. Values are averages within a fit over the same 16 draws. Components add to the native gap before rounding.

| Fit | Metric | Extension of learned path | Equal-count gap | Analytical resampling | Native gap |
|---:|---|---:|---:|---:|---:|
| 21 | ρ | +0.067382 | −0.014054 | −0.000005 | +0.053323 |
| 21 | Reduction (pp) | +0.002822 | +0.697266 | +0.026367 | +0.726455 |
| 42 | ρ | +0.066090 | −0.012145 | −0.000005 | +0.053940 |
| 42 | Reduction (pp) | −0.000131 | +0.697266 | +0.026367 | +0.723502 |
| 63 | ρ | +0.066366 | −0.009190 | −0.000005 | +0.057171 |
| 63 | Reduction (pp) | −0.001130 | +0.695312 | +0.026367 | +0.720549 |

Each fit won both metrics on 15 of 16 fresh draws at native lengths. At equal counts, the joint wins fell to 6, 5 and 6, even though the inside fraction was lower in every comparison. Extending the learned path from 64 to 127 excursions added 0.0661 to 0.0674 in mean correlation. Halving time-warp’s sample density at fixed excursion count changed mean correlation by less than 0.00001 in magnitude. Sampled positions and the distribution of directions change together. The decomposition describes these trajectories. It cannot isolate a causal effect of learning.

## Dependence and interpolation

| Label | Method | Matched return pairs | Excursions with a hit | Deepest sample | Hidden interior segments | Hidden joins |
|---:|---|---:|---:|---:|---:|---:|
| 21 | OT-CFM +NFZ | 12,700 / 12,700 | 3 / 127 | 0.035579 | 26 | 0 |
| 21 | Time-warp | 12,736 / 12,736 | 26 / 64 | 0.022679 | 0 | 0 |
| 42 | OT-CFM +NFZ | 12,700 / 12,700 | 4 / 127 | 0.020839 | 20 | 0 |
| 42 | Time-warp | 12,736 / 12,736 | 18 / 64 | 0.020193 | 0 | 0 |
| 63 | OT-CFM +NFZ | 12,700 / 12,700 | 3 / 127 | 0.013762 | 22 | 0 |
| 63 | Time-warp | 12,736 / 12,736 | 24 / 64 | 0.019685 | 0 | 0 |

Return pairs count matching outward and inward locations within 10⁻⁶ per coordinate. The time-warp count excludes the two unpaired endpoints. A hidden segment has both endpoints strictly outside the disc and positive clipped length inside when joined by a straight line. Between-excursion joins are shown separately. These are geometric checks, outside the sampled-point verdict. Inspect [the definitions](SENSITIVITY.md), [implementation](../src/diagnostics.py) and [all counts and lengths](../diagnostics/sensitivity.json).

## Training samples and the site mask

| Fit | Draws inside / total | Inside (%) | Mean of final 50 losses | Sinkhorn iterations, range |
|---:|---:|---:|---:|---:|
| 21 | 29,697 / 6,144,000 | 0.483350 | 0.00149444 | 31–31 |
| 42 | 29,588 / 6,144,000 | 0.481576 | 0.00145469 | 31–31 |
| 63 | 29,270 / 6,144,000 | 0.476400 | 0.00143948 | 31–31 |

These counts are computed directly from the real training minibatches. Masking a grid site removes its probability. Adding uniform half-spacing jitter after a site is chosen can still place a target draw inside the disc. This count, the learned path’s hit rate and the analytical planner’s hit rate have different denominators. Per-update records are available for [21](../results/steps-21.jsonl), [42](../results/steps-42.jsonl) and [63](../results/steps-63.jsonl).

## Additional queries between samples

In a [post-hoc test](MIDPOINT-PLAN.md), we queried the learned map at the midpoint in latent phase of each distinct interval identified by the straight-line check. The new position is a prediction of the saved model. It need not lie on the straight line. Because the paths retrace themselves, the 68 flagged segments reduce to 34 outward intervals. No time-warp segment met this selection rule.

| Fit | Selected intervals | New positions inside | Closest absolute distance to boundary | Largest endpoint error |
|---:|---:|---:|---:|---:|
| 21 | 13 | 3 | 0.003700 | 7.27 × 10⁻⁸ |
| 42 | 10 | 0 | 0.003635 | 5.97 × 10⁻⁸ |
| 63 | 11 | 4 | 0.002864 | 1.01 × 10⁻⁷ |

Endpoint errors are rounded upward. Seven of the 34 additional points fall inside, including four for fit 63. They show how the native samples can miss a visit to the disc. Selection depends on the observed endpoints, so this fraction cannot estimate the overall frequency. One outside midpoint also cannot settle a whole interval. The Table 1 denominators and decision remain unchanged.

In the [viewer](../index.html), choose **Zoom to disc** and **Show crossings between samples** to compare recorded hits, linear segments and the new model queries. [All coordinates](../diagnostics/midpoints.json) · [code](../src/midpoints.py) · [initial log](../logs/25a-midpoints.log) · [checkpoint replay](../logs/25b-midpoints-replay.log).
