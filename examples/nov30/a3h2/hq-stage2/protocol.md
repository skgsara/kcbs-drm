# Protocol: A3.H Stage-2 replacement, condition B (role 1) — frozen before the evaluation split

Written 2026-11-30 (about 20:36 UTC) after the tuning-split Stage-2 comparison (`results/stage2_tuning.jsonl`,
`results/stage2_d2_tuning.jsonl`, `results/stage2_tuning_summary.json`), while the tuning end-to-end runs that
calibrate the floor were running, and **before any evaluation-split role was run**. The floor value is computed by
the rule below from the tuning runs only and recorded in `results/floor.json` before the evaluation runs start.
Nothing below may change after the evaluation runs start; if it does, both versions are reported.

## Data and split (by source)

- Cases: the role-1 cases of `work/a3h/beam/results/cases.{npz,json}` (syn-dev, stock EVS_cod 13.2 kbps SWB,
  random masks seed 3301; a case is a (group, role 1) pair with at least 5 scored cycles, judged blind from the
  clear mode bytes and the text-known role 0).
- **Tuning / calibration:** sources `prior/*` (wjs-01, wjs-04, wjs-07, wjs-10, wjs-13). Tuning roles used:
  267, 312, 124, 235, 147, 127, 188, 222, 286, 112, 141, 245, 302, 309 (null control on the first 5).
- **Evaluation:** sources `eval/*` (nov27-programme, wangjaesan-02-seashore, librosa-brahms, librosa-vibeace,
  librosa-fishin). No source is in both splits.
- **Evaluation roles:** the first 14 ids of `common.role1_ids('evaluation')` (seed 4242, round-robin over the
  five sources): 83, 106, 80, 22, 63, 103, 109, 74, 15, 57, 97, 75, 12, 59. All LR-frame counts are kept; results
  are also shown by LR-frame count (5–8 vs at least 9) as a secondary, descriptive split. **Null control** on the
  first 7: 83, 106, 80, 22, 63, 103, 109. (Fewer than the 40 evaluation roles because of the 2-hour budget.)

## Condition B (what the pipeline may use)

Role 1; j0..j4 from the text side channel; role 0 plaintext from the text key, decoded LIGHT from reset, as the
reference; decoder context from role 0. Hidden: j5..j10. The true mask is used only to score outcomes.

## Frozen pipeline

1. **Stage 2 = `d2` (fully deferred: every byte is decided one byte late).** Scores are the beam study's Stage-2
   score: the mean over the role's scored frames of the masked smooth3 cosine to role 0 on bins determined by bits
   < H (`a3hlib.det_cont`, computed bit-identically by the enum probe), written S_H.
   - S176 over **all 65,536** (j5, j6); keep the top **B6 = 4096** (seeded hash tie-break, seed 7919·id).
   - S200 over all 256 j7 children of each kept pair (1,048,576 prefixes). Rank the kept (j5, j6) by
     **max over j7 of S200**; keep the top **P = 16**.
   - S224 over all 256 × 256 (j7, j8) children of each of the 16 pairs. Rank the 4,096 prefixes (j5, j6, j7) by
     **max over j8 of S224** (hash tie-break).
   - Hand the top **N = 16** prefixes to Stage 4.
2. **Stage 4 (unchanged logic; the gate runs in the enum probe).** For each handed-on prefix: exhaustive
   (j8, j9, and the j10 bits before the role's largest TCQ block end; all 8 bits if a TCQ block starts after bit
   200); canonical TCQ termination on every LR frame (0xF8..0xFB) as the only hard gate; survivors merged into
   classes of identical final pulses over all LR frames.
3. **Decision.** Select the class with the highest prev (cross-role continuity to role 0). Accept only if the same
   class has the strictly highest self (same-role continuity between consecutive stationary 0xF8 cycles) **and**
   its prev is at least the absolute **floor**; otherwise abstain. No class, or no self pair: abstain.
4. **Floor rule (calibrated on tuning only).** floor = 95th percentile (numpy, linear) of W, where W holds the
   selected class's prev in every tuning pool that does not contain the truth prefix: truth-prefix-removed pools,
   pools whose Stage 2 did not hand the truth on, and null-reference runs (`summarize_e2e.py calibrate`).

Why these choices (tuning only): on the 14 tuning roles, truth survival to Stage-4 entry at N = 1/2/4/8/16 was
6/8/10/11/13 for `d2`, against 0/3/4/5/6 for the baseline byte-wise beam (control) and 6/9/10/11/11 for `d224`
(`results/stage2_tuning_summary.json`). The one `d2` loss is at the S176 cut (truth pair ranked 6,446th). The fast
Stage 4 (about 6 s per prefix per process, `results/stage4_equiv.json`) makes N = 16 affordable.

## Outcomes and controls (evaluation)

- Per role: **exact** (accepted class equals the truth on every enumerated bit, i.e. up to the fine-gain bits of
  j10), **wrong accept**, **abstain**. Primary: with the floor. Secondary: without the floor.
- **Truth-prefix-removed pools:** the same decision with every survivor of the true prefix removed (only for roles
  where Stage 2 handed the truth on). Any accept is wrong. Roles where Stage 2 did not hand the truth on are
  prefix-absent decisions already, and any accept there is wrong.
- **Null control:** the same pipeline with role 0 of another group from another source as the reference
  (`pipeline.pick_null_ref`, reset context). Any accept counts against the method (an accept of the true key
  under a wrong reference would be luck, and is reported separately).
- Small-sample uncertainty: 95% Clopper-Pearson upper bounds.
- Stage-2 survival on the evaluation roles is reported as measured (truth rank in the d2 list).

## Addendum A (21:06 UTC, after the tuning runs, before any evaluation run)

- **Floor value** (rule above, tuning only): **0.85152** (`results/floor.json`, n_W = 19). On tuning it would
  have removed 1 of the 2 exact accepts.
- **Secondary accept rule, registered now from tuning only:** `top100` — accept only if the prev-selected class has
  the strictly highest self among the **100 classes with the highest prev** (instead of among all classes), with
  and without the floor. Reason (tuning, `results/rule_variants_tuning.json`): with 16 prefixes the pools hold
  1,158–269,030 classes, and among that many wrong classes some beat the truth on self by chance. On the 14 tuning
  roles without the floor: `all` (primary) 2 exact / 0 wrong; `prefix` 4 / 0; `top10` 9 / 0 but 1 wrong accept in
  13 truth-removed pools; `top100` 6 / 0 and 0 of 13 removed pools. `top100` is chosen as the secondary rule;
  four variants were compared on the same 14 roles, so its tuning figures are optimistic. It is computed offline
  from the stored pools (`scripts/rule_variants.py`), with no new decoding.
- The primary rule stays as frozen above (self strictly highest among all classes, plus the floor).
