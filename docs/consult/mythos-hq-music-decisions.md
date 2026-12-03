# Consult memo · after the H3 pilots: close the HQ track, and a v4 sketch

2026-12-03, late. Follow-up to the [HQ music memo](mythos-hq-music-protocol.md). It answers three
questions from the experiment session after the H3 build and pilots
(`examples/dec03/h3/` on `claude/keen-tesla-rkap43`).

**What I read.** That folder's `README.md` and the recomputed tables in `critique.json`. I did not
open the pilot scripts, the per-frame file or any audio, and I ran nothing. Every pilot number
below is quoted from those two files. The estimates are mine and are rough.

## Decisions

1. **Do not register a music protocol for role-1 H3. Close it as "real, frame-specific, and
   negligible for the music target", with the pilot README as the descriptive record.**
2. **Do not build stage (ii) as a music method.** Exact envelopes for every hidden HQ frame would
   close about 3–5% of the gap to the music target.
3. **Keep one cheap by-product of stage (ii) in view:** the HQ envelope as independent evidence for
   the j0 and j1 key bytes that the speech listener searches for. Count first whether mixed groups
   exist.
4. **v4 is worth a one-day development rerun, not yet a freeze.** Its prize is bounded at about
   +0.01 eSTOI. Diagnose why role 3 misses before widening the list.

## 1. Role-1 H3: close, do not register

**Why not register.**
- **The effect on the product is below anything a listener or a rule can use.** Whole-stream LSD
  moves by −0.021 dB on synthetic music. The critique's broadcast estimate is −0.04 to −0.09 dB.
  The gap from the estimator to the target is 5.4 dB (8.92 to 3.516).
- **On music the keyed stream is not the output anyway.** Keyed decoding scores 14.28 dB on
  November 27 and the estimator 8.92 dB. A per-group switch would choose the estimator on music.
  H3 improves the arm that loses by 5 dB, by under 0.1 dB.
- **The ceiling is low too.** Decoding H3's frames *exactly* gives −0.30 dB over the stream. So the
  limit is the share of frames, not the estimator's quality.
- **A registration spends held-out data.** A fresh music reference is the scarcest thing this
  project has (the previous memo, section C). It should go to a method that can move the target.
- **The pilots already answer the scientific question.** Role 1's bits carry the frame's own
  envelope (shuffled envelope 3.5 dB worse, anchor 0.47 dB worse, 9 of 9 streams). The fine
  structure adds nothing (`h3_noise` ties). Half of the gain over keyed is level. A registered run
  would confirm a known sign on a quantity too small to matter.

**What to write in the descriptive note.**
- The three findings above, the two open biases, and the sentence "not registered, not held out".
- The measured per-frame LSD of an envelope-exact frame, 8.56 dB, against 0.98 dB for an exact
  frame. This is the floor argument of the previous memo, now measured: **7.6 dB of the 8.6 dB is
  fine structure**, which no envelope can supply.
- T4's failure as a property of the codec, not of the hook: the rule I wrote (±0.5 dB) assumed the
  decoder renders `2^band_energy`. It does not, in bands with a gain tweak or noise fill.

**If it is registered anyway**, freeze this and nothing looser:

| item | choice | why |
|---|---|---|
| primary | paired LSD, `h3` minus a dB-domain level-only arm, on the hooked slot plus the next slot | attainable, and it tests shape, the only part that is role 1's own information |
| threshold | at least half of the development effect on the same statistic, interval excluding 0 | the 1.0 dB passage rule in my memo cannot be met at this HQ share; withdraw it |
| reference | the all-good decode on synthetic held-out music | it is true in every slot. The recording reference gives a 2.5× larger effect because it rewards the hot bands, and that would be tuned bias |
| rendition offset | one per-band offset table, fitted on development streams, applied identically in every arm, pinned in the manifest | never refitted on test data |
| HARMONIC | ineligible, by rule, stated as a development-derived choice | +0.76 and +0.80 dB worse on both pilots; 61 frames is too few to fix it properly |
| controls | `h3_shuf` worse than `h3`; role-0 slots within 0.01 dB; all arms from one pinned binary | the decoder amplifies float-size differences |

## 2. Stage (ii), the role-2/3 envelope beam: not as a music method

**Rough ceiling, all hidden HQ frames given exact envelopes.**

| term | value | source |
|---|---|---|
| HQ share of slots on broadcast | about 0.27 | DEV, pilot README |
| eligible | 0.96 | pilot README |
| gain per hooked frame, role 1 | 0.37 dB | synthetic pilot |
| gain per hooked frame, mid-burst (roles 2–3) | 0.74–1.1 dB | DEV-B, reweighted and raw |
| spill into the next slot | ×1.85 for an isolated frame; I assume ×1.3 inside a burst | critique's gain split; the 1.3 is my guess |

- Role 1: 0.25 × 0.26 × 0.37 × 1.85 ≈ **0.045 dB**. This agrees with the critique's range.
- Roles 2–3 with exact envelopes: 0.50 × 0.26 × (0.74 to 1.1) × 1.3 ≈ **0.13–0.19 dB**.
- **Total about 0.2 dB, or 3–5% of the 5.4 dB gap.** A real beam would get less: about 90% of roles
  accepted, incomplete envelopes without j4, and stale parse state on roles 2–3.
- For scale: making *every* role-1 frame exact moves the synthetic stream by 2.59 dB, from 64% to
  48% equivalent erasure. One fully exact role is worth more than ten times all envelopes together.

**Conclusion.** The music target needs exact frames or a better estimator. Envelope side
information for the concealment is not a route to it, and the gate work it needs (truth-removed
control, false-accept pricing) is not paid back.

**Two uses of the same information that may be worth more than H3.** Both are suggestions, not
measured.
1. **Evidence for the speech keys.** A hidden role's key bytes are shared by its 15 frames in the
   group. The j0 and j1 key bytes that the LSF search looks for also unmask the start of the HQ
   envelope in that role's HQ frames. In a group that mixes speech and music, an envelope
   smoothness score on the HQ frames is evidence for the same bytes, independent of the LSF model.
   The 0xF9 crib (payload bit 0 is 0) is the one-bit version of this. **First step: count, on the
   DEV group sets, the hidden roles with at least 2 HQ frames and at least 4 ACELP frames.** If
   that is under a few percent of roles, drop this as well.
2. **Envelopes as input to the music estimator.** The estimator is the output on music. Role 1
   gives it an exact 22-band envelope for about a quarter of the HQ frames, and the shuffled
   control says those envelopes are specific to the frame. Whether the estimator can use them is a
   question for whoever owns it. I have not read it.

## 3. v4 sketch: role 3 at K = 64

**Prize and priority.** vb05 had the truth in role 3's top 32 for 93.0% of roles. K = 64 can add at
most 7 points on role 3, 3.5 points pooled. v3's primary went from 0.470 to 0.716 eSTOI on 93
points of top-1, about 0.003 per point. **So the ceiling is about +0.01 eSTOI.** The gap to `exact`
(0.940) lies elsewhere: j2 key bits are 0.78–0.80 right, and the late bytes are filled. v4 is cheap
insurance, not the next big step.

### Development measurements, in this order

All on development data: the DEV proxy, hyun02, am02, na02 and vb05 (spent as held-out, usable
here). Never session E.

1. **Why does role 3 miss?** Split role-3 roles by whether role 2's committed pair was right.
   Report truth-in-top-K for K = 32, 64, 128 in each half.
   - If the misses sit where role 2 was wrong, the cause is the predictor memory. Then K = 64 is
     the wrong fix. The fix is to carry role 2's two best pairs into role 3.
   - If the misses are spread evenly, widen the list.
2. **Recall and accuracy against K.** Paired per role: truth in list, top-1 after re-ranking,
   share accepted, correct among accepted. One table per data set, role 2 and role 3 apart.
3. **The re-ranker at K = 64.** Compare three variants by two-fold cross-capture on the DEV proxy:
   v3 as frozen (K = 32); v3's weights on K = 64 lists; a refit on K = 64 lists by the same recipe
   (signed, static dropped).
   - **The threshold must be re-derived in any case.** The confidence is a softmax over the list,
     so doubling the list changes what 0.7 means. Use the frozen band rule.
   - **Refit by default.** Keep v3's weights only if the refit is worse in cross-capture top-1.
     State this choice rule before looking.
4. **Nulls, at K = 32 and K = 64 side by side.**
   - **Random-mask null:** every frame of the role masked independently at random. Run search,
     re-rank and accept. Report the acceptance rate. It should be near zero at both K.
   - **Truth-deleted null:** remove the true pair, and every pair that decodes to the same LSF
     vectors, before the top K is cut. Acceptance here is the false-accept rate when the truth is
     absent. This is the number that widening can make worse.
   - **Natural misses:** among roles whose truth is outside the list, the share accepted. This
     population shrinks with K, but what remains is harder.
5. **Integrated check** on hyun02, as v3's protocol did, after threshold and policy are fixed.

**Go or stop.** Freeze v4 only if, on the synthetic sets pooled and on the DEV proxy separately:
role-3 top-1 rises with a paired interval excluding 0; correct among accepted on role 3 does not
fall; and the truth-deleted acceptance rate does not rise by more than its interval. If the gain
appears only as acceptance, stop.

### Held-out set

- **New speakers from a different programme than vb05.** More episodes of the same briefing would
  repeat presenters. Fix the rule before any download: a named Korean-language news podcast from
  another broadcaster, the first episodes dated after the freeze, 60–180 s of each, joined in feed
  order.
- **About 1,000 groups, twice vb05.** The expected effect is 2–4 points on role 3. With roughly 5%
  discordant roles, 487 groups would not resolve it.
- **Usability check as before:** at least 0.9 of words in the SWB ACELP mode-byte range, fixed
  before encoding.

### Pass rule

1. Role-3 LSF top-1: v4 above v3 on the same groups, exact McNemar test, one-sided p < 0.05.
2. Pooled top-1 (roles 2 and 3): v4 at least v3.
3. Correct among accepted, role 3: v4 at least v3 minus 1 point.
4. eSTOI, primary policy: v4 at least v3 minus 0.005. This is non-inferiority. The prize is too
   small for a superiority margin to be fair.
5. `shuffled_all_p_g` below `base`.
6. A failure is a failure of v4. Nothing is re-tuned.

### Real broadcast

- Its own prospective capture registration, after v3's capture evaluation has decided. v4 must not
  share v3's deciding run.
- Rule as v3's, with "v4's primary at least v3's primary" added.
- PWxDev's 37/44 to 42/44 is acceptance. It is quoted in the protocol as the motivation and
  nowhere as evidence. The `7l4iou` files stay unused until it is known that they are not
  session E.

## Corrections to my earlier memo

- **Stage (i) rule item 1** (1.0 dB over the passage) is withdrawn. It was derived from a level
  table and ignored the HQ share.
- **T4's ±0.5 dB rule** is withdrawn as a pass criterion. Clean bands at 0.000 dB are the plumbing
  proof.
- **`edct()` round trip.** The pilot found that the float transform's rounding is amplified by the
  decoder, and used a double-precision DCT-IV. The spec's steps 1 and 9 should say so.
