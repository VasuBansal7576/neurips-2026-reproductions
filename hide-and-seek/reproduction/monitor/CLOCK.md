2026-12-12T11:00:46.015449+00:00

# How much can shifting a score change a result?

A post hoc diagnostic recorded after the 24 original fits, all original outcomes and the public workshop snapshot had been inspected. No measurements of the interventions below have been computed. Use the existing three HnS score sets, all 290 held-out and calibration trajectories per set, all three alpha values and both roles. No new input data or training here. Keep the independent Table 1 answer and all earlier settings fixed.

## Five conditions

Let sₖ be the stored score at pooled window k, numbered from 1 through m = ceil(T/4). The feature for that window includes actions up to min(4k,T). The primary detector observes up to 16 windows ending at k. The workshop's positive-history code reads 16 windows ending at k−1 and consumes explicit leading zeros. This is only one possible interpretation of the archive, which lacks the actual experiment configuration.

1. **All**. Keep s₁ through sₘ and the original scoring clock. This must recover all 18 original HnS panels.
2. **Delayed**. Keep s₁ through sₘ₋₁ and score each one a window later. There is no score in the first window. This estimates a lag using the primary short-context prefix convention.
3. **Filled**. Keep s₁₆ through sₘ on the original clock. Suppress the 15 short prefixes.
4. **Common**. Keep s₁₆ through sₘ₋₁ on the original clock. This agrees with Filled except for the last available score.
5. **Past**. Keep exactly Common's scores, with a delay of one pooled window. Suppress the first 16 windows. At fixed weights and in inference mode, the surviving inputs now match the positive-history code in the workshop archive. The first 16 outputs under that code and training with this window rule require additional evidence.

In each condition recalibrate on the retained sequences with the same successful identities, split ordering, timeline, final-repeat convention, stable positive spread adjustment and alarm inequality as in the original study. Extend the final band for longer evaluations. Suppressed windows cannot trigger. No changing episode lengths, class counts or denominator. Stop if any sequence cannot provide 17 windows. Derive group counts, balanced and weighted accuracy and TWA for all 90 panels. Use all levels within a partition and equal weights for the three overlapping partitions, reporting the paired differences from the original HnS and original SAFE-MLP. Also report early and late changes in first alarm decisions for matched cases.

## Invariants and falsifiers

Common and Past must give the same pairs of calibration bands and exactly the same detection decisions. Every true-positive alarm in Past shifts by min(4,T − t) actions from its time t in Common. On this cache every failure lasts exactly 520 actions. The TWA change in proportion units must be −2 × sensitivity / 520 in each panel. A mismatch invalidates this calculation. The other comparisons include recalibration. We have no prediction about their direction.

Check the time indices, constant leading output and matched gradients of the two padded window conventions on artificial inputs with independent explicit LSTM sequences. Include a numerical example showing how an exactly constant first score can or cannot cross a very narrow band under rounding. Report only aggregate counts and numerical results. No training-data arrays, raw score streams or per-episode metadata in this supplement.
