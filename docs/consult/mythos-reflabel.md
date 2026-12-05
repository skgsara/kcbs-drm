# Consult: labelling hidden key bytes from the KCBS-3 stream reference

December 5. A design memo for the experiment session on `claude/funny-brahmagupta-uipedz`. Nothing was
run for it, and no audio or IQ was opened.

**Sources.** **[repo]** marks a fact read in this repository (the files named in the brief, the
December 3 README, the key-sweep results, the roadmap). **[spec]** marks my memory of TS 26.445 /
26.443, not checked against the source here: confirm each one in `work/ref/evs` before relying on it.
Unmarked statements are my judgement.

**Disclosure.** One recursive `grep` for earlier GF(2) tests ran from the repository root over `*.md`
and `*.py`. It therefore traversed `contrib/kcbsdrm/reference/` and `keys/`. Its output was filtered to
drop those paths and nothing from them was shown. Record it with the session's hygiene notes.

## Decisions in short

1. **Go ahead, with one change to step (2).** Use the stock encoder, but read its *unquantised* LP
   analysis (end-frame LSF, open-loop pitch) through a trace hook. Do not use its quantised indices.
   A separate hand-written LPC analysis is not better.
2. **Align in the parameter domain, not on waveforms.** The clear fields of all 60 slots (mode byte,
   Es_pred, sf0 gain, GENERIC sf2/sf3 pitch) give alignment, drift tracking and a per-group "the
   stream really carries this" gate without any key. About ±1 ms is enough.
3. **Labels are per key bit, with a margin, and come from the reference term only.** No codec
   continuity in the label score, or the comparison with v3 is circular.
4. **The plan overstates what can be labelled.** Expect reliable labels for roles 2–3 j0, j1 and the
   top bits of j2: about 38–40 of the 216 hidden bits. Gain bits are doubtful, fixed-codebook bits are
   out, and transform-frame bytes need a feasibility probe first. "Full 43-byte keys for hundreds of
   groups" will not happen from this route.
5. **Run the GF(2) test anyway, per target bit.** It costs seconds and needs no full keys. I put the
   chance of a hit at a few percent at most. Design it for label noise and for too few rows (Q3).
6. **Measuring v3 on these labels is worthwhile as a descriptive check**, if the analysis is written
   down before the comparison and reported by stratum.
7. **First labels:** roles 2 and 3, GENERIC and VOICED words, j0 + j1. **First use:** refit the LSF
   solver's densities and re-ranker on real hidden roles. That is the shortest path to 0.60 speech.

## Q1. Is reference encoding sound?

**Yes, as an analysis front end. No, as a source of comparable indices.**

Why the encoder beats a hand-written LPC analysis:
- It applies the codec's own chain: resampling to the internal rate, high-pass, pre-emphasis, the
  asymmetric LP window with its lookahead, lag windowing and LSF conversion **[spec]**. The decoded
  LSFs you compare against live in exactly that domain. A re-implementation would have to reproduce
  each step and would add a bias of its own.
- LP analysis runs in pre-processing, before the ACELP/TCX/HQ decision **[spec]**. So the unquantised
  LSF exists for every frame, whatever core the stock encoder picks. Mode disagreement with the
  broadcast then does not matter.

Why not the quantised track:
- It adds a second, independent quantisation error to the comparison.
- It depends on encoder state the broadcaster's encoder did not share: the predictive/safety-net
  choice, the MA/AR predictor memory, coder-type hangover, the pitch tracker's history.
- The unquantised LSF has almost no state (filter memories only). Start encoding a second or two
  before each item and state stops being a concern.

**What to compare.** For each candidate plaintext pair, the `lsf_sweep` table already gives the decoded
16-dimension LSF from the frame's real predictor state **[repo]**. Add one table term: the density of
(decoded LSF − reference unquantised LSF). That reuses `key_scores` unchanged.

**Traps, in the order I expect them to bite.**

| trap | effect | handling |
|---|---|---|
| Different processing chains (EQ, level, limiter, band limits) between the stream and the DRM encoder input | systematic LSF bias, worst in the top dimensions | fit a per-dimension offset and residual scale on role-0 frames, where the true decoded LSF is known; or estimate a short equalising filter and apply it to the reference first. Fit per coder family |
| Predictor state for the frame being labelled | a true key decodes to a shifted LSF if the previous frame's LSF is wrong | role 2 follows role 1, whose j0, j1 are known, so its state is exact. Label role 2 first, then role 3 on top, as `lsf_joint` does **[repo]**. Check what the decoder does to the LSF memories after TCX and HQ frames **[spec: unsure]** |
| Near-miss keys | a wrong key is a fixed XOR, so a key that differs only in low lattice bits decodes to a nearby LSF | judge by per-bit flip margins, not only best against second best |
| INACTIVE words (0x74–77, 27% of the broadcast **[repo]**) and low-energy frames | the LSF follows each chain's own noise floor, not the programme | drop or down-weight them in the reference term. Report the coverage this costs |
| AAC pre-echo and coding noise | smeared onsets, noisy spectral valleys | weight frames by energy; expect transition frames to carry little. The 0–6.4 kHz band the LSFs describe is otherwise safe |
| HLS segment decoding | priming and pre-roll artefacts if segments are decoded one by one | decode each stream as one continuous file. The capture is gapless **[repo]** |
| Lag steps and junctions | up to 1.7 s steps; about 30 s at 22:14 where the DRM carried other material **[repo]** | align per item, drop a guard band around each junction, and apply the carriage gate below |
| Clock drift inside an item | two playout chains; 10 ppm is 4 ms over a 7-minute item | fit lag as offset + slope per item, or refit in 30 s blocks |
| Bandwidth switching | the LSF codebooks depend on bandwidth for NB against the rest **[spec]** | take `bwidth` and the internal rate from the decoder state as the sweep hook already does **[repo]**. Unquantised analysis is unaffected |
| VAD/DTX | none seen on air; INACTIVE words are a coder type, not SID | run the reference encoder with DTX off |
| Internal rate | at 13.2 kb/s ACELP runs at 12.8 kHz; 16 kHz starts at higher rates **[spec]** | one table. Assert it from the decoder trace |
| Stock decoder delay compensation | `EVS_dec` removes the codec delay by default **[spec]** | never derive the offset from the 32 ms figure; calibrate it |

**Calibrating the frame offset.**
- **Coarse**, to about ±20 ms: the existing log-mel matcher, per item.
- **Fine**: encode the reference at trial offsets in 0.25 ms steps over ±15 ms. Pick the offset that
  minimises the robust LSF distance to the exact role-0 decoded LSFs on active GENERIC and VOICED
  frames. Plot the curve. Its width is the accuracy the data can use.
- **Independent confirmation, key-free:** at the chosen offset, compare the reference encoder's pitch
  with the clear GENERIC sf2/sf3 lags, and its Es_pred with the clear Es_pred, on **hidden-role**
  frames **[repo: both fields are clear in every role]**. Then compare with role-1 LSFs, which the fit
  did not use.
- **Carriage gate per group:** the same clear-field agreement, thresholded. A group that fails gets no
  labels. This catches junctions and any stretch where the DRM left the stream's programme.

**Accuracy needed.**
- **LSF:** about ±1 ms. The analysis window is some 25 ms long **[spec]**, and a 1 ms slip moves the
  LSFs by a small fraction of their frame-to-frame change. Sample accuracy, as planned in step (1), is
  not needed and not achievable in a meaningful sense across two separate chains.
- **Pitch:** timing hardly matters; lag value accuracy does. The j2 key bits 1–0 move the lag by ¼–½
  sample **[repo]**, below the disagreement I would expect between two encoders' closed-loop searches.
  Expect bits 7–5 to label well, bits 4–2 with many voiced frames, bits 1–0 mostly not. Use a loss
  that tolerates octave errors in the reference tracker.
- **Gains:** the hard case. Code gain depends on level and on the innovation. Before labelling any
  gain bit, measure how well the reference encoder predicts the **clear sf0 gain index**. If that
  transfer is weak, do not issue gain labels from the reference alone.
- **Transform frames:** band energies tolerate ±1 ms. Coefficient signs would need coherence far
  below one sample through AAC and two chains. Assume that is not available until shown.

## Q2. When is a label trustworthy?

**Unit of a label:** one key bit, with its flip margin (best key against the best key with that bit
flipped, re-optimised, as `lsf_joint` stores **[repo]**). A 16-bit label is the conjunction.

**Truth tests on the same data (the acceptance evidence).**
- **Role 1 pseudo-hidden** is the matched proxy for role 2: exact predecessor, known j0–j4.
- **Role 0 pseudo-hidden** is a conservative proxy for role 3: its predecessor is a hidden role. It is
  also the only proxy with truth for j5–j10 and for every mode family.
- Fit calibration (bias, scales, thresholds) on some items and score on others. Do not split by
  receiver: both decode the same signal **[repo]**.
- Report exact 16-bit recovery, per-bit accuracy and coverage, each against margin and against the
  number of usable frames in the role.

**Nulls.**
- **Shifted reference (required):** the same pipeline with the reference moved by a few groups, and
  again with another item's reference. The truth is then absent, so every accepted label is false.
  This is the null v3's gate fails (58–83% accepted with the truth removed **[repo]**). Require under
  1% accepted bits.
- **Random-mask null** per frame, 100 replicates, as now. It bounds chance maxima but not a labeller
  that leans on codec priors, which is why the shifted reference is the main null.

**Checks without truth, on the real hidden roles.**
- **Split halves:** even and odd frames choose the same bit value. Weak for roles with few usable
  frames; treat it as a veto, not as proof.
- **Withheld codec evidence:** under labelled keys, the BER-flag and pre-sort inversion rates should
  equal those of exact role-0 frames (about 0.05 inversions **[repo]**). Wrong keys show each frame's
  base rate instead. Because the label score never used these terms, the mix estimates the false-label
  fraction of the whole label set.
- **Two receivers:** not independent evidence. Good slots are byte-identical on both **[repo]**. Use
  the pair to drop slots that differ and to pool slots for coverage. Do not count agreement between
  the two as confirmation of a label.

**Acceptable false-label rates.**

| use | tolerable rate | why |
|---|---|---|
| (4a) v3 accuracy, descriptive | ≤ 2% of 16-bit labels | with about 300 roles the sampling error is about 3 points; 2% sits under it |
| (4b) GF(2) relations | ≤ 0.5–1% per bit, strict-margin bits only | exact linear algebra breaks on one wrong row. See Q3 for the noise-tolerant design |
| (4c) training and validation | 3–5% for training; ≤ 1% for any held-back validation split | fitted densities tolerate some noise; a validation set does not |

Keep two tiers in the label file: **strict** (for 4b and validation) and **standard** (4a, training),
plus the raw margins so tiers can be redrawn.

## Q3. The GF(2) relation test

**Worth running: yes.** Cheap, and a hit would end the hidden-byte problem for every keyed group. But
be clear about the odds and the scope.
- **What exists [repo]:** the known 128 bits were tested as affine in the counter, in the trailer
  (rank 787 of 801, so nearly underdetermined), across consecutive keys, and with Berlekamp–Massey
  (`pair_keypredict.py`, key-sweep stage 0). Cipher and hash screens ran on 14 full keys.
- **What is new:** hidden bits against the same group's known bits. Fourteen rows could never test
  that; a few hundred can.
- **What a relation would require:** a generator that is linear over GF(2) with at most about 128 bits
  of state, or an affine key expansion. Everything measured so far says "block cipher or hash".

**Design.**
- **Per target bit, not per key.** Row = one group where that hidden bit has a strict label and
  `ks[0..15]` is solved. No full keys are needed.
- **Regressor sets, tested separately to keep the unknowns down:**
  - R1: the 128 known bits + constant (129 unknowns);
  - R2: counter bits + constant (33), in both byte orders and as a Gray code, plus the counter
    difference from the session's first group;
  - R3: R1 + R2 (161);
  - R4: the known bits of groups g−1 and g+1 (a keystream running across group boundaries).
  - Skip the trailer's 768 bits: too many unknowns for these row counts.
- **Rows.** An exact test needs rows ≥ unknowns + 40; chance consistency is then 2^−40 per test, and
  no further multiple-testing control is needed for a few thousand tests. So R1 needs about 170 strict
  rows per bit, R2 about 75 and R3 about 200. One morning may not reach R3. Labels from later
  development mornings can be pooled, since the test is per group; run it per day and pooled, in case
  the relation is keyed per day.
- **Label noise.** With per-bit error e, all n rows are clean with probability (1−e)^n, which is about
  29% at e = 0.5% and n = 250. So do not solve on all rows. Draw 200 random subsets of
  (unknowns + 30) rows, look for a consistent one, and validate any solution on the remaining rows.
  Agreement near 1−e is a hit; near 50% is nothing.
- **Controls.** Positive: plant an affine relation into the real label matrix, with the same missing
  pattern and a 1% flip rate, and require detection. Negative: derange the target rows across groups.
- **Low-degree extensions, only structured ones.** Full degree 2 in 128 bits has 8,256 monomials and
  is out of reach. Affordable instead:
  - *byte function test:* is `ks[t]` a function of one known byte, or of the XOR or sum of two? With
    300 rows about 176 row pairs share an input byte, and the null chance of equal outputs is 1/256.
    It only applies where a whole target byte is labelled (j0, j1);
  - *degree 2 within a window:* target bit against the 136 monomials of two known bytes, for
    position-aligned byte pairs only.
  - The least-significant bit plane of any affine relation mod 2^k is already covered by the GF(2)
    test.

**Reading the outcome.**
- **Null:** no small linear generator and no affine expansion links the labelled hidden bits to the
  known ones. It says nothing about a keyed cipher, and nothing about the unlabelled bits (fixed
  codebook, late bytes) beyond what their neighbours suggest. It supports the standing decision to
  treat the hidden bytes as not derivable.
- **Hit:** treat it as a development finding. Its confirmation is cheap and decisive: predict hidden
  bytes on untouched data under a protocol registered first, and count stock-decoder flags and LSF
  inversions on the hidden roles.

## Q4. Hygiene

- **Tag and store.** Label files carry a DEV-STREAMS tag, the labeller's commit, input hashes, and the
  margins. They hold key bits, not audio, so they can live in the code tree if the owner agrees.
- **Never as truth or reference in a registered test.** They may train or tune solvers. Anything they
  train is a new version with its own freeze. v3 stays frozen and is only measured.
- **Circularity.** Labels come from the reference term alone. If a combined score is ever used for
  training labels, store it as a separate column and never score v3 against it.
- **Repeated items.** Recorded items recur within a day and across channels **[repo]**. A later test
  session may air an item that is in the development labels. Keys would differ, but learned plaintext
  priors would have seen the content. A registered protocol should exclude test windows whose
  reference matches the development stream archive, by a fingerprint rule fixed in advance.
- **The labeller as a future instrument.** If a registered test is to use label accuracy as an
  endpoint, freeze the labeller with the protocol. Make its own validity part of the run: pseudo-hidden
  role-1 recovery and the shifted-reference null, computed on the test data, with a no-evaluation
  outcome if they miss fixed thresholds.
- **Is measuring v3 here worthwhile?** Yes. It would be the first truth for roles 2–3 on air; so far
  the only real proxy is pseudo-hidden role 1 **[repo]**. Conditions:
  - commit a short analysis note before the comparison: which label tier, which strata, which tables;
  - report by role, coder family and usable-frame count, with label coverage beside each figure.
    Roles that can be labelled are the easier ones, so the pooled figure flatters v3;
  - report v3's accept-rule precision and how often it accepts a key the labels contradict;
  - state that it decides nothing and changes no registered result.

## Q5. Ranked next steps after labelling

Ranked by expected movement toward the goals, with cost in mind.

1. **Refit the LSF solver on real hidden roles (speech).** The largest expected movement.
   - v3 scored 0.573 / 0.564 on November 28, and 0.612 / 0.567 with every solved key applied
     **[repo]**. Real-data top-1 is 0.55–0.67 against 0.93 on synthetic speech **[repo]**, so key
     accuracy on air is the gap.
   - Labels give what the December 3 handoff lists as open: transition densities with correlation
     across dimensions, fitted on broadcast speech with music beds, and a re-ranker trained on real
     roles 2–3 rather than on pseudo-hidden role 1.
   - Validate leave-one-item-out. Then freeze as v4 for a registered test on fresh mornings.
2. **Role 3's search, measured on air.** Truth in the top 32 was 93% on synthetic data **[repo]**.
   Labels show whether that limit holds on the broadcast and whether a wider list would pay. This
   comes free with step 1.
3. **Register the stream-referenced capture test.** The stream is a far cleaner eSTOI reference than
   AM. It needs the 07:00 KST carriage to repeat on other mornings, which the handoff already plans.
   Add the per-group clear-field carriage gate to the protocol.
4. **GF(2) and byte-function tests.** Low odds, trivial cost, decisive if positive. Run them as soon as
   strict labels exist; they do not wait for anything above.
5. **Transform-frame feasibility probe, on role 0 only (music).** Pseudo-hide role-0 bytes in TCX20
   and HQ frames, where all 11 bytes are known, and ask whether band-energy match against the
   reference recovers them, byte by byte in bitstream order. Decide on that before labelling any
   hidden transform byte. A positive result would give the first on-air truth for the TCX20 commit
   rules and a candidate evidence type for j10, which has none today **[repo]**.
6. **Music in general stays far.** The 25% line needs nearly every hidden byte exact on nearly every
   role **[repo]**. Labels do not change that; they only make the rules measurable on air.

**Which hidden bytes deserve real-data labels first.**

| order | bytes | why |
|---|---|---|
| 1 | roles 2 and 3, GENERIC (0x50–53) and VOICED (0x58–5b), **j0 + j1** | the intelligibility value sits here, j0 before j1 **[repo]**; the sweep tables exist; role 1 is a matched truth proxy; the labels feed step 1 directly |
| 2 | same roles and families, **j2 bits 7–5**, then 4–2 | same pass. Small eSTOI value (about 0.04) but audible; a wrong pitch key costs 0.024 **[repo]**, so real precision figures matter |
| 3 | roles 1–3, **gain bits of j5, j7, j9** | only if the clear sf0 gain transfer check passes. Otherwise leave them to the codec-only solver |
| 4 | **role 1, TCX20, j5–j8**, then j9 | after the role-0 probe. On-air truth for the frozen v2 gate and the leak curve (E1 failed at m = 4 **[repo]**) |
| 5 | roles 2–3, TCX20 early bytes; HQ envelope bytes | after 4. Exact HQ envelopes close only 3–5% of the music gap **[repo]** |
| not labelled | j3, j4 and the other fixed-codebook bits; TCX20 j10 and HQ fine structure unless the probe shows otherwise | the innovation does not transfer between two encoders; the repo already found these bits unidentifiable from codec structure **[repo]** |

## What I could not check

- Every **[spec]** item above, in particular the internal rate at 13.2 kb/s, the analysis window and
  lookahead figures, where LP analysis sits relative to the core decision, the bandwidth dependence of
  the LSF codebooks, and the LSF memory update after TCX and HQ frames.
- The speech/music and mode mix of the 22:00–22:26 UTC span, which sets how many roles can be labelled
  and how many rows the GF(2) test gets. Count ACELP active frames per role from the clear mode bytes
  before anything else; it is a five-minute job and it sizes the whole plan.
- The AAC bitrate and profile of the stream.
