# What can Figure 4 establish without the seed logs?

[Change the assumptions](index.html) · [Raw plot coordinates](coordinates.json) · [Moment checks](moments.json) · [Finite-panel bounds](bounds.json)

**Two things survive inspection.** The prediction-error panel changed between paper versions. One simple arithmetic explanation fits every method. Other explanations also work. Separately, under the sample-standard-deviation interpretation, the newer graph forces every WAV error below every Random error for either four or five observations. The latter statement depends on the meaning of the whiskers.

This is a post hoc consistency audit of published figures. It does not supply the missing historical seeds, data, action path or training results. The independent experimental verdict is unchanged. Nothing here establishes that an observation was removed.

## Which panel?

The [v1 PDF, pages 9–10](https://arxiv.org/pdf/2604.01985v1#page=9) puts prediction error on the right. The [v2 PDF, page 7](https://arxiv.org/pdf/2604.01985v2#page=7) moves it to the middle. Both describe five seeds and emphasize round two. The vertical axis starts at zero in the earlier plot and one in the later one. Read the values against each plot's own axis.

The [source reader](extract_pdf.py) checks the PDF hashes and reads only the specific embedded vector plots and common legend. It verifies color order, three labeled ticks per panel, bar positions, symmetric stems and all 20 whisker caps. The initial lead came from a separate comparison of the [earlier SVG](https://arxiv.org/html/2604.01985v1/05_active_learning.svg) and [later SVG](https://arxiv.org/html/2604.01985v2/05_active_learning_x.svg). These are different renderings of the same publications. There is no new seed in this analysis.

| Method | v1 mean | v1 half-span | v2 mean | v2 half-span | Implied value if one observation was removed |
|---|---:|---:|---:|---:|---:|
| Random | 2.004444 | .371419 | 1.8570925 | .197955 | 2.59385 |
| Uncertainty | 1.577848 | .136956 | 1.5573350 | .149010 | 1.65990 |
| Progress | 1.523226 | .136159 | 1.5010225 | .146398 | 1.61204 |
| WAV | 1.314680 | .066271 | 1.3132425 | .076433 | 1.32043 |
| Oracle | 1.292724 | .037381 | 1.2924575 | .043158 | 1.29379 |

Digits here describe the PDF drawing, without implying this degree of experimental precision. Only a common round-two seed whose loss matches *each* last-column value would support a common omitted-run explanation in genuine logs. These are conditional predictions, never recovered losses.

## What would changing one observation imply?

For n observations let m be the old mean and r the new mean after removing a single observation. The implied value x = nm − (n−1)r follows from the sum. The change in the centered sum of squares must be n(n−1)(m−r)². For **sample SD** half-spans h and g, the five-to-four condition is

```text
4h² − 3g² = 20(m − r)²
```

[The interval checker](moments.py) allows ±0.000001 PDF point on each relevant drawing coordinate and uses exact rational endpoints. For symmetric error bars it tests centered sums of squares equal to (n−1)h², nh² or n(n−1)h², respectively for sample SD, population SD and standard error computed from sample SD. Of 588 one-deletion settings across sizes 3–100, both directions and those three conventions, only v1 five to v2 four with sample SD contains zero residual for every method. The maximum absolute nominal residual in that setting is 1.27 × 10⁻⁸ or less. Under population SD or standard error the corresponding maxima are 0.0988 and 1.855. This calculation does not assign probabilities to explanations.

**What else fits?** At a fixed count of five and sample SD, changing just one value cannot explain the WAV and Oracle panels. The implied old and new values would exceed the mathematical limits on an individual deviation. But retaining three common values and changing two fits all five methods with real-valued examples. Take the common three equal to r. For the older pair take mean (5m−3r)/2 and squared half-difference [4h²−7.5(m−r)²]/2. For the newer pair take mean r and squared half-difference 2g². The computed examples have nonnegative values and project inside the plotted rounding intervals. This proves the image cannot settle the seed count.

**A stronger conditional check.** A [May runner's summary](https://github.com/world-action-verifier/wav_minigrid/blob/59ecb2e884971a11e884014cbe05fa6bea97d58b/exps/wm_active_learning.py#L302-L310) prints five decimal places. If those numbers were averaged, the v2 means are consistent with four observations and inconsistent with five. [Its CSV](https://github.com/world-action-verifier/wav_minigrid/blob/59ecb2e884971a11e884014cbe05fa6bea97d58b/exps/wm_active_learning.py#L270-L274) also stores the metric without formatting it to five places. The graphing source is unknown. [The integer checker](grid.py) constructs at least two artificial four-value examples per method, each extendible by the implied fifth value, and verifies both original plots within half a millionth of a PDF point under a fixed nominal scale. The [receipt](grid.json) publishes counts and errors only. Those examples demonstrate nonuniqueness.

## What does the graph imply about performance?

Lower prediction error wins. Suppose the plotted values are simple means of equally sized panels with symmetric sample SD whiskers. The minimum number of strict wins for WAV on any matching of the individual values is as follows.

| Readout | Against Random | Against Uncertainty | Against Progress | Oracle wins against WAV |
|---|---:|---:|---:|---:|
| v1, five | 4 / 5 | 4 / 5 | 3 / 5 | 1 / 5 |
| v2, four | 4 / 4 | 3 / 4 | 2 / 4 | 1 / 4 |
| v2, five | 5 / 5 | 3 / 5 | 3 / 5 | 1 / 5 |

The worst possible gap between the smallest Random error and largest WAV error in v2 is bounded below by 0.1322 for four and 0.0530 for five, allowing plot rounding. With population SD and five observations four WAV wins are guaranteed. With standard errors and five observations only three are guaranteed. The mean ordering stays the same. No confidence interval or population-level superiority follows from this calculation.

For a proof, let D be the per-pair error of the higher-mean method minus that of the lower-mean method, with mean d > 0. Let R be the sum of the two centered vector lengths. By the triangle inequality, D's centered sum of squares is at most R². If k differences are nonpositive, their mean is at most zero. Distributing the remaining positive mass equally gives a centered sum of squares of at least nkd²/(n−k). Thus k ≤ nR²/(nd²+R²). [The implementation](bounds.py) uses the smallest gap and largest R consistent with plot precision. For all 36 individual comparisons the bound is attainable separately, using two oppositely ordered levels. No assumption of joint attainability across methods or revisions is needed.

## Replay

From this directory, the following runs entirely offline using Python 3.11 or later. It verifies the figure records, calculations, controls and standalone page.

```sh
python -B -S verify.py
```

For the additional source check, fetch the linked v1 and v2 PDFs as local files. With `pypdf==6.11.0` available run `python -B extract_pdf.py /path/to/v1.pdf /path/to/v2.pdf`. The paper files are not redistributed. To rebuild each JSON or HTML file, use `--emit` on its corresponding script.

[Initial plan](PLAN.md) · [Follow-up plan](BOUNDS-PLAN.md) · [Negative controls](test_audit.py) · [Source and replay receipt](verify.log). The initial SVG lead and approximate values were known before the PDF checks. The lower-bound analysis came later. Neither is a preregistered reproduction endpoint.
