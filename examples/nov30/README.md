# examples/nov30/

This folder holds the work of 2026-11-30 on decoding KCBS-2 from raw IQ only. The key sweep's seed scan finished on 2026-12-01. The folder has the three week-1 decision-gate studies: A1 byte sensitivity, A2 identifiability and the C key sweep. It also has the receipts of the review of a listening-group member's HQ blind-recovery handoff and two rounds of follow-up studies (`a3h`, `a3h2`). The day is described in [docs/iq-only-handoff-2026-11-30.md](../../docs/iq-only-handoff-2026-11-30.md). The review and its two follow-up rounds are described in [docs/handoff-review-2026-11-30.md](../../docs/handoff-review-2026-11-30.md).

## Status

This folder holds dated records of development work. Its files are not edited.

- No child folder is frozen. None is part of the registered M1 pipeline in [examples/dec05/m1-capture/](../dec05/m1-capture/).
- [byte-sensitivity/](byte-sensitivity/), [identifiability/](identifiability/) and [key-sweep/](key-sweep/) are registered studies. Each has a `protocol.md` that fixes how the run is judged. A1 was registered before its full run and A2 before its scoring run. The key sweep's Stage 0 ran before its protocol was committed and is exploratory. The sweep's seed scan and family sweeps started minutes before that commit; their hit criterion and controls were already fixed in their code ([key-sweep/protocol.md](key-sweep/protocol.md)). These registrations are separate from the later M1 registration. None of the three has a `MANIFEST.sha256`.
- [a3h/](a3h/README.md) has 7 hash-pinned files of its 138:
  - six files in `tcx20/probe/` (`build.py`, `tcxprobe.py`, `tcx_probe.diff`, `src/tcx_probe.c`, `src/tcx_probe_hooks.h` and `tools/apply_hooks.py`) are pinned in [examples/dec01/a3t-v2/MANIFEST.sha256](../dec01/a3t-v2/MANIFEST.sha256);
  - `tcx20/results/wrong_key_check.json` is pinned in [examples/dec01/a3t-v2-e1/MANIFEST.sha256](../dec01/a3t-v2-e1/MANIFEST.sha256) and [examples/dec01/b0-carousel/MANIFEST.sha256](../dec01/b0-carousel/MANIFEST.sha256).
- [byte-sensitivity/](byte-sensitivity/) has 2 hash-pinned files of its 17. `steady.py` and `steady.json` are pinned in [examples/dec01/a3s-fill/MANIFEST.sha256](../dec01/a3s-fill/MANIFEST.sha256). Eleven `codecheck_*.json` results files in `examples/dec01/a3s-fill/results/`, [examples/dec01/a1-baseline-replay/summary.json](../dec01/a1-baseline-replay/summary.json) and [a3h/a1-value/README.md](a3h/a1-value/README.md) also record both sha256 values. [examples/dec01/direct-acoustics/music-spectrum/receipt.json](../dec01/direct-acoustics/music-spectrum/receipt.json) records the sha256 of `steady.py`.
- [common/](common/) has 1 file, `prepare_streams.py`. Its sha256 is recorded in [a3h/beam/README.md](a3h/beam/README.md) and [handoff-review/synthetic/README.md](handoff-review/synthetic/README.md).
- No file in [handoff-review/](handoff-review/README.md) is pinned in a MANIFEST. READMEs record the sha256 of 11 of its 152 files, mostly under their `work/handoff-check/` paths. For example, [handoff-review/synthetic/README.md](handoff-review/synthetic/README.md) records `synthetic/probe_term/term.diff`, [handoff-review/census/README.md](handoff-review/census/README.md) records `census.py`, `decoder_check.py`, `sources.py` and `tables.py`, and [a3h/beam/README.md](a3h/beam/README.md) records `probe/pulse.py`, `role0-labelled/common.py` and `synthetic/common.py`. [examples/dec04/hq-beam/BUILD.md](../dec04/hq-beam/BUILD.md) records `role0-labelled/envdec.c`.
- No file in [a3h2/](a3h2/README.md), [identifiability/](identifiability/) or [key-sweep/](key-sweep/) is pinned by another study.
- Many studies here also keep their own receipts of script hashes, for example `a3h/beam/results/script_sha256.txt`. Later studies cite some of these files by sha256 as well. For example, the frozen [examples/dec03/hq-stage0/xcheck-envdec.json](../dec03/hq-stage0/xcheck-envdec.json) records the sha256 of `handoff-review/role0-labelled/envdec.c`. A change to a file here can break a receipt in another folder.

## Contents

All child folders were started on 2026-11-30, so they are in alphabetical order.

| Folder | Date | What it holds |
|---|---|---|
| [a3h/](a3h/README.md) | 2026-11-30 | Has four studies for plan steps 2-4 of the handoff review (decoys, beam, a1-value, tcx20), each checked by a second agent whose job was to refute it; all four verdicts are "partly". |
| [a3h2/](a3h2/README.md) | 2026-11-30 | Has three round-2 studies of the handoff-review plan (tcx20-pipeline, tcx20-value, hq-stage2); on synthetic music the TCX20 role-1 pipeline committed exact j5..j8 in 132 of 170 roles with n_gate ≥ 4, none wrong; the n_gate ≥ 4 scope was set after the results. |
| [byte-sensitivity/](byte-sensitivity/) | 2026-11-30 | Is the registered A1 study of how much damage a wrong masked byte does compared with concealment, on 530 syn-dev groups; census-weighted, 42% of masked byte positions must be exact ([results.md](byte-sensitivity/results.md)). |
| [common/](common/) | 2026-11-30 | Has one script, `prepare_streams.py`, that downloads, levels and EVS-encodes the syn-dev and prior audio pools used by A1, A2 and the synthetic tests in `handoff-review`, `a3h` and `a3h2`. |
| [handoff-review/](handoff-review/README.md) | 2026-11-30 | Has the receipts of the review of a listening-group member's HQ blind-recovery handoff; the claimed key for group 43752489 was locally unique apart from 3 fine-gain bits, on one group with no ground truth. |
| [identifiability/](identifiability/) | 2026-11-30 | Is the registered A2 study of whether codec evidence singles out the hidden mask bytes; no evidence type did so for all 27 bytes of a group (0 of 22 groups), so the outcome is retire ([results.md](identifiability/results.md)). |
| [key-sweep/](key-sweep/) | 2026-11-30 to 2026-12-01 | Is the registered C sweep for a weak key construction: about 5.0 × 10^12 tuples in four families and a 2^32 seed scan over 18 generators, and no construction reproduced `ks[0..15]` ([results.md](key-sweep/results.md)). |
