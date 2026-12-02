# Training the receiver against recognition features

The new loss reduced cepstral error on the nine development recordings. On eight Korean interviews it raised character error from **93.96% to 94.65%**, or nine additional edits in 1,308 reference characters. The comparison model continued for the same number of steps with the earlier waveform objective and made five fewer edits than the candidate. The receiver retains the calibrated model. [Recognition counts and controls](lexical.json) · [Frozen protocol](protocol.md)

| Test | Starting model | Matched eSTOI training | Cepstral and eSTOI training | Shuffled increment |
|---|---:|---:|---:|---:|
| Eight interviews, median cepstral loss | 1.8523 | 1.8584 | 1.7651 | 1.8312 |
| Eight interviews, median eSTOI | 0.31155 | 0.31126 | 0.30484 | 0.30502 |
| Full Hyun reading, cepstral loss | 1.4626 | 1.4756 | 1.3898 | 1.4288 |
| Full Hyun reading, eSTOI | 0.32274 | 0.32452 | 0.31903 | 0.32116 |
| Eight interviews, character edits | 1,229 | 1,233 | 1,238 | 1,241 |

Each model used the same receiver carrier, 32 kHz sample clock, gain and trainable spectral coefficients. Sixteen recording-2 donors supplied 192 training excerpts. The extra objective compares the time trajectories of twelve cepstral coefficients and their first differences on the rendered waveform. The feature bank uses parameters from the public Korean recognizer configuration. The earlier eSTOI-only continuation reproduced exactly. On the eight interviews the median within-speaker eSTOI change against it was −0.00436. [Source cohorts and matched training](../waveform-multispeaker/README.md) · [Training receipt](training.json) · [All nine acoustic scores](acoustic.json)

An independent implementation using explicit real Fourier and cosine sums matched the feature coefficients within 5.71 × 10⁻¹¹. All 32 waveform derivative checks passed. A standalone Kaldi feature executable was unavailable for an additional implementation comparison. The final lexical measurement used the actual offline Vosk recognizer. [Independent numerical checks](verification.json) · [Recognition method](lexical-method.md)

## Reproduce

Prepare the waveform-multispeaker core archives and earlier calibrated test assets. Run from the repository root. The second command freezes all 36 WAVs before the acoustic and recognition scorers load evaluation references.

```sh
study=examples/dec01/direct-acoustics/recognizer-features
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/fit.py"
python -B "$study/playback.py" seal
python -B "$study/playback.py" score
```

The separate lexical commands and hash checks are listed in the [recognition method](lexical-method.md).
