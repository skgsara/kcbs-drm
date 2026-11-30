# tcx_probe: instrumented EVS decoder for 13.2 kbps SWB TCX20 frames

`tcx_probe` is the 3GPP EVS float reference decoder (TS 26.443, `work/ref/evs/src/c-code`). It has read-only hook calls in copies of two files, `lib_dec/dec_prm.c` and `lib_dec/ACcontextMapping_dec.c`. It follows the method of `work/handoff-check/probe`: patch copies, keep the diff, check the PCM. For every TCX20 frame (mode byte 0xFC–0xFF) it reports:

- the frame-bit position of every `dec_prm()` field (`marks`) and the decoded field values (`vals`);
- the arithmetic-coded block: start, bit budget, the 9-bit tuple count, where the arithmetic code ends (`ac_end`), the sign bits, the residual-quantisation bits and the escape LSBs, which are read backwards from the block end;
- the coder's final state (`term_low/high/val`), used by the termination test;
- the decoded integer lines `x[0..nt)`, before noise filling and gains. For each line it gives the KCBS masked bytes its magnitude can depend on (`dep`; `depm` leaves out the line's own escape LSBs), `xa2` (2·|x| with the masked LSB bits set to ½), the decode position of its last MSB symbol (`msbh`), its first LSB position and its escape level.

```
probe/
  build.py              python3 build.py --jobs 2  -> tcx_probe, build.json (checks reference + diff == src/*)
  tcx_probe.diff        the ONLY change to reference code (dec_prm.c, ACcontextMapping_dec.c; hook calls only)
  src/                  patched copies, tcx_probe_hooks.h, tcx_probe.c (harness, protocol in its header)
  tools/apply_hooks.py  regenerates the patched copies from the reference (insertions only)
  tcxprobe.py           Python API: TcxProbe, TcxPool, canonical(), determined(), smooth3, cosine
```

Build: gcc 13.3.0 with `-O2 -std=gnu99 -fno-strict-aliasing -fwrapv -ffp-contract=off`, the flags of the HQ probe. Binary SHA-256 `05f429eb…` (full hashes in `build.json`); diff `185aa3bd…`.

## Modes

- **STREAM:** one persistent decoder, committed exactly like `decoder.c main()`, with PCM.
- **LIGHT:** each frame decoded from the pristine post-INIT state, leaving by `longjmp` at the end of `dec_prm()`. There is no synthesis.
- **Compact LIGHT** (`light(frames, compact=nc)`): the header plus `x`, `dep`, `depm` and `xa2` for the first `nc` lines.

Throughput: about 25,000 TCX20 frames/s with `TcxPool(2)`.

## Validation (`../scripts/validate_probe.py` → `../results/validate_probe.json`)

- **PCM.** STREAM PCM is **bit-identical** to stock `work/evs_gcc_independent/EVS_dec -q -no_delay_cmp 48` on 3 × 1,500 frames: nov27-programme, librivox-ko-hyun-01 and wjs-07-wellside.
- **History.** LIGHT equals STREAM in **every** probe field on all 1,877 TCX20 frames of those streams. The TCX20 parse at 13.2 kbps has no decoder history: IGF is read with `isIndepFlag = 1`, and TNS is off.
- **Dependency masks.** For each level j = 4..9, every determined line was checked against 4 random completions of the masked bytes j..j10, on 3,000 genuine frames: 0 violations (`../results/layout_termination.json` → `validation`).

## Dependency rules (exact upper bounds)

- **MSB symbols.** A symbol depends on every frame bit before its decode position, since the 16-bit register window holds those bits.
- **LSBs.** A line depends on the bytes that hold its own escape LSBs.
- **Context taint (ctx-HM frames only).** A mixed-context update whose value can change with masked LSB bits taints that context for its next two uses. Every later symbol depends on those bytes, through the coder state.
- **Overflow taint.** If a tuple's overflow test could flip when masked LSB bits entering `min(a,1)` change, every later line depends on those bytes.
- **Early exits.** Lines not decoded because of a BER exit or overflow inherit the dependency of that decision.

`determined(rec, level, role3)` returns the lines with `dep & unknown == 0`, where unknown means the masked bytes ≥ level. Role 3's j10 is clear.

## Caveats

- `lsb_next` and `n_lsbs` are the decoder's own values. After an overflow, the decoder does not restore its LSB pointer, so `resq_bits` can be negative there (no residual bits are read).
- `canonical()` documents the exact tests and the ctx-HM overflow exemption. The exemption exists because of a stale-context desynchronisation in the reference encoder's overflow branch.
