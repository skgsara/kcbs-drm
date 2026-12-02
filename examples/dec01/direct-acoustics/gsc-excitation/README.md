# Adaptive pitch and signed excitation in noisy AUDIO frames

The original 6140 kHz IQ supplies pitch-period bounds, three joint gains, and three individual signed innovation pulses in each of 478 default-reception frames. Diversity reception increases that count to 511. No frame in the 3205 kHz capture signals this noisy SWB AUDIO branch. The receiver preserves the original ticks, slots and mode bytes in `direct-gsc-excitation.npz`, linked by `direct_gsc_excitation` in the JSON report. [Native reception census and source hashes](result.json) · [Archive writer](../../../../scripts/received_gsc_excitation.py)

The stock GSC decoder enters `dec_pit_exc()` when a 13.2 kb/s SWB AUDIO/TBE word signals noisy speech and an active pitch band. The direct checks are the observed mode octet `68–6B` hex, noisy-speech bit 40 set, and a pitch band of 1–10 at bits 41–44 inclusive. This path uses GENERIC pitch at 7.2 kb/s, a two-track innovation in the first three subframes, and a four-track innovation in the last. All word offsets below count from the high bit of the first octet and exclude the end. These quantities complement the separately received GSC band energies. [Field reader](../../../../scripts/evs_gsc_excitation.py) · [GSC band-energy study](../gsc-bands/)

| Subframe | Pitch index bits | Joint gain index bits exported | Complete signed innovation exported |
| --- | --- | --- | --- |
| 0 | [49,57), absolute | [69,76), 7 bits | |
| 1 | [76,81), differential to sf0 | [93,99), 6 bits | |
| 2 | [99,107), absolute | [119,125), 6 bits | Odd track at [113,119) |
| 3 | [125,130), differential to sf2 | | Track 2 at [136,141), track 3 at [141,146) |

The `lag_bounds` array holds inclusive lower and upper adaptive pitch periods, in 12.8 kHz core samples, for each 5 ms subframe. The decoder uses a restrained 8-bit absolute pitch quantizer in subframes 0 and 2. A 5-bit relative index then refers to a window fixed by the preceding absolute lag. The intervals propagate both sources of uncertainty and require directly received high-order index bits. An unavailable predecessor also makes the dependent interval unavailable.

| 6140 kHz diversity | Subframe 0 | Subframe 1 | Subframe 2 | Subframe 3 |
| --- | ---: | ---: | ---: | ---: |
| Median interval width, core samples | 0.5 | 1.5 | 3.5 | 5.5 |
| Median interval width, semitones | 0.151 | 0.383 | 1.014 | 1.427 |
| Bounds at most one semitone wide, of 511 | 511 | 511 | 216 | 71 |

The `gain_indices`, `pitch_gains` and `innovation_factors` arrays give the complete index and both dimensionless stock table values for subframes 0–2. Absolute fixed-codebook gain also depends on predicted energy and the shaped code vector. The `pulse_positions` and `pulse_signs` columns give, in order, the sf2 odd-track pulse followed by the sf3 track-2 and track-3 pulses. A position is a sample from 0 through 63 within its own subframe. Each sign gives the pre-shaping amplitude of +1 or −1. Missing floats use NaN, missing indices and positions use −1, and a missing sign uses zero. Reconstructing programme PCM requires the remaining excitation and synthesis state.

## Open stock control

Only the Korean LibriVox source contained this branch among four A1 speech clips. It yielded 559 frames. A separately authored version of the same 45 s Korean passage at six noise settings supplied 399 more. These two conditions share speech material. Direct intervals contained all 3,832 independently traced stock lags, and the same reader supplied the exact lag on every intact input. All 2,874 projected joint gain pairs and all 2,874 signed pulse positions and signs matched stock. The instrumented decoder produced byte-identical clean PCM in every condition. These checks establish parameter accuracy. Speech intelligibility requires a separate waveform or listening test. [Stock traces and per-input SHA-256](result.json) · [Validation script](verify.py) · [Authored noise provenance](../gsc-bands/)

From the repository root with the stock TS 26.443 source, four A1 controls, authored noisy Korean input and native projections available, run

```sh
python -B scripts/test_evs_gsc_excitation.py
python -B examples/dec01/direct-acoustics/gsc-excitation/verify.py /tmp/gsc-excitation.json
cmp /tmp/gsc-excitation.json examples/dec01/direct-acoustics/gsc-excitation/result.json
```
