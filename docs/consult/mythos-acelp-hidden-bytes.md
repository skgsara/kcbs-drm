# Consult memo · identifying hidden ACELP early bytes (roles 2–3, j0–j4)

2026-12-03. Design only; nothing here was run. Written for the experiment session on
`claude/confident-feynman-iuicnp`.

## Summary

1. **Score decoded parameters, not waveforms.** At 13.2 kb/s the ACELP parameters that sit in
   j0–j2 (end-frame LSF, first-subframe pitch) decode almost statelessly, while the waveform
   entering every hidden frame is corrupted by the previous frame's unknown late bytes. I expect
   frame-edge synthesis continuity to be the weakest evidence here and LSF/pitch trajectories the
   strongest.
2. **The unknown is a key byte, not a frame.** Every frame contributes a table of scores indexed
   by its own *plaintext* byte; a key hypothesis only permutes the tables (`p = c XOR v`). This
   makes the search exact, cheap, mode-agnostic, and gives a free, item-specific null.
3. **Commit key bits, not key bytes.** XOR is bitwise. Pitch and LSF bits are identifiable;
   algebraic-codebook pulse bits essentially are not. Commit the bits with evidence, guess the rest.
4. **Accept on three things together:** a per-item randomisation null (per-frame random masks),
   a per-bit flip margin, and split-half agreement between disjoint frame subsets. The last one
   also works on real hidden roles, where no truth exists.
5. **Run a one-day identifiability census on pseudo-hidden role 1 before building anything.**
   If pitch continuity alone does not put the true j2 first in most voiced-rich groups, stop.

## Update · the December 3 byte-value measurement narrows the target to six bytes

The experiment session measured, on the real November 28 broadcast, what a neighbour-filled
masked byte costs in exact ACELP role-0 words (the byte is taken from the role-1 word after it).
Primary-panel eSTOI against AM, baseline 0.411 / 0.411. I read j0–j2 in
`examples/dec03/byte-value/scores.json` on `claude/confident-feynman-iuicnp`; the other rows are
as reported to me.

| replaced | eSTOI | loss |
|---|---|---|
| j0 | 0.301 / 0.321 | about 0.10 |
| j1 | 0.358 / 0.359 | about 0.05 |
| j2 | 0.373 / 0.392 | about 0.03 |
| j3 | 0.410 / 0.404 | none |
| j4 | 0.404 / 0.408 | none |
| j0 and j1 | 0.282 / 0.301 | about 0.12 |
| j0–j4 | 0.257 / 0.285 | about 0.14 |

**What it settles.**
- The scope is j0–j2 of roles 2 and 3: `ks[22..24]` and `ks[33..35]`. j3, j4 and the late bytes
  are filled. This drops the `Q_i[p4]` table, step 2's "j4 given j2", and the j4 pitch-bit row
  of the policy table.
- For intelligibility the LSF bytes dominate, and j0 matters about twice as much as j1. This is
  the opposite order from A1's energy-based map, where j2 was the must-exact byte.
- A wrong j0 or j1 in one frame in four costs a quarter of the baseline score, so a wrong LSF
  commit is clearly worse than abstaining. Concealment stays the fallback.

**What it does not settle: the cost of a wrong j2.** The test understates it, for two reasons.
A neighbour's pitch byte is a favourable wrong value, because adjacent lags are close in voiced
speech; a wrong *key* byte applies one fixed XOR to all 15 frames and gives unrelated lags.
And eSTOI is largely insensitive to pitch, while A1 measured 45–57 EERF for a random wrong j2.
So I keep "commit or conceal, never guess" for j2. To price it properly, repeat the same
experiment with one random XOR per group and byte, which is exactly what a false accept does.
That run also gives the eSTOI cost per false accept, from which a tolerable false-accept rate
follows instead of being assumed.

**Prioritised design for the six bytes.** Per role there are two decisions.

| | LSF pair (j0, j1) | pitch byte (j2) |
|---|---|---|
| hypotheses | 65,536, joint | 256 |
| evidence | pre-reorder ordering, index validity, trajectory to anchored neighbours, forward link into the next role 0, selector-bit rate | lag transition to the neighbour's contour, weighted by first-subframe pitch gain |
| needs neighbours | partly: ordering and validity are self-contained | entirely |
| needs state | LSF predictor memory | none (if 1.1 confirms) |
| value (this measurement) | high | low on eSTOI, unpriced otherwise |
| order of work | first | second |

1. **Build the LSF pair first.** It carries most of the measured value and has two terms that
   need no neighbour and no density model, so it can be tested before any training.
2. **Decide the pair hierarchically for confidence, exhaustively for search.** Search all 65,536
   keys. Then report three decisions: the j0 byte (marginalised over j1), the j1 byte given j0,
   and each bit's flip margin. Since j0 is worth twice j1, a role with j0 committed and j1 at
   its best-scoring value is still worth decoding; the reverse is not.
3. **Role 2 before role 3**, as before. Role 3's LSF evidence improves once role 2's LSF is
   committed (its predictor memory becomes exact), and the role-3 → role-0 forward link is the
   only term that tests role 3 against a fully exact frame.
4. **Decode gate per role:** j0 committed and j2 committed. Otherwise conceal the role's ACELP
   frames. If the random-XOR run shows a wrong j2 is cheap on real audio, relax the j2 half of
   the gate; do not relax it on this measurement alone.
5. **Controls, unchanged from section 2**, applied per decision: the per-frame random-mask null,
   shifted context, wrong text key, planted positive, and the split-half audit on real hidden
   roles. Add the random-XOR cost run above as the control that prices an error.
6. **First experiment, revised:** on the DEV fit split, pseudo-hide role 1's j0–j2 and report the
   true key's rank for the (j0, j1) pair under the ordering term alone, then with trajectory
   added, and for j2 under the lag transition. If the ordering term alone ranks the true pair
   in the top few of 65,536 on speech groups, the LSF half of the problem is in good shape.

One caution on reading the table: the replaced frames were exact role-0 words whose own late
bytes were right. A real role-2 or role-3 frame will also have filled late bytes, so the gain
from committing j0–j2 there is not simply the inverse of these losses.

## What I verified and what I did not

- **Verified by reading (this container):** the December 3 handoff, the dec02 README, the A1 and
  A2 results, the roadmap sections, the four named scripts, and `census-nov28.json`, which I
  parsed. Every field-to-byte statement below that cites the census comes from that file.
- **Not verified:** this container has no `work/` tree, so no EVS source and no decoder binary.
  Every statement about EVS internals (predictor modes, bit widths, what is stateless) is **from
  memory of TS 26.445/26.443** and is marked *(memory)*. Timings are estimates. Check each
  against the source before relying on it; section 1.1 lists the checks.

## Census facts the design rests on

From `census-nov28.json` (3,435 exact role-0 words; ACELP is 83% of them: GENERIC 1,108,
VOICED 719, GSC 770, TRANSITION 238, 0x98–0x9b 28):

| mode | j0 | j1 | j2 | j3 | j4 | masked gain reads |
|---|---|---|---|---|---|---|
| GENERIC 0x50–53 | LSF (2 reads) | LSF | 1 pitch read | pulses | pitch + LP-filter flag + pulses | j5, j7, j9 |
| VOICED 0x58–5b | LSF (3 reads) | LSF | pitch + LP-filter flag + pulses | pulses | pulses | j7, j9 |
| TRANSITION 0x60–63 | LSF, plus `tc_classif` in 0x60/0x61 | LSF | `acelp_core_dec:444`, `tc_dec`, `FEC_dec_class` | pulses | varies by subtype | varies |
| GSC 0x74–77 | LSF | LSF + `lsf_mid_dec` + `decod_audio:54` | pitch (1.6–1.75 reads per word) + GSC gains | GSC gains | range decoder from here on | none |

Consequences I infer from the table:
- In GENERIC and VOICED exactly **one** pitch read touches j2, and the other subframes' pitch
  reads are either in j4 (GENERIC) or entirely clear (VOICED). So once j2 (and j4's pitch bits)
  are right, the whole pitch contour of the frame is exact.
- Only 3 (GENERIC) or 2 (VOICED) of the four gain reads touch a masked byte. So the
  first-subframe gain index is clear *(inferred, check)*, which gives a key-free voicing weight.
- The census counts reads that *overlap* a byte. It does not say how many of the 8 bits each
  field takes, or whether the masked bits are a field's high or low bits. That is the first
  thing to extract (1.1).

## 1. Method

### 1.1 Preparation: three checks against the source

1. **Per-key-bit field map.** The params logger already records `pos` and `nbits` for every read.
   Emit, per mode byte, the field and bit significance under each of the 40 key bits j0–j4. For
   TRANSITION and GSC the layout after j0 depends on values read earlier, so emit it per subtype.
2. **LSF predictor mode per coder type** *(memory)*: TRANSITION uses the safety net only;
   GENERIC and VOICED switch per frame between safety net and AR prediction; INACTIVE/AUDIO use
   MA prediction or the safety net. Confirm, and locate the selector bit (mode byte, or j0).
3. **Statelessness** *(memory)*: `gain_dec_mless` is memoryless, and absolute pitch subframes do
   not depend on the previous frame. If both hold, the only cross-frame parameter state for
   j0–j4 is the LSF predictor memory.

### 1.2 Per-frame plaintext tables

For each hidden-role frame `i` and each field group, build a table over the frame's *plaintext*
masked bits with all clear bits fixed:

- `L_i[p0, p1]` (65,536 entries): the end-frame LSF vector, decoded by the reference
  `lsf_end_dec` with the predictor memory of the current hypothesis for the previous frame.
- `P_i[p2]` (256 entries): first-subframe pitch, and with it the delta-coded subframes.
- `Q_i[p4]` (256 entries): third-subframe pitch (GENERIC), conditional on the chosen `p2`.

The score of key `v` is `Σ_i F_i[c_i XOR v]`. Frames in different modes simply use different
field maps for the same key bits. **Mixed modes inside a role therefore help:** a key bit that
lies under pulses in GENERIC may lie under pitch in VOICED, and the committed key then also
unmasks the role's TCX, HQ and GSC frames for free.

### 1.3 What to score

All terms are log-likelihood ratios against "random plaintext", so they add.

**LSF (j0, j1).**
- *Ordering before `reorder_lsf`.* A true encoder output rarely needs reordering; a random
  stage-1 codeword or lattice point often does. Log the vector before reordering (the params
  build logs `lsf_old`, which is after). I expect this to be the cleanest LSF term because it
  needs no neighbour.
- *Index validity.* If the lattice index has unused ranges and the decoder silently clamps
  *(unverified)*, count out-of-range composites of clear and masked bits. It is an exact gate if
  it exists.
- *Trajectory.* Density ratio of the LSF change to the nearest exact frames, per coder-type
  pair and lag, as params does, but trained as in 1.5.
- *Forward link.* The next role-0 frame is exact in bits, but if it is AR-predicted its decoded
  LSF depends on the hidden frame before it. Score its pre-reorder ordering and trajectory under
  each role-3 hypothesis.
- *Selector bit.* One key bit flips the safety-net flag of all 15 frames at once; the usage rate
  gives a few bits of evidence over a role.

**Pitch (j2, pitch bits of j4).**
- Transition density `p(lag_sf0 | previous frame's last-subframe lag, coder types)`, with
  explicit octave and half-lag components.
- Weight each frame by the adaptive-codebook gain of its first subframe (clear, if 1.1 confirms)
  and by the neighbour's voicing. VOICED frames are chosen by the encoder for stable pitch, so
  they should carry the sharpest term.
- Role 2 anchors on role 1 (its contour is exact: j2 and j4 are known, deltas are clear). Role 3
  anchors on the next role-0 frame, and on role 2 once solved.
- Within the frame, `Q_i` is scored against the chosen sf0/sf1 lags.

**Gains.** Not needed for j0–j4. For role-1 j5–j10, gain smoothness across subframes can
identify the gain bits; see section 3.

**Synthesis continuity at frame edges.** Use it only as a late tie-break on a short list, and
expect little. The excitation memory entering a role-2 frame comes from role 1, whose gains and
pulses in sf1–sf3 are unknown. A2's ACELP acoustic top-1 of 0.15 at L0, with every other byte
known, points the same way.

### 1.4 Predictor and decoder state

- Parameter state is the LSF memory only (subject to 1.1). It is exact after any safety-net or
  TRANSITION frame whose bits are exact, and stays exact through frames with exact j0–j1.
- "Exact role-0 word" does not mean exact role-0 LSF: an AR-coded role-0 frame inherits memory
  from hidden role 3. Mark each known frame as LSF-anchored or not, and down-weight trajectory
  terms that touch unanchored frames until role 3 is solved.
- Slot 0 of a group inherits from slot 59 of the previous group, under a different key. Process
  groups in time order and carry the committed state; treat the first cycle as weaker context
  when the previous group is unsolved.
- GSC frames: use their LSF term (stationary noise is very smooth, so it is informative), ignore
  their pitch term. From j4 on they are range-coded; do not score them.
- TRANSITION frames: stateless LSF, so they are good anchors. Where the subtype bits sit in j0,
  later tables must be built per j0 hypothesis.

### 1.5 Training the densities

Real broadcast gives exact adjacent pairs for free: role 0 → role 1 (lag 1; LSF and full pitch
contour exact when anchored) and role 1 → next role 0 (lag 3). Train lag-1 and lag-3 transitions
on DEV captures from these. Lag 2 has no real pairs and must come from synthetic encodes; check
it by interpolating between the real lag-1 and lag-3 fits. Do not fit anything on November 28:
it carries the perceptual endpoint.

### 1.6 Search order

Per group, in time order:
1. Role 2, joint (j0, j1): exhaustive over 65,536 keys by table sums. Keep the top 32.
2. Role 2, j2, then j4 conditional on j2: exhaustive, 256 each.
3. Role 3, the same, with role 2's best hypothesis as left context and role 0 as right context.
4. Re-score the top 32 × 32 (role 2, role 3) LSF pairs with a sequential, exact chain decode, as
   one Markov-chain likelihood (each adjacent transition counted once). This removes the
   double counting that alternating refinement would introduce.
5. Bit-level decision (section 2), then one full fork-snapshot decode of the committed stream.

j0 and j1 must be joint because the lattice index spans both with clear bits between. j2 can be
separate because pitch does not depend on the LSF. j3 gets its marginal prior only.

### 1.7 Compute (estimates, not measured)

- Tables: 15 × 65,536 LSF decodes per role. Called as a bare function this should be seconds;
  through single-frame snapshot decodes of the full decoder it is minutes per role. Build the
  bare-function path, and check it bit-for-bit against the full decoder on 1,000 random entries.
- Key sums and the null replicates are array permutations: negligible.
- Full decodes: at most a few dozen 68-frame candidates per group, well under one A2 item
  (256 × 68).

## 2. Confidence and false-accept control

### 2.1 Accept rule

For each role and field group:
1. **Randomisation null.** Recompute the best score with an independent random XOR per frame,
   200 times. No common key exists under this null, the tables are reused, and it adapts to the
   item: a silent group produces a null as high as the real score and abstains by itself.
   Require the real maximum to exceed every replicate.
2. **Per-bit flip margin.** For key bit `b`, compare the best key with the best key that has `b`
   flipped (re-optimised over the other bits). Commit `b` only above a threshold Δ.
3. **Split-half agreement.** Solve from the role's even and odd frames separately. Commit a bit
   only if both halves agree with the full solution.
4. **Minimum evidence.** A floor on the number of frames that contribute above a small weight.
   With three informative frames a continuity score will pick the "copy the neighbour" key,
   which is the fill that already failed on air.

The null in (1) shows that *some* common structure exists; it cannot tell the true key from one
that differs in low-evidence bits. That is what (2) is for. Neither sees a systematic model
bias; that is what (3) and the truth sets are for.

### 2.2 Truth set A: synthetic Korean speech

- Korean speech in no sealed split, encoded at 13.2 kb/s SWB with the configuration that
  reproduces the on-air mode-byte census; random 43-byte masks per group; receiver condition
  identical to live (role 0 and role-1 j0–j4 known).
- **Fidelity gate before use:** two-sample tests of clear-field marginals and of role 0 → role 1
  transitions between the synthetic set and real DEV role-0/1 frames. If they differ, the set
  calibrates a different problem. Announcer style (wide, emphatic F0) is the likely mismatch.
- This is the only set with truth for the exact contexts of role 2 and role 3, and the only one
  where role 3 can be tested with role 2 already solved.

### 2.3 Truth set B: real DEV groups with pseudo-hidden bytes

Masking role 0 alone does not reproduce the target context, so use two designs:

| pseudo-hidden | left context | right context | proxy for |
|---|---|---|---|
| role 1, j0–j4 (truth from the text key) | role 0, exact | hidden, hidden, then role 0 at +3 | role 2 (slightly harder: far anchor at +3, not +2) |
| role 0, j0–j4 | role 3, hidden | role 1, j0–j4 exact | role 3 before role 2 is solved (harder: two hidden frames upstream) |

When role 0 is pseudo-hidden, also withhold its late bytes from every score, so the test does
not use information a real hidden role lacks. Neither design has both neighbours known, which
is why Δ must not be transferred between contexts as a raw number: calibrate it as an error
rate per context, and rely on the randomisation null to normalise across contexts.

### 2.4 Register and freeze

- Split DEV by capture and by time blocks of at least a minute (adjacent groups share a speaker
  and a sentence). Fit densities on one part, set Δ and the floors on a second, and keep a third
  untouched.
- Register before the untouched part is read: score definitions, training data, thresholds, and
  the success rule. A workable rule: zero wrong committed bytes in at least 300 committed bytes
  per context (95% upper bound 1%), with coverage reported, not optimised.
- One run on the untouched part and on synthetic test data. Then one perceptual run on
  November 28, compared with the same policy with its commits removed.

### 2.5 Controls that reach the accept rule

- **Per-frame random mask** on real and synthetic items: every accept is false. Reports the
  false-accept rate of the whole rule.
- **Shifted context:** right ciphertext, neighbours taken from a group several positions away.
  A true key still exists; only marginal evidence survives. Any commit here shows the rule can
  fire without continuity.
- **Wrong text key:** feed a deliberately wrong `ks[0..15]`. The solver's error bound is 1 in
  300, so this case will occur live.
- **Planted positive:** re-mask exact role-0 bytes with a random key; the rule must recover it at
  the truth-set rate.
- **Split-half audit on real hidden roles.** Among accepted real roles, the half-agreement rate
  can be compared with the rates measured on truth sets for correct and for wrong solutions.
  This is the only error estimate available on true hidden bytes, so register it.
- **Runtime veto:** after committing, if the decoded hidden-role frames show peak or energy
  outliers against the adjacent exact frames, revert the role to concealment.

## 3. Which bytes matter, and the policy

A1's impulse map for the ACELP families (EERF, 15 = concealing the role): wrong j2 costs 45–57,
wrong j0 10–18, wrong j1 4–7, wrong j3 or j4 2–5. EERF is an energy scale; for intelligibility I
expect the LSF bytes to matter more than these numbers suggest, and j3/j4 pulse bits to stay
cheap. That is a prediction, not a measurement.

**Measure first** (oracle commits, A1's steady-state harness, eSTOI): exact {j2}, {j0–j2},
{j0–j2 plus j4's pitch bits}, {j0–j4}, each with the rest filled. If {j0–j2} already gives most
of the 0.49 → 0.76 gain, j3 and the non-pitch bits of j4 can be dropped from scope.

| class | key bits | identifiable by | policy |
|---|---|---|---|
| Pitch | j2; part of j4 in GENERIC | trajectory, voicing-weighted | Commit or **conceal the role's ACELP frames**. Never guess: a wrong value is far worse than concealment |
| LSF stage 1 and selector | most of j0 | ordering, trajectory | Commit; if uncommitted, conceal (a wrong value is about concealment level) |
| LSF refinement | rest of j0, j1 | ordering, trajectory | Commit if possible, otherwise use the best-scoring value |
| Pulses, LP-filter flag | j3, rest of j4, most late bits | essentially nothing at parameter level | Best-scoring value or neighbour fill |
| Gains (role-1 late bytes) | parts of j5, j7, j9 | gain smoothness, weakly | Commit bits only if calibrated; otherwise prefer the lower-energy hypothesis |

A role is decoded only when its pitch bits and LSF stage-1 bits are committed; otherwise it stays
concealed, as today.

**Optional, larger change:** for frames whose late bytes are unknown, a modified decoder that
keeps the exact LSF and pitch and attenuates or regenerates the innovation for subframes with
unknown gains may beat any bit fill. It is no longer the stock decoder, so it needs its own
comparison against neighbour fill under oracle early bytes.

## 4. Where I expect this to fail

1. **Too few informative frames.** Rough arithmetic: about 8 bits to single out a byte plus about
   7 for a 1% error margin, at perhaps 3–4 bits per voiced-continuing frame, needs four or five
   such frames of the role's 15. Pauses, noise-only groups and music beds will abstain. They
   also matter least perceptually. My guess is coverage well below 100% of speech groups; I
   cannot put a number on it without the census in step 5 of the summary.
2. **Low pitch bits.** Continuity cannot resolve fractional-lag bits finer than the natural
   frame-to-frame variation. Expect one or two low key bits of j2 to stay uncommitted. Whether a
   quarter-sample error on all 15 frames is audible is untested, and the same key bit may fall
   on a more important field in another mode.
3. **LSF memory chains.** If AR prediction dominates and safety-net frames are rare, few frames
   are anchored and the LSF evidence blurs. The chain decode in 1.6 step 4 handles it in
   principle; the group-boundary case is the weak point.
4. **Model mismatch.** Lag-2 statistics exist only in synthetic data. KCBS announcer prosody and
   studio processing may differ from any training speech.
5. **The bit map.** Everything assumes the per-key-bit field map is right for each mode and
   subtype. TRANSITION and GSC have value-dependent layouts and are the likely source of silent
   errors. Excluding their pitch terms at first is the safe start.
6. **The 0.60 target itself.** A1's 0.76 is clean synthetic speech against a clean reference.
   The on-air score is against AM audio, whose ceiling for a perfectly decoded stream is
   unknown. Estimate that ceiling before reading a shortfall as a method failure.
7. **Evidence base.** A2's ACELP rows are thin, and its 0.58–0.84 for j0–j3 comes mostly from
   music. Nothing yet shows that speech j0–j2 are identifiable at the rate this plan needs.

## Suggested first step

On the DEV fit split, pseudo-hide role 1 j0–j4 and compute, with the simplest version of the
pitch and LSF terms: true-key rank, score margin, and the number of informative frames, per
group. One day of work, no accept rule, no thresholds. It answers whether the evidence exists
before any of the calibration machinery is built.
