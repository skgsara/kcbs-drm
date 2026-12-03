# HQ music, H3: role-1 envelope-guided concealment, build and development pilots (2026-12-03)

Development work for issue #6's HQ music direction. H3 conceals a lost role-1 HQ frame with the
decoder's own concealment, rescaled band by band to the HQ band envelope that role 1's known bits
decode exactly ([Stage 0](../hq-stage0/README.md)). The design follows the HQ music consult memo
(commit `a7dbee1`, the H3 hook spec and its errata). **Nothing here is registered or held out.**
The only data read are the DEV group sets `work/devsets/dev0448.npz` and `dev1246.npz` and the
synthetic development music listed below.

## Answer

- **H3 works on real broadcast words.**
  - 96.4% of role-1 HQ words are eligible (8,320 of 8,635).
  - The read pointer lands exactly on word bit 264 in every eligible frame, and no decode failed.
  - H3's output depends only on bits role 1 knows: given the unmasked word, its PCM is
    byte-identical.
- **On the frames it touches, H3 beats stock concealment.** Over the 1,419 role-1 frames H3 acted
  on in nine music streams in the KCBS erasure pattern:
  - LSD falls by 0.37 dB [−0.43, −0.31] against keyed decoding, and falls on all nine streams;
  - the Bark-band error falls by 1.11 dB, about 25%.
  - A shuffled envelope is 3.5 dB worse and the previous role-0 word's envelope 0.47 dB worse. So
    the frame's own envelope is what helps.
- **Across the whole stream the effect is negligible.**
  - Whole-stream LSD falls by 0.021 dB [−0.024, −0.017].
  - Those frames are 3% of all frames. Decoding exactly those frames perfectly would reach only
    −0.30 dB.
  - On broadcast, where HQ is about twice as common, the critique estimates −0.04 to −0.09 dB. That
    is at most about 2% of the gap between the estimator (8.92 dB) and the music target (3.516 dB).
- **Role-1 H3 is therefore not a route to the music target.** What it does show is that role 1's
  known bits carry frame-specific envelope information that a decoder can use. The music target
  still needs most hidden frames exact.
- **About half of the gain over keyed is level, not shape.**
  - The shape effect is real: given both arms the ideal broadband level, H3 still wins by 0.32 dB
    (synthetic) and 0.58 dB (DEV-B).
  - There is no evidence that the concealment's fine structure helps. H3 and a sign-randomised
    variant tie, and position-only peak matching does not change.
- **Two biases are open:**
  - H3 renders 1.4–5.9 kHz 1.3–3.1 dB hot, because the codec renders noise-filled bands about 4 dB
    below 2^band_energy;
  - HARMONIC frames get worse: +0.76 dB synthetic, +0.80 dB DEV-B.

## Decision: closed, not registered (consult memo `69cf5e3`, 22:16 UTC)

The consult memo's follow-up (`docs/consult/…-hq-music-decisions.md` on the consult branch, commit
`69cf5e3`) recommends closing role-1 H3 without a registered protocol. This README is the
descriptive record. **Not registered, not held out.**
- **Why.**
  - The whole-stream effect (−0.02 dB synthetic, estimated −0.04 to −0.09 dB on broadcast) is far
    below the 5.4 dB gap to the music target.
  - On music the output would be the estimator anyway. Keyed decoding scores 14.28 dB on November
    27, against 8.92 dB for the estimator.
  - A registration would spend scarce held-out music to confirm a sign that is already known.
- **Fine structure is the limit.** An envelope-exact frame scores 8.56 dB per frame and an exact
  frame 0.98 dB. So 7.6 of the 8.6 dB is fine structure, which no envelope can supply.
- **Withdrawn.** The memo withdraws its stage (i) rule item 1 (1.0 dB over the passage) and T4's
  ±0.5 dB as pass criteria. The spec's `edct()` steps should read "double-precision DCT-IV".
- **The role-2/3 envelope beam (stage ii) is not built.** Exact envelopes for every hidden HQ frame
  would close about 0.2 dB, 3–5% of the gap (the memo's estimate).
- **One by-product is kept in view: HQ envelopes as evidence for the speech keys.**
  - A hidden role's j0..j3 key bytes also unmask its HQ frames' envelopes. In a role that mixes HQ
    and ACELP frames, envelope plausibility is evidence for the key bytes, independent of the LSF
    model.
  - Count on the DEV group sets (clear mode octets, accepted groups): roles with at least 2 HQ and at
    least 4 ACELP frames.

    | | dev0448 | dev1246 |
    |---|---|---|
    | share of all roles 1 / 2 / 3 | 2.5 / 2.6 / 3.0% | 11.7 / 11.6 / 12.1% |
    | share of the roles with at least 4 ACELP frames | 13.7 / 14.5 / 16.2% | 22.1 / 21.9 / 22.7% |

  - Such roles have about 5 HQ frames each. This is above the memo's "a few percent" drop line.
  - The envelope spans j0..j3, so the evidence is joint with the pitch byte j2 and with j3. Using it
    needs a beam like issue #6's, and it is not started.

## Build (`build_h3.py`, `h3_hook.c`, `h3_hook.h`, `h3.patch`, `build.json`)

`build_h3.py` copies the EVS 16.3.0 reference tree to `work/h3/src`, adds the hook and patches
`hq_core_dec.c` and `hq_lr_dec.c` with asserted string replacements. Binary `work/h3/EVS_dec_h3`
has SHA-256 `7e0d5459…`, and the patch has SHA-256 `9882b135…`.
- **Where it runs.** In the lost-frame branch of `hq_core_dec`, directly after `hq_ecu()`.
- **What it does.** On a snapshot of the decoder state it:
  1. parses the side word up to the extension: class, envelope, p2a and shortening flags,
     `hq2_bit_alloc`;
  2. skips the TCQ block by its post-allocation budget;
  3. checks that the pointer ends at 264;
  4. rescales the concealment spectrum C per band, g_k = sqrt(E_k / S_k);
  5. runs the stock extension;
  6. restores the state.
- **Side words.** They arrive through `H3_SIDE`: 38-byte records of {u32 frame index, u8 mode,
  u8 word[33]}. The frame itself is written as lost.
- **Modes.** 0 off, 1 h3, 2 plc_gain (one broadband gain), 3 h3_noise (random signs), 4 oracle,
  5 transform pass-through.
- **Deviations from the spec.**
  - The transform is an exact double-precision DCT-IV. With float `edct()` the round trip perturbs
    frames at float precision, and the decoder amplifies that (T5).
  - E_k = 2^band_energy rather than the fixed-point `Ep[]`, which reads zero below band energy 6.
  - All deviations are listed in `build.json`.

## Plumbing tests (`plumbing.py`, `plumbing.json`)

| test | what | result |
|---|---|---|
| T0 | no side file, or mode 0: PCM identical to stock | pass, 9 of 9 |
| T1 | transform scale and round trip | pass, max relative error 3.6e-7 |
| T2 | the oracle parse on a snapshot reproduces every good HQ word's spectrum | pass, 9,908 words bit-exact |
| T3 | the pointer ends at 264 in every eligible frame (modes 1–3) | pass, 0 assert rows |
| T4 | H3 with the oracle's core spectrum renders each pulse band within ±0.5 dB | **fail as written**: 46%. Clean bands are exact (0.000 dB); the shortfall is the codec's gain tweak, fine gains and noise fill, which need TCQ bits role 1 lacks |
| T5 | mode 5 on every role-1 frame: PCM identical to stock concealment | pass |
| T6 | mode 2 with E = S gives g = 1 and stock PCM | pass |

**Divergence.** The stock decoder is chaotically sensitive. Scaling the concealed frames by
1 + FLT_EPSILON changes later exact frames by up to 13,652 LSB on DEV. Arm comparisons must
therefore come from one pinned binary and use a group-block bootstrap.

## Pilots

### Synthetic music in the KCBS erasure pattern (`pilot_syn.py`, `pilot-syn.json`)

- **Streams.** Nine development streams, built by `prepare_music.py` from pinned downloads and
  encoded at 13.2 kb/s SWB:
  - the four syn-dev music sources of `scripts/build_mask_benchmark.py`: seashore, vibeace, brahms,
    fishin (not the November 27 programme);
  - the five Wangjaesan album tracks of `scripts/mask_method_params.py` (wjs01, 04, 07, 10, 13).
- **Setup.** Role 0 is exact. Role 1 is lost, with its true word given as side bits and j5–j10
  masked. Roles 2 and 3 are lost. The reference is the all-good decode.
- **S1.** The set of frames H3 acted on: 1,419 active frames, 12% of role-1 slots and 3.0% of all
  frames.

| comparison (paired group-block bootstrap, 95%) | S1 slots | whole stream |
|---|---|---|
| h3 − keyed, LSD | −0.368 [−0.425, −0.314] | −0.0205 [−0.0238, −0.0172] |
| h3 − plc_gain, LSD | −0.474 | −0.0214 |
| h3 − h3_shuf (shuffled envelope) | −3.48 | −0.133 |
| h3 − h3_anchor (previous role-0 envelope) | −0.470 | −0.0219 |
| h3 − h3_noise | +0.021 [−0.012, +0.051] | −0.0004 |
| h3 − keyed, Bark-band dB | −1.114 | |
| h3 − keyed, tonal share | +0.112 (position only: no change) | |
| exact role 1 on S1 − keyed | | −0.295 (the ceiling) |

- **Erasure curve.** Keyed sits at 64.02% equivalent erasure and h3 at 63.89%.
- **Damage.** Role-0 slots are unchanged: −0.0007 [−0.0020, +0.0006].
- **HARMONIC.** On the 61 HARMONIC frames LSD rises by 0.76 dB [0.53, 1.00].

### DEV broadcast words (`pilot_dev.py`, `pilot-dev.json`, `pilot-dev-frames.npz`)

- **(A) Real role-1 condition, no truth.** The eligibility figures above come from here.
  - Stock concealment misses a median 1.2 dB of level, and is too loud in 28% of frames.
  - Changes to role-0 slots beyond a float-size perturbation are +0.075 dB. Without truth, their
    sign is unknown.
- **(B) Pseudo-hidden, with truth.** Odd-cycle role-0 words play a hidden role: the frame is lost
  and its exact word, with j5–j10 masked, is the side word. The target is the fourth frame of a
  7-frame erasure, so it is harder than real role 1 (`prev_bfi` = 1, an 80 ms-old prototype).
  On 2,446 active targets, in file framing:
  - h3 − keyed is −1.117 dB [−1.21, −1.03];
  - h3 − plc_gain is −0.878 dB;
  - h3 − h3_noise is +0.006 dB.
  - Reweighted to the real role-1 level distribution, h3 − keyed becomes about −0.74 dB.
- **Framing correction.** `pilot_dev.py` scores slots 74 samples early. The critique and the
  synthetic pilot measured where H3's changes start: sample 640i + 0 to 12 of the output file. So
  file frame i is decoder frame i. `pilot-dev.json` still holds the shifted numbers (−1.03 / −0.77
  dB). The file-frame numbers above are the ones to quote.

## Critique (`critique.json`)

An independent agent recomputed every headline number from the pilots' PCM with its own code and
bootstrap seeds. It matches to 0.0 dB per frame. Its list of what to fix before any freeze:
1. Choose the reference: a decode, or the recording. The effect differs 2.5× between them, and the
   bias correction depends on the choice.
2. With a decoded reference, fit a per-band rendition offset on development data and apply it in
   every arm. Then re-run T4 and both pilots.
3. Add a dB-domain level-only arm as a hook mode. Score "h3 beats level" against it: an offline
   approximation leaves only about 0.2 dB on synthetic music.
4. Freeze a HARMONIC policy, and record that it came from development data.
5. Re-derive the pass thresholds. The memo's 1.0 dB over the passage cannot be met by
   construction. Score the hooked slot plus the next one.
6. Regenerate `pilot-dev.json` in file framing.
7. Take magnitudes from the synthetic pilot, not DEV-B.
8. Log every `H3_*` setting and the patch hash in `H3_LOG`, or gate the test switches behind
   `H3_TEST=1`.
9. Pair each control comparison on frames where both arms acted.
10. Run the estimator arm, and add a harder wrong-envelope null for the role-2/3 beam.
11. Choose held-out music whose HQ share is close to the broadcast's (12% of role-1 slots in the
    synthetic music against 27% on DEV).

## Reproduce

```sh
nice -n 15 python3 examples/dec03/h3/build_h3.py
nice -n 15 work/venv311/bin/python -I examples/dec03/h3/prepare_music.py
nice -n 15 work/venv311/bin/python examples/dec03/h3/plumbing.py --jobs 2
nice -n 15 work/venv311/bin/python examples/dec03/h3/pilot_dev.py --jobs 2
nice -n 15 work/venv311/bin/python examples/dec03/h3/pilot_syn.py --jobs 2
```

- **Inputs.** The pilots need the Stage-0 streams (`work/hq-stage0/streams`, from the Stage-0
  scripts) and `work/h3/syn` (from `prepare_music.py`).
- **Disk.** The decoded PCM is deterministic and was deleted after the critique (4.4 GB).
  `--reuse` decodes only the missing runs.

## Data read

Only `work/devsets/dev0448.npz` and `dev1246.npz`, the Stage-0 streams built from them, the pinned
music downloads in `work/h3/downloads`, and the EVS source. Nothing under `contrib/`, no capture
recording, no session E file and no November 27 or 28 data. `score_music.py` was imported for
`lsd()` only. No recorder process was signalled.
