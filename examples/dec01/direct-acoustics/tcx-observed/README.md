# Direct TCX20 gain, noise filling and long-term prediction

The 3205 kHz diversity reception determines whether the TCX long-term predictor was enabled in **1,721 of 2,709 observed TCX20 slots**. Of those, 1,072 enabled prediction and 649 disabled it. The direct octets also give two possible initial global gain indices in 2,704 slots. Every gain pair on both recordings spans more than 10 dB in the gain-code multiplier. The two endpoints alone therefore permit a wide range of rendered levels. One slot on 3205 kHz supplies the complete noise-fill index, 7, giving a noise-filling factor of 0.65625.

| Supplied IQ | Observed modes | TCX20 slots | Gain/noise pairs | ≥1 exact gain bit | ≥1 exact noise bit | Exact noise index | Exact LTP on | Exact LTP off |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 3205 kHz primary | 7,556 | 2,530 | 2,518 | 2,459 | 1,730 | 1 | 1,049 | 595 |
| 3205 kHz diversity | 7,902 | 2,709 | 2,704 | 2,643 | 1,897 | 1 | 1,072 | 649 |
| 6140 kHz primary | 8,453 | 4 | 4 | 4 | 3 | 0 | 0 | 1 |
| 6140 kHz diversity | 9,332 | 4 | 4 | 4 | 3 | 0 | 0 | 1 |

Each denominator covers slots whose mode octet was received on the indicated assembly. The primary and diversity observations overlap. Neither recording supplied a complete gain index. Each power-of-ten gain factor is only one element of the stock transform synthesis. Output level also depends on spectral normalization, residual refinement, the decoded coefficients, LPC and decoder history.

## Which bits are direct

For a 264-bit, 13.2 kb/s SWB TCX20 word with mode FC, FD, FE or FF, the transmitted previous-core bit ends at position 9 counting from zero. A one- or two-bit overlap code precedes the 31-bit LSF block. The 13.2 kb/s profile disables guided PLC signalling, the separate low-rate TCX LSF quantizer and the high-rate tonality flag. Both possible starts of each field below lie in directly carried word octets 5 and 6.

| Field | Short overlap signalling, inclusive bits | Long overlap signalling, inclusive bits | Stock interpretation |
|---|---:|---:|---|
| Initial gain index | 41–47 | 42–48 | The index contributes a factor of 10^(index / 28) before multiplication by sqrt(NORM_MDCT_FACTOR / L_spec) and subsequent refinements. |
| Noise-fill index | 48–50 | 49–51 | Initial noise-filling factor equals index × 0.75 / 8. Later synthesis applies this to eligible spectral holes. |
| Long-term predictor enabled | 51 | 52 | The TCX-LTP presence bit selects whether the decoder reads the pitch index and associated gain. |

The [reader](../../../../scripts/evs_direct_tcx.py) consumes the direct-octet array and its receipt mask. Gain requires octets 0, 5 and 6. Noise and LTP require 0 and 6. For either index, `*_low` and `*_high` are the lower and higher of the two directly read values. The same overlap length governs gain, noise and LTP in a frame. The three fields cannot independently choose their layouts. Each one in `*_known_mask` marks an invariant binary digit, with the least significant index bit at mask bit zero. Its value is in `*_known_value`; positions outside the mask carry no information. The reader reports the complete index, noise filling factor or LTP flag only when both window positions give the same value. No window selector is reconstructed.

Stock references from the floating-point TS 26.443 source include `lib_dec/dec_prm.c` for the overlap, 7/3/1-bit fields and presence gate, `lib_dec/lsf_msvq_ma_dec.c` for the 31-bit budget, `lib_dec/core_dec_reconf.c` and `lib_com/cnst.h` for the 9.6 kb/s ceiling of the separate low-rate TCX LSF quantizer, `lib_dec/core_dec_init.c` for the 48 kb/s floor of the tonality flag, `lib_dec/core_dec_switch.c` for the 24.4 kb/s guided PLC condition, and `lib_dec/dec_tcx.c` for the gain and noise multiplier.

## Stock control and replay

A 72-second seeded signal of pitched tones, chords and percussion was encoded at 13.2 kb/s with SWB allowed. The trace logs the actual LPC bit interval, gain index, noise-fill index and LTP flag inside the stock decoder. The comparison reads only octets 0, 5 and 6. All 2,411 TCX20 frames agreed with their observed stock layout, including 2,294 short and 117 long overlap codes. All 1,358 directly determined LTP flags and 251 complete noise indices agreed with stock. The control included modes FD, FE and FF. FC uses the same fixed 31-bit LPC budget and header parsing branch. The authored control did not produce FC. The instrumented decoder's PCM matched the unmodified decoder byte for byte.

Run from the repository root with NumPy, gcc, the floating-point TS 26.443 source in `work/ref/evs/src/c-code` and the matching `EVS_cod` and `EVS_dec` in `work/evs_gcc_independent`. The script reads the primary and diversity `transport/direct-slots.npz` projections under `work/dec01-iq/issue4-{3205,6140}`. Use a fresh work directory.

```sh
study=examples/dec01/direct-acoustics/tcx-observed
PYTHONDONTWRITEBYTECODE=1 /workspace/.venv/bin/python "$study/test_tcx_fields.py"
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 /workspace/.venv/bin/python \
  "$study/verify.py" --work work/dec01-iq/tcx-replay
cmp work/dec01-iq/tcx-replay/result.json "$study/result.json"
```

The [receipt](result.json) records the authored stream, PCM, stock parser, direct projections and implementation hashes. Its SHA-256 is `1d0917db1a10c536bcfcadaafc6df7954f1f93e8486198db1542c386a4cf0ab5`.
