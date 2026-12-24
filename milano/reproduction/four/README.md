# Can one planner input explain both published maps?

[Explore the two maps](index.html) · [See every score](comparison.csv) · [Check the power column](power/README.md) · [Back to the main result](../README.md)

There is a useful way to test the unexpected single-disc result. The paper shows the same method on a much more restrictive map. If our reconstruction had simply implemented the wrong planner, we would have less reason to expect it to work there.

**On the four-disc map, giving the planner the exclusion map reproduces both reported statistics closely. On the single-disc map, the closest match comes from withholding it during planning.** In both cases the evaluation still excludes the forbidden sites from its target. This is evidence of sensitivity to the input given to time-warp. The run commands and original arrays behind the table remain unknown.

The event assigns a single-disc comparison between a learned planner and time-warp. This secondary check evaluates the time-warp route generator on a second layout. It leaves the [registered comparison](../PROTOCOL.md) and its inconclusive numerical verdict intact. The four-disc learned planner was outside this test.

## The contrast

The [conference description, pp. 32–33](https://openreview.net/pdf?id=xKCytZZNNd#page=32) and [public author response, Q2](https://openreview.net/forum?id=xKCytZZNNd&noteId=KV0hHBMD8M) specify the same zeroed and renormalized target for every planner. The [released baseline launcher](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/scripts/run_baselines_nfz_masked.sh) supplies it. In the control we change only the information given to the planner. Same field, same labels 21/42/63, same generator, same 25,600 positions per draw, same masked scoring target. The unmasked planner therefore generates the very same path for either geometry at each seed. Its exclusion score changes with the circles.

| Discs | Input at planning | Coverage ρ | Positions inside (%) | Match |
|---|---|---:|---:|---|
| One | [Published](https://openreview.net/pdf?id=xKCytZZNNd#page=8) | .690 ± .039 | 9.110 ± 1.350 | Reference |
| One | With exclusions | .795546 ± .015228 | .700521 ± .170250 | Outside |
| One | Without exclusions | .689418 ± .038968 | 9.104167 ± 1.347203 | Close |
| Four | Published | .862 ± .010 | 1.030 ± .137 | Reference |
| Four | With exclusions | .862454 ± .009544 | 1.026042 ± .137158 | Close |
| Four | Without exclusions | .7674 ± .0250 | 18.385 ± .370 | Outside |

Means and population SD use three draws. The [secondary question](QUESTION.md) and [input digests](question.lock) were saved locally at 09:07:26 UTC on 12 December 2026. The single-disc evidence, published four-disc values and absence of a common historical command were known. We predicted that the four-disc version would favor a planner that receives the masked field before generating any new four-disc paths. The prediction used the difference in reported power as a clue. These are local chronology records, without external preregistration.

For a close match the mean and SD of each metric must be within .001 for correlation and .010 percentage points for sampled violations. This is a fixed descriptive diagnostic. It uses the precision of the [conference table](claims.json), which displays more digits than [v1](https://arxiv.org/pdf/2605.13063v1#page=7). The [original decision](../README.md) uses its own combined-spread rule. Neither close row reproduces every printed digit.

* **Different dates.** The release field matches the independently aggregated November 2013 grid. Replacing it with November plus December as in Appendix F.4 gives no joint close match on either map. This change affects both the planner and scorer. See the [source check](../data/README.md) and [all 48 evaluations](observations.json).
* **Different scoring.** Applying an unmasked scoring target changes coverage and leaves the physical path and its exclusion measurements identical. All four combinations are included for each layout and month choice. [Table 12](https://openreview.net/pdf?id=xKCytZZNNd#page=44) adds depth, entries, time inside and length inside. The close rows give 49.3 and 59.3 entries, respectively. All these measures are dependent.
* **Coordinates.** The maximum absolute coordinate difference between our implementation and the released generator was below 1e−14 across all [18 unique routes](coordinate-check.json). That checks implementation agreement under the chosen inputs. It cannot establish the source of any historical plot.

## Does the shape agree as well?

The pixel test uses seed 21, the published example. A pixel counts when a generated point lies within three pixels. The reverse test counts generated points near a published pixel. We discard regions near the circles, labels and axes. The [earlier Figure 10 study](../provenance/FIGURE-CHECK.md) preceded this extension. The new test keeps its thresholds and takes every third sample. Figure 11 on [v1 p. 46](https://arxiv.org/pdf/2605.13063v1#page=46) and [conference p. 50](https://openreview.net/pdf?id=xKCytZZNNd#page=50) has identical decoded pixel bytes, so it contributes one image.

| Plot | Planner sees zones | Planner ignores zones | Reverse for closest input |
|---|---:|---:|---:|
| Figure 10, one | 29.65% | 98.39% | 99.46% |
| Figure 11, four | 99.61% | 43.81% | 100.00% |

Of 13,140 tested foreground pixels in Figure 11, 13,089 are near the four-disc reconstruction. With the alternate calendar the score is 55.76% for the same seed and masked input. The best other seed for the released calendar gives 40.58%. [All 54 image checks](shapes.csv) include thresholds 20, 32 and 44 and both directions. Figure 10 was measured only for the deposited month. The image and the headline numbers depend on the same path. Pixel counts are descriptive, with no inference from independent trials.

## Why the last decimal matters

We checked the printed means after the map comparison. The [evaluator](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/evaluation/eval_nofly.py#L80-L81) uses the same count for the fraction inside and time inside. For three 25,600-point draws at 0.1 seconds per position and a total of H hits, the mean percentage equals H / 768 and mean seconds equal H / 30. Even accepting ties on both sides, no integer H gives 9.110% rounded to three decimals. For four discs, 1.030% implies 791 hits and 26.3 seconds implies 788 to 790. Treating both values as formatted to three significant figures permits a joint solution in both layouts. Extra trailing zeroes, intermediate rounding or a different historical clock could matter. [Exact intervals and coarser checks](printing.json) show why we avoid using an exact last digit as a historical identifier.

## Reproduce the checks

Run from the root of the reproduction with its existing NumPy installation. The complete check takes the stored route coordinates as input, rebuilds six target arrays from the deposited activity files, recomputes all scores with a second evaluator and verifies the viewer and power audit.

~~~sh
python -B four/verify_maps.py
python -B four/challenge.py
python -B -S four/small_check.py
python -B -S four/print_check.py
python -B -S four/power/bound.py
~~~

For a fresh generator comparison use the SciPy environment in [the main instructions](../REPRODUCE.md). To rerun the reference checks use your own local [pinned source checkout](https://github.com/EhsanAghazadeh/uav_ot_cfm/tree/c3f104b2c6dd0ce262f0a01da4b6b843f0716124) and both PDFs. The image step used PyMuPDF 1.26.7. Source hashes are checked before importing the relevant files. These commands read the released observations. The challenge script checks both power functions, unequal segment timing, circle geometry and rejection of 16 deliberate changes. The two image commands measure the published rasters locally.

~~~sh
python -B four/paths.py
python -B four/check_author.py /path/to/uav_ot_cfm
python -B four/power/crosscheck.py /path/to/uav_ot_cfm
python -B four/figure.py /path/to/v1.pdf /path/to/conference.pdf
python -B src/panel.py /path/to/v1.pdf --out fresh-figure10.json
~~~

[Archive](routes.npz) arrays are float64. Six 100 × 100 normalized fields use keys made of calendar (nov or both) and input (plain, one, four) joined by an underscore. Each 25,600 × 2 array adds a seed suffix and stores normalized x,y positions in temporal order. The display alone quantizes coordinates to 16 bits. Each plotted point has an independently stored membership bit from the full-precision position. All reported quantities use the full-precision path. The package contains no article images or raw phone records.

These supplemental routes and scores remain separate from the 73-record Open Artifact dataset. The [MIT software terms](../LICENSE) and [Telecom Italia activity attribution and ODbL 1.0 terms](../data/README.md) apply as in the main study. The derivative activity arrays are available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
