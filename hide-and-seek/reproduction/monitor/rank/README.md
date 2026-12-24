# An empty history can change a ranking without contributing a prediction

[Try a pair](index.html) · [Training results](../refit/RESULTS.md) · [Action-100 plan](PLAN.md) · [Follow-up on ties](TIE-PLAN.md)

Suppose a monitor must choose which of two robots to check. Both are doing the same task and have taken exactly 100 actions. One will fail and one will succeed. How often does the failing robot have the larger maximum risk score so far? We give one point for a correct answer, half a point for a tie and zero for a reversed order. This is within-task area under the ROC curve (AUC).

Every attempt in this third-party sample was still active at 100 actions. The initial Past score used only zeros. In the Cycle model on partition 1 it equaled or exceeded **every** subsequent score through action 100 on all 150 held-out attempts. The peak then had just one value across those attempts. All 1,483 within-task failure–success pairs tied, erasing 656 correct and 827 incorrect rankings. The score **rose from 45.18% to 50.00%**. Replacing the training sampler left 1,474 of 1,483 pairs tied in that partition.

This is an exploratory study of trained monitors on a separate cohort. The alarm test itself uses a time-varying upper boundary. The constant first value never triggered an immediate alarm in the six Past fits. Its effect here is on a different summary, the raw peak. Neither a ranking loss nor a tie diagnoses a change in the original paper’s alarm decisions.

## Align what the models see

Take 25 four-action intervals. Each score uses exactly sixteen inputs, with zeros on the left if needed. Current includes the latest observation. Past stops one observation earlier. Current at position 24 and Past at position 25 both consume observations 9 through 24. The same alignment applies to all earlier positions. We can therefore distinguish the loss of the latest observation from differences between two scoring functions on identical inputs. A final step restores Past’s shared empty score.

| Scores taken through action 100 | Cycle, peak | Replace, peak | Cycle, latest | Replace, latest |
|---|---:|---:|---:|---:|
| A · Current 1–25 | 52.22% | 50.95% | 51.31% | 52.75% |
| B · Current 1–24 | 52.23% | 51.43% | 49.36% | 51.96% |
| C · Past 2–25 | 49.59% | 47.17% | 47.76% | 45.42% |
| D · Past 1–25 | 51.24% | 52.69% | 47.76% | 45.42% |
| Earlier short-prefix HnS | 58.28% | 58.28% | 53.71% | 53.71% |
| Earlier SAFE-MLP | 55.43% | 55.43% | 55.43% | 55.43% |

The two earlier rows reuse the same reference values in both sampler columns. They use the [original comparisons](../../controls/results/landmark_tasks.csv). The score is the mean across tasks within a partition and then across three partitions. Printed cells round independently.

For maximum scores, removing the newest observation changed the mean by +0.01 and +0.47 percentage points. Applying the paired Past model to identical histories changed it by −2.63 and −4.25. Putting back the single initial constant changed it by +1.64 and +5.51. The net changes were −0.98 and +1.74. Without that constant, both trained Past models ranked pairs worse on average than their aligned Current versions. Counting seven distinct held-out tasks equally instead gave aligned differences of −3.60 and −3.84 points. On latest scores the empty prefix has no effect by construction. These are ordered arithmetic differences. They cannot isolate a universal effect of the learning rule.

## How an improvement can erase information

Let s be the empty score and x a later peak. Including the empty score maps x to max(x, s). This function is nondecreasing. It can erase a strict ordering if both values are at or below s. It cannot break a tie, reverse a pair or create a new correct ranking.

For N failure–success pairs in one task suppose G correct and B incorrect pairs become tied. The change in AUC is exactly **(B − G) / (2N)**. Integer counts suffice. Calculate this separately within each task before averaging. The pooled pair counts below answer a different question from the equally weighted AUC.

| Draws | Partition | Total pairs | Correct to tie | Wrong to tie | Resulting ties |
|---|---:|---:|---:|---:|---:|
| Cycle | 0 | 1,545 | 50 | 50 | 100 |
| Cycle | 1 | 1,483 | 656 | 827 | 1,483 |
| Cycle | 2 | 1,765 | 821 | 829 | 1,650 |
| Replace | 0 | 1,545 | 405 | 628 | 1,033 |
| Replace | 1 | 1,483 | 598 | 876 | 1,474 |
| Replace | 2 | 1,765 | 8 | 30 | 38 |

Before restoring the empty score there were zero C ties in every peak task. On a task with no previous ties, all pairs becoming tied implies the peak is constant at s. For if any value exceeded s it would need to equal every opposite-class value, contradicting the absence of ties. This confirms the complete collapse from aggregate counts alone. In the private audit we also checked the transformation on every pair directly. These are many comparisons of a small overlapping sample. They share episodes and model fits. They are not independent replicates.

## Recheck

Run from the reproduction root with Python 3.11 or 3.12.

    python -B -S monitor/rank/compare.py
    python -B -S monitor/rank/floor.py

[Integer counts](pairs.csv) recover all AUCs. In [effects.csv](effects.csv), delay = B − A, matched = C − B, empty = D − C, total = D − A. The current statistic uses the latest score, regardless of detector name. Positive, zero and negative columns count task appearances. For unsigned scores these only count how many are above zero. [Transitions](transitions.csv) give exact rational changes and [the viewer](index.html) is built from those same data. We verified the identity on 4,096 small inputs including tied values. Pair counts also matched an independent midrank implementation and 729 synthetic rankings.

With access to the exact recorded private score directory, append the option --private followed by its path to both commands. The optional pass refuses changed prediction commitments before any ranking. No individual predictions or episodes are included. A new fit can be analyzed in a separate copy by supplying its own correctly bound receipts. Results are for the specified sample and implementation only.
