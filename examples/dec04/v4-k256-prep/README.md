# v4-k256-prep: the five prerequisites for a K=256 v4 (development round)

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.** This note describes a development round. It
> freezes no listener, registers no test and authorises no download. The frozen v3 listener and every registered
> result stay as they are.

**Outcome: STOP. The K=256 line ends.**
- Under `PLAN.md` section 9, any failed synthetic guard is a STOP. Guard G2 fails: under C256, role 2 has
  3 fixed and 5 lost against v3 at K=32.
- This does not depend on line D, which stopped on a regression check. It also does not depend on the
  criteria that were not evaluated: (b256), (c256), (d256), G3 and G4.
- Whichever way section 9's regression clause is read, the outcome is STOP:
  - if line D's D7/D8 failure counts as unexplained, the clause itself stops the round;
  - if the thread-count diagnosis counts as a non-numerical cause, the criteria are read, and G2 fails.

The round followed `PLAN.md` (commit 19e222b, made before any output; not changed since). Four roles measured:
- line D (`dev-k256/`): the DEV proxy at K=256;
- `lsf-identical/`: scoring of LSF-identical keys;
- line C (`role3-calib/`): calibrating the proxy against role 3;
- `power/`: the powered rule and the selection rule.

An adversarial critic then recomputed the decision figures, and each of its findings was checked again with
separate code in `review/`. `REVIEW.md` lists what was changed and what was rejected. The DRAFT template for a
later v4 protocol is `protocol-draft.md`.

## Scope and data rules followed

- **Data used, all spent or development:**
  - the two DEV captures (`work/devsets/dev1246.npz`, `dev0448.npz`, `devvals.npz`);
  - the synthetic sets vb05 and am02 (`work/syn/`, groups 0–249);
  - the K=64 round's outputs in `work/v4-k64/`.
- **Not opened:**
  - nothing under `contrib/kcbsdrm/reference/` or `contrib/kcbsdrm/keys/`;
  - no session E, November 27/28 or `work/cap-dec03` recording.
  - Nothing was downloaded.
  - One breach happened while the plan was being written, before any job ran: a recursive search from the
    repository root (disclosed in PLAN.md section 12).
- **Changed:** only `examples/dec04/v4-k256-prep/` and `work/v4-k256-prep/`.
  - This round changed no file under `examples/dec03/` or `scripts/`, and no MANIFEST-pinned file.
  - `examples/dec03/capture/results.md` did change, in the parent session's docs commit c24b9f8.
  - The synthesis edited no tracked file. It added `README.md`, `REVIEW.md`, `protocol-draft.md` and
    `review/`.
- **Compute:** every queue job ran under `nice -n 19` with one BLAS thread.
  - Line D used at most 2 jobs at once, line C at most 1.
  - CPU: line D 2.12 h, line C 1.42 h. Each light job (job P, the lsf-identical role, the critic, the review
    checks) used under 60 s of CPU.

## Verdict per prerequisite

1. **Prerequisite 1, the DEV proxy at K=256: not met.**
   - The K=256 searches ran and passed every check: 490 normal and 490 truth-deleted roles. Their emulated
     K=64 outputs are byte-identical to the K=64 round's.
   - The K=256 refit (D8) and the fold features (D7) failed their bit-identity checks. The cause is the
     plan's one-thread BLAS prefix: it changes rounding against reference models that were fitted with 4
     threads.
   - D6, D9 and R did not run. So (b256), (c256), (d256), the K=256 threshold, the policy and the
     truth-deleted acceptance were not evaluated.
2. **Prerequisite 2, scoring of LSF-identical keys: met.**
   - Each of the 47 DEV tie classes has 8 keys. Only the truth's lowest-bit partner (XOR 1) decodes to the
     same PCM. The other six change the audio (SNR 11.9–63.0 dB).
   - None of the 30 LSF-equivalent wrong picks of A, B or C64 is PCM-identical. Audio-identical scoring
     therefore equals exact scoring on these picks: band threshold 0.7, policy solver_p_g.
   - Convention: exact scoring for key recovery, audio-identical scoring for listening. LSF-equivalent
     scoring is not used for listening.
   - C256's DEV picks were not measured.
3. **Prerequisite 3, calibrating the DEV proxy against role 3: partly met.**
   - On the same synthetic audio, C256 at K=256 minus v3 at K=32 is +0.0020 (10/9) for the role-1 proxy and
     +0.0122 (7/1) for role 3. So U1 and U2 hold, and the proxy is "usable" by the plan's rule.
   - The evidence is weak:
     - the two roles change on different groups;
     - the proxy churns 2–9 times as much as role 3;
     - the rule fails for v3 at K=64;
     - the comparison of the proxy on real and synthetic audio needs D9.
   - Guard G2 fails: role 2 has 3 fixed and 5 lost, and all 5 losses have the truth at table rank 0.
4. **Prerequisite 4, a powered rule: partly met.**
   - The method was fixed before any result and computed exactly.
   - With f_C = 7 and l_C = 1, N80 = 7 fresh sets, so the rule is non-inferiority with the +0.003 eSTOI
     prize.
   - Sizing by the prize alone gives 2 sets. A K=256 that helps as designed would then pass all its
     criteria only about half the time (0.51; 0.90 at 4 sets).
   - The DEV criterion (b256) has power of at most 0.79 on the 490 existing roles.
5. **Prerequisite 5, fresh held-out data: partly met (a written rule only, as planned).**
   - A selection rule is written for fresh synthetic sets: Korean LibriVox readers not named in the
     repository, fixed seeds, the SWB usability check, and VOA to make up any shortfall.
   - A rule for a prospective capture is written too.
   - Nothing was downloaded or recorded.

## Round outcome under PLAN.md section 9

| rule | value | status |
|---|---|---|
| (b256) DEV top-1, C256 − A, exact and audio lower bounds > 0 | needs D9 | not evaluated; cannot change the outcome |
| (c256-DEV) correct among accepted at C256's threshold − A's at 0.7 ≥ 0 | needs D9 | not evaluated; cannot change the outcome |
| (d256-DEV) truth-deleted acceptance at C256's threshold | needs D9 | not evaluated; cannot change the outcome |
| G1: Δ_3 ≥ 0 | +0.0122 | pass |
| **G2: role 2, C256 fixed ≥ lost** | **3 < 5** | **FAIL** |
| G3: role-3 correct among accepted at the DEV threshold | needs D9 | not evaluated (at 0.7, descriptive: +0.0123) |
| G4: td3 and td2 acceptance at the DEV threshold | needs D9 | not evaluated (at 0.7, descriptive: all four null runs satisfy it) |
| calibration usable (U1 and U2) | 0.0020 ≤ 0.0172; Δ_3 > 0 | met, with weak evidence |
| regression checks | D7 and D8 failed, configuration cause | line D stopped |

**Robustness of G2.**
- The smallest gap between the top two C256 utilities, over all 1,475 synthetic records, is 5.7e−3.
- A refit that differs only at rounding level, as a 4-thread D8 would, moves utilities by at most about 1e−5.
- Line C's integrated check found 0 pick changes in 104 records.
- So a rerun of D8 with 4 threads cannot change a G2 pick.

**Context, not a change to the rule.**
- 4 of the 5 role-2 losses have C256 confidence 0.49–0.63, so they would be rejected at 0.7.
- The same rank-0 symptom appeared when the K=64 refit was applied at K=256 (vb05 84 and 95, am02 31). Two
  refits on long lists both show it.

## Key numbers

### Prerequisite 1: the DEV proxy (line D, `dev-k256/NOTES.md`)

- **Pilot and searches:**
  - D0: 5.02 s of CPU per role at K=256.
  - D1–D4: 490 normal and 490 truth-deleted roles, 1.38 h of CPU in total.
  - All four emulated K=64 candidate pickles are byte-identical to the K=64 round's.
- **DEV truth in the table's top 32 / 64 / 128 / 256:** 462 / 470 / 475 / 478 of 490.
  - At most 16 roles can gain a listed truth from K=32 to K=256, 8 of them beyond K=64.
  - Those 8 have ranks 87, 88, 93, 105, 126, 183, 218 and 240.
- **Truth-deleted K=256 runs:** no pick equals the truth, and every removed key decodes to the truth's LSF
  vectors.
- **D8 refit:**
  - weights: table 0.1022, prior 0.9148, pair 0.3912, nber −0.0052, ninv −2.6069;
  - v3's weights: 0.0908, 0.8913, 0.3090, −0.0048, −2.5325;
  - the static density is bit-equal to v3's; the pair densities differ at rounding level (weights ≤ 5.6e−14).
- **D7 against the K=64 round:**
  - six of the seven feature columns are bit-identical; `pair` differs by at most 5.6e−9 relative;
  - on the measured fold, A and C64 give identical picks, top-1 (246/293 each), thresholds (0.7) and
    truth-deleted acceptance (175 and 164 of 293).
- **The (b256) power that line D's run could have had:** 0.79 at 17 fixed / 4 lost, the most K=256 can add
  if no listed truth is lost; 0.52 at 13/4.

### Prerequisite 2: scoring of LSF-identical keys (D5, `lsf-identical/NOTES.md`, review)

This replaces two passages of `lsf-identical/NOTES.md`, written before D5 existed: "audio-identical: pending,
between 0.7 and 0.0", and item 4 of its answer, the risk that the audio-identical threshold would fall and fail
(d256).

- **The tie roles.**
  - There are 47 tie roles (dev1246 14, dev0448 33), each with 7 keys LSF-equivalent to the truth: 329 keys.
  - Each key is LSF-equal on every frame of the group, and every tie role is INACTIVE-only.
  - The keys differ from the truth in the low 3 bits of k1.
- **Audio.**
  - The XOR-1 key is PCM-identical to the truth in 47 of 47 roles.
  - The other 282 keys have SNR 11.9–63.0 dB against the truth, differ on 35–59 of the 60 frames, and have a
    maximum sample difference of 7–1,140.
  - XOR 2k and 2k+1 decode alike in every role, so each class is 4 audio classes of 2 keys.
  - The repository pointer cited in the lsf-identical report (the lowest bit as a decoded flag) did not
    predict this: here the lowest bit is the one that leaves the PCM unchanged.
- **The DEV picks.**
  - The 30 LSF-equivalent wrong picks are the same in A, B and C64. They are XOR 2 / 4 / 6 (13 / 12 / 5),
    with SNR 11.9–41.8 dB (median 17.4). None is PCM-identical.

DEV listening rules by scoring convention (490 roles):

| variant | exact | audio-identical | LSF-equivalent |
|---|---|---|---|
| A (K=32) | 0.7, solver_p_g (correct among rejected 0.286) | same as exact | 0.0, accept all (td acceptance 1.000) |
| B (K=64) | 0.7, solver_p_g (0.276) | same as exact | 0.0, accept all |
| C64 (K=64) | 0.7, solver_p_g (0.300) | same as exact | 0.0, accept all |

- **K=64 dry run of section 4's rules, with C64 standing in for C256 (audio-identical scoring):**
  - (b) fails: lower bound −0.0041;
  - (c) passes: +0.025;
  - (d) passes: 0.563 against A's Wilson upper bound of 0.627; paired −0.020 [−0.055, +0.016].
- **Synthetic picks:** 5 LSF-equivalent wrong picks (am02 gids 17 and 18), of which 1 is PCM-identical. All four
  variants choose them, so no synthetic Δ changes with the convention.

### Prerequisite 3: the proxy against role 3 (line C, `role3-calib/NOTES.md`)

C256 at K=256 minus v3 at K=32, exact-key scoring, paired; stratified group bootstrap, B = 10,000:

| role | records | Δ | fixed / lost | p | vb05 | am02 |
|---|---|---|---|---|---|---|
| proxy, role 1 (synr1) | 493 | +0.0020 [−0.0162, +0.0203] | 10 / 9 | 1.00 | +0.0123 (8/5) | −0.0080 (2/4) |
| role 3 | 491 | +0.0122 [+0.0020, +0.0244] | 7 / 1 | 0.070 | +0.0249 (6/0) | 0.0000 (1/1) |
| role 2 | 491 | −0.0041 [−0.0163, +0.0061] | 3 / 5 | 0.73 | 0.0000 (3/3) | −0.0080 (0/2) |

- **Δ_r1 − Δ_3 = −0.0102 [−0.0306, +0.0101].** For C256 the proxy understated role 3's gain.
- **Mechanism, proxy against role 3:**
  - roles whose truth enters the list: 19 (3.9%) against 9 (1.8%);
  - conversion: 0.47 against 0.78;
  - disturbance: 0.019 against 0.002;
  - the role-1 changes and the role-3 changes fall on different groups.
- **Secondary variants (descriptive):**
  - v3 weights at K=64: Δ_r1 +0.0101 against Δ_3 +0.0041, so U1 is not met.
  - B256 (v3 weights at K=256): role 3 7/0 (+0.0143), role 2 3/1, role 1 9/6. B256 was a reported-only
    variant. A B256-based v4 would need a new round, with rules fixed before measurement and new data.
- **Truth-deleted acceptance at 0.7, pooled:**

  | null | v3 at K=32 | C256 | v1 rule |
  |---|---|---|---|
  | td3 | 0.792 | 0.776 | 0.084 |
  | td2 | 0.752 | 0.754 | 0.081 |

- **eSTOI, C256 at 0.7, solver_p_g minus v3's** (C5d; descriptive, because C5 at the DEV threshold did not
  run):

  | set | difference |
  |---|---|
  | pooled | +0.0011 [−0.0015, +0.0037] |
  | vb05 | +0.0040 [+0.0002, +0.0083] |
  | am02 | −0.0026 [−0.0058, −0.0000] |

  - The per-block SD is 0.0100 (10-group blocks).
- **Checks:**
  - C0–C2, C3 and C4 all pass.
  - C3's exactness check ran 73 integrated one-group C256 runs and compared 104 records: 0 picks differ, and
    utilities agree to 3.3e−11.
  - The review recomputed the C256, B256 and v3 picks from the raw arrays and agrees with line C on 1,475 of
    1,475 records.
- **Role-0 proxy:** a feasibility note only (code reading, no runs). It is feasible with a copied
  `load_groups` mode, a defined fill for role 1's late bytes and a changed initial good mask. About 490 role-0
  DEV roles would be available.

### Prerequisite 4: the powered rule (`power/`, rerun with line C's counts in `review/`)

All of this is moot under STOP.
- **Design rates:** p_f = min(0.00713, 7/491) = 0.00713 and p_l = max(0.00102, 1/491) = 0.00204.
- **Exact power of the pooled one-sided McNemar test, by number of fresh sets:**

  | sets | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
  |---|---|---|---|---|---|---|---|
  | power | 0.061 | 0.258 | 0.439 | 0.592 | 0.706 | 0.792 | 0.858 |

  - So **N80 = 7, and the framing is non-inferiority** with the +0.003 eSTOI prize.
  - `power/NOTES.md`'s "provisionally superiority on 4 sets" used the rates from before f_C and l_C existed,
    and is out of date.
  - One lost role decided the framing: f_C ≥ 4 with l_C = 0 would have given superiority on 4 sets.
- **The non-inferiority criteria at these rates:**
  - (i) top-1 lower bound above −0.005: 0.74 at 1 set, 0.92 at 2 (exact bootstrap enumeration).
  - (v) the prize: with C5d's SD of 0.0100 it needs 88 blocks, i.e. 2 sets (3 sets with vb05's 0.0112).
  - (i), (ii) and (v) together, if K=256 helps as designed (independence approximation, descriptive): 0.16 /
    0.51 / 0.78 / 0.90 at 1 / 2 / 3 / 4 sets. (ii), the 0.005 margin on correct among accepted, is the binding
    criterion.
  - If the true gain equals C5d's +0.0011, (v) passes with probability 0.18 at 2 sets, 0.32 at 4 and 0.51 at 7.
- **The DEV proxy on a prospective capture:**
  - at the K=64 DEV discordance (9/4 per 490), N80 = 2,104 new roles, 4.3 times the existing 490;
  - (b256) on the existing 490 roles: power 0.79 at 17/4, 0.52 at 13/4, 0.20 at 9/4.
- **Cost:** 7.22 h of CPU per fresh 500-group set (normal, td3, td2, eSTOI), so 50.6 h at N80 = 7.

### Prerequisite 5: fresh held-out data (`power/draft-sections.md` B)

- **Source A:** Korean LibriVox readers who appear in no file under `examples/`, `docs/` or `scripts/`.
  - The exclusion list and the catalogue's SHA-256 are committed before any audio download.
  - Readers are taken in project-id, then section order; 120 s per reader from 60 s in; 5 readers per set.
  - Seeds 2026120481 onward. They appear nowhere else in the repository.
  - Each set must pass the SWB usability check (at least 0.9 of words in 0x50–0x9F).
- **Source B, for any shortfall:** VOA Korean briefings by `make_vb05.sh`'s rule, reported separately as well
  as pooled.
- **A prospective capture:** 6140 kHz IQ with 6100 kHz AM, made after a v4 freeze, sized by the DEV-proxy
  N80.
- **Status:** nothing is downloaded until the owner's go-ahead and a v4 freeze.

### The gate's null (descriptive; `review/v4_gate.py`, spent and development data, decides nothing)

Three gates applied to v3's K=32 pick:
- conf: confidence ≥ 0.7, the frozen gate;
- v1: the v1 rule accepts (`analyse.v1_rule_v1pick`);
- both: conf and v1 together.

In each cell: accepted / correct among accepted / share of correct picks kept / truth-deleted acceptance.

| gate | synthetic role 3 (491) | synthetic role 2 (491) | DEV, A (490) |
|---|---|---|---|
| conf | 0.986 / 0.965 / 1.000 / **0.792** | 0.980 / 0.958 / 0.994 / **0.752** | 0.857 / 0.919 / 0.951 / **0.584** |
| v1 | 0.668 / 0.994 / 0.698 / 0.084 | 0.735 / 0.989 / 0.769 / 0.081 | 0.286 / 0.957 / 0.330 / 0.039 |
| both | 0.666 / 0.997 / 0.698 / **0.065** | 0.727 / 0.994 / 0.765 / **0.065** | 0.267 / 0.992 / 0.320 / **0.029** |

- The upper 95% Wilson bounds of "both" on the nulls are 0.091, 0.091 and 0.047.
- **For listening the gate matters little on these sets.** For v3 at K=32, playing every pick (solver_all_p_g)
  scores +0.0031 (vb05) and +0.0000 (am02) eSTOI against solver_p_g at 0.7.
- **For a "key found" claim the gate matters a great deal.** At 0.7, 58–79% of roles whose truth was deleted
  are still accepted.
- **The v1 rule is very strict on real audio:** with it, the gate keeps a third of the correct DEV picks.

## Recommendation

**Do not register a v4 round from K=256.**
- **The fixed rules stop it.** G2 fails. That ends this line, and a re-test would need a new round with its
  own plan.
- **The expected value is small.**
  - Role 3 gains 7 against 1 on spent sets.
  - eSTOI at 0.7 gains +0.0011 [−0.0015, +0.0037], below the +0.003 prize.
  - At the measured rates a superiority test needs 7 fresh sets (about 51 h of CPU). The prize criterion
    passes with probability about 0.3 at 4 sets if the true gain is C5d's.
  - The cost per group is about 2.5 times K=32's.
- **The DEV criterion cannot be powered from the existing captures.**
  - Suppose K=256 converts every truth it newly lists beyond K=64, and the losses stay at 4. That is 17 fixed
    and 4 lost, and (b256) would still have power of only 0.79.
  - A prospective capture would need about 2,100 new DEV-proxy roles.
- **Refits on long lists displace rank-0 truths in role 2.** The K=64 refit at K=256 showed it, and so does the
  K=256 refit. Any later K round should treat this as its own development question first.
- **B256 must not be adopted after the fact.** It looked better (role 3 7/0, role 2 3/1), but it was a
  reported-only variant. Adopting it now would choose a variant by its result.

**The gate for any later v4, whatever its K, should address the null directly.**
- Keep two outputs apart:
  - the listening policy, which decides what is played;
  - a "key recovered" label.
- The listening policy may stay as the band rule and v2's policy rule give it. On these sets, accepting more
  costs little eSTOI.
- The "key recovered" label should use the conjunction **confidence ≥ threshold and the v1 rule**.
  - Its truth-deleted acceptance should be a criterion, not only a reported property. `protocol-draft.md`
    proposes that the upper 95% Wilson bound be at most 0.10 on the pooled fresh-set nulls and on the DEV
    truth-deleted roles.
  - On development data the conjunction has a null acceptance of 3–7%, against 58–79% for 0.7 alone.
  - That ceiling was chosen after seeing these development figures. It needs the owner's decision, and it can
    be confirmed only on fresh data.
  - Its weakness is recall on real audio (32% of correct DEV picks kept).
- A purpose-built truth-presence gate is the better long-term answer, as a separate development question. It
  would be fitted on truth-deleted against normal DEV roles, cross-capture, with null acceptance and recall
  both reported.
- The v3 confidence alone should not be described as evidence that a key was found.

**If DEV K=256 figures are wanted for the record**, line D's Option 1 would produce them. It reruns D8, D7 and
D6 with OpenBLAS's default threads, one job at a time, about 1.2 h of CPU. The results would be descriptive,
and should be produced outside the streams-probe recording window. Option 2 changes checks after they failed,
and is not recommended. Neither option can change the outcome.

## Deviations from PLAN.md (round level, for the owner to ratify)

1. **Line C used D8's model after D8 failed its regression check.** This was decided before any C256 pick
   existed.
   - Section 2 says a line does not work around a failed check, so this is a deviation.
   - It is harmless for every rule value: the margins and line C's integrated check above show it.
2. **Line D stopped on D7 and D8.**
   - The plan's one-thread prefix made its own bit-identity checks unsatisfiable against reference artefacts
     fitted with 4 threads.
   - Future plans should pin the reference thread count, or define decision-level checks in advance.
   - D7 ran for about 11 minutes after D8 failed (disclosed).
3. **C5 as specified did not run.** It needed D9's threshold. C5d ran C256 at 0.7 instead, as a descriptive
   run, and its per-block SD sizes (v) above.
4. **Job P ran before C6.**
   - P's framing was "pending". The review reran `power.py`'s `power()` with line C's counts into
     `work/v4-k256-prep/synth/power-calib/`.
   - The power role's own outputs were not overwritten.
5. **Bootstrap.**
   - `analyse.gboot` is not stratified, although the plan describes it as stratified.
   - Lines D and C used a stratified copy (same B and seed), fixed before any K=256 result.
6. **Process.**
   - **Light tests as a fourth process:** line C's light tests ran as a fourth workflow process at 17:36–17:41
     and at 18:00 (under 30 s of CPU, no decoder).
   - **LibriVox count:** the power role counted the files that mention LibriVox before the owner's go-ahead
     (counting only; no exclusion list built).
   - **Repository-root search:** the plan-writing search from the repository root cannot be shown not to have
     opened a `*.md` file under the forbidden directories. This was not investigated, because doing so would
     mean listing them.
7. **Paths and names.**
   - Outputs are under `work/v4-k256-prep/{dev-k256,role3-calib,lsf-identical,power,synth}/`, not the plan's
     `$P/…` layout.
   - The queue module is `jobqueue.py`.
   - `tie_audio.py syn` is `role3-calib/tie_audio_syn.py`.

## Files

- **Plan:** `PLAN.md`.
- **Role reports and code:**
  - `dev-k256/` (NOTES.md, results.json, queue, checks, `tie_audio.py`, `dev_analyse.py`, `diag_blas.py`);
  - `lsf-identical/` (NOTES.md, results.json, `conventions.py`, `lsf_identical.py`);
  - `role3-calib/` (NOTES.md, results.json, `calib_apply.py`, `calib_analyse.py`, `tie_audio_syn.py`);
  - `power/` (NOTES.md, results.json, `power.py`, `draft-sections.md`).
- **Synthesis:**
  - this README;
  - `REVIEW.md` (the critic's findings, checked);
  - `protocol-draft.md` (a DRAFT template for a later v4, not a v4-K256 proposal);
  - `review/` (`v1_ties.py`, `v2_roles.py`, `v3_power.py`, `v4_gate.py`, `results.json`).
- **Outputs (not committed):** `work/v4-k256-prep/`. The critic's scratch checks are in `critic/`, the review's
  in `synth/`.
