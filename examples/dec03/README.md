# December 3: which hidden ACELP bytes matter, and recovering them

With exact role-0 words from one IQ ([December 2](../dec02/README.md)), the next lever is the 27
hidden key bytes per group.

**Result:** three of the hidden ACELP fields can be recovered from codec structure alone, using the
exact role-0/1 neighbours:
- the LSF pair (j0, j1);
- the coarse pitch (j2);
- the gain-index bits of j5/j7/j9.

On synthetic KCBS-condition speech, recovering them lifts eSTOI from 0.472 to 0.692. That matches
the oracle for true j0–j2 and comes within 0.011 of true j0–j4. The fixed-codebook pulse bits cannot
be recovered, and no fill beats copying them from a neighbour.

**Frozen listener, evaluated once.** The listener in [live](live/) uses solved keys where the LSF
accept rule passes. It was frozen before evaluation ([protocol](live/protocol.md), commit `a111459`).
- **November 28 broadcast, against the AM simulcast:** **0.573 / 0.564** eSTOI on the two primary
  passages, up from 0.411 / 0.411 for the keyed listener.
  - Shuffled-key control: 0.284 / 0.288.
  - The no-accept-rule variant: 0.612 / 0.567.
- **Held-out synthetic reader:** 0.698, up from 0.478.

Both pass the pre-registered success rule. The 0.60 milestone is reached on one passage, and only by
the variant the rule did not choose.

Everything else here is development work:
- byte value measured on the real November 28 broadcast;
- probes on the two DEV captures;
- a synthetic set with full truth;
- the bit layouts the work rests on.

## 1. Bit layouts at 13.2 kb/s SWB ([acelp-fields](acelp-fields/), [pitch-byte](pitch-byte/))

A masked byte j covers frame bits 8+24j … 15+24j. The params decoder's field log on exact role-0
words gives:

| mode | LSF | pitch sf0 | sf1 | sf2 | sf3 |
|---|---|---|---|---|---|
| GENERIC 0x50–53 | 6–10, 11–25, 26–40, 41–42 | 10 b @54, lag 20 + i/4 | 6 b rel @99 | 9 b abs @140 | 6 b rel @184 |
| VOICED 0x58–5b | 6, 7–9, 10–12, 13–27, 28–42 | 10 b @52, lag 17 + i/4 | 5 b rel @97 | 5 b rel @145 | 5 b rel @185 |

Relative lags are `round(previous) − d + i/4`, with d = 8 (6 b) or 4 (5 b), and the window clamped to
the lag range. This reproduces the decoder for 95–100% of frames, and every mismatch is at the range
edges.

Consequences:
- Byte j2 is GENERIC sf0 index bits 7..0, or VOICED sf0 index bits 5..0 followed by two non-pitch bits.
- GENERIC sf2 and sf3 lie in clear bits, so every GENERIC frame's last-subframe lag is known, even in
  a hidden role.
- In VOICED frames, sf1–sf3 are clear deltas from sf0, so j2 fixes the whole contour.

## 2. What a byte is worth on air ([byte-value](byte-value/))

Every ACELP role-0 word of the keyed November 28 stream (2,840 words) is degraded in one masked byte
class. Scores are primary-panel eSTOI against the 6100 kHz AM simulcast, with the lag chosen on the
secondary panels. The baseline is 0.411 / 0.411.

| degradation | neighbour fill (the role-1 word's byte) | one random XOR per group and byte (3 seeds, mean) |
|---|---|---|
| j0 | 0.301 / 0.321 | 0.271 / 0.296 |
| j1 | 0.358 / 0.359 | 0.355 / 0.359 |
| j2 | 0.373 / 0.392 | 0.371 / 0.374 |
| j3 | 0.410 / 0.404 | |
| j4 | 0.404 / 0.408 | |
| j0 + j1 | 0.282 / 0.301 | 0.257 / 0.275 |
| j0–j2 | | 0.228 / 0.247 |
| j0–j4 | 0.257 / 0.285 | |
| all ACELP role-0 words erased | 0.257 / 0.283 | |

The random-XOR column is what a falsely accepted key byte does: one fixed wrong XOR across the
group's words.
- A wrong j0, or a wrong j0 + j1, is no better than concealing the words.
- A wrong j0–j2 is worse than concealing them.
- A wrong j2 alone costs only about 0.04. eSTOI barely sees pitch errors, so for this target the
  decode gate belongs on the LSF bytes. A wrong pitch is still audible, which is why A1's
  energy-based map ranks j2 first.

The intelligibility value sits in j0 and j1, in that order.

## 3. Pitch byte identification on DEV ([pitch-byte](pitch-byte/))

[`pitch_dev2.py`](pitch-byte/pitch_dev2.py) builds the exact candidate contour for each of the 256 key
values and scores three terms:
- the transition from the previous frame's sf3, where it is known;
- the transition into the next frame's sf0;
- for GENERIC, the in-frame step to the clear sf2.

Densities are trained on the other capture's exact role-0 → role-1 pairs. Two pseudo-hidden contexts
are tested:
- role 1 (key byte `ks[13]`; exact role 0 on the left), standing in for role 2;
- role 0 (`ks[2]`; exact role 1 on the right, and on the left only a GENERIC role 3's clear sf3),
  standing in for role 3.

Whole-byte top-1 is only 6–14%. The low key bits move the lag by ¼–1 sample, which is less than the
natural frame-to-frame pitch movement. Per bit, across both captures and both contexts:

| key bit | correct at margin ≥ 0 | correct / coverage at flip margin ≥ 4 |
|---|---|---|
| 7 | 0.95–0.98 | 0.98–1.00 / 0.82–0.91 |
| 6 | 0.92–0.95 | 0.99–1.00 / 0.66–0.82 |
| 5 | 0.87–0.94 | 0.99–1.00 / 0.57–0.67 |
| 4 | 0.77–0.83 | 0.96–1.00 / 0.25–0.43 |
| 3 | 0.72–0.75 | 0.95–1.00 / 0.06–0.26 |
| 2–0 | about 0.5 | no coverage |

The coarse lag is identifiable and the fine lag is not. Since a wrong j2 costs little eSTOI, the
fine bits can take their best-scoring value.

([`pitch_dev.py`](pitch-byte/pitch_dev.py) was the first, index-only version.)

## 4. LSF bytes on DEV ([lsf-pair](lsf-pair/))

[`lsf_scan.py`](lsf-pair/lsf_scan.py) runs the params decoder over DEV groups. At each pseudo-hidden
frame it evaluates all 256 values of one masked byte and keeps each candidate's decoded end-frame
LSF vector and decoder flags. [`lsf_score.py`](lsf-pair/lsf_score.py) scores four terms:
- decoder validity;
- LSF transitions to the received ACELP neighbours;
- the number of gaps at the 70 Hz reorder clamp, which fires on about 13% of exact frames.

One byte at a time does not work. j0 holds the stage-1 low bits and the top of the lattice index, and
j1 holds the rest of the lattice index, so the pair is not separable. An alternating search
(`lsf_solve.py`) converged to confident wrong answers.

### Joint (j0, j1) search ([`lsf_sweep.py`](lsf-pair/lsf_sweep.py), [`lsf_joint.py`](lsf-pair/lsf_joint.py))

The patched decoder runs `lsf_end_dec()` for all 65,536 plaintext pairs at each hidden frame, from that
frame's real predictor state, and restores the state after each call. Per frame, each pair is scored
by:
- the decoder's BER flag;
- pre-sort inversions;
- Laplace distance to the nearest exact role-0/1 ACELP frame on each side (up to 3 frames away), with
  per-lag scales fitted on the other DEV capture.

A key pair is scored by summing over the role's frames, `S(k0, k1) = Σ t[(c0 ^ k0) << 8 | (c1 ^ k1)]`.
The top 32 pairs are then re-scored by decoding the whole group and measuring the decoded LSF chain.
This fixes role 3, whose right-hand role-0 anchor is itself predicted from role 3. Role 2 is solved
first, and role 3 is solved on top of it.

Accept rule, from the Mythos consult: the best score beats the maximum of 100 random-mask null keys,
and the even and odd halves of the role's frames pick the same pair.

Synthetic hidden roles, 500 groups ([section 8](#8-what-the-solvers-are-worth-on-synthetic-speech-synsyn_listenpy)):

| role | top-1 (j0, j1) | truth in chain top-32 | beats null | halves agree | accepted | correct among accepted | correct among rejected |
|---|---|---|---|---|---|---|---|
| 2 | 0.942 | 0.996 | 0.994 | 0.786 | 0.786 | 0.992 (3 wrong) | 0.757 |
| 3 | 0.940 | 0.966 | 0.976 | 0.736 | 0.736 | 0.989 (4 wrong) | 0.803 |

## 5. Pitch byte j2 on synthetic hidden roles ([`pitch_solve.py`](pitch-byte/pitch_solve.py))

The section 3 scorer runs with the anchors available in a live group:
- role 1's full contour (j2 known);
- every GENERIC frame's clear sf2/sf3;
- role 0's sf0 at lag 1 or 2;
- the GENERIC in-frame step.

Role 2 is solved first, and its contour then anchors role 3. Over 491 / 492 synthetic hidden roles:

| role | byte top-1 | bits 7–5 all right | bit 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 0.165 | 0.866 | 0.89 | 0.90 | 0.92 | 0.88 | 0.79 | 0.69 | 0.56 | 0.49 |
| 3 | 0.152 | 0.852 | 0.90 | 0.90 | 0.90 | 0.88 | 0.88 | 0.65 | 0.56 | 0.50 |

## 6. Gain bits of j5, j7, j9 ([gain-bytes](gain-bytes/))

At 13.2 kb/s, GENERIC and VOICED code one 6-bit index per subframe through `gain_dec_mless()`:
- the pitch gain is `gain_qua_mless_6b[2i]`;
- the code gain divided by the innovation gain is `gain_qua_mless_6b[2i+1] · 10^(Es_pred/20)`, which
  does not depend on the unknown pulses.

Es_pred is clear: GENERIC bits 50–53 (4b), VOICED 47–51 (5b). The gain fields sit at:
- GENERIC: 93, 134, 178, 227;
- VOICED: 91, 139, 179, 227.

Thirteen key bits reach them: j5 bits 1–0 (GENERIC sf1), j7 bits 5–0 (sf2) and j9 bits 4–0 (sf3).
sf0 is clear in every role.

[`gain_solve.py`](gain-bytes/gain_solve.py) scores all 8,192 values of those bits. The score is the
log-density of the subframe-to-subframe changes in pitch gain and in log normalised code gain. It
includes the transition into the next frame's clear sf0 and, where the previous frame is exact, the
transition from its sf3. Densities are trained on DEV exact role-0 words.

| target | n | all 13 bits | mean per bit | per bit at flip margin ≥ 4 / coverage |
|---|---|---|---|---|
| synthetic role 1 | 488 | 0.566 | 0.89 | 0.97 / 0.75 |
| synthetic role 2 | 488 | 0.537 | 0.88 | 0.97 / 0.75 |
| synthetic role 3 | 490 | 0.541 | 0.89 | 0.97 / 0.73 |
| DEV 12:46 role 0, pseudo-hidden (trained on 04:48) | 276 | 0.529 | 0.87 | 0.96 / 0.70 |
| DEV 04:48 role 0, pseudo-hidden (trained on 12:46) | 163 | 0.460 | 0.84 | 0.97 / 0.58 |

The DEV proxy is harder than the live case. A pseudo-hidden role 0 has no exact neighbour on its left
(role 3), so it gets only one transition per frame boundary.

## 7. Fixed-codebook bits: not identifiable, and no better fill ([fcb](fcb/))

The masked bytes also carry FCB pulse bits:
- GENERIC: j3, j4 bits 5–0, j5 bits 7–2, j6, j7 bits 7–6, j8, j9 bits 7–5;
- VOICED: about the same, plus j2 bit 0 and all of j4.

The codebooks are 28 bits for sf0–sf2 and 36 bits for sf3 (VOICED sf1 is also 36). Both use fixed
per-track bit fields: 2+2+1+1 or 2×4 pulses, combinatorial track states.

[`fcb_dump.py`](fcb/fcb_dump.py) dumps every subframe's adaptive excitation v from a patched decoder
and ports the index decoder. The port matches the decoder's pulse signs on 812 of 840 subframes; the
rest differ only through pitch sharpening.
- **Identification ([`fcb_probe.py`](fcb/fcb_probe.py)):** XOR each byte's FCB bits and ask whether
  the true value best aligns its pulses with |v| or with signed v, summed over the role's frames.
  Even with the exact past, the true byte's median rank is about half (e.g. j3: 120 of 256). There is
  no signal, as expected: the innovation is coded against the target after the pitch contribution
  is removed.
- **Fill alternatives:** both were tested on synthetic, 40 groups, on top of the solver policy below
  (0.590).

  | fill | eSTOI |
  |---|---|
  | code gain × 0.7 (same pitch gain) | 0.589 |
  | code gain × 0.5 | 0.583 |
  | code gain × 0.3 | 0.573 |
  | unknown pulse bits chosen to correlate with v ([`fcb_fill.py`](fcb/fcb_fill.py)) | 0.593 |
  | voicing-conditional gain substitution (`_vc50`): where the decoded pitch gain is ≥ 0.5, the gain index with the smallest code gain at pitch gain √(gp² + gc²·Ec/Ev), which keeps the excitation energy | 0.586 |
  | the same at pitch gain ≥ 0.7 (`_vc70`) | 0.586 |
  | the same without the energy compensation (`_vn50`) | 0.583 |

  None beats the neighbour copy. The gain substitution rewrites 82% of the subframes with unknown
  FCB bits. It also slightly raises the band-envelope error, 4.85 dB against 4.80 (mean absolute
  1/3-octave band-energy error, active 32 ms frames).
- **Where the FCB damage comes from.** Same 40 groups. Each run starts from true j0–j4 in roles 2–3
  (0.608) and makes one role's remaining bytes exact
  ([`syn_listen.py`](syn/syn_listen.py) `orx_<role 1>_<role 2>_<role 3>`):

  | made exact | eSTOI | gain |
  |---|---|---|
  | nothing | 0.608 | |
  | role-1 late bytes j5–j10 | 0.655 | +0.047 |
  | role-2 j5–j10 | 0.646 | +0.038 |
  | role-3 j5–j9 | 0.643 | +0.035 |
  | role-3 j3–j5 only (subframes 0–1) | 0.613 | +0.004 |
  | role-3 j6–j9 only (subframes 2–3) | 0.632 | +0.024 |
  | roles 2 and 3 | 0.695 | +0.087 |
  | roles 1, 2 and 3 | 0.795 | +0.187 |

  The damage is spread over all three hidden roles, not concentrated just before the exact frame.
  The roles add up more than linearly: each wrong role also corrupts the excitation memory the next
  one starts from. Within role 3, the last two subframes carry most of it, as expected from the
  adaptive codebook's reach into the next role-0 frame.

## 8. What the solvers are worth on synthetic speech ([`syn_listen.py`](syn/syn_listen.py))

The synthetic set ([`make_syn.py`](syn/make_syn.py)) is 600 s of a Korean LibriVox reading (hyun02),
encoded exactly as KCBS does. It is cut into 500 groups with random 44-byte keys. eSTOI is measured
against the encoder input. Every policy keeps role 0 exact and role 1 j0–j4 exact, with j5–j10 copied
from the role-0 word before.

| policy (500 groups, 600 s) | eSTOI |
|---|---|
| `base`: roles 2–3 concealed (today's keyed listener) | 0.472 |
| `base_g`: + role-1 gain bits from the solver | 0.486 |
| `oracle_lsf`: roles 2–3 with true j0, j1; other unknown bytes from the nearest exact word | 0.626 |
| `oracle_j012`: true j0–j2 | 0.687 |
| `orc_0-4_none`: true j0–j4 | 0.703 |
| **`solver_all_p_g`**: solved (j0, j1), j2 and gain bits in every hidden role, plus role-1 gains | **0.692** |
| `solver_p_g`: the same, roles 2–3 only where the LSF accept rule passes (others concealed) | 0.656 |
| `shuffled_all_p_g`: control, every role's solved keys taken from another group | 0.329 |
| `exact`: the clear stream | 0.890 |

The solvers recover what the oracle for j0–j2 gives, and the gain bits make up most of j3–j4's
value. Wrong keys are expensive: the shuffled control is 0.14 below concealment.

**What a wrong pitch key costs.** 40 groups, every solved role (`solver_all_*`):

| j2 in roles 2–3 | eSTOI |
|---|---|
| solved key (`solver_all_p_g`) | 0.591 |
| copied from the nearest exact word (`solver_all_g`) | 0.546 |
| an independent random key per group and role (`rndp_all_p_g`) | 0.522 |

A wrong j2 key costs 0.024 below the neighbour copy and a right one gains 0.045. Applying a pitch
key therefore pays whenever it is right more than about 35% of the time. v1 applies it without an
accept rule. With the LSF accept rule (`solver_p_g` / `rndp_p_g`) the numbers are 0.566 and 0.504.

Further oracles (40 groups, `orc_<roles 2–3 bytes>_<role-1 late bytes>`):
- true j0–j4 in roles 2–3: 0.608;
- all of j0–j10 in roles 2–3: 0.695;
- all of that plus role-1 j5–j10: 0.795.

So the remaining gap is mostly the unidentifiable FCB bits and the error they carry, through the
adaptive codebook, into the next exact frames.

## 9. The live listener ([live](live/))

[`hidden_listen.py`](live/hidden_listen.py) runs the three solvers on a `keyed_listen.py` output, using
only what is known live. It splices the recovered hidden-role words into the keyed listener's
timeline, after checking that its rebuilt `base` stream is byte-identical to the keyed stream.

Smoke test on the edogawa capture (76 accepted complete groups, no reference audio):
- `base` reproduces the keyed stream hash `3177cd2f…`.
- The solver policy adds about 2,050 hidden-role words.
- The real broadcast is harder than the synthetic set:
  - the accept rule passes 46% of role-2 and 58% of role-3 roles (synthetic: 79% and 74%);
  - the even/odd halves agree in 52% of roles (synthetic: 76%);
  - INACTIVE ACELP words (0x74–77) are 27% of the stream (synthetic: 12.5%).

**DEV proxy with truth, on the real broadcast.** Role 1 is pseudo-hidden, so its keys are known.
LSF top-1 is 0.666 and 0.553 on the two captures, against 0.84 for synthetic in the same geometry.
The accept rule still holds: 94% correct among accepted roles, though at only 26–30% coverage.
Accuracy among rejected roles is 0.49, so the frozen listener applies LSF keys only where the
accept rule passes (`solver_p_g`).

Two things lower real-data accuracy:
- roles with few active frames: 0.35–0.41 top-1 with 0–4 active frames, 0.67–0.72 with 10–15;
- per-frame evidence that is weaker overall than on clean read speech.

Choosing among the chain's top 32 by chain + table score would add about 2 points on DEV; v1 does
not adopt it ([`combine_top.py`](lsf-pair/combine_top.py)).

The protocol for the one held-out synthetic run and the one November 28 run is
[live/protocol.md](live/protocol.md).

### Results of the frozen runs

| run | base | `solver_p_g` (primary) | `solver_all_p_g` | shuffled control |
|---|---|---|---|---|
| held-out synthetic na02 (eSTOI vs encoder input) | 0.478 | **0.698** | 0.745 | 0.324 |
| November 28, 57–76 s (eSTOI vs AM) | 0.411 | **0.573** | 0.612 | 0.284 |
| November 28, 95–114 s | 0.411 | **0.564** | 0.567 | 0.288 |

On November 28, 129 of 211 role-2 and 149 of 210 role-3 LSF keys passed the accept rule (61% / 71%).
That is more than the DEV proxy's 26–30%: the live geometry has closer anchors and this programme is
mostly speech. Hidden-role ACELP words raise the kept slots from 6,289 to 10,315 of 14,880.

### Toward v2 (DEV only, not evaluated)

Two changes raise real-data LSF accuracy on the DEV proxy (role 1, both captures pooled, 490 roles,
each change trained on the other capture). Both are options in [`lsf_joint.py`](lsf-pair/lsf_joint.py)
and are off by default, which is v1:
- `--prior`: a per-coder-family prior over plaintext j0 and j1 values, from exact DEV role-0/1 words.
- `--combine-w`: pick from the chain's top 32 by chain + w × table score.

| solver | top-1 (j0, j1) | accepted | correct among accepted | correct among rejected |
|---|---|---|---|---|
| v1 | 0.620 | 0.286 | 0.943 | 0.491 |
| v1 + `--combine-w 0.5` | 0.637 | | | |
| `--prior` | 0.645 | 0.314 | 0.987 | 0.488 |
| `--prior --combine-w 0.5` | **0.684** | | | |

The accepted/rejected columns are blank for the `--combine-w` rows because they were scored offline
from the saved top-32. A v2 needs its own freeze and a fresh reference recording, since November 28
is spent for this method.

**A learned re-ranker for the top 32 ([`rerank.py`](lsf-pair/rerank.py)).** The truth is in the
chain's top 32 for 94% of DEV roles, but v1 picks it only 62% of the time. `lsf_joint.py
--save-cands` now saves every top-32 candidate's decoded LSF chain. A conditional-logit model over
the 32 candidates then combines seven features:
- v1's table and chain scores;
- the plaintext prior;
- full-covariance GMM densities, of each decoded LSF vector and of each consecutive pair at lags 1, 3
  and 4;
- the number of frames whose LSF decode raised BER_detect;
- the number of frames with pre-sort inversions.

Two folds: each capture is tested once, with the densities, prior and weights learned on the other.

| pick from the top 32 | 2026-11-25 12:46 (293) | 04:48 (197) | pooled (490) |
|---|---|---|---|
| v1 (chain) | 0.666 | 0.553 | 0.620 |
| chain + 0.5 × table | 0.669 | 0.589 | 0.637 |
| pair density alone | 0.703 | 0.741 | 0.718 |
| **re-ranker** | **0.799** | **0.817** | **0.806** |
| truth anywhere in the top 32 (ceiling) | 0.945 | 0.939 | 0.943 |

The re-ranker's softmax probability works as a confidence:

| accept rule | coverage (12:46 / 04:48) | correct among accepted |
|---|---|---|
| v1 (beats the null, halves agree) | 0.30 / 0.26 | 0.966 / 0.902 |
| re-ranker confidence ≥ 0.95 | 0.74 / 0.74 | 0.972 / 0.952 |
| re-ranker confidence ≥ 0.9 | 0.76 / 0.76 | 0.950 / 0.947 |
| re-ranker confidence ≥ 0.7 | 0.86 / 0.80 | 0.900 / 0.930 |

It gains at every amount of evidence (DEV, pooled):

| active (non-INACTIVE) frames in the role | roles | v1 | re-ranker |
|---|---|---|---|
| 0–4 | 106 | 0.387 | 0.547 |
| 5–9 | 150 | 0.647 | 0.860 |
| 10–15 | 234 | 0.709 | 0.889 |

The largest weight is on the inversion count. True LSF vectors have pre-sort inversions in about
1.1% of frames; wrong candidates in the top 32 have them in 13–19%. v1's table assumed 5% for true
vectors and weighted this term lightly. Everything here is DEV-only and nothing has been frozen.
`lsf_joint.py --rerank MODEL.pkl` applies a model fitted on both captures (`rerank.py fit`) inside
the search, so role 3 is searched with role 2's re-ranked key in place. It is off by default.

**Listener v2: frozen, then failed its held-out rule** ([live-v2/protocol.md](live-v2/protocol.md)).
v2 is v1 plus the re-ranker, accepting a role at confidence ≥ 0.7; the threshold and policy were set
from the DEV bands. It was frozen at `0cb1620`, then run once on am02, a new held-out reader:
*금수회의록*, LibriVox, 500 groups. v1 ran once on the same set for comparison.

| am02 | v1 | v2 |
|---|---|---|
| LSF top-1, pooled roles 2–3 | 0.948 | 0.931 |
| roles accepted | 77% | 95% |
| eSTOI, gated primary `solver_p_g` | 0.705 | 0.739 |
| eSTOI, every role `solver_all_p_g` | 0.748 | 0.744 |

v2 gains on the gated policy only through coverage. Its keys are worse on this reader: the
re-ranker overturned 44 correct picks, mostly at confidence above 0.9, and fixed 24. The
registered rule required v2's LSF top-1 to be at least v1's, so **v2 fails**.

On the development data the same model helped: DEV 0.620 → 0.806, hyun02 0.94 → 0.96. Every
feature subset tried (decoder-intrinsic only, without the prior, without the GMM densities) also
helps on DEV and hyun02. So the failure does not show on the development data.

**Diagnosis on am02 (after its evaluation; am02 is now development data).** 100 groups were re-run
with `--save-cands`. Where the re-ranker overturned a correct v1 pick, two features favoured the
wrong candidate every time:
- the static GMM density of LSF vectors, learned on DEV broadcast audio, by about 14 nats on
  average: a new speaker's true vectors can look atypical to it;
- v1's chain score, through a negative learned weight, a collinearity artefact of the DEV fit.

The inversion count and the table score favoured the truth. True vectors have inversions in 1.5% of
frames for this reader and 0.6% for hyun02.

Sign-constrained variants: quality scores weighted ≥ 0, counts ≤ 0, fitted the same way.

| re-ranker variant | DEV 12:46 | DEV 04:48 | hyun02 | am02 diagnosis (100 groups) |
|---|---|---|---|---|
| v1 pick (chain) | 0.666 | 0.553 | 0.941 | 0.930 |
| v2 (free weights, all features) | 0.799 | 0.817 | 0.960 | 0.910 |
| signed, all features | 0.795 | 0.817 | 0.967 | 0.905 |
| **signed, without the static density** | **0.840** | **0.812** | **0.964** | **0.950** |
| signed, without static density or prior | 0.843 | 0.787 | 0.955 | 0.950 |
| signed, decoder-intrinsic only | 0.816 | 0.706 | 0.954 | 0.965 |

**Listener v3: frozen, then passed its held-out rule** ([live-v3/protocol.md](live-v3/protocol.md)).
v3 is v2 with the signed re-ranker that drops the static density.
- Threshold 0.7 and the gated primary, set by v2's rules from the v3 DEV bands.
- Frozen at `d97961a`, then run once on vb05: 600 s from five VOA Korean news briefings, made of
  newsreaders, reporters and interviewees no version had seen. The selection rule was fixed before
  download.
- A Pansori TEDxKR set was tried first and rejected before any run. It is 16 kHz audio, so the
  encoder coded it as WB, which the listener does not handle.
- v1 ran once on vb05 for comparison.

| vb05 (487 groups) | v1 | v3 |
|---|---|---|
| LSF top-1, role 2 / role 3 | 0.914 / 0.918 | 0.951 / 0.918 |
| LSF top-1, pooled | 0.916 | **0.934** |
| roles accepted | 66% | 98% |
| eSTOI, gated primary `solver_p_g` | 0.652 | **0.716** |
| eSTOI, every role `solver_all_p_g` | 0.715 | 0.718 |
| eSTOI `base` / `shuffled_all_p_g` | 0.470 / 0.334 | 0.470 / 0.334 |

All four parts of the rule are met:
- primary at least base + 0.10;
- shuffled below base;
- primary at least v1's primary + 0.01;
- pooled top-1 at least v1's.

**v3 passes.** The gain is on role 2: 26 picks fixed, 8 lost. Role 3 is level with v1. The truth was
in the top 32 for only 93% of role-3 roles, against 99% for role 2, so the search, not the
re-ranker, limits role 3. As with v2, most of the gated eSTOI gain is coverage. v3's keys are only
slightly better when every role is applied.

Two runs outside v3's rule:
- **v2 on vb05 (descriptive).** Pooled top-1 is 0.900, below v1's 0.916, so v2's am02 failure
  recurs on new speakers.
- **v3 on November 28 (post hoc, descriptive).** The panels score 0.617 / 0.567, the same as v2.
  November 28 cannot claim the 0.60 milestone for any version.

A prospective real-broadcast test still needs a new capture.

**Ruled out for real data:** the November 19 wideband captures contain the 6100 kHz AM channel, but
an earlier study found its modulation unusable as a reference, and that programme was music
([nov19-same-iq-reference](../dec01/direct-acoustics/nov19-same-iq-reference/README.md)). A
prospective real-data test still needs a new 6140 kHz IQ capture of speech with a simultaneous
6100 kHz AM recording.

## 10. The prospective capture test of v3 ([capture](capture/), [carousel-v1](carousel-v1/), [sessM-desc](sessM-desc/))

**The protocol.** The real-broadcast test of v3 was frozen at `b39d8cc`
([protocol](capture/protocol.md)). It records 6140 kHz IQ and 6100 kHz AM from two Japanese UberSDR
receivers, picks speech passages from the transport alone, and scores v3 against the AM simulcast.

**Session 1** (2026-12-03, 12:55–14:03 UTC) gave **no evaluation**: no segment met the passage rule
([addenda](capture/addenda.md)).
- Yokohama's reception was poor, and the programme was mostly music.
- Edogawa's reception was almost nil.

**Session M (opened), with the frozen harness applied descriptively:** void at the alignment check
on both segments ([results](sessM-desc/results.md)).

**Carousel-v1 arm M.**
- **Period change.** Session M's carousel period changed from 897 to 601 between 21:41 and 21:55 UTC,
  which explains B0's session-M signature.
- **Solver coverage.** The per-group solver keys 92% of complete groups ([results](carousel-v1/results.md)).

**Diagnosis** ([amendment 2](capture/amend2/amendment.md), sections 1–3).
- **The centre.** The frozen alignment centre ignored a late first group, up to 172 s late in session 1.
- **The reference.** At the Japanese receivers, three carriers share 6100 kHz:
  - KCBS's own carrier sits about 55 Hz low. It was November 28's reference, and was received in
    session 1 only until about 13:08 UTC.
  - Two stronger stations carry other programmes.
  - The frozen envelope reference follows the strongest carrier.

**Amendment 2,** registered before session 2, changes the following for sessions 2–4:
- **Reference.** Coherent detection on KCBS's line.
- **Carrier screen.** It runs per minute and uses the AM channel alone. KCBS's line must be at least
  20 dB over the median and at least 10 dB over any other carrier, in every 60 s block. November 28
  passes, and every session-1 segment fails.
- **Centre.** It comes from the group-counter clock, with a consistency check.
- **Reference check, before any listener.** The alignment peak must reach at least 0.45, calibrated on
  November 28 with added noise, and every primary window must agree with the AM.
- **Sessions.** Sessions 3 and 4 are added on December 4.

The first scored run decides. [Handoff and runbook](../../docs/handoff-2026-12-03-evening.md).
