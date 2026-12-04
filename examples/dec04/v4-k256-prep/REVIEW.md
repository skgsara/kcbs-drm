# Review of the v4-k256-prep round: what was changed, what was rejected

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.** Development data only.

One adversarial critic reviewed the four role reports (`dev-k256/`, `lsf-identical/`, `role3-calib/`, `power/`)
against `PLAN.md`. Before anything was applied, each finding was checked again with separate code in `review/`:
- **Accepted:** applied in `README.md` (and in `protocol-draft.md` where relevant).
- **Partly accepted:** what was applied, and what was not and why.
- **Rejected:** why.

The role reports themselves were not edited:
- the reports and code of lines D and C and of the lsf-identical role were committed by earlier WIP
  snapshots, so they are tracked, and the synthesis changes no tracked file;
- the power role's files (`power/`) belong to that role.

Where a report is out of date, `README.md` carries the current value, and this file says which text it
replaces.

**The checks** (light: no decoder, each under 60 s of CPU, `nice -n 19`, one BLAS thread; results in
`review/results.json`):
- `review/v1_ties.py`: line D's D5 tie decodes and the scoring of the DEV A, B and C64 picks.
- `review/v2_roles.py`: C256 against v3 at K=32, fixed and lost by role, recomputed from the raw `y_F` arrays
  with D8's weights, together with the pick margins. It is compared record by record with line C's `picks.npz`:
  1,475 of 1,475 agree.
- `review/v3_power.py`: job P with line C's f_C and l_C. It runs `power.py`'s own `power()` with `--calib` and
  writes to `work/v4-k256-prep/synth/power-calib/`; the power role's files are left unchanged.
- `review/v4_gate.py`: a descriptive comparison of three gates on the truth-deleted nulls.

## Must-fix

- **M1, state the round outcome: STOP by G2. Accepted, except for one point.**
  - **Checked:**
    - Role 2 under C256 has 3 fixed and 5 lost against v3 at K=32. The losses are vb05 gids 84, 95 and 190
      and am02 gids 6 and 31, all with the truth at table rank 0. This equals line C's report.
    - The fixup groups are vb05 95 and 190 and am02 6 and 31.
    - Role 3 has 7 fixed and 1 lost; the role-1 proxy has 10 fixed and 9 lost.
    - B256: role 3 7/0, role 2 3/1.
    - The smallest gap between the top two C256 utilities, over all 1,475 synthetic records, is 5.7e−3
      (am02 gid 60, role 1).
    - A refit that differs only at rounding level changes utilities by at most about 1e−5. This loose bound
      uses |F| ≤ 3,036, weights changed by ≤ 1e−10 relative, and the pair feature changed by ≤ 5.6e−9
      relative. The critic's "about 1e−6" is tighter, and either value is far below the margin.
    - So the G2 failure does not depend on the BLAS issue.
  - **Applied:**
    - The README opens with STOP (G2).
    - Line D's D7/D8 failure is listed as a separate, configuration-caused stop of line D.
    - (b256), (c256), (d256), G3 and G4 are marked "not evaluated; cannot change the outcome".
    - The README says that every reading of section 9's regression clause gives STOP:
      - if the D7/D8 failure counts as unexplained, the clause itself stops the round;
      - if the thread-count diagnosis counts as a non-numerical cause, the criteria are read, and G2 fails.
  - **Partly rejected, "do not write a v4-K256 protocol draft":** the synthesis role was asked for a
    `protocol-draft.md`.
    - The file exists, but it is **not** a v4-K256 proposal. It is a template that a later v4 round
      would fill in.
    - Its header says that the K=256 line has ended, and that C256 at K=256 is not proposed for
      registration.
    - Where it gives K=256 values, they are labelled as measured values, not as the protocol's settings.
    - Section 9's PROCEED clause, the only one that writes a v4-K256 draft, is not invoked.

- **M2, the lsf-identical role's "biggest risk" no longer applies. Accepted.**
  - **Checked:**
    - D5 decoded 47 tie roles (14 + 33) with 7 keys each, 329 keys in all.
    - A key is PCM-identical to the truth exactly when it differs by XOR 1. This holds for 47 of 47 roles.
    - Every key is LSF-equal on every frame, and every tie role is INACTIVE-only.
    - The 282 keys that are not PCM-identical have SNR 11.9–63.0 dB, differ on 35–59 of the 60 frames, and
      have a maximum absolute sample difference of 7–1,140.
    - The 30 LSF-equivalent wrong picks of A, B and C64 are XOR 2, 4 or 6 (13 / 12 / 5), and none is
      PCM-identical. Their SNR is 11.9–41.8 dB, median 17.4 dB.
    - So, on DEV, audio-identical scoring equals exact scoring for A, B and C64:
      - band threshold 0.7 and policy solver_p_g;
      - correct among rejected at 0.7: 0.286, 0.276 and 0.300.
    - K=64 dry run with C64: (c) +0.025 (passes); (d) 0.563 against A's Wilson upper bound of 0.627 (passes).
  - **Applied:**
    - The README gives these values in place of `lsf-identical/NOTES.md`'s "pending, bounded between 0.7
      and 0.0" and its item 4, the "biggest risk". That file is tracked and was not edited, so the README
      supersedes those two passages.
    - It says LSF-equivalent scoring is not justified for the listening rules: 6 of the 7 tie keys change
      the audio.
    - It says the C256 picks on DEV are still unmeasured.
  - **Added beyond the finding:**
    - In all 47 roles, XOR 2k and 2k+1 decode alike (same SNR, same differing frames, same maximum
      difference). Each 8-key class is therefore 4 audio classes of 2 keys.
    - The lsf-identical report's pointer predicted that the lowest bit of k1 changes a decoded flag.
      Instead, the lowest bit is the one that leaves the PCM unchanged on these roles. The README says
      the pointer did not predict the audio.

- **M3, the power role's provisional framing is out of date. Accepted, with one number corrected.**
  - **Checked** (`review/v3_power.py`, which runs `power.py`'s `power()` with `--calib`):
    - p_f = 0.00713 and p_l = 0.002037.
    - Exact power is 0.061 / 0.258 / 0.439 / 0.592 / 0.706 / 0.792 / 0.858 at 1–7 sets, so N80 = 7 and
      the framing is non-inferiority with the +0.003 eSTOI prize.
    - The cost at N80 is 50.6 h of CPU.
    - (v) with C5d's per-block SD of 0.0100 needs 87.3 blocks, rounded up to 88, which is 2 sets. vb05's own
      SD (0.0112) would need 3.
  - **Corrected:** the critic's NI (i) values, "about 0.64 at 1 set and 0.91 at 2", come from a normal
    approximation. `power.py`'s exact bootstrap enumeration gives **0.74 at 1 set and 0.92 at 2**. The README
    uses the exact values.
  - **Added:** the joint pass probability of NI (i), (ii) and (v), if K=256 helps as designed. It uses
    C5d's SD and treats the three criteria as independent (descriptive): 0.16 / 0.51 / 0.78 / 0.90 at 1–4
    sets. If the true eSTOI gain equals C5d's +0.0011, (v) passes with probability 0.18 at 2 sets, 0.32 at 4
    and 0.51 at 7.
  - **Applied:** all of this is in the README, marked as moot under STOP. `power/NOTES.md`,
    `power/results.json` and `work/v4-k256-prep/power/` were not rerun in place; the calibrated run is in
    `work/v4-k256-prep/synth/power-calib/`.

## Should-fix

- **S1, line C used D8's model after D8 failed its check. Accepted.** The README lists it as a round deviation
  for the owner to ratify, with the margin evidence:
  - smallest utility gap 5.7e−3, against at most about 1e−5 of movement;
  - line C's integrated check: 0 pick changes in 104 records.
- **S2, line D's Options 1 and 2 cannot change the outcome. Accepted.**
  - Neither option was run. C256's DEV top-1 was not computed here either.
  - If DEV K=256 figures are wanted for the record, the README recommends Option 1, labelled descriptive.
    It should run outside the streams-probe recording window: `start_probe.sh 19:59:30 22:30` was running
    when this was written.
  - The planning defect is recorded: the one-thread prefix made the plan's own bit-identity checks
    unsatisfiable against reference artefacts fitted with 4 threads.
- **S3, "proxy usable" needs qualifying. Accepted.**
  - **Checked:**
    - The 10 role-1 fixes and the 7 role-3 fixes fall on different groups, and so do the 9 role-1 losses and
      the 1 role-3 loss.
    - Entering roles: 3.9% for the proxy against 1.8% for role 3. Conversion: 0.47 against 0.78.
      Disturbance: 0.019 against 0.002.
    - U1 fails for v3 at K=64: 0.0101 > 0.0041 + 0.005.
  - The README calls it "usable by the plan's rule, but weak evidence about role 3".
- **S4, head off a switch to B256 after the result. Accepted.**
  - B256 passes G2 (3/1) and has role 3 at 7/0 (two-sided p 0.016).
  - The README and the protocol template say that a B256-based v4 needs a new round, with rules fixed
    before measurement and new data.

## Nits

All five are accepted and listed in the README's deviations.
- **N1, line C's light tests as a fourth workflow process.** At 17:36–17:41 and at 18:00 they ran while two
  line-D jobs and C1 were running. They used under 30 s of CPU and no decoder.
- **N2, D7 ran to completion.** It ran for about 11 minutes after D8 failed. This was disclosed.
- **N3, `grep -ril librivox` before the go-ahead.** The power role counted the matching files under
  `examples/`, `docs/` and `scripts/` before the owner's go-ahead. It built no exclusion list and downloaded
  nothing.
- **N4, the plan's repository-root grep.** The disclosure cannot say whether any `*.md` file under the
  forbidden directories was opened by the search. This review did not try to find out, because doing so
  would mean listing those directories.
- **N5, context for G2.** 4 of the 5 role-2 losses have C256 confidence 0.49–0.63 and would be rejected at
  0.7. The README gives this as context only; G2 is a fixed point-estimate rule and stays failed.

## Small corrections to the role reports, found while checking

- **Earliest output.** The critic gives 17:10:51. That is the creation time of the output directory. The
  earliest output file is from 17:13:10 (line D's driver pid file). Both are after PLAN.md's commit at
  17:07:57.
- **Rounding.** Line C reports the interval of Δ_r1 − Δ_3 as [−0.0306, +0.0101]; the critic gives
  [−0.0305, +0.0101]. The bootstrap draws are the same, so the difference is rounding. The README uses line C's
  value.
