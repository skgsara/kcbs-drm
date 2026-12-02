# Mixed excitation on the receiver's voiced speech

Mixing aperiodic excitation into the existing 4 kHz harmonic speech lowered eSTOI on both primary broadcast passages, from **0.3033 to 0.2985** and **0.2578 to 0.2490**. Using the gain information at the correct native words beat the time-rotated and constant mixtures on all six passages. The existing harmonic receiver scored highest on all six. [Mixed waveform, 57–76 s](nov28-57-76-mixed.flac) · [Current harmonic waveform, same 19 s](../nov28-57-76-harmonic-speech.flac) · [Complete measurements](results.json)

| Measurement | Current harmonic | Received mixture | Rotated mixture | Constant mixture |
|---|---:|---:|---:|---:|
| Broadcast eSTOI, 57–76 s | .3033 | .2985 | .2974 | .2965 |
| Broadcast eSTOI, 95–114 s | .2578 | .2490 | .2472 | .2455 |
| Measured pitch hits, 57–76 s | 41/133 | 23/133 | 16/133 | 13/133 |
| Measured pitch hits, 95–114 s | 67/154 | 29/154 | 17/154 | 12/154 |

The signed waveform gained aperiodic energy by mixing two waveforms produced from the same IQ. One supplies the current harmonics. The other supplies the contextual excitation, with periodic components attenuated at the observed pitch. Each 10 ms step conserves spectral power within three bands before overlap-add and word-edge tapering. A source-balanced ridge model predicts the noise fraction from the time-local public EVS adaptive and innovation gain constraints, innovation energy, FEC class and pitch. On the 3,150 eligible November 28 words, the selected treatment assigned mean noise fractions of 2.6%, 13.0% and 19.6% in the 80–650, 650–1,600 and 1,600–4,000 Hz bands respectively. All three signed arms preserved the native silent words and stayed within the 31,456-sample magnitude limit. [Design](protocol.md) · [Native schedules and waveform hashes](forecasts.json)

Eight different Seoul speakers supplied 5,337 eligible development words. Stock training targets measure how much band energy fails to repeat at the receiver's period. In speaker-excluded folds, predictions reduced mean absolute error from .134 to .093 in the low band, .330 to .309 in the middle band and .183 to .180 in the high band. Even the smallest tested mix, one quarter of those predicted fractions, reduced whole-file eSTOI on all eight speakers with a paired median of −.00271. The registered exploratory evaluation used this quarter-strength model. [Development scores and weights](training.json)

On 2,377 eligible KSS words and 3,336 FLEURS words, aperiodicity in the signed high-band waveform moved closer to stock, with mean absolute errors of .448 and .449 compared with .599 and .584. Whole-reading eSTOI declined by paired medians of .00730 and .00196. One of 32 KSS readings and two of 24 FLEURS readings improved. None reached .60 eSTOI. Across the other four broadcast passages, the duration-weighted change was −.00381 over 41 seconds. These results favor the current harmonic configuration for listening. [Per-reading and per-passage scores](results.json)

## Reproduction

Use the eight source-hashed Seoul assets from the speech-envelope study, the existing 4 kHz receiver forecasts, the KSS/FLEURS native projections and the fixed 6100 kHz AM scorer. Training, native waveform generation and held scoring run in separate commands. The held references enter only in the final command. [Aligned studio preparation](../envelope-diagnostic/estimator/prepare.py) · [Signed waveform implementation](mix.py)

```sh
d=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/mixed-excitation
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$d/train.py"
python -B "$d/freeze.py"
python -B "$d/score.py"
python -B "$d/excerpt.py"
```

The last command verifies all 608,000 signed samples of the published excerpt against the sealed radio forecast. If the excerpt is absent, the command creates a lossless copy at the same gain. [Signed sample digest and native offset](excerpt.json)
