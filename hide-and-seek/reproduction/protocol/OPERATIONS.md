# Running and auditing the detector comparison

## Three distinct checks

1. **Public arithmetic.** In the reproduction directory run `python -B -S verify.py`. This standard-library command checks the 20-file runner lock, complete schedules, non-sensitive training measurements, role counts, metric arithmetic, partition-level estimates and paired differences. It does not claim to rederive first crossings without individual predictions.
2. **Private score replay.** If you hold your own weights-free result directory, run `python -B -S -m hns grade --out "$OUT" --arm primary` and `python -B -S -m hns audit --out "$OUT" --arm primary`. These commands reconstruct bands and first crossings from the scalar series, validate all dependencies and compare an independent calculation to the output. Both commands are offline and use no third-party Python packages, embeddings or checkpoints.
3. **Fresh training.** Independently obtain the exact [third-party s7 cache](https://huggingface.co/datasets/youhan-lee/vla-fd-libero-openvla/tree/5820a42d59d105b237b85937310f0ff0ad3dd882/dtw-features-1step), subject to its terms. Its contents and detector outputs from the upstream project are excluded. The runner reads only the five numeric members of the pinned input. It has no download code, payments integration, telemetry, network client for training, remote provider control or retry loop.

A variable-length score sequence reveals the duration of the underlying episode. For this reason, individual score traces, source labels, durations, full provider files and the native private research archive stay outside the public technical package. The aggregate dataset and published statistics provide independent arithmetic checks. Full training requires access to the input.

## Environment

Use CPython 3.11 or 3.12. For detector training, use an isolated environment with NumPy 2.2.6 and PyTorch 2.8.0. The accelerator target is the official CUDA 12.8 build, a compatible host driver and one NVIDIA L4 with 24 GB. The paper used Python 3.10.19, PyTorch 2.10.0 and an A6000 with 48 GB. The CPU path uses one math thread. Other GPU models and library releases may differ numerically even with deterministic flags. A free CPU host can validate the implementation with the fixture. Do not extrapolate a fixture run's speed to 4,096-dimensional training.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install numpy==2.2.6
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONDONTWRITEBYTECODE=1
```

For a CPU-only machine install the compatible CPU build of torch 2.8.0 instead. See the [official build choices](https://pytorch.org/get-started/previous-versions/) and the [deterministic operations reference](https://docs.pytorch.org/docs/2.8/generated/torch.use_deterministic_algorithms.html). The runner forces deterministic algorithms, disables TF32 and never silently switches from CUDA to CPU.

## Unmetered software check

From a fresh directory containing the runner and frozen protocol, on a confirmed unmetered CPU, run the following command.

```sh
python -u reproduce.py --fixture --device cpu --out check-output --unbilled --wall-seconds 120
python -B -S -m hns audit --out check-output --arm primary
```

The deterministic eight-dimensional fixture has 500 shuffled identities, irregular trajectories, drift, transient changes and variable failure signals. It retains the 210/35/105/150 role sizes but uses six hidden units, two epochs and a single warmup epoch. The compressed local archive and all result files are explicitly marked or scoped as software controls. Synthetic reports cannot carry a comparison with the paper.

## Real input, dry setup and train-only timing

Use a local absolute input path, a private output root and a separately prepared operator budget. The setup validates the source length and hash and checks the numeric headers and training identities. It does not read individual labels. The following commands assume a metered **already provisioned** allocation. They launch no job.

```sh
S7=/tmp/work/data/s7.npz
OUT=/tmp/work/outputs
LIMITS=/tmp/work/budget.json

python -u -m hns dry --data "$S7" --out "$OUT" --device cuda \
  --budget "$LIMITS" --wall-seconds 90 --partition 0 --arm primary
python -u -m hns smoke --data "$S7" --out "$OUT" --device cuda \
  --budget "$LIMITS" --wall-seconds 300 --partition 0 --arm primary --smoke-epochs 5
```

The smoke test first times true 210-episode training epochs for each detector, with four optimizer updates per epoch. The shortened HnS timing schedule exercises the inter-only branch on epoch one and the combined loss afterwards. It discards that model. For the functional pilot, form four temporary roles using **only that partition's 210 training IDs**. The two smallest training task indices supply 60 mock unseen episodes. For each remaining training task, ranks 0–17 fit, 18–22 calibrate and 23–29 provide mock seen evaluation. Fresh initialization, 90 training episodes, a checkpoint save and reload, a second update epoch, 25 calibration, 35 seen and 60 unseen trajectories exercise inference and all six role-by-α panels. No pilot output enters a later scientific fit.

The machine-readable timing file is `_smoke/primary/p0/timing.json`. The central estimate uses the median after the first epoch, the planned epoch count, staging, a 3× allowance for scaling up pilot evaluation, checkpoint cost and first-epoch overhead. The conservative scenario uses 1.5× the slowest post-initialization epoch, twice the estimated overhead and ten extra seconds per detector. The all-partition figures add source opening once to three times the per-partition estimates. Account separately for process initialization, queueing, image setup, transfers, subsequent invocations and shutdown. Estimates are not guarantees. The data hash, device, timing vectors, memory peaks and effective configurations are retained.

## Full fit

For one complete arm and local grading in the same process, choose an approved time bound in seconds. The wrapper reserves a short tail for grading.

```sh
python -u reproduce.py --data "$S7" --out "$OUT" --device cuda --arm primary \
  --budget "$LIMITS" --wall-seconds "$WALL" --grade-reserve 60
```

For a shorter attached allocation, use `run` and move grading to an offline CPU. Choose `--partition all` or a single 0, 1 or 2. Each selected partition completes its requested fits before prediction. A partial set cannot produce a three-partition report. Individual `--method` choices are `hide_seek`, `safe_mlp` or `safe_lstm`. Omitting the flag runs all new fits required for that arm. The output root is shared by related arms.

```sh
python -u -m hns run --data "$S7" --out "$OUT" --device cuda \
  --budget "$LIMITS" --wall-seconds "$WALL" --partition all --arm primary \
  --checkpoint-every 50 --log-every 25 --resume
```

- For the objective control replace `primary` with `uniform`. It fits HnS with uniform BCE and the same sampled trajectories. The report compares that result to the primary HnS fit.
- For the shared input and clock check select `shared4`. Only the two SAFE models are retrained. Grading reuses primary HnS.
- For the last-labelled sensitivity select `safe-last` and supply `--safe-alt "$LAST_NPY" --safe-alt-sha256 "$LAST_SHA"`. This alternate has to be an independently verified NPY with **the same action-row order** as the base archive. The runner checks digest, dtype, shape and size. It cannot establish ordering or token semantics from a header. The base source is still required.
- `swap`, `full-context` and `safe512` are specified in [the protocol](PROTOCOL.md). They are separate experiments. Changing a flag does not convert one fit to another.

The recorded last-labelled sensitivity used the numeric feature matrix in [the same revision's last-labelled archive](https://huggingface.co/datasets/youhan-lee/vla-fd-libero-openvla/tree/5820a42d59d105b237b85937310f0ff0ad3dd882/runs/last/s7/LIBERO/hide-and-seek). The source path is `runs/last/s7/LIBERO/hide-and-seek/windows.tar`. The uncompressed NPY SHA-256 is `875848ec8eecd6a19f4ddd5fe2f8ebc8b16bd4897304677938a7fcef043dbc13`. This digest covers the complete NPY file, including its header. It does not cover the enclosing TAR file. Use the original NPY bytes, with 199,409 rows and 4,096 little-endian FP16 columns. Verify that all 500 task and episode keys, offsets, lengths and outcome flags agree with s7 before fitting. A publicly accessible source does not automatically grant redistribution rights.

To repeat all three additional comparisons, complete the primary run first, retain its outputs and run the following arms sequentially. Use a fresh budget calculation for each attached allocation and preserve the cumulative spending history. The second and third arms each train six new detectors. The first trains three.

```sh
LAST_SHA=875848ec8eecd6a19f4ddd5fe2f8ebc8b16bd4897304677938a7fcef043dbc13
python -u reproduce.py --data "$S7" --out "$OUT" --device cuda --arm uniform \
  --budget "$LIMITS" --wall-seconds "$WALL"
python -u reproduce.py --data "$S7" --out "$OUT" --device cuda --arm shared4 \
  --budget "$LIMITS" --wall-seconds "$WALL"
python -u reproduce.py --data "$S7" --out "$OUT" --device cuda --arm safe-last \
  --budget "$LIMITS" --wall-seconds "$WALL" --safe-alt "$LAST_NPY" --safe-alt-sha256 "$LAST_SHA"
```

For each additional arm above, grading needs all four files from each of the three primary HnS fits plus each new fit's four files. A primary summary alone cannot supply the shared reference. An additional local, post-hoc diagnostic on the shared-input SAFE-LSTM uses `python -B -S zero_spread.py --fresh "$OUT" --out "$OUT/zero-spread.json"`. It masks exact zero-spread positions when recalibrating and scoring partition 1. The recorded observations and the worst-case single-partition bounds apply to this run. A fresh run can differ numerically.

To split fitting and prediction, substitute `fit` and later `predict` for `run`. Add `--until-epoch K` to `fit` only to pause a single fit at epoch K, then resume without that flag. Use `--resume` to continue from the last intact two-slot checkpoint under the same environment and input digests. It rejects modified committed state. A loss of the entire ephemeral job also loses its local checkpoints. There is no cloud checkpoint service or automatic recovery. A new billable attempt needs a newly bounded budget including the earlier spend.

## Storage, compute and guard

One FP16 source matrix occupies 1,633,558,528 bytes at 199,409 × 4,096. The full file is 3,267,130,906 bytes. Source members are read-only memory maps. Only one selected, right-padded feature tensor is retained at a time. With 210 training episodes and 520 actions, raw FP16 staging is about 0.83 GiB, and a float32 pooled tensor is about 0.42 GiB. Activations, workspace, model parameters and optimizer states require additional memory. The largest HnS input projection is shared across sliding contexts. Indices transfer once per epoch and detached training statistics return once per epoch. No Python time-step loop copies observations between host and device.

An initial order-of-magnitude estimate for the nine primary fits was 8–12 PFLOP of FP32 work at 520 padded steps. Sustaining 4–12 TFLOP/s would imply roughly 11–51 minutes before startup and other overhead. Always prefer measured smoke data for a decision. The 24 GB L4 path was selected for the independent test. A 24 GB A10G or 48 GB L40S is a candidate requiring a new bound and timing run. A smaller SAFE microbatch can be requested with `--micro-batch 32` on a SAFE-only invocation. This preserves the sample-weighted update by gradient accumulation but can change floating-point order. HnS must keep all pairs in one balanced batch.

`--unbilled` asserts genuinely unmetered execution. A metered command requires `--budget` with exactly these JSON fields, using actual verified values. Monetary values are USD. The explicit cap comes from the operator, never the example or the model.

| Field | Meaning |
|---|---|
| `cap_usd` | Authorized cumulative ceiling for this work |
| `active_usd` | Confirmed available prepaid credit at the allocation start |
| `prior_usd` | All earlier attempts, including pilot and retries |
| `reserve_usd` | Conservative amount for transfer, storage or other charges outside the timed allocation |
| `hourly_usd` | Verified all-in hourly price for the selected resource |
| `quantum_s` | Provider billing increment in seconds |
| `timeout_s` | Hard provider timeout including chargeable setup |
| `start_unix` | Integer Unix seconds at or conservatively before the allocation's billed start |
| `teardown_s` | Positive shutdown reserve |
| `prepaid_only` | Must be true |

Round the entire provider timeout up to a billing increment. Multiply by hourly USD divided by 3,600 and round up to cents. New liability is this upper bound plus reserve. It must fit active credits, and the same amount plus prior spend must fit the cumulative ceiling. Never reset the start or provider deadline between commands in the same allocation. The local wall budget is the smaller of the requested wall time and time remaining before the shutdown reserve. The local check is cooperative. A separate external hard stop is essential for a slow kernel, a stalled transfer or a killed process.

## Evidence map

| Path within the private result root | Meaning |
|---|---|
| `_logs/*.jsonl` | Flushed setup, training steps, loss components, timing, failures and progress |
| `_dry/` and `_smoke/` | Metadata check and separate training-only profiles |
| `ARM/pN/METHOD/fit.json` and `epochs.jsonl.gz` | Effective configuration, training membership, initialization and final hashes, optimizer schedule, draw digests, losses and times |
| `ARM/pN/METHOD/predict.json` and `scores.jsonl.gz` | Prediction provenance and complete unpadded scalar series for 290 nontraining trajectories |
| `_checkpoints/` | Private local tensors and optimizer state. Exclude from transport, scoring and publication. |
| `reports/ARM/main/` | Matched summary, panels, long-format alarms, calibration groups and bands, input digest inventory and independent audit receipt |

For private offline scoring, preserve only the four per-fit files in their original relative paths and use the exact locked runner. Keep the separate logs for research review. `grade` writes the report and checks an independently implemented calibration and metric calculation. `audit` checks an existing report. Optional `--replay` values are listed in [the protocol](PROTOCOL.md). `first_alarm` is blank for an unalarmed trajectory and one-based in action time otherwise. `native_window` gives the one-based score position. The full inputs and individual outputs are unnecessary for the public aggregate verifier.

## Rebuild the scoring sensitivity counts

After the primary grade, run the following commands against your own private output directory. They use the existing score logs and the Python standard library. Each grade rechecks the frozen model schedule and the scored identities. No model fitting is involved.

```sh
for convention in strict_crossing zero_origin window_clock linear_A finite_rank_AB
do
  python -B -S -m hns grade --out "$OUT" --arm primary --replay "$convention" || exit 1
done
python -B -S rescoring.py --fresh "$OUT" --out "$OUT/replay_changes.csv"
```

The output has 54 complete panels per convention. A gained TP or FP is an alarm that appears in the replay. A lost TP or FP disappears. Earlier and later counts compare first action endpoints when both alarms exist, across both classes. The total number of changed endpoints is the sum of those six counts. A timing-credit change can also occur with the first action held fixed, as for the zero-based origin check. The public verifier compares the decision counts to each main and replay confusion matrix and checks the direction of stricter cutoffs.
