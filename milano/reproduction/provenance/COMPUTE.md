# Compute, timing and credit accounting

The study used **0.67159854 USD in Modal credits** with zero out-of-pocket charges. These figures include the two failed pilot exports, the upstream data check, all assignment generation and the three full fits. By 2026-12-12 03:00:16 UTC all seven study applications had individually reported stopped with zero tasks. The provider lists running and recently stopped apps. For older jobs that aged out, the status record gives the last observed terminal state and time after the job ended. There was no deployment, volume, continuously running worker or cleanup service. [Filtered receipt data](compute.json) have no workspace, application, call or account identifiers.

## Provider report

Measured amounts come from the hourly workspace report retrieved at 2026-12-12 03:00:09 UTC. The join used only provider application IDs stored privately for this study. Each receipt records the time of the credit check, start and end, rates, resource charges and sanitized log digest. Displayed times are UTC on December 12, 2026. Wall seconds include the provider client’s startup, attached execution, output transfer or failure, and shutdown. The rows overlap where source verification ran alongside assignment generation. Each row is a different provider application.

| Attached job, full log | Start UTC | Wall seconds | Conservative provision ($) | Metered credits ($) | Outcome |
|---|---|---:|---:|---:|---|
| [Pilot A](../logs/05-pilot.log) | 00:34:22 | 225.57 | 0.464463 | 0.02393528 | Transfer failed |
| [Pilot B](../logs/06-pilot-recovery.log) | 00:38:54 | 91.98 | 0.464463 | 0.01913360 | Transfer failed |
| [Assignment blocks](../logs/10-cpu.log) | 00:42:38 | 5137.57 | 1.302095 | 0.23988169 | Returned |
| [Source audit](../logs/12-activity-remote.log) | 00:45:50 | 292.17 | 0.183440 | 0.00461075 | Returned |
| [Fit 21](../logs/20-gpu21.log) | 02:08:34 | 588.97 | 0.913763 | 0.12802783 | Returned |
| [Fit 42](../logs/21-gpu42.log) | 02:18:43 | 575.74 | 0.913763 | 0.12837713 | Returned |
| [Fit 63](../logs/22-gpu63.log) | 02:28:45 | 567.91 | 0.913763 | 0.12763226 | Returned |

Total provision was $5.155752. Budget safeguards were separate from the actual receipt. The operator set a study ceiling of $14, with at most $1 for all pilots together. No use of other funds was authorized. Hugging Face was checked first. No existing authenticated compute access was available. The experiment therefore used active Modal credits and provider rate checks via the workspace billing API. The ordinary rerun command has no provider integration.

## What was estimated before the experiment?

1. [The registered plan](../PROTOCOL.md) used the paper’s 100 minutes per 3,000-step Milano fit on a 2080 Ti. At equal speed three fits cost about five GPU hours, or $4.49 on a provisioned L4 plus the chosen CPU and memory bounds before overhead. Equal speed was an assumption for planning only.
2. [The preflight](../logs/00h-preflight.log) checked credit headroom, rates and a per-pilot provision of about $0.46446. Both 32-step pilots independently restarted seed 21, used all 2,048 examples per step and the same 3,000-step schedule, and timed an entire latent path. Both completed the worker-side checkpoint round trip and failed during provider blob export. The intended transfer edit missed its target on the second attempt. Total pilot authorization was $0.928927. Actual pilot usage was $0.04306888. Neither run supplied a model for evaluation.
3. [The measured forecast](../logs/00i-forecast.log) excluded the first step of each pilot from steady-state timings. The other 62 updates averaged 2.004624 s for source and target sampling plus exact matching and 0.181966 s for the remainder. The forecast put the full split run at about $0.904 in compute before ancillary work. It preserved the scientific computation while avoiding a GPU billed throughout the CPU matching work. As summarized in [the rerun guide](../REPRODUCE.md), the split version checks point and permutation digests on every batch and independently recomputes the first assignment for each seed.
4. Jobs used rate ceilings of $0.74 per L4 hour, $0.0473 per CPU core-hour, $0.008 per GiB-hour of RAM and $0.04 per GiB of egress. [Provider pricing](https://modal.com/pricing) can change. Dynamic rate and credit checks, preallocated runtime caps, setup allowances and a zero-retry policy were enforced in the recorded run. These numbers are historical and carry no pricing guarantee for another account.

## Limits and measured runtimes

* Each pilot had a 600 s worker cap. Every full fit had a 2,400 s cap on one L4, at most two CPU cores and 8 GiB. Fit labels ran sequentially. The first stage also produced all three analytical traces and all 16 analytical control draws. For provisioning, each pilot or fit also counted 540 s for setup, 180 s startup, 60 s exit and $0.12 for contingencies.
* The twelve 250-step assignment blocks per label were produced on up to three CPU workers, each limited to one core and 4 GiB. The guarded CPU stage allowed 16,200 s plus setup, startup, exit and $0.18. The separately bounded data check used one CPU worker, 4 GiB and 2,100 s plus overhead. The remote archive was temporary. Only aggregate data and checksum records returned.
* All three numerical runs used NVIDIA L4, Python 3.12.16 and CUDA 12.8 with the [pinned library set](../gpu.lock). PyTorch ran deterministic operations in float32 with TF32 disabled. The peak Torch allocations in seed order were 1742195200, 1742195200, 1742195200 bytes. This measures allocated tensor memory, excluding non-Torch driver overhead.
* In seed order the CPU pairing preparation times were 4633.28, 4580.80, 4832.86 seconds. Full GPU worker times were 554.09, 554.24, 548.67 seconds, including controls and worker-side verification. [results.json](../results.json) sums the two contributions as **261.732 worker-minutes**. The elapsed interval from starting CPU preparation to receiving the third complete fit, including host-side checks and waiting between stages, was 115.57 minutes. Parallel CPU preparation makes worker time longer than elapsed time. Neither number includes the separate pilot or source-audit worker costs. The credit total above includes them.

Interactive replay and the companion app require no model training. Source collection, small fixtures, replay and limited checkpoint checks used a single local math thread. Training, large matching jobs and the upstream archive audit ran only on the provider.
