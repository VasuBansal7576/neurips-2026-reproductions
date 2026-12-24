# Registered comparison · Milano single disc

Locked before any candidate trajectory was scored or a model trained. The native research record and the adjacent checksum record the lock. This is a local protocol, without third-party timestamping. The paper and assigned reference numbers were known. No synthetic scores count toward the comparison.

## Question and scope

On the same Milano target, does OT-CFM +NFZ improve the Pearson correlation of sampled occupancy while keeping the percentage of positions in the single disc clearly below time-warp's? The unit is a sampled position in a simulated, dimensionless square. No operational claim, continuous exclusion guarantee, energy evaluation, multi-disc result, or comparison with other methods is implied.

[Assigned card](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/papers/blob/main/data/p/2605.13063.json) · [arXiv v1](https://arxiv.org/pdf/2605.13063v1) Table 1, p.7, §§2.1–2.3, 4.2, App. F, N, O · [November release](https://github.com/EhsanAghazadeh/uav_ot_cfm/tree/c3f104b2c6dd0ce262f0a01da4b6b843f0716124). The organizer prompt requests these two methods and three seeds, with higher ρ and lower point violation. Its statement that code was unavailable predates the release. Use the repository's Table 1 generation and evaluation definitions to operationalize the v1 result. Report any discrepancy with the text. Do not silently replace a failed comparison with an easier one.

| Method | Paper ρ | Paper inside (%) |
|---|---:|---:|
| OT-CFM +NFZ | 0.865 ± 0.001 | 0.011 ± 0.010 |
| Time-warp | 0.690 ± 0.04 | 9.11 ± 1.4 |

## Frozen inputs

Use the release's data/milano_grid_corrected.npy, SHA-256 e64a0de34ab0a1bb872564dbd3487904e65701464a5dcf2dfe204e1547fa1a71. This is 100×100 float64, rows y, columns x, neither transposed nor flipped. App. F.4 describes summing SMS, voice (in/out) and Internet and taking a time average across 10-minute intervals in Nov–Dec 2013. The release does not supply that converter. Test the deposited array independently of any raw-data provenance check. No additional split or training data.

On the square [−1,1]² use SciPy Gaussian smoothing σ=1.5 grid units, reflect mode, truncation 4σ, floor 1e−12, then set grid sites strictly inside the single disc to zero. The grid sites include the endpoints. Divide by the surviving sum. Centre (0.19,0.03), radius 0.10. Both methods and ρ use this exact target. Never zero the achieved histogram. Record the removed mass, the mass outside the polar baseline's support and the target digest. The training target mask is on sites. The hard scoring test is on positions.

## Methods

Implement independently and verify against the release locally. No re-selection. Use the reported Table 5 weight λ=5. Skip the single-seed sweep {0.5,5,50,500,5000}. Testing the chosen model does not validate the sweep.

* Use seeds 21, 42, 63 for independent initializations, batches and baseline draws. Pair by label for descriptive differences. These are not common random numbers across methods. For the learned map follow the driver and hold the evaluation angles fixed at NumPy seed 42 across the three training seeds.
* Train the released v1 MLP, 12 hidden SiLU layers of width 256 with linear output, flow time first. Use float32 PyTorch, Adam 0.002, cosine anneal over 3,000 steps, clip gradient norm 1. One fresh minibatch of 2,048 pairs per epoch. Source radius from uniform annulus area, inner δ=0.05. Draw target sites by inverse CDF, add independent uniform half-spacing jitter, clip to the square, no rejection. Per-epoch seeds 1000e + seed and +1, e starts at zero. No EMA, energy, acceleration or velocity term.
* Use the actual released coupling, squared distances divided by batch maximum, POT Sinkhorn with ε=0.05 and its default stopping rule then a maximum-mass Hungarian assignment. App. F.2 instead lists Milano ε=0.01 and a shared 50 iterations. Use the released mean of squared velocity residuals over examples and coordinates. Add 5 times the mean squared positive part of 0.15 minus endpoint distance to centre. The extra 0.05 margin is in the launcher. Equation 4's illustration has no margin. Integrate with 8 differentiable RK4 steps during training and 30 at inference.
* Latent path follows Eq. 2 with 100 midpoint samples outward and the same 100 reversed in each of 128 fresh-angle cycles. Drop the first cycle as in the code. Retain 127 × 200 = 25,400 points. No clipping of transported positions.
* Time-warp uses the release's analytical nonuniform_erg adapter for [9]. Construct a 100 radius × 200 angle interpolant on the unit disc. Compute the Jacobian-weighted angular CDF and conditional phase CDF for radius s² and angle α+πs/5, 200 α nodes from −0.1π to 2π, 100 phase nodes. Invert with the release's lower α index and linear interpolation, including plateau handling. Generate 64 independent excursions, 200 outward and 200 returning at dt=0.01, for 25,600 points. The adapter uses numerical quadrature and no optimizer.

## Primary scoring and decision

Assign points to 100 equal-width bins per axis in the square, including both outer edges. Exclude out-of-square points only from the coverage histogram. Report their count. Smooth the 2D occupancy with the same Gaussian, normalize and use Pearson correlation across all 10,000 flattened cells including the zero target sites. This follows eval_fair.py and the actual grid, while F.3 mentions 50×50. Compute 100 × count(distance ≤ 0.10) / all native points, including out-of-square points in the denominator. Count entries and retain the integer numerators. Neither time rescaling nor the speed cap used for power alters these two metrics. Check both metrics against the pinned evaluator, target against its loader and baseline coordinates against the adapter within 1e−9, or investigate and disclose differences.

Show each seed and the arithmetic mean ± population SD (ddof=0 as in the released evaluator). Compare deltas with the printed values. Primary direction requires the mean ρ advantage to exceed the root sum of the two observed seed variances, mean learned inside below 1%, and the reduction in percentage points to exceed the analogous combined spread. The first two thresholds follow the prompt. The third operationalizes “clearly below” on the same scale. Show each paired sign and also the conservative sum-of-SDs comparison. No threshold is a p-value. Report paired mean differences with descriptive 95% Student intervals from sample SD, df=2, and the limited possible precision of three independent labels.

For agreement with the specific reported values, separately flag each mean within one combined reported/observed seed SD plus half the last printed unit of that mean. This scale diagnostic is our choice, not an organizer tolerance. Label verified for this joint numerical claim only with directional support, all three paired wins on both axes and four compatible means. A reproducible failure of a prompt direction criterion under the authenticated original conditions is evidence for falsification. If implementation, target identity or sampling differences prevent attribution, or only the direction agrees, label the numerical claim inconclusive and report what did and did not transfer. No rounding before decisions. Explain if a documented release fails to produce the printed comparator.

## Controls, separate from Table 1

1. Quantify dependence by counting whole excursions and mirrored samples. Equalize by taking the first 64 retained learned cycles and every other time-warp point, 12,800 per arm. Also re-score saved native paths with 50 bins by summing 2×2 target masses and smoothing achieved counts with σ=1.5 bins. These change the estimand.
2. Draw 16 fresh angle seeds 1001 through 1016 for each trained map and time-warp. Reuse each baseline draw across maps only as a common reference. Keep the native lengths. Report conditional ranges and counts of zero hits. Never pool them as independent training seeds or assume independent time points. If cost prevents this, report the omission and use cycle blocks only.
3. For diagnosis, compare the released masked baseline with identical code sampling the unmasked activity, both scored against the fixed masked target. Revisit the documented May launcher and prior adapter versions if the released baseline cannot recover the printed values. Any alternate input or code path is secondary. Compare with Figure 10 seed 21 and Appendix N.1, never substitute a better-matching row. Probe incidence of jitter crossing the mask in actual training batches. No tuning to outcomes.
4. Validate the independent scorer on hand-constructed boundary, orientation and support fixtures and replay all saved results. No target-based optimization of reporting choices.

## Resource and failure rules

The paper estimates 100 minutes per 3,000-step run on a 2080 Ti, about five sequential GPU hours before overhead. At a conservative $0.8986/h L4 plus up to two cores and 8 GiB this would cost about $4.49 for equal speed before setup. Hardware equivalence is unknown. Start with local tiny controls. For a paid timing pilot use a short prefix of seed 21 under the full schedule, including full-batch coupling, plus inference timing. No early score guides training. Restore its complete state for the continuation if valid. No automatic retries. Keep failures, exact versions, runtimes and logs. Launch the main sequence only if measured performance, the active credit check, predeclared total allowance and timeout ceilings permit it. Withhold a verdict if any primary run is missing.
