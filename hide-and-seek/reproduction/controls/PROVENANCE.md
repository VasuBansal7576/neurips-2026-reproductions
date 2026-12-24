# What the numbers refer to

**Identity limit.** Our input is a public, independently collected cache labelled OpenVLA on LIBERO-10. Link to the [pinned source tree](https://huggingface.co/datasets/youhan-lee/vla-fd-libero-openvla/tree/5820a42d59d105b237b85937310f0ff0ad3dd882) and the [single-action feature file](https://huggingface.co/datasets/youhan-lee/vla-fd-libero-openvla/blob/5820a42d59d105b237b85937310f0ff0ad3dd882/dtw-features-1step/s7.npz). Our s7 has 258/500 successes (51.6%). The [paper](https://arxiv.org/abs/2605.30834v2) reports 51.0%. The exact historical IDs, generation seed, OpenVLA weight revision, feature extraction operations, detector implementation and original calibration bands remain unverified. None of the three detectors uses a third party's saved anomaly scores or fitted weights. The 500 inputs were produced upstream. We fit new detectors and create the matched measurement tables.

## Input reconstruction

* The base SHA-256 is `2af7c762de10adcaed8684836e521f3ab4801a68e8afc77494c88e0545b0b6c1`. All 500 identifiers, 501 prefix offsets and flags agree with the s7 index. Both action-level streams contain 199,409 vectors with 4,096 binary16 components each. No object arrays are loaded.
* The primary SAFE input agrees byte-for-byte with slot 2 of the three-vector SAFE stack in two per-episode examples on task 0, at first, middle and final action (six full-vector comparisons). The mean-labelled directory also matches that slot. The last-labelled directory matches slot 1 on those six checks. The HnS-labelled stream agrees with its supplied per-episode stream on the same six positions. Slots are zero-based. This maps storage locations and does not reconstruct token selection, layer pooling or action semantics. The [original SAFE paper](https://arxiv.org/abs/2506.09937v2), Table 9, makes the last-labelled comparison important. See the executed training protocol for the chosen proxy and other deviations.
* The worker verifies public input bytes against [three source digests](compute/inputs.json), checks every stored array's layout, reads the small numeric indexes, compares episode keys, flags and lengths and checks the pooled numeric channel. The recorded fourth-action audit compares complete vectors, including partial tails, to the reduction of the raw action stream. Agreement to limited precision would not certify an unpublished extractor.
* The ten timing panels use exact single-action lengths, cross-checked against the pooled indexes, the archive's final environment step and each success flag. For s7 the raw prefix offsets are an additional independent check. We did not reconstruct action lengths by multiplying pooled counts by four. The timing proof used 454,488 payload bytes across 20 small index reads with supporting requests. A clean second retrieval matched all 20 index files byte for byte.
* Clock controls were inspired by the initial s7 durations and were specified before examining the remaining nine metadata panels. The prefix ranking test was fixed after metadata inspection and before trained predictions returned. Timing comparisons and rankings do not change the Table 1 evaluation. The overlap checks came later, before the detector results, and are exploratory. All local design hashes are commitments to files in this release, not external preregistrations or secure timestamps.

## The last partial window

The jobs use the mean over available actions in an incomplete final block of four. Of the 49,953 upstream pooled windows, 49,761 were complete and all matched the worker's valid-only reduction exactly. Among the other 192, only 77 matched, with a maximum absolute deviation of 0.8125. The [plan](TAIL-PLAN.md) came after that input check and before inspecting the trained results. A separate [bounded range audit](tails.py) read the final four actions and last archived vector of every incomplete episode. It compared six candidate rules by bytes.

| Remaining actions | Endings | Match using only valid actions | Match after repeating the final action to fill four |
|---|---:|---:|---:|
| 1 | 77 | 77 | 77 |
| 2 | 57 | 0 | 57 |
| 3 | 58 | 0 | 58 |

Only the repeat-last rule matched all 192. Here the term 'valid-tail' in the earlier [overlap plan](OVERLAP.md) describes the partial window position. The source bytes reflect repeat padding in that last position. This agreement cannot identify the historical authors' pooling code. Half-precision input, float32 mean, then cast back to half precision. [Every tested rule](results/ending_checks.json).

All incomplete endings here are successes. To test whether this edge case could decide the measured result at scoring time, we first discarded alarms at incomplete windows alone. We then discarded those windows from both threshold estimation and scoring. The latter increases HnS balanced accuracy by 0.24 percentage points on familiar tasks and 0.84 on new tasks. Neither change erases the mean gap to SAFE-MLP on its primary input. Both checks reuse the original fits. Retraining on repeated final actions would be a different experiment. [All comparisons](results/ending_panels.csv) · [Means](results/ending_means.csv).

## Repeated observations

All ten sets use the same task and episode keys. No two whole length/outcome tables have identical signatures, but the sets overlap. In 45 pair comparisons, 94–106 successful attempts had the same ID and exact length within either of two groups of five panels. Between groups the counts were 0–4. Tasks 4 and 6 have identical flags and lengths across all 50 IDs within each respective group.

We fixed a label-blind episode choice per task and compared the full pooled feature sequence on the first two panels from each group. The SHA-256 matched in 4/10 comparisons for s7 versus s101 and 4/10 for s505 versus s606. No match occurred in the other 40 same-task comparisons or 720 different-task checks. Only 40 streams were sampled. Matching identifies identical stored bytes. Repeated simulation with a deterministic policy, shared recording or another upstream process could all explain that. The 5,000 records and the nine extra panels are useful sensitivity checks, not 5,000 independent trials. [Design](OVERLAP.md) · [Aggregate comparisons](results/overlap.json).

Within the one training cohort we streamed the entire, hash-checked s7 pooled archive. All 49,953 archived vectors, 500 episode prefixes at each of windows 1, 10 and 25, and 500 complete sequences had unique hashes. No cross-role match occurred. That specifically addresses exact copies on that stored channel. Near duplicates, shared initial conditions, correlations and training/test overlap across different partitions remain possible. [Design](IN-PANEL.md) · [Within-panel record](results/within.json).

## Reacquire privately

The source tree reviewed for this experiment did not state a dataset-specific redistribution license. Source code licenses in this release do not grant rights in the original arrays. Check the current upstream terms and your intended use before retrieving data. No feature archive, trajectory video, checkpoint, private provider record, per-episode score, individual label or episode duration is part of this controls export. The protocol split file contains identifiers fixed by design. The timing tables and counts are our computed summaries.

To reconstruct from a new private working copy with Python 3.12 and NumPy 2.2.6, start in `controls/`. Do not enable Python optimization. Only the following optional operations access the network.

```sh
python -B restore.py --download-index --probes
python -B overlap.py --download-sample
python -B within.py --stream
python -B tails.py --download
```

The first command reconstructs the index and rechecks the two examples. Omitting `--probes` performs the small timing fetch alone. The next command reads 36,599,792 bytes in successful range responses and keeps comparison digests in `local-sample/`. The third streams 409,241,600 bytes and retains no feature file. The fourth uses 7,907,300 bytes for the ending comparison and keeps digests and match summaries in `local-tail/`. If a source becomes unavailable the aggregate arithmetic remains auditable. Do not publish the generated `index/`, `local-sample/`, `local-tail/` or private trial directories. [Acquisition code](restore.py) · [Control inputs](source-proof.json) · [Full feature acquisition](compute/README.md).

The protocol hash notes originally named sibling working copies of `protocol/splits.csv` and `protocol/primary.json`. In the reproduction tree the same bytes are under `../protocol/`. The first line of each lock is an observed UTC timestamp. Verify the following hashes relative to the actual release locations.
