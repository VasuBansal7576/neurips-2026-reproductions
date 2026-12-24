# Run history

Chronological stdout and stderr, including the initial failure and local interface failure. Absolute workspace prefixes were removed from stack traces. No failed experimental condition was excluded.

| Log | Invocation or scope | Outcome |
|---|---|---|
| 01 | `python3 -Bu -c 'import audit; audit.run()'` | Failed. A fixed short route was indexed while evaluating an unreachable alternative branch. |
| 02 | Same command | Passed after defaulting to a Bellman optimum beyond the specified route. The evaluated action on the actual path was unchanged. |
| 03 | `python3 -Bu -c 'import study; study.run()'` | First complete factorial run with timing |
| 04 | `python3 -Bu -c 'import followup; followup.run()'` | Post hoc switch and boundary checks |
| 05 | `python3 -B -m unittest -v` | Seven tests |
| 06 | `python3 -Bu reproduce.py` | Full reference run with timing |
| 07 | Offline headless Chrome interface checks across the three packages | Companion debugger reset control shadowed the native reset method |
| 08 | Same checks after calling the native method explicitly | Passed across five widths, 864 case settings, keyboard and tie tests |
| 09 | `python3 reproduce.py` from a new copy with generated results removed and a fresh no-pip virtual environment | All eleven regenerated file hashes matched the reference |
| 10 | Separate clean artifact unit tests and `python3 build_grid.py` | Grid matched byte for byte, as did the example CLI policy and trace outputs |

UI logs document ancillary local QA. The offline numerical rerun requires no browser. Example CLI stdout is also stored as `diagnosis.json` and `replay.json` in the companion tool. Developer checks of file metadata and packaging are separate from experimental results.
