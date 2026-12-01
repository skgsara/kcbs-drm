# Clean low-band LPC shape in the noise vocoder

Supplying the aligned reference LPC envelope improved eSTOI on every development recording. The median paired improvement was **0.3292** over the original predicted bands and **0.5475** over the time-shifted envelope. The Korean excerpt improved from **0.0860 to 0.4449**. These gains depend on a clean low-band shape taken from the target recording. Whether received fields can predict enough of this shape remains a separate question.

| Recording | Original predicted bands | Aligned LPC | Time-shifted LPC | Aligned minus original | Aligned minus shifted |
|---|---:|---:|---:|---:|---:|
| Hyun, Korean | 0.0860 | 0.4449 | 0.0283 | +0.3589 | +0.4166 |
| During Music, English | 0.2594 | 0.5926 | 0.0257 | +0.3331 | +0.5668 |
| With a Flower, English | 0.2300 | 0.5554 | 0.0010 | +0.3254 | +0.5544 |
| Anticipation, English | 0.2590 | 0.5795 | 0.0389 | +0.3205 | +0.5407 |
| Median across recordings | 0.2445 | 0.5675 | 0.0270 | +0.3292 | +0.5475 |

All four original predicted band arrays and baseline waveforms matched their prior hashes. The maximum absolute relative error in per-frame low-band power after substitution was 7.78 × 10⁻¹⁶ or less. The aligned envelope met the registered improvement threshold against both controls. The score columns use whole-recording eSTOI. Each difference column reports paired changes.

## Conditions

The experiment asks how much the four-source development vocoder would gain from a time-varying low-band spectral envelope. The earlier [stock-decoder pulse ablation](../pulse-ablation/README.md) supplied the full LPC, pitch, gains and other codec parameters. Here the sole clean input to the synthesizer is a 16th-order LPC magnitude envelope estimated from stock reference PCM. The LPC estimator runs on a continuous 12.8 kHz waveform. It produces one shape per 20 ms for all frame modes.

The common random-phase vocoder renders three versions of the same predicted 32-band array. The original uses its predicted magnitudes throughout. The two diagnostic versions replace the shape from 0 to 6000 Hz with the target LPC shape after smoothing it to the original mel-band resolution. They retain the directly predicted low-band power per analysis frame, every higher-frequency FFT bin and the same synthetic phases. One version uses the LPC shape for that frame. The control moves the same shape sequence forward by half the recording. The reported power constraint applies before inverse transformation and overlap-add.

## Reproduce

Run from the checkout root, with the four public A1 MP3s and their replay receipts in the original [speech baseline layout](../band-resynthesis/README.md), ffmpeg, the pinned EVS binaries in `work/evs_gcc_independent/`, NumPy, SciPy, scikit-learn and pystoi 0.4.1. Use a fresh result filename. The scorer limits itself and its subprocesses to a single CPU on Linux.

```sh
PYTHONDONTWRITEBYTECODE=1 /workspace/.venv/bin/python \
  examples/dec01/direct-acoustics/lpc-envelope/evaluate.py \
  --baseline work/dec01-iq/a1-baseline \
  --out work/dec01-iq/lpc-envelope/replay.json
cmp work/dec01-iq/lpc-envelope/replay.json \
  examples/dec01/direct-acoustics/lpc-envelope/result.json
```

The [registered protocol](protocol.md) specifies analysis windows, delay treatment, filter fit, normalization, control and scoring. The [result](result.json) records source, EVS stream, stock PCM, prediction, LPC shape and synthesis hashes and full precision eSTOI scores.
