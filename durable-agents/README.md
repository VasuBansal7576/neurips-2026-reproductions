# What should survive a restart?

Two archive audits, an exact reanalysis of published task outcomes and two local experiments with durable workflows for engineers building long-running agents. Start with [the approval test](resume-lab/wakeup/index.html), [the independent restart study](resume-lab/README.md) or [the original interactive receipts](resume-lab/index.html). No customer data, API keys, inference or framework account required. Run `python3 check.py` in an extracted copy. It downloads about 77 MB on first use, checks SHA-256 digests and rebuilds [the aggregate results](results.json). [Open the interactive report](report.html) without a server. The report contains a frozen copy of those aggregates. [Study design](design.md).

## 1 · When a trace gets shorter, can you still see the mistake?

The [Who&When Pro](https://arxiv.org/abs/2607.09996v2) authors release [failed trajectories with an injected error](https://huggingface.co/datasets/Leoxx/whowhen_pro). We use all 3,587 text records with single integer-step labels in two frameworks. Step mapping follows the authors’ [ALFAgent](https://github.com/ag2ai/whowhen_pro/blob/2c0d925a224a0a207cdd9669ffed5db911d19abd/whowhen_eval/render/alfagent.py) and [smolagents](https://github.com/ag2ai/whowhen_pro/blob/2c0d925a224a0a207cdd9669ffed5db911d19abd/whowhen_eval/render/smolagents.py) renderers. We exclude multi-agent round/position and compound coordinates. No code or tool instructions from a trace are executed. The policies select positions without seeing labels.

- **ALFAgent** · All 311 traces have 30 steps. At four slots, keeping both ends gains 53 cases and loses two compared with the latest four. Even the better view omits the labeled step in 256 cases.
- **smolagents** · 2,009 of 3,276 traces fit entirely within four steps. Among the 1,267 that require trimming, keeping both ends gains 90 cases and loses 419. The direction reverses. The two populations differ in length, tasks and injection protocol. No causal claim about the frameworks is justified.
- **What to build** · A trace viewer that can retrieve the original step behind a summary when a user debugs a run. Test a fixed-size view against a view that also indexes plan changes, approvals and tool failures. Score exact step coverage, ability to identify the right corrective action and bytes retained separately. Do not use the answer label for selection.
- **Scope** · The result measures presence of an injected step in a truncated view. It does not measure LLM attribution accuracy, information elsewhere in a trace, or a product's retention policy. The paper's ten-model multimodal Table 5 remains unreplicated. A matched zero-credit experiment can instead use disjoint development and test tasks, frozen deterministic detectors and the same traces for every policy. These results are exploratory and already inspected.

## 2 · Which tasks regress after consolidation?

For [Useful Memories Become Faulty](https://arxiv.org/abs/2605.12978v2), we recompute the two-stage epoch 1 and 10 results from the same [released 33-task ARC archive](https://github.com/DylanZSZ/Memory-Collapse-Eval/tree/adf347f67a81a19fc71d2529d09108c71a1f9712/results/arc_stream-self-eval). There are 10 attempts per task per checkpoint. Epoch 1 has 182 passes in 330 attempts and epoch 10 has 127. Coverage falls from 27 to 20 of 33 tasks. Eight previously solved tasks lose all successes and one gains coverage. A further five have no passes in either checkpoint. There are 17 tasks with fewer passes, seven with more and nine unchanged. The one-stage arm is retained as a sensitivity analysis.

The first-checkpoint coverage of 27 differs from 22 printed in Table 20. Epoch 10 agrees. These are evaluations on the memory-building tasks, not unseen-task estimates. We have not established why the first count differs. This is an archive audit, not fresh GPT-5.4 inference. The code does not depend on an inferred no-memory baseline.

## 3 · A process restart with a moving goal

[Resume Lab](resume-lab/README.md) runs real native suspensions and recoveries in Mastra and LangGraph JS. The planner is deterministic and all destinations are simulated. Both engines restored the supplied state. Applications using that state still made different mistakes.

The clearest incident is [a report whose acknowledgment was lost](resume-lab/index.html). A received it, then B was approved. If the user requested a one-time report, a second delivery is a mistake. If the user subscribed to approved revisions, B is due. Two keying strategies tied at 732 of 864 histories per runtime and disagreed on 48. The choice of agreement decides which strategy wins. The [standalone comparison](resume-lab/comparison.html) shows the switch.

This study is separate from the two paper audits and all competition submissions. The scope includes approval, changing authority, an edit after the last read, a lost acknowledgment, a deliberately shortened log, receiver deduplication and a second-edit counterexample. The [evidence checker](resume-lab/grade.py) and [replay guide](resume-lab/REPLAY.md) are included. A fresh install reproduced the two compressed ledgers byte for byte. No live model-generated memory was evaluated.

## 4 · Which failures could another agent recover?

[Open the routing calculator](paired-routing/index.html) · [Review the paper audit and run the paired grader](paired-routing/README.md)

In [Self-Programmed Execution](https://arxiv.org/abs/2605.06898v3), a rounded sign test and two marginal totals identify precisely four tasks out of 80 where SPELL succeeded and Codex CLI did not on medium-effort Terminal-Bench. The reverse happened seven times. The paper cannot identify those task IDs. The same calculation permits anywhere from zero to 128 recoveries on SWE-bench Lite. That uncertainty matters when deciding whether to invest in routing. The exact counts come from published aggregates. No paid model was rerun.

The [application test](paired-routing/application.py) then checks the same accounting on the actual Mastra and LangGraph receipts above. With one memory view, job and revision keys tied at 244/288 in each engine. Using the stated delivery contract picked the successful strategy in all 16 disagreements. Swapping the selector as a diagnostic produced 236 instead of 252. Thirty-six cases failed both fixed strategies, requiring a change inside the workflow. The two engines share the same test design.

## 5 · Can an approval survive while the request to wake disappears?

[Try the experiment](resume-lab/wakeup/index.html) · [Inspect the 384 native workflows](resume-lab/wakeup/README.md) · [Check the proof](resume-lab/wakeup/PROOF.md)

A workflow read a pending instruction. An approval then arrived before the application finished parking it. Clearing the old request blindly lost six of ten approvals in each runtime even on a clean reopen. Manually resuming the original run recovered every miss. Both the saved checkpoint and the approval were intact. The study isolates the handoff between them. Checking the revision at suspension and acknowledging the wake only after completion recovered all ten approvals even with an interrupted dispatcher.

A separate decision problem asks how little state a consumer of out-of-order updates needs to know whether a check is due. For two possible decisions, a single bounded maximum is optimal under the stated assumptions. For three or more decisions a consumer that must merge independent records can need more states than a sequential reader. The construction and the lower bounds are executable. A wake still requires fresh authorization before a side effect.

## Sources and limits

Original public data retain the terms of their respective publishers. Who&When Pro by Liu et al. is distributed under CC BY 4.0. The archive audits distribute analysis code and aggregates. The runtime study includes its own synthetic histories and delivery evidence. Neither Mastra nor LangChain was evaluated in these two pilots. No product endorsement, production failure rate or evidence about vendor-specific behavior is implied.
