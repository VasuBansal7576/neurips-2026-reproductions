---
title: Same River, Three Right Answers
emoji: 🏞️
colorFrom: green
colorTo: yellow
sdk: static
app_file: index.html
pinned: false
license: mit
short_description: Explore how timing changes the best route to a goal
tags:
  - arxiv:2605.06145
  - neurips-2026
  - education
---

# Same river. Three right answers.

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-leasebench-2605.06145) · [LeaseBench lab](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/leasebench-lab) · [LeaseBench dataset](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/leasebench-benchmark) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/leasebench-trace)

Select **Predict a route** to try the second decision before comparing the scores. The two tie buttons jump straight to the boundary cases. Choose a row to highlight its best route. Adjust γ with the slider or keyboard arrows. Change K to see which routes fit. Every tie is shown. The first action alone cannot tell you which route will win. All scores use integer arithmetic in units of 1/10,000.

The original interactive drawing uses a finite absorbing completion of [Modirshanechi, Eysenbach, Dayan and Schulz, Proposition 4.1 and Appendix D.1](https://arxiv.org/pdf/2605.06145v2#page=22). The probabilities were specified by the reproduction task. A successful arrival remains at the goal, so the normalized sum of discounted rewards from arrival step t onward is γ^(t−1). A failed jump is permanent. The deadline and first-arrival objectives use only arrivals through K.

Open `index.html` offline. No dependencies or external assets. Original demo under MIT, built with Codex. Companion reproduction **One goal, three optimal policies**.

<!-- Participant-only section pending before entry. Write personally. What confused you? Why this concept? What does the interaction help someone see? -->
