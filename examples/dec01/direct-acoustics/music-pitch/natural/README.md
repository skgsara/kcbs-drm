# Direct pitch classes trained on natural music

The model tracked pitch-class changes on four of eight untrained recordings. Its pitch probabilities passed the timing and transposition tests on a Fauré choir, a Chopin nocturne, saxophone and mandolin. A synthesized audio track passed on the nocturne alone. On that 10.8-second piano excerpt, the synthesized track’s pitch-change correlation was .202 and its dominant pitch class agreed with stock audio 28.8% of the time. The packaged coarse waveform scored .008 and 6.6%. [Listen to the nocturne pitch-class estimate](nocturne-natural-pitch-classes.wav) · [Frozen protocol](protocol.md) · [Complete results, controls and eight audio hashes](results.json)

| Untrained recording | Pitch-change correlation, class probabilities | Pitch-change correlation, synthesized audio | Pitch-change correlation, packaged waveform | Synthesized audio, dominant agreement | Criteria passed |
|---|---:|---:|---:|---:|---|
| Mozart quartet | .139 | .119 | −.019 | 16.5% | — |
| Djembe | .141 | .111 | −.053 | 23.1% | — |
| Fauré choir | .193 | .112 | .023 | 22.0% | Classes |
| Chopin nocturne | .248 | .202 | .008 | 28.8% | Classes and audio |
| Bach harpsichord | .144 | .095 | .018 | 19.0% | — |
| Saxophone | .196 | .1496 | .026 | 19.4% | Classes |
| Marimba | .077 | .040 | .014 | 28.9% | — |
| Mandolin | .152 | .097 | −.011 | 25.5% | Classes |

The natural model improved the median paired pitch-change correlation by .0434 over its synthetic-only predecessor at the probability level. Its audio exceeded the packaged waveform’s change correlation on all eight sources, with a median gain of .1164. The registered threshold for each recording was at least .15 change correlation, higher than its time-shift 95th percentile and all eleven incorrect transpositions. Dominant-class agreement also had to exceed 1/12 and its own shift threshold. On the nocturne audio, the time-shift correlation threshold was .0486 and the strongest wrong transposition reached .1011. Agreement after shifting had a 95th percentile of 21.8%. The saxophone audio’s correlation of .149602 fell below the absolute threshold. [Paired source measurements](results.json)

The calculation uses all seven natural donor recordings. Each donor supplied harmonic-peak chroma targets derived from its normal-delay stock waveform. Training used 7,090 active word centers, equal total weight per donor and a single class-relative regressor across all twelve rotations. Inputs to that regressor came from the synthetic model and from observed TCX, generic and voiced predictor-period information. The seven training and eight evaluation recordings had fifteen distinct original-file hashes. Forecasting used each complete native programme continuously, including the mixed programme’s speech intervals. Recording boundaries entered only during evaluation. [Donor and forecast receipts](forecasts.json) · [Synthetic-only study](../README.md)

The audio example plays estimated pitch classes in a fixed middle octave. Its oscillator amplitudes come from the predicted class probabilities. Original register, timbre, loudness and absolute phase are outside the scope of this rendering. The stock reference supplies acoustic harmonic peaks and carries no human note annotation. Both published RF projections yielded byte-identical 600-word pitch predictions and audio. The protocol required four successes in each representation before comparison with historical November 27 audio. The audio criterion had one success, so the broadcast reference stayed unopened.

Both complete fits produced identical forecast archives, all eight signed listening files and the scoring receipt. Reproduce from the repository root after preparing the parent synthetic corpus and the named archived music programmes.

```sh
study=examples/dec01/direct-acoustics/music-pitch/natural
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/fit.py"
python -B "$study/measure.py" --out work/dec02-spectrum/music-pitch/natural/scores.json
cmp "$study/results.json" work/dec02-spectrum/music-pitch/natural/scores.json
```
