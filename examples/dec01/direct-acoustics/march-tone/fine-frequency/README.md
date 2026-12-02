# Testing the frequency and polarity of the March tone

The March 16 single-IQ receiver measured temporal structure in the proposed tone interval, but **the direct observations did not establish an acoustic frequency or source polarity**. All 2,984 completely observed words from 20–80 s signalled SWB TCX20 mode FE. None supplied a certified signed time-domain innovation sample or a predictor period valid under both possible overlap headers. The earlier published 1,000 Hz measurement came from a separate reconstruction of the same capture. [Earlier frequency comparison](../continuous/README.md) · [Signed sample measurements](result.json) · [Predictor-period measurements](lag-result.json)

| Test on 2 s windows | March tone, 30 windows | March quiet, 60 windows | Independent authored controls |
| --- | ---: | ---: | --- |
| Coherent signed excitation line | 0 calls | 0 calls | One frequency call in 105 tones with floating-point EVS and zero with fixed-point EVS |
| TCX predictor intervals with at least 30 eligible words | 0 windows | 0 windows | 6/105 and 5/105 windows. Their surviving frequency spans were at least 3,082 Hz |
| Direct bits with a temporal peak above all 39 shuffled controls | 28 windows | 2 windows | Correct fundamental frame-rate beat in 8/60 and 12/60 nonsynchronous tones |

The receiver consumed all 10,921,472 IQ pairs. Of 3,000 native words scheduled in the historical tone interval, 2,984 supplied all 22 directly carried octets. All 6,000 words in the quiet interval did so. The analysis uses the received coordinates and masks on this single demodulation. The public historical result fixes the two comparison intervals and provides no samples, training labels or fitted phases.

## What produced the temporal peaks

Across the 28 called signal windows the median temporal peak was 4.5 Hz. Nine had their largest peak at 4 Hz, eight at 4.5 Hz and eleven at other frequencies. A stationary **exact 1,000 Hz** input to the two stock encoders also produced a 4.5 Hz peak in one clean rendition. Across all synchronous inputs, both encoders produced nonzero temporal lines on 31/45 trials, and each produced a line on all six background trials. Thus an encoder can generate structured bits even when the input phase at word boundaries remains fixed. Sampling an oscillator only at the 50 Hz word clock also leaves integer 50 Hz aliases, mirror frequencies and higher-harmonic ambiguities. The 4.5 Hz word-rate result cannot resolve the 1,081–1,088 Hz acoustic alternatives raised by the prior study. [Temporal measurement and controls](beat-result.json) · [Registered beat test](beat-protocol.md)

## Signed and predictive controls

The signed test extracts only certified pre-shaping pulse samples on the 12.8 kHz excitation grid. Its wide Fourier search correctly found a noisy authored 2,000 Hz tone with −14.8° phase error using floating-point EVS. Neither encoder recovered any of the 33 near-target trials from 985 to 1,015 Hz. Reversing source polarity changed visible bits in all 3,500 stable authored word pairs for each encoder. Those differences show sensitivity to input sign, while the registered decoder and its scarce observed samples furnished no source-phase estimate in March. No target audio was rendered. [Signed test protocol](protocol.md) · [Scorer](measure.py)

The separate TCX check retained both legal predictor intervals per word. Even when both layouts enabled prediction, a sinusoid could span several cycles within one lag. All 11 supported synthetic cases across the two encoders included the actual frequency under that assumption, and none constrained it within 2 Hz. The stock floating-point prediction search and syntax are in TS 26.443 `lib_enc/tcx_ltp_enc.c` and `lib_com/tcx_ltp.c`. TS 26.443 `lib_dec/inov_dec.c` reads the algebraic pulse code before applying the synthesis shaping filter. [Registered lag test](lag-protocol.md) · [TCX physical interval reader](../../../../../scripts/evs_direct_tcx_pitch.py)

## Reproduce

Use the project Python environment, the bundled single March IQ, finite-input Dream and the existing floating- and fixed-point reference encoders. These commands create fresh outputs. The signed and lag tests each include independent 32, 44.1 and 48 kHz oscillator renditions, unconstrained phases, levels and the four earlier aliases.

```sh
d=examples/dec01/direct-acoustics/march-tone/fine-frequency
w=work/dec02-spectrum/march-fine-repeat
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B scripts/receive_drm_iq.py recordings/hl5ntr.ddns.net_2026-03-16T19_53_42Z_3205.000_iq.wav "$w/receiver"
python -B "$d/measure.py" "$w/receiver" "$w/result.json"
python -B "$d/lags.py" "$w/receiver" "$w/lag-result.json"
python -B "$d/beat.py" "$w/receiver" "$w/beat-result.json"
python -B "$d/check.py" "$w/receiver/transport/direct-slots.npz"
cmp "$w/result.json" "$d/result.json"
cmp "$w/lag-result.json" "$d/lag-result.json"
cmp "$w/beat-result.json" "$d/beat-result.json"
```
