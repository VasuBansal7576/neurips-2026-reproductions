# Which part of a detector difference is a delay?

Secondary analysis designed after reading the stored-score results and all four new trained models’ alarm aggregates, before computing their action-100 rankings. We also know the [previous study’s landmark results](../../controls/LANDMARK-PLAN.md). This is a descriptive explanation, separate from the original decision. No fitting, threshold selection, extra data or compute allocation.

## Question and time point

Keep the previous diagnostic’s primary time point of **100 completed actions** on unfamiliar tasks. All 500 attempts were active at this time, and both 96 and 100 are boundaries of complete four-move intervals. Within each held-out task and partition rank the eventual failures above the successes. One correct ranking earns 1, a tie ½ and an incorrect one 0. Average over pairs within a task, then equally over tasks within a partition, then equally over the three overlapping partitions. List the partition values, the equally weighted mean across distinct tasks averaging repeated appearances within task, and the number of positive, zero and negative task-by-partition gaps. Use both samplers. Keep the same peak and latest-score summaries as the previous study, with peak as the leading summary. Report all comparisons.

## Exact accounting

Use one-based pooled indices. At observation 25 a Current network consumes observations 10–25. Past consumes 9–24. At observation 24 Current consumes 9–24, exactly the same sixteen four-move means. More generally the input of Past at j+1 equals that of Current at j, including leading zero vectors. This statement is about input arrays. Independently trained weights can give them different scores.

Take each detector’s maximum over the indicated inclusive positions. Compute within-task pair rankings for these four cases.

1. A uses Current 1…25. This is available after 100 actions.
2. B uses Current 1…24. The same model has lost the most recent observation.
3. C uses Past 2…25. Every input is aligned to B. The learner and fitted weights have changed.
4. D uses Past 1…25. Past has regained its initial score from the all-zero context.

For each task, the Past minus Current gap D − A equals (B − A) + (C − B) + (D − C). Report these respectively as loss of the newest observation, change of fitted scoring functions on identical inputs, and addition of the constant prefix. This is an ordered arithmetic decomposition. It does not uniquely identify causal shares. Repeat with the latest score per range. There C and D must agree. No score after action 100 is used. Report paired differences to the earlier primary HnS and SAFE-MLP at the same landmark for context.

## Falsifiers

Verify all 12 private score digests against the delivered receipts, split keys against the locked split map, labels, order-independent identities and durations across learners, full four-move prefixes, and the one-value first Past score. Require tied pair comparisons and grouped midranks to yield the same numerator. Require all task counts to agree with the public original and both statistics to pass the accounting identity. Comparisons use exact rational denominators. Verify a toy matched-input construction for all 25 observations, including the transition to full context. Preserve only task-level pair counts, tied pairs and summaries in addition to the existing public training commitments. No attempt identifiers, durations, labels or individual scores. Seven tasks occur across nine appearances. Do not interpret them as independent trials or generalize a rank to an alarm threshold.
