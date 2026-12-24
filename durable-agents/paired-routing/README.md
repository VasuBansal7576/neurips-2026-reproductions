# What can a router actually recover?

[Try the sensitivity calculation](index.html) · [Exact possible counts](inversion.json) · [Measured application example](application.json) · [Source paper](https://arxiv.org/abs/2605.06898v3)

An aggregate reanalysis of O’Connor’s *Self-Programmed Execution for Language-Model Agents* and a separate check on our [durable workflow receipts](../resume-lab/README.md). No new API calls, task runs or hosted agents were used for this audit. The original Terminal-Bench reproduction needs both harnesses driving the same GPT-5.4 API. A subscription session cannot supply its token and billing measurements.

## What the paper lets us recover

[Appendix C.3.5](https://arxiv.org/pdf/2605.06898v3#page=66) specifies an exact two-sided sign test on disagreements. [Table 18](https://arxiv.org/pdf/2605.06898v3#page=73) gives GPT-5.4 medium-effort solve totals, task counts and rounded p-values. Together they determine the following counts under ordinary nearest rounding. A means SPELL and B means Codex CLI. The entries with ranges move together.

| Benchmark | Both solve | A alone | B alone | Neither | Compatible tables | Best possible total by choosing either answer |
|---|---:|---:|---:|---:|---:|---:|
| Terminal-Bench 1.1 | 32 | 4 | 7 | 37 | 1 | 43 / 80 |
| SWE-bench Lite | 43–171 | 0–128 | 1–129 | 0–128 | 129 | 172–300 / 300 |
| LongBench v2 | 111 | 11 | 24 | 54 | 1 | 146 / 200 |
| AppWorld dev | 23 | 1 | 13 | 20 | 1 | 37 / 57 |

The [AppWorld discussion](https://arxiv.org/pdf/2605.06898v3#page=74) independently mentions the 13 Codex-only tasks. The SWE-bench Lite ambiguity is mathematical. A one-task gap makes the two-sided test equal one for every possible odd number of discordances. The same p-value is consistent with almost complete agreement or very different solved sets. No task identities can be inferred from this table.

For n tasks, with totals a and b, enumerate each integer overlap h from max(0, a + b − n) through min(a, b). Write u = a − h and v = b − h. Under the null of equal chances on disagreements, X has the binomial distribution with u + v trials and probability 1/2. Keep tables with min(1, 2 × Pr[X ≤ min(u, v)]) within half a printed unit of the published p. Endpoints are included conservatively. Computation uses exact fractions. In particular 4 versus 7 gives 0.548828125, compatible with 0.549 and 0.55. Failure to detect a difference does not establish equivalence.

## What to record in an agent platform

Save a stable task ID, the routing choice made before either result is available and independently verified binary outcomes from **both** candidates on the same task. Keep seed, checkpoint, budgets, evaluator revision and end-to-end costs in a separate run manifest. Include failures. Running both arms is an offline evaluation expense. No live service has to run both to use the final rule.

If a router picks the correct agent on a fraction q of the disagreements, the change from always selecting B is q(u + v) − v successful tasks. This identity holds for **fixed, matched outcomes** and zero routing overhead. It does not require task independence. Deployed outcomes can change on a retry. Pricing requires per-task data, and a router choosing an answer after reading hidden test results is an oracle. A true prospective policy needs fresh held-out evaluation. The interactive control varies a hypothetical q on each panel.

### A measured example with Mastra and LangGraph

We applied the same accounting to the independently run [interruption benchmark](../resume-lab/PLAN.md). The two candidates deduplicate by job or by job revision. The previously measured policy chooses the job key for one-off deliveries and the revision key for an approved-update subscription. This is an application contract selected before execution. It needs no learned classifier.

For **one memory view per engine**, the two fixed choices each delivered the required sequence on 244 of 288 cases. They disagreed on 16. The contract rule handled all 16, raising the total to 252. Swapping the contract labels in a separate offline control lowered it to 236. There were 36 failures common to both candidates that no router restricted to these two policies could repair. The subsequent [version check for a skipped action](../resume-lab/README.md) addresses that separate problem under the stated bound on intervening edits.

[The checker](application.py) uses 144 synthetic timelines crossed with two contracts. It verifies that each observed contract-based receipt equals the selected fixed-policy receipt, then checks all three memory views separately. Both runtimes agree on every tally. Repeated views and engines represent matched controls. The factorial rows are dependent and carry no sampling p-value. This engineering result is separate from the published agent experiment and says nothing about which framework is superior.

## Token accounting

The [default configurations in Table 6](https://arxiv.org/pdf/2605.06898v3#page=67) have the following derived ratios. The final column uses the [Table 14](https://arxiv.org/pdf/2605.06898v3#page=71) repricing exercise. It caps accounting at $5 per expensive Codex task with no change to trajectories. Stopping execution at a cap could change both outcomes and costs.

| Effort | CLI tokens divided by SPELL tokens | Reported cost difference, CLI minus SPELL | Repriced cost difference | SPELL minus CLI solves |
|---|---:|---:|---:|---:|
| Low | 3.95× | $27.17 | $25.57 | −3 |
| Medium | 7.35× | $21.24 | $14.95 | −3 |
| High | 14.52× | $43.14 | $28.50 | −3 |

Each token ratio exceeds three even using the unfavorable ±0.005 million rounding endpoints. Cost and token comparisons need separate records. On [AppWorld dev](https://arxiv.org/pdf/2605.06898v3#page=74) SPELL used fewer tokens but the paper's cost estimate was higher. Aggregate totals cannot reveal the cost of a fallback policy, the identity of recoverable tasks or the cause of a failure. These are paper estimates, independent of our credits. The [author repository](https://github.com/lukejoconnor/spell-benchmarking/tree/1c2885d5ac99f4a320e575b989686cc8bd31154a) documents benchmark runners. We used the paper's aggregate tables for this analysis.

## Replay locally

Run these commands from this directory with Python 3.12. They use the standard library, included aggregate cells and sibling runtime evidence. No package install, server or account is needed.

```sh
python3 -B -S pairs.py
python3 -B -S pairs.py --counts 80 36 39 0.549
python3 -B -S test_pairs.py
python3 -B -S application.py
```

For a **new paired evaluation**, make a local CSV with the header `case,a,b,pick`. Use opaque unique IDs, 0 or 1 for the two measured outcomes and a lower-case `a` or `b` for the pick committed before results. Run `python3 -B -S pairs.py --panel your-panel.csv`. It prints aggregate counts only. The script cannot verify when the choices were made, whether the inputs were selected after scoring or whether tasks are independent. Its optional sign statistic is for the two original candidates and warrants inference only when the statistical design supports it.

[Inputs](tables.json) include the original PDF digest. To check the source cells separately with `pypdf==6.11.0`, download [the v3 PDF](https://arxiv.org/pdf/2605.06898v3) locally and run `python3 -B source.py /path/to/paper.pdf`. The file is read as a PDF. The digest, six Table 6 rows, three Table 14 adjustments, eight Table 18 rows, test convention and AppWorld count must match. `pairs.py --emit` and `application.py --emit` print regenerated results. `make_view.py` rebuilds the standalone viewer after checking its inputs.
