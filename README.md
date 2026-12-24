# NeurIPS 2026 reproductions

Paper reproductions from the NeurIPS 2026 reproduction hackathon that were finished but never published, plus one separate engineering study. The three submitted entries are on Hugging Face and linked below.

## Studies in this repository

| Folder | Paper | Verdict | In one line |
|---|---|---|---|
| [`memaudit`](memaudit/reproduction/README.md) | [MemAudit, 2605.02199](https://arxiv.org/abs/2605.02199v1) | Verified | All four reported means recovered over 500 synthetic seeds |
| [`leasebench`](leasebench/reproduction/README.md) | [Control maximization, 2605.06145](https://arxiv.org/abs/2605.06145v2) | Verified (assigned finite case) | One goal, three objectives, three different optimal routes |
| [`world-action-verifier`](world-action-verifier/reproduction/README.md) | [World Action Verifier, 2604.01985](https://arxiv.org/abs/2604.01985v2) | Inconclusive | Which action gets executed reverses the comparison with Random |
| [`milano`](milano/reproduction/README.md) | [Ergodic trajectory design, 2605.13063](https://arxiv.org/abs/2605.13063v1) | Inconclusive | Direction holds, but only one of four numbers falls in range |
| [`hide-and-seek`](hide-and-seek/reproduction/README.md) | [Hide-and-Seek in trajectories, 2605.30834](https://arxiv.org/abs/2605.30834v2) | Inconclusive | The broad advantage did not reproduce on a third-party sample |
| [`durable-agents`](durable-agents/README.md) | Not a hackathon entry | n/a | What survives when a long-running agent restarts (Mastra and LangGraph) |

Each paper folder has a `reproduction`, plus whichever of `artifact`, `dataset`, `workflow` and `explainer` that study produced. Open `index.html` in a folder for its interactive page.

## Larger files

Attached to the [`evidence-v1` release](../../releases/tag/evidence-v1), with `SHA256SUMS`:

| Archive | Contents |
|---|---|
| `slingshot-missing-from-huggingface.tar.gz` | The 73 files Hugging Face refused when the event's storage filled up. Paths match the [Slingshot Space](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-slingshot-2605.06152) root |
| `world-action-verifier-runs.tar.gz` | Saved models and records from the training runs |
| `follow-up-experiments.tar.gz` | Unpublished logs and results from the Slingshot and RC-aux follow-ups |
| `supporting-studies.tar.gz` | Smaller side checks |

## Already on Hugging Face

- [RC-aux](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/rcaux-doorway-repro)
- [Slingshot / grokking](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-slingshot-2605.06152)
- [QCoRM delivery](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/neurips26-repro-delivery-2510.27329)

## Notes

- The study pages were written for Hugging Face. Their links to `Neurips-2026-MLIntern-Repro` pages for the studies above do not work, because those pages were never created. The files are left unedited so their checksums still pass.
- `hide-and-seek` includes summary results only. The third-party robot data behind it states no license and is not included.
- In the release archives, local paths and an account name were replaced in some logs. The CIFAR-10 training file and a copy of a paper were left out.
- Licenses are set per folder. There is no license for the repository as a whole.
