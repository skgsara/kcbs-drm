# Learning spectral corrections from waveform eSTOI

A bounded linear adapter changes the lowest 19 predicted log-mel magnitudes of the frozen duration-trained speech model. Its training loss follows the existing normalized pulse carrier through inverse FFT, overlap-add, the fixed gain and continuous saturation to waveform eSTOI. A matched adapter learns from squared log-magnitude error. Both receive the same observed mode and baseline bands.

Each of twelve training speakers contributes 48 seconds of a known-source Seoul stock encode. The same 360 source-local blocks, model initialization, optimizer and update schedule apply to both arms. The scoring sidecar measures delivered signed PCM16 on four held-out A1 recordings and four independent Seoul IQ fixtures. [Registered protocol](protocol.md)

## Held-out results

The waveform objective improved whole-source PCM16 eSTOI against the frozen baseline, matched MSE and exact-mode shuffled correction on all eight recordings. The four-A1 median rose from 0.3530 to 0.3690. The Korean book rose from 0.3026 to 0.3226, a gain of 0.0200 against the baseline and 0.0381 against matched MSE. Across the four independent Seoul IQ fixtures, median eSTOI rose from 0.2369 to 0.2557. The median of paired gains was 0.0185 against the baseline and 0.0317 against matched MSE. Resampling the four speakers gave a 95% interval of 0.0127 to 0.0251 for the median paired gain against baseline. [Full scores and uncertainty](results.json) · [Frozen training receipts](training.json)

| Known source | Baseline | Matched MSE | Waveform objective | Shuffled correction | Raw RMS error, dB |
| --- | ---: | ---: | ---: | ---: | ---: |
| librivox-ko-hyun-01 | 0.3026 | 0.2845 | 0.3226 | 0.3038 | +0.47 |
| librivox-en-spc160-duringmusic | 0.3551 | 0.3444 | 0.3704 | 0.3590 | +2.76 |
| librivox-en-spc160-withaflower | 0.3509 | 0.3546 | 0.3677 | 0.3486 | +4.29 |
| librivox-en-spc160-anticipation | 0.3680 | 0.3455 | 0.3845 | 0.3656 | +2.42 |
| s02 | 0.1984 | 0.1883 | 0.2152 | 0.1984 | +2.28 |
| s11 | 0.1909 | 0.1839 | 0.2160 | 0.1921 | -0.93 |
| s27 | 0.2753 | 0.2610 | 0.2954 | 0.2725 | +2.67 |
| s36 | 0.3056 | 0.2870 | 0.3184 | 0.2963 | +6.87 |

Every source retained its exact duration and fewer than 1% of samples exceeded full scale. On s36 the waveform was 6.87 dB louder than stock before saturation and 6.77 dB louder in PCM16, outside the registered ±6 dB limit. Seven of eight sources met the level guard. The overall acceptance criterion therefore failed. The four-A1 median and Korean scores remain below 0.60. These figures measure open known-source speech and supply no broadcast intelligibility measurement.

## Numerical checks

The extended STOI implementation matches pystoi 0.4.1 within 1.2 × 10⁻¹⁶ across the synthetic reference checks. In the coupled test, 3,455 output samples exceeded the continuous saturation threshold. The existing renderer and guarded differentiable renderer agreed within 2.73 × 10⁻¹¹ signed sample units, the independently calculated eSTOI agreed to double precision, and the largest relative derivative error across eight low-band directions was 3.65 × 10⁻⁸. [Metric check](metric-check.json) · [Coupled check](gradient.json)

A separate reconstruction of the complete four-minute s01 donor recovered the same seven cached arrays. All 1,536,000 PCM16 samples in the 30 guarded windows matched the source-timeline renderer exactly. The largest float discrepancy was 8.65 × 10⁻¹² signed sample units. [Array and PCM checks](donor-check.json) · [Source and window hashes](donor-reference.json)

## Reproduction

Use the receiver research environment with NumPy, SciPy, pystoi and the source-pinned artifacts from the earlier speech studies. Run from the repository root. Both evaluation and fit receipts must use new output paths when repeating a completed experiment.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
study=examples/dec01/direct-acoustics/waveform-speech-objective
work=work/dec02-spectrum/waveform-speech-objective
python -B "$study/estoi.py"
python -B "$study/carrier.py" "$work/repeated-gradient.json"
for fold in 0 1 2 3; do
    python -B "$study/data.py" "$fold" --work "$work"
    python -B "$study/train.py" "$fold" --work "$work"
done
python -B "$study/score.py" "$work" "$work/repeated-score.json"
```

The independent donor check runs from its own work directory. It rematerializes the stock decode and full canonical waveform from the named earlier inputs, then compares the seven training arrays and all 30 block waveforms.

```sh
mkdir -p "$work/donor-audit"
cp "$study/verify-donor.py" "$work/donor-audit/verify.py"
python -B "$work/donor-audit/verify.py" reference
python -B "$work/donor-audit/verify.py" cache
```
