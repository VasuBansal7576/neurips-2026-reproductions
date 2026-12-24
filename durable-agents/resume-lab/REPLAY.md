# Replaying the study

## Offline evidence check

Run from this directory with a standard Python 3.12 installation. No packages or network are needed. Open [index.html](index.html) directly in a modern browser. All content and data are local. Nothing is submitted or sent.

```sh
python3 -BS grade.py
python3 -BS test_grade.py
python3 -BS follow_up.py
python3 -BS report.py --check
```

The first command hashes inputs and both compressed streams, checks that their decompressed bytes agree, checks every suspension, dispatch digest, exit, receiver inventory and completion, reconstructs every fixture and receiver request, then grades the actual effects. The second includes mutation checks and an always-silent control. The third checks the observed corners of the independent follow-up. The last regenerates the report in memory and checks the bytes.

## Native replay

Tested on macOS arm64 with Node 26.13.0 and npm 11.20.0. The manifest pins direct packages and package-lock.json pins transitives. Installation requires registry access and the compatible native SQLite prebuild unless already cached. The experiment itself is local. Run the following in a fresh extraction. The shell example installs packages with lifecycle scripts disabled, then explicitly selects the better-sqlite3 binary.

```sh
export GOMAXPROCS=1 UV_THREADPOOL_SIZE=1 TOKIO_WORKER_THREADS=1 RAYON_NUM_THREADS=1
npm ci --ignore-scripts --no-audit --no-fund
(cd node_modules/better-sqlite3 && ../.bin/prebuild-install)
npm run typecheck
npm test
npm run study -- local/replay-01
npm run verify -- local/replay-01
python3 -BS grade.py local/replay-01
```

Use a new folder name on every run. The driver refuses to overwrite an existing experiment. No cloud account, browser server or .env file is required. The worker gets a restricted environment, disabled tracing and client-side network guards. Node 24.12+ is declared but only the above version has been tested. Native module availability can differ by platform. Do not install in the original evidence folder.

## Reading the evidence

- Evidence files are gzip-compressed UTF-8 JSON, one per runtime. The keys of arms are timeline / agreement / memory / policy. Each call records the prior view, authority at planning, proposed instruction, authority at commit, receiver decisions and actual effects. Cases contain original instructions, views and the external edit journal. Event timestamps are logical dispatch opportunities. Keys are scoped by the complete arm ID to prevent sharing effects between controls.
- The canonical receiver SHA-256 is `1be235a9d4e9c0d2b39892294a0dbc7108ab79ac7fd6b9de31e3a38fdea1f9ef`. The portable streams omit Node process IDs, home paths, native run metadata and wall time. The separate receipt stores timing and engine database hashes. Native checkpoint bytes and wall times may change on a fresh run.
- Each type of suspension is one batch per framework. There are 18 jobs in each clean batch and 54 in each exit batch. Each job contains 48 isolated logical evaluations. The receiver reports 1,188 committed dispatch opportunities per strategy, including retries that occur on the second lost-receipt visit. Abandoned pre-commit lookups count toward read cost. Audit instrumentation reads are excluded. No-op checks are conditional receiver requests. Neither count measures token cost or latency.
- The [initial design lock](PLAN.lock), [first build](first-build.lock) and [follow-up lock](follow-up.lock) are local timing records. The original note hashed in the first build is the UTF-8 prefix of PROTOCOL-NOTES.md before the blank line starting the first execution report. Its digest can be recomputed with `notes.split(b'\\nThe first end')[0]`. The later observations were appended. No trusted external timestamp is implied.
- Run `python3 -BS ui_checks.py` to construct an instrumented pair of local pages under local/ui. In a modern browser the console reports 6,912 rendered cell checks and the two agreement toggles. This test operates on the measured records embedded in the viewer.

Authorship and distribution decisions remain with the project owner. No runtime code, binaries, weights, credentials or customer data are bundled. Dependency licenses remain with their respective authors.
