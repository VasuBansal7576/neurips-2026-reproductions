---
title: Can a blank spot keep a path out?
emoji: 🟠
colorFrom: green
colorTo: yellow
sdk: static
app_file: index.html
pinned: false
license: mit
tags:
- neurips-2026
- arxiv:2605.13063
- explainer
---

# Can a blank spot keep a path out?

[Reproduction](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-2605.13063-milano) · [73 trajectory records](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-repro-2605.13063-milano-traces) · [Sampling workflow](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-workflow-2605.13063-milano) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/neurips26-repro-2605.13063-agent-trace)

This one-screen lesson separates three objects in [Ergodic Trajectory Design by Learned Pushforward Maps, Table 1](https://arxiv.org/pdf/2605.13063v1#page=7). The planning target says where to spend time. The observed sample records where time was actually spent. The scoring target says which pattern should count as good coverage.

## Try the two switches

Start with both masks on. Zoom in on the disc. Its 73 target sites carry zero mass, but 236 out of 25,600 simulated time-warp positions are inside. Switch off only the scoring mask. Coverage correlation changes, yet the numerator stays at 236. Leave scoring masked and switch off the planning mask. With the same random draw, the planner now places 2,602 points inside.

The centre plot shows the measured sample locations. The left field darkens where more time is requested. The right field subtracts the requested density from smoothed occupancy, with orange for excess and violet for shortage. All maps share the same orientation, and zoom never changes a metric. The color ramps use log compression for legibility. ρ is Pearson correlation over the full grid. The inside percentage counts each sampled position at distance at most 0.10 from the centre (0.19, 0.03).

## Provenance and limits

The two analytical paths come from an independent implementation of the time-warp comparator for the single-disc Milano simulation. Both use seed 21 and 64 excursions. One is the registered masked baseline. The other is a diagnostic that changes only the planning input. The public [release scripts](https://github.com/EhsanAghazadeh/uav_ot_cfm/blob/c3f104b2c6dd0ce262f0a01da4b6b843f0716124/scripts/run_baselines_nfz_masked.sh) specify a common masked target for the two primary methods. This teaching example makes no three-seed claim. A soft penalty and a masked target serve different purposes. Neither alone certifies continuous exclusion.

Open [index.html](index.html) locally with the `site/` folder. [The browser scorer](site/score.js) reads little-endian float64 payloads from [the numeric bundle](site/data.js) and checks all four results against independent Python measurements before enabling the controls. Source for rebuilding that bundle lives in the companion reproduction under `src/site_data.py`. No network requests, API keys or training are needed. Keyboard controls support tab navigation and Space or Enter. The graphic also includes text labels for each measurement.

Telecom Italia activity data [from BigDataChallenge contest](http://www.telecomitalia.com/tit/en/bigdatachallenge.html) · [Harvard Dataverse](https://doi.org/10.7910/DVN/EGZHFV) · [ODI Trento](http://theodi.fbk.eu/). Numerical data and derived database under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), code under [MIT](LICENSE). No individual mobility records are included.

The optional [offline browser test](tests/check_ui.py) uses Python 3.12 and the [test-only lock](tests/browser.lock). Run `python -m pip install -r tests/browser.lock` in a separate environment. Run `python tests/check_ui.py` with Playwright’s Chromium already installed, or set `MILANO_CHROMIUM` to an existing browser executable. This exercises all four cases at local-file URLs, checks phone and desktop dimensions and verifies that a corrupted in-memory input hides the demonstration. The lesson itself has no Python dependencies.

## Participant perspective

<!-- Reserved for the participant’s own account of the concept choice, the confusing part and how this interaction explains it. -->
