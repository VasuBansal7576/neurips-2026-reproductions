# What happens when the feature stream changes?

**The seen bACC reversal persists with identical inputs and decision times.** When all three detectors used the same four-action means, Hide-and-Seek (HnS) scored 77.79% and SAFE-MLP scored 86.99% on seen tasks. The paired difference was −9.20 ± 0.81 percentage points, compared with the paper's +2.9 points. SAFE-MLP led in all nine partition-by-α cells in both the primary and shared-input comparisons. The nine cells reuse data and are not independent replications.

**The unseen TWA advantage has a different explanation.** In all three input configurations HnS stayed silent on more successes than SAFE-MLP while detecting fewer failures. In every case the gain from avoiding false alarms exceeded the loss of timing credit on failures. A positive TWA difference alone would give a misleading picture of early detection.

## Matched accounting

All entries give HnS minus SAFE-MLP in percentage points. ΔTPR measures the difference in the fraction of failures detected. ΔTNR measures the difference in the fraction of successful runs with no alarm. ΔCredit is the difference in mean timing credit over **all failures**, with misses contributing zero. The two quantities entering each average are shown at full weight. Independently rounded displays can differ in the last decimal.

| Tasks | Input condition | ΔTPR | ΔTNR | ΔCredit | ΔbACC ± SD | ΔTWA ± SD |
|---|---|---:|---:|---:|---:|---:|
| Seen | Primary | −2.58 | −14.79 | +6.83 | −8.69 ± 1.59 | −3.98 ± 3.61 |
| Seen | Shared input | −0.53 | −17.87 | +12.59 | −9.20 ± 0.81 | −2.64 ± 3.63 |
| Seen | Last-labelled | +18.74 | −17.37 | +13.65 | +0.69 ± 19.39 | −1.86 ± 7.44 |
| Unseen | Primary | −29.87 | +23.67 | −21.93 | −3.10 ± 14.86 | +0.87 ± 9.59 |
| Unseen | Shared input | −24.70 | +19.23 | −11.69 | −2.74 ± 12.87 | +3.77 ± 2.41 |
| Unseen | Last-labelled | −28.13 | +20.30 | −13.21 | −3.91 ± 11.51 | +3.55 ± 4.43 |

- ΔbACC = (ΔTPR + ΔTNR) / 2.
- ΔTWA = (ΔCredit + ΔTNR) / 2.
- The SD is computed on the three paired partition differences after averaging the operating points.

For example, shared-input unseen TWA gained **9.61 points** from correct silence. Failure timing credit cost **5.85 points**. Among failures both detectors caught, earlier HnS alarms contributed +0.32 points. The remaining −6.17 points came from failures detected by just one method. On seen tasks the components reversed. HnS gained +6.30 points from failure timing but lost 8.94 from correct silence. These are accounting identities. They do not distinguish whether representation, context, cumulative scoring, optimization or another mechanism caused the differences.

## Which quantities are held fixed?

- **Primary.** HnS uses four-action valid means of the raw `hns` channel. SAFE uses the mean-labelled `safe` channel at action frequency.
- **Shared input.** Both SAFE baselines are retrained using the exact input representation and update times of HnS. The detector architectures, training objectives, sampling and schedules are still method-specific. Input and update frequency change together relative to the primary SAFE models.
- **Last-labelled.** Both SAFEs are retrained on the alternate raw-action array, preserving episode order and the original decision times. The channel label and matching source fingerprints do not authenticate the original paper's extractor. The supplied NPY SHA-256 is `875848ec8eecd6a19f4ddd5fe2f8ebc8b16bd4897304677938a7fcef043dbc13`.
- **Objective only.** In the separate uniform control, all 900 paired HnS training epochs use the same trajectory draws, initial states and clocks. Changing the loss package alone gives a positive HnS mean on all six metrics by role. The bACC gains change sign across partitions in both roles.

The HnS reference is reused throughout. Each SAFE refit shares its baseline's initialization and sequence of sampled trajectories with the primary fit. No test outcome selects a feature channel.

## Where the comparison is unstable

The last-labelled mean seen bACC difference of +0.69 points masks partition differences of −9.56, −11.44 and +23.05. In the third partition SAFE-MLP detected 22.76% of failures and was silent on 92.19% of successes. The primary stream in that same partition yielded 87.80% and 87.50%. One run strongly affects the average. The last-labelled comparison therefore qualifies the broad conclusion from the primary and shared-input reversals.

**Shared-input SAFE-LSTM has a separate numerical limitation.** In one partition, 354 of 376 first alarms exactly equaled their threshold. Read the [post-hoc diagnostic](ZERO-SPREAD.md) before interpreting the shared-input LSTM gaps. Neither the MLP rows above nor the [primary comparison](PRIMARY-AUDIT.md) uses those LSTM alarms.

The [absolute metric panels](panels.csv) and the paired alarm dataset reproduce the quantities in this table. In the dataset directory, `python -B -S verify.py --effects` recovers the contribution values. Double `bACC_detection` and `specificity_half` for the differences in TPR and TNR. Double the sum of `TWA_left_only`, `TWA_right_only` and `TWA_common` for the difference in mean failure credit.
