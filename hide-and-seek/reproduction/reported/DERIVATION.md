# Derivations and adversarial checks

[Main finding and assumptions](README.md) · [Question fixed after source discovery](QUESTION.md) · [Second question](TIMING-QUESTION.md)

## Why all failures reach the last action

Let n integer durations have mean μ. The population variance is the sum of squared differences over all unordered pairs divided by n². If the observations are nonconstant, at least n−1 pairs differ, each by at least one action. For 245 observations this gives a minimum possible nonzero population standard deviation of √244/245 ≈ 0.0638. Sample SD is larger. Neither can round to 0.0. The mean then identifies the constant as 520. This inference can fail for fractional times, a larger cohort, a spread across task means or a different rounding rule.

## A short proof for action 520

On a uniformly sampled successful episode let the length be X. Its empirical population standard deviation is at most 77.95 under either stated convention, and μ ≤ 285.35. For a threshold t > μ, set p = Pr(X ≥ t). Even if each side of the threshold has zero internal variance, the two group means require variance at least p(t−μ)²/(1−p). Equivalently, the one-sided variance inequality bounds the number at or above t by

~~~text
floor[255 × 77.95² / (77.95² + (t − 285.35)²)].
~~~

At 520 the expression inside the floor is 25.3437. At 517 it is 25.9372. At 516 it is 26.1394. The finite-sample calculation below confirms these integer upper bounds can be attained under both SD conventions. For a simple example at 520, a synthetic population of 255 successes with lengths 161 once, 259 repeated 35 times, 260 repeated 193 times, 358 once and 520 repeated 25 times matches the published mean and population SD to the printed precision. It is a mathematical witness. We make no claim that those durations occurred in the original benchmark.

Equation 11 weights true negative and true positive rates by class frequencies. For m test episodes it equals (m − errors)/m. Even if **all** 25 long successes fell in a single 150-episode split, its last-step accuracy would still be 125/150. Repeating across the paper’s thresholds leaves a fixed timer unchanged. Averaging across overlapping subsets preserves a lower bound that holds separately on each. Sampling with duplicate rows inside a split breaks the argument.

## Exact integer calculation at any threshold

For n durations in 1 to H = 520 let S be the sum and Q the sum of squares. We use closed intervals to cover both tie conventions for decimal rounding. For each admissible integer total S we bound Q by the printed SD interval via nQ − S² = n(n−d) SD², where d = 0 or 1.

For at least k durations at or above t, order the high group first. Its lower bounds are t and all remaining lower bounds are 1. To minimize Q, balance lengths as evenly as possible subject to the floors. If equalizing across all entries violates the k constraint, set those k entries to t and balance the remainder. To maximize Q, start from the floors and fill the first entry to H, then the next, until the total is used. A unit from a larger value to a smaller value decreases the square sum whenever they differ by at least two. Reversing this argument maximizes the square sum.

Testing overlap of the two Q intervals is necessary. It need not be sufficient on an integer lattice. [The generator](lengths.py) obtains an upper bound by binary search and then requires an **actual integer witness** at that count. It transfers units between entries until the lower SD bound is met. If no certificate can be found, the code fails. Lower counts follow by reflecting X to 521−X. Every [stored example](synthetic.json) certifies a single threshold and convention. Different cutoffs need not share an extremizer.

[The independent reader](proof.py) verifies each witness directly. To exclude one more long trajectory it first tries the one-sided variance inequality. If needed it uses (x−q)(x−q−1) ≥ 0 for every integer x, with a larger floor on x ≥ t. An upper bound follows from the secant line for x² on each group’s interval. For the remaining integer cases, the j largest observations sum to at most min(520j, S − (n−j) − max(k−j,0)(t−1)). Differences between successive prefix bounds form a decreasing sequence that majorizes each feasible vector. Its sum of squares is an upper bound. Agreement of the impossibility proofs with all synthetic witnesses proves the tail counts for the declared constraints.

The proof covers 520 cutoffs × two SD conventions × two policies × two extrema. The second policy is a separate check of generality. In the authors’ π₀ rows, the same reasoning permits up to 20 successes still active at action 520. Its 150-row floor of 130/150 does not clear the paper's 92.1% unseen mean.

## When the assumptions fail

* Without an episode-level SD interpretation, the rounded failure mean permits a total of 12 missing actions. At t = 520 that allows 12 missed failures. The success mean alone permits 139 false alarms. For example 139 successes can last 520 actions and the rest can split a total of 470 actions as evenly as possible. This matches the displayed mean but violates the reported episode-SD interpretation. The moment-free fallbacks in the CSV use only the means and the integer cap.
* A monitor may not see the final action. A trigger based on a final padded window of length four can affect any success with 517 or more actions. That upper count is still 25, but this depends on the exact trigger. At 516 the upper count becomes 26. A counter that includes reset frames, a different truncation convention, an evaluation that discards late alarms or a new cohort requires a new calculation.
* The time-weighted ceiling assumes action t receives failure credit 1−t/T on a hit and 0 on a miss. With T ≤ 520 the ceiling is 1−t/1040, including the best possible specificity term. With zero-origin scoring the ceiling at the final observed action for length 520 would increase by 1/1040. Hitting a timeout is not a guarantee of actionable warning.
* These bounds use unstratified duration summaries and subset sizes. The observed error rates of other detectors and unknown task-specific counts could further constrain the feasible subsets. We claim sharp **cohort tail counts** under the moment assumptions. We do not claim to reconstruct the data or jointly optimize over the rest of the paper.

## Time from the scores alone

Consider the paper's mixture of evaluation cells. Within each cell draw an actual failure uniformly. Let I be its detection indicator and U the normalized time of its first detected alarm, using the score's own clock. Use zero for IU on misses. Let R = E[I], D = E[IU] and J = E[I(1−U)]. Let S be the corresponding average true-negative rate over successes. Then

~~~text
2B = R + S                2A = J + S
D = 2(B−A)                2B−1 ≤ R ≤ 1
J/R = 1 − D/R             when R > 0
~~~

Here B is balanced accuracy and A is time-weighted accuracy. The time identity needs matched cell weights. For example, combining B on one test with A on another can yield a fictitious delay. We do not use weighted accuracy in this argument. Conditioning on detection weights cells in proportion to their recall. The J/R ratio is generally different from the average of the cells’ individual conditional means.

Allow ±0.0005 on each printed mean, denoting the resulting endpoints by B₋, B₊, A₋, A₊. All six comparisons have B > A > 1/2 throughout their intervals. Average lead on detected failures is at least (2A₋−1)/(2B₊−1) and at most 1−2(B₋−A₊). For Hide-and-Seek on unseen tasks these bounds are 325/669 and 0.660.

For a target remaining fraction 0 < h < 1, let q be the probability a failed run is detected with at least h left. Such a hit can earn at most one unit of credit. Other hits earn at most h. Hence J ≤ q + h(R−q). Substituting the score identities and allowing for rounding gives

~~~text
q ≥ max(0, [2A₋−1 − h(2B₊−1)] / (1−h)).
~~~

At h = 0.20, q ≥ (0.325 − 0.20 × 0.669)/0.80 = 0.239. At h = 0, every hit counts, including a zero-lead one. The bound is then 2B₋−1. At h = 1 the lower bound is zero. Zero means the constraints alone yield no positive guarantee. The derivation relaxes discrete clocks, ignores across-seed SD and uses no assumptions about task overlap. It describes scoreable remaining duration. It does not identify when the underlying error began or whether a human could avert it.

## Arithmetic on independent records

After the synthetic tests passed, [example.py](example.py) read already committed per-panel summaries for our separate independent study. It recomputed all 144 panels and matched the stored averages to 10⁻¹². For each detector and role it rounded the computed means to three decimals, then checked the implied intervals against the actual lead sums and counts. All 16 configurations passed, including 80 early-detection inequalities at 0, 20, 50, 100 and 200 actions. The 100-action threshold is 100/520, distinct from 20%. These are algebraic checks on shared inputs. They cannot verify the paper's reported durations.

Run from this directory. The main entry reproduction also checks the two sibling aggregate files automatically. A separately extracted copy without those files can verify both paper arguments independently.

~~~sh
python -B -S verify.py
python -B -S example.py /path/to/reproduction/controls/results
~~~

For an optional comparison of the independently obtained [assigned PDF](https://arxiv.org/pdf/2605.30834v2) and [conference PDF](https://openreview.net/pdf?id=iM3BORT60x), use Poppler pdftotext 26.11.0 on PATH. The script checks SHA-256, published comparison values and spreads, split sizes, metric headings and normalized text on five pages. The public response's duration evidence is a distinct source. Compare its W2 table by following the link in [sources.json](sources.json).

~~~sh
python -B -S read_papers.py /path/to/arxiv-v2.pdf /path/to/conference.pdf
~~~

To regenerate in a temporary copy, use the optional flag --write on clock.py, timing.py, example.py and show.py, in that order. The default commands only read the evidence. [test_bounds.py](test_bounds.py) checks 15,455 small integer cases, 1,966 individual and mixed metric examples, and 20 deliberate corruptions or false exclusion attempts.
