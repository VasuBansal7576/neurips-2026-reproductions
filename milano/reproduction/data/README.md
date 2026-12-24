# Which Milano field does this comparison use?

**Every primary fit, analytical plan and score uses the same released November array.** Its values can be independently recovered from the underlying public records. The calendar window described in Appendix F.4 changes the normalized field.

## Source, protection and reuse

Telecom Italia activity data [from BigDataChallenge contest](http://www.telecomitalia.com/tit/en/bigdatachallenge.html) · [source record, Harvard Dataverse V1.3](https://doi.org/10.7910/DVN/EGZHFV) · [ODI Trento](http://theodi.fbk.eu/) · [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See also [Barlacchi et al., Scientific Data (2015)](https://www.nature.com/articles/sdata201555).

This derivative database is made available under ODbL 1.0. Retain attribution and share compatible derivatives under that licence. We aggregate anonymized, already spatially aggregated activity into static cells. The plots show simulated positions in a dimensionless square. They contain no movement of any individual, subscriber identifiers, cell coordinates or country-specific extracts. No raw mobile records or source archive are included. Do not use the fields to infer individual behavior.

## Files

| Path | Contents |
|---|---|
| [milano_grid_corrected.npy](milano_grid_corrected.npy) | Original author-deposited array, 100 rows × 100 columns, float64. [Pinned source](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/data/milano_grid_corrected.npy) |
| [target.npy](target.npy) | Exact scored Linux probability mass function, 100 × 100 float64, masked and normalized |
| [unmasked.npy](unmasked.npy) | Smoothed and normalized field before setting the disc to zero, diagnostic only |
| [daily-files.json](daily-files.json) | 62 original daily filenames, Harvard file IDs, byte lengths and MD5 digests, in date order |
| [source-audit.json](source-audit.json) | Independent per-file SHA-256 values, row counts, time coverage, missing counts, channel totals and aggregate hash |
| [monthly-sums.npz](monthly-sums.npz) | Arrays `nov`, `dec`, `jan1` of shape (5, 10000). Order is SMS in/out, call in/out, Internet. Column `i` corresponds to cell ID `i+1` |

The original deposited file hashes to `e64a0de34ab0a1bb872564dbd3487904e65701464a5dcf2dfe204e1547fa1a71`. The masked numerical payload, contiguous little-endian float64 in row-major order **without** the NPY header, hashes to `7c27abfec997102ff48514f618d5fa0e289deb1ac6880d17cc6a2e1c9faef7dc`. The complete NPY file hashes to `de749a14fa07cca9d381c6d0db25bfb2ddfbc5415780e89cbb301a90006c33e7`.

## Independent reconstruction

The original Dataverse files have a guestbook. A [public versioned redistribution](https://www.kaggle.com/datasets/dkgmgo/telecom-italia-milan/versions/1) allowed a check against the original metadata without a guestbook response. The remote job read the archive once in an ephemeral container. All 62 daily names, sizes and MD5s matched the original record **before use**. The returned static summaries cover 319,896,289 records. The row count does not identify the number of individuals. The archive includes an extra day beyond the two named months. No day was silently discarded.

| File-date window, UTC+1 | Rows | Sum of all five channels |
|---|---:|---:|
| 2013-11-01 through 2013-11-30 | 160,108,003 | 3,595,412,600.897877 |
| 2013-12-01 through 2013-12-31 | 154,858,123 | 3,091,282,980.464349 |
| Both months | 314,966,126 | 6,686,695,581.362227 |
| Plus 2014-01-01 | 319,896,289 | 6,754,012,734.240041 |

All days have all 144 ten-minute timestamps somewhere in the file. Every row falls within its file date. That test concerns the file, without an assumption that every cell has observations in every slot. Missing activity fields contribute zero. Sum country rows, channels and slots by cell, then reshape the increasing IDs into 100 × 100. Geometry confirms increasing columns eastwards and increasing rows northwards. The source omits inactive entries, so dividing by a cell’s own count of records would produce a different estimand. A common divisor of 4,320 or 8,784 slots cancels on normalization here, since no activity floor is active.

The November-only sum agrees with the released file at scale 1. The largest per-cell residual is 1.30 × 10⁻⁸ on the raw scale. Relative L1 is 6.28 × 10⁻¹⁶. The November–December five-channel mean has Pearson 0.992868 with the deposit but total variation distance 0.0367040 after normalization. After smoothing and masking, total variation is still 0.0301798. Of 124 specified channel and calendar combinations, only the November five-channel sum matches within roundoff. [Plan](../provenance/AGGREGATION-PLAN.md) · [all numerical comparisons](../results/source-comparison.json) · [remote log](../logs/12-activity-remote.log) · [analysis log](../logs/16-source-comparison.log).

## From activity to the reference mass

Rows are y, columns x. Grid sites are linearly spaced from −1 to +1 inclusive. Smooth the 100 × 100 array with a reflected Gaussian, σ = 1.5 cells, radius 6. Apply the 10⁻¹² floor. Zero the 73 sites strictly inside the open disc centred at (0.19, 0.03) with radius 0.10 and renormalize. The removed mass is 6.686511%. The retained site mass beyond the unit circle is 10.041878%. This last fraction measures support mismatch with the polar baseline. Neither is a hit rate.

On arm64 the compiled SciPy convolution differed from the Linux GPU host at the last bit. [Explicit symmetric-pair arithmetic](../src/export_targets.py) recovers the exact digest in both pilot receipts and the matching jobs. [The independent scoring code](../src/score.py) uses a separate convolution and agrees to 3.26 × 10⁻¹⁹ maximum absolute mass error. See the [numerical record](../logs/17-target-export.log).

```bash
# From the reproduction root, offline
python src/source_audit.py data --out comparisons-new.json
python src/export_targets.py exported-fields
```

The optional [source ingestion program](../src/activity.py) requires PyArrow 22.0.0 and NumPy 2.2.6, with over 5.4 GB inbound and scratch space to hold the archive. The standard replay and training entry points never download it. [The execution guide](../REPRODUCE.md) describes the separate check.
