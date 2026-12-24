# Follow-up on the number of excursions

Specified at 01:39 UTC on December 12 before any primary fit, after the analytical comparator checks and 2,000 assignment steps per label. This is a secondary analysis. The primary decision, the original equal-count control on the three primary labels and all [registered criteria](../PROTOCOL.md) are unchanged.

An equal number of sampled positions need not mean an equal number of random directions. The learned path has 127 retained excursions. The analytical path has 64 excursions at twice as many positions per excursion. This affects how much directional variety each native occupancy histogram can contain.

Keep the common field and the saved fresh draws 1001 through 1016. For each learned model compare the native arms and repeat the registered equal-count control on every draw. Take the first 64 retained learned excursions and every other time-warp point, starting at the first. This gives 64 excursions and 12,800 positions in each arm. It changes the extent of the learned path and the sampling density of the analytical path. Use the same scoring function in every case. Reuse each of the 16 time-warp draws across fits. Do not combine the three sets of model comparisons as 48 independent experiments.

For either metric let utility be ρ or the negative of the percentage inside. Let L, W denote the two native utilities and L₆₄, Wₑ the equal-count utilities. For each draw split the advantage exactly.

```text
L − W = (L − L₆₄) + (L₆₄ − Wₑ) + (Wₑ − W)
```

The first term measures the difference between the full learned trace and its prefix. The second is the equal-count comparison. The third is the effect of using the baseline’s even-indexed samples in the middle comparison. For incidence the units are percentage points. This bookkeeping identity is descriptive. The methods’ angle generators, path families and origin conventions still differ. It gives no causal attribution or new decision criterion. Report all 16 rows per fit, the mean of each term, range, SD, hits and number of draws with both improvements. Do not choose an evaluation horizon by these results.
