# v4 protocol: DRAFT template for a later round (not a v4-K256 proposal)

> **DRAFT: not frozen, not registered; needs the owner's go-ahead.**
>
> **Status.** The v4-k256-prep round ended in **STOP**: guard G2 failed (`README.md`). This file is therefore
> **not** a protocol for C256 at K=256, and it is not proposed for registration. It sets out what a later v4
> protocol must fix:
> - the powered rule;
> - the scoring convention;
> - the threshold;
> - the gate;
> - the held-out selection rule;
> - what is still unmeasured.
>
> Where it quotes K=256 or C256 values, they are this round's measurements, given for scale. They are not
> settings. A later round fixes its own variant, K and rules in its own plan, before it measures anything.

## 0. Preconditions before any v4 is registered

1. **A new development round,** with its rules fixed before measurement.
   - It chooses its variant (recipe and K) in advance.
   - It passes the counterparts of (b), (c), (d) and G1–G4 on its own runs.
   - No variant of this round (C256, B256, C64@256) is carried forward because of its result.
2. **The role-2 rank-0 losses are understood.** Refits applied to long lists have displaced role-2 truths that
   sit at table rank 0:
   - the K=64 refit at K=256 did so in 3 groups, counted against v3 at K=32;
   - the K=256 refit did so in 5, counted the same way.
   This is a development question in its own right.
3. **The DEV proxy at the chosen K runs end to end:** search, fold features, cross-capture refit, threshold,
   policy and truth-deleted null.
   - The BLAS thread count is pinned to the one used for the reference artefacts, or the regression checks are
     defined at decision level in advance (picks, hits, band tables, thresholds).
   - This round's one-thread prefix made its own bit-identity checks unsatisfiable.
4. **The gate of section 4 has been measured** on the DEV truth-deleted roles at the chosen K.
5. **The owner has given the go-ahead** for the downloads of section 7 and for a prospective capture.

## 1. Listener under test and reference

- **Under test:** variant V, recipe and K, as fixed by the round of section 0. The following are recorded with
  their SHA-256: the weights, densities and prior, K, the threshold and policy (section 3), and the gate
  (section 4).
- **Reference:** the frozen v3 at K=32 (`examples/dec03/live-v3/protocol.md`). It is emulated exactly inside
  each run of V (`--emulate-k 32`), so both arms decode the same groups in the same job.

## 2. Scoring conventions

- **Exact.** A pick is right iff (k0, k1) equals the truth.
  - Used for key recovery: the endpoint, every fixed and lost count, and top-1.
  - It is v3's frozen definition and does not depend on a decoder context.
- **Audio-identical.** A pick is right iff it is exact, or it is LSF-equivalent and its int16 PCM equals the
  truth's over all 60 frames. The PCM comes from the context the chain re-score decodes in.
  - Used for the listening rules: threshold, policy, correct among accepted or rejected, and criterion (ii).
- **LSF-equivalent.** Reported only, never used for a rule.
  - On DEV, 6 of the 7 LSF-equivalent keys in each tie class change the audio (SNR 11.9–63.0 dB).
  - Counting them as right would set the band threshold at 0.0, which accepts every truth-deleted role.
- **Known structure, from development.**
  - INACTIVE-only roles carry 8-key classes that differ in the low 3 bits of k1.
  - The XOR-1 partner of the truth is PCM-identical to it.
  - The keys XOR 2k and 2k+1 decode alike.
- **Reporting.** All three conventions, per set and pooled, for every figure.

## 3. Threshold and policy

- **Threshold.** The band rule of `examples/dec03/v4-k64/analyse.py`: bands from ≥ 0.9 down to < 0.5, floor
  0.40, scanned from the top.
  - It is applied to the DEV proxy cross-capture: each capture is scored by the model learned on the other.
  - Scoring is audio-identical.
- **Policy.** v2's policy rule: solver_all_p_g iff at least half of the roles rejected at the threshold are
  right; otherwise solver_p_g.
- **Values known so far:**
  - A (K=32), B and C64 (K=64): threshold 0.7, policy solver_p_g. Correct among rejected is 0.286, 0.276 and
    0.300. The same values come out under exact scoring, because none of their wrong tie picks is
    PCM-identical.
  - C256 at K=256: not derived (D9 did not run).
- The threshold and policy are fixed before any fresh data exist, and are never re-derived on fresh data.

## 4. The gate: two outputs per role

v3's 0.7 confidence does not detect an absent truth. On development data it accepts:
- 79% of roles on synthetic td3;
- 75% on synthetic td2;
- 58% of DEV truth-deleted roles.

So the protocol keeps two outputs apart.

- **Listening.** The policy of section 3 decides what is played. Its truth-deleted acceptance is reported as a
  property of the policy. It is not called detection.
- **"Key recovered" label.** The label is given iff confidence ≥ threshold **and** the v1 rule accepts
  (`analyse.v1_rule_v1pick`, on the run's own v1 pick).
- **Criterion (N), proposed.**
  - The label's truth-deleted acceptance must have an upper 95% Wilson bound of at most **0.10**, on the pooled
    fresh-set td3 and td2 nulls.
  - The same must hold on the prospective capture's DEV truth-deleted roles.
  - Reported beside it: the label's recall (the share of correct picks that are labelled) and correct among
    labelled.
- **Development values for v3 at K=32** (spent data, descriptive; `review/v4_gate.py`):

  | data | truth-deleted acceptance of the label | Wilson interval | recall | correct among labelled |
  |---|---|---|---|---|
  | synthetic td3 | 0.065 | [0.047, 0.091] | 0.70 | 0.997 |
  | synthetic td2 | 0.065 | [0.047, 0.091] | 0.77 | 0.994 |
  | DEV | 0.029 | [0.017, 0.047] | 0.32 | 0.992 |

- **Open points for the owner.**
  - The 0.10 ceiling was chosen after these development figures were seen. It is a proposal, and it can be
    confirmed only on fresh data.
  - The v1 rule keeps only a third of the correct DEV picks. A purpose-built truth-presence gate would be
    better: one fitted on truth-deleted against normal DEV roles, cross-capture. It would replace the
    conjunction only after its own development round.

## 5. Endpoint and powered rule (PLAN.md section 7's method)

- **Endpoint.** Role-3 top-1 under exact scoring, V at K minus v3 at K=32, paired, pooled over N fresh sets.
- **Test.** The one-sided exact binomial (McNemar) test on the discordant roles at α = 0.025.
  - The group-bootstrap 95% interval is reported beside it: B = 10,000, seed 20261204, units (set, gid),
    stratified by set.
- **Design rates.** p_f = min(0.00713, f_C/491) and p_l = max(0.00102, l_C/491).
  - f_C and l_C come from V's own calibration on the development groups.
  - n = 487 role-3 roles per set.
  - Power is computed by exact enumeration (`power/power.py`).
- **Framing.**
  - **N80 ≤ 4:** superiority on N80 pooled sets. Guards: (c), (d), (N) and the cost bound.
  - **N80 > 4:** non-inferiority.
    - (i) The role-3 top-1 lower bound is above −0.005.
    - (ii) Correct among accepted (audio-identical) is not lower by more than 0.005.
    - (iii) Truth-deleted acceptance is not higher, as (d).
    - (iv) Cost: at most 25 s per group for 2 roles, and at most 3.5 times K=32 in the same alternating timing
      job.
    - (v) The prize: the pooled eSTOI gain over v3's solver_p_g has its 95% lower bound above 0, with the prize
      stated as **+0.003**.
- **Proposed amendment (not in PLAN.md; the owner decides before registration).** Size the non-inferiority
  sets by the joint pass probability of (i), (ii) and (v), at least 0.80 if V helps as designed, instead of by
  (v) alone.
  - With this round's C256 values, (v) alone gives 2 sets, where the joint pass probability is 0.51.
  - The joint rule gives 4 sets (0.90; 3 sets give 0.78).
- **This round's C256 values, for scale only:**
  - f_C = 7 and l_C = 1, so p_f = 0.00713 and p_l = 0.00204.
  - Exact power is 0.061 / 0.258 / 0.439 / 0.592 / 0.706 / 0.792 / 0.858 at 1–7 sets, so N80 = 7 and the
    framing is non-inferiority.
  - (i) passes with 0.74 at 1 set and 0.92 at 2.
  - (v) needs 2 sets at C5d's per-block SD of 0.0100.
  - The descriptive eSTOI gain at 0.7 was +0.0011 [−0.0015, +0.0037]. At that true gain, (v) passes with
    probability 0.32 at 4 sets.
  - Cost: 7.22 h of CPU per set.
- **DEV-proxy criterion (b), on a prospective capture.**
  - The pooled top-1 V − A has a 95% lower bound above 0 under both exact and audio-identical scoring.
  - It is sized by the same method, from V's DEV discordance. At the K=64 discordance (9/4 per 490) that is
    2,104 new roles.
  - It is never pooled with the existing 490 roles.
- **No interim look.** All N sets are encoded, checked for usability and run before any endpoint is computed.
  Each set is run normal, td3 and td2, with K=32 emulated in the same run.

## 6. Other criteria

- **(c) / (ii), correct among accepted.** Pooled, audio-identical scoring: V at its threshold minus v3 at 0.7.
- **(d) / (iii), truth-deleted acceptance of the listening policy at the threshold.**
  - It fails if V's acceptance is above v3's upper 95% Wilson bound at 0.7, or if the paired interval's lower
    bound is above 0.
  - It is checked per null run and pooled.
- **(N), the label's null.** As in section 4.
- **Role 2, proposed.** Role 2 is also a hidden role, and this round failed on it. Pooled role-2 top-1 (exact),
  V minus v3, must have its lower bound above −0.005.
- **Cost.** As (iv). K=256 measured 19.5 s per group for 2 roles, about 2.5 times K=32.

## 7. Held-out data: selection rule (PLAN.md section 8, unchanged)

Every step happens only after the owner's go-ahead and after a v4 freeze and registration.
1. **Exclusion list.** Every LibriVox reader and project named in any file under `examples/`, `docs/` and
   `scripts/`. It is committed with its SHA-256 before any catalogue request.
2. **Catalogue.** One query of the LibriVox catalogue for the Korean language. The response's SHA-256 is
   committed before any audio download.
3. **Eligible readers.** Solo readers and section readers who are not on the exclusion list, with an MP3 at
   44.1 kHz or more.
4. **Order.** By project id, then section number. Each reader is used once, with their first eligible section.
5. **Cut and join.** 120 s from 60 s into each section. Set Fi takes readers 5(i−1)+1 to 5i, joined in that
   order: 600 s in all.
6. **Encode** with `examples/dec03/syn/make_syn.py`: 500 groups, seeds F1 2026120481, F2 2026120482, and so
   on.
7. **Usability.** At least 0.9 of words must fall in the SWB ACELP mode-byte range 0x50–0x9F. A failing set is
   replaced, before any solver runs, by the next readers in order, and both are logged.
8. **Shortfall.** VOA Korean *VOA 뉴스 브리핑* episodes published after the selection date, chosen by
   `make_vb05.sh`'s rule, with the next seed. These sets are reported separately as well as pooled, and at
   least one set must come from source A.
9. **Handling.** Downloads go to `work/syn/dl-<set>/` and are read by ffmpeg only. Their hashes are recorded.
   The selection script and the catalogue copy are committed before encoding.

**Prospective capture.**
- A 6140 kHz IQ capture with a simultaneous 6100 kHz AM recording, made after the v4 freeze.
- It needs recoverable carousel keys for the DEV proxy.
- It is sized by section 5's DEV N80.
- No recording made before the freeze is used.

**Excluded from v4:** hyun02, na02, am02, vb05, ps20, both DEV captures, November 27/28 and all earlier
capture-test recordings.

## 8. What stays unmeasured

- **C256 on DEV** (D6, D9 and R did not run): its top-1 on DEV, (b256), its threshold and policy, and its
  truth-deleted acceptance at that threshold.
- **The DEV-threshold parts of the calibration:** G3 and G4 at C256's DEV threshold, C5's eSTOI at the DEV
  threshold and policy, and the comparison of the proxy on real and synthetic audio.
- **C256's DEV picks on tie roles under audio-identical scoring:** whether any lands on the truth's XOR-1
  partner.
- **The label gate of section 4** on fresh data, and on DEV at any K above 32.
- **The cause of the role-2 rank-0 losses:** the higher pair and prior weights of long-list refits are a
  suspect, not a diagnosis.
- **The role-0 proxy:** a feasibility note only, with no runs.
- **The supply of eligible Korean LibriVox readers:** unknown until the catalogue is queried. N = 7 would need
  35 readers.
- **The yield of DEV-proxy roles per hour** of a prospective capture.

## 9. Reporting

- Every criterion is reported per set and pooled, under all three scoring conventions.
- Also reported:
  - the nulls of both outputs (listening policy and label);
  - the label's recall;
  - cost from the alternating timing job;
  - every deviation, with its reason.
- Nothing is relaxed after a result is seen.
