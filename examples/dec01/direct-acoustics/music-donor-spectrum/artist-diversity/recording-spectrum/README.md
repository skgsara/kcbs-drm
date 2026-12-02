# Can six seconds of received coding choices correct the music spectrum?

A receiver that matched each passage to similarly coded donor passages improved the median spectral error by 0.009 dB on seven previously unseen artists. Four artists improved. On the eight other musical controls, seven deteriorated. All three independently timed radio-to-performance comparisons also deteriorated. The normal listening command retains the 119-source bass waveform. [Protocol](protocol.md) · [All source and radio scores](results.json)

| Broadcast comparison, dB | Deployed receiver | With recording-conditioned correction | Donor targets shuffled |
| --- | ---: | ---: | ---: |
| November 27, historical EVS reference | 9.101 | 9.158 | 9.103 |
| November 27, first CD passage | 10.703 | 10.792 | 10.817 |
| November 27, second CD passage | 15.749 | 15.872 | 16.054 |
| November 19, archived duet | 9.537 | 9.551 | 9.648 |

The library consists of 1,141 six-second windows from 119 independent training recordings. Each window describes its mode history, available physical fields, and earlier smooth spectral predictions. Its correction was the component of the observed stock prediction error within the earlier 26-dimensional frequency basis. Inference used the eight nearest distinct donor recordings from this fixed numerical library. The seven new artists span seven genres. Every eligible Folk artist already appeared in the previous 128, so no new Folk artist qualified. The seven were excluded from all fits and published music comparisons before this experiment. On the older 16-artist cohort 10 improved, with a paired median gain of 0.006 dB. [New artist names, licenses and original splits](registration.json) · [Stock stream provenance](sources.json) · [Model and donor counts](profile.json) · [Sealed signed forecasts](forecasts.json)

The November 19 and 27 tests used their fixed clocks. The corrected waveform matched 251 frames compared with 253 for the deployed waveform on the first CD comparison. A donor-label permutation gave a better historical score than the correctly paired correction. The study did not qualify the conditioned correction for playback. [Verified one-IQ receiver](../../../../../receiver-control/programme-listening/README.md)

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/recording-spectrum
scratch=work/dec02-spectrum/music-artist-diversity/recording-spectrum
mkdir -p "$scratch"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python "$study/fresh.py" select
python "$study/fresh.py" prepare
python "$study/library.py" "$scratch/profile.npz"
python "$study/forecast_profile.py" "$scratch/forecasts"
python "$study/score_profile.py" "$scratch/results.json"
```

The standalone study uses the archived FMA-small member directory and parent stock EVS tools. The calibrated music model, temporal study's authored training arrays, two original radio projections and independently confirmed duet excerpt are prerequisites. Reference material enters the final scoring process.
