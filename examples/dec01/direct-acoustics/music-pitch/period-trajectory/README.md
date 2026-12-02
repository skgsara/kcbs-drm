# Recovering the musical repeat rate from KCBS IQ

The 3205 kHz and 6140 kHz IQs independently produced the same 12-second tonal track. Against the separately released 1991 CD performance, its estimated repeat rate was within **one semitone on 320 of 473 measurable frames (67.7%)**, including **206 of 226 (91.2%)** with directly observed TCX pitch information. The measurement tracks the strongest short-time repetition within a polyphonic performance. It can follow a bass instrument or a harmonic. [Listen to the 3205 kHz IQ estimate](3205-repeat-rate.wav) · [Independent performance check](performance/README.md)

| November 27 comparison waveform | Rate predictions within one semitone | Median absolute error | With directly received TCX pitch | Measured from the audible oscillator on those TCX frames |
|---|---:|---:|---:|---:|
| Historical EVS reconstruction | 68.2% of 481 frames | 62 cents | 94.3% of 230 | 93.9% |
| Independent CD performance | 67.7% of 473 frames | 56 cents | 91.2% of 226 | 91.6% |

Each interval has 600 directly received 20 ms words. Only windows above the registered correlation and level floors have a scoreable reference period. On the historical reference the constrained uniform-period tracker reached 21.4% on the 481 reliable frames and the two-second shift reached 13.1%. Across eight independent pieces, the sequence passed the registered absolute-rate criterion on four complete excerpts (quartet, choir, harpsichord and saxophone). Results on drums, piano, marimba and mandolin varied with which frames carried TCX evidence. [All sources and comparison methods](results.json) · [Frozen IQ forecasts](forecast.json)

The estimator learns from seven unrelated music recordings encoded with stock EVS. A decision-tree ensemble predicts absolute acoustic periodicity from the 22 directly transmitted octets, pitch cues and surrounding 20 ms words. Received TCX intervals restrict the range; a temporal model favors continuity between adjacent words. A phase-continuous fundamental and octave oscillator makes that trajectory audible. The track uses fixed amplitude and represents only this one time-varying parameter. The seven-donor whole-spectrum music estimate remains the separate audio measured against the 25% erasure roadmap. [Method registered before forecasting](protocol.md) · [Earlier interval-only comparison](../../tcx-ltp-pitch/on-air/README.md) · [Full-spectrum receiver](../../../../receiver-control/estimated-music/refinement/README.md)

The audible estimate also identified track one, *My Happy Country*, at 127.24 s among all 167,345 complete 12-second positions in the 18-track album. Both the stored rates and the waveform itself found the same position. For the next 12 seconds pitch alone chose the wrong track. Combining broadband dynamics and pitch independently recovered the correct track and clock on a separate 10-second passage. [Album search](album-search/README.md) · [Second-passage replication](album-acoustics/README.md) · [Two individually corroborated bass tones](tones/README.md)

Run the fixed, packaged model on any single IQ with the ordinary receiver's `--music-repeat-rate` option. Use `--refine-music` in the same call to also hear the broadband estimates. The standalone research command can reproduce the exact 12-second listening example. [Ordinary receiver and coverage](../../../../receiver-control/estimated-music/repeat-rate/README.md) · [Standalone receiver and verified crop](receiver/README.md)

## Reproduce

Use the pinned seven music donors and independent RF projections from the [natural pitch study](../natural/README.md). The forecast process writes both independent RF results before the scorer opens the evaluation programme. Run from the repository root in a fresh directory with the project Python.

```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory
out=work/period-replay
mkdir -p "$out"
OPENBLAS_NUM_THREADS=1 python -B "$study/predict.py" "$out/forecast"
OPENBLAS_NUM_THREADS=1 python -B "$study/score_period.py" "$out/forecast" "$out/results.json"
cmp "$out/3205-repeat-rate.wav" "$study/3205-repeat-rate.wav"
```
