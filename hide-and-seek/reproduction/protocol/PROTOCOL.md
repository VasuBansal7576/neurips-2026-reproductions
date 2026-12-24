# Independent protocol for Table 1

## Question and evidentiary boundary

Do the failure scores learned by Hide-and-Seek (HnS) yield better trajectory-level detection than the two uniform-label SAFE detectors on **both** seen and unseen LIBERO-10 tasks for OpenVLA? This is the OpenVLA block in [Hide-and-Seek in Trajectories, v2, Table 1](https://arxiv.org/html/2605.30834v2#S5.T1). The unit is one completed rollout. No onset annotation, success detector threshold tuning, VLA training or policy rollout generation enters this test.

This study uses one independent third-party cohort. The archived paper values are a reference. Matching their last decimal is neither the objective nor a test for data identity. Whole-system comparisons change several things at once. A separate uniform-objective control isolates the change in supervision within the reconstructed HnS training pipeline. The latter is an extension.

The pre-outcome files are [primary.json](primary.json) and [splits.csv](splits.csv). The former fixes the source, models, reductions, calibration, metrics and permissible sensitivity analyses. [runner.sha256](runner.sha256) pins the 20 executable and protocol inputs. In UTC on 12 December 2026 the split digest was recorded at 03:27:22, the scientific specification at 03:34:28 and the implementation at 03:54:01. Cohort identity and the optional last-labelled input were handled separately from the detector implementation. Source checks on labels and clocks by the data team are distinct from detector outcome inspection.

## Identities and clocks

The source is the public [third-party dataset at revision 5820a42](https://huggingface.co/datasets/youhan-lee/vla-fd-libero-openvla/tree/5820a42d59d105b237b85937310f0ff0ad3dd882/dtw-features-1step), member `s7.npz`. The frozen file hash is `2af7c762de10adcaed8684836e521f3ab4801a68e8afc77494c88e0545b0b6c1`. The identifier `s7` refers to one upstream cohort. It is unrelated to the three detector seeds.

| Numeric member | Type and shape | Meaning |
|---|---|---|
| `key` | `<i8 [500,2]` | Task 0–9, episode 0–49, one instance of every pair |
| `success` | `\|b1 [500]` | True means success, false is the positive failure class |
| `offsets` | `<i8 [501]` | Half-open row offsets in the original action clock |
| `safe` and `hns` | Each `<f2 [199409,4096]` | One vector per raw action in a common row order |
| Optional alternate | `<f2 [199409,4096]` | C-contiguous last-labelled NPY, separately hashed and used only in `safe-last` |

The loader verifies byte length and SHA-256 before opening stored NPY members, rejects pickled and compressed inputs, and reads feature values only for an authorized role. The hash covers opaque bytes, including those outside the requested role. Identity checks and train-only access are different properties. Keys provide the episode identity even when archive order differs. A checksum cannot prove the underlying extractor's token, layer or policy semantics.

For HnS, the paper specifies averaging action embeddings across layers and degrees of freedom. Here the supplied channel stands in for that extraction. A pooled vector is a float32 mean over consecutive groups of four **valid** raw actions. The final partial group divides by its actual count. The j-th score is first available at action min(4j, T). SAFE consumes the supplied `safe` stream directly on the action clock. The mean-labelled stream and the optional last-labelled stream are third-party representations with distinct provenance. No claim of an authenticated last-token model is made. The individual streams, action counts and raw-source evidence belong in the input provenance record.

## Matched partitions

For seeds 0, 1 and 2 the last three tasks of the legacy NumPy permutation are held out. The resulting sets, sorted for display, are {0,3,5}, {5,7,8} and {6,8,9}. There are seven seen tasks per partition. Sort the 50 episode IDs within each task by the SHA-256 of the ASCII string `hns-independent-v1/episode/{seed}/{task}/{episode}`, ascending. Ranks are zero-based. Train on ranks 0–29, reserve ranks 30–34 for calibration and evaluate seen tasks on ranks 35–49. All 50 episodes of each held-out task form the unseen set. Every method gets the same 210/35/105/150 identities. There is one shared detector per training partition.

A separate `band` domain replaces `episode` in the priority string for the calibration ordering. Its first eight bytes interpreted as a big-endian unsigned integer give `cal_order`. Use those integers, then task and episode IDs, after filtering to successful calibration trajectories. The seed choices, permutations and ties are an independent design. Some tasks are never unseen and others recur. Uncertainty describes variation over **these three overlapping partitions**, without IID claims.

The [split check](../tests/test_splits.py) counts reuse without examining labels or scores. Each row below refers to one method at one operating point. Pairwise columns count common task–episode IDs across partitions. Within each partition the four assignment roles are disjoint.

| Role | Assignments | Unique IDs | 0 and 1 | 0 and 2 | 1 and 2 |
|---|---:|---:|---:|---:|---:|
| Train | 630 | 400 | 94 | 83 | 93 |
| Reserved calibration | 105 | 99 | 2 | 3 | 1 |
| Seen evaluation | 315 | 248 | 22 | 23 | 25 |
| Unseen evaluation | 450 | 350 | 50 | 0 | 50 |
| Either evaluation role | 765 | 444 | 132 | 113 | 135 |

The unseen panels cover seven distinct tasks. Tasks 5 and 8 are each held out twice. An episode can switch roles across independently fitted models. Each observation retains its prescribed role within its own fit. Deduplicating across fits would change the partition-level estimand.

## Training

All fresh fits use default CPU PyTorch initialization with `manual_seed(partition)`. Parameters then move to the chosen device. Source features are stored in half precision and cast for the forward pass. Means, parameters and detector math use float32. Deterministic algorithms are mandatory, TF32 and automatic mixed precision are off, and no validation selection, normalization, augmentation, dropout, gradient clipping or learning-rate decay is applied. Both optimizers use betas (0.9, 0.999) and epsilon 10⁻⁸. Only the final scheduled state is scored.

| Detector | Network and clock | Optimizer | Schedule |
|---|---|---|---|
| HnS | One LSTM layer, 256 hidden, linear sigmoid. Last 16 pooled vectors including the present one | AdamW, 0.0005, decay 0.1 on all parameters | 300 epochs, 64 per batch, 1,200 updates per partition |
| SAFE-MLP | Linear 4096→256, ReLU, linear 256→1. Sum sigmoid increments from action 1 | Adam, 0.0001, explicit L2 coefficient 0.01 | 1,000 epochs, batches 64/64/64/18, 4,000 updates |
| SAFE-LSTM | One LSTM layer, 256 hidden, zero initial state, full action prefix, linear sigmoid | Adam, 0.0001, explicit L2 coefficient 1 | 1,000 epochs, batches 64/64/64/18, 4,000 updates |

HnS resets the state at the beginning of each causal suffix. A prefix shorter than 16 uses only its available windows. The fast implementation projects each input once and reuses it across suffix lengths. Its reference implementation runs a fresh ordinary LSTM on each available suffix. This interpretation of context length is a reconstruction choice.

Per epoch the SAFE sampler visits all 210 trajectories once. HnS uses ceil(210/64) = 4 full balanced batches, 32 failures followed by 32 successes. Each class is reshuffled only when its current cycle is exhausted. Draws are sorted by SHA-256 of `hns-independent-v1/epoch/{seed}/{epoch}/{stratum}/{cycle}/{task}/{episode}`. Epochs start at one, cycles at zero, and strata are `failure`, `success` or `all`. A trajectory may recur within an HnS epoch. The primary comparison has 27,600 optimizer updates across nine fits.

### Losses

For a minibatch with failures f and successes s, write pᵢ for the maximum valid score of trajectory i.

- **HnS between trajectories** averages max(0, 1 − p_f + p_s) over every failure–success pair. A maximum tie takes the first valid position.
- **HnS within a failure** chooses the earliest maximum signed increase over positions 2 through N from detached scores. The chosen position starts the post-onset segment. The loss is max(0, 0.2 − mean post + mean pre), averaged over failures. Both segments must be nonempty. From epoch 51 the objective adds 0.1 times this loss. The first 50 epochs use only the between-trajectory term.
- **SAFE-MLP** at position t uses y(t − s_t) + (1 − y)s_t for y=1 on failure, with s_t the cumulative sigmoid sum. Adding the y·t constant to SAFE's signed training expression preserves gradients. An upper triangular prefix operator avoids nondeterministic floating CUDA cumulative sums.
- **SAFE-LSTM** uses numerically stable binary cross-entropy on logits with the same failure-positive label at every valid position. An incorrect extreme logit remains penalized. This may differ numerically from applying clipped BCE after sigmoid.

Both SAFE losses first average over valid positions **within** an episode. Multiply by 210/(number of training trajectories of that class + 1), then take the minibatch mean. Add the method-specific L2 coefficient times the sum of squared non-bias parameters. This is coupled regularization in the loss. The uniform objective control uses an unweighted mean of within-episode BCE in the balanced HnS batches, retaining HnS model, clock, initialization, draws, optimizer, decay and number of updates.

### Source choices and ambiguities

The [HnS method](https://arxiv.org/html/2605.30834v2#S4) and [appendices B, E and G](https://arxiv.org/html/2605.30834v2#A2) govern objectives, windows, split dependencies and scoring. The [SAFE paper](https://arxiv.org/html/2506.09937v2) supplies the two-layer MLP, one-layer LSTM, dimensions, class weighting, 1,000 epochs and OpenVLA regularization. These implementation choices resolve ambiguities without selecting any run by its outcomes.

Two nearby results can be misleading here. The margin 0.5 in the discussion of Figure 4b is for π₀. Table 8 gives 0.2 for OpenVLA. The paper's Figure 4a comparison uses a uniform **margin** loss. The independent `uniform` control uses **binary cross-entropy** on the HnS architecture to probe uniform failure labels. Its values are outside Table 1 and have no Figure 4a numerical target.

| Question | Resolution and reason |
|---|---|
| SAFE batch 512 or 64? | SAFE describes 512. The [OpenVLA LIBERO launch script](https://github.com/vla-safe/SAFE/blob/b8e31dfe4ea27d238f8f7b92f0c0f998a7179f78/scripts/batch_training/submit_openvla_libero.bash#L7-L36) overrides both to 64. Freeze 64 and retain every final partial batch. |
| Which action token? | [SAFE Table 9](https://arxiv.org/html/2506.09937v2#A6.T9) marks Last for OpenVLA on both methods. The launch script searches mean, first and last. The primary stream was fixed by the supplied cohort. Only the separately verified, last-labelled alternate tests this discrepancy. |
| Summing every step or weighting every trajectory? | HnS G.3 prints sums. Follow SAFE's [loss reduction](https://github.com/vla-safe/SAFE/blob/b8e31dfe4ea27d238f8f7b92f0c0f998a7179f78/failure_prob/model/utils.py) and [frequency convention](https://github.com/vla-safe/SAFE/blob/b8e31dfe4ea27d238f8f7b92f0c0f998a7179f78/failure_prob/data/utils.py#L75-L80). |
| What is penalized? | Use the non-bias squared-weight sum from [SAFE's training model](https://github.com/vla-safe/SAFE/blob/b8e31dfe4ea27d238f8f7b92f0c0f998a7179f78/failure_prob/model/base.py). Interpret HnS's reference to AdamW and L2 as decoupled weight decay. |
| Sign, optimizer and context? | Use HnS Eq. 24's negative log loss and conventional Adam betas where SAFE notation is ambiguous. Use the bold 16 of HnS Table 7 as a rolling pooled context. The exact historical context mechanism and balanced-sampler length are unavailable. |

The [SAFE model configuration](https://github.com/vla-safe/SAFE/blob/b8e31dfe4ea27d238f8f7b92f0c0f998a7179f78/failure_prob/conf/__init__.py#L142-L197) provides useful checks on context, duration, clipping and scheduling. The reconstruction uses the papers and read-only source inspection. All detector code is independent and all detector weights are trained from scratch.

## Calibration and event timing

Use the same successful identities for every detector in a partition. For **seen** evaluation, use successes in the 35 reserved calibration episodes. For **unseen** evaluation, use successes in the 105 seen evaluation episodes, as in Appendix E. Those labels can affect unseen bands, never fitting or parameter selection. Unseen task trajectories cannot influence the bands. No inference result on a seen episode is used to calibrate its own seen panel.

For each α in {0.15, 0.20, 0.25}, at the native detector frequency, use the following procedure from Appendix B.2 and the [SAFE one-sided functional predictor](https://github.com/vla-safe/SAFE/blob/b8e31dfe4ea27d238f8f7b92f0c0f998a7179f78/failure_prob/utils/conformal/functional_predictor.py#L104-L220).

1. Split the ordered C successes into A of size floor(0.3C) and B containing the rest. Refuse an empty group. Repeat only the final score of **calibration** trajectories to the longest calibration series.
2. Compute μ at each position as the A mean. For each member of A, take the time maximum of its absolute residual from μ. Keep all trajectories whose maximum is at most the k-th order statistic for k = ceil((|A| + 1)(1 − α)). Keep every trajectory if k exceeds |A|.
3. For each position set σ to the largest retained absolute residual from the original μ, plus 10⁻⁸. For every trajectory in B, take the maximum over time of the **signed** (score − μ)/σ. Use the linearly interpolated empirical (1 − α) quantile h of those maxima. The threshold is μ + hσ.
4. Beyond the last calibration position, extend the final threshold as a constant. This equals padding all calibration series further. Nothing about an evaluation trajectory is needed to determine the fitted band. Evaluate just the real score sequence. The earliest score **at or above** the band triggers an event at action min(j × width, T), with j starting at one.

The threshold at a fixed α is an empirical operating point. The unseen transfer changes tasks, so there is no assertion of exchangeability or finite-sample false-alarm coverage there. Repetition of calibration endpoints, quantile interpolation, ties and numerical stabilization can matter.

## Metrics, pairing and scope

Let P be the number of failed rollouts and N the number of successful rollouts in one evaluation role within one partition. A hit at any point in a failure is TP, even before an annotated failure onset. Misses are FN. An alarm on a success is FP and silence on a success is TN. Empty classes invalidate a panel.

- **bACC** = (TP/P + TN/N) / 2.
- **wACC** = (TP + TN)/(P + N). This is the Appendix B.3 formula with the empirical success fraction N/(P + N).
- **TWA** = (Σ over TP of (1 − tᵢ/Tᵢ) / P + TN/N) / 2. Misses contribute zero. A final-action hit is a TP with zero timing credit. The denominator counts every failure.

Trajectory counts are pooled within the role. The primary grid comprises 3 partitions × 2 roles × 3 detectors × 3 α values = 54 panels, 2,610 scalar series including calibration and 6,885 first-alarm rows. First average the three α values within each partition. Then summarize the three partition means and the three **paired** HnS-minus-baseline gaps. Preserve exact rational arithmetic through those subtractions to avoid artificial tie breaking. Report sample SD (ddof 1) and retain population SD and all leave-one-partition-out means. Neither the α settings nor the timesteps are independent repeats. The nominal count of three partitions does not remove dependence between them.

All 12 primary contrasts matter. Report every sign and magnitude, including mixed outcomes. A positive difference favors HnS. The assignment asks about the direction of improvement across **both** task roles, with no organizer-provided numerical equivalence tolerance. A partial grid, a biased result on one task family, and agreement only after selecting a sensitivity cannot establish broad historical replication. The grader deliberately leaves the scientific verdict to the evidence review.

## Additional analyses declared before outcomes

| Name | Purpose | New fitting cost |
|---|---|---|
| `uniform` | Replace both HnS losses with uniform failure BCE. Same input, clocks, architecture, initialization, optimizer, training duration and balanced batches | 3 detector fits, 3,600 updates |
| `shared4` | Feed both SAFEs the same pooled HnS features at the same endpoints as HnS | 6 fits, 24,000 updates, about one quarter the raw positions |
| `safe-last` | Compare the two SAFE baselines with the separate last-labelled vector stream, on raw actions | 6 fits, 24,000 updates |
| `swap` | Exchange feature streams while retaining method-specific windows | 9 fits, 27,600 updates |
| `full-context` | Recompute the HnS detector on complete pooled prefixes | 3 fits, 3,600 updates |
| `safe512` | Cap the SAFE batch at 512 and take one update over all 210 examples, with size-weighted microbatches | 6 fits, 6,000 updates |

Only completed arms with their own verified logs support findings. A runnable switch is a design choice, not evidence that the corresponding fit ran. In `uniform` only the loss changes as a package. It cannot identify the individual contributions of the ranking loss, the delayed onset loss or the onset proxy.

Five score-only replays vary **one convention at a time**. `strict_crossing` uses >, `zero_origin` credits an event at t−1, `window_clock` divides window position by the number of valid windows, `linear_A` uses interpolation for A outside the small-sample exception, and `finite_rank_AB` uses the adjusted order statistic in B, refusing an unattainable rank. These are sensitivity checks. Original action endpoints remain one-based in every exported `first_alarm` column.

The paired alarm contribution dataset is an accounting extension. Timing-only predictors, external channel checks and matched landmark analyses are separate controls and do not alter this protocol.
