# Native workflow evidence and regeneration

This directory is a self-contained copy of the matched experiment's inputs and raw outcomes. The previous two LangGraph studies are separate. No live receiver is needed. No publication, prompts, model keys or model inference occur in the runner.

From this directory, use Python 3.9+ for the offline audit. `python3 -B audit.py --suite records` checks the fixed 117 outcomes. `python3 -B summarize.py --tables` emits the two viewer tables as one JSON object. The dataset's `build.py` runs this path for you. `python3 -B summarize.py --write derived` optionally creates the display data, CSV tables, example fixtures and summary in a new folder. The raw cases are in `records/ENGINE-POLICY.jsonl`. The informational default probes are separate from the matrix. The [schedule figure](matrix.svg) is rebuilt by running `python3 -B matrix.py --write`. The [follow-up plan](DEFAULTS.md) covers the default durability probe, which is replayable with `python -B defaults.py --out native.jsonl` in the pinned environment.

## Repeat the process-level study

Use an expendable copy of this directory, POSIX, CPython 3.12.12, SQLite 3.50.4, Node 26.13.0 and npm 11.20.0. Installing the pinned open packages requires a public registry or an already populated local cache. The commands below use only local resources after installation. Run in a fresh output directory. The comparison never replaces the recorded study.

```sh
python3.12 -m venv env
env/bin/python -m pip install -r requirements.txt
npm ci --ignore-scripts --no-audit --no-fund
env/bin/python -B run.py --out fresh
env/bin/python -B audit.py --suite fresh
env/bin/python -B summarize.py --records fresh --write fresh-report
cmp results.json fresh-report/results.json
```

For the minimal executor alone, no dependencies are needed. Run `python3 -B run.py --engine minimal --policy version --schedule before_new --out example` and `python3 -B audit.py --group example/minimal-version.jsonl`. The latter checks conformance, including a deliberately unsafe outcome. `python3 -B ledger.py example/minimal-version.jsonl` checks that single row for safety and should return 1.

The [locked protocol](PROTOCOL.md) defines the application policies, lease handling and finite objective scores. The runners intentionally kill only their own blocked child processes with SIGKILL. Use a local writable temporary directory. The [schedules](schedules.json) specify an external wall-clock ordering. Individual runtime and receipt disclosures are in the parent dataset card. The [normalized results](results.json) summarize the recorded ledgers. The 18 killed prefixes are shared by dependent continuations.

## Rights

Original code and synthetic data use the dataset's [MIT license](../../LICENSE). Upstream software retains its own terms. The archive includes package names, public registry links, integrity hashes and exact versions, with no third-party dependencies or binaries bundled. See [LangGraph](https://github.com/langchain-ai/langgraph), [Mastra license and separate enterprise terms](https://github.com/mastra-ai/mastra/blob/main/LICENSE.md), [libSQL](https://github.com/tursodatabase/libsql) and [Zod](https://github.com/colinhacks/zod). The script uses the standard local workflow and storage APIs. It requires no enterprise feature.

