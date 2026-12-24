---
title: Memory Post Office
emoji: 📮
colorFrom: yellow
colorTo: green
sdk: static
app_file: index.html
license: mit
pinned: false
short_description: Pack a correction into four slots before the parcel leaves
tags:
- arxiv:2605.02199
- neurips-2026
- education
---
# Memory Post Office

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-afterwrite-2605.02199) · [Afterwrite tool](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/afterwrite-lab) · [Correction benchmark](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/afterwrite-benchmark) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/afterwrite-trace)

A one-screen interactive lesson on storage and evidence in [MemAudit, arXiv 2605.02199v1](https://arxiv.org/abs/2605.02199v1), §§2–4, by Nishant Bhargava and Rodrigo Sobral Barrento.

Choose Oak, Pine or a hold before the store is revealed. Replay the counterexample with one click. Move the packaging note later. Compare dispatch with the highest-scoring feasible store. Then try choosing the stop marker alone or the new address alone. Both choices earn the same evidence score in this example.

The three invented messages simplify the paper's package. The dispatch rule is a teaching device. The full seven-experience experiment, its exact frontier and the additional order study are separate. [Scoring notes](notes.html)

Open [index.html](index.html) in a browser. Native buttons work with Tab, Enter and Space. No dependencies, network calls or tracking. Code and writing developed with Codex. [MIT](LICENSE).


## Controls and checks

Use the prediction buttons or skip directly to the store. The guided path moves one note, shows the best feasible choice and resets the failure. Manual choices remain editable. On small screens the receipt comes before the controls for editing individual messages. The initial challenge fits a 390 × 844 viewport. The detailed editor scrolls on phones.

Offline headless Chrome tests exercised both keyboard and touch paths, including the equal-score counterexample. Automated accessibility checks complement manual review. No first-time reader study has been conducted.

## A second prediction

Select **Try a late stop** for an optional same-page challenge. Decide whether to use yesterday's permission, compare two identical inboxes, then move the missing message before the deadline. This is a single-job view of two matched development cases from the separate Afterwrite correction benchmark (seed 31008, job B, dispatch 3 with a 12-byte limit). The earlier-stop button changes just this job's timing for illustration. All sends are simulated. Close the dialog with Escape or the Close button.

The underlying MemAudit concept is the distinction between invalidating an old instruction and retaining its replacement. Delayed delivery adds an observability limit beyond the paper. This extra illustration is independent of the paper comparison and the four-slot lesson.

[Original browser checks](validation.log) · [Additional interaction and layout checks](upgrade-validation.log). The new dialog was also tested in an offline rendering harness at four widths. The checks covered both choices, delivery timing, reset, and focus on opening and closing. The earlier Chrome tests cover the original lesson. Live screen-reader testing and a reader study remain open.
