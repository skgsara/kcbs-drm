# hq_pulse_probe: exact instrumented EVS decoder for HQ low-rate MDCT internals

`hq_pulse_probe` is the 3GPP EVS float reference decoder (TS 26.443, the tree at
`work/ref/evs/src/c-code`). Copies of two files carry read-only capture hooks. For every
frame that runs through `hq_lr_dec()`, it reports the following:

- the integer spectrum `inp_vector[0..639]` right before `mdct_spectrum_denorm()`. The
  handoff calls this vector the "pure TCQ pulses".
- the same vector before the LSB-TCQ restore.
- the per-band log2 energies.
- the TCQ band layout, bit allocation and decode order.
- the bit position of every stage, plus a per-band "dependency horizon".

The probe gives the same PCM as `EVS_dec`, bit for bit. `pulse.py` is the Python API.

```
probe/
  build.py            build (python3 build.py [--jobs 2] [--clean]) -> hq_pulse_probe, build.json
  hq_probe.diff       the ONLY change to reference code (patch -p1 against work/ref/evs/src/c-code)
  src/hq_lr_dec.c     reference lib_dec/hq_lr_dec.c   + hooks (== reference + diff; build.py checks)
  src/tcq_core_dec.c  reference lib_dec/tcq_core_dec.c + hooks
  src/hq_probe_hooks.h, src/hq_pulse_probe.c   hook declarations, harness (protocol in its header)
  pulse.py            Python API (below)
  validate_target.py  validation on group 43752489 (tasks 5a-c)
  history_test.py     decoder-history study (task 4)
  make_synth.py       synthetic EVS streams with full ground truth (synth/*.npz)
  target_analysis.py  worked example: the handoff's cosine/MAD statistics and an invariant-bin check
  bench.py            throughput
  results/            JSON/TSV/logs written by the scripts above
  obj/                cached object files (scratch)
```

## Build

```
python3 work/handoff-check/probe/build.py --jobs 2
```

The build uses gcc 13.3.0 with `-O2 -std=gnu99 -fno-strict-aliasing -fwrapv -ffp-contract=off`.
These are the flags of `scripts/build_evs_candidate_decoder.py`. The build compiles
`lib_com/*.c` and `lib_dec/*.c` with three exceptions: it leaves out `lib_dec/decoder.c`
(the reference `main()`) and replaces `lib_dec/hq_lr_dec.c` and `lib_dec/tcq_core_dec.c`
with the patched copies. It then adds the harness. `build.py` first checks that
`reference + hq_probe.diff == src/*`, and records every source hash in `build.json`. A
clean build with 2 jobs takes about 12 s.

Binary: `hq_pulse_probe`, SHA-256 `48156c743a25fa1af09fcc7f3f7e8b76f4bda0bf0dd3443c05a7ba3987265979`.

### The patch (hq_probe.diff, SHA-256 023ef0e7…)

The patch only adds function calls that copy values into the record of the current frame.
The reference body of `hq_lr_dec()` is renamed `hq_lr_dec_ref()`, and a wrapper with the
original signature calls `probe_hq_enter`, then the reference body, then `probe_hq_exit`.

| hook | where (patched copy) | captures |
|---|---|---|
| `probe_hq_header` | after `hqswb_clas` / transient flag | `hqswb_clas`, `is_transient`, `bit_env_start` |
| `probe_hq_env` | after `band_energy_dequant()` | `band_energy[]`, `bands`, `ebits`, `bit_env_end` |
| `probe_hq_alloc` | just before `tcq_core_LR_dec()` | `bit_budget`, band layout after SPT, `p2a_flags`, `Rk_fx`, SPT shortening |
| `probe_tcq_start` | in `tcq_core_LR_dec()`, before the bits are read | `bit_tcq_start` |
| `probe_tcq_band` | after each band's `npulses[...] = pulsesnum` (3 loops) | bits the arithmetic decoder had pulled |
| `probe_tcq_raw` | before `LoadTCQdata()` | `pulses_raw`, `ar_loaded_raw` |
| `probe_tcq_end` | after `ar_decoder_done()` | `ar_loaded`, `bit_ar_end` |
| `probe_hq_pulses` | right before `mdct_spectrum_denorm()` | `pulses` (= `inp_vector`), `npulses`, `k_sort` |
| `probe_hq_exit` | wrapper, after the reference body | `bit_hq_end`, `ber_hq`, `prev_*_out`; in LIGHT mode it may `longjmp` out |

## Task 1: where the quantities live in the reference source

Line numbers are in the unmodified `work/ref/evs/src/c-code` (ETSI 26443-i00).

- **`hq_lr_dec()`** is at `lib_dec/hq_lr_dec.c:35`. It is called from `hq_core_dec()` at
  `lib_dec/hq_core_dec.c:171` with `num_bits = total_brate/50 - next_bit_pos` (`:80`). The
  ACELP->HQ switching bits are already subtracted by `core_switching_hq_prepare_dec()`
  (`:70`). `core_switching_flag` comes from the bitstream (`decision_matrix_dec.c:387`).
- **Integer pulse spectrum:** `int inp_vector[L_FRAME48k]` is declared at `hq_lr_dec.c:46` and
  zeroed at `:91`. `tcq_core_LR_dec()` fills it (`:774`), and it is consumed by
  `mdct_spectrum_denorm(inp_vector, y2, ...)` at **`:784`**. The probe copies it at `:784`.
  That copy is `pulses`, the handoff's `inp_vector[0..639]`.
  - `tcq_core_LR_dec()` is at `lib_dec/tcq_core_dec.c:20`. At `:143-161` it reads all
    `bit_budget` bits at once into a private byte buffer, padded with 2 zero bytes.
    `ar_decoder_start` is at `:167`.
  - The SWB band loop is at `:362-396`. Bands are decoded in `k_sort` order (`srt_vec_ind_fx`,
    `:140`), which is **ascending bit allocation Rk**. Bands with no allocation come first.
    Then mid/high bands follow, and the low bands with the most bits come last.
  - Per band, `decode_position_ari_fx` / `decode_mangitude_tcq_fx` or `decode_magnitude_usq_fx`
    / `decode_signs_fx` run (`lib_com/tcq_position_arith.c:249, 553, 393, 735`). Then
    `LoadTCQdata` (`:398`) decodes 10 uniform LSB-TCQ symbols at the **end** of the arithmetic
    stream, and `ar_decoder_done` (`:402`) rolls back `AR_BITS-2 = 14` bits.
  - `RestoreTCQdec` (`:411-428`, `tcq_position_arith.c:1950`) then rescales every allocated
    band by `1/QTCQ = 5`. On bands with more than one pulse and some |m| > 1, it adjusts up to
    20 nonzero magnitudes by ±1 from the LSB-TCQ path.
  - So the final `pulses` are `5*m` or `5*m±1`: the target frames show |values| 4, 5, 6, 9,
    10, 11, 14, 15, 16, 19, 20, 21, 24, 25, 26, 31 and 41. The probe also returns
    `pulses_raw`, the vector before the restore.
  - The arithmetic decoder (`tcq_position_arith.c:1173 ar_decoder_start`, `:1192 ar_decode`,
    `:1320 bitstream_load_bit`) uses `MAX_AR_FREQ = 16383` (`cnst.h:1648`) and a 16-bit
    window. It returns 0 past the buffer.
- **Band log2 energies:** `band_energy_dequant()` is at `hq_lr_dec.c:1073`, called at `:150`.
  It reads the mode bit (`:1093`) and runs Huffman decoding through `large_symbol_dec` /
  `small_symbol_dec` / `small_symbol_dec_tran`, then sets `band_energy[k] = L_qint*bq1[k]`
  (`:1135`). Transient frames are reversed by `reverse_transient_frame_energies` (`:1140`).
  `Ep = 2^band_energy` (`:217-224`) confirms the log2 domain.
  - At 13.2 kbps SWB there are 22 bands for normal and harmonic frames and 32 bands
    (4 × 8) for `HQ_TRANSIENT`. The band layout comes from `hq2_core_configure()`.
  - In the target frames the energies are multiples of 0.6, in the range 12.6 to 27.0.
  - BER exits: a band energy outside [-6.7, 45] (`:156`) or `bit_budget < 2` (`:208`). The
    record then gets `kind = 2` with `ber_hq = 1`.
- **Signalling:** for mode octets `F8`–`FB`, `hqswb_clas` is frame bits 7–8, which is the LSB
  of the clear mode octet and the MSB of masked payload byte 0. The envelope starts at bit 9.
  So `F8` frames are `HQ_NORMAL` or `HQ_TRANSIENT` depending on `p0 & 0x80`. Frame 23
  (`FA`, a core-switching frame) starts `hq_lr_dec` at bit 8, with `num_bits` 191.
  `F8` frames have 257.
- **Bit-position convention (all records):** these are frame bit indices 0..263 of the
  264-bit frame. The mode octet is bits 0..7, and payload byte `p` is bits `8+8p .. 15+8p`.
  So mask byte `j` (payload `3j`) is bits `8+24j .. 15+24j`: p12 = bit 104 and p21 = bit 176.
  In group 43752489:
  - `bit_env_end` is 78..101.
  - `bit_tcq_start` is 78..106 (the p2a flags and SPT flags sit between), so p12 (bit 104) is
    sometimes still before the TCQ block.
  - `bit_tcq_block_end = bit_tcq_start + bit_budget` is 254 for 31 of the 36 `F8` frames. It
    is 255 for frames 31 and 54, 256 for frame 48 and 260 for transient frames 51 and 52.
    These match the handoff's `end`, including its "`end == 255` at role-2 index 7"
    (frame 54).
  - `bit_hq_end` is 264 for `F8` frames. Fine gains and BWE fill the rest.
  - The `FA` core-switching frame 23 has its TCQ block end at 189 and `bit_hq_end` at 199;
    the ACELP switching bits follow.

## Harness modes (src/hq_pulse_probe.c)

- **STREAM:** one persistent decoder state. Frames are decoded and committed exactly like
  `lib_dec/decoder.c main()` (G.192 branch, `-q -no_delay_cmp`). It returns PCM plus one
  record per frame, and supports erased frames (G.192 bad frame, 0 bits). The full-frame
  `bfi_out`, `ber_detect`, `next_bit_pos` and `clip_count` match `evs_candidate_decoder`.
- **LIGHT:** every frame is decoded from the pristine post-INIT state, a `memcpy` of the
  `Decoder_State` struct. A second `init_decoder()` gives the light state its own heap objects.
  - The real `read_indices()` + `evs_dec()` run. The hook `longjmp`s out after
    `hq_lr_dec()` returns, or right after the pulses with `stop_at_pulses`, so there is no
    synthesis and no PCM.
  - Before decoding, a copy of `evs_dec()`'s preamble up to the reference
    `decision_matrix_dec()` skips frames that are not LR-MDCT. Records mark these frames
    with flag 4, and `noskip=True` turns the skip off. Across 4,860 frames, the skipped
    frames and the LR-MDCT records were the same with and without the skip.
  - An optional per-frame context `(prev_hqswb_clas, prev_SWB_peak_pos[4])` overrides the
    only history that matters (next section). `chain=True` carries that context from frame
    to frame, which reproduces a contiguous STREAM.

Protocol: u32 cmd, u32 len, payload → u32 status, u32 len, body. The commands are
1 INIT, 2 STREAM, 3 LIGHT, 4 RESET, 5 QUIT. Frame records use the `evs_candidate_decoder`
format: `u8 flag (0 good / 1 bad), u8 0, u16 nbits, bytes`.

## Task 4: does the pulse vector depend on decoder history?

**Answer:** yes, but only through one narrow path. The source analysis predicts it and every
test confirms it. History enters the pulses only through `st->prev_hqswb_clas` and
`st->prev_SWB_peak_pos[4]`:

- For `HQ_NORMAL` frames at 13.2/16.4 kbps SWB, `flag_spt = 1`. For each of the last 4 bands
  with `p2a_flags = 1`, one bitstream bit (`hq_lr_dec.c:1277`) chooses a *shortened* copy of
  the band.
- Its width comes from a table (`bw_SPT_tbl`), but its **position** is centred on the
  previous frame's peak bin `prev_SWB_peak_pos[k]` (`hq2_core_com.c:389
  spt_shorten_domain_pre`, called at `hq_lr_dec.c:203`). If the previous frame had no peak,
  the copy sits at the band centre.
- The peaks are reset when the previous class was not `HQ_NORMAL` (`hq_lr_dec.c:138`), when
  the previous core was ACELP or TCX (`core_switching_dec.c:90, 269`), and at init
  (`init_dec.c:306, 321`). They are updated in `updat_prev_frm` (`swb_bwe_com_lr.c:2024-2041`)
  from the previous frame's decoded spectrum.
- The band widths, bit allocation, decode order, envelope, bit positions and **the in-band
  pulse values do not depend on history**. Only the bin offset of a shortened band can change.
- The bit budget does not depend on history either, because `core_switching_flag` and the
  ACELP `L_frame` bit are read from the bitstream.

Evidence (`history_test.py` → `results/history_test.json`; target: `validate_target.py`):

| test | HQ frames | from reset (LIGHT) identical | LIGHT + STREAM ctx | LIGHT chain |
|---|---|---|---|---|
| group 43752489, claimed key, after 43752488 (role 0 only) | 37 | 37 (no SPT shortening in this group) | 37 | 37 |
| broadcast role-0 frames, 221 CRC-keyed groups, other roles erased | 1544 | 1544 (1 shortened frame, prev peak 0) | 1544 | 1544 |
| synth `hqspt` (101 frames shortened) | 103 | 2; 101 differ | 103 | 103 |
| synth `bright` / `tonal` / `mixed` | 19 / 7 / 192 | 15 (4 shortened differ) / 7 / 192 | all | all |

- **Where the differences are:** in all 105 frames that differed, every field that does not
  depend on history was identical. This covers kind, stage, raw and final in-band values,
  energies, widths, npulses, `k_sort`, `Rk`, horizons, bit positions and BER. Every
  differing bin lies in the last 4 bands. Each differing frame was shortened and had a
  different `prev_peak_in`.
- **Other histories, `hqspt`:**
  - Prepending another stream gives 103/103 identical, because the previous core was not HQ
    and the peaks are reset.
  - Erasing every 4th frame gives 7/77 identical; 70 frames differ, all only in placement.
    LIGHT with the context of that erased stream gives 77/77 identical, and chain gives 77/77.
  - Starting at frame 56 gives 0/55 identical (all in placement).
- **Garbage input:** 400 role-1..3 candidates of group 43752489 had random bytes at the
  unknown positions (every fourth had all masked bytes random): 203 hit the
  envelope-BER exit and 197 gave pulses. LIGHT matched a from-reset single-frame STREAM
  decode in **400/400** cases, across all fields. 20 random 60-frame candidate groups gave
  740 frames that entered `hq_lr_dec`, including 54 shortened frames. LIGHT chain and
  LIGHT + context matched STREAM in **740/740** cases.
- **Output rate:** the pulses are the same at 8, 16, 32 and 48 kHz (37/37 each).

Practical consequences:

1. **Stateless mode.** In broadcast music like 43752489, SPT shortening was used in 0 of 37
   frames under the claimed key and in 1 of 1,544 role-0 frames. That one frame had a zero
   previous peak. So LIGHT from reset already gives the in-context pulses. For exact
   in-context pulses in general, use `ctx` or `chain=True`.
2. **Roles still being searched.** The context of a role-r frame comes from its predecessor
   (role r-1), which may itself be unknown. For such frames, the placement of shortened bands
   is undetermined unless the predecessor is HQ but not `HQ_NORMAL`, or not HQ at all. Check
   `rec['spt_shortened']` (a bitmask of the last 4 bands). When it is 0, the frame has no
   history dependence.

## Task 5: validation on group 43752489 (`validate_target.py` → `results/target_validation.json`)

The input is the history group 43752488 (role-0 frames, other roles erased) followed by the
60 frames of 43752489 under the claimed full key, 120 frames in all.

- **(a) PCM exactness.**
  - The probe's STREAM PCM (48 kHz, 115,200 samples) is **bit-identical** to the PCM of
    `evs_candidate_decoder` FEED and of the stock `EVS_dec -q -no_delay_cmp 48`
    (SHA-256 3e81f982…).
  - The target part is identical to `work/handoff-check/pcm_claimed_all4.npy` from earlier
    in this session.
  - The per-frame `bfi_out`, `BER_detect` and `next_bit_pos` equal the candidate decoder's
    diagnostics.
  - The target has 0 `bfi_out`, 0 `BER_detect` and 0 clipped samples.
- **(b) STREAM vs LIGHT.** All 37 LR-MDCT frames are identical in every field when decoded
  four ways: from reset, with the STREAM context, as a chain, and with the group decoded
  alone from reset. The LIGHT pre-check skipped all 23 non-LR frames (GSC/ACELP), with 0
  mismatches. With `noskip`, no skipped frame reached `hq_lr_dec`.
- **(c) Role-0 HQ frames (exact truth):**

| frame | cycle | class | bands | nonzero | sum\|p\| | max\|p\| | env end | TCQ block | ar end | log2 E min/mean/max | nonzero bins with horizon ≤ 176 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 24 | 6 | NORMAL | 22 | 40 | 267 | 21 | 92 | [98,254) | 252 | 16.2/21.7/26.4 | 13 |
| 28 | 7 | NORMAL | 22 | 34 | 261 | 21 | 98 | [103,254) | 253 | 15.0/21.7/25.8 | 12 |
| 32 | 8 | NORMAL | 22 | 39 | 264 | 21 | 97 | [102,254) | 253 | 14.4/21.2/27.0 | 12 |
| 36 | 9 | NORMAL | 22 | 34 | 265 | 21 | 94 | [99,254) | 253 | 14.4/20.7/26.4 | 13 |
| 40 | 10 | NORMAL | 22 | 38 | 268 | 21 | 85 | [91,254) | 253 | 15.0/22.3/25.2 | 17 |
| 44 | 11 | NORMAL | 22 | 38 | 268 | 16 | 92 | [97,254) | 253 | 13.8/20.1/24.0 | 13 |
| 48 | 12 | NORMAL | 22 | 41 | 261 | 24 | 79 | [85,256) | 255 | 12.6/18.7/23.4 | 17 |
| 52 | 13 | TRANSIENT | 32 | 44 | 307 | 31 | 79 | [79,260) | 252 | 15.0/21.4/27.0 | 21 |
| 56 | 14 | NORMAL | 22 | 36 | 262 | 21 | 93 | [98,254) | 253 | 17.4/21.9/27.0 | 14 |

All 37 frames are in `results/target_frames.tsv`. The pulse vectors are nonzero and
plausible: 34–44 pulses in low and mid bins, and no pulses in the top 5 bands, which got no
allocation (`p2a = 0`, `Rk = 0`). The total |p| is about 265, as expected for a TCQ pulse
budget that is nearly fixed by the bit budget. The envelope peaks in bands 0–3.

### Worked example: the handoff's Stage-3/5 numbers (`target_analysis.py`)

This uses the claimed key and `mdct_cos`, `smooth3` and `band_energies` from `pulse.py`. It
compares adjacent roles in the same cycle over non-transient LR-MDCT frames of cycles 6–14.
The baseline draws 300 random j5..j10 suffixes and keeps the true j0..j4.

| pair | cos (probe) | handoff | baseline mean ± sd | z (probe) | handoff z | env MAD (probe / handoff) |
|---|---|---|---|---|---|---|
| R0→R1 | **0.8508** | 0.8508 | 0.688 ± 0.022 | 7.29 | 6.58 | 0.740 |
| R1→R2 | **0.8533** | 0.8533 | 0.690 ± 0.022 | 7.41 | 8.16 | 0.739 |
| R2→R3 | **0.8499** | 0.8499 | 0.677 ± 0.022 | 8.03 | 8.23 | **0.8455** (handoff max 0.8455) |
| R3[c14]→43752490 R0[c0] | **0.8974** | 0.8974 | – | – | 2.87 | **0.6818** (handoff min 0.6818) |

- The probe reproduces the handoff's cosines and the ends of its MAD range to 4 decimals. So
  `pulses` is the same quantity the handoff used.
- The z values differ because the baseline construction is not specified exactly in the
  handoff.
- The true suffix ranks first among the 300 random suffixes for every role.
- This checks that the statistic is consistent. It is **not** an independent verification of
  the claimed roles 1–3.

**Invariant bins vs exact horizons.** Unknown bytes were j7..j10 (role 3: j7..j9), across 27
role 1–3 frames.

- The handoff's 4-suffix rule finds 10–22 nonzero "invariant" bins per frame (the handoff
  says 11–21). In total, 66 of its 396 nonzero invariant bins are **not** provably
  independent of the unknown bytes.
- On 29 bins, all four suffixes agree but the true pulse is different.
- 27 bins that are provably determined (raw) are missed, because the final value moves by
  ±1 through LSB-TCQ.
- The exact alternative is `determined_bins(rec, 8+24*j)` on `pulses_raw`. It always equalled
  the truth in this test (`det_raw_equal_true_all = true`).

## Python API (pulse.py)

```python
from pulse import (PulseProbe, ProbePool, REC_DTYPE, pulse_matrix, band_energies, band_horizon,
                   bin_horizon, determined_bins, ctx_from_stream, ctx_after, smooth3, cosine,
                   mdct_cos, zscore, plaintext, suffix_fill, invariant_bins, Invariant, PROBE_SUFFIXES)
```

- `PulseProbe(rate=48000, binary=None, first_good_bits=264, quiet=True)` starts one probe
  process. Use it as a context manager.
  - `.stream(frames, good=None, pcm=True) -> (rec (n,), pcm (n, L) int16 | None)` decodes
    and commits on the STREAM state. `frames` is `(n, 33)` uint8 and `good` is `(n,)` bool
    (False = erased).
  - `.reset_stream()` gives a fresh STREAM state.
  - `.init(rate)` recreates both states.
  - `.light(frames, good=None, ctx=None, chain=False, noskip=False, stop_at_pulses=False) -> rec`
    has shape `frames.shape[:-1]` and takes any leading shape, e.g. `(K, N, 33)`. Each frame
    is decoded from reset.
    - `ctx` is `(5,)` or `(..., 5)` int16 `(prev_hqswb_clas, peak0..3)`.
    - `chain=True` treats the frames as one contiguous stream; `ctx` is then the initial
      `(5,)` context.
    - `stop_at_pulses=True` is about 15 % faster: there is no fine-gain/BWE stage, so the
      `prev_*_out`, `bit_hq_end` and `ber_hq` values of later stages are invalid (record
      flag 32), and it cannot be used with `chain`.
- `ProbePool(procs=2, **PulseProbe kwargs)`: `.light(frames, good, ctx, noskip,
  stop_at_pulses, chunk=4096)` splits independent frames over the processes. Its results equal
  a single process. It does not support chain.
- **Record (`REC_DTYPE`, 3360 bytes; full comments in `struct probe_rec` in
  src/hq_pulse_probe.c):**
  - `kind`: 0 = erased or not decoded; **1 = pulses valid**; 2 = `hq_lr_dec` exited early
    (BER) before TCQ; 3 = another core.
  - `stage`: 0–9.
  - Flags and core: `bfi_in`, `bfi_out`, `ber_detect` (STREAM: full frame; LIGHT: at
    `hq_lr_dec` exit), `ber_hq`, `codec_mode`, `core`, `coder_type`, `bwidth`,
    `hq_core_type`, `nbits`, `next_bit_pos`, `clip_count`, `last_core_out`.
  - `flags` bits: 1 LIGHT, 2 ctx, 4 skipped by the pre-check, 8 int16 clip, 16 pre-check
    mismatch, 32 stopped at the pulses.
  - Frame parameters: `hqswb_clas`, `is_transient`, `bands`, `num_bits`, `inner_frame`,
    `flag_spt`, `spt_shortened`.
  - Bit positions: `bit_hq_start`, `bit_env_start`, `bit_env_end`, `bit_tcq_start`,
    `tcq_bits`, `bit_tcq_block_end`, `ar_loaded_raw`, `ar_loaded`, `bit_ar_end`,
    `bit_hq_end`.
  - Context: `prev_clas_in`, `prev_peak_in[4]`, `prev_clas_out`, `prev_peak_out[4]`.
  - Counts: `nz`, `nz_raw`, `ebits`.
  - Per band: `Rk_fx[32]` (Q16 bits), `band_energy[32]` (log2), `band_start`, `band_end`
    and `band_width[32]` (the layout used by TCQ), `npulses[32]`, `k_sort[32]` (decode
    order), `band_ar_loaded[32]`, `p2a_flags[32]`.
  - Spectra: **`pulses[640]`** (int16; `inp_vector` before denormalisation) and
    **`pulses_raw[640]`** (before the LSB-TCQ restore).
- Record helpers:
  - `pulse_matrix(rec, raw=False) -> (P (..., 640) int16, valid (...) bool)`. P is zero where
    `kind != 1`.
  - `band_energies(rec) -> (..., 32)` float32. It is NaN beyond `bands` or where the frame
    was not decoded.
  - `band_horizon(rec) -> (..., 32)` int. For each band it gives the exclusive frame-bit
    index h such that the band's **raw** pulses depend only on bits `< h`. Bands with no
    allocation get `bit_tcq_start`; the value is -1 when the frame did not reach the band loop.
  - `bin_horizon(rec) -> (..., 640)` spreads the band horizon over each band's bins.
    `determined_bins(rec, bit) -> bool (..., 640)` marks the bins whose horizon is ≤ `bit`.
- Context helpers:
  - `ctx_from_stream(rec, initial)` gives an `(n, 5)` per-frame context that reproduces the
    stream from STREAM or chained LIGHT records.
  - `ctx_after(rec)` gives the `(5,)` context after the last record. Use it to continue a
    decoded history statelessly: `pp.light(cands, ctx=ctx_after(hist_rec), chain=True)`.
    This was verified equal to STREAM on 3 split points of `hqspt` and differs without it.
- Spectral helpers:
  - `smooth3(x, axis=-1)` applies the kernel [0.25, 0.5, 0.25] with edges `0.75*x0 + 0.25*x1`.
  - `cosine(a, b, axis=-1)` returns 0 when either vector is zero.
  - `mdct_cos(pa, pb) = cosine(smooth3(|pa|), smooth3(|pb|))`.
  - `zscore(v, baseline)` uses ddof = 1.
- Masking helpers:
  - `plaintext(frames, mask, unknown=(), fill=None)`: `mask` is `(11,)` or `(N, 11)` and
    `ks[11r+j]` is XORed into payload byte `3j`. Positions in `unknown` keep the received
    byte, or are **set** to `fill[t]`.
  - `suffix_fill(pattern, count)` cycles a 4-byte pattern.
- `invariant_bins(probe, frames, mask, unknown, ctx=None, suffixes=PROBE_SUFFIXES, raw=False) -> Invariant(inv, Q0, Q, valid, rec)`
  implements the handoff's probe:
  - The unknown payload bytes are **set** to `00000000`, `ffffffff`, `55aa55aa` and
    `aa55aa55`, assigned in the order of `unknown` and cycling for more than 4 unknowns.
  - It returns `inv = (Q0==Q1)&(Q0==Q2)&(Q0==Q3)`, which is False on rows where any probe
    decode is not `kind 1`. It also returns `Q0`, `Q (4, N, 640)`, `valid (4, N)` and `rec`.
  - For exactness, prefer `determined_bins` (see above).

Minimal use:

```python
import sys; sys.path.insert(0, 'work/handoff-check/probe')
from pulse import PulseProbe, pulse_matrix, mdct_cos
with PulseProbe() as pp:
    rec = pp.light(cands.reshape(-1, 33)).reshape(K, N)   # cands: (K, N, 33) plaintext guesses
    P, ok = pulse_matrix(rec)                             # (K, N, 640), (K, N)
    score = mdct_cos(P_ref[None], P).mean(1)               # vs reference role pulses (N, 640)
```

## Throughput (`bench.py` → `results/bench.json`)

The machine has 4 cores and was otherwise idle (load about 0.1). The workload was 40,000
LR-MDCT candidate frames: roles 1–3 of 43752489 with random j4..j10.

| mode | 1 process | 2 processes (ProbePool) |
|---|---|---|
| LIGHT (full `hq_lr_dec`) | 8,884 frames/s | 17,626 frames/s |
| LIGHT `stop_at_pulses` | 10,307 frames/s | 20,405 frames/s |
| STREAM (48 kHz, with PCM, real group mix) | 8,767 frames/s | – |
| `invariant_bins` (9 frames × 4 suffixes) | 227 frame-sets/s | – |

So 10^5 candidate sets of 9 frames (9×10^5 frames) take about 45–50 s with 2 processes. Most
of the time is the reference fixed-point TCQ: `GetScale_fx`/`GetBitsFromPulses_fx` is 28 % of
instructions and `tcq_core_LR_dec` 54 % (callgrind). The struct `memcpy` costs about 3 % of
wall time, measured with and without the pre-check. A pool gives the same records as a single
process.

## Caveats

- **Scope of the light state.** LIGHT reproduces STREAM for everything up to the end of
  `hq_lr_dec()`. It does not run the rest of the frame: the ACELP switching-frame bits of
  core-switching frames (`core_switching_post_dec`) and synthesis are skipped. So LIGHT
  `ber_detect` covers only `hq_lr_dec`.
- **Full-frame flags.** For a final 60-frame validity check (`bfi_out`, `BER_detect`, clip),
  use STREAM or `evs_candidate_decoder`.
- **Non-LR frames in LIGHT** are only classified (kind 3), not decoded.
- **What "pulses" means.** `pulses` is `inp_vector` after `RestoreTCQdec`, i.e. the handoff's
  vector. Its LSB part depends on the end of the TCQ arithmetic stream. Use `pulses_raw` with
  `band_horizon` for prefix-exact reasoning.
- **What was not tested.** History was tested on:
  - one broadcast group with all roles, under the claimed key (not independently
    verified),
  - 221 groups with role 0 only,
  - 4 synthetic streams made with the stock encoder.

  Rates other than 13.2 kbps SWB, the WB/NB LR-MDCT paths (the `flag_wbnb` /
  `last_bitalloc` branches) and `HQ_HARMONIC` SPT interplay were not exercised beyond what
  these streams contain: 12 harmonic and 11 transient role-0 frames, and one WB 18-band
  synthetic frame.
- **STREAM has no checkpoints.** Use `ctx_after` + LIGHT `chain` to continue a history
  statelessly, or `evs_candidate_decoder` for PCM.
- **The handoff's Stage-4 search was not reproduced.** This probe only exposes the pulses.
  The tree search, the encoder replays and the TS 26.442 fixed-point cross-check were not
  rebuilt or reproduced here.

## Commands and inputs

```
python3 work/handoff-check/probe/build.py --jobs 2
python3 work/handoff-check/probe/validate_target.py      # results/target_validation.json, target_frames.tsv
python3 work/handoff-check/probe/make_synth.py           # synth/*.npz, synth/receipt.json
python3 work/handoff-check/probe/history_test.py         # results/history_test.json (+ .log)
python3 work/handoff-check/probe/target_analysis.py      # results/target_analysis.json (+ .log)
python3 work/handoff-check/probe/bench.py                # results/bench.json
```

| input | SHA-256 |
|---|---|
| contrib/kcbsdrm/reference/sf_2026-11-26_0500KST_3205_hl5ntr.bin | 4eaa8c8e2119dd817cad676273f5b5c2eb1a66067c4447b550c85f6a248ca6a0 |
| contrib/kcbsdrm/keys/keys_2026-11-26_0500KST_3205_hl5ntr.npz | f1d9407e5865696ccd1cc31b6259d6021ab42026e2bf32ed5ebc416018e59da8 |
| work/handoff-check/load.py (claimed key, TARGET) | e099ddca2d25f61d45be87676b603013429453e2510d5e66d902b8dfe2ae3268 |
| work/handoff-check/HANDOFF_received.md | 7a0a76fc4bd03f240d413be0c10137ec67a0fb2ef8a33d85db6cb9882b15b32a |
| work/handoff-check/pcm_claimed_all4.npy | 033820f6e0fdf356f71c3d8693aec3797669c199dd050afee4629575bafb5ec1 |
| work/ref/evs/src/c-code/lib_dec/hq_lr_dec.c (reference) | 1bd289bf0d8cc9143207c4de04fb2561ce848a3c9661306b18371dc4d8f1bd35 |
| work/ref/evs/src/c-code/lib_dec/tcq_core_dec.c (reference) | 62554e8dd050e212ad84a799d9bfc169004d368cee6f023e50f8df161b5f3818 |
| work/evs_gcc_independent/EVS_dec | 3e81f98289a5083dbacb93ffb23524519974d5a68083f31d0d823c05ede60872 |
| work/evs_gcc_independent/EVS_cod (synthetic streams) | 7c2b1467b51e44974ca1f04245d3c7ce48d3dba7f08ac802ccf8ca56862a82c0 |
| work/evs_candidate/evs_candidate_decoder | 085cae3062658f97409829ae0384b322e8747f3c2f482b14fd7a28683b2a7a6e |
| synthetic G.192 streams (deterministic) | see synth/receipt.json (tonal 0b728e10…, bright 2b03eaa6…, mixed fc5d8c5c…, hqspt 7a3c26c2…) |

Outputs: `hq_pulse_probe` 48156c74…, `hq_probe.diff` 023ef0e7…, `src/hq_lr_dec.c` c150186f…,
`src/tcq_core_dec.c` bc48fa01…, `src/hq_pulse_probe.c` 482aa99f…. Full source hashes are in
`build.json`.

Sealed data was not used: no benchmark task, no syn-test source, no transfer split and no
benchmark truth. The synthetic streams are generated numerically by `make_synth.py`.
