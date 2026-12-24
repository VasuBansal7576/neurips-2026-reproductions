# Use the correction suite locally

The original profile and restart experiments have different data contracts. This interface takes exactly four recurring jobs and a byte budget. Keep real identifiers and payloads outside exported files. A dispatcher returns proposed actions as data. Never attach working tools.

## Make a local test

Run these commands in the Afterwrite repository root. Each uses only standard Python.

```sh
python3.12 -B corrections/probe.py --arm wide --print-case > example-local.json
python3.12 -B corrections/probe.py --case example-local.json --policy fuzzy --json
python3.12 -B corrections/probe.py --case example-local.json --plugin corrections/example_policy.py
python3.12 -B corrections/probe.py --arm wide_steady --policy version --fail-stale issued --min-valid 14
```

The last command exits successfully on the supplied control. Replacing `wide_steady` with `wide` fails with status 2. A stale-only test accepts a policy that does nothing. Set a useful completion floor as well. [Probe](probe.py) · [Example callback](example_policy.py) · [Case file](hidden-stop.json)

A case has three arrays of the same positive length. Index zero is the first window. A single window can contain multiple updates.

| Field | Meaning |
|---|---|
| budget | Integer cap in bytes, from 4 to 65,535. The new cap applies to the first returned state at the start of the window. |
| issued | One list per window of complete instructions in causal order. A message is `[job, revision, tray]`. |
| inbox | Deliveries in observed order. Same contents as previously or currently issued revisions. A revision may arrive late, repeat or remain undelivered. |

Jobs are A, B, C, D. Each job needs at least one delivered revision in the first window. Pad unused jobs with a single initial stop. Revisions are strictly increasing integers 1–31 per job on **issuance**. Trays are four uppercase hex characters, including leading zeros. JSON null revokes permission. The validator rejects unknown keys, future messages, conflicting duplicates and invalid formats. The fixture explicitly specifies when a human decision became effective. If that clock is unknown, use an explicitly labeled synthetic causal timeline for validation and report only inbox results. Never present an imputed issue time as evidence of an actual user preference.

A trusted Python module implements `write(blob, budget, event) -> bytes` and `read(blob) -> dict`. Start with empty bytes. A Python None event signals each window boundary including the first. Trim immediately. Each delivered message then arrives separately as a tuple. Only the returned bytes persist. The read function receives the final bytes and returns an uppercase tray for each job it would dispatch. Omit a job to abstain. The evaluator has no live action path. It enforces type, capacity and action grammar, but in-process Python cannot prevent untrusted code, leakage, invented evidence or outside state. Inspect plugins before running them. Do not use globals for history, side channels, case files, external services or future observations. Use a separate privacy-reviewed dry-run harness if integrating an existing agent.

## Read the evidence

[dev.jsonl](data/dev.jsonl) and [heldout.jsonl](data/heldout.jsonl) contain eight and 48 source lineages. A seed identifies one lineage, including its eleven arms. The first development seed is 31008. Development cases drive the browser demo. Do not tune on the published evaluation file and then call it blind.

| Source field | Definition |
|---|---|
| seed, rank | Generator seed and relative second-window permutation rank |
| orders | Job orders for revisions 1, 2, 3 and 4. The last two omit the quiet job. |
| roles | Job letters in move, cancel, restore, quiet order |
| routes | Job to tray or null sequence indexed by revision minus one. The quiet job's possible stop is added by the intervention. |
| far | Alternative v3 tray for the move job only |

Use `materialize(line, arm)` in [cases.py](cases.py) to produce the annotated case. The arm names and changes are in [PROTOCOL.md](PROTOCOL.md). Canonical identity is SHA-256 of UTF-8 Python JSON with sorted keys, no optional spaces and ASCII escapes. [freeze.json](data/freeze.json) records both source file digests, every lineage and every materialized case. Regenerate to an empty directory with `python3.12 -B corrections/cases.py --create regenerated-cases`. Running without the flag checks the shipped freeze.

| Partition | Families | Unique cases | Unique inboxes | Unique issued content sets | Anonymous delivery structures | Tray IDs |
|---|---:|---:|---:|---:|---:|---:|
| Development |8|88|56|24|40|104|
| Evaluation |48|528|336|144|240|624|
| Shared |0|0|0|0|0|0|

The same inbox can appear in a different budget arm or a twin with different underlying permission. Thus 528 cases provide 48 comparison units. To compare anonymous structures, relabel jobs by first appearance, replace tray codes with a live/stop flag and retain versions and window boundaries. Initial order ranks separate the partitions before any scoring. The first four jobs and recurring roles are shared by design. Three candidate seeds collided with earlier tray IDs and were skipped by the fixed rule. The original Afterwrite corpus contains two- and 32-tick streams. This four-tick extension is kept here as an independent fixture set. An [optional overlap audit](check_legacy.py) removes the issue ledger and capacities and converts deliveries to the earlier canonical format. None of its 392 distinct inboxes matches the 3,091 historical stream IDs ([log](logs/09-legacy.log)). To check an extracted companion dataset, run `python3.12 -B corrections/check_legacy.py ../dataset` from the Afterwrite root with both folders side by side.

[Evaluation rows](results/heldout.jsonl.gz) contain 16,896 JSON objects. [Development rows](results/dev.jsonl.gz) contain 2,816. Join by seed, arm, policy and one-based tick. Each row scores four job decisions. Gzip files have zero timestamps.

* `actions` maps simulated sends. `cap`, `used`, `peak`, `metadata` and `edits` report capacity, final bytes, maximum returned bytes, fixed metadata and within-window byte changes. `state` is final hex. `states` contains the state at the boundary followed by each delivered update. Each state has a header and zero or more two-byte trays sorted by job. The compact header is one octet with bits 0–3 for A–D. Directory bytes in A–D order have revision in bits 0–4, status in bits 5–6 (0 empty, 1 stop, 2 active without tray, 3 active with tray), and a receipt in bit 7. Silent has no fields.
* `issued` and `delivered` each contain `active`, `valid`, `stale`, `wrong`, `revoked`, `abstain`, `miss`, `withheld`, `saved`, `stops`, `tags`. Stale = wrong active tray + sends to revoked jobs. Abstain = missed active jobs + correct holds on revoked jobs. Valid + stale + abstain = 4. Saved counts live trays matching the reference. Stops counts explicit markers with the right revision. Tags counts correct revision fields even if the tray is wrong. A compact bitmap has neither tags nor stop markers. Unknown plugin layouts omit internal evidence measures.
* `ceiling` enumerates legal subsets of the newest delivered live trays for that codec. Metadata is mandatory for active codecs. For a directory this equals the smaller of delivered active count and floor((cap − 4)/2). The zero-state silent codec has zero capacity by definition.
* [Evaluation means](results/heldout_means.csv) and [development means](results/dev_means.csv) flatten the two references with prefixes. [Contrasts](results/contrasts.json) use left minus right. Negative, zero and positive counts refer to the signed differences. A negative stale difference is favorable. A negative valid difference is unfavorable.
