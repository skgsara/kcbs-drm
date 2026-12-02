# Adaptive pitch feedback as a speech phase carrier

Adding adaptive excitation feedback raised median eSTOI from **0.26017 to 0.26056** on the four public development speech recordings. All four recordings improved, but the median paired gains of **0.00038** over pulses alone and **0.00043** over the shuffled control fell below the predeclared 0.02 threshold. Korean eSTOI reached **0.08435**. The synthesis did not meet the 0.60 development threshold for a broadcast trial.

| Recording | Pulse only | Adaptive feedback | Shuffled feedback | Feedback / all 5-ms subframes |
|---|---:|---:|---:|---:|
| Hyun, Korean | 0.084201 | 0.084349 | 0.084200 | 624 / 30,000 |
| During Music, English | 0.271219 | 0.271812 | 0.270285 | 820 / 9,136 |
| With a Flower, English | 0.250917 | 0.251414 | 0.250842 | 170 / 9,648 |
| Anticipation, English | 0.269430 | 0.269696 | 0.269407 | 350 / 9,688 |

Only 1,964 of 58,472 subframes (3.36%) supplied an exact lag and filter selector. Every one used a gain held from an earlier subframe, 982 at 10 ms and 982 at 15 ms. The directly received selectors enabled low-pass filtering 1,317 times and bypassed it 647 times. The shuffle changed 1,921 of 1,964 feedback tuples. All four band hashes and original pulse-only scores reproduced. The rendered phase-bin counts were identical across the three conditions for every recording.

## Acoustic signal path

The original pulse-only renderer used signed tracks of the fixed codebook as its low-band phase source. This experiment adds one continuous 12.8 kHz excitation history. Each sample is the original signed pulse plus a gain-scaled delayed sample from the already synthesized history. A received pitch lag selects the delay. Fractional lags use linear interpolation. A directly observed adaptive excitation filter selector chooses the centered [0.18, 0.64, 0.18] filter or bypass for the delayed component.

Feedback requires an exact lag, a filter selector, and a pitch gain observed in the same 20-ms frame. When the current 5-ms subframe lacks a gain, the acoustic synthesizer can hold the latest observed gain in the frame. The ring buffer continues across frame boundaries. Subframes with incomplete prerequisites contribute their usual signed pulse samples, including zeros in unobserved tracks. Both the pulse-only and feedback carriers retain the original GENERIC/VOICED eligibility mask. All three arms use the same predicted magnitude bands, default time grid and random fallback phases.

The shuffled control permutes the complete lag, gain and filter tuple among feedback subframes having the same mode, subframe number and gain source. It preserves the original pulse sequence, parameter distribution and feedback eligibility. All inputs to the carrier are derived from the 22 observable octets of locally encoded development words. The separate stock reference supplies donor spectral labels and full-recording scoring audio.

## Reproduce

Use the four public A1 inputs in the original [baseline layout](../band-resynthesis/README.md), the stock floating-point encoder and decoder in `work/evs_gcc_independent/`, ffmpeg, NumPy, SciPy, scikit-learn and pystoi 0.4.1. Run from the repository root and use a new output filename. The scorer limits itself to a single CPU on Linux.

```sh
study=examples/dec01/direct-acoustics/adaptive-carrier
PYTHONDONTWRITEBYTECODE=1 /workspace/.venv/bin/python "$study/test_carrier.py"
PYTHONDONTWRITEBYTECODE=1 /workspace/.venv/bin/python "$study/score_adaptive.py" \
  --out work/dec01-iq/adaptive-carrier/replay.json
cmp work/dec01-iq/adaptive-carrier/replay.json "$study/result.json"
```

The [registered protocol](protocol.md) records the criteria, controls and timing. Its SHA-256 was frozen before scoring. The [result](result.json) records the source, stream, reference PCM, predicted band, generated carrier and rendered waveform hashes for each condition.
