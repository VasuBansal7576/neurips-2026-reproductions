# What can the alarm see when it rings?

[Interactive clock](index.html) · [Measurements after training](refit/RESULTS.md) · [Original independent study](../README.md) · [Source audit](SOURCE.md)

A robot makes four moves. May its alarm use those moves immediately? If we give it only **earlier** observations, its first input can consist entirely of zeros. An earlier alarm can therefore reflect a boundary convention as well as better detection.

This is a **secondary** investigation on the same third-party sample of 500 OpenVLA attempts. We had already seen the independent study. We located an [older workshop implementation](SOURCE.md), formulated [a test on stored scores](CLOCK.md), and then froze [a training comparison](REFIT.md). The earlier result and the general verdict remain unchanged. The snapshot has no experimental configuration or original trajectories. We read it statically. The training code here is our own.

## First isolate a delay

A score normally uses up to 16 four-action windows ending with the current window. Suppress short prefixes and the last score, recalibrate and grade the remaining scores in place. Call this **Common**. Then keep those exact scores and report each one a window later, **Past**. A qualifying alarm keeps its outcome. On these failure episodes it rings four moves later. At a fixed 520-move failure horizon, time-weighted accuracy drops by twice the true positive rate divided by 520. All 18 comparisons pass this identity.

| Stored-score view | Unfamiliar tasks, balanced accuracy | Gap to SAFE-MLP | Time-weighted accuracy |
|---|---:|---:|---:|
| All scores | 71.49% | −3.10 pp | 57.96% |
| Delay and omit the last score | 72.51% | −2.08 pp | 57.94% |
| Omit 15 short prefixes | 74.43% | −0.16 pp | 58.11% |
| Common | 75.68% | +1.09 pp | 58.47% |
| Past | 75.68% | +1.09 pp | 58.19% |

The change in the sign of the average comparison arose when we removed scores and recalibrated. The isolated delay from Common to Past left balanced accuracy unchanged. The partitions overlap. We report the three partition values and their sample SD in [the full table](clock-means.csv) and the original [90 panels](clock-cells.csv). These observations cannot tell us how a model *trained* on a different history would behave.

## Then train the two versions

[The refit study](refit/RESULTS.md) compares users of the current observation with those limited to the past. It holds initialization, training examples, class balance and evaluation cases fixed within each contrast. It separately varies sampling with replacement. Both versions explicitly feed zeros at the left edge. The original model used shorter histories near the beginning. The time-of-alarm test above and the new training test answer different questions.

The [rounding argument](refit/ROUNDING.md) shows why a constant first output can be important. We tested both strict and inclusive crossings, a final threshold stored at lower precision and suppression of the first position. These tests preserve the original report. [Allocation rules](ALLOCATION.md) · [Training source commitments](contract.json) · [Anonymized receipt](receipt.json) · [Provider meter](meter.json) · [Clock log](worker.log).

## Separate the two effects

Across both samplers the Past models had higher mean balanced accuracy on unfamiliar tasks than SAFE-MLP. They still caught fewer failures. [Check the paired numbers](refit/RESULTS.md). On the original action-100 diagnostic we can also distinguish the lost observation from a change to how the same history is scored. [An empty starting value](rank/index.html) can erase a ranking entirely by creating ties. The [rank calculation](rank/README.md) is exploratory and uses raw scores. No immediate alarm fired in any Past model.

The 12 follow-up fits consumed USD 0.34790255 in credits on one NVIDIA L4. With the original 24 fits and their setup, the combined cost was USD 1.50540748 in Modal credits and USD 0 billed. The call, including transfers, took 24 minutes 28 seconds.

## Offline review

From the reproduction root, the following uses Python 3.11 or 3.12 with its standard library. The optional negative checks introduce corruptions in memory. It additionally checks the matched-history and pair-count calculations. No account or files outside the reproduction are needed.

    python -B -S monitor/verify.py --negative

It checks the stored-score experiment, the aggregate calibration results, all recorded training updates, draw and model commitments, receipt clocks, resource limits and the viewer data. The earlier run’s raw records stay private. An offline summary cannot independently authenticate feature extraction or reproduce every alarm from counts alone.

Two additional tests use the numerical dependencies of the [primary experiment](../protocol/OPERATIONS.md). They need neither the source cache nor a GPU. The separate transport test additionally uses the Modal 1.7.0 SDK and cloudpickle but does not allocate compute.

    python -B monitor/refit/test_window.py
    python -B monitor/refit/test_run.py
    python -B monitor/refit/test_transport.py

For a static source check, supply the [workshop ZIP](https://anonymous.4open.science/api/repo/hide_and_seek-7790/zip) separately. The original files stay outside this repository.

    python -B -S monitor/archive.py /path/to/original-source.zip

## New measurements

Read the [input and reuse limits](../controls/PROVENANCE.md), [version lock](../requirements.lock) and [acquisition procedure](../controls/compute/README.md) first. This study needs only the base stored numeric file. It requires the exact SHA-256 in the locked protocol. A private base-file acquisition uses more than three gigabytes of transfer. The example below assumes the approved input already exists, a fixed GPU allocation with an external stop time and an appropriate numerical environment. The commands do not provision remote hardware. Use a fresh private location. The local command attempts both sampling blocks without a provider-specific timing gate.

    export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
    export CUBLAS_WORKSPACE_CONFIG=:4096:8
    umask 077
    python -B -u monitor/refit/run.py /path/to/s7.npz ../my-clock-run --device cuda
    python -B -S monitor/refit/replay.py --private ../my-clock-run --out ../my-regrade

The replay independently reads raw score streams, checks split integrity, recomputes every main and strict estimate in two ways, and emits aggregate panels and training histories. Compare the output with [the study panels](refit/results/panels.csv). Runtime fields, hardware and floating-point results can differ. The archived verification checks the recorded GPU allocation and its exact commitments, so a fresh run should be graded in a separate directory. To replay the stored-score calculation supply the original primary HnS outputs to the command below. Its built-in check is for the measured scores, where exact input rows and original model outputs are available.

    python -B -S monitor/clocks.py --private-output /path/to/primary/outputs

Keep raw trajectory features, individual successes, score sequences and episode lengths out of redistributed material. The [recorded study](../README.md) explains the unresolved input provenance.

## Reader compatibility

During archive review, the initial Python 3.11 reader produced 32 last-digit differences in the four-term interaction summaries when checked against Python 3.12. The largest absolute difference was 8.33 × 10⁻¹⁷. The reader now adds the finite binary64 terms as exact fractions before converting back once. This reproduces the original contrast table byte for byte on both readers. The training lock, raw records, scoring code, panel outcomes and exported tables remain unchanged.
