# Rerun guide

Use a complete copy of this directory with the binary files materialized. All commands start here. Python 3.12 is the tested minor version. The ordinary entry point has no network code, service deployment, authentication or automatic provider fallback. A fresh fit is compute intensive. For a fast check start with the saved traces.

## 1. Verify the published measurements

With an environment containing NumPy 2.2.6, run

```bash
python reproduce.py replay
```

This path loads only NumPy and the standard library. It verifies the frozen protocol, input, archived PMF, 36 assignment banks, 9,000 training updates, checkpoint keys, source and output digests, 6 native runs and 64 additional angle draws. It recomputes both metrics and the registered controls and compares every result with [results.json](results.json). Integer counts and identifiers must match exactly. Float comparisons allow cross-platform roundoff. It will fail on a missing record. The measured spatial positions and time stamps live in safe array-only NPZ files. All readers use `allow_pickle=False`.

Open [index.html](index.html) with its [site](site/) directory intact. There are no external plotting packages or network requests. Its separate JavaScript implementation recomputes coverage and point counts from the original float64 arrays and checks agreement at startup. If you have Node 22+ the same implementation can be checked from the terminal.

```bash
node tests/check_browser.cjs
```

The Node test includes a round trip of all nine traces through the CSV formatter, down to the sign bit on zero coordinates. The [portable offline test](tests/check_ui.py) also verifies actual browser downloads of both seed-21 arms against the run digests. It tests all seeds and controls, screen sizes, the linked maps, keyboard actions and a deliberately corrupted in-memory checksum. With Python 3.12 and a local Chrome or Chromium executable, use a separate optional test environment.

```bash
python -m pip install -r tests/browser.lock
MILANO_CHROMIUM=/absolute/path/to/chromium python tests/check_ui.py
```

If Playwright’s matching Chromium is already installed, omit the environment variable. The test opens the local files with the browser context offline. No web server is needed. [CSV checks](logs/26h-csv-check.log) · [browser results](logs/26i-ui.log).

## 2. Train and evaluate from scratch

On Linux x86-64 with a CUDA-compatible driver and one GPU, create a new environment. The [direct pins](requirements.txt) are the scientific dependencies. The [Linux lock](requirements.lock) includes PyTorch’s exact CUDA wheels. Use a separate environment for the Modal client and optional data audit. This benchmark never uses a device automatically outside the current process.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
python reproduce.py
```

That last command trains seeds 21, 42 and 63 sequentially with exact per-step optimal assignments. It builds the time-warp arms and the fresh controls and computes the verdict. With one CUDA device, inference and optimization use it, with TF32 disabled. On a CPU-only system the script falls back to CPU and may take much longer. You can explicitly require CUDA with `--device cuda`. All new results go into a new UTC-named directory under `reruns/`. Supplying `--run new-fit` instead chooses a new, non-existing location. Results in this study are never overwritten. The root of a new fit includes `target.npy`, `run.log`, `results.json` and subdirectories `results/` and `diagnostics/`.

A faster alternative uses the exact paired minibatch assignments computed during this study.

```bash
python reproduce.py train --device cuda --reuse-assignments --run cached-fit
python reproduce.py replay --run cached-fit
```

This is still a complete 3,000-step training run for each seed. Assignment depends only on the input draws, never on model outputs or gradient history. On each update [the reader](src/coupling_cache.py) regenerates the source and target points, checks the seed, step, permutation and SHA-256 over both input arrays and the order. It independently repeats the first full pairing per seed. The original scientific dependencies and x86-64 numerical behavior are important. A different SciPy or CPU arithmetic path can change a least-significant bit. If the strict hash check fails, omit `--reuse-assignments` and generate new assignments. Never relax the check to force a match. Cached results retain the original CPU durations as provenance. Their `runtime_min` includes the original preparation cost, so it is unsuitable for timing a new cache-only execution.

Full numerical identity is not guaranteed across drivers or GPUs. The primary artifacts include the exact trajectories, model weights, training losses and diagnostics. Reintegrate selected positions or the full latent paths from the weights with

```bash
python reproduce.py checkpoint --device cpu
python reproduce.py checkpoint --device cuda --all-points
```

The default checks 16 evenly spaced points per fit. The guard allows 10⁻⁴ absolute coordinate error for hardware and batch-shape differences. The scientific measurements always use the saved full paths. Separate tests compare metrics to within 10⁻⁹ against the author code.

## 3. Recheck the independent evidence

```bash
python reproduce.py audit
python src/excursions.py
PYTHONPATH=src python -m unittest discover -v -s tests -p 'test_*.py'
PYTHONPATH=src python tests/check_cache.py
PYTHONPATH=src python tests/check_pilot.py
python tests/check_records.py
```

The audit re-scores the learned-arm Appendix N.1 measurements and checks the deposited array against monthly summaries, channel and orientation alternatives, the older and released analytical adapters, Tables 7 and 8, the diagnostic score matrix, the calendar sensitivity and the within-excursion geometric checks. It never reads raw records. Both the replay command and the separate excursion check recompute native and equal-count versions of each fresh draw from the saved paths, and verifies the [secondary breakdown](diagnostics/excursions.json). The pilot check compares the complete numerical prefixes and analytical file hashes of both failed transfers with the independent seed 21 restart. Engineering tests use small fixtures, excluded from all reported estimates.

For a reference-code comparison, use [the recorded public revision](provenance/references.json). This optional command fetches 20 public files, about 251 kB, into a new directory. It checks file sizes, Git blobs and SHA-256 before saving. Inspect them before importing. Use `python tests/reference_files.py reference-code` without `--fetch` to check an existing copy.

```bash
python tests/reference_files.py reference-code --fetch
PYTHONPATH=src:reference-code python tests/check_reference.py --full
PYTHONPATH=src:reference-code python tests/check_fit.py
```

To compare the published figure, supply a local copy of [arXiv 2605.13063v1](https://arxiv.org/pdf/2605.13063v1). The optional command requires PyMuPDF 1.26.7. The program checks the paper SHA-256 and extracts the panel in memory. The first program reports overlap counts and fractions. The second applies the secondary overlap test to the learned panel and re-evaluates six Appendix N.1 metrics. Omit its `--pdf` option to recalculate those metrics without PyMuPDF.

```bash
python -m pip install PyMuPDF==1.26.7
python src/panel.py paper-v1.pdf --out figure-new.json
python src/learned_check.py --pdf paper-v1.pdf --out learned-new.json
```

The [upstream reconstruction](data/README.md) is optional and separate. It is unnecessary to download the archive to verify the scored traces. To repeat the original data audit independently, provision sufficient network and scratch capacity on a machine where that is permitted. It reads one 5,426,415,532-byte public ZIP into a temporary file, verifies each daily file in memory and emits monthly totals with daily receipts. This can use several GiB of memory. In a fresh environment with Python 3.12, NumPy 2.2.6 and PyArrow 22.0.0, run

```bash
PYTHONPATH=src python - <<'PY'
import json
from pathlib import Path
from activity import run
dest = Path("new-source-check")
dest.mkdir()
receipt, totals = run(json.loads(Path("data/daily-files.json").read_text()))
(dest / "monthly-sums.npz").write_bytes(totals)
(dest / "source-audit.json").write_text(json.dumps(receipt, indent=2))
PY
python src/source_audit.py new-source-check --out comparison-new.json
```

This code does not submit guestbook or account information. See [attribution and share-alike terms](data/README.md) before reusing the data.

## 4. Actual execution route and recorded failures

The measured run used the same [run_stage](src/experiment.py) routine with fitting and assignment on separate hardware. [split_modal.py](split_modal.py) is the opt-in provider client used for the split. [on_modal.py](on_modal.py) contains the initial direct pilot, the credit preflight and configuration. [check_source_modal.py](check_source_modal.py) is the separate data audit. [host.lock](host.lock) pins the client. Normal replay and training skip all three clients.

* Two 32-step pilots timed the full batch and schedule on an L4. Both completed numerical work and checkpoint round-trip verification, then failed in the provider’s blob export with HTTP 401. The intended permission change in the second attempt did not apply. Logs [A](logs/05-pilot.log) and [B](logs/06-pilot-recovery.log) preserve both failures. Their emitted measurements are [recorded here](provenance/pilot-observations.json). No pilot score entered a result and no pilot checkpoint was available to resume.
* [Transfer correction](provenance/transfer-only.diff) removes the optional job restrictions that prevented normal artifact output. No credentials or external services were attached to the training container. The private, attached jobs have no deployment or persistent volume. There are no automatic retries.
* Preparation was split into twelve 250-update blocks per label, on three independent CPU workers. The worker loop checks credits and time. [Changes to the learner](provenance/cache-only.diff) introduce a checked data-only assignment input. Fitting begins from a fresh initialization for all three seeds. The GPU runs execute one after another.
* Every launch was credit-guarded. [Timing and cost](provenance/COMPUTE.md) distinguishes forecast, provision and attributed provider charges. Old prices and limits are historical evidence. Anyone opting into cloud compute must verify their own available credits and rates. The ordinary local command performs the study without requiring an account.

## 5. File map and conventions

| Files | How to read them |
|---|---|
| `results/cfm-S.npz` and `results/warp-S.npz` | `pos[N,2]` in x,y order, `times[N]` relative nominal times, `domain`, `method`, `seed`. Seed S identifies the fit or analytical draw. |
| `results/cfm-S-fresh.npz` and `results/warp-fresh.npz` | `pos[16,N,2]` with `seeds[16]`. One shared set of baseline controls. |
| `results/weights-S.npz` | Float32 dense network weights and biases, plus JSON metadata. |
| `results/steps-S.jsonl` | All 3,000 loss, gradient, rate, jitter, convergence and timing records for a fit. Step numbering starts at 1. |
| `results/run-S.json` | Environment, target, durations, assignment block digests and file hashes. Seed 21 also owns all analytical outputs. |
| `assignments/block-S-EEEE.npz` | Zero-based start EEEE, `order[250,2048]` unsigned 16-bit indices, JSON `meta`, JSON `records` with every CPU pairing digest and stop error. |
| `diagnostics/warp-unmasked-S.npz` | Real analytical diagnostic traces using the unmasked planner. No role in the verdict. |
| `diagnostics/sensitivity.json` | Additional mask, date-window and interpolation analyses. |
| `results.json` | Per-label values, denominators, population SDs, paired differences, descriptive intervals, controls and decision fields. |

To recreate the equal-excursion file separately, use `python src/excursions.py --out excursions-new.json`. To regenerate the data bundle read by the viewer after the archived run passes all checks, use `python src/site_data.py study site/data.js`. To rebuild the separate lesson’s numeric bundle, use `python src/site_data.py lesson path/to/lesson/site/data.js`. Both programs use actual measured paths. No third-party browser dependencies are required.

## 6. Optional post-hoc map queries

Run `python src/midpoints.py` from this directory in the full environment to check the archived [additional model queries](diagnostics/midpoints.json) against the saved checkpoints on CPU. The script reconstructs the [post-hoc selection](provenance/MIDPOINT-PLAN.md), checks the sampled endpoints, and verifies the classification and coordinates of every selected midpoint. Use `--out new-midpoints.json` for a separate output. The diagnostic leaves the original paths, scores and hit denominators intact.
