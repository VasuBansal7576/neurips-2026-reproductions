# Which power column fits the paper?

[Explore the readings](index.html) · [Exact bounds](bounds.json) · [All comparisons](comparison.csv) · [Planning input study](../README.md)

**Under the stated 30 m/s convention, four published mean powers exceed an upper bound that holds for every trajectory, even using the released equation.** The four are OT and SAC on each layout. In our reconstruction, a different output of the released evaluator tracks the two published time-warp means within 1.6 W. This identifies a consequential distinction between the software columns. It cannot identify the exact historical invocation.

This is a supplemental consistency check. The event's [assigned decision](../../README.md) concerns coverage and sampled violations. Our test uses already saved trajectories, with no new training or change to those metrics.

## Two questions to resolve

**1. When a segment needs a speed above 30 m/s, how does the calculation handle time?** The [assigned v1 Appendix N.4](https://arxiv.org/pdf/2605.13063v1#page=42) and [conference Appendix N.4](https://openreview.net/pdf?id=xKCytZZNNd#page=45) describe the reported mean as using extended segment times. The [release launcher](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/scripts/table1_eval.sh#L47-L54) requests the additional 30 m/s calculation. The [evaluator](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/evaluation/eval_fair.py#L167-L222) returns three quantities.

| Released field | Maximum speed used in power | Duration used in averaging |
|---|---:|---|
| P_mean_W | 100 m/s | Original |
| P_mean_W_realistic | 30 m/s | Original |
| P_mean_W_realizable | 30 m/s | Larger of original and distance divided by 30 for each step |

The [software headline list](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/evaluation/eval_fair.py#L308-L316) selects the first. The third implements the timing rule in the text. Clipping without extending time is included as a diagnostic. It generally leaves too little time to cover the same distance.

**2. Which function turns a speed into power?** Write q = v² / (2 × 4.03²). With the same coefficients, the induced term in [Zeng, Xu & Zhang, Eq. 6](https://arxiv.org/html/1804.02238v1#S2.EGx6) equals 88.63 × √(√(1 + q²) − q). In the [released metric](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/ergodic_cfm/baselines/milano_baselines.py#L26-L47) it equals 88.63 × √(1 + q² − q). The inner square root is absent. The same expression occurs in the [differentiable implementation](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/ergodic_cfm/ot_cfm.py#L345-L366). We only change the term during rescoring. Our learned +NFZ runs used the exclusion penalty. This analysis does not refit or rank the +E model.

## A trajectory-independent certificate

All terms here use the constants in the release. The two shared contributions to power are nondecreasing on 0 ≤ v ≤ 30. Their sum is bounded by

~~~text
C = 79.86 × (1 + 3 × (30 / 120)²)
    + 0.5 × 0.6 × 1.225 × 0.05 × 0.503 × 30³
  = 344.384625 W.
~~~

In Equation 6, √(1 + q²) ≤ 1 + q. Therefore the induced term is at most 88.63 W and the total is at most **433.014625 W**. Summing individual upper bounds gives a deliberately loose bound.

For the code, 1 + q² − q is always at least ¾, so its 0.01 floor has no effect. A convex quadratic on a closed interval reaches a maximum at an endpoint. At q = 0 or q = 30² / (2 × 4.03²), the larger induced term gives a total below **2,757.036 W**. The [checker](bound.py) uses rational constants and brackets the square root by squaring two rationals.

Every duration-weighted mean lies below the same bound, regardless of how long the trip becomes. Averaging the resulting means across draws preserves it. Of [24 printed means](https://openreview.net/pdf?id=xKCytZZNNd#page=8), 18 exceed the Equation 6 bound and four exceed even the software bound. Counts are unchanged if every value is reduced by 1% to allow for reporting precision. The one-zone +NEA entry used two seeds, which also obey this bound. The [transcription](table.json) and [cell lists](bounds.json) expose all methods. The 24 values are table entries and carry no independent-sample interpretation.

These inequalities assume the specified power functions, coefficients, speed clip and the time-weighted **mean**. They do not cover a separate turning penalty, extra hardware loads, total energy or division by the wrong duration. The paper presents a separate reversal surcharge in [Table 14](https://openreview.net/pdf?id=xKCytZZNNd#page=46). No such surcharge enters this check.

## Holding the trajectory fixed

The first two rows use the inputs identified in the [two-map comparison](../README.md). The alternate one-zone input is shown explicitly. The last row uses our three separately trained models. Each entry in the body is the mean over labels 21, 42 and 63. All columns are watts.

| Stored paths | Paper | Release 100 | Release 30 clip | Release 30 retimed | Eq. 6 retimed |
|---|---:|---:|---:|---:|---:|
| Time-warp, one zone, planner unaware | 532 | 530.48 | 429.13 | 450.81 | 144.75 |
| Time-warp, four zones, planner aware | 555 | 555.33 | 378.10 | 485.16 | 153.86 |
| Time-warp, one zone, planner aware | 532 | 555.76 | 402.72 | 457.63 | 147.25 |
| OT-CFM +NFZ, one zone | 2,230 | 2,222.33 | 1,378.81 | 1,507.54 | 224.88 |

The two time-warp rows closest to the published trajectories give 530.48 ± 6.07 W and 555.33 ± 4.41 W in the software headline field. The paper gives 532 ± 7 W and 555 ± 4 W. The absolute mean errors for the retimed software field are 81.19 and 69.84 W. On those paths the measured time factors are 1.0094 and 1.0471, close to the 1.01 and 1.05 in [Table 13](https://openreview.net/pdf?id=xKCytZZNNd#page=46). The software can generate similar time factors and a different mean power in the same call.

As a secondary check against the [scale sweep](https://openreview.net/pdf?id=xKCytZZNNd#page=47), the software headline gives these one-zone means. Scale is the multiplier on coordinate differences used by the released evaluator. We leave the native coordinate convention in place.

| Path | 8 | 80 | 200 | 800 | 2,000 |
|---|---:|---:|---:|---:|---:|
| Time-warp paper | 168 | 191 | 532 | 6,460 | 24,300 |
| Time-warp reconstruction, unaware | 168.2 | 189.5 | 530.5 | 6,481.1 | 24,390.5 |
| Time-warp reconstruction, aware | 168.7 | 236.1 | 555.8 | 5,934.0 | 23,420.8 |
| OT-CFM +NFZ paper | 168 | 462 | 2,230 | 21,800 | 35,400 |
| OT-CFM +NFZ reconstruction | 167.9 | 460.8 | 2,222.3 | 21,846.9 | 35,401.6 |

These are repeated measurements of the same trajectories. The one-disc time-warp input was selected from prior results, and the printed power difference informed the map prediction. This is corroboration under specified equations. It provides no independent count of seeds or evidence of intent.

## Regrade

The [design](DESIGN.md) and [local digests](plan.lock) were saved after reading the printed values and the code, before computing these powers. We used the native timestamps multiplied by 10, stored coordinates and all consecutive segments. For the time-warp baseline, native time is 0.01 seconds per step. For the learned traces the stored timestamps follow burn-in. We retain the software floor of 0.01 m/s in every formula. In Equation 6 the equivalent form 1 / √(√(1 + q²) + q) avoids subtracting nearly equal numbers.

Run from the reproduction root. The first line needs only Python. The next uses NumPy and also verifies the stored reference summaries. The last one is optional and requires SciPy with a local checkout at the pinned revision.

~~~sh
python -B -S four/power/bound.py
python -B four/power/compare.py
python -B four/power/crosscheck.py /path/to/uav_ot_cfm
~~~

The [630 measurements](per-seed.json) cover 21 paths × five scales × three duration rules × two equations. [210 summaries](comparison.csv) report population SDs, joules per meter, kJ and seconds. A single plain time-warp input serves both geometries because the power equation only sees the path. The [reference comparison](author-summary.json) evaluates all 21 paths at the registered 200 scale across three software fields and six quantities, with 378 comparisons. The largest absolute power difference was below 7 × 10⁻¹³ W. Some fields repeat across clock rules. This validates our evaluator on these inputs. It does not validate the physical model or the historical run.
