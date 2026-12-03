# Consult memo · HQ music: envelope-guided concealment (H3) and a registerable protocol

2026-12-03. Design memo for the experiment session. It assesses the four claims of GitHub issue #6
(external, not reproduced here) and proposes a staged music protocol. Apart from one light trace
on synthetic signals (section "What I ran"), nothing here was run.

## Summary

1. **Claim 1 is plausible but its "100%" is syntax, not correctness.** At 13.2 kb/s SWB the HQ
   envelope starts at word bit 9 and usually ends before role 1's first hidden bit (word bit 128).
   On my own synthetic encode it ended by bit 128 in 1,302 of 1,311 frames and reached bit 138 at
   most. A frame that "finishes by bit 135" has read j5. Role 1 cannot verify those frames, so they
   must be made ineligible, not counted as successes.
2. **The envelope is not all that H3 needs.** The 5 tonality flags and up to 4 band-shortening flags
   follow the envelope and end later (by bit 128 in 1,291 of 1,311 frames). They decide how many
   lag-index bits the extension reads. The lag indices themselves are the last bits of the word and
   lie in clear octet 31, so role 1 has them, but only if H3 sets the read pointer itself.
3. **H3 is a sound idea with a hard ceiling on this metric.** Two noise signals with the same
   envelope and independent fine structure score **7.86 dB** on the keyed-music LSD. The claimed
   8.50 dB sits just above that. A render that is exact on role 0 and envelope-only on roles 1–3
   cannot go much below about 6 dB, which is the 50% erasure point (6.19 dB). **The 25% target
   (3.516 dB) is out of reach for envelope-only methods.** It needs correct fine structure.
4. **Most of the claimed LSD gain could be level.** PLC mutes in a burst and LSD punishes level
   error directly. The decisive control is PLC with one broadband gain taken from the decoded
   envelope. H3 must beat that, and must beat H3 run with another frame's envelope.
5. **Stage-1's gate was calibrated against the wrong null.** Garbage and wrong-anchor envelopes are
   easy. The false accept that matters is the best wrong key in the beam when the truth is not
   there. The gate needs a truth-removed control and a false-accept budget priced by measurement.
6. **With j0–j3 only, roles 2–3 do not have the whole envelope.** On my trace the envelope ended
   before j4 in 81% of frames and the flags in 49%. Stage (ii) therefore needs either j4 in the
   beam or a frozen rule for the top bands.
7. **Recommended order:** stage (i) role-1 H3 on synthetic held-out music, then a prospective
   fingerprint-matched broadcast passage; stage (ii) only if stage (i) passes. Scheduling is
   integration. v4 needs one cheap rerun before it deserves a freeze.

## Update · Stage 0 results and errata (later on December 3)

The experiment session ran Stage 0 on the two DEV captures
(`examples/dec03/hq-stage0/` on `claude/keen-tesla-rkap43`) and had three readers check this memo
against the source. I have not fetched that branch. The figures below are as reported to me. I
re-read the source for corrections 2, 5 and 8 and for everything the hook spec relies on.

**What Stage 0 settles (real role-0 and role-1 words).**
- **Claim 1 holds on DEV for the envelope.** It ended by word bit 127 on all 8,635 role-1 HQ words.
- **The pointer rule costs under 1%.** 8,564 of 8,635 role-1 HQ words are eligible (99.18%). 66 are
  switch frames and 5 have flags past bit 128.
- **Role 0, for the j0–j3 question.** The envelope is complete by bit 104 in 84.3% of words and the
  flags in 66.4% (72.7% and 51.3% on the two captures). My toy figures were 81% and 49%.
- **Classes.** 0xF8 is NORMAL 8,455 times and TRANSIENT 13 times. 0xF9 is HARMONIC (129). 0xFA is
  the ACELP→HQ switch frame (55): class at word bits 8–9, envelope from 10, HQ fields end at 199,
  and bits 199–263 are the ACELP switch block. `deng_cmode` is 1 in 93%.
- **Shortening flags** are set in 20 of 8,510 role-0 NORMAL words (0.24%).
- **Last core.** A role-0-only stream decodes 12% of role-0 HQ words with a last core other than
  HQ, against 3.6% in the broadcast. This matters for the hook's eligibility (below).

**Errata to the text below.** Each is also marked in place.

| # | I wrote | Correct |
|---|---|---|
| 1 | TRANSIENT has 8 bands | 32 bands (4 blocks × 8), 1 mode bit, 5 bits, 31 codes, no LSBs. A wrong j0 top bit turns 22 bands into 32 |
| 2 | H3 needs none of the allocation; set the pointer from the transmitted flags | `hq2_bit_alloc()` rewrites `p2a_flags` in NORMAL frames: a top-4 band with a flag of 1 and no bits allocated is set to 0, and its lag bits are charged to the TCQ budget. **H3 must run the allocation.** It is deterministic and needs no TCQ data. On DEV the extension reads 6 bits in 97.8% of NORMAL words |
| 3 | an exact role-0 word with a shortening flag uses the concealed role 3's peaks | concealed frames write nothing there. It uses the last good HQ frame's peaks (80 ms back), or 0 after ACELP |
| 4 | open question: does `post_hq2_swb()` zero a tonal top band with no pulses | no. Only bins 564–567 are rolled off. A top band with flag 0 is overwritten by the extension |
| 5 | `deng_cmode` = 0 layout | it also has a 5-bit outlier position and a 3-bit shift |
| 6 | (not stated) | `env_stab` is never updated at this rate. The concealment always sees 0.75 |
| 7 | 0xFA layout unknown | the switch frame, as above. 0xFC–0xFF are TCX20 |
| 8 | the first HQ frame after ACELP or TCX parses differently | only after ACELP |

**A crib from erratum 7's reader, worth keeping.** A compliant encoder never writes class 3 at this
rate. So payload bit 0 of every 0xF9 word is 0. One 0xF9 word in a hidden role fixes the top bit of
that role's j0 key byte. Stage (ii) should use it as a hard constraint and count how many roles it
reaches.

## H3 decoder-hook specification (replaces design points B.1–B.6)

**Principle: an H3 frame is a stock concealed frame whose aliased time-domain frame is replaced.**
The decoder is told the frame is lost. The frame's bits reach the hook through a side buffer. All
parsing runs on a snapshot of the decoder state that is then restored. Nothing the next exact word
reads is changed, so exact frames decode by the same logic as in the keyed baseline, and the arms
differ only in the replaced frame. I chose the lost-frame path over the good-frame path because
the good path would change `prev_bfi`, the noise-fill memories and the overlap branch for the next
exact word (old point B.6).

### Eligibility (decided by the harness and the hook, no truth needed)

1. The word's mode byte is 0xF8 or 0xF9. Not 0xFA.
2. The stock decoder routes this lost frame to `hq_core_dec()`: `st->last_core == HQ_CORE`, MODE1,
   32 kHz output, SWB. The hook sits in that branch, so this holds by construction. Count the
   role-1 HQ words that fail it because role 0 before them was not HQ.
3. The class read from the side bits is NORMAL or HARMONIC. TRANSIENT is ineligible: its envelope
   is on four short blocks and the concealment frame is a long block (13 words on DEV).
4. After the parse: no range failure, `bit_budget` ≥ 2 before and ≥ 0 after the allocation, and
   for role 1 the pointer after the flags is at most 128.
5. Otherwise the hook does nothing and the frame is the stock concealment.

### Insertion points

- **Harness.** Write the frame as lost (`0x6B20`) in the G.192 stream. Give the hook
  `h3_bits[264]` (the word as 0/1 soft values in the decoder's own format) and `h3_mode` per frame:
  0 off, 1 `h3`, 2 `plc_gain`, 3 `h3_noise`, 4 oracle (test only), 5 pass-through (test only).
  The shuffled and anchor arms are mode 1 with another word's bits.
- **`hq_core_dec()`, lost-frame branch,** directly after the `hq_ecu(...)` call and before the
  `old_is_transient` shift: `if( h3_mode ) h3_apply( st, t_audio_q, output_frame );`.
  At that point `t_audio_q` holds the concealment's frame in the windowed, aliased time domain
  (both concealment branches end in `wtda()`), and the concealment state has advanced as stock.
- **`hq_lr_dec.c`,** a second entry `hq_lr_dec_h3( st, C, E, flags, mode )` that shares the body of
  `hq_lr_dec()` so the static helpers are reused. One `if` separates the two paths (step 4).
- **No change anywhere else.** In particular none in `evs_dec()`, the bit reader or `window_ola()`.

### `h3_apply()` step by step

1. **Coefficients of the concealment frame.** `edct( t_audio_q, X, 640 )`, then
   `C[i] = 0.5f * X[i]` for i < 568 and 0 above. The long-block transform is `edct()` in both
   directions, and 0.5 is `sqrt(NORM_MDCT_FACTOR/640)`, the encoder's `ener_match`. `C` is in the
   domain of `y2[]` inside `hq_lr_dec()`.
2. **Snapshot.** `sv = *st;` into a static or heap `Decoder_State` (it is too large for the
   stack). The bit buffer is an array inside the structure, so the restore brings it back. Copy `h3_bits` into `st->bit_stream`, set
   `st->next_bit_pos = 7`, `st->bfi = 0`, `st->BER_detect = 0`.
3. **Parse and allocate,** by the stock code with `num_bits = 264 − 7`: the class, 
   `hq2_core_configure()`, the `prev_hqswb_clas` test, `band_energy_dequant()`, the range check,
   `p2a_threshold_dequant()` and `return_bits_normal2()`, the band save and shortening flags, the
   `bit_budget < 2` check, the `Ep[]` computation, and `hq2_bit_alloc()` or `hq2_bit_alloc_har()`.
   Keep a copy `E[k] = Ep[k]` now, because `hq2_noise_inject()` would overwrite `Ep[]`.
   For role 1 the state these read (`prev_hqswb_clas`, `prev_SWB_peak_pos`, `prev_frm_hfe2`,
   `prev_stab_hfe2`, `prev_ni_ratio`) is what the exact role-0 word left, which is also what the
   encoder had.
4. **Replace fields 7 and 8.** Where stock calls `tcq_core_LR_dec()`:
   - **modes 1–3:** `st->next_bit_pos += bit_budget + Ngq * gqbits;` with `bit_budget` as returned
     by the allocation. Do not call `tcq_core_LR_dec()`, `mdct_spectrum_denorm()`,
     `mdct_spectrum_fine_gain_dec()` or `hq2_noise_inject()`. Set `npulses[]` to 0 and `ni_seed`
     to 0. Restore the band tables if a shortening flag changed them, so the rescale uses the
     original 22 bands.
   - **mode 4 (oracle):** run the stock calls unchanged.
5. **Rescale (mode 1).** For each band k, with `S_k = Σ C[i]²` over `band_start[k]..band_end[k]`:

   `g_k = sqrt( E[k] / max( S_k, 1e-3 * E[k] ) )`, `y2[i] = g_k * C[i]`.

   The floor caps a band's gain at +30 dB. Count the bands that hit it. `E[k]` is the band's total
   energy at nominal level: `mdct_spectrum_denorm()` uses the same quantity as `Eyy` target. Set
   `y2_ni = y2`.
   - **mode 3:** as mode 1 with `C[i]` replaced by `|C[i]|` times a sign from a seeded generator.
6. **Extension, stock.** `preset_hq2_swb()`, `swb_bwe_dec_lr()`, `post_hq2_swb()` and the final
   copy, exactly as in `hq_lr_dec()` for NORMAL and HARMONIC. The lag indices and the HARMONIC
   noise gain are now read from the right place. **Assert `st->next_bit_pos == 264` afterwards.**
   The sum is an identity of the parse arithmetic, so a failure is a plumbing bug, not a property
   of the word.
7. **Do not run** the `prev_ener_shb` update or `updat_prev_frm()`. They only write state.
8. **Restore.** `*st = sv;`. Everything the parse and the extension wrote is gone.
9. **Back to the time domain.** `edct( 2.0f * y2, t_audio_q, 640 )` with bins from 568 up zero.
   The stock lost-frame path continues: the `old_is_transient` shift, `previoussynth`, and
   `window_ola( t_audio_q, ... )` with the stock arguments.
10. **Mode 2, `plc_gain`.** Steps 1–3 and 8 only, then one gain on the stock frame:
    `g = sqrt( Σ_k E[k] / max( Σ_k S_k, 1e-3 * Σ_k E[k] ) )`, `t_audio_q[i] *= g` for all i.
    The gain is applied in the aliased time domain. That equals scaling the MDCT spectrum, because
    the transform is linear, and it avoids two extra transforms. The `edct()` in step 1 is needed
    only to measure `S_k` on the coder's bins.
    So **yes, implement `plc_gain` in the same hook, as one scalar from the same `E` and `S`.**
    It shares eligibility with `h3` exactly, which is what makes it the clean level-only control.

### What this fixes from the old list

| old point | resolution |
|---|---|
| B.1 read pointer | step 4 advances by the post-allocation `bit_budget` plus the fine-gain bits; step 6 asserts 264 |
| B.2 which concealment | stock decides. Log `st->ph_ecu_active` and `st->last_fec` after `hq_ecu()` per frame and report LSD per branch. `HqVoicing` is 0 at this rate, so the gap synthesis is unused. `env_stab` is the constant 0.75 |
| B.3 burst or re-analysis | burst, by construction: frames stay lost, so `prev_bfi` is 0 on role 1 and 1 on roles 2–3, as in the claim. Re-analysis is a different hook and is not in this spec |
| B.4 domain | steps 1 and 9, checked by tests T1 and T4 |
| B.5 `Ep` against decoder output | unchanged: report per-band offsets from T4 before choosing the reference |
| B.6 state | snapshot and restore. The only state an H3 frame changes relative to stock concealment is the audio itself: `old_out` and the synthesis history the next concealment analyses |

**One consequence to know.** On roles 2–3 in stage (ii), the snapshot state is one or two frames
stale, and the concealment prototype is still the last exact frame. Carrying H3's parse state from
role 1 to role 2 is a variant, to be tried on development data only if stage (i) passes.

### Plumbing tests, in order

| test | what | pass |
|---|---|---|
| T0 | hook compiled in, `h3_mode` 0 on every frame | PCM byte-identical to the stock decoder on every stream used |
| T1 | `edct( edct( x ) )` on random and on real frames, length 640; and on exact good frames `edct( wtda_audio )` against the scaled `t_audio_q` | relative error under 1e-5. This proves the transform is its own inverse at unit scale; if it is not, the 0.5 and 2.0 above change and nothing else does |
| T2 | **the bit-exact test.** On every good HQ NORMAL and HARMONIC frame, call the oracle (mode 4) on a snapshot just before the stock `hq_lr_dec()` call in the good-frame branch, with the frame's own bits as side bits, restore, then let stock run. Compare the two `yout[]` arrays with `memcmp` | identical on every such frame of the syn-dev streams and of the DEV role-0 words, and the PCM stays byte-identical to stock. This proves the side-bit reader, the snapshot and restore, the parse, the allocation and the extension |
| T3 | modes 1–3 on every eligible frame | the step-6 assert never fires |
| T4 | planted positive for the rescale: mode 1 on good frames with `C` replaced by the oracle's core spectrum before the extension | `g_k` within ±0.5 dB of 0 in bands that carried pulses; report the offsets in noise-filled bands. This is old point B.4's level check |
| T5 | mode 5: steps 1 and 9 with `y2 = C` below bin 568 and the original `X` above | PCM within 1 LSB of stock concealment |
| T6 | `plc_gain` with `E` taken from `S` | `g` = 1 and PCM byte-identical to stock concealment |

T2 cannot cover the rescale itself, which has no stock counterpart. T3–T5 bound it: the pointer,
the level and the two transforms.

## What I verified and what I did not

- **Read (this container):** the three December 3 handoffs, the roadmap's music lines, the a3h2 and
  hq-stage2 READMEs, the dec02 README, `score_music.py` and `scores-keyed.json`, the a3t-v2 and
  live-v3 protocols, `group_key_audit.py`, and my previous memo.
- **Read in the EVS source** (`26443-g30.zip`, SHA-256 `ca1db258…5334` checked):
  `lib_dec/hq_core_dec.c`, `hq_lr_dec.c`, `hq_env_dec.c`, `swb_bwe_dec_lr.c`, `tcq_core_dec.c`,
  `FEC_HQ_phase_ecu.c`, and `lib_com/hq2_core_com.c`, `hq2_noise_inject.c`. Statements below that
  cite a function come from that reading.
- **Not read:** `hq2_bit_alloc()` beyond its signature, `hq_ecu()`'s internals beyond its branch
  logic, `inverse_transform()` and `window_ola()`. Statements about them are marked *(inferred)*.
- **Not touched:** nothing under `contrib/`, no capture, no key file, no session recording, no data
  branch. No issue #6 file was downloaded. The issue's numbers are quoted as claims only.
- **Not checked:** which convention issue #6 uses for "bit" (word bit or payload bit). Both
  readings are given where it matters.

## What I ran (light, synthetic only)

- **Signal.** 480 s of numpy-generated music-like audio: twelve 40 s pieces of chords, plucked
  and brass-like notes, FM bells and noise drums. No recording was used
  ([`synth_music.py`](hq-music-trace/synth_music.py)).
- **Encode.** Stock `EVS_cod -max_band SWB 13200 32`, built from the untouched source with gcc
  13.3.0. Of 24,000 frames, 1,311 are HQ (1,092 NORMAL, 169 TRANSIENT, 50 HARMONIC).
- **Trace.** A copy of `hq_lr_dec.c` with nine `fprintf` lines that print `st->next_bit_pos`
  ([`patch_trace.py`](hq-music-trace/patch_trace.py); the patched copy is reference source
  and is not committed). Counts come from [`analyze.py`](hq-music-trace/analyze.py) and
  [`counts.py`](hq-music-trace/counts.py).
- **Limits.** This is toy music, not syn-dev and not broadcast. The positions and field order are
  facts of the codec. The percentages are not KCBS statistics: only 5.5% of these frames chose HQ,
  and the tails will differ on real music.

## A. What the decoder reads before the band energies are complete

### Bit numbering

A word is 264 bits: the mode byte (word bits 0–7) and 32 payload octets. Payload bit *p* is word
bit *p* + 8. Role 1's first hidden octet is j5, payload octet 15: payload bits 120–127, **word bits
128–135**. `st->next_bit_pos` counts word bits. A read pointer of at most 128 after a field means
that role 1 knew every bit of it.

### Field order at 13.2 kb/s SWB (`hq_core_dec()` → `hq_lr_dec()`)

| order | field | bits | word bits (traced) |
|---|---|---|---|
| 1 | signalling, read before `hq_core_dec()` | 7 | 0–6 |
| 2 | `hqswb_clas` | 2 | 7–8 |
| 3 | `deng_cmode`, in `band_energy_dequant()` | 1 | 9 |
| 4 | envelope | variable | 10 to 53–137 |
| 5 | `p2a_flags`, last 5 bands; NORMAL only | 5 | after 4 |
| 6 | band-shortening flags, one per last-4 band whose flag is 1; NORMAL only | 0–4 | after 5 |
| 7 | TCQ block (`tcq_core_LR_dec()`), `bit_budget` bits | about 150–185 | after 6 |
| 8 | fine gains, `Ngq` = 4 bands × 1 bit | 4 | 254–257 when 9 is 6 bits |
| 9 | extension: lag indices (NORMAL, 2+2+1+1, one per last-4 band whose flag is 0) or 1+1 lag bits and a 2-bit noise gain (HARMONIC) | 0–6 | ends at 264 |

- **No voicing flag.** `HqVoicing` is read only above 45 kb/s.
- **The class straddles the mode byte.** Its high bit is the mode byte's last bit and its low bit is
  payload bit 0, the top bit of j0. In my encode 0xF8 was NORMAL in 1,092 frames and TRANSIENT in
  169, and 0xF9 was always HARMONIC. So **the clear mode byte does not separate NORMAL from
  TRANSIENT**; j0 does. A wrong j0 top bit turns a 22-band frame into a 32-band one (erratum 1). I saw no 0xFA
  frame; its first seven bits differ, so check its layout before treating it like the others.
- **Envelope layout** (`band_energy_dequant()`, 22 bands, step 0.6 in log2 energy, about 1.8 dB):
  - `deng_cmode` = 1, not transient (1,111 of 1,311 frames): 1 mode bit, a 5-bit first index,
    21 Huffman codes, then **22 LSBs, one per band, as the last 22 bits**.
  - `deng_cmode` = 1, transient: 32 bands, 1 mode bit, 5 bits, 31 Huffman codes, no LSBs
    (erratum 1).
  - `deng_cmode` = 0 (`large_symbol_dec()`): mode bits, optional 7-bit absolute indices, then one
    Huffman code per band in band order, and in one sub-mode a block of LSBs.
  - Band energies are a running sum of the decoded differences, from band 0 upwards.
- **The last three fields are right-aligned.** In all 1,311 frames the pointer was at 264 after the
  extension. Fine gains and lag indices therefore sit at fixed positions counted from the end.
  With 6 lag bits, the lag indices are word bits 258–263: payload octet 31, **clear**. The fine
  gains are word bits 254–257: two bits in j10 and two in octet 31. This matches the "fine-gain
  bits of j10" in the hq-stage2 README.
- **Core switching moves everything** (see errata 7 and 8: only after ACELP, mode byte 0xFA).
  In the first HQ frame after ACELP,
  `core_switching_hq_prepare_dec()` changes `num_bits` before the envelope is read *(inferred from
  the call; I did not trace such a frame)*. Those frames need their own check or exclusion.

### Where the pointer ends (synthetic trace, 1,311 HQ frames)

| pointer at most | after the envelope | after the flags (fields 5–6) |
|---|---|---|
| 104 (before j4) | 1,062 (81.0%) | 644 (49.1%) |
| 112 (through j4) | 1,231 (93.9%) | 1,157 (88.3%) |
| 128 (before j5) | 1,302 (99.3%) | 1,291 (98.5%) |
| 136 (through j5) | 1,310 | 1,304 |
| maximum | 138 | 147 |

- TRANSIENT frames never passed 102 and HARMONIC frames never passed 119.
- All 9 envelopes that passed 128 were NORMAL: 8 with `deng_cmode` = 1 and 1 with `deng_cmode` = 0.

### Is "100% by bit ≤ 135" compatible with role 1 knowing only word bits below 128?

**Not as a statement about correct envelopes.**
- **If the claim counts word bits,** a pointer in 129–135 means the frame read 1–7 bits of j5.
  If it counts payload bits, 121–135 covers j5 entirely. Under either reading some of the 9 frames
  between "111" and "135" may have read hidden bits. The claim does not say how many.
- **"Succeeds" can only mean "no range failure".** Huffman decoding never fails by itself, and the
  only check is `band_energy[k]` within −6.7 to 45. Role 1 has no truth, so a frame that reads j5
  decodes to *something* and passes.
- **What goes wrong in such a frame** depends on the layout:
  - `deng_cmode` = 1: the bits in j5 are LSBs of the top bands. Each wrong LSB shifts that band and
    all bands above it by one step. The damage is a random walk of about 1.8 dB steps over the top
    few bands. It is mild.
  - `deng_cmode` = 0: the bits in j5 are Huffman codes. The parse desynchronises, and the top
    bands, the bit count `ebits` and the flags after it are arbitrary.
- **Recommendation.** Eligibility for role-1 H3 is decided by the pointer, which the receiver
  knows: the frame is eligible only if the pointer after field 6 is at most 128. Otherwise the
  frame is concealed as now. Report the ineligible share. Expect 1–2%.

### What the bit-allocation step needs beyond the envelope

- **From the word:** `hqswb_clas` (so j0's top bit), the exact envelope bit count `ebits`, the 5
  `p2a_flags`, and the band-shortening flags, which change `band_width` before `hq2_bit_alloc()`.
- **From decoder state:** `st->prev_hqswb_clas` and `st->prev_SWB_peak_pos[]`.
  `spt_shorten_domain_pre()` centres each shortened band on the **previous frame's decoded peak
  position**. The widths come from a table, so the allocation does not depend on the peaks
  *(inferred: I did not read `hq2_bit_alloc()`)*, but the bin positions of the last four bands do.
- **A side effect that already exists** (corrected by erratum 3: the peaks are those of the last
  good HQ frame, 80 ms back). An exact role-0 NORMAL word that sets a shortening flag is
  decoded against peak positions the encoder did not use. Its top four bands
  can land on the wrong bins today. This is worth one count on DEV role-0 words: how many set a
  shortening flag.
- **H3 needs the allocation too** (erratum 2). It skips the TCQ block, but the allocation rewrites
  the flags that decide how many lag bits the extension reads and which top bands it fills.

## B. Is H3 a sound estimator?

**The idea is sound: use the concealment's predicted fine structure and replace its guessed levels
with the transmitted ones.** The details decide whether the measured gain is real.

### Design points to fix before any measurement

*Points 1–6 are superseded by the hook specification above. They are kept as the reasoning behind
it. Point 1's pointer rule is wrong in frames where the allocation flips a flag (erratum 2).*

1. **Read pointer.** H3 skips fields 7 and 8, so `swb_bwe_dec_lr()` would read lag indices from the
   start of the TCQ block. Set `st->next_bit_pos` to 264 minus the lag-bit count first. For role 1
   those bits are clear. If this is missing, the extension runs on garbage lags, and the result
   still looks plausible.
2. **Which concealment runs.** Below 48 kb/s `hq_ecu()` has two branches. With `prev_bfi` = 0 and
   either a pitch correlation above 0.85 or the voicing flag, it uses the pitch-based concealment
   and sets `last_fec`. Otherwise it uses the phase ECU. Role 1 (after exact role 0) can take
   either branch. Roles 2–3 with `prev_bfi` = 1 always take the phase ECU, continuing from the
   stored prototype with a growing time offset. Log the branch per frame and report LSD per branch.
3. **Burst or re-analysis.** The claim keeps `prev_bfi` = 1 on roles 2–3, so the prototype stays
   the last exact frame and is extrapolated 40–60 ms. The alternative marks each H3 frame good, so
   the next frame analyses H3's own output. Choose one on development data and freeze it. The burst
   variant adds phase dither and muting with burst length. The rescale undoes the muting but not
   the dither.
4. **Domain of the rescale.** `band_energy[k]` is log2 of the band's energy at the coder's nominal
   level, on the 568-bin inner grid. `hq_ecu()` writes an aliased time-domain frame at the output
   rate. `hq_core_dec()` multiplies good-frame coefficients by `sqrt(output_frame/NORM_MDCT_FACTOR)`
   after `hq_lr_dec()`. A factor lost between these domains is a constant gain error in every H3
   frame. **Test it with a planted positive:** run H3 on frames whose exact decode is known and
   check that the mean band-energy offset to the exact decode is near 0 dB in bands that carried
   pulses.
5. **`Ep[k]` is not what the stock decoder outputs.** `mdct_spectrum_denorm()` lowers the pulse
   gain at low pulse density. `hq2_noise_inject()` fills empty bands at `fac × env` with smoothing
   across frames. The extension sets the top bands from `band_energy` by its own rules. Scaling
   every band to exactly `Ep[k]` matches the encoder's measured energy, not the decoder's
   rendition. Against a reference that is a stock decode, this is a per-band bias. Against a clean
   reference it may be an advantage. Report per-band offsets, and decide the reference first.
6. **State left behind.** After an H3 frame the next exact role-0 word decodes with whatever H3
   left in `prev_SWB_peak_pos`, `prev_hqswb_clas`, `prev_frm_hfe2`, `prev_stab_hfe2`,
   `last_ni_gain`, `last_env` and the overlap buffer. If H3 frames are flagged bad, the good-frame
   path also resets the noise-fill memories and takes the post-loss overlap branch. **H3 can
   therefore change exact frames.** Freeze the state policy, and score role-0 frames separately.
7. **Fine gains.** Two of the four bits are hidden for role 1. With two levels the step is small.
   Skip them, as the claim does.
8. **Band-shortening and tonal top bands.** A top band with `p2a_flags` = 1 is coded by pulses, not
   by the extension. H3 has no pulses there. State what fills it (the rescaled prediction) and
   check `post_hq2_swb()` does not zero it because `npulses` is 0.

### Confounds that could make an LSD gain spurious

1. **Level.** LSD is a per-bin dB difference, so a level error enters directly:

   | pair (keyed-music `lsd()`, 2,000 frames of Gaussian noise) | LSD |
   |---|---|
   | independent noise, same level | 7.86 dB |
   | independent noise, 3 dB level error | 8.40 dB |
   | independent noise, 6 dB level error | 9.89 dB |
   | same noise, 3 dB level error | 3.00 dB |

   The claimed PLC figure (10.33 dB) is what independent structure with a 6–7 dB level error gives.
   H3's 8.50 dB is what independent structure at the right level gives. On this evidence **H3's
   gain over PLC may be level alone**, and its fine structure may be no better than noise. H1's
   11.00 dB, worse than PLC, also points at level handling rather than structure.
2. **The floor.** 7.86 dB is the score of a perfect envelope with unrelated fine structure, when
   the reference is noise-like. Tonal references make it higher. On November 27's curve 7.86 dB is
   about 60% equivalent erasure. No envelope-only method can cross that per frame. Only correct
   tonal structure, from stable partials carried by the phase ECU or from decoded pulses, can.
3. **Copying j4–j10 from the previous role-0 frame.** It does not leak the test frame's truth
   directly. Two weaker effects remain:
   - In steady music the copied j4 can equal the true j4 in the bits that matter (the LSB tail and
     the flags). That makes the j0–j3-only condition look better than a hidden role, whose j4 is
     XORed with an unknown key byte and is uniformly wrong.
   - The honest emulation of a hidden byte is a random XOR per group and byte, not a neighbour's
     value. My previous memo made the same point for ACELP.
4. **Decoder history in the pseudo-hidden test.** A role-0 test frame follows role 3. If the stream
   around it was decoded with full reference history, the concealment prototype is the true
   previous frame, which no receiver has. If the neighbours were concealed, the test is harder than
   real role 1, which follows an exact frame. The claim does not say which. The protocol must
   decode test frames inside the receiver's real erasure pattern.
5. **The reference.** November 27's programme stream is exact on role 0 only; its other words "were
   inferred historically with outside recordings". An LSD against its decode on roles 1–3 measures
   agreement with an inference. For H3 this matters more than for keyed decoding, because H3's
   whole output lies in those frames.
6. **Overlap.** Each output frame mixes two MDCT frames. An H3 frame changes half of each exact
   neighbour. Per-frame scores on role-0 and role-1 slots are therefore not independent, and a
   paired block bootstrap over groups is the right interval, not a per-frame one.
7. **Selection.** H1, H2 and H3 were compared on the same 249 frames. The 0.52 dB between H2 and H3
   is within what choosing the best of three variants on one set can produce.
8. **Metric favouring smooth output.** LSD at 20 ms rewards filling spectral valleys at the right
   level and does not hear phase-dither roughness or tonal warble. A second metric that responds to
   tonal structure is needed (below).

## C. A registerable music protocol

### Stage 0 · checks before development (hours, no listening test)

1. **Bit-exactness of the hook** (now test T2 of the hook specification). An H3 build that is
   given the true TCQ output must reproduce the stock decode bit for bit. This proves the plumbing (pointer, domains, state) before H3's own
   path is used.
2. **Field map on DEV.** From the two DEV captures' exact role-0 words: the pointer after fields 4
   and 6, the `deng_cmode` and class shares, the share of core-switch frames, and the share that
   sets a shortening flag. This replaces my toy percentages with broadcast ones, and checks claim 1
   on words whose truth is known.
3. **Level check** (B.4) and **per-band offset** (B.5) on syn-dev exact frames.

### Data roles

| role | data | used for |
|---|---|---|
| development | syn-dev music (the ten round-2 sources) and the two DEV captures' role-0 and role-1 words | every design choice, thresholds, the gate, the false-accept price |
| spent, descriptive only | November 27 passage; November 28 | one descriptive run after the freeze, reported outside the rule |
| held-out, synthetic | new music sources chosen by a rule fixed before download (below) | registered test 1 |
| held-out, broadcast | a music passage captured after the freeze and matched to a published recording by fingerprint | registered test 2, prospective |
| never | TEST captures and keys, session E, the data branches | |

**Pseudo-hidden development on DEV captures.** Role 1's j0–j4 are exact there, so stage (i) can be
developed on real role-1 words directly, but without truth for the output. Truth exists only for
role 0. So: treat role-0 HQ words as pseudo role 1 (keep j0–j4, XOR j5–j10 with a random byte per
group), inside the real erasure pattern shifted by one slot so that the pseudo frame follows an
exact frame. The reference is the stock decode of the same stream with that word exact.

### Stage (i) · role-1 H3, no search

**Method to freeze.** Eligibility (HQ mode byte, not a core-switch frame, pointer after field 6 at
most 128, range check passed), the concealment variant and state policy (B.2, B.3, B.6), the
rescale rule and its per-band handling (B.5, B.8), and the fallback (stock concealment).

**Arms, all decoded inside the same erasure pattern:**

| arm | what it is | what it isolates |
|---|---|---|
| `keyed` | exact role 0, everything else concealed | baseline |
| `plc_gain` | `keyed`, with each role-1 frame scaled by one broadband gain to the decoded envelope's total energy | level only |
| `h3` (primary) | role-1 H3 | level and 22-band shape and extension |
| `h3_shuf` | H3 with the envelope of the role-1 frame of another group, at least 10 s away, same class | whether the frame's own envelope matters |
| `h3_anchor` | H3 with the envelope of the preceding exact role-0 frame | whether role 1's bytes add anything over copying the neighbour |
| `h3_noise` | H3 with the fine structure replaced by sign-randomised noise (claim's H1 done at the right level) | whether the predicted fine structure matters |
| `exact1` (synthetic only) | role 1 exact | ceiling |
| `estimator` | the shipped stable-music estimator | the product comparison, descriptive |

**Metrics.**
- **Primary:** A1's low-band LSD (Hann, 20 ms, 50 Hz to below 8 kHz), as in `score_music.py`,
  over all passage frames, placed on the reference's erasure curve.
- **Reported with it, same weight in reading but not in the rule:**
  - LSD on role-1 slots only and on role-0 slots only (the second detects damage to exact frames);
  - a band-level distance that is not on the codec's grid: RMS dB difference of energies in 24
    Bark-spaced bands from 50 Hz to 8 kHz, 40 ms windows. It separates envelope error from fine
    structure and has no 7.86 dB floor;
  - a tonal measure: for the 10 strongest reference partials per 40 ms window, the share with an
    output peak within one bin and 6 dB. This is the only one of the three that rewards correct
    fine structure;
  - per-band mean offset in dB (bias check).
- **Intervals:** paired differences between arms, block bootstrap over groups, 95%.

**Success rule for stage (i), to state before the runs.**
1. `h3` is lower than `keyed` by at least 1.0 dB LSD over the passage, interval excluding 0.
2. `h3` is lower than `plc_gain` by at least 0.3 dB, interval excluding 0. If this fails while 1
   holds, the result is "level correction works, the envelope shape adds nothing measurable", and
   the cheaper `plc_gain` is the thing to ship.
3. `h3` is lower than both `h3_shuf` and `h3_anchor`, intervals excluding 0. If `h3_anchor` ties,
   role 1's bytes are not being used and the stage fails as a use of the side channel.
4. LSD on role-0 slots under `h3` is not above `keyed` by more than 0.2 dB.
5. Not in the rule, reported: the comparison with `estimator`, and `h3` against `h3_noise`.

The thresholds 1.0, 0.3 and 0.2 dB are my proposals from the level table above (a 6 dB level fix is
worth about 2 dB on role-1 slots, a quarter of all slots, plus overlap). Re-derive them on
development data before the freeze and say so in the protocol.

**What stage (i) can claim.** Role 0 exact and role 1 at the envelope floor gives at best about
`0.25 × 0 + 0.25 × 7.9 + 0.5 × PLC`. With PLC near 10–14 dB that is 7–9 dB, the estimator's
region. **Stage (i) cannot claim the 25% target and should not be scored against it.** Its job is
to show that the envelope side channel carries usable information on real frames.

### Stage (ii) · roles 2–3: Stage-1 beam over (j0…j3) with a gate

**Open design problem first.** With j0–j3 the known prefix ends at word bit 103 (octets 10–11 are
clear, j4 is 104–111). On my trace the envelope ended by then in 81% of frames and the flags in
49%. The beam's "exact4" is therefore not "envelope known". Options, to decide on development data:
- extend the search to j4, scoring with the same continuity terms (the bits in j4 are mostly
  top-band LSBs, so the evidence per bit is weak);
- or freeze a top-band rule: bands whose bits fall in j4 take their level from the anchored
  neighbour's envelope, and the extension is skipped when the flags are unknown.

**What a key hypothesis is.** A role's key byte is shared by its 15 frames in the group, so the
score pools the group's HQ frames of that role. State the minimum number of HQ frames per role
(the claim tightens its threshold at 4–5 anchored frames; below 4, abstain).

**Gate controls.** The claim's nulls (wrong anchor, garbage) are the easy ones. Required:

| control | construction | measures |
|---|---|---|
| truth-removed | pseudo-hidden role with known truth; delete the true (j0…j3) and every key within the bits that do not change the envelope; rerun the beam and gate | **false-accept rate when the truth is absent** |
| near-miss census | among accepted wrong keys, the Hamming distance to truth and the envelope error in dB | what a false accept costs |
| random-key frames | each frame of the role masked with an independent random key | the per-item null my previous memo proposed; no accept should survive |
| wrong anchor | the claim's control | kept, as the weak control |
| planted positive | truth inserted at beam entry | gate sensitivity apart from search loss |
| split-half | odd and even HQ frames of the role solved separately must agree on the committed bytes | **the only check that runs on real hidden roles**, where no truth exists |

**The acceptance numbers in the claim need this.** Acceptance of 92–95% on real files against 90.3%
exact on labelled groups means that either the populations differ or some accepts are wrong. It
cannot be told which without the truth-removed control.

**False-accept budget.** Price it, then set it:
1. On development data measure `G`, the LSD gain of a correctly keyed role over concealment, and
   `C`, the LSD loss of a falsely accepted role (best wrong key's envelope) against concealment.
   Near-miss envelopes are smooth by construction, so `C` may be small or even negative.
2. Break-even false-accept share among accepts is `G / (G + C)`. Budget: a quarter of break-even,
   and never above **5% of accepted roles**.
3. Evidence needed at the freeze: the one-sided 95% upper bound of the false-accept rate, in
   truth-present and truth-removed runs pooled by accepted role, is under the budget. For 5% that
   is 0 wrong in 59 accepted roles, or at most 2 wrong in 126.
4. The gate's thresholds (`validFrac`, `meanMad`) are refit on our development data. The claim's
   values are a starting point, not constants.

**Arms and rule.** As stage (i), with `h3` now covering every accepted role, plus `oracle4` (true
j0–j3, synthetic only) and `shuffled_key` (accepted keys permuted across groups, as in the speech
protocols). Success: lower than the frozen stage-(i) listener by a margin set on development data,
`shuffled_key` worse than stage (i), split-half agreement on real hidden roles at least the rate
seen on development pseudo-hidden roles minus a stated tolerance, and role-0 slots not harmed.

### Held-out references

**November 27 is spent** for keyed music, and its hidden-role words are inferred (B.5). It can only
be a descriptive run.

1. **Synthetic held-out (test 1, decisive for the method).**
   - New sources by a rule fixed before any download, as for vb05. For example: the first *N*
     tracks, in listing order, of a named public-domain or CC0 collection of orchestral and vocal
     music, 60–180 s of each, excluding anything by the performers already in syn-dev (Wangjaesan,
     the November 27 programme, the librosa examples).
   - Usability check fixed beforehand, on encoder statistics only: share of HQ mode bytes at least
     that of the DEV captures' music passages minus a tolerance. My toy signal would fail it (5.5%
     HQ), which is the point of the check.
   - KCBS-condition masking with a new seed. Two references: the encoder input (clean) and the
     exact stock decode. Both are true for every slot. Report both; the rule uses the exact decode,
     for continuity with keyed-music.
2. **Broadcast held-out (test 2, prospective, may end with no evaluation).**
   - **A published recording matched by fingerprint is the only independent reference I can see**
     for real hidden roles. The repository has done the identification step twice.
   - Passage rule, fixed before capture: the first passages, in capture order, of at least 60 s
     with at least 90% transform-coded mode bytes, whose keyed render or estimator render matches a
     published recording that can be obtained, and that is not a syn-dev source or a previously
     identified song. The fingerprint may use any arm's audio, because it selects the passage, not
     the score.
   - **Alignment and equalisation are fitted on role-0 slots only.** Time offset, clock ratio and a
     per-band gain (broadcast chain against the disc) are estimated from the exact role-0 frames,
     which are identical in every arm. Scores are then taken on role-1 (stage i) or roles 1–3
     (stage ii) slots. No arm can gain from the fit.
   - **The scale comes from a synthetic twin.** Encode the aligned, equalised disc audio with the
     stock encoder, apply the capture's own erasure pattern, and compute the erasure curve and the
     arms on the twin. The twin gives the passage's own 25/50/75% lines and the expected size of
     each arm's gain. The rule on the broadcast is then a fraction of the twin's gain, stated
     beforehand (for example at least half), with the shuffled control below it.
   - A reference check before any arm is scored, as in capture amendment 2: role-0-slot LSD between
     the keyed render and the aligned disc must be under a threshold calibrated on the twin.
     Otherwise the passage is void.
   - The AM simulcast is not a usable LSD reference for music (bandwidth, co-channel carriers, and
     the second-programme mismatch found today). It could at most support the band-level metric
     below 4 kHz as a descriptive figure.
3. **A fallback if no song is identified:** a registered descriptive result on real captures made
   of the checks that need no truth: split-half agreement, the eligible share, and role-0-slot
   non-inferiority. That is not a quality claim and should not be worded as one.

### Freeze mechanics

As in live-v3 and a3t-v2: protocol and `MANIFEST.sha256` in one commit, addenda outside the
manifest, each evaluation run once, failures reported as failures, and a Disclosures section that
lists every look at data, including the issue #6 text.

## D. Per-frame mixed scheduling

**Integration, not a protocol of its own.** Choosing a decoder per frame from the clear mode byte
adds no estimator. Three parts of it do carry decisions and belong in the music protocol's freeze:
- **Eligibility at core switches.** The first HQ frame after ACELP parses differently (A, erratum 8),
  and concealment state crosses cores. The rule for those frames is part of stage (i)'s method.
- **The class bit is in j0.** For roles 2–3 the scheduler cannot tell NORMAL from TRANSIENT until
  j0 is committed. This belongs to stage (ii).
- **Regression.** When the mixed listener is assembled, run it once as a non-inferiority check: on
  the speech sets it must not fall below v3, and on the music sets not below the frozen music
  stage. That is two reruns of existing frozen evaluations on development data, plus a line in the
  next listener's protocol. The keyed-or-estimator switch per group (December 3 handoff, item 2)
  is the same kind of rule and can be frozen with it.

## E. v4: role 3 at K = 64

Acceptance on real IQ is not evidence, as the handoff says. The smallest experiment that would
justify a freeze uses only what is already development data (the DEV proxy, hyun02, am02, and
vb05, which is spent as held-out since v3's run): rerun the role-3 search and re-ranker at K = 32
and K = 64 on the same groups and report, paired per role, (a) truth in the list, (b) top-1,
(c) share accepted and correct among accepted at the threshold re-derived by the frozen band rule,
and (d) the same acceptance with the truth deleted from each list, which is the false-accept rate
when the truth is absent and is the "null re-measured". vb05 bounds the prize: truth was in the top
32 for 93.0% of role-3 roles, so at most 7 points of roles can be reached, and v3 gained nothing on
role 3 by re-ranking. A v4 freeze is justified if top-1 on role 3 rises with a paired interval
excluding 0 on the synthetic sets pooled and on the DEV proxy separately, correct-among-accepted
does not fall below v3's 93.7%, and (d) does not rise. If the gain shows only as acceptance, stop.
Then the usual sequence: freeze, new held-out speakers by a pre-fixed rule, and its own prospective
capture test. The `7l4iou` files must be identified before anything derived from them is used, since
they may be session E.

## Open questions for the experiment session

1. Does issue #6 count word bits or payload bits? One line from the author settles claim 1's tail.
2. On DEV role-0 words, how often does the pointer after field 6 pass 128, and how often is
   `deng_cmode` 0? (Stage 0, item 2.)
3. ~~What is the layout of 0xFA frames?~~ Answered by Stage 0 (erratum 7).
4. ~~Does `post_hq2_swb()` or the extension zero a top band when `npulses` is 0?~~ No (erratum 4).
5. Which reference will the rule use on synthetic data: exact decode or encoder input? I recommend
   the exact decode in the rule and both in the report.
