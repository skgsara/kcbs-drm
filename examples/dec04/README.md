# examples/dec04/

This folder holds the development work of 2026-12-04 (UTC). It starts after the prospective capture test of hidden-role listener v3 ended with no evaluation. It has the capture data packer, the diagnosis of the failed reference checks, the Koryo Front streams probe, the per-frame scheduler and its review, and two development studies (hq-beam and v4-k256-prep). The day is described in [docs/handoff-2026-12-04.md](../../docs/handoff-2026-12-04.md).

## Status

This folder holds dated records of development work. Its files are not edited.

- No child folder is frozen or registered.
- [scheduler/](scheduler/README.md) has 2 hash-pinned files of its 10: `frame_policy.py` and `scheduler.py`. The registered M1 pipeline in [examples/dec05/m1-capture/](../dec05/m1-capture/) pins both in [LISTEN-SESSION-SPEC.md](../dec05/m1-capture/LISTEN-SESSION-SPEC.md) and in `results/spec-evidence/listen/pins.json`. It also records their sha256 in `results/listen/key.json`. A change to either file would break those pins.
- No file in the other six child folders is frozen, registered, hash-pinned or named by sha256 in a results file.

## Contents

All rows are dated 2026-12-04, so they are in alphabetical order.

| Folder | Date | What it holds |
|---|---|---|
| [capture-data/](capture-data/) | 2026-12-04 | Has one script, `pack_dec04.py`, that stages the data branch `data-dec04-capture`: the screen-passing segment pairs of capture sessions 2 and 4, in 300 s FLAC parts, with their evaluation records. |
| [hq-beam/](hq-beam/README.md) | 2026-12-04 | Is a development study of finding the HQ envelope bytes j0..j3 of hidden roles; issue #6's claim of 90.3% exact is not reproduced (25.1% exact on synthetic music). |
| [refdiag/](refdiag/README.md) | 2026-12-04 | Is a descriptive diagnosis of why the coarse reference check between the keyed DRM render and the 6100 kHz AM scored 0.06 to 0.10 in three failed runs, against the 0.45 threshold. |
| [scheduler/](scheduler/README.md) | 2026-12-04 | Is a per-frame receiver that gives each 20 ms slot one treatment (exact, solved, fill or conceal); with gates none, v3 and all it matches the existing listeners bit for bit on 8 development recordings. |
| [scheduler-review/](scheduler-review/) | 2026-12-04 | Has `REVIEW.md`, a read-only review of the per-frame scheduler branch, and `RECHECK.md`, which checks fix commit `3a05286` and recommends the merge. |
| [streams/](streams/) | 2026-12-04 | Has the plan, scripts and results of the Koryo Front streams probe; from 22:00 to 22:26:18 UTC the DRM aired the KCBS-3 stream's programme near-live ([probe-2000.md](streams/probe-2000.md)). |
| [v4-k256-prep/](v4-k256-prep/README.md) | 2026-12-04 | Is a draft development round on five prerequisites for a v4 listener with K=256; the outcome is STOP, because synthetic guard G2 fails (role 2: 3 fixed, 5 lost against v3). |
