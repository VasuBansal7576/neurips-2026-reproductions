# Can an alarm beat a timer?

This is a secondary negative-control study alongside an independent implementation of Hide-and-Seek. It uses one third-party OpenVLA panel, plus related panels for the timing control if lengths can be independently authenticated. Nothing identifies the original historical runs.

## Starting information

We know s7 metadata already. It has 258 successful trajectories ending between 147 and 517 actions and 242 unsuccessful ones all ending at 520. The original discovery audit noted perfect bACC at 520, and three successful trajectories lasting at least 500. These observations inspired this study and are exploratory. No other seed's length panel, newly fitted model score, or third-party detector score has been inspected for this study. The three partitions are fixed by SHA-256 69c58c463233a6fe3a78f6db9dedfa384b32cc8c28295b4715f2643e2e5dfd41. Primary model and calibration choices remain the separate implementation's responsibility. No threshold may be selected to improve an observed test metric.

## Estimands fixed now

Use one-based action endpoints. A decision at t is possible iff an action t was produced. It uses no completed length or success flag at inference. Report three simple controls (always alarm on the first action, never alarm, alarm at 520) and the previously seen 500 control. Also fix one timer for each partition and nominal alpha in {0.15, 0.20, 0.25} using **only successful calibration cases**. With m such cases, choose the ceil((m+1)(1−alpha))th shortest duration plus one. If the index exceeds m, never alarm. Use the same frozen threshold for both seen and unseen tests. Repeat at four-action endpoints by rounding upward, no partial-window warning for that timer. This is a matched-resolution sensitivity. No exchangeability or conditional coverage assertion.

Grade bACC, ordinary proportion correct (the wACC used here), and one-based TWA = half of specificity plus half the mean over failures of (1−t/T) for an alarm, zero credit for a miss. Give confusion counts. At each lead L in {0,20,50,100,200}, keep full-trajectory false alarms on successes. Credit a failure only if the first alarm occurred by T−L inclusive. **Primary additional question** on unseen tasks with L=100. Give all three separate split results at alpha=.20 and the equal mean across splits. Report other splits and alphas as sensitivities. Never pool overlapping tests as independent episodes.

At each observed false-positive count on successes, find the greatest timely recall for a time-only deterministic threshold on the same panel, plus an upper bound for random mixtures using the upper concave hull. Also do this with mean failure credit in place of recall. Give signed excess of each method over each envelope. These are intentionally strong hindsight upper bounds on a shared timer independent of task, observations and outcome. They are not deployable fitted timers. A second, even stronger bound allows a timer per task with a shared false-positive budget, via discrete optimization or fractional relaxation. It can exploit label composition on test tasks, so it is diagnostic only. Provide separate per-task values where both classes exist. A result above the bound reveals information beyond that family of timers on these samples. Below the bound does not prove the model only uses time. Avoid claims about all robots, onset time, causal mechanisms, and intervention success.

## Additional cohorts

Check all other public sNNN seeds (101,202,303,404,505,606,707,808,909) only where action lengths and success flags can be obtained without bulk downloads. Accept explicit raw step metadata linked to each (task,episode), or demonstrably lossless indexing. Never equate a five-step pooled length with exact action length. Require 500 unique keys and authenticated structure per seed. Test the simple controls, the calibration timer and lead curves. Show missing cohorts and discrepancies. Check for duplicated rollouts or reused initializations where metadata permits. These sensitivity panels share tasks and potentially the same pipeline and are not independent training replicates.

## Validation

Bind inputs by public revision, source digest and local extraction checks. Retain derived small records and own code only. Check thresholds and aggregate grades with a second implementation. Verify the envelope against enumeration on small tied adversarial cases. No third-party detector score, weight or privately sourced data enters any comparison. Any exploratory additions beyond this plan will be marked.
