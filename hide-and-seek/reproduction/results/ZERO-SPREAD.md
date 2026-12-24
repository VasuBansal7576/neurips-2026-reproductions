# When a threshold is decided by a tie

**Post-hoc numerical diagnostic.** The shared-input SAFE-LSTM comparison is unstable. In partition 1 every one of its 376 first alarms occurred at a time where the retained calibration scores had exactly zero spread. Of those alarms, 354 were exact threshold ties. Under the frozen rule a tie triggers an alarm. The primary models and the shared-input MLP used separate bands. None of their calibration positions had zero spread.

This observation prompted the [diagnostic plan](ZERO-SPREAD-PLAN.md), fixed at 05:21:15 UTC on 12 December 2026, after reading the original grades and before running the diagnostic. The original report remains unchanged. This exercise does not show that a different threshold would be preferable.

## Recalibration diagnostic

For the affected fit only, mask the 37 seen and 9 unseen positions with exactly zero retained residual spread **before** the 10⁻⁸ stabilizer. Recompute both calibration stages using the surviving positions. Skip masked positions at inference while retaining the original raw action clock. The number of retained A trajectories stayed the same in each panel and no further zero-spread positions appeared. The test changed **230 of 765 alarm decisions** and **580 first-alarm endpoints**, counting the same trajectories at three α settings. There are 255 distinct evaluation episodes in this partition.

The table compares the original SAFE-LSTM score with the diagnostic score, in percent. Changed decisions count transitions between alarm and silence. An endpoint also changes if both rules raise an alarm at different times. This table describes only the affected partition.

| Tasks | α | Decisions changed | Endpoints changed | bACC | wACC | TWA |
|---|---:|---:|---:|---:|---:|---:|
| Seen | 0.15 | 74 / 105 | 86 | 62.24 → 66.96 | 64.76 → 64.76 | 61.35 → 56.16 |
| Seen | 0.20 | 16 / 105 | 97 | 57.78 → 66.96 | 55.24 → 64.76 | 52.89 → 56.16 |
| Seen | 0.25 | 16 / 105 | 97 | 57.78 → 66.96 | 55.24 → 64.76 | 52.89 → 56.16 |
| Unseen | 0.15 | 41 / 150 | 100 | 63.41 → 60.15 | 64.67 → 57.33 | 57.74 → 48.85 |
| Unseen | 0.20 | 41 / 150 | 100 | 63.41 → 60.15 | 64.67 → 57.33 | 57.74 → 48.85 |
| Unseen | 0.25 | 42 / 150 | 100 | 63.41 → 60.73 | 64.67 → 58.00 | 57.74 → 48.95 |

Masking and recalibrating can **increase** the number of alarms. The one-sided cutoff depends on calibration group B's maximum standardized deviations. At seen α = 0.15, omitting the zero-spread columns lowered the cutoff from 8.047 to 0.817. The detector gained 37 true alarms and 37 false alarms. Its ordinary accuracy was consequently unchanged despite 74 changed decisions. Even after masking, 515 of 554 first alarms were exact ties. The diagnostic still depends on fine numerical details. It does not identify the underlying cause, and it cannot validate the baseline as a stable measure of detection.

## How far can one partition move the mean?

Here the entries are **overall HnS minus shared-input SAFE-LSTM gaps**, in percentage points. The recalibrated gap substitutes the masked result only in partition 1. The range allows that SAFE-LSTM partition's α-averaged metric to take any value in [0,1], holding all other scores fixed.

| Tasks | Metric | Frozen gap | Masked gap | One-partition range |
|---|---|---:|---:|---:|
| Seen | bACC | +14.60 | +12.03 | +1.02 to +34.35 |
| Seen | wACC | +15.13 | +13.02 | +1.27 to +34.60 |
| Seen | TWA | +0.73 | +0.58 | −14.04 to +19.30 |
| Unseen | bACC | +5.31 | +6.33 | −6.89 to +26.45 |
| Unseen | wACC | +5.85 | +8.22 | −5.93 to +27.41 |
| Unseen | TWA | +0.28 | +3.23 | −13.81 to +19.52 |

The seen accuracy gaps cannot reverse from changing just this one baseline partition. The other four ranges contain zero. These are worst-case arithmetic ranges, with no sampling or coverage interpretation. They make no allowance for changes to other fits.

## Repeat from an authorized private run

After grading `shared4`, from the reproduction directory run the following command. Choose a new output file. It uses only the existing graded scores and Python's standard library.

```sh
python -B -S zero_spread.py --fresh "$OUT" --out "$OUT/zero-spread.json"
```

The [diagnostic code](../zero_spread.py) first matches every original threshold, alarm and metric against the audited report. It computes the masked band twice, once with the locked calibration implementation on selected columns and once with an independent order-statistic calculation on the original indices. The [aggregate file](zero-spread.json) records the six panels, counts of gained and lost alarms, ties, scores and replacement ranges. The public `verify.py` checks these counts, the score arithmetic and the derived overall gaps. The raw score sequences remain private.
