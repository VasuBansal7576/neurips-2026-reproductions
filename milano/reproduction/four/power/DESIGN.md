# Can the reported power and the stated speed convention both hold?

This is a secondary investigation after seeing the time-warp coverage and exclusion results. It does not alter any assigned decision or threshold. The headline powers are public. I have read the published values, the implementation, and Equation 6 of the cited work. I have yet to evaluate these power columns on the reconstruction. The prior map prediction used the printed 532 W and 555 W as motivation. Similarity to either number cannot serve as independent confirmation of that prediction.

## A check that needs no recovered paths

The assigned [v1, Appendix N.4](https://arxiv.org/pdf/2605.13063v1) and [conference Appendix N.4](https://openreview.net/pdf?id=xKCytZZNNd#page=45) describe the reported mean power as subject to a 30 m/s cap, with the path taking longer as necessary. The [article cited for the speed model, Equation 6](https://arxiv.org/html/1804.02238v1#S2.EGx6), uses two square roots for the induced contribution. The released evaluator uses one. Derive closed upper bounds for the mean for both equations with the released constants and that speed cap, allowing any positive segment lengths or times and any subsequent weighted average of the means. Count the Table 1 entries exceeding the bounds. Use a conservative 1% decrease in the printed values as a sensitivity. Keep acceleration or turn surcharges and changed coefficients outside this check. Treat the appendix and code mismatch as a consistency test. No assumption about what was actually executed is required for the bounds.

## Checking the columns

Take the 18 frozen time-warp paths for both calendars and all three inputs, plus the 3 frozen single-disc +NFZ fits. Include every step after the stored burn-in. Use differences in seconds on the stored time axis multiplied by 10 and the script's scale factor 200 on the original coordinates. For time-warp the raw clock is 0.01 s per step. Use all three released variants on each path.

1. The main software column uses a numerical guard at 100 m/s and the original durations.
2. A comparison clips at 30 with the original durations.
3. The appendix description uses the execution column at 30 with extended time.

Recompute each with Equation 6 as a sensitivity. Compare mean, population SD, elapsed-time factor, total energy and energy per distance over labels 21/42/63. Confirm the software implementation on all 21 paths using the hash-checked original evaluator. Keep that check independent of the new equation implementation. Include the same five scale factors as conference Table 16. Use those measurements only to compare the single-disc reconstructions with the published table. No fitted coefficient, inferred seed or choice of favorable time convention.

A specific expectation before evaluation is that the software headline with its 100 m/s guard and single square root will fit the published time-warp power more closely than the stated retiming with either formula. Compare absolute errors of the three-draw means at each of the two closest map inputs already recorded. Also show the alternate maps and calendars. Do not use a new tolerance or alter the original exclusion and coverage study. The +NFZ traces are independent reconstructions. This cannot settle the performance of the energy-trained +E model, the identity of historical runs, physical flight performance, or intent. No additional training or cloud use.
