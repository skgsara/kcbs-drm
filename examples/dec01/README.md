# examples/dec01/

This folder holds the development work of 1 to 3 December 2026 toward decoding KCBS-2 audio from DRM IQ. It has four registrations, three of them with a registered run. It also has a design note for TCX20 roles 2 and 3, the direct-acoustics study and four small control and replay folders. Most of this work is described in the [1 December handoff](../../docs/handoff-2026-12-01.md). The registered runs of 3 December are described in the [later 3 December handoff](../../docs/handoff-2026-12-03-hidden.md). The direct-acoustics results are also in the [December 2 section of the IQ-only roadmap](../../docs/iq-only-roadmap.md#december-2-receiver-and-quality-results). The two issue 4 folders are described in the [issue 4 review](../../docs/issue-4-handoff.md).

## Status

This folder holds dated records of development work. Its files are not edited.

No child folder is frozen. The frozen paths of the repository are `scripts/group_text_keys.py`, `core/`, `models/` and `examples/dec03/`. No child folder is part of the registered M1 pipeline (`examples/dec05/m1-capture/`).

Four child folders are registrations. Each registration took effect with the commit that added its `MANIFEST.sha256`. The protocols call that commit the freeze. In this README, "frozen" means only the four paths named above, and a file fixed by a manifest is called pinned. The manifest pins the protocol and scripts by SHA-256. A change to a pinned file needs a new registration or version. Notes written after that commit go in `addenda.md`, which is not pinned.

- `a3s-fill/`: 6 of its 37 files are pinned by its manifest (`protocol.md` and 5 scripts). The manifest's own SHA-256 is recorded in `addenda.md` and in the registered result files.
- `a3t-v2/`: 8 of its 22 files are pinned by its manifest (`protocol.md` and 7 scripts). The manifest itself is pinned by the manifest of `a3t-v2-e1/`. Two more files have their SHA-256 recorded in result files. `results/smoke-prefreeze_cases.jsonl` is recorded in `results/smoke-prefreeze_run.json`. `results/env/tcx_probe_build.json` has the same bytes as the probe build record `work/a3h/tcx20/probe/build.json`, which is not in git. `roles23-design/results/receipt_scripts.json` records the SHA-256 of that build record under its `work/` path.
- `a3t-v2-e1/`: 4 of its 15 files are pinned by its manifest (`protocol.md` and 3 scripts). The manifest's SHA-256 is recorded in `results/dev_run.json`.
- `b0-carousel/`: 7 of its 568 files are pinned by its manifest (`protocol.md`, 4 scripts and 2 tests). The manifest's SHA-256 is recorded in `results/b0_run.json`.

Three more child folders are not registrations, but other files record the SHA-256 of some of their files:

- `direct-acoustics/`: 1,643 of its 2,693 files. Of the 1,301 files that record these hashes, 1,252 are inside `direct-acoustics/` (mostly JSON results and Python scripts), 43 are in `examples/receiver-control/`, 5 are in the frozen `models/` folder and 1 is `scripts/estimate_kcbs_repeat_rate.py`. These last 6 files record the SHA-256 of 6 direct-acoustics files. For the script the match comes through a link: `direct-acoustics/music-pitch/period-trajectory/receiver/period-forest.npz` is a symbolic link to the frozen `models/kcbs-music-repeat-rate-v1.npz`, and the script records the SHA-256 of that model file.
- `roles23-design/`: 15 of its 18 files (the 9 scripts and the 6 exploratory results), recorded in `results/receipt_scripts.json`.
- `direct-audio-control/`: 1 of its 4 files (`protocol.md`), recorded in `result.json`.

`a1-baseline-replay/`, `issue4-decoder-control/` and `issue4-review/` have no pinned files and no files whose SHA-256 is recorded elsewhere.

## Contents

| Folder | Date | What it holds |
|---|---|---|
| [a3s-fill/](a3s-fill/) | 2026-12-01 to 2026-12-03 | Is the registration and registered run of the mode-aware role-1 fill and the A3.S Stage 1 speech bit budget; part (i) gave SHIP with two headline flags and part (ii) gave DROP_J0TO4_ONLY. |
| [a3t-v2/](a3t-v2/) | 2026-12-01 | Is the registration of version 2 of the A3.1-T rule, which commits role-1 hidden bytes j5-j9 in TCX20 words from what a receiver has. It has only code checks made before the registration commit, and its `addenda.md` records no evaluation. |
| [a3t-v2-e1/](a3t-v2-e1/) | 2026-12-01 to 2026-12-03 | Is E1, the registered test of the a3t-v2 gate on broadcast TCX20 words, with verdict FAIL_M4_PASS_M7: a wrong j5-j7 prefix got through in 29 of 624 instances when the gate checked 4 words, and in 0 of 514 when it checked 7. |
| [b0-carousel/](b0-carousel/) | 2026-12-01 to 2026-12-03 | Is B0, the registered carousel-period check on DEV captures, which reproduced the seedless result of carousel tool v1 (623 of 623 and 365 of 365 groups) and found EDIT_NOT_HANDLED for planted carousel edits. |
| [direct-acoustics/](direct-acoustics/README.md) | 2026-12-01 to 2026-12-02 | Is the study of which EVS speech and music parameters a receiver reads directly from KCBS IQ, in 101 sub-study folders; its README.md has the coverage table and links to 38 of them, and 98 of the 101 have their own README.md. |
| [roles23-design/](roles23-design/) | 2026-12-01 | Is a design note, not a registration, for a hidden-byte rule on TCX20 roles 2 and 3 with six exploratory checks; it prices a role-3 registration at about 63.5 CPU-hours against a 36 CPU-hour budget. |
| [a1-baseline-replay/](a1-baseline-replay/) | 2026-12-02 | Has one receipt, `summary.json`, of a fresh stock EVS encode and decode of the nine A1 development sources, which regenerated 189 calibration and 18 comparator rows and reproduced A1's published no-recovery baselines. |
| [direct-audio-control/](direct-audio-control/) | 2026-12-02 | Is a control on the nine A1 development sources that decodes the 22 directly observed octets plus 11 zero octets as a good EVS word; median speech eSTOI was 0.117, which failed the listening gate. |
| [issue4-decoder-control/](issue4-decoder-control/README.md) | 2026-12-02 | Has a float versus fixed-point EVS decoder agreement test on two authored 24-second music clips, in which all 20 of 20 groups of each clip had Pearson r above 0.999. |
| [issue4-review/](issue4-review/) | 2026-12-02 | Has a float versus fixed-point EVS decoder check on the published November 27 music stream (`check_nov27.py` and `nov27.json`), in which all 14 fully supplied groups at 32 kHz had Pearson r above 0.999. |

Dates come from each folder's protocol, addenda or design note. Where a folder gives no date, the date is that of the commits that added it (2026-12-02). The direct-acoustics range starts on 2026-12-01 because the roadmap's December 1 section already cites its results.

Eight folders have no README.md. In the four registrations, read [a3s-fill/protocol.md](a3s-fill/protocol.md), [a3t-v2/protocol.md](a3t-v2/protocol.md), [a3t-v2-e1/protocol.md](a3t-v2-e1/protocol.md) or [b0-carousel/protocol.md](b0-carousel/protocol.md) first, then the `addenda.md` beside it for what happened after the registration commit (the a3t-v2 addenda has no entries). The plan behind the registrations is the [next-steps memo of 1 December](../../docs/next-steps-memo-2026-12-01.md). The roles 2-3 note is [roles23-design/design.md](roles23-design/design.md). The direct-byte control is [direct-audio-control/protocol.md](direct-audio-control/protocol.md). The A1 replay is described in the [1 December handoff](../../docs/handoff-2026-12-01.md#development-audio-baseline-replay), and `issue4-review/` in the [issue 4 review](../../docs/issue-4-handoff.md).
