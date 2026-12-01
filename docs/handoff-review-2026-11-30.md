# Review of the group's HQ blind-recovery handoff, and next steps (2026-11-30)

**Two checks the handoff did not use support its claimed key for group 43752489: an exact encoder-consistency gate, and a second continuity statistic it never selected on. In every two-byte enumeration around the key, no survivor of the gate beats the claimed value on either statistic. The only bits left open are the 3 fine-gain bits the handoff itself flags. It is the kind of joint, new-evidence method that A2 left room for.**

**It is still one group with no ground truth, checked only for local uniqueness. The "six gates" have no measured false-pass rate. The demonstrated pipeline reaches 1.2% of groups, and the pure-HQ extension it proposes would reach 26%.**

*Update, evening of November 30.* Plan steps 2–4 ran as four development studies, each checked by an independent verifier ([results](#results-of-plan-steps-24)):
- **TCX20 has both evidence types.** Continuity on prefix-determined lines identifies role 1's j5–j8 far better than A2's scores did. This is now the strongest lead.
- **The blind pure-HQ pipeline fails at Stage 2.** Its final stage made no wrong accept while the truth's prefix was in the pool, but it needs an absolute floor for when the prefix is not.
- **Exact HQ commits are worth having in HQ-heavy music,** and the fine-gain bits can be filled rather than resolved.
- **On 43752489, no nearby wrong-prefix completion beats the claimed key.**

*Second update, late November 30.* Round 2 ran three more studies, again each checked by a verifier ([results](#round-2-results)). The accuracy figures are all on synthetic music:
- **A blind TCX20 role-1 pipeline works, in a narrower scope than planned.** The verifier found it safe only on roles with at least 4 TCX20 frames free of ctx-HM, a scope set after the results. There it committed exact j5–j8 in 132 of 170 roles, made no wrong j5–j8 commit, and abstained on the rest. 6 of its 132 commits had a wrong j9, so j9 should be committed only when no other gate-surviving class shares its j5–j8.
- **Role 1 alone is not enough.** Even with oracle-exact bytes on every TCX20 frame, role 1 alone never reaches A1's 25% line. Across roles 1–3, a wrong j10 gives back a median 20% of the oracle gain at frame level and 16% under whole-role output (14% for role 1 alone). Roles 2–3 and j10 come next.
- **HQ Stage 4 is now cheap, but the HQ pipeline is still blocked.** A new role-1 Stage 2 hands the truth to Stage 4, within 16 prefixes, in 13 of 20 roles. With the absolute floor the acceptance rule abstains on 19 of 20; without it, it accepted a key wrong in every hidden byte.

A group member's handoff ([in Chinese](received-hq-blind-recovery-handoff-2026-11-30.zh.md), unedited) describes a five-stage blind pipeline. It claims to have recovered all 43 mask bytes of one group, 43752489, from the pre-normalisation TCQ pulses of the EVS 13.2 kbps HQ (LR-MDCT) frames. We checked it on our own archives with an independent probe built from the ETSI reference source. The work ran as seven studies, several of them labelled tests the handoff did not run. The receipts are in [examples/nov30/handoff-review](../examples/nov30/handoff-review/README.md).

- **What holds.**
  - The transport and mask layout are right.
  - The claimed key decodes all 60 frames cleanly.
  - Its four continuity cosines and its envelope-MAD range reproduce to four decimals. Its σ values depend on a baseline it does not state; ours come out at 7.1–7.9 for the three role pairs.
  - **Same-role continuity.** This is a statistic the handoff never used or selected on: continuity across cycles within one role. It ranks the claimed value first of 256 for 24 of the 27 hidden bytes (one of them, role 3 j0, in a 10-way tie). Wrong keys built to maximise the handoff's own statistic manage this for only 6 of 76 bytes.
  - **Canonical TCQ termination.** This is an exact check that a frame's TCQ block ends as the encoder ends it. The claimed key passes it on all 37 LR frames, 28 of which carry hidden bytes. Random late bytes pass 0 times in 200.
  - **Exhaustive two-byte enumerations of the late bytes.** We ran them with the gate on the real group. In the four runs that leave survivors, the claimed value is first on both statistics; the fifth leaves no survivor besides the claim's own class.
  - **The j10 classes.** The gate alone narrows the last byte to exactly the handoff's classes, e0–e3 and 42/43.
- **What does not hold, or is not shown.**
  - **"43 exact bytes" is 3 bits short, as the handoff's own notes admit.** The 3 bits are role 1 j10's low 2 bits and role 2 j10's low bit: fine-gain bits after the TCQ block. No pulse-domain evidence can resolve them, and the alternatives change the PCM (about 33 dB difference SNR).
  - **The enumerations show local uniqueness only.** The margins are small: cosine 0.03–0.06. The later decoy test (step 2 below) found no nearby wrong prefix whose completions beat the claim. That test is still local, and partly circular, because its decoys were built around the claim.
  - None of the six "independent gates" has a false-pass rate. Gates 2, 3 and 5 are expected to pass almost any decodable key. Gate 1 is real but weak, worth 1.3–2.4 bits per frame in its exact form.
  - Two of the pipeline's premises are false in a measurable share of frames.
  - The evidence is one group with no ground truth, and that group sits in the spent TEST capture.
- **What it means for the plan.** A2's general verdict stands, and the per-group bit-exact milestone stays retired. A2 explicitly left room for joint methods and new evidence types, and this is both. HQ whole-role recovery becomes a registered A3 track, A3.H, with the handoff's Track A (pure HQ) as its scope. The same two evidence types, prefix-determined coefficients and encoder canonicality, are the concrete hypothesis for A3.1 on TCX20.

## What was checked

| Study | What it did | Data |
|---|---|---|
| Probe | Read-only hooks in `hq_lr_dec` / `tcq_core_LR_dec`. Exports the envelope, allocation, bit positions, raw and restored pulses, and the context. PCM is bit-identical to stock `EVS_dec`. Stateless batch mode runs at about 18,000 frames/s with 2 processes | ETSI TS 26.443 v19.0.0 (26443-i00) float reference |
| Audit | 35 claims checked against the source and our own A1/A2/C results | Source, 7,780 DEV 0xF8 frames |
| Census | Who is eligible for the pipeline | 7,212 unique complete groups, all local archives |
| MDCT reproduction | Nulls, single-byte oracle, adversarial wrong keys, PCM checks, equivalence classes | Group 43752489 |
| Role-0 labelled | Stage 1 and Stage 3 with role 0 as the hidden target, where truth is known | 48 real groups, 6 captures |
| Synthetic labelled | Stage 3, exhaustive Stage-4 enumeration, canonical TCQ termination | 212 role cases from syn-dev encodes (`prepare_streams.py`) |
| Real Stage 4 | Exhaustive two-byte late-byte enumerations with the canonical-termination gate, plus a j10 class check | Group 43752489 |

## The claimed key for 43752489

| Check | Result | What it shows |
|---|---|---|
| Decoder flags (bfi, BER_detect, clipping) | 0 on all 60 frames | Necessary only. Most hidden bytes have 128–256 flag-free values. Flags carry about 12 of the 216 hidden bits |
| Handoff's continuity numbers | 0.8508 / 0.8533 / 0.8499 / 0.8974, envelope MAD 0.68–0.85, all exact | The statistic is computed as described |
| Same, against 20,000 random late-byte draws per role | Rank 1 of 20,001 for every role, z 7.1 / 7.7 / 7.9. The cross-group pair is a single pair: z 3.2, null max 0.891 | Strong against random keys, but this is the statistic the key was selected on |
| Same-role continuity ("self", not used by the handoff) | Rank 1 of 256 for 24 of 27 bytes (role 3 j0 in a 10-way tie). Wrong keys optimised on the handoff's statistic: 6 of 76. Random keys: 1 of 38. Best adversarial wrong key on the joint statistic: 0.777 against 0.822–0.825 | The independent confirmation. "Next-role" continuity is *not* independent: it correlates 0.71–0.77 with the handoff's statistic in the null |
| Canonical TCQ termination (exact; passes 11,158/11,158 genuine frames) | Claim passes 37/37 LR frames (28 with hidden bytes); random (p24, p27) pass 0/200 | An exact encoder-consistency constraint, worth about 1.3–2.4 bits per frame |
| Two-byte enumeration (j8, j9) = (p24, p27), 65,535 wrong pairs per role, other bytes at the claim | Gate survivors: 30 / 9 / 5 (roles 1/2/3). The claim is first on both statistics in every role; no survivor beats it on either. Margins: cross-role 0.055–0.060, same-role 0.033–0.055 | The late bytes are locally unique. A wrong pair passes the gate on a single stationary frame 32–48% of the time, so the gate alone leaves 5–30 survivors. Role 3's switching frame, whose TCQ block ends at bit 189, passes every pair |
| Two-byte enumeration (j9, j10) = (p27, p30), roles 1–2 | Role 1: 16 distinct survivors, claim first on both statistics (margins 0.028 / 0.037). Role 2: 0 distinct survivors | p30 is pinned up to its pulse-identical bits |
| j10 single-byte sweep | Pulse-identical: e0–e7 and 40–45. Passing the gate on every frame: exactly e0–e3 and 42/43, the handoff's classes | The handoff's narrower classes come from termination and padding. The 3 bits left are fine-gain bits after the TCQ block. The alternatives differ in PCM at about 33 dB difference SNR. With the gate removed, continuity alone ranks the claimed j10 27th–141st |

**Verdict.**
- **Supported, as locally unique:** all 27 hidden bytes except 3 low bits of p30. Evidence: the exact gate plus two continuity statistics, one of which the key was never selected on. Before the gate, role 1 j9 and role 3 j9 ranked third on one statistic each. Among the survivors they rank first on both.
- **Unresolvable by this evidence:** the 3 fine-gain bits.
- **Not proven:** there is no ground truth, and the key is not a validated output of a frozen method. Wrong-prefix completions were later tested only for nearby prefixes: 58 enumerations with 867 gate survivors, none beating the claim on either statistic.

## Claims that are overstated or wrong

- **"All 43 bytes, 0% erasure."** The handoff's "equivalence classes" are distinct decodes with different PCM, so 3 bits are unresolved. The wording should be "341 of 344 bits, with 8 fine-gain variants". Our first pass put the open part higher: continuity alone leaves both j10 bytes open (16 bits), and the audit's approximate tail check leaves about 9.5 bits. The exact gate brings it down to the handoff's 3.
- **"Six independent gates."** No gate reports a false-pass rate.
  - Gate 1 (re-encode identity) can discriminate only through termination and padding. Its exact decoder-side version, the canonical-termination test, is real but weak: 1.3–2.4 bits per frame.
  - Gate 2 (spectral replay) is near-idempotent for any decodable stream.
  - Gate 3 reuses Stage 2's constraints.
  - Gate 4 (flags) is weak, as shown above.
  - Gate 5 (float vs fixed point) measures "no concealment", not key correctness.
  - Gate 6 is the statistic that ranked the candidates, so it double-dips.
- **"Invariant bins are 100% determined before p21."** This fails for the post-restore pulses the handoff's probe returns. The LSB-TCQ path, decoded from the end of the block, adjusts up to 20 magnitudes in any band, so early bins differ in 37% of frames. Our probe's `determined_bins` on raw pulses is the exact version.
- **"The envelope always ends before p12."** It ends after bit 104 in 16–19% of 0xF8 frames.
- **"Tens to hundreds of false positives."** The handoff's own numbers, 9 × 10^11 masks × 0.25^9, give about 3 × 10^6.
- **"#1 of 1,784 and #1 of 5,668, completely blind."** These are ranks of the pipeline's own accepted output, so they are circular. Stage 3 does work in labelled tests (below), just not at the rate claimed.
- **Signalling notes.**
  - 0xFA/0xFB is the ACELP→HQ core-switching frame, not a transient marker.
  - `hqswb_clas` 2 is HARMONIC (3 is HVQ). The 2-bit class starts at the mode byte's LSB.
  - TCX20 is 33% of frames, not 49%. TCX10 cannot occur at 13.2 kbps.

## The pipeline's stages on labelled data

| Stage | Test | Result | Control |
|---|---|---|---|
| 1 · Envelope beam (p0–p9) | 48 real groups, role 0 hidden, beam width 64 | Truth kept in 42/48 and ranked first in 34/48. Two losses were truth invalid under all four fill patterns | Exact-information scoring keeps truth in only 0/48 at the same beam width |
| 3 · Pulse pre-ranking (p12, p15, p18) | 80 synthetic cases, full reference | Top-1 52/80, top-32 73/80 | Decoy 0/80 in the top 32 |
| 3 · same | 48 real groups, partial reference (role 1 with j0–j4 only) | Top-1 11/48, top-32 24/48 | Reference 50+ groups away: 0/48 and 3/48 |
| 4 · Late bytes, hard gate | 50 exhaustive two-byte enumerations (65,536 candidates each) | Flags remove nothing on 0xF8 frames. Canonical termination, with (p24, p27) enumerated, leaves about 24 false survivors at 9 LR frames, 2–7 at 10–11, and 0 at 13–15 | Truth passes 50/50 |
| 4 · Final selection | Survivors ranked by continuity | Truth first in 39/40. Median cosine margins 0.017–0.049 (range −0.011 to 0.127) | Without the hard gate, truth first in 20/50 |

Orchestral strings are the weak spot: Brahms fails Stage 3 in 4 of 10 cases.

## Reach

| Tier (each of roles 1–3 has at least 5 0xF8 frames) | Groups | Share of hidden bytes |
|---|---|---|
| With GSC frames (the demonstrated pipeline) | 89 / 7,212 (1.2%). 54 are isolated singletons at music onsets and offsets | 1.4% |
| Pure HQ (the handoff's Track A) | 1,880 / 7,212 (26.1%) | 27.3% |

Stationarity cannot be checked in roles 2–3 without their bytes, so 0xF8 counts are an upper bound; in roles 0–1 only 0.3% of 0xF8 frames are transient. Per session the pure-HQ share runs from 0% (a speech session) to 87%. Within music, eligibility flickers because the encoder alternates HQ and TCX20 (bridged runs median 2 groups). So recovering one group does not carry over to its neighbours. Each has its own 27 hidden bytes, and C found no structure linking groups.

## Data hygiene

- **Group 43752489 is in the TEST capture `nov26-0500-3205-hl5ntr`.** TEST was opened once on 2026-11-29 and is spent under [amendment 1](../examples/nov28/blind-mask-benchmark/amendment-1.md). Our review also read TEST captures:
  - the target group;
  - 24 of the 48 role-0 groups;
  - from the 05:00 capture, the probe's 221-group history test and the 1,544 broadcast frames in the canonical-termination positive control;
  - all four TEST captures, in the census decoder check.

  Everything in this review is therefore development evidence. Of the later studies (steps 2–4), only the decoy test read TEST: the same 05:00 dump and key file, for the same group, plus null statistics derived from it earlier. The value study quotes census figures from a summary that pooled the TEST captures; that is a derived-summary read, not a capture read. The other three used syn-dev streams, and the TCX20 test also used the DEV captures. Round 2 read no TEST capture: the HQ study used syn-dev only, and the two TCX20 studies used syn-dev plus the DEV captures. The TCX20 value study ran one `find` over `contrib/` and `examples/`. It stat-ed, but did not open or print, the TEST captures and key files, the March transfer dump(s), and any syn-test or other sealed file under `examples/`. The study disclosed it. It breaks the rule that sealed files are not even listed or stat-ed, but no content was read.
- **No still-sealed material was used.** No sealed task file, syn-test source or transfer truth was read. The census read only counters, CRCs and clear mode bytes of the March transfer dumps, and reports them separately.

## Results of plan steps 2–4

Each study was built by one agent and then checked by a second whose job was to refute it. All four verdicts were "partly": the numbers reproduce and the oracle conditions are labelled, but some wording went further than the receipts. The figures here are the verifiers' corrected ones. The receipts, with a verifier's report per study, are in [examples/nov30/a3h](../examples/nov30/a3h/README.md). Everything here is development evidence, not a registered or held-out result.

| Step | Question | Answer | Conditions |
|---|---|---|---|
| 2 · Decoy prefixes | After the exact gate, can a wrong prefix plus a wrong suffix outscore the truth? | **Rarely on cross-role continuity (2 of 327 enumerations), but often on same-role continuity alone (107 of 320). When a wrong candidate topped cross-role continuity, the two-statistic rule abstained.** The rule: select on cross-role continuity, accept only if same-role continuity agrees. The gate does not tell a wrong prefix from a wrong suffix (survivor-count ratio median 1.00), though at 11–15 LR frames it removes most of both. With the truth in the pool: 0 wrong accepts in 26 synthetic cases with competition (12 correct, 14 abstain; 95% upper bound about 11%). One one-byte-off survivor beat the truth on both statistics (1 of 108,006, 5 LR frames), and the rule abstained. With the truth's prefix removed, the rule accepted a wrong key in 1–3 of 25–26 cases, depending on the pool. It also accepted one in real role 3, once the one-byte-off decoys were in the pool. On 43752489: 0 of 867 nearby wrong-prefix survivors beat the claim, with margins of at least +0.075 cross-role and +0.012 same-role | Synthetic: an oracle front end. j0–j3, the context and the reference are true; so is j7 in most decoy families, and j10 for role 2. Real: one group, with decoys built around the claimed key, which stands in for the truth |
| 2 · Blind pure-HQ pipeline | Can whole HQ roles be recovered with no GSC frames and no oracle prefix? | **Not as specified.** With an oracle previous role, 0 of 8 role-3 roles were recovered: 8 abstentions, no wrong accepts. **Stage 2 is the blocker.** Stage 2 is the byte-wise beam over j4–j7 on prefix-determined bins. It lost the truth in all 9 roles that reached it with an oracle previous role (5 role-3, 4 role-2). It also lost it in 4 of 4 reruns seeded with only the true Stage-1 prefix. The bands that carry continuity are decoded last, and become prefix-determined only after p27–p30. Role 1 with no oracle: Stage 2 kept the truth in its beam in 8 of 9 roles, but put it in the top 2 in only 2. One hand-picked role was recovered exactly up to its 2 fine-gain bits. Given the true prefix, Stage 4 accepted the truth in 6 of 10 pools. The 0 wrong accepts in 24 decisions is not a false-accept rate. 7 decisions could not accept anything. Only 8 had a non-empty pool without the truth, where any accept would have been wrong, and in those 8 a rule with no signal would expect 0.3 wrong accepts | Syn-dev roles. Condition A gives Stages 1–2 the true previous role. Small samples |
| 3 · What HQ recovery buys | Value of exact HQ commits in A1's steady-state harness, and the cost of filling the fine-gain bits | **Large in HQ-heavy music, modest elsewhere.** Compared with the same policy without the commits (concealment for every uncommitted frame), equivalent erasure (LSD below 8 kHz) falls by 5.2–9.5 points in four sources where 9–18% of hidden-role frames are HQ. In nov27, where 56% are, it falls by 38.9 points, from 65.4% to 26.5%. The CI is above zero in 5 of 5 sources. Whole-role output adds 2.0–16.5 points. Filling the fine-gain bits with a wrong value from the full gate-passing class costs 1–4% of the gain at frame level. Under whole-role output, a pulse-identical fill costs 3–8% of the whole-role gain; the full gate-passing class was not priced there. A wrong j10 on all 15 frames of a role costs 8–14% of the whole-role gain. Only nov27 with whole-role output passes A1's 25% line, and only as an LSD point estimate: 21.2%, CI 11–33 (ESR-equivalent 38.7%) | An oracle: exact bytes on every HQ frame, no false accepts priced. Five synthetic sources, one of them HQ-heavy |
| 4 · TCX20 kill test | Do HQ's two evidence types exist for TCX20 (33% of frames)? | **Yes, both.** *Continuity on prefix-determined lines:* for role 1 at L2, the true byte ranks first for j5–j8 in 0.78 / 0.87 / 0.82 / 0.68 of items. A2's best L2 scores reached 0.04 / 0.02 / 0.10 / 0.31. A shuffled reference gives 0.01–0.10. j4 (0.51) is no better than A2. The verifier's blind sequential run on 100 role-1 cases got all of j5–j8 right in 50 (greedy) and 70 (beam width 5). *Exact termination:* passes all 40,333 genuine syn-dev frames. On DEV broadcast frames without ctx-HM, a single wrong j4–j8 value, with all other bytes true, passes 4–9% of frames. ctx-HM frames (13% of broadcast) are nearly unconstrained, j9 only weakly (0.60–0.72), and j10 not at all (0.998). j10 changes the decoded magnitudes, through escape LSBs, on 47% of DEV broadcast frames, against 6% of syn-dev music | Syn-dev music, 10 sources. The role-1 figures rest on 100 items per byte (300 over roles 1–3, where roles 2–3 get a true reference). L2 means the role's earlier bytes are true; role 1's reference, role 0, is text-known. A2's items differ. The sequential run is the verifier's exploratory check, with no gate in the loop. Gate pass rates are single-error rates. No false-accept rate yet |

**A side finding for B.** CRC support does not guarantee a correct text key. In 11 of the 1,700 DEV groups, the exact gates fail on half or more of the text-keyed role-0 frames: 7 groups on the TCX20 gate, 7 on the HQ gate, 3 on both. That is consistent with wrong keys.

**What it changes.**
- **TCX20 moves to the front.** Continuity on prefix-determined lines is the new evidence type that A2's caveat left room for, and it works where A2's scores failed: TCX20 j5–j8 at L2. It does not reopen the bit-exact milestone:
  - the labels are synthetic;
  - j9 and j10 stay unresolved;
  - roles 2–3 are untested with a recovered reference;
  - no false-accept rate exists yet.
- **A3.H is blocked at Stage 2, not Stage 4.**
  - Stage 4's rule made no wrong accept while the truth's prefix was in the pool: 0 of 26 synthetic cases with competition, with an oracle front end (95% upper bound about 11%).
  - It needs an absolute acceptance floor for when the prefix is not.
- **HQ recovery is worth building for HQ-heavy programmes, if its false accepts are near zero.** The value study priced exact commits only. Fill the fine-gain bits rather than resolve them, output whole roles, and conceal the remaining music frames.

## Round 2 results

Round 2 ran three studies: the TCX20 role-1 pipeline, the value of oracle-exact TCX20 bytes in A1's harness, and a replacement for A3.H's Stage 2. Again, each study was built by one agent and checked by a second whose job was to refute it, and again all three verdicts were "partly". The receipts recompute. Each verifier also ran cases or seeds the study had not used, and each refuted or narrowed a central claim. The figures here are the verifiers' corrected ones. The receipts are in [examples/nov30/a3h2](../examples/nov30/a3h2/README.md). Everything is development evidence, not a registered or held-out result. The accuracy figures are on synthetic music; the DEV broadcast captures supply only eligibility counts and the role-0 checks.

| Study | Question | Answer | Conditions |
|---|---|---|---|
| A3.1-T · TCX20 role-1 pipeline | Can role 1's j5–j9 be recovered blind from its TCX20 frames, and how often is it exact, wrong or abstaining? | **Yes for j5–j8, in roles with at least 4 TCX20 frames free of ctx-HM (n_gate ≥ 4).** That scope was set after the evaluation and the verifier's rerun. The frozen rule allowed n_gate ≥ 2, which the verifier refuted at 2–3; version 2 would abstain below 4. The pipeline: a width-5 beam over j5–j7 scored by continuity on prefix-determined lines; every (j8, j9) under the exact gate on all the role's TCX20 frames; select on cross-role continuity; accept if same-role continuity agrees and a random-key z floor passes; j10 left unresolved. On 100 held-out roles it committed exact j5–j8 in 72 and abstained on 28. The verifier reran it on the 76 remaining evaluation-source roles with new masks: 61 accepted, all with exact j5–j8. Pooled at n_gate ≥ 4, it committed exact j5–j8 in 132 of 170 roles, with no wrong j5–j8 byte (one-sided 95% upper bound 1.75% per role, 2.2% per commit). **The errors are in j9.** 6 of the 132 commits had a wrong j9. Each time, the truth's class, with the same j5–j8, trailed the selected class by 0.0002–0.0003 in cross-role continuity, and same-role continuity agreed with the wrong class. At z 4.9–9.8, no floor can separate them. A rule written after the evaluation commits j9 only when no other gate-surviving evidence class shares the selected j5–j8; j9 bits that vary inside the selected class stay flagged. It made 64 such commits on the study's roles and 56 on the fresh ones (same sources), with no committed bit wrong. **At n_gate 2–3 the gate leaks.** Wrong prefixes survived it in 1 of 6 natural roles, where only same-role disagreement stopped a wrong selection above the floor. In a stress test with truncated roles, 2 of 58 eligible runs committed a wrong j5–j8 past every check. The z floor never acted in an eligible run. At n_gate ≥ 4 the gate does the work: no wrong prefix survived it in 170 natural roles. In the study's evaluation the truth-prefix-removed, null-reference and neighbour controls all ended with empty pools, so they test the gate, not the accept rule. On DEV, 824 of 1,689 keyed groups have a role 1 at n_gate ≥ 4 | Syn-dev role 1. Calibrated on one album and evaluated on 4 other sources (9–41 roles each in the study's sample; 14–73 in the pooled 170). The n_gate ≥ 4 scope and the j9 rule are post hoc. Eligibility needs the text key, because the ctx-HM flag sits in a text-known byte. The text key and the frames are assumed error-free. The pre-evaluation freeze of the protocol cannot be verified (no hash was recorded). DEV gives eligibility only: role 1's j5 onward have no labels. j10 carries escape LSBs in 6% of syn-dev frames, against 47% of DEV broadcast frames |
| TCX20 value | What would exact TCX20 bytes buy in A1's harness, what does the j9/j10 fill cost, and does j10's "guess acceptable" rating hold on broadcast? | **A lot in TCX20-heavy music, but not from role 1 alone, and j10 is costly.** With concealment for every uncommitted frame, exact TCX20 commits cut equivalent erasure (LSD below 8 kHz) from about 64% by a median 52.6 points (CI above 0 in 9 of 9 sources; about 55 with a denser calibration, since the scale is coarse above 50%). In nov27, where 42% of hidden-role frames are TCX20, the cut is 27.0. Whole-role output leaves 0–5% in the eight TCX20-heavy sources and 28% in nov27. With oracle HQ commits too, nov27 falls to 2.8%. Role 1 alone gains 12.3 points at frame level (15.2 with whole-role output) and never gets below 50.2% (47.8% whole-role). The gate never pins j10 (0 of 1,404 role-groups). A wrong j10, put on roles 1–2 (role 3's j10 is clear), gives back a median 20% of the gain at frame level (18–27% per source), 16% under whole-role output (14–21%) and 14% for role 1 alone (10–21%). HQ's j10 fill costs 1–4% at frame level, and even a fully random j10 on HQ frames cost only 3–5% of HQ's gain in steps 2–4, so at frame level HQ frames are far less sensitive to j10. Under whole-role output a wrong HQ j10 byte, which also hits the role's non-HQ frames, costs 8–14%, close to TCX20's 16%. A random j9 gives back about another 40% of the gain (59% with j9 and j10 both random). The gate pins j9 in 68% of syn-dev role-groups (32% and 58% of role-0 groups on the two DEV captures). Filling j9 from its gate class, true where pinned and a gate-passing wrong value elsewhere, adds about 3.5% on top of the j10 fill. On DEV role 0, a wrong j10 costs as much as concealing 21% of the TCX20 frames at 3205 kHz and 5–6% at 6140 kHz (poorly conditioned). Both lie inside or below the syn-dev range (13–32%), so A1's rating transfers, by a test the verifier calls weak. Where a wrong j10 changes the decoded magnitudes, a frame takes 2.0–2.8× the damage of a draw that leaves them unchanged (paired within frame, 7 of 12 streams tested) | An oracle: every hidden-role TCX20 frame committed with exact bytes (for whole-role output, every frame of a role with at least 5 cycles in which it and the previous role's frame are both TCX20, a stand-in for the pipeline's eligibility), with no abstentions and no false accepts priced. The HQ commits are oracle too. The nine sources are 82% TCX20 pooled, against about a third on broadcast. Five of them come from one album, which also supplied the tuning source. The broadcast measurement is role 0 with roles 1–3 concealed |
| A3.H · Stage 2 and a cheap Stage 4 | Can a different Stage 2 hand the true prefix to Stage 4, can Stage 4 be made cheap, and what does the condition-B pipeline then do? | **Stage 4 is cheap; Stage 2 is better but not fixed; acceptance is the new blocker.** A checkpointed probe snapshots the reference TCQ decoder before each enumerated byte and restores it once per value. It is bit-exact, with 0 mismatches in the study's checks and in the verifier's new-seed slice. It runs a role-1 Stage-4 prefix (2^22 candidates) in about 6–9 s on one process, against 219–235 s on two. The end-to-end runs took up to 15 s per prefix (2^22–2^24 candidates, with another study on the machine), or about 1 s when the first frame's gate emptied the prefix. The new Stage 2, "d2", ranks each byte by its best continuation one byte ahead. With 16 prefixes handed on, it kept the truth in 11 of the study's 14 evaluation roles, against 6 for the old beam. On 6 fresh roles it kept it in 2, so 13 of 20 pooled (the old beam: 7 of 20), and all 5 roles from librosa-brahms were lost. End to end, pooled over 20 roles: 1 exact, 0 wrong, 19 abstentions with the absolute floor; 4, 1 and 15 without. The wrong accept (case 100) had no true prefix in its 7-class pool and was wrong in all six hidden bytes; the floor blocked it, but the floor also blocked 3 of the 4 true accepts. Same-role agreement among all classes usually fails, for true and wrong keys alike, once pools hold thousands of classes; the truth passed it in 3 of about 21 such pools. Under the floored rule the truth-prefix-removed and null controls could hardly fail: only 4 of 11 removed pools and no null run reached the floor | Condition B (role 1, text-known j0–j4 and role 0), syn-dev. d2, its cut-offs, the absolute floor and a secondary rule were all chosen on the 14 tuning roles. The one exact accept under the floored rule (case 57) is an evaluation role from another track of the album that supplied all five tuning tracks |

**What round 2 changes.**
- **A3.1-T stays first, with a concrete version 2 to freeze.**
  - Eligibility: n_gate ≥ 4.
  - Commit j9 only when no other gate-surviving class shares the selected j5–j8.
  - Widen the beam when the pool is empty. Tried after the evaluation, a width of 25 recovered 6 of 23 such roles, all correctly.
  - Drop the z floor, which never acted in an eligible run, and keep the same-role check.
- **Role 1 is only the entry point.** Even oracle-exact role-1 bytes cannot reach A1's 25% line. Roles 2–3, with the recovered role 1 as their reference, are where the value is, and error propagation there is the critical measurement.
- **Once j9 is gate-resolved, j10 is the costliest TCX20 byte left in a committed role, and the gate never pins it.** Magnitude continuity cannot see its sign bits, about 70% of j10's bits on syn-dev. Resolving those probably needs another evidence type, such as continuity of the signed spectrum or of the time-domain output. Whether magnitude continuity can rank j10 where it changes the magnitudes (59% of role-0 TCX20 frames in the 3205 kHz capture) is untested.
- **A3.H falls behind A3.1-T.** Its probe makes HQ enumeration cheap. The checkpoint idea should carry over to other arithmetic-coded late bytes, such as TCX20's, but that is untested. Its acceptance rule needs a redesign. The absolute floor has to stay until a replacement beats it on prefix-absent pools of every kind: truth-removed pools, Stage-2 losses like case 100, and null runs, with enough small pools for the test to have power.
- **Process.**
  - Record a hash of each protocol before its evaluation runs.
  - Never traverse `contrib/` or `examples/` recursively (`find`, `ls -R`, `du`, glob).
  - Design false-accept controls that can reach the accept rule, run every control arm on evaluation roles, and make tie-breaks deterministic.

## Next steps

Revised after round 2. Step 1 is prepared: the questions are written but not yet sent. Steps 2, 3 and 6 can run in parallel, alongside A3.0, which is unchanged.

1. **Reply to the author.** The questions, in English and Chinese, are in [questions-for-author.md](../examples/nov30/handoff-review/questions-for-author.md). They are ready to send, together with this review and our probe (`examples/nov30/handoff-review/probe`). The checkpointed enumeration probe could go with it: `src/hq_enum_probe.c`, `src/hq_probe_hooks.h`, `enum.diff` and `build.py` from `examples/nov30/a3h2/hq-stage2`. Applying `enum.diff` to the ETSI reference source gives the three patched files; `build.py` then builds the probe, though its reference path is hard-coded to our tree.
2. **A3.1-T version 2 (top priority).**
   - **Freeze it, with a hash of the protocol recorded before any evaluation run:**
     - eligibility n_gate ≥ 4, judged blind from the clear mode bytes and the text-known bytes (role 1's j0–j4 carry the ctx-HM flag), so only in groups with a text key;
     - j9 committed only when no other gate-surviving evidence class shares the selected j5–j8, with j9 bits that vary inside the selected class flagged unresolved;
     - a wider beam (about 25) when the pool comes back empty;
     - no z floor; same-role agreement kept.
   - **Roles 2–3, using the recovered role 1 as their reference.** Measure how errors propagate, and the exact, false-accept and abstention rates per role. This decides whether TCX20 recovery can reach A1's 25% line.
   - **Mixed roles.** Use the near-exact gate on ctx-HM frames and the HQ gate on a role's HQ frames. 454 of the 866 DEV roles eligible at n_gate ≥ 2 are mixed, meaning TCX20 plus HQ or ACELP frames; the receipts split neither HQ from ACELP nor the count at n_gate ≥ 4.
   - **Price the pipeline as it runs, in A1's harness:** n_gate ≥ 4 eligibility and its abstention rate in place of the oracle's full coverage; a gate-passing wrong prefix (wrong j5–j8) committed as exact; and a wrong j9 chosen by continuity rather than drawn uniformly from the gate class.
3. **j10, the costliest TCX20 byte left once j9 is gate-resolved.** The exact gate never pins it, and on syn-dev a wrong j10 gives back a median 20% of the oracle gain at frame level and 16% under whole-role output (14% for role 1 alone). Its bit split is already known for broadcast role 0 from the TCX20 test of steps 2–4: about 56% escape LSBs, 30% signs and 14% residual bits at 3205 kHz, but 72% signs, 26% residual bits and 2% LSBs at 6140 kHz, close to syn-dev's 69 / 28 / 3. Target the sign bits first, with continuity of the signed spectrum or of the time-domain output, or an outside reference. Then test whether magnitude continuity can rank j10 where its escape LSBs change the magnitudes.
4. **A3.H, behind A3.1-T.**
   - Widen d2's Stage-2 cut-offs: the 4,096 (j5, j6) pairs kept after the first score, and the 16 pairs kept after the second. Over the 20 evaluation roles they caused all 7 losses of the truth: 3 at the first cut and 4 at the second. Their cost is Stage-2 scoring, not Stage 4, and some losses sit far outside them (rank 40,730 of 65,536). So speed up the score leaf first.
   - Redesign acceptance. Top-K same-role checks already made wrong accepts without the floor: top 10 and top 100 each in 1 of 11 truth-removed pools (the same pool), and top 100 in 2 of the 6 fresh roles (top 10 was not run there). Any top-K variant therefore needs its own floor. A margin measured relative to the pool is untested. Calibrate on all prefix-absent pools, including small Stage-2-loss pools like case 100, and keep the absolute floor until a replacement beats it there.
   - Evaluate the redesigned pipeline on the evaluation-source roles A3.H has not touched: 14 (11 nov27, 3 wangjaesan-02), plus the full null set. Of the other 20 not run in round 2, the steps 2–4 beam study ran 2 through its Stage 2, tuned its Stage-2 score on 3 and stopped 1; fishin and vibeace are used up, and no clean librosa-brahms role is left. The 20 roles run in round 2 now count as development data.
   - Then roles 2–3; eligibility by LR-frame count; and the decoy test rerun with a blind front end. The ≥ 9 LR-frame threshold was chosen after the fact in steps 2–4. In round 2, the roles with 9 or more LR frames produced the primary rule's only no-floor wrong accept (case 100), and the floor blocked all their true accepts.
5. **Registration and held-out data, for both pipelines.**
   - Freeze each pipeline, with a recorded hash, before it sees held-out data.
   - **Held-out data:**
     - a sealed synthetic set from new music with a broadcast-like mix: TCX20 about a third of frames, HQ-heavy, and an escape-LSB share like the 3205 kHz capture's. It needs enough decisions to bound false accepts: about 300 per pipeline with none wrong gives a 95% upper bound near 1%;
     - the new prospective recording.
   - TEST is spent, and syn-test is reserved for A4.
6. **B · Text-key coverage, plus a key audit.**
   - Coverage multiplies everything above, and both pipelines need role 0 as their reference.
   - Run the exact TCX20 and HQ gates over every text-key set as a cheap audit before any key enters a dataset.
7. **C, then the handoff's Track B.**
   - *Done 2026-12-01:* the seed scan finished with no match and was reviewed, so C is closed ([key-sweep results](../examples/nov30/key-sweep/results.md)).
   - Turn the ad-hoc aux96 public-key check from the key sweep into a receipted script.
   - Build a dataset of full 43-byte keys only after a pipeline has a measured false-accept rate. Each key is an unverified label until then.
   - Then test what C could not: relations between `ks[16..42]` and `ks[0..15]` over many labels, second-counter-block constructions, and whether aux96 depends on the full mask.
8. **D (reference audio) and E (receiver).** Unchanged from the [IQ-only roadmap](iq-only-roadmap.md).
