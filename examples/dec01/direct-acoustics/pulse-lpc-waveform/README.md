# Driving a speech synthesis filter with received pulses

A causal all-pole speech synthesizer driven by the received pulse tracks scored **0.218 median whole-recording eSTOI** with donor-estimated LPC filters and **0.558** with clean LPC filters from the held-out target. On the Korean recording the scores were **0.056** and **0.403**. Neither arm reached the 0.60 Korean and overall threshold. [Predeclared protocol](protocol.md) · [Measurements](result.json)

| Open A1 recording | Predicted LPC | Flat filter | Shuffled predicted LPC | Shuffled pulses | Clean LPC oracle | Shuffled clean LPC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.0564 | −0.0189 | 0.0156 | 0.0583 | 0.4027 | 0.0264 |
| During Music | 0.2226 | 0.0621 | 0.1354 | 0.2219 | 0.5946 | 0.1220 |
| With a Flower | 0.2127 | 0.0297 | 0.1019 | 0.2088 | 0.5505 | 0.0856 |
| Anticipation | 0.2460 | 0.0694 | 0.1251 | 0.2380 | 0.5664 | 0.1375 |

Aligning the predicted LPC filters improved every fold, with median paired gains of 0.0990 over shuffled filters and 0.1686 over a flat filter. Aligning the pulses while retaining the predicted filters gave a paired median of 0.0023 and lowered the Korean score by 0.0019. Supplying the target's four actual LPC filters per frame added 0.3420 over the donor model with the same excitation. These controls distinguish the contribution of the moving synthesis filter from the contribution of pulse timing under the fitted filters.

## Signal path

The input is the same 22 directly observed octets per 20 ms word on all roles, in locally encoded open recordings. The synthesizer places signed pulses on received fixed-codebook tracks and weights them using the observed track fraction, scaled innovation energy and joint-gain correction factor. A correction factor received earlier in the same frame can supply the synthesis gain for a later subframe. Exact pitch lag, the adaptive excitation filter selector and an observed or held pitch gain enable delayed feedback on 2,244 subframes. Unobserved tracks supply zero. Frames outside the three supported GENERIC or VOICED layouts supply zero excitation and remain in the scored timeline. Coverage was 9,383 of 14,618 frames across the four recordings.

The donor model learns 16 acoustic reflection coefficients for each 5 ms subframe from the three other recordings. Its input features contain the current and preceding direct observations. Step-up recursion produces a stable all-pole denominator. The weighted pulse excitation drives this filter sample by sample at 12.8 kHz, with output history preserved across coefficient changes. Deemphasis and polyphase resampling produce the waveform at 32 kHz. The oracle changes only the LPC coefficients, using the stock target filters before excitation synthesis. Its excitation is still the observed pulse signal with the approximate gains and sparse feedback described above. [Scorer](evaluate.py) · [Synthesis recurrence](all_pole.c) · [Stock filter traces](../speech-endpoint-control/README.md)

The source waveform similarity metric uses the unscaled floating-point reconstruction for the full recording, including the unsupported spans. Each exact-mode control permutes complete four-subframe tuples. The receipt gives input, excitation, filter and waveform hashes, frame coverage, gain holds and output levels for each source.

## Reproduction

The four open development streams and stock PCM are read from `work/dec01-iq/issue4-acelp/run1`. The original endpoint-control study supplies the computation and regeneration commands for `work/dec01-iq/speech-endpoint-control` and its four `filters.bin` traces. The scorer checks the source identities and matching traced PCM, tests the LPC coefficient round trip, and verifies the compiled time-varying filter against an independent scalar recurrence. Use fresh result and WAV filenames.

```sh
PYTHONDONTWRITEBYTECODE=1 python examples/dec01/direct-acoustics/pulse-lpc-waveform/evaluate.py \
    /tmp/direct-pulse-lpc.json --korean-wav /tmp/Hyun-direct-pulses.wav
cmp /tmp/direct-pulse-lpc.json examples/dec01/direct-acoustics/pulse-lpc-waveform/result.json
```

The optional WAV contains the open Korean development reconstruction with donor-predicted filters, in 16-bit PCM at the original amplitude scale. The reported score uses the floating-point waveform before PCM conversion.
