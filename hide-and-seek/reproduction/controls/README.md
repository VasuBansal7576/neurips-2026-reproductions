# How early can a robot tell it will fail?

[Try the last alarm](deadline.html) · [Explain the time score](balance.html) · [Change the warning time](index.html) · [Trade missed failures against false alarms](tradeoff.html) · [Table 1 reproduction](../README.md) · [Source checks](PROVENANCE.md) · [Compute and logs](compute/README.md)

Suppose the simulator stops at 520 actions. A monitor that waits until action 520 can be almost perfectly accurate and give the operator no time at all. What evidence of trouble is there **earlier**, while both a successful and an unsuccessful attempt are still in progress?

These are secondary tests using our own detector fits and independent, archived robot inputs. The [paper](https://arxiv.org/abs/2605.30834v2) itself measures warning time and also discusses failure onset. We address a different concern about what an elapsed-time rule can achieve in this evaluation. We have no annotated onset labels and conduct no physical intervention.

## Can the ranking change with zero extra warning?

Add the same rule to both trained monitors. If neither success nor an earlier alarm has ended the decision by action 520, warn at action 520. At run time the additional trigger sees only that the robot is still acting. On this dataset, all 242 failures last exactly 520 actions. All 258 successes finish earlier. The rule can therefore turn every complete miss into a counted detection, with **zero actions left to intervene**.

| New tasks, three splits and three calibration settings | Original balanced accuracy | Add a last alarm | Time-weighted accuracy either way | Caught at least 100 actions early either way |
|---|---:|---:|---:|---:|
| Hide-and-Seek | 71.49% | 88.88% | 57.96% | 60.58% |
| SAFE-MLP, main | 74.59% | 77.04% | 57.09% | 88.72% |
| SAFE-MLP, identical inputs | 74.23% | 79.27% | 54.19% | 80.78% |
| SAFE-MLP, last-labelled | 75.40% | 78.73% | 54.41% | 81.61% |

The balanced-accuracy ranking of the means reverses against all three SAFE-MLP streams. Of 144 detector, task group, split and calibration combinations, 140 improve on balanced accuracy. **None** changes any positive-lead count or time-weighted score. With full recall the new balanced accuracy depends only on false alarms. The paper's timing metric specifically avoids rewarding this last instant. The check was devised after observing the scores and does not replace any result. It relies on counting a final action as scoreable. The same ordering on new tasks persists at action 516, the previous full four-action window. At that point there can be additional false alarms and the timing metric can move.

[Compare four trigger times](deadline.html) · [Proof and limitations](DEADLINE.md) · [All 576 comparisons](results/deadline_edits.csv) · [Means](results/deadline_means.csv)

**A clock fitted without test outcomes** gives a more practical comparison. Take the prespecified rank of the successful calibration durations and sound one move later if the trial is still active. The nine resulting s7 trigger settings range from 313 to 428. In all 18 comparisons the clock has higher balanced accuracy than unchanged Hide-and-Seek. But it earns lower average time-weighted credit in both task groups. Different rules carry different false-alarm costs. The three splits reuse trajectories and tasks.

| Tasks | Clock bACC | Hide-and-Seek bACC | Clock TWA | Hide-and-Seek TWA |
|---|---:|---:|---:|---:|
| Familiar | 88.51% | 77.79% | 54.95% | 59.30% |
| New | 86.16% | 71.49% | 52.60% | 57.96% |

[Timer measurements](results/calibrated.csv) · [Score check](results/clock_reference.csv). On the other nine panels the separately calibrated timer's mean balanced accuracy on new tasks ranges from 83.91% to 90.60%. Only s7 has our detector fits. The other panels overlap and provide timing controls alone.

## One clock, ten related panels

An alarm at action 420 means “the robot has issued a 420th action.” The monitor uses only elapsed steps and whether the attempt is still active. Every recorded failure reached 520. More warning comes at the cost of more false alarms.

| Alarm move | Actions left before timeout | Failures caught | Successful attempts flagged | Balanced accuracy |
|---:|---:|---:|---:|---:|
| 320 | 200 | 2,396 / 2,396 | 651 / 2,604 | 87.50% |
| 420 | 100 | 2,396 / 2,396 | 185 / 2,604 | 96.45% |
| 500 | 20 | 2,396 / 2,396 | 38 / 2,604 | 99.27% |
| 520 | 0 | 2,396 / 2,396 | 1 / 2,604 | 99.98% |

The last timer scores only 49.98% on time-weighted accuracy. The deadline pattern motivated this investigation in the first set. Among the other nine panels alone, the 420 timer caught 2,154/2,154 failures and flagged 159/2,346 successes. [Per-panel counts](results/by_panel.csv) · [Fitted timers](results/calibrated.csv).

The 5,000 records include repeated observations. In a diagnostic sample, 8 of 20 comparisons within the two groups of panels yielded byte-identical complete feature sequences. In the 500-episode panel used for the detector fits, all 49,953 archived four-action windows were distinct. The [overlap investigation](PROVENANCE.md) explains what this does and does not establish.

## Can a learned detector do more at the same false-alarm cost?

Focus on trials on unseen tasks, with at least 100 actions left and calibration α = .20. This preselected diagnostic uses **one** panel, s7. Main Table 1 scores average three α values. Conditioning on the false-alarm count makes a different comparison than just sharing an α. Each ceiling below is the best a randomized time-only rule could achieve in hindsight at the detector’s observed false-alarm budget in expectation.

| Partition | HnS false alarms | Failures warned in time | HnS timely recall | Shared clock ceiling | Task-aware clock ceiling |
|---:|---:|---:|---:|---:|---:|
| 0 | 17 / 93 | 45 / 57 | 78.95% | 100% | 100% |
| 1 | 3 / 87 | 19 / 63 | 30.16% | 27.27% | 55.56% |
| 2 | 30 / 61 | 73 / 89 | 82.02% | 100% | 100% |
| Equal mean |  |  | 63.71% | 75.76% | 85.19% |

For instance, on partition 1, a clock needs 11 false alarms for 100% recall by action 420. With an expected allowance of three, it can warn with probability 3/11 and otherwise remain silent. HnS narrowly cleared this shared-clock ceiling on that partition. A separate clock fitted to calibration successes only, with its **own** false-positive rate of 27.21%, warned in time for all failures across all three partitions.

The answer depends on how much early warnings matter. If a hit earns the fraction of time remaining instead, HnS obtained **39.81%** mean failure credit. The shared clock ceiling was **32.27%**, the task-aware ceiling **47.60%**. Those are failure credits before adding the successful episodes' half of TWA. These comparisons do not identify how the model makes its decisions. [Proof](METHOD.md) · [All budgets](results/time_envelopes.csv) · [All detectors](results/alarm_comparison.csv) · [Means](results/alarm_means.csv).

## Hold the task and time fixed

At move 100 all 500 episodes are active. Pair a failure with a success on the very same task. Which has the higher maximum score so far? A clock, even one that knows the task, can only tie. Ties receive half credit.

| Method | Same-task ranking at 100 | Descriptive 95% interval |
|---|---:|---:|
| Hide-and-Seek | 58.28% | 43.52–73.16% |
| Same network with uniform binary labels | 58.57% | 48.28–68.44% |
| SAFE-MLP | 55.43% | 45.11–65.35% |
| SAFE-LSTM | 59.99% | 49.85–70.23% |
| Elapsed time and task | 50% | Fixed tie |

HnS scored above 50% in six of nine held-out task appearances. Task 8 scored 28.76% and 38.29% on its two appearances. Changing the objective from uniform labels to HnS changed the mean by −0.30 points, with a paired interval of −14.93 to +14.93 points. The comparison cannot establish a ranking advantage from the objective alone. With each **distinct** task weighted equally the gap becomes +2.18 points. Only seven different tasks were held out, with reuse across splits. These intervals resample tasks and episodes under fixed fits. No population, training-seed or cross-task guarantee follows.

[Per-task rankings](results/landmark_tasks.csv) · [Raw pair-vote totals](results/pair_votes.csv) · [Split breakdown](results/landmark_partitions.csv) · [Resampling](results/landmark.json) · [Scoring details](METHOD.md). The prespecified individual ranks are generated in the private replay. The public files replace row-level outcomes and rank vectors with twice the number of favorable pairs plus ties for each task. This preserves the exact point estimates. Rebuilding the resampling distribution requires private ranks.

## Why can a monitor miss more failures and win on time-weighted accuracy?

[Separate the two contributions](balance.html) · [All 224 selections](results/score_balance.csv)

Time-weighted accuracy gives equal weight to successes left alone and to useful warnings on failures. A missed failure earns no credit. If an alarm does fire on a failed trial, its credit is the fraction of actions still remaining. We can therefore explain a difference in the final score directly from the same tests. This arithmetic comparison was added **after** the results were known. It has no effect on the reproduction verdict.

With exactly the same four-action inputs, the SAFE feedforward detector recorded 86.99% balanced accuracy on familiar tasks against 77.79% for Hide-and-Seek. SAFE led in every one of the nine related split and calibration settings. On new tasks the difference narrowed to 74.23% versus 71.49%. Yet the **time-weighted** mean on new tasks was higher for Hide-and-Seek in all three splits. Its advantage came from avoiding false alarms. The following table measures Hide-and-Seek minus SAFE-MLP in percentage points. The two contribution columns already contain the half weights and sum to the final difference before rounding.

| Inputs used by SAFE-MLP on new tasks | Change in failure detection | Contribution from successes left alone | Contribution from credit on failures | Time-weighted difference |
|---|---:|---:|---:|---:|
| Main, one action at a time | −29.87 | +11.84 | −10.97 | +0.87 |
| The same inputs and time grid as Hide-and-Seek | −24.70 | +9.61 | −5.85 | +3.77 |
| Alternative labelled last | −28.13 | +10.15 | −6.60 | +3.55 |

Columns round independently. Each mean gives the three overlapping partitions and three calibration settings equal weight. The timing component includes both missed and delayed warnings. A better total score alone cannot tell us which alarm usually sounds first when both detect the failure. The main reproduction separates those common hits. The alternative feature names come from an external archive with unverified extraction semantics.

The separate shared-input comparison against **SAFE-LSTM** needs particular care. The second partition contains time points with zero calibration spread. All alarms in its six panels occurred at such positions. Those sensitive results appear unchanged in the controls. The feedforward comparison above does not use the affected recurrent model.

## The last group of four

The repeat-last rule exactly matches all 192 archived short endings. Our valid-actions-only rule matched 77. Every short ending was a success. Re-estimating the thresholds after removing short endings raised HnS balanced accuracy by 0.24 percentage points on familiar tasks and 0.84 on new ones. These are no-fit sensitivity checks. [Source and limitations](PROVENANCE.md) · [Cutoff results](results/ending_means.csv).

## Verify this supplement

From this directory, using Python 3.12 with no network, credentials or scientific packages, run the following commands. The first two readers use independent arithmetic on aggregates. The rest check original implementation commitments, run receipts, console streams and the four interactive views.

```sh
python -B -S verify.py
python -B -S check_summaries.py
python -B -S proof_locks.py
python -B -S compute/audit_receipt.py
python -B -S compute/check_stdout.py
python -B -S dashboard.py
python -B -S tradeoff.py
python -B -S balance.py
python -B -S deadline.py
python -B -S deadline_view.py
python -B -S -m unittest test_summaries test_balance test_deadline
```

[Clock plan](CLOCK-PLAN.md) · [Same-time plan](LANDMARK-PLAN.md) · [Overlapping panels](OVERLAP.md) · [Single-panel plan](IN-PANEL.md) · [Short-window plan](TAIL-PLAN.md). These are local time and hash records. The source and numerical questions were added at different stages, as indicated in each plan.

### Rebuild privately

Use a separate private copy. See [PROVENANCE.md](PROVENANCE.md) for optional source retrieval. Restoring the small timing index alone lets you run `python -B -S timers.py` and `python -B -S check_summaries.py --with-index`. The latter computes the time-credit curves again using order statistics. The ranking and alarm replay below needs the same index, Python 3.12 with NumPy 2.2.6, and all four arms fitted and graded as in the parent experiment. Set OUT to that private output tree and WORK to a new, empty destination outside this export.

```sh
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python -B -m unittest test_controls test_timers test_summaries test_balance test_deadline
python -B -S timers.py --folder "$WORK" --write
python -B -S scored.py --inputs "$OUT" --output "$WORK" --write
python -B landmark.py --inputs "$OUT" --output "$WORK" --write
python -B -S make_certificate.py --folder "$WORK" --write
python -B -S tail_score.py --inputs "$OUT" --output "$WORK" --write
python -B -S verify.py --folder "$WORK"
python -B -S balance.py --folder "$WORK" --target "$WORK/balance.html" --write
python -B -S deadline.py --inputs "$OUT" --folder "$WORK" --write
python -B -S deadline_view.py --folder "$WORK" --target "$WORK/deadline.html" --write
```

The offline checks cover the recorded arithmetic. The deadline edit script also reads the original control commitments. It assumes the same input panel. Different numerical stacks may move individual scores. Keep intermediate files private, particularly `alarm_tasks.csv` and `landmark_ranks.csv`. No public episode IDs paired with outcomes, raw inputs, trained weights or third-party anomaly scores are required by the offline verifier.
