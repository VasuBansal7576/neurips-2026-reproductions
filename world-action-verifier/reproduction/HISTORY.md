# What survives from the paper?

The [paper](https://arxiv.org/abs/2604.01985v2) is dated 29 May 2026. The PDF gives the 200-label start, three rounds of 100 labels, five seeds and an emphasis on round two. Algorithm 1 on page 4 steps the inferred action. Appendix E.2 describes exchange with box contents. The released observation has no field for those contents. The deposit rule agrees with every recorded pool transition, but counterfactual equivalence to hidden-state swaps cannot be established.

## Source recovery

Inspect [the first public revision](https://github.com/world-action-verifier/wav_minigrid/tree/3452f18f9bd75d424f64c183135da573ac05f48c), [the May release](https://github.com/world-action-verifier/wav_minigrid/tree/59ecb2e884971a11e884014cbe05fa6bea97d58b) and [the assigned November commit](https://github.com/world-action-verifier/wav_minigrid/tree/3c8c16ba14a4afbbdfb44fb8f9908b12973e9fa3). The archival test was present before v2. It persisted through 6a81ea9. The November change 15f0f08 replaced its contents. Git history under the data-pool filename has just one blob. These claims concern the 46 revisions reachable from the pin. They cannot rule out untracked author files.

| Evidence | 12 May commit | Assigned release | PDF |
|---|---:|---:|---:|
| Active test | 10,368 | 434 | 10,368 |
| Pool | 28,035 | 28,035 | 28,273 |
| Video file | 25,000 | 28,000 | 28,000 |
| Additions per round | 50 | 100 | 100 |
| Active rounds | 2 | 5 | 3 |
| Uncertainty passes | 20 | 5 | unspecified |
| Oracle random share | 10% | 30% | unspecified |
| Active inverse updates | absent | 50 epochs per round | update indicated |
| Action in oracle acquisition | recorded | recorded | inferred |

The [May evaluator](https://github.com/world-action-verifier/wav_minigrid/blob/59ecb2e884971a11e884014cbe05fa6bea97d58b/src/wav_minigrid/al_utils.py) and [November evaluator](https://github.com/world-action-verifier/wav_minigrid/blob/3c8c16ba14a4afbbdfb44fb8f9908b12973e9fa3/src/wav_minigrid/al_utils.py) agree on normalization. For each row average the sum of three categorical negative log probabilities across 36 positions. Add ten times the sum of squared residuals for the carry color and object IDs. Average over rows, including a partial last batch at its true size. These squared distances depend on arbitrary category IDs. They can dominate the result. The PDF does not specify this formula. Do not rescale numbers to force plot agreement.

Five additional AFS checkpoints survive in the May tree. Each reports seed 22, round 2 and only 60 labels. The embedded loss values match neither direct rescore under the archived test nor the release test with the shared world-model implementation. See results/author.json. They cannot stand in for five independent sessions, and the original purpose of those checkpoint metrics is unresolved.

## Contamination and exposure

With exact equality over grid, carry, action and both successor components, 5,043 archive rows occur in the pool and 132 in the initial corpus. They need not be distinct. Of 10,368 rows only 7,158 distinct transitions remain. Of 434 release rows none occur in the pool and three occur in the base. The group of 200 base examples has 197 unique transitions. A repeated deterministic state can arise independently. Overlap does not establish how data was collected.

Never filter training with test IDs. Score both fixed files as saved and report four sensitivities. Remove base transition matches only. Exclude every state in the base or acquisition pool, even if the action differs. Additionally exclude starting states in the current video file. Equalize action weights on the complete test. These last two checks are exploratory. Absence from the current video file cannot certify absence from historical pretraining. results/rounds.csv separately counts test rows matching actually acquired training labels per arm. No-op diagnostics were added after observing the first fixed replay. These describe possible mechanisms and cannot isolate a mediator.

## Source boundaries

An [earlier public submission](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-wav-2604.01985/blob/main/README.md) had already identified the recorded-action branch and test discrepancy. This audit independently recovered the old test, added action interventions, checked all 196,245 pool counterfactuals against the released oracle and scored both tests with a separate loss implementation. No previous submission logs enter the estimator. The authors' code, frozen inputs, weights and trained derivatives are excluded from this repository. Fetch them locally by commit. Original code and generated summaries use the included license. Rights in external sources remain with their respective owners.

### Additional provenance checks

The public repository showed one branch, no tags and no release assets at inspection. The maintainers discuss [inverse updates](https://github.com/world-action-verifier/wav_minigrid/issues/4), [task-specific box modes](https://github.com/world-action-verifier/wav_minigrid/issues/8) and [video pretraining](https://github.com/world-action-verifier/wav_minigrid/issues/9). The replies describe code changes. They do not authenticate the data actually used to train the supplied video weights. The world-model and video checkpoint files have unchanged Git objects across the history inspected. This audit uses that particular video prior without asserting its training labels. The video loader warns about eight absent action-adapter keys. Those layers are bypassed in video inference. The forward model and IDM starts are separately loaded from their own files.

The public paper supplies no numerical whisker labels. The reconstructed SVG estimates whisker half-lengths near 0.20, 0.15, 0.15, 0.08 and 0.04 from the published graphic. Reading precision and unknown aggregation preclude treating these as standard deviations.

## Subsequent source clarification · 12 December 2026 IST

The [June 21 maintainer reply on issue 1](https://github.com/world-action-verifier/wav_minigrid/issues/1#issuecomment-4760601485) attributes the supplied checkpoint to the 25,000-transition video file, says exploration candidates were excluded from pretraining, and distinguishes balanced exploration evaluation from random video validation. It identifies Table 2's 28,000 as an earlier count. The [June configuration](https://github.com/world-action-verifier/wav_minigrid/blob/94c218eeac5e32f23f8dc22ee89e02ef33ef8e77/exps/train/config.py) names that file. The 10,368-row active test is the one present at this revision. Together this makes it a strong candidate for the reported evaluation.

An independent [Git object and array-header check](results/provenance.json) shows the same video weights in February, June and November (blob b92ef07d). June had 25,000 video rows and November had 28,000 under the same name. The maintainer attribution matters more than the later filename. No master row lineage or per-seed plotting logs are supplied. The intended non-overlap of video pretraining and exploration is a separate question from exact test/pool matches. The existing video-exclusion sensitivity deliberately remains a check against **November** states. It does not identify the checkpoint's training split. Neither the protocol nor the run was changed after reading this correction.

For independent verification after fetching the cache, run `python provenance.py .local`. The accompanying report reflects the committed Git trees, with no training or scoring involved.

## Separate post hoc figure audit

The coordinating study supplied an [interactive figure audit](figure_audit/index.html) and [method and assumptions](figure_audit/README.md). Under sample-SD whiskers, the v2 drawing bounds all WAV errors below all Random errors for both four and five observations. A standard-error interpretation does not guarantee this. The two drawings fit a five-to-four single-deletion transformation with sample SD. They also fit two five-observation panels with two changed values. Neither identifies what the authors actually did. These are conditional arithmetic constraints on the drawings, separate from the five paired seeds trained here. They change neither the local protocol nor the verdict.
