# How finely does the music spectrum need to change?

The current one-IQ music waveform scores 8.928 dB on the fixed November 27 historical passage. Even allowing each 20 ms word its **own reference-chosen broadband gain** cannot lower this below 8.62 dB. Allowing 64 independent gains per word on contiguous, nearly equal-width frequency bands still leaves at least **4.70 dB**, above the roadmap target of 3.516 dB. The same 64-band test missed the independent stock target on both November 19 performances and both November 27 CD passages. These bounds apply to adjusting magnitudes on the existing measurement grid. A synthesizer can also change spectral shape within each band. [Mathematical enclosure and scores](limits.json) · [Independent numerical checks](limit-check.json)

| Reference | Current signed music, dB | Best possible single gain, lower–upper dB | Best possible 64 band gains, lower–upper dB | 25% erasure target, dB |
| --- | ---: | ---: | ---: | ---: |
| Nov 27 historical, 12 s | 8.93 | 8.62–8.73 | 4.69–4.80 | 3.516 |
| Nov 27 first CD passage, stock | 10.55 | 8.14–8.24 | 4.49–4.59 | 3.713 |
| Nov 27 second CD passage, stock | 16.61 | 10.70–10.80 | 4.62–4.73 | 4.410 |
| Nov 19 duet, stock | 10.32 | 7.93–8.03 | 4.62–4.72 | 3.757 |
| Nov 19 solo, stock, received words | 12.22 | 8.63–8.73 | 4.72–4.82 | 3.944 |

For the enclosure, each band shares a single positive multiplier on its current linear FFT magnitudes. Every multiplier between zero and infinity falls in an interval bounded by neighboring points of a 0.25 dB grid or one of two outer intervals. The monotonicity of each log magnitude gives a lower bound on its squared error throughout each interval. Minimizing the summed lower bound independently for every band in every word bounds the best possible spectral distance. Trying actual grid endpoints gives an upper bound. The independent implementation optimized gains for 20 broadcast words and checked that each optimum lay in the enclosure. It also recovered the planted gain on signed synthetic audio and the analytic error for a silent estimate. No inference stage receives these reference levels. [Bound implementation](limits.py) · [Separate optimizer and controls](check_limits.py) · [Reference identities, clocks and erasure calibration](../README.md)

## Receiver-only broadband gain

A broadband correction trained on 112 other artists improved 14 of 16 held artists by a median 0.033 dB. It increased historical broadcast error from 8.928 to 8.937 dB and second-passage CD error from 15.657 to 16.050 dB. On the 110-second solo, received-word error against stock moved from 12.2176 to 12.2160 dB. The trial missed its broadcast and artist criteria. The current listening command retains its published music profile. [Frozen forecasts, gaps and signed hashes](forecasts.json) · [Paired results and controls](results.json)

The correction used only the receiver's signed music, sample clock and receive ranges. A per-frame spectral-level estimator learned conditional changes from the signed and stock training waveforms. Eight development artists selected strength 0.25. Inference preserved native timings and silence. Both IQs of the same November 27 passage produced identical signed arrays. [Prospective procedure](protocol.md) · [Training and selection](fit.json)

With the parent study's prepared data, run from this directory. The spectral bounds are an additional diagnostic using the already frozen receiver waveform.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B level.py train
python -B level.py freeze
python -B level.py score
python -B limits.py
python -B check_limits.py
```
