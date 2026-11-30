# Review of the group's HQ blind-recovery handoff, and next steps (2026-11-30)

**Two checks the handoff did not use support its claimed key for group 43752489: an exact encoder-consistency gate, and a second continuity statistic it never selected on. In every two-byte enumeration around the key, no survivor of the gate beats the claimed value on either statistic. The only bits left open are the 3 fine-gain bits the handoff itself flags. It is the kind of joint, new-evidence method that A2 left room for.**

**It is still one group with no ground truth, checked only for local uniqueness. The "six gates" have no measured false-pass rate. The demonstrated pipeline reaches 1.2% of groups, and the pure-HQ extension it proposes would reach 26%.**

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
  - **The enumerations show local uniqueness only.** A wrong prefix with a wrong suffix has not been ruled out, and the margins are small: cosine 0.03–0.06.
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
- **Not proven:** there is no ground truth, wrong-prefix completions are untested, and the key is not a validated output of a frozen method.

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

  Everything in this review is therefore development evidence.
- **No still-sealed material was used.** No sealed task file, syn-test source or transfer truth was read. The census read only counters, CRCs and clear mode bytes of the March transfer dumps, and reports them separately.

## Next steps

In priority order. Steps 1–3 and 5 can start this week. Steps 2–3 run alongside A3.0, which is unchanged.

1. **Reply to the author.**
   - Send this review together with our probe (`examples/nov30/handoff-review/probe`).
   - Ask for their six tools, the intermediate pools (the 1,784 and 5,668 prefix lists and the Stage-4 survivors), the number of complete keys that reached Stage 5, and each gate's false-pass rate on rejected survivors.
   - Ask for the outcomes of every other group they tried, accepted or not.
   - Tell them their j10 classes reproduce from canonical termination alone.

   The questions, in English and Chinese, are in [questions-for-author.md](../examples/nov30/handoff-review/questions-for-author.md).
2. **A3.H: HQ whole-role recovery, registered (the handoff's Track A).** Build it from the parts that tested well, register and freeze it, and score it on held-out data.
   - **The pipeline:**
     - exact envelope decoding (`role0-labelled/envdec.c`), beam width ≥ 256, with fill validity as a soft penalty;
     - Stage-3 pre-ranking on exact prefix-determined bins;
     - canonical termination as the only hard gate;
     - selection on cross-role continuity and *acceptance* only if same-role continuity independently ranks the result first;
     - otherwise abstain.
   - **What it commits:** only bits that are provably determined. Fine-gain bits after the TCQ block are reported as unresolved.
   - **Start with role 1.** Its j0–j4 are text-revealed, so only six bytes are hidden, and role 0 gives an exact reference.
   - **Missing experiments, before any freeze:**
     - a fully blind end-to-end run on synthetic music with planted masks, without the oracle prefix the current tests give;
     - Stage 4 on decoy prefixes, to see whether wrong-prefix completions can outscore the truth;
     - a no-GSC replacement for Stage 2: a byte-by-byte beam over p12 → p21 on exact determined bins, as the handoff proposes.
   - **The metrics:** exact-role rate, false-accept rate and coverage. False accepts must be close to zero, because A1 shows HQ near misses are worse than concealment.
   - **Held-out data.** TEST is spent, and syn-test is reserved for A4. A3.H therefore needs its own sealed synthetic set from new music sources, plus the new prospective recording.
3. **Measure what HQ recovery buys, in A1's harness.** Commit the recovered bytes of HQ roles and fill the unresolved fine-gain bits with any member of the gate-passing class, then compare with concealment.
   - If the fill costs little, a role with only fine-gain bits unresolved is usable audio. A1's "g" tier for late HQ bytes and the 33 dB difference SNR above both point that way.
   - This decides whether A3.H's output is worth building into the receiver.
4. **A3.1 revised: carry both evidence types to TCX20 (the handoff's Track C).** TCX20 is 33% of frames, and A2's open gap is there: j4–j8 rank well only when the later bytes are known.
   - **Hypothesis (a):** the spectral lines that the arithmetic decoder fixes before it reaches an unknown byte, scored by cross-role continuity, close that gap.
   - **Hypothesis (b):** the TCX20 arithmetic coder's termination and padding give exact late-byte constraints, as canonical termination does for HQ.
   - **First step, a cheap kill test:** source analysis of the 13.2 kbps TCX20 bit layout. Does an exact termination or padding constraint exist at all, or do leftover bits go to residual quantisation? Then build a probe and run a labelled syn-dev test.
5. **B · Text-key coverage, unchanged.** It multiplies everything above. A3.H needs `ks[0..15]` for role 0, which is the reference for role 1.
6. **C, then the handoff's Track B.**
   - Finish the paused seed scan first.
   - Turn the ad-hoc aux96 public-key check from the key sweep into a receipted script.
   - Build a dataset of full 43-byte keys only after A3.H has a measured false-accept rate. Each key is an unverified label until then.
   - Then test what C could not: relations between `ks[16..42]` and `ks[0..15]` over many labels, second-counter-block constructions, and whether aux96 depends on the full mask.
7. **D (reference audio) and E (receiver).** Unchanged from the [IQ-only roadmap](iq-only-roadmap.md).
