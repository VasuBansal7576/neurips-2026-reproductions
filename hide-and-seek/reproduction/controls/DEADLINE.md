# What would a free last alarm do?

This stress test is **post hoc**. The 24 fits, all four arms, clock controls, the directions of their differences and all upstream lengths were already known. In particular, all failed trials in this independent panel lasted exactly 520 actions and all successful ones ended earlier. The sign changes below are mathematical predictions from those known facts. Verification on the saved alarms checks the arithmetic and the one-based clock. This is not new validation data, a trained method, a real-world recommendation or a replacement for the main scores.

## One change to every monitor

Play any detector as recorded. If it has not sounded and the robot is acting at action 520, sound once. The only extra input at run time is the action count. The monitor never queries the final label or the eventual duration. It works if that action is observable at the deadline and the dataset's final time point is scoreable. It gives **zero** moves to intervene on rescued misses. Check every original detector, both roles, three overlapping splits and all three calibration choices. Keep real prior crossings. Do not train, tune or change calibration.

For fixed deadlines compare 520 with 516 (the previous complete four-action window), 500 and 420 (20 and 100 moves left). These times also align with the monitors that use four actions per score. For the earlier triggers, a new alarm may create a costly false positive or advance an already timely detection. Report both. The 520 rule is sufficient for the exact identity. Keep the warning time relative to timeout distinct from time relative to an actual mistake.

## Identity

Suppose F failures all end at D and S successes end by D. Let M be the number of missed failures and B the number of previously unflagged successes still active at D. Adding the last alarm changes the scores by

```text
balanced accuracy    M/(2F) − B/(2S)
weighted accuracy    (M−B)/(F+S)
time-weighted score  −B/(2S)
positive-lead hits   0
```

The extra detections arrive at t = D, with exactly zero failure credit. If B = 0 this can only improve or preserve both accuracy metrics, and has no effect at all on any strictly early decision. The new balanced accuracy is (1 + specificity)/2. A comparison of two edited detectors now depends **only** on which one leaves more successes alone. The edited result need not preserve the published ordering. The paper's own time-weighted accuracy avoids this particular zero-lead reward.

For example, against the main SAFE-MLP on the new tasks, Hide-and-Seek gives up about 30 percentage points of ordinary recall but leaves about 24 points more successes alone. The unchanged models have a negative average balanced accuracy difference. Once both get this last alarm, a positive difference of about 12 points follows mechanically. Check the same sign across all three SAFE-MLP streams. The familiar-task calculations and the other models are reported whatever the sign.

The ten related panels together have just one successful completion at 520, out of 2,604 successes. Without observing any detector scores on the other nine, B for that pooled collection can only be zero or one. The largest loss in pooled time-weighted accuracy from the terminal alarm is therefore 1/(2 × 2,604). Repeated trajectories, heterogeneous success rates and unknown prediction overlap preclude treating this as a population guarantee. Shorter failed attempts or a different simulator clock invalidate the premise.

## Checks

Keep the original panel records, edited counts, total remaining failure actions, newly detected and advanced alarms, false positives and positive-lead counts. Verify independently from these aggregates using exact fractions. Also compare the strictly calibrated timer in the earlier [clock plan](CLOCK-PLAN.md) against the unchanged scores. It uses successful calibration lengths only. This test is separate from the hindsight limits at fixed false-alarm costs. No new method is added to the paper's table.
