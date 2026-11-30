# Receipts: review of the group's HQ blind-recovery handoff (2026-11-30)

The review and the next-step plan are in [docs/handoff-review-2026-11-30.md](../../../docs/handoff-review-2026-11-30.md).
This directory holds the code and text receipts behind it. The scripts were written and run in
`work/handoff-check/` (untracked scratch). To re-run them, copy this directory back to that path, rebuild the
binaries, and regenerate the large intermediates.

**Not in git:**
- the ETSI EVS reference source (`work/ref/evs/src/c-code`, TS 26.443 v19.0.0);
- the built probes (`probe/hq_pulse_probe`, `synthetic/probe_term/hq_pulse_probe_term`) and their object files;
- the patched reference copies `probe/src/{hq_lr_dec,tcq_core_dec}.c` and `synthetic/probe_term/src/{hq_lr_dec,tcq_core_dec}.c`
  (the harnesses `hq_pulse_probe.c` and `hq_probe_hooks.h` next to them are our own code and are included);
- `.npz`/`.npy` intermediates, among them the 20,000-draw null set (`mdct/results/step3_nulls.npz`), the synthetic
  test signals (`probe/synth/`) and the Stage-4 per-candidate arrays.

The received handoff is in [docs/received-hq-blind-recovery-handoff-2026-11-30.zh.md](../../../docs/received-hq-blind-recovery-handoff-2026-11-30.zh.md),
and our questions for its author are in [questions-for-author.md](questions-for-author.md).

`probe/build.py` rebuilds the probe once the patched copies have been regenerated with `patch -p1` from the reference
source plus `probe/hq_probe.diff` (for `synthetic/probe_term/src/`, plus `synthetic/probe_term/term.diff`). It checks
that the reference plus the diff reproduces them exactly. The hooks are read-only.

| Directory | Study | Entry points | Main receipt |
|---|---|---|---|
| `probe/` | Instrumented HQ pulse probe (`hq_lr_dec` / `tcq_core_LR_dec` hooks), history-dependence test, validation | `build.py`, `pulse.py`, `history_test.py`, `validate_target.py`, `target_analysis.py`, `bench.py` | `README.md`, `results/*.json` |
| `audit/` | Claim-by-claim audit against the EVS source and our own A1/A2/C results | `transport_check.py`, `invariance_check.py`, `envelope_bits.py`, `tail_check.py`, `gate6_control.py`, `combined.py` | `README.md`, `*.json` |
| `census/` | Eligibility census across all local archives (7,212 unique complete groups) | `census.py`, `decoder_check.py`, `tables.py` | `README.md`, `tables.md`, `census.json`, `groups.csv`, `gsc_hq_K5_groups.csv` |
| `mdct/` | MDCT-continuity reproduction on group 43752489: nulls, single-byte oracle, adversarial wrong keys, PCM checks, the j10 equivalence classes | `step12_decode_stat.py` … `step6d_pcm_within_class.py` | `README.md`, `results/*.json` |
| `role0-labelled/` | Labelled test on 48 real groups with role 0 as the hidden target: Stage 1 beam and Stage 3 pre-ranking | `select_groups.py`, `envdec.c`, `validate_envdec.py`, `test1_beam.py`, `test2_invariant.py`, `summarize.py` | `README.md`, `results/summary.json` |
| `synthetic/` | Labelled synthetic test (syn-dev pools from `examples/nov30/common/prepare_streams.py`): Stage 3, exhaustive Stage-4 enumeration, canonical TCQ termination | `select_groups.py`, `stage3.py`, `stage4.py`, `control_termination.py`, `real_claim_check.py` | `README.md`, `results/summary.json` |
| top level | Decoder-flag sweep of all 27 hidden bytes; two-byte late-byte enumerations with the canonical-termination gate on the real group; j10 class check | `check_flags.py`, `byte_sweep.py`, `real_stage4.py`, `j10_class_check.py`, `load.py` | `byte_sweep.json`, `real_stage4.json`, `j10_class_check.json` |

The audit README's statements on role 1 j10 ("ranks 9th", "high bits unsupported") rest on an approximate tail check. The exact gate in `real_stage4.py` and `j10_class_check.py` supersedes them: the claimed class is first among the survivors, and the gate alone leaves exactly e0–e3 and 42/43.

**Sealed data.**
- No sealed task file, syn-test source or transfer truth was read.
- The census read only counters, CRCs and clear mode bytes from the March transfer dumps, and reports them separately.
- Group 43752489, and several role-0 test groups, come from the TEST captures. TEST is spent (amendment 1), so
  everything here is development evidence, not a held-out result.
