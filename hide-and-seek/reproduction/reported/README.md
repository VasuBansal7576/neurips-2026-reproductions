# Can a timer score well without giving a warning?

[Try the two tests](index.html) · [Five focal cutoffs](focus.csv) · [Timing bounds](summary.csv) · [Proof reader](proof.py) · [Full reasoning](DERIVATION.md)

**A last-step alarm can earn a high score on weighted accuracy. The reported time-weighted score requires real advance warning.** We can separate these conclusions without possessing the authors’ original detector outputs.

This is a post hoc check on [Table 1, OpenVLA on LIBERO-10](https://arxiv.org/pdf/2605.30834v2#page=6). The assigned claim concerns Hide-and-Seek against SAFE. Our historical verdict remains **inconclusive**. The timer is an uncalibrated diagnostic. It has no camera, model, training or access to a final label. It rings once if a specified action actually occurs. A success ending on that very action counts as a false alarm.

## 1 · A conditional accuracy guarantee

The [authors’ public response, W2](https://openreview.net/forum?id=iM3BORT60x&noteId=ZpBMcoJfFJ) reports 255 successes lasting 285.3 ± 77.9 steps and 245 failures lasting 520.0 ± 0.0. These numbers are new evidence for this supplement. Our separate third-party panel contains 258 successes and 242 failures. None of its episode lengths enter this argument.

Make three assumptions explicit.

1. Those summaries describe one cohort of 500 trajectories. The units are integer actions from 1 through 520. Each ± value is the episode-level sample or population standard deviation, rounded like the mean to the nearest tenth. **The response does not define that convention explicitly.**
2. Each unseen evaluation uses 150 distinct trajectories from that cohort, consistent with [Table 15](https://arxiv.org/pdf/2605.30834v2#page=26). Scores use the empirical class weights of [equation 11](https://arxiv.org/pdf/2605.30834v2#page=21). A split may repeat across thresholds or overlap other splits.
3. The evaluator allows a final-action alarm. The monitor can count the scoreable actions including the triggering one. It receives no information from the future. We use one-based action indices.

Under these assumptions every failure reaches action 520. Among successes at most 25 reach that action, even after allowing for rounding. Only these long successes can cause an error. Any subset of 150 therefore has at least **125 correct decisions**. The conditional weighted accuracy floor is **83.33%**. The paper’s unseen mean is **82.8% ± 3.4 percentage points** across three seeds. Even the largest value that could round to that mean is below 125/150. The margin is small. This is an arithmetic comparison with a printed mean, with no claim of significance, universal superiority or winning on each model run.

| Alarm at action | Remaining actions on failures | Most false alarms across 255 successes | Weighted accuracy floor on 150 | Time-weighted ceiling |
|---:|---:|---:|---:|---:|
| 420 | 100 | 64 | 57.33% | 59.62% |
| 500 | 20 | 29 | 80.66% | 51.93% |
| 516 | 4 | 26 | 82.66% | 50.39% |
| 517 | 3 | 25 | 83.33% | 50.29% |
| 520 | 0 | 25 | 83.33% | 50.00% |

Floors round down and ceilings round up here. We allow either SD convention. The guarantee first clears the printed unseen mean at **517**, the start of the final four-action window. A detector that can only score complete windows would next report at 520. At 516 there is a feasible integer example with 26 long successes. Each bound describes a separate worst case. The histograms used to certify them are synthetic. The combined moments alone cannot tell us how many false alarms actually occurred.

**What the check does not show.** At the last action the time-aware score is at most 50%, well below the reported 66.3%. There are zero subsequent actions to intervene. The full 500-episode cohort would include non-test data. Its conditional balanced-accuracy bound of about 95.10% cannot be transferred to either test split without class counts. This calculation cannot show that a trained monitor used a time shortcut. The printed accuracy floor also fails to establish a win on the 105 familiar examples, or on the separate π₀ panel. Removing the episode-SD assumption or changing the evaluation population can eliminate the guarantee.

## 2 · How early must the paper’s alarms be?

This second argument **does not use the authors’ duration statistics**. It uses [equations 10 and 12](https://arxiv.org/pdf/2605.30834v2#page=21) and the two printed means. Take a split and threshold with the paper's averaging weights, then choose a failed run uniformly within that evaluation. Assume both scores use those same cells and first-alarm times. Under this weighting the unseen Hide-and-Seek means imply the following even with rounding.

* At least **66.7%** of failures are detected.
* Detected failures have at least **48.57%** of the scored run left on average. This is conditional on detection. A method that catches few cases can have a high conditional lead.
* At least **23.9% of all failures** receive an alarm with at least **20% of the run remaining**. This statement includes missed failures in the denominator.

Why? Let B be balanced accuracy, A time-weighted accuracy, R recall and S specificity. Mean credit J counts the remaining fraction on each detected failure and zero on each miss. Then 2B = R + S and 2A = J + S. A timer ringing at the last step has J = 0. A score of 0.663 implies J is at least 0.325 after rounding, since S cannot exceed one. Combining B and A gives the stronger lead statements in [the derivation](DERIVATION.md).

Time is measured to the episode end. The physical error may have happened earlier. These statements do not establish that an intervention was possible, that every task benefits, or that a detector beat SAFE at a given warning horizon. The assumed scoring clock matters. A last detection indexed from zero instead of one earns a small positive credit.

## What the source review changed

The authors already studied unequal lengths. In the [response](https://openreview.net/forum?id=iM3BORT60x&noteId=ZpBMcoJfFJ), they removed different fractions after annotated failure onset **during training** and evaluated on the original test set. The OpenVLA Hide-and-Seek balanced accuracy remained higher than SAFE’s at all four reported settings. That is evidence on retraining robustness. Our treatment changes **when an alarm is counted at evaluation**. Their [later clarification](https://openreview.net/forum?id=iM3BORT60x&noteId=gsfITssVbN) describes timeout labeling and one detector trained jointly on the familiar tasks. We found no original split IDs, calibrated bands or feature-extraction code in those notes.

[The conference PDF](https://openreview.net/pdf?id=iM3BORT60x) and the [assigned v2](https://arxiv.org/pdf/2605.30834v2) agree on the comparison cells, scoring definitions and split sizes we checked. The [author repository](https://github.com/deeplearning-wisc/hide_and_seek/tree/849d83ce2c1a3ea9105b8a2a0acf79bafad19902) still showed a README at review time. [Our input revision](https://huggingface.co/datasets/youhan-lee/vla-fd-libero-openvla/tree/5820a42d59d105b237b85937310f0ff0ad3dd882) remains a distinct source with no dataset card or affirmative redistribution grant located. This folder includes no paper pages, embeddings, author rollouts or episode-level scores.

## Verify offline

Using Python 3.11 or later in this folder, the first command reads the numerical certificates with an independent implementation. The second redoes the optimizations and tests. Neither uses a model or a network.

~~~sh
python -B -S proof.py
python -B -S verify.py
~~~

[Design and prior knowledge](QUESTION.md) · [Separate timing question](TIMING-QUESTION.md) · [Public source facts](sources.json) · [All 520 cutoffs](frontier.csv) · [All six early-alarm curves](warning.csv) · [Independent cohort check](independent.csv) · [Computation and replay](DERIVATION.md)

The local scope files follow the completed fits and initial hand calculations. Neither is an external preregistration. The new check is separate from the prespecified detector study. Credit for the paper, public response and numerical summaries goes to Seongheon Park, Wendi Li, Changdae Oh, Samuel Yeh, Zsolt Kira, Michael Hagenow and Sharon Li, *Hide-and-Seek in Trajectories*, NeurIPS 2026. The [conference listing](https://openreview.net/forum?id=iM3BORT60x) identifies [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for the conference paper. The arithmetic, certificates and chart here are new.
