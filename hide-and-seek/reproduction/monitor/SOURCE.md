# An implementation trail outside the public repository

The [June workshop record](https://openreview.net/forum?id=mQ6AOepe9B) is listed under the two versions of the [NeurIPS poster](https://openreview.net/forum?id=iM3BORT60x). Page 1 of the [workshop PDF](https://openreview.net/pdf?id=mQ6AOepe9B) links to a [workshop project page](https://anonymous-rsrch.github.io/hns/) whose Code link leads to an [anonymous snapshot](https://anonymous.4open.science/r/hide_and_seek-7790/). Its interface says April 30, 2026. We found the link after our earlier independent fits and their sensitivity analyses were complete. The workshop predates the assigned preprint. There is no evidence that the authors ran exactly this tree for Table 1.

The [NeurIPS checklist](https://openreview.net/pdf?id=iM3BORT60x#page=37) refers to an anonymous release. The [camera-ready front page](https://openreview.net/pdf?id=iM3BORT60x#page=1) and [assigned arXiv v2](https://arxiv.org/pdf/2605.30834v2#page=1) point to the [named website](https://seongheon-96.github.io/hide_and_seek_site/). Its [Code link](https://github.com/deeplearning-wisc/hide_and_seek) still showed a pending release on December 12, 2026. Both records matter when assessing what we could independently check.

## What was recoverable

The [public ZIP](https://anonymous.4open.science/api/repo/hide_and_seek-7790/zip) we read contained nine Python files totaling 30,685 uncompressed bytes. It includes no trajectories, configuration files, checkpoint, split IDs, extraction helper or license file. We distribute hashes and an original source checker. No file from the snapshot is included or executed. Download timestamps can change the ZIP hash while the uncompressed members stay identical.

The assigned setup uses a one-layer 256-unit LSTM, a sigmoid and balanced batches of 64. It specifies a 50-epoch warmup and 300 epochs in total for OpenVLA. Sections 4.1 and 5.1 describe scoring from a prefix through the current time. The paper leaves several details to the implementer.

| Question | Evidence in April snapshot | Treatment in our independent study |
|---|---|---|
| What is in a score? | With positive history n, model/lstm.py lines 45–57 left-pad by n zeros and take the n tokens ending just before the current token. | A causal suffix includes the current pooled feature, using fewer than 16 vectors at the beginning. |
| What happens at the first score? | With the finite-history branch, a zero initial state and dropout off, every first window consists of the same zeros. | The first pooled observation is available. |
| How are examples sampled? | train.py lines 7–50 include class-balanced sampling with replacement, followed by a shuffle. Lines 238–255 create a balanced loader and then overwrite it with a generic loader. | The frozen sampling rule cycles through each class, reshuffling on exhaustion. Every batch is balanced. |
| Are the losses consistent? | train.py lines 53–112 refer to top-one episode scores for the between-episode hinge and a detached largest signed rise for the within-failure hinge. The post segment starts on the upper side of that rise. | Those ideas, margins and pooling order agree. The helper for the masked top score is missing and the training calls do not establish how the warmup was used. |
| What calibration is plausible? | The one-sided functional predictor uses interpolation for the band multiplier. Its Tfunc path takes a corrected rank for trimming and adds 10⁻⁸ to the pointwise spread. | These choices agree with our SAFE-style fit. The archive does not identify the data split or prove which predictor path ran. |

## Why we do not run the archive

Parsing the bytes as Python fails at model/lstm.py line 44 and train.py line 84. In an in-memory copy solely for static analysis we drop one isolated equals sign and the trailing letter e following the default margin. More obstacles remain. The base class, loader, splitter, configuration and masking helper are unresolved. The training function is called with arguments that its signature cannot accept. The loss calls expect pairs although their definitions return single tensors. No metric-producing loop follows the last evaluation-mode switch. The archive can establish which operations are written, with no proof that any particular branch executed or how the code reached this state.

The earlier independent study, its original interpretation and its hardware receipts are unchanged. This source check does not turn a different rollout cache into the 500 historical trials and gives no new redistribution terms for that cache.
