# examples/dec05/

This folder holds the development work of 2026-12-05 (UTC) and the registered M1 capture pipeline, which was started that day and has files added up to 2026-12-11. The development work covers reference labels on the December 4 broadcast, music coverage, keying, soft combining, a live receiver map, a note on one probe and tools for a second, paused probe. It is described in the handoffs of that date: [handoff-2026-12-05.md](../../docs/handoff-2026-12-05.md), [handoff-2026-12-05-overnight.md](../../docs/handoff-2026-12-05-overnight.md), [handoff-2026-12-05-evening.md](../../docs/handoff-2026-12-05-evening.md), [handoff-2026-12-05-m1-build.md](../../docs/handoff-2026-12-05-m1-build.md) and [handoff-2026-12-05-night.md](../../docs/handoff-2026-12-05-night.md). The M1 results are in [docs/M1-registered-report-2026-12-11.md](../../docs/M1-registered-report-2026-12-11.md).

## Status

This folder holds dated records of development work. Its files are not edited.

- [m1-capture/](m1-capture/) is the registered M1 pipeline. All 352 of its files are registered, and none of them may be changed.
  - 98 of those files are also hash-pinned by the `MANIFEST.json` files under `m1-capture/results/spec-evidence/` (analysis, listen and role1). Two of them, `mode_mix.py` and `receiver_m8.py`, are also pinned in the pin tables of the three specs and in the `pins.json` files.
  - It also hash-pins 35 files outside this folder: 19 in `scripts/`, 13 under `examples/` (2 of them in [examples/dec04/scheduler/](../dec04/scheduler/README.md)), 2 in `models/` and 1 in `build/`.
- No child folder is frozen.
- No file in the other six child folders or in `probe-0212.md` is frozen, registered, hash-pinned or named by sha256 in a results file.

## Contents

The 2026-12-05 rows are in alphabetical order. The M1 pipeline has files up to 2026-12-11, so it comes last.

| Folder | Date | What it holds |
|---|---|---|
| [keying/](keying/README.md) | 2026-12-05 | Is a gate-strictness curve for the frozen per-group solver: gates of margin at least 15, 5 and 0.5 key about 54%, 90% and 97% of received groups on the two DEV captures. The 97% is an upper bound, not a demonstrated figure. The frozen deployed gate is margin 5 or more. |
| [live-map/](live-map/README.md) | 2026-12-05 | Is a desk-and-bench map of a live receiver pipeline for any IQ source (ten stages, S0 to S9, from the IQ source to the audio output) with unreviewed prototypes; it connected to no live receiver. |
| [music/](music/README.md) | 2026-12-05 | Has development notes on covering the hidden roles' transform words (TCX20 `0xFC-0xFF`, HQ `0xF8-0xFA`); two December 4 airings of one item are not byte-identical, so repeats give no keys. |
| [probe-0212.md](probe-0212.md) | 2026-12-05 | Is a note on the 02:12 to 02:31 UTC probe: DRM service `A00002` was on air, but no 6140 kHz data unit passed its CRC at the two Tokyo-area receivers. |
| [reflabel/](reflabel/README.md) | 2026-12-05 | Is a study that labels the hidden-role LSF keys of the December 4 broadcast from the KCBS-3 stream; frozen v3's LSF key equals the label on 98.3% of 765 unique roles. |
| [soft-combining/](soft-combining/README.md) | 2026-12-05 | Is a study of combining two receivers' MSC cells: +9.7% CRC-valid data units under the published A0 alignment (inconclusive against the +10% bar) and +55.7% under A0+A1, where A1 is the study's own addition with no direct check. |
| [stream-test/](stream-test/README.md) | 2026-12-05 | Has two reference and alignment tools for the paused registered-capture probe: `ref_runs.py` (gap-tolerant HLS decode) and `align_fast.py` (masked correlation by FFT); no recordings are committed. |
| [m1-capture/](m1-capture/) | 2026-12-05 to 2026-12-11 | Is the registered M1 pipeline (specs, code, tests and results), which must not be changed; its results are reported in [docs/M1-registered-report-2026-12-11.md](../../docs/M1-registered-report-2026-12-11.md). |
