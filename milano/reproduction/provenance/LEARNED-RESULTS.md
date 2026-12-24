# Does the learned run resemble the appendix?

[Analysis plan](LEARNED-CHECK.md) · [numeric data](../diagnostics/learned-check.json) · [scoring code](../src/learned_check.py) · [rerun instructions](../REPRODUCE.md)

These follow-up measurements describe OT-CFM +NFZ on the same original single-disc trajectories. They have no effect on the Table 1 verdict. The paper reports the additional metrics in [Appendix N.1 Tables 7 and 8](https://arxiv.org/pdf/2605.13063v1#page=41).

| Metric | Reported | Measured mean ± population SD |
|---|---:|---:|
| Occupancy L1 | 0.438 ± 0.002 | 0.4357782 ± 0.0038980 |
| Fourier discrepancy | 0.0037 ± 9e-05 | 0.0036013 ± 0.0000283 |
| Maximum depth | 0.008 ± 0.01 | 0.0233933 ± 0.0090880 |
| Entries | 2.67 ± 2.5 | 6.6666667 ± 0.9428090 |
| Dwell (s) | 0.27 ± 0.25 | 0.6666667 ± 0.0942809 |
| Length inside | 3.87 ± 0.3 | 4.1830025 ± 0.5337744 |

Occupancy L1 and Fourier discrepancy are other ways of comparing the same paths with the target. Fourier discrepancy uses eight modes on each axis and the evaluator’s elapsed-interval convention. Maximum depth is the greatest sampled penetration. Entries count outside-to-inside transitions plus an initial inside point. Dwell uses the released time scaling of 0.1 seconds per sample. Length is measured along the piecewise linear trajectory clipped to the disc. Sampling one position every time increment cannot rule out crossings between observations.

## Spatial comparison away from the disc

[Figure 10](https://arxiv.org/pdf/2605.13063v1#page=45) shows seed 21 with approximately 0.01% inside and two entries. Our seed 21 has 6 / 25,400 points inside (0.023622%) and 6 entries. The test below evaluates whether the shared release draw of directions gives a closer shape to the panel than the first fresh draw. A fitted field, model arithmetic and training randomness all affect the actual positions. The registration uses a fixed projection and excludes the disc, labels and central region. We neither transform nor align the trajectories to maximize the score.

| Fit | Evaluation draw | Observed foreground within 3 pixels | Path samples within 3 pixels of foreground |
|---:|---:|---:|---:|
| 21 | 42 | 18,561 / 18,749 (99.00%) | 3,863 / 3,863 (100.00%) |
| 21 | 1001 | 8,392 / 18,749 (44.76%) | 2,516 / 4,185 (60.12%) |
| 42 | 42 | 15,796 / 18,749 (84.25%) | 3,689 / 3,882 (95.03%) |
| 42 | 1001 | 8,283 / 18,749 (44.18%) | 2,576 / 4,184 (61.57%) |
| 63 | 42 | 15,737 / 18,749 (83.94%) | 3,730 / 3,858 (96.68%) |
| 63 | 1001 | 8,341 / 18,749 (44.49%) | 2,577 / 4,182 (61.62%) |

The middle column of measurements uses the observed foreground as denominator. The last uses retained projected samples. The threshold is 32 on the maximum absolute RGB channel difference. The [full file](../diagnostics/learned-check.json) gives all 54 combinations including thresholds 20 and 44 and distances 2 and 4 pixels. With draw 42, fit 21 covers 99.00% of the selected foreground, compared with 44.76% using draw 1001. Fits 42 and 63 also cover about 84% with draw 42. The broad geometry is consistent with shared directions. The comparison excludes the very region where a few near-boundary points can change the violation count. This comparison cannot identify historical checkpoints. The [comparator analysis](BASELINE.md) evaluates a different printed panel with the same procedure. No paper figure is redistributed.
