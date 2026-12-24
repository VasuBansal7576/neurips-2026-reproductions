# Can every episode alarm before the detector sees anything?

This is a numerical check of the [declared first-position control](../REFIT.md). The earlier experiments and synthetic tests are known. No real padded refit output is available at the time of this calculation. It does not establish the numeric behavior of the unpublished training run.

## One identical input

In a model using exactly the 16 **previous** observation windows, the first input is 16 copies of the zero vector. With fixed weights, a common initial state and deterministic evaluation, every episode should therefore have the same first score. Batch shape and finite arithmetic could break bitwise identity, so the audit counts the actual distinct float32 values. The following argument is conditional on one common value s, including all calibration and evaluation calls.

The upper functional band takes a calibration mean plus a multiplier h times a spread, with an additive adjustment ε = 10⁻⁸. At the first position the mean is s and every residual is zero. At that position every calibration example in the second group has standardized residual zero. A maximum over positions is at least zero and the quantile of these maxima therefore has h ≥ 0. The first upper boundary is

    b = s + h ε.

This describes our one-sided calibration with final-value padding. The immediate consequences depend on how b is stored.

- If b is strictly larger than s, no episode triggers at the first position. If b equals s, a non-strict crossing triggers every episode. A strict crossing triggers none in both cases.
- For s a finite float32 value, let u be its next float32 neighbor above s. At round-to-nearest, ties-to-even, converting the already calculated boundary to float32 returns s if the boundary is below (s + u)/2 and rounds to u or above if it is higher. Exactly at the midpoint, the low mantissa bit of s decides which neighbor is kept. This calculation uses the actual computed boundary, so it includes any preceding arithmetic rounding.
- At s = 0.5 the upward gap is 2⁻²⁴. A multiplier of 1 gives a boundary of 0.50000001 in high precision. Converting that boundary to float32 makes it exactly 0.5. With a non-strict comparison the two decisions differ. The first score then predicts only the threshold convention.

## Metric footprint

If every evaluation alarms on the first pooled window, sensitivity is one and specificity zero. Balanced accuracy is exactly one half, ordinary accuracy equals the failure fraction, and time-weighted accuracy is ½ × (1 − 4/520) for this dataset because every failure lasts 520 actions. Even a high early-warning rate can then convey no episode-specific information.

This implication alone would not justify changing a threshold after seeing the results. The four evaluations use fixed, explicitly labeled choices. Timing and the class of the false alarm matter. [Executable checks](rounding.py) cover both sides of midpoint ties, all four comparisons, and the constant-input metric identity.
