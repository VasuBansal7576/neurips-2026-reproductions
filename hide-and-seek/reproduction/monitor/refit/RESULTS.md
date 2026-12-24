# Catching fewer failures can still raise balanced accuracy

[Try the detector comparison](../index.html) · [Training protocol](../REFIT.md) · [Code snapshot](../SOURCE.md) · [All comparisons](results/contrasts.csv)

**What changed.** We trained 12 new monitors, one for each combination of four choices and three partitions, on our existing third-party set of 500 attempts. A recovered workshop code fragment suggested testing whether the risk score includes the most recent observation. The fragment omits the data and settings and has incompatible code paths. We wrote both versions independently and report both. The main independent replication and its inconclusive verdict remain intact.

**What held up.** On familiar tasks the new Hide-and-Seek (HnS) detectors had lower balanced accuracy than SAFE-MLP in all 12 partition averages. On unfamiliar tasks changing the input window switched the mean ordering under both training samplers. Yet HnS caught fewer failures in all 12 unfamiliar-task partition averages. Its positive mean comparisons came from leaving more successful runs alone. Average time-weighted accuracy was lower in all four of those comparisons.

## Give both detectors the same attempts

Each pooled observation covers four robot actions, allowing a partial final group. Current sees up to sixteen observations including the latest. Past sees only the previous sixteen. Both feed explicit zeros for missing observations. Cycle shuffles and exhausts each class before cycling. Replace draws independently with replacement. Each batch includes 32 failures and 32 successes. Initial parameters, split, training examples available and balanced class totals match across conditions. Every paired Current and Past model received identical draws in the same order. Cycle additionally matched the original HnS draws. We reuse the previously trained SAFE detectors. HnS and SAFE-MLP have different inputs and clocks. For a shared-input reference, see the shared4 MLP rows in the full table.

Balanced accuracy is the average of the failure detection rate and the fraction of successes left alone. The following differences are HnS minus SAFE-MLP in percentage points. Each partition averages the same three calibration levels. The final column reports the mean and sample standard deviation across the three overlapping partitions. It is descriptive spread. The three folds are not independent samples of the world.

| Tasks | Draws and observations | Partition 0 | Partition 1 | Partition 2 | Mean ± SD |
|---|---|---:|---:|---:|---:|
| Familiar | Cycle, Current | −8.79 | −4.72 | −1.63 | −5.05 ± 3.59 |
| Familiar | Cycle, Past | −0.04 | −5.57 | −5.70 | −3.77 ± 3.23 |
| Familiar | Replace, Current | −6.32 | −5.65 | −5.78 | −5.92 ± 0.35 |
| Familiar | Replace, Past | −12.41 | −20.11 | −5.32 | −12.61 ± 7.40 |
| Unfamiliar | Cycle, Current | −4.71 | −7.68 | +10.86 | −0.51 ± 9.96 |
| Unfamiliar | Cycle, Past | −1.18 | −0.46 | +8.82 | +2.40 ± 5.58 |
| Unfamiliar | Replace, Current | −6.73 | −17.18 | +4.49 | −6.47 ± 10.84 |
| Unfamiliar | Replace, Past | −4.66 | −8.78 | +16.60 | +1.05 ± 13.62 |

Every model choice has the same sign within a given partition. The two positive means for unfamiliar tasks depend on partition 2. Averaging only partitions 0 and 1 gives −0.82 and −6.72 points for the two Past models. This is an influence diagnostic after seeing the results. All three partitions remain in the estimates.

## Where the unfamiliar-task gains come from

| HnS minus SAFE-MLP | Failures caught | Successes left alone | Balanced accuracy | Ordinary accuracy | Time-weighted accuracy |
|---|---:|---:|---:|---:|---:|
| Cycle, Current | −24.27 | +23.25 | −0.51 | +0.07 | −0.93 |
| Cycle, Past | −12.42 | +17.21 | +2.40 | +3.04 | −1.59 |
| Replace, Current | −24.28 | +11.34 | −6.47 | −5.56 | −3.37 |
| Replace, Past | −21.86 | +23.96 | +1.05 | +1.63 | −0.67 |

For example, at Cycle/Past the gain in specificity was 17.21 points while detection fell 12.42. Averaging them before rounding gives +2.40. The time-weighted measure instead discounts late warnings in proportion to the time remaining. See the [earlier deadline analysis](../../controls/DEADLINE.md) for the effect of unusually predictable failure lengths in this collection.

Changing from Current to Past moved familiar-task balanced accuracy by +1.28 points for Cycle and −6.70 for Replace, a difference of −7.98 points between effects. On unfamiliar tasks the changes were +2.91 and +7.52 with a +4.62 point interaction. Effects are calculated before rounding. Comparing Current/Cycle with the original model, adding explicit leading zeros gave +3.64 and +2.59 points respectively, with the unfamiliar-task difference ranging from −5.98 to +11.98 across partitions.

## An empty start matters for one summary and leaves another unchanged

The six Past fits each produced exactly one distinct first score across all 290 nontraining attempts in that partition. Each Current fit produced 290. No Past first score triggered an alarm. On these measured scores neither a strict comparison nor converting the band to binary32 changed any crossing. Removing the first position during both band fitting and evaluation changed no Past alarms. In the Current models this removal led to six lost alarms, one new alarm, nine earlier and 64 later first alarms. These totals are across correlated records including repeated calibration levels. See the [numerical argument](ROUNDING.md) for why this outcome was not guaranteed.

We also asked a different, exploratory question after grading. Can a detector rank ongoing failures at action 100 within the same task? In one of the six Past fits, adding its constant first value to the peak erased every one of 1,483 comparisons while improving its average ranking score. The [pair audit](../rank/README.md) shows the independent check on matched inputs and explains why this can coexist with unchanged alarm decisions.

## Evidence and limitations

The single attached call passed the time-only gate with 936.89 seconds left against 819.02 required. It completed all 12 fits, 3,600 epochs and 14,400 updates. The receipt binds the training code and both logs per fit. The two scoring implementations agreed on main and strict settings. The [72 main panels and three alternate grading rules](results/panels.csv), [updates](results/updates.csv.gz), [run](results/run.json) and [1,000 summaries](results/contrasts.csv) retain the denominators, totals and paired variations. The [offline verification](../README.md) checks the evidence without accessing the cloud.

The paper's exact data, implementation settings, split identities and policy weights remain unverified. These tests inherit the original sample’s feature and timing uncertainties. We trained on existing recorded representations and made no new robot rollouts. The results do not establish how the authors generated their numbers or a reliable advantage on other tasks.
