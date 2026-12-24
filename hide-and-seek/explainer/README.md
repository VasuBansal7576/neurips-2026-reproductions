---
title: Which action went wrong?
emoji: 🥤
colorFrom: green
colorTo: yellow
sdk: static
app_file: index.html
pinned: false
tags:
- arxiv:2605.30834
- neurips-2026
- robotics
---

# Which action went wrong?

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-alarms-2605.30834) · [Paired alarm dataset](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-data-alarms-2605.30834) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-trace-alarms-2605.30834)

A detector learns from two whole-run labels. Both runs start alike, yet one ends in a dropped cup. In [Section 4 of Hide-and-Seek in Trajectories](https://arxiv.org/html/2605.30834v2#S4), the loss compares the highest scores and uses the largest increase as a provisional split within a failed run.

Open [the interactive page](index.html) offline or in a browser. It needs no model, account, external library or data download.

1. Select **Every step**. The failed run receives an upward push even during the approach.
2. Select **Peaks only**. The strongest evidence on each run carries the direct gradient.
3. Select **Peaks + jump**. Move the late increase between 0.19 and 0.20. A small change moves the estimated boundary from window 4 to window 8. At a larger gap the extra loss switches off.

The example uses constructed scores. Each arrow gives the sign of the loss-reducing change for one score, holding the others fixed. A trained network can change many scores at once through its shared parameters. The onset estimate is a training heuristic. The runtime alarm uses a separately calibrated threshold.

The uniform option illustrates binary cross-entropy as an objective-only control. Figure 4a of the paper uses a separate uniform margin loss. The SAFE-MLP baseline uses cumulative increments and a different loss. See [Appendix G.3](https://arxiv.org/html/2605.30834v2#A7.SS3) for the baseline equations. A comparison of numerical losses across modes cannot establish which model detects failures more accurately.
