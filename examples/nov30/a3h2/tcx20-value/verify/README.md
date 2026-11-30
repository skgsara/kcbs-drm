# Adversarial verification: TCX20 value study (`work/a3h2/tcx20-value`)

Verifier pass, 2026-11-30. Written only under `work/a3h2/tcx20-value/verify/`; the study's files were not modified
(all runs with `PYTHONDONTWRITEBYTECODE=1` and `sys.dont_write_bytecode`; the study's `cache/` still holds 38 files and
`scripts/` has no `__pycache__`; `git status` is clean). Every number below comes from a JSON receipt in `verify/results/`.

## Verdict: partly confirmed

The numbers hold. Every key number recomputes exactly from the study's rows. A new-seed rerun of the central
conditions reproduces them. Its deterministic decodes are bit-identical, and the broadcast arms rebuild bit-for-bit.
No unlabelled oracle leakage was found, and the timeline shows no contamination between tuning and evaluation. Five
statements overreach their receipts:

1. **"A random j9 costs 59% of the gain" is misattributed.** `tcx_j9j10rand` randomizes j9 and j10 together. A random
   j9 adds a median **39.7%** of the gain (20.6 points) on top of a random j10's 20%. In `vibeace` it adds 20%
   (`j9_increment.json`). Where the gate leaves j9 open, a gate-passing j9 adds a median 3.5%.
2. **The HQ comparison mixes output modes.** "HQ 1–4%" is the HQ frame-level gate-class fill
   (`examples/nov30/a3h/a1-value/verify/report.md`). Under whole-role output, HQ's fill cost was 2.8–8.3% of the gain.
   TCX20's 16% whole-role cost is still about 2–6× that, so the qualitative point stands.
3. **"21–27% on escape-LSB-heavy content" generalizes from one source (`vibeace`).** In Q4 units, escape-LSB share
   does not predict the j10 cost across streams:
   - `vibeace` (50% share) has EQ-T 16.3, the syn-dev median (14.9 with denser calibration);
   - `nov27` (10%) is the highest at 32.4;
   - the 3205 capture (60%) is inside the syn-dev range.

   Within `vibeace`, though, the mechanism is real. The wrong j10 values that change |x| make up 42% of the wrong frames
   but carry 9.5 of the 13.4 cost points. Frames where j10 leaves |x| unchanged cost 6.0 points per 1,000 wrong frames,
   against 18.5 for frames where it changes |x| (`rerun_analysis.json → mechanism_split`).
4. **"In every stream, about twice the damage" is confirmed as a within-frame effect, but not in every stream.** I paired
   the same frame across the 5 draws. Draws where |x| changes do 2.0–2.8× the damage, a difference of 2.8–3.8 dB with the
   CI above 0, in each of the 7 streams I tested (`perframe_check.json`). In `brahms` the |x|-changed stratum has
   about one frame per draw.
5. **Sealed-data hygiene.** The disclosed `find ... contrib -newer protocol.md` walk stat-ed the March dump(s) and the
   TEST files. The hard rule forbids stat-ing sealed data, so this is a metadata-only violation. It was disclosed honestly,
   and no content was read. The code itself reads only the five DEV files, once each.

## What was checked

| Check | Result | Receipt |
|---|---|---|
| Recompute every key number from `rows_main_eval.json`, `rows_q4_*.json`, `plan_eval.json` with independent code | all match (gain 52.61, 48.85–58.34, nov27 27.03; tcx_exact_conceal 11.90 / 6.33–17.57 / 38.33; tcx_role_k5 1.31 / 0–5.05 / 27.99; tcxhq 0–0.79 / 2.75; r1 gain 12.28 (7.71–14.69), 15.15; j10 shares 19.8% / 16.3% / 14.0%; j9j10 gate 22.3% / 21.3%; vibeace 13.43 pts 27.2%, 13.21 pts 20.9%; pooled TCX20 81.6%; j10 pinned 0/1404, CP upper 0.26%; j9 1432/2106; Q4 21.06 / 6.21, ESR 18.03 / 12.16, syn-dev median 16.70, range 13.0–32.4; D3 counts) | `recompute.json` |
| Independent block bootstrap (new seed, blocks only) | nov27 gain [20.6, 34.1] (study [20.6, 33.9]); vibeace j10 share [25.1, 29.3]% (study [24, 30]) | `recompute.json` |
| Gate classes re-enumerated with the probe (vibeace, nov27, brahms; all 255 XORs) | 0 role-groups differ from the plan; j10 pinned 0/210; every study gate draw lies inside its class; mode byte FC–FF equals probe kind 1 | `gate_check.json` |
| Current `plan.py` (modified 45 s after the eval plan run started) reproduces the cached plan | 21/21 arrays identical (nov27, brahms) | `plan_repro.json` |
| Deterministic conditions rebuilt independently (conceal, tcx_exact_conceal, tcx_role_k5, r1_tcx_exact_conceal), 9 sources | metrics identical (max diff 0.0); K5 and TCX20 selection identical | `rerun_analysis.json` |
| NEW-seed fills (3 draws, 9 sources): j10 gate / random, whole-role j10 random, role-1 j10 random | median cost shares 19.9% / 20.1% / 16.5% / 14.3% (study 19.8 / 20.0 / 16.4 / 14.0); vibeace highest in every case; D3 counts unchanged (7/9 frame level, 8/9 whole role) | `rerun_analysis.json → main_under_calibrations.A1` |
| NEW-seed, denser calibration (adds 15, 20, 35, 60, 65, 70%) | conceal median 64.2 → 66.9 (coarse 50–75% region); gain 52.6 → 55.1 (nov27 27.0 → 29.6); j10 share 19.2% (frame), 16.1% (whole role) | same, `.new` / `.pooled` |
| Q4 broadcast rebuild: study J10g draw 0, C_25 seed 0, C_5 seed 0 | bit-identical metrics (diff 0.0) | `rerun_analysis.json → q4` |
| Q4 NEW-seed J10r and denser EQ-T curve | 3205: 21.1 (study curve) / 21.0 (with C_15, C_20); 6140: 6.0 / 5.1 (C_2 and C_5 vary 2.2–4.1 dB across seeds: ill-conditioned, as disclosed); syn-dev augmented median 16.0, range 12.7–31.4; D4b stays "mixed" | `rerun_analysis.json → q4_D4b_augmented_lsd` |
| Mechanism split in the harness (study's j10 draws restricted to frames where |x| is unchanged / changed) | see item 3 above; wjs-13: |x|-changed frames 1.2%, cost almost all from unchanged frames | `rerun_analysis.json → mechanism_split` |
| Timeline (mtimes) | protocol 19:13:22; analysis scripts ≤ 19:19:30; first eval decode about 19:24; no amendment; `tables.py` (19:36) only formats | `stat` (study files only) |
| Sealed / TEST compliance (code) | no sealed or TEST path in any study script; `broadcast_prep.py` reads a hard-coded DEV list; `capture_file_reads` = 1 per file; imports (`pair_analyze`, `evs_candidates`, `tcxprobe`, `steady`) do no file I/O at import; every `__pycache__` outside the study predates the protocol | grep and stat |

## Oracle and leakage review

- Exact commits, gate classes with every other byte true, and the truth fallback when the gate pins j9 are all
  labelled ORACLE. The fallback is realizable once j0..j8 are exact. The tests ignore j10 (98.6% of random j10 values
  pass the gate).
- TCX20/HQ selection and K5/HQ eligibility come from clear mode bytes, so they are blind; I verified this independently.
- Tuning source `wjs-01` is a separate track (same album, disclosed). D1–D5 contain no tuned thresholds.
- Lax rule: D4a ("EQ-T < 100%") matches A1's "guess acceptable" definition (beats concealment), but the J10 values
  (6–21%) are far from it. Treat it as a weak test. It is not vacuous: random j9 exceeds 100% on ESR in syn-dev.

## Limits of this verification

- Q4 strata were checked on 7 of the 12 streams.
- The mechanism split covers 2 sources.
- The new-seed fills used 3 draws (the study used 5).
- The denser calibration is 3 seeds per new level.
- No listening test.
- No false-accept pricing (outside this study's scope too).

## Data read by the verifier

- No capture or key file was opened, listed, stat-ed or hashed by the verifier. No path under `work/benchmark/`,
  no syn-test file and no March dump was touched. No `find` was run over `contrib/` or `examples/`.
- DEV broadcast data were used only through the study's derived `cache/bcast_*.npz`, by `rerun.py --part q4bc`
  (each worker process loads it once) and `perframe_check.py`.
- Syn-dev streams: `work/phase1/streams/{eval,prior}` (9 eval music sources).

## Reproduce

```bash
export PYTHONDONTWRITEBYTECODE=1
V=work/a3h2/tcx20-value/verify
python3 $V/recompute.py; python3 $V/gate_check.py; python3 $V/perframe_check.py; python3 $V/j9_increment.py
for p in main mech q4syn q4bc; do python3 $V/rerun.py --part $p; done   # ~11 min, 2 workers, 561 decodes
python3 $V/analyze_rerun.py; python3 $V/plan_repro.py
```

## Files

| File | Content |
|---|---|
| `recompute.py` | independent recompute of key numbers and a new-seed block bootstrap → `results/recompute.json` |
| `gate_check.py` | probe re-enumeration of the j9/j10 gate classes → `results/gate_check.json` |
| `plan_repro.py` | current `plan.py` against the cached plan → `results/plan_repro.json` |
| `rerun.py`, `analyze_rerun.py` | new-seed decodes (main, mechanism split, Q4 syn-dev and broadcast) → `results/rerun_*.json`, `results/rerun_analysis.json` |
| `perframe_check.py` | within-frame test of the per-frame claim → `results/perframe_check.json` |
| `j9_increment.py` | j9 share separated from the j9+j10 random fill → `results/j9_increment.json` |
