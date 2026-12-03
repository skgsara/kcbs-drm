# HQ music, Stage 0: the field map on DEV words, and a source check of the consult memo (2026-12-03)

Development work for issue #6's HQ music direction (role-1 envelope-guided concealment, "H3"). It
answers Stage 0 of the [consult memo](https://github.com/skgsara/kcbs-drm/blob/claude/mythos-hq-music-consult/docs/consult/mythos-hq-music-protocol.md)
(branch `claude/mythos-hq-music-consult`, commit `ee6495f`): where each HQ field ends on real
broadcast words, and whether the memo's statements about the EVS bitstream hold. Nothing here is
registered or held out. The only data read are the two DEV group sets `work/devsets/dev0448.npz`
and `work/devsets/dev1246.npz`.

**Bit numbering.** A word is 264 bits: the mode octet (word bits 0–7), then 32 payload octets.
Payload bit *p* is word bit *p* + 8, and `st->next_bit_pos` counts word bits. Role 1 knows every
word bit below 128 (its first hidden octet, j5, is word bits 128–135). j4 is word bits 104–111.

## Answer

- **Role 1 has the exact HQ envelope on every DEV word.** In 8,635 role-1 HQ words the envelope
  ends by word bit 127. With the memo's eligibility rule (HQ, not an ACELP→HQ switch frame, read
  pointer after the p2a and band-shortening flags at most 128, energies within [−6.7, 45]),
  **8,564 are eligible (99.18%)**: dev0448 99.57%, dev1246 98.24%. The 71 others are 66 switch
  frames and 5 whose flags run past 128. The range check never failed.
- **Issue #6's claim 1 holds on our data, read as "the envelope is decodable from role 1's known
  bits".** An independent exact decoder (`envdec.c`) agrees with the trace on all 25,326
  NORMAL envelopes compared. The earlier archive-wide count was 3 envelopes past bit 128 in 24,389
  frames, so a rare j5 crossing remains possible. The pointer rule handles it.
- **Roles 2–3 with only j0–j3 do not have the envelope often enough.** On role-0 words the envelope
  ends by bit 104 (before j4) in 84.3% and the flags in 66.4% (dev0448 72.7%, dev1246 51.3%).
  A role-2/3 search must cover j4, or freeze a rule for the top bands.
- **The memo's codec statements mostly hold, with four corrections** (below). The most important for
  an H3 build: **H3 must run `hq2_bit_alloc()`**, because the allocation can turn a top-band p2a
  flag from 1 to 0 and then charge that band's lag bits. Setting the read pointer from the
  transmitted flags alone can place it 1–6 bits wrong.

## The field map on DEV (`fieldmap.py`, `fieldmap-dev.json`)

The traced decoder ([`build_trace.py`](build_trace.py)) is a patched copy of the reference
decoder with prints on stderr. Its PCM is byte-identical to `work/evs_gcc_independent/EVS_dec` on
all four streams. Streams are built over each capture's counter range in the receiver's erasure
pattern: (A) role 0 exact, all else erased; (B) as A, plus role 1 decoded as a good frame with
j0–j4 unmasked and j5–j10 left as ciphertext.

| | role 0, stream A | role 1, stream B |
|---|---:|---:|
| HQ words | 8,652 | 8,635 |
| 0xF8 NORMAL | 8,455 | 8,416 |
| 0xF8 TRANSIENT | 13 | 20 |
| 0xF9 HARMONIC | 129 | 133 |
| 0xFA (ACELP→HQ switch, NORMAL) | 55 | 66 |
| `deng_cmode` = 1 | 93.0% | 93.7% |

Pointer after each field (share at most 104 / 112 / 128 / 136, then the maximum):

| | after the envelope | after the p2a and shortening flags |
|---|---|---|
| role 0, all | 84.3 / 97.6 / 100 / 100%, max 127 | 66.4 / 90.6 / 99.97 / 100%, max 133 |
| role 0, HARMONIC | 67.4 / 96.9 / 100 / 100%, max 120 | the same (no flags) |
| role 0, TRANSIENT | all at most 91 | all at most 91 |
| role 1, all | 84.2 / 97.2 / 100 / 100%, max 127 | 66.2 / 90.7 / 99.94 / 100%, max 134 |

- **0xFB never occurs. 0xF8 is NORMAL or TRANSIENT, decided by j0's top bit. 0xF9 is always
  HARMONIC.**
- **0xFA is the ACELP→HQ switch frame.** Mode-octet bit 6 is the switch flag and bit 7 the ACELP
  frame-length bit. The class moves to word bits 8–9 (inside j0), the envelope starts at bit 10,
  and the HQ fields end at bit 199. Word bits 199–263 are the 65-bit ACELP switch block. It occurs
  exactly when the previous slot's clear mode octet is ACELP.
- **Right alignment.** All 8,597 non-switch role-0 HQ words end at bit 264. TCQ starts at the end of
  the flags and uses exactly its budget, and the fine gains are the next 4 bits. Extension bits:
  NORMAL 6 in 97.8% of words (otherwise 5 to 1), HARMONIC 4, TRANSIENT 0.
- **Band shortening is rare.** 20 of 8,510 role-0 NORMAL words set a shortening flag (0.24%), each
  exactly one. 1,712 (20.1%) read at least one flag.
- **Stream A decodes from concealed state.** Before a role-0 HQ word the decoder's `last_core` is
  not HQ in 12% of cases (TCX20 9.6%, ACELP 2.4%), against 3.6% in the broadcast. The parse is
  unaffected, but those frames start from a different state than the encoder's. This is a side
  effect of keyed decoding that exists today.

## Cross-check (`xcheck_envdec.py`, `xcheck-envdec.json`)

A second agent rebuilt the words from the DEV files itself and ran the exact, earlier-validated
envelope decoder [`envdec.c`](../../nov30/handoff-review/role0-labelled/envdec.c) on them.
- Its words are bit-identical to every good slot of the four streams.
- **env_end, env_start, `deng_cmode`, the LSB start, the band-energy range and the range flag agree
  on 25,326 of 25,326 NORMAL frames**, and on all 176 0xFA frames through a one-bit-shifted path
  that `envdec.c` was not validated for.
- Negative controls: matching against the row one cycle later agrees in 8.0%; re-masking role-1
  j4 changes the band energies in 888 of the 1,315 frames whose envelope passes bit 104 and in
  none of the 7,101 that end by bit 104.
- DEV envelopes are somewhat shorter than the earlier archive's (more than 104 bits: 15.6% against
  19.1%). Zero crossings past 128 on DEV are consistent with the archive's rate (probability 0.13).
- Only the envelope fields were checked independently. The flags, TCQ, extension and the
  HARMONIC/TRANSIENT envelopes rest on the trace alone.

## Source check of the memo (`verify-claims.json`)

Three agents, each asked to refute, read the EVS 16.3.0 source.

| memo statement | verdict |
|---|---|
| 7 signalling bits, then `hqswb_clas` at word bits 7–8; no voicing bit at 13.2 kb/s | confirmed for 0xF8/0xF9. In 0xFA/0xFB a last-frame-length bit follows, and the class is at bits 8–9 |
| the class straddles the mode octet; 0xF8 is NORMAL or TRANSIENT | confirmed |
| NORMAL envelope: mode bit, 5-bit first index, 21 Huffman codes, then 22 LSBs | confirmed |
| TRANSIENT envelope has 8 bands; a wrong j0 top bit makes a 22-band frame 8-band | **refuted: 32 bands (4 × 8), 31 codes, no LSBs** |
| `deng_cmode` = 0 layout | partly: the memo omits the 5-bit outlier position and the 3-bit shift field |
| 5 p2a flags and 0–4 shortening flags, NORMAL only | confirmed |
| TCQ uses exactly its budget; 4 fine-gain bits; the last fields end at 264 | confirmed (0xFA excepted) |
| the lag-bit count follows from the transmitted flags; "H3 needs none of the allocation" | **refuted: `hq2_bit_alloc()` can flip a top-band flag 1→0 and charge its lag bits. H3 must run the allocation (it needs no TCQ data)** |
| an exact NORMAL word with a shortening flag uses the concealed role 3's peaks | **corrected: concealed frames do not touch `prev_SWB_peak_pos`; the word uses the last good HQ frame's peaks (in a role-0-only receiver, the previous role-0 word, 80 ms back), or 0 after ACELP** |
| `post_hq2_swb()` zeroes a p2a = 1 top band with no pulses | refuted: nothing wipes it, apart from the fixed roll-off of bins 564–567. Energy in a p2a = 0 band is overwritten by the extension |
| with `prev_bfi` = 1 the phase ECU is always taken | confirmed. The prototype is re-taken if role 1 used the pitch-based concealment |
| `edct()` of the ECU's TDA frame is on the scale of the good-frame coefficients | confirmed |
| state left for the next frame | partly: the memo's list is incomplete (also `prev_En_sb`, `prev_ni_ratio`, `last_max_pos_pulse`, `old_coeffs`, pre-echo memories, the synthesis history) |

Further findings:
- **`env_stab` is never updated at 13.2 kb/s HQ.** Only the high-rate decoder writes it, so the phase
  ECU's music thresholds stay at the initial 0.75.
- **A possible crib for hidden roles.** A compliant encoder never writes class 3 (HVQ) at 13.2 kb/s.
  So in a 0xF9 word payload bit 0 must be 0. If a hidden role has a 0xF9 word in the group, this
  fixes the top bit of that role's j0 key byte. A wrong top bit on 0xF9 gives a silent class-3
  misparse, not an error exit, and leaves `prev_hqswb_clas` = 3 for the next frame.
- **Mode octets 0xFC–0xFF are TCX20** (word bit 5 = 1), not HQ.

## Reproduce

```sh
python3 examples/dec03/hq-stage0/build_trace.py
PYTHONDONTWRITEBYTECODE=1 work/venv311/bin/python examples/dec03/hq-stage0/fieldmap.py --check --jobs 2
work/venv311/bin/python examples/dec03/hq-stage0/xcheck_envdec.py
```

`build_trace.py` copies the reference tree to `work/hq-stage0/trace/` and patches the copy. The
per-frame table (`work/hq-stage0/fieldmap-frames.csv.gz`, 25,939 rows) and the streams stay in
`work/`.

## Data read

Only `work/devsets/dev0448.npz` and `dev1246.npz`, and the EVS source. Nothing under `contrib/`,
no capture recording, no session E file and no data branch. No process was signalled.
