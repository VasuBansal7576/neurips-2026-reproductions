# Research logs

This directory contains output from the numerical work, including unsuccessful attempts. Provider account identifiers, private dashboard links, personal paths and terminal control codes have been removed from copies. Numeric milestones and errors remain. The native research trace is a separate dataset. See [the rerun guide](../REPRODUCE.md) for commands and [the compute record](../provenance/COMPUTE.md) for resource accounting.

## From raw inputs to the test

| Run | What it records |
|---|---|
| [00a](00a-public-fetch.log), [00b](00b-reference-files.log), [00c](00c-earlier-files.log), [00d](00d-archive-index.log) | Public fetch status and digests, pinned release and earlier adapter sources, and an alternative public archive index checked during discovery |
| [00e](00e-transport-install.log), [00f](00f-numeric-resolution.log), [00g](00g-client-resolution.log) | Local transport dependency and exact numerical and provider-client dependency resolution |
| [00h](00h-preflight.log), [00i](00i-forecast.log) | Pilot guard and measured preflight of the split execution. No worker was requested by these two preflights. |
| [00j](00j-workflow-resolution.log), [00k](00k-workflow-pin.log) | Companion graph dependency resolution and pinned recheck |
| [01](01-fixtures.log), [02](02-reference-smoke.log) | Engineering data, histogram and scoring boundaries, method and reference compatibility |
| [03](03-fit-smoke-failure.log), [04](04-fit-smoke.log) | Initial failed comparison with the wrong short learning-rate horizon in the fixture, then the corrected numerical and checkpoint check |
| [05](05-pilot.log), [06](06-pilot-recovery.log) | Two failed pilot transfers. Each worker completed 32 direct steps, inference timing and in-memory checkpoint recovery. The provider rejected output blob creation with HTTP 401 on both attempts. |
| [07](07-cache.log), [08](08-baseline-confirm.log), [09](09-forensic.log) | Tiny direct versus split comparison, author-adapter coordinates for the three labels, older adapter and mask diagnostics |
| [11](11-activity.log), [12](12-activity-remote.log) | Source aggregation smoke test, then the complete 62-file remote checksum and aggregation output |
| [13](13-figure.log), [14](14-appendix-warnings.log), [15](15-appendix.log) | Figure 10 comparator overlap, appendix diagnostic with local numerical-library warnings, warning-free recomputation using explicit contractions |
| [16](16-source-comparison.log), [17](17-target-export.log), [18](18-calendar-and-mask.log) | Activity source comparison, exact field export, alternate month and planning-input checks |

## Implementation checks

The preliminary interfaces below were exercised with the real time-warp traces alone while matching jobs were active. There were no fitted-model numbers in these previews. Test fixtures have no role in the measured comparison.

| Run | What it records |
|---|---|
| [19a](19a-lesson.log), [19b](19b-graph.log), [19c](19c-unit.log), [19d](19d-bench.log) | Lesson and graph structure, unit tests, diagnostic-only viewer |
| [19e](19e-source-manifest.log), [19f](19f-browser-kernel.log), [19g](19g-workflow-layout.log) | Pinned reference files, JavaScript scoring boundaries and companion graph layout |
| [19h](19h-direct-pilot.log), [19i](19i-figure-regression.log), [19j](19j-expanded-fixtures.log), [19k](19k-records.log), [19l](19l-isolated.log), [19m](19m-cpu-snapshot.log) | CPU prefix versus direct pilots, exact repeat of 54 raster comparisons, expanded test suite, numerical receipts and retained errors, isolated NumPy dependency check and intermediate verification of the 6,750 available assignments |

## Main study

| Run | Complete output |
|---|---|
| [10](10-cpu.log), [10a](10a-validation.log) | CPU preparation, validation and transfer of all 36 [assignment blocks](../assignments/) |
| [20](20-gpu21.log) | Full seed 21 fit and all analytical trajectories. [Every training update](../results/steps-21.jsonl) · [worker report](../results/run-21.json) |
| [20a](20a-prefix.log), [20b](20b-baseline.log) | Pilot-prefix comparison and independent analytical check of the returned coordinates |
| [20c](20c-live-sample.log) | Independent NumPy forward pass on one real held-out excursion and the corresponding analytical prefix for the companion Workflow |
| [21](21-gpu42.log) | Full seed 42 fit. [Every training update](../results/steps-42.jsonl) · [worker report](../results/run-42.json) |
| [22](22-gpu63.log) | Full seed 63 fit. [Every training update](../results/steps-63.jsonl) · [worker report](../results/run-63.json) |

The optimizer emitted milestones on the first update and every 50th update. Each fit additionally returned all 3,000 training records in JSONL. The 36 CPU blocks store all 9,000 assignment records, sample digests and permutations. The CPU workers wrote to a shared output stream. At step 1,100 two labels interleaved as `PAIRPAIR` on the same line. Both complete JSON objects remain there. [The receipt test](../tests/check_records.py) decodes individual records, compares the CPU and GPU milestones to the full files and checks the original transfer digests. [Replay](../reproduce.py) independently validates every stored permutation and re-scores the data.

## Analysis and companion checks

The following logs cover the final artifacts, with each failed check retained alongside any correction.

| Logs | What to check |
|---|---|
| [Analysis](23-analysis.log) · [isolated replay](23a-replay.log) | Recomputed primary scores, the frozen decision rule and sampling controls. Only NumPy is available as a third-party library for the replay. |
| [Appendix comparison](23b-learned-check.log) · [sensitivity replay](23c-audit.log) · [records](23d-records.log) | Secondary learned results, analytical re-planning, and completeness of the experiment receipts before settlement. |
| [Reference scorer](24-reference.log) · [checkpoint replay](25-checkpoint.log) | Each primary path was compared with the authors’ released evaluator. Subsets of predictions were independently rebuilt from the saved weights. |
| [Additional queries](25a-midpoints.log) · [replay](25b-midpoints-replay.log) | Post-hoc model evaluations between samples. No new point enters a registered result. |
| [Assets](26-assets.log) · [first browser test](26a-bench.log) · [lesson](26b-lesson.log) | Build from measured data and offline tests at different viewport sizes. |
| [Interpolation tests](26c-interpolation.log) · [browser](26d-bench.log) · [midpoint tests](26e-midpoint-view.log) · [browser with midpoint panel](26f-bench.log) | Cross-language scoring, geometric checks, display of extra observations, original denominator preserved and file export. |
| [First download test](26g-ui.log) · [CSV test](26h-csv-check.log) · [viewer](26i-ui.log) · [explainer](26j-lesson.log) | A browser download lost negative-zero signs on time-warp coordinates. The values compared equal numerically but failed the SHA-256 check. Explicit serialization now preserves the signs. All nine viewer exports round-trip exactly. Both interfaces hide corrupted inputs. The change affects CSV formatting only. |
| [Workflow](27-workflow.log) | Three held-out cases, shared fields, changed-case rejection and registered endpoint. Gradio emitted a warning about the beta status of Workflow. |
| [Dataset](28-artifact.log) · [isolated check](28a-isolated-artifact.log) | All 73 rows, replay of 1,858,600 positions, lossless export, linkage to the study and deliberate corruption checks. |
| [Final receipts](29-records-final.log) | Recheck the assignment and fit evidence against the provider settlement and the sanitized logs. |

The [compute ledger](../provenance/COMPUTE.md) records the final provider charges. Native conversation records are held separately from these numerical outputs. A provider or shell interface may truncate a displayed excerpt in the session. The files here retain the captured process streams subject to the redactions described above.
