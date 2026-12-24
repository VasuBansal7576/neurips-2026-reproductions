---
title: Hide and Seek in Trajectories
emoji: 📈
colorFrom: green
colorTo: yellow
sdk: static
app_file: index.html
pinned: false
tags:
- arxiv:2605.30834
- neurips-2026
- robotics
---

# Hide-and-Seek in Trajectories · Independent replication

[Paired alarm dataset](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-data-alarms-2605.30834) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-trace-alarms-2605.30834)

[Paper v2](https://arxiv.org/abs/2605.30834v2) · [OpenVLA block of Table 1](https://arxiv.org/html/2605.30834v2#S5.T1) · [Protocol](protocol/PROTOCOL.md) · [Run guide](protocol/OPERATIONS.md) · [Companion checks](controls/index.html)

**Claim.** Does contrastive learning from whole-trajectory labels improve OpenVLA runtime failure detection over both uniform-label SAFE baselines on seen and unseen LIBERO-10 tasks?

## Verdict · Inconclusive

Hide-and-Seek led in 3 of 12 primary comparisons on this cohort. On seen tasks, it scored 77.79% balanced accuracy against SAFE-MLP’s 86.48%. Even with identical inputs and decision times it trailed by 9.20 percentage points. On unseen tasks, its higher time-weighted accuracy against SAFE-MLP came from fewer false alarms despite lower timing credit on failures. The ordering varied with tasks and features, and the original inputs remain unverified. The broad advantage did not reproduce here.

One third-party OpenVLA LIBERO-10 cohort, 500 trajectories, 10 tasks, three paired task partitions. The policy succeeded in 258/500 trajectories (51.6%). The original historical training cache and task splits are unauthenticated. This experiment tests the direction of the claim on independent inputs.

[Read the primary audit](results/PRIMARY-AUDIT.md) for sensitivity, specificity, warning time and the effects of changing calibration. [The feature comparison](results/FEATURE-CHECKS.md) separates failure credit from correct silence across all three SAFE input configurations. The shared-input SAFE-LSTM is numerically unstable in one partition. See the [post-hoc zero-spread check](results/ZERO-SPREAD.md) and [six aggregate panels](results/zero-spread.json). All main results retain the frozen rule.

## Can an alarm improve its score while catching fewer failures?

A [workshop archive](monitor/SOURCE.md) suggested two plausible windows for each prediction. We retrained 12 monitors to test them on the same sample. In one setting Hide-and-Seek beat SAFE-MLP by 2.40 points of balanced accuracy on unfamiliar tasks, yet detected 12.42 percentage points fewer failures. The gain came from fewer false alarms. All four settings had lower mean time-weighted accuracy there. These secondary experiments keep the original comparison and verdict intact.

The 12 follow-up fits consumed USD 0.34790255 in credits on one NVIDIA L4. With the original 24 fits and their setup, the combined cost was USD 1.50540748 in Modal credits and USD 0 billed. The call, including transfers, took 24 minutes 28 seconds.

[Change the window](monitor/index.html) · [Read all four outcomes](monitor/refit/RESULTS.md) · [See what happens when the first input is empty](monitor/rank/index.html) · [Review the resource record](monitor/meter.json)

## How much warning does the score guarantee?

[Try a timer against the paper’s scores](reported/index.html) · [Check the assumptions and proof](reported/README.md)

An alarm that rings only when action 520 occurs gives no warning before the deadline. Yet it would score **at least 83.33% weighted accuracy** on any 150-episode unseen split under the [authors’ reported durations](https://openreview.net/forum?id=iM3BORT60x&noteId=ZpBMcoJfFJ), compared with the published 82.8% mean. This conditional bound assumes the same 500 episodes, integer lengths, episode-level standard deviations rounded to one decimal, a common action clock, distinct episodes within each split and a final action that counts. This timer has no calibration. The comparison to the printed mean is descriptive.

The published **time-weighted score** tells us more. Combining it with balanced accuracy under the paper’s equations and shared averaging implies that at least **23.9% of unseen failures**, weighted across splits and thresholds, triggered an alarm with at least a fifth of the episode still to go. This second result needs no duration summaries. It measures lead time to the episode’s end. It cannot identify when the physical mistake began.

These two post hoc checks use published summaries. The independently trained detectors below used a different cohort. Run the offline checks to verify both calculations.

## Compare with Table 1

Higher is better. For each detector, pool episodes by role, average the α = 0.15, 0.20 and 0.25 panels within each partition, then average the three partition means. The fixed partition seeds are 0, 1 and 2. Independent SD uses a sample denominator of two. The paper reports seed SD without a uniquely identified denominator. [Machine-readable results](results.json) also retain population SD and leave-one-partition-out means.

| Task role | Detector | Metric | Paper mean ± SD | Independent mean ± SD | Independent − paper |
|---|---|---|---:|---:|---:|
| Seen | Hide-and-Seek | bACC | 0.852 ± 0.051 | 0.778 ± 0.053 | −0.074 |
| Seen | Hide-and-Seek | wACC | 0.853 ± 0.052 | 0.781 ± 0.039 | −0.072 |
| Seen | Hide-and-Seek | TWA | 0.660 ± 0.035 | 0.593 ± 0.058 | −0.067 |
| Seen | SAFE-MLP | bACC | 0.823 ± 0.036 | 0.865 ± 0.041 | +0.042 |
| Seen | SAFE-MLP | wACC | 0.819 ± 0.034 | 0.869 ± 0.034 | +0.050 |
| Seen | SAFE-MLP | TWA | 0.630 ± 0.056 | 0.633 ± 0.063 | +0.003 |
| Seen | SAFE-LSTM | bACC | 0.670 ± 0.100 | 0.736 ± 0.108 | +0.066 |
| Seen | SAFE-LSTM | wACC | 0.665 ± 0.104 | 0.729 ± 0.097 | +0.064 |
| Seen | SAFE-LSTM | TWA | 0.593 ± 0.039 | 0.625 ± 0.061 | +0.032 |
| Unseen | Hide-and-Seek | bACC | 0.834 ± 0.036 | 0.715 ± 0.122 | −0.119 |
| Unseen | Hide-and-Seek | wACC | 0.828 ± 0.034 | 0.737 ± 0.095 | −0.091 |
| Unseen | Hide-and-Seek | TWA | 0.663 ± 0.010 | 0.580 ± 0.097 | −0.083 |
| Unseen | SAFE-MLP | bACC | 0.775 ± 0.062 | 0.746 ± 0.154 | −0.029 |
| Unseen | SAFE-MLP | wACC | 0.741 ± 0.082 | 0.760 ± 0.099 | +0.019 |
| Unseen | SAFE-MLP | TWA | 0.590 ± 0.039 | 0.571 ± 0.135 | −0.019 |
| Unseen | SAFE-LSTM | bACC | 0.686 ± 0.133 | 0.726 ± 0.026 | +0.040 |
| Unseen | SAFE-LSTM | wACC | 0.666 ± 0.152 | 0.754 ± 0.019 | +0.088 |
| Unseen | SAFE-LSTM | TWA | 0.553 ± 0.108 | 0.599 ± 0.058 | +0.046 |

## Direct comparison within the independent cohort

HnS minus each SAFE baseline on the **same** episodes and calibration identities. Positive differences favor HnS. The 315 seen evaluations use 248 distinct episodes. The 450 unseen evaluations use 350 episodes from seven tasks. The partitions overlap, so their spread describes sensitivity to the partition.

| Task role | Comparator | Metric | Partition 0 | Partition 1 | Partition 2 | Mean gap ± SD |
|---|---|---|---:|---:|---:|---:|
| Seen | SAFE-MLP | bACC | −0.1030 | −0.0863 | −0.0713 | −0.0869 ± 0.0159 |
| Seen | SAFE-MLP | wACC | −0.0952 | −0.0921 | −0.0762 | −0.0878 ± 0.0102 |
| Seen | SAFE-MLP | TWA | −0.0383 | −0.0766 | −0.0045 | −0.0398 ± 0.0361 |
| Seen | SAFE-LSTM | bACC | +0.0377 | +0.1429 | −0.0558 | +0.0416 ± 0.0994 |
| Seen | SAFE-LSTM | wACC | +0.0698 | +0.1270 | −0.0413 | +0.0519 ± 0.0856 |
| Seen | SAFE-LSTM | TWA | −0.0440 | +0.0017 | −0.0547 | −0.0323 ± 0.0300 |
| Unseen | SAFE-MLP | bACC | +0.0127 | −0.1966 | +0.0908 | −0.0310 ± 0.1486 |
| Unseen | SAFE-MLP | wACC | +0.0200 | −0.1222 | +0.0333 | −0.0230 ± 0.0862 |
| Unseen | SAFE-MLP | TWA | +0.0578 | −0.1018 | +0.0701 | +0.0087 ± 0.0959 |
| Unseen | SAFE-LSTM | bACC | +0.1580 | −0.1139 | −0.0788 | −0.0116 ± 0.1479 |
| Unseen | SAFE-LSTM | wACC | +0.1089 | −0.0644 | −0.0956 | −0.0170 ± 0.1102 |
| Unseen | SAFE-LSTM | TWA | +0.0471 | −0.0605 | −0.0441 | −0.0191 ± 0.0580 |

A failure is positive. Any alarm during a failure counts as a detection. bACC averages sensitivity and specificity. wACC weights them by the observed class frequencies. TWA replaces sensitivity with the sum of 1 − first alarm / length over hits, divided by **all** failures. An alarm at the final action gets zero timing credit. A missed failure also gets zero.

## Implementation and departures

The [detectors and objectives](hns/models.py) use trajectory-level labels. The [sampler](hns/spec.py), [training engine](hns/training.py), [calibration](hns/calibration.py), [panel builder](hns/report.py) and [independent arithmetic audit](hns/audit.py) are local and network-free. [The complete split map](protocol/splits.csv) and [model and scoring specification](protocol/primary.json) were locked before scoring.

- The paper reports 51.0% policy success. The [third-party input](https://huggingface.co/datasets/youhan-lee/vla-fd-libero-openvla/tree/5820a42d59d105b237b85937310f0ff0ad3dd882/dtw-features-1step) is a different cohort. The source's channel names and independently checked fingerprints cannot authenticate extraction internals or historical weights.
- HnS uses four-action means and rolling context 16. SAFE uses action-frequency vectors. SAFE Table 9 selects Last for OpenVLA. The preselected base stream is mean-labelled. A separate last-labelled sensitivity, when reported below, keeps all roles and clocks unchanged.
- The official SAFE OpenVLA launcher overrides batch 512 to 64. SAFE uses within-trajectory averaging, inverse-frequency weights with a one-count offset and explicit non-bias regularization. HnS uses four full balanced minibatches per epoch. [Source resolutions](protocol/PROTOCOL.md) document every operational choice.
- The 35 reserved training-task episodes supply calibration successes for seen evaluation. Unseen calibration uses successes from the 105 seen evaluation episodes. All 150 unseen episodes remain held out. There is no distribution-free coverage claim under task shift.
- This implementation used Python 3.12.16, torch 2.8.0+cu128, NumPy 2.2.6, NVIDIA L4 and CUDA 12.8. The paper used Python 3.10.19, torch 2.10.0 and an A6000. Wall time depends on the hardware and scope of work.

## Separate analyses

The uniform control uses HnS architecture, initialization, balanced draws, learning rate, optimizer, clock and features, replacing the full loss schedule with uniform BCE. This tests the objective package. Figure 4a in the paper instead uses a uniform margin loss, so it supplies no numerical target here. The shared-feature arm uses the same pooled input for all detectors while retaining their respective optimization and sampling rules. Neither comparison identifies the contribution of the onset term alone. Only measured arms appear below.

### Objective-only control

| Task role | Comparator | Metric | Partition 0 | Partition 1 | Partition 2 | Mean gap ± SD |
|---|---|---|---:|---:|---:|---:|
| Seen | Uniform BCE | bACC | +0.1269 | +0.0047 | −0.0924 | +0.0130 ± 0.1099 |
| Seen | Uniform BCE | wACC | +0.1587 | +0.0032 | −0.0984 | +0.0212 ± 0.1295 |
| Seen | Uniform BCE | TWA | +0.0093 | +0.0155 | +0.0020 | +0.0090 ± 0.0067 |
| Unseen | Uniform BCE | bACC | +0.0561 | −0.0589 | +0.0723 | +0.0232 ± 0.0716 |
| Unseen | Uniform BCE | wACC | +0.0556 | −0.0311 | +0.0511 | +0.0252 ± 0.0488 |
| Unseen | Uniform BCE | TWA | +0.0783 | −0.0075 | +0.0984 | +0.0564 ± 0.0562 |

### Shared features and clock

**Caution for SAFE-LSTM.** All 376 first alarms in partition 1 occurred at positions with zero calibration spread. Masking those positions during recalibration and scoring changed 230 of 765 decisions. The [diagnostic](results/ZERO-SPREAD.md) leaves the frozen table below intact. Run `python -B -S zero_spread.py --fresh "$OUT" --out "$OUT/zero-spread.json"` after grading this arm to repeat it.

| Task role | Comparator | Metric | Partition 0 | Partition 1 | Partition 2 | Mean gap ± SD |
|---|---|---|---:|---:|---:|---:|
| Seen | SAFE-MLP | bACC | −0.0983 | −0.0829 | −0.0948 | −0.0920 ± 0.0081 |
| Seen | SAFE-MLP | wACC | −0.0825 | −0.0921 | −0.0889 | −0.0878 ± 0.0048 |
| Seen | SAFE-MLP | TWA | −0.0153 | −0.0670 | +0.0031 | −0.0264 ± 0.0363 |
| Seen | SAFE-LSTM | bACC | +0.1110 | +0.2194 | +0.1075 | +0.1460 ± 0.0636 |
| Seen | SAFE-LSTM | wACC | +0.1524 | +0.2222 | +0.0794 | +0.1513 ± 0.0714 |
| Seen | SAFE-LSTM | TWA | −0.0372 | +0.0581 | +0.0009 | +0.0073 ± 0.0479 |
| Unseen | SAFE-MLP | bACC | −0.0549 | −0.1400 | +0.1129 | −0.0274 ± 0.1287 |
| Unseen | SAFE-MLP | wACC | −0.0667 | −0.0778 | +0.0533 | −0.0304 ± 0.0727 |
| Unseen | SAFE-MLP | TWA | +0.0380 | +0.0134 | +0.0616 | +0.0377 ± 0.0241 |
| Unseen | SAFE-LSTM | bACC | +0.1351 | −0.0032 | +0.0274 | +0.0531 ± 0.0726 |
| Unseen | SAFE-LSTM | wACC | +0.0889 | +0.0378 | +0.0489 | +0.0585 ± 0.0269 |
| Unseen | SAFE-LSTM | TWA | +0.0454 | −0.0071 | −0.0301 | +0.0028 ± 0.0387 |

### Last-labelled SAFE sensitivity

| Task role | Comparator | Metric | Partition 0 | Partition 1 | Partition 2 | Mean gap ± SD |
|---|---|---|---:|---:|---:|---:|
| Seen | SAFE-MLP | bACC | −0.0956 | −0.1144 | +0.2305 | +0.0069 ± 0.1939 |
| Seen | SAFE-MLP | wACC | −0.0825 | −0.1175 | +0.1492 | −0.0169 ± 0.1449 |
| Seen | SAFE-MLP | TWA | −0.0335 | −0.0844 | +0.0621 | −0.0186 ± 0.0744 |
| Seen | SAFE-LSTM | bACC | +0.0068 | −0.0055 | −0.0402 | −0.0130 ± 0.0244 |
| Seen | SAFE-LSTM | wACC | +0.0476 | −0.0095 | −0.0508 | −0.0042 ± 0.0494 |
| Seen | SAFE-LSTM | TWA | −0.0541 | −0.0733 | −0.0142 | −0.0472 ± 0.0302 |
| Unseen | SAFE-MLP | bACC | −0.0607 | −0.1419 | +0.0852 | −0.0391 ± 0.1151 |
| Unseen | SAFE-MLP | wACC | −0.0711 | −0.0689 | +0.0267 | −0.0378 ± 0.0558 |
| Unseen | SAFE-MLP | TWA | +0.0208 | +0.0004 | +0.0853 | +0.0355 ± 0.0443 |
| Unseen | SAFE-LSTM | bACC | +0.1379 | −0.1061 | +0.0783 | +0.0367 ± 0.1272 |
| Unseen | SAFE-LSTM | wACC | +0.0756 | −0.0689 | +0.0267 | +0.0111 ± 0.0735 |
| Unseen | SAFE-LSTM | TWA | +0.0405 | −0.0062 | +0.1041 | +0.0461 ± 0.0553 |

## Score-only sensitivity checks

Each row changes only the stated scoring convention on the saved primary predictions. Numbers are three-partition mean HnS-minus-comparator differences. The original primary comparison stays fixed. [Paired change counts](results/replay_changes.csv) distinguish a changed alarm decision from an earlier or later first alarm.

| Convention | Role | Comparator | Δ bACC | Δ wACC | Δ TWA |
|---|---|---|---:|---:|---:|
| Primary scoring | Seen | SAFE-MLP | −0.0869 | −0.0878 | −0.0398 |
| Primary scoring | Seen | SAFE-LSTM | +0.0416 | +0.0519 | −0.0323 |
| Primary scoring | Unseen | SAFE-MLP | −0.0310 | −0.0230 | +0.0087 |
| Primary scoring | Unseen | SAFE-LSTM | −0.0116 | −0.0170 | −0.0191 |
| Strict crossing | Seen | SAFE-MLP | −0.0869 | −0.0878 | −0.0398 |
| Strict crossing | Seen | SAFE-LSTM | +0.0416 | +0.0519 | −0.0323 |
| Strict crossing | Unseen | SAFE-MLP | −0.0310 | −0.0230 | +0.0087 |
| Strict crossing | Unseen | SAFE-LSTM | −0.0116 | −0.0170 | −0.0191 |
| Zero-based timing | Seen | SAFE-MLP | −0.0869 | −0.0878 | −0.0398 |
| Zero-based timing | Seen | SAFE-LSTM | +0.0416 | +0.0519 | −0.0321 |
| Zero-based timing | Unseen | SAFE-MLP | −0.0310 | −0.0230 | +0.0084 |
| Zero-based timing | Unseen | SAFE-LSTM | −0.0116 | −0.0170 | −0.0192 |
| Window-based credit | Seen | SAFE-MLP | −0.0869 | −0.0878 | −0.0398 |
| Window-based credit | Seen | SAFE-LSTM | +0.0416 | +0.0519 | −0.0323 |
| Window-based credit | Unseen | SAFE-MLP | −0.0310 | −0.0230 | +0.0087 |
| Window-based credit | Unseen | SAFE-LSTM | −0.0116 | −0.0170 | −0.0191 |
| Interpolated A cutoff | Seen | SAFE-MLP | −0.0866 | −0.0847 | −0.0445 |
| Interpolated A cutoff | Seen | SAFE-LSTM | +0.0441 | +0.0571 | −0.0325 |
| Interpolated A cutoff | Unseen | SAFE-MLP | −0.0408 | −0.0356 | +0.0143 |
| Interpolated A cutoff | Unseen | SAFE-LSTM | +0.0063 | +0.0015 | −0.0099 |
| Finite-sample B rank | Seen | SAFE-MLP | −0.0787 | −0.0698 | −0.0082 |
| Finite-sample B rank | Seen | SAFE-LSTM | +0.0679 | +0.0868 | −0.0104 |
| Finite-sample B rank | Unseen | SAFE-MLP | −0.0537 | −0.0481 | +0.0107 |
| Finite-sample B rank | Unseen | SAFE-LSTM | +0.0068 | −0.0015 | −0.0092 |

## Repeat the numerical checks

Run this in the reproduction root with Python 3.12. It works offline without installing packages, using a GPU or accessing the input recordings.

~~~sh
python -B -S check_release.py
~~~

This checks all 24 model and prediction records against their training receipts. It recomputes the three metrics on 144 distinct alarm panels from detection counts and the total lead time. It then matches the [18 reported and measured values](paper_results.json), all 12 primary comparisons, and the complete [study record](results.json). The timing calculation uses the fact that every failure in this particular cohort ended after 520 actions. It would need per-episode adjustments for variable failure lengths. These checks cannot authenticate the upstream source or independently recover individual predictions.

For fresh measurements, read the [input restrictions](controls/PROVENANCE.md), [run limits and operations](protocol/OPERATIONS.md) and [compute record](controls/compute/README.md) first. The primary training and prediction command took 33.78 minutes on one NVIDIA L4. This excludes environment setup, input transfer, the pilot, grading and supplementary runs. The original 24-fit study and setup used USD 1.15750493 of Modal credits. The [12-fit follow-up](monitor/README.md) has a separate receipt.

For the recorded training environment, use a fresh **Linux x86_64** environment with CPython 3.12.16 and an NVIDIA driver compatible with CUDA 12.8. The next command installs GPU dependencies and can transfer multiple gigabytes. It is unnecessary for the offline checks.

~~~sh
python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
~~~

The [hash-locked environment](requirements.lock) was resolved after the study from the [28 original version pins](controls/compute/gpu.lock). It includes the execution image’s ancillary packages. The hashes restrict accepted downloads. They do not authenticate the original installation. The recorded provider setup and locked science code are unchanged.

## Reproduce and verify

Run the offline aggregate check from this directory.

```sh
python -B -S verify.py
```

To rerun every primary fit and grade with an independently obtained input, install the [pinned training environment](requirements.txt), prepare the explicit time and allocation limits described in [OPERATIONS](protocol/OPERATIONS.md) and run the following command. Choose a fresh private output directory. The script does not acquire resources or download input.

```sh
python -u reproduce.py --data "$S7" --out "$OUT" --device cuda --arm primary \
  --wall-seconds "$WALL" --budget "$LIMITS"
```

For a free functional check on an unmetered CPU, use `python -u reproduce.py --fixture --out check-output --unbilled --wall-seconds 120`. A smoke or synthetic check cannot answer the scientific question.

After a full local rerun, `python -B -S compare.py --fresh "$OUT" --arm primary` audits the fresh private result and emits a CSV comparing every estimate and paired contrast to its archived measurement. No numerical acceptance tolerance is imposed. Run `python -B -S contributions.py --fresh "$OUT" --out "$NEW_DATASET" --arms primary` to reconstruct the paired alarm contributions from your own results. Append any completed optional arm names to that command.

With the training environment available, use `python -B -m unittest discover -s tests -v` for the compact software tests. These include an independent per-prefix LSTM, gradient and optimizer checks, a role access barrier, checkpoint interruption and deliberate evidence corruption.

| Scope | Fits | Optimizer steps | Measured epoch time, minutes |
|---|---:|---:|---:|
| Primary comparison | 9 | 27,600 | 32.70 |
| Objective-only control | 3 | 3,600 | 4.88 |
| Shared features and clock | 6 | 24,000 | 7.35 |
| Last-labelled SAFE sensitivity | 6 | 24,000 | 27.93 |

Epoch times are sums over sequential detector fits. Setup, staging, model serialization, inference, audit, policy rollout collection and source embedding extraction are excluded. The paper's approximately five-minute detector-training figure is a different scope from the whole comparison.

## Companion checks and compute record

[Compare warning times](controls/index.html) · [Misses and false alarms](controls/tradeoff.html) · [Explain the time score](controls/balance.html) · [Try a final alarm](controls/deadline.html) · [Control methods](controls/README.md) · [Compute and cost](controls/compute/README.md)

Every failed attempt in the fitted cohort reached action 520. Every success ended earlier. In a **post-hoc stress test**, adding the same final alarm to each still-active, quiet detector reversed mean unseen bACC from 71.49% versus 74.59% to 88.88% versus 77.04% for HnS versus primary SAFE-MLP. It gave zero additional warning and left all 144 time-weighted scores unchanged. This test illustrates the benchmark deadline. All primary results above retain the original alarms.

The [source audit](controls/PROVENANCE.md) covers the external inputs, channel checks and overlap. The [compute record](controls/compute/README.md) documents three sequential GPU jobs, including the pilot, and their six command logs. The recorded charge was USD 1.15750493 in Modal credits with zero cash billed. The offline verification commands require no account or paid resource. Input acquisition and the original provider launcher are separate, optional operations.

## Evidence and limits

[Measurements](results.json) · [All metric panels](results/panels.csv) · [Calibration group sizes and cutoffs](results/calibration.csv) · [Derived per-update loss and timing log](logs/updates.csv.gz) · [Checksums](results/checksums.json) · [Runner lock](protocol/runner.sha256)

The aggregate verifier checks every public metric cell, summary, paired contrast and logged update count. For a fresh result directory, `python -B -S -m hns audit --out "$OUT" --arm primary` also rechecks the scalar score series, calibration and individual crossings. The public technical package excludes third-party features, episode-level labels, lengths, individual predictions, raw provider files and private session records. Variable prediction length itself conveys episode duration. Aggregate outputs and commitments cannot recover the private trace. A fresh comparison requires access to the source under its own terms.

This experiment reconstructs a published detection method. It makes no deployment safety guarantee and does not evaluate other policies or benchmarks.
