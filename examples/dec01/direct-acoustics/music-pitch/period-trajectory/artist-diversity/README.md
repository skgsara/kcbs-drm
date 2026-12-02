# Absolute musical period with 119 enrolled donor recordings

**The expanded model improved the November 19 duet but lost 75 of the seven-donor tracker’s 320 matching frames on the primary November 27 CD passage.** It retained 245 of 473 reliable frames within one semitone. On the weak second CD passage the corrected trajectory gained five hits and its median absolute error fell from 1,361 to 530 cents. The audible broadband waveform lost six hits there. The registered transfer conditions failed, so the receiver keeps the seven-donor tracker. [Complete results](results.json) · [Independent direct-autocorrelation recount](independent.json)

| Independent comparison | Reliable frames | Ordered trajectory, deployed → expanded | Signed oscillator, deployed → expanded | Signed broadband estimate, deployed → expanded |
| --- | ---: | ---: | ---: | ---: |
| November 27 primary CD | 473 | 320 → 245 | 316 → 232 | 253 → 177 |
| November 27 second CD | 553 | 101 → 106 | 82 → 82 | 81 → 75 |
| November 19 duet | 217 | 37 → 71 | 38 → 46 | 32 → 59 |

The expanded track’s signed broadband accuracy gained a paired median 1.98 percentage points on the first 16 FMA artists, 2.56 points on seven more artists and 0.73 points on eight named musical pieces. The 95% bootstrap intervals were −1.84 to +8.28, +1.03 to +12.64 and −1.35 to +5.21 percentage points respectively. Signed broadband gains on six of seven later FMA artists did not carry to the primary CD. The full-band historical comparison moved from 9.1013 to 9.1024 dB. No candidate PCM exceeded the integer rails before saturation. [Per-track metrics and uncertainty](results.json)

A retrospective split by the observed TCX pitch flag locates most of the primary loss. Supported words declined from 206 to 129 hits among 226 frames. Other primary words rose from 114 to 116. On the second CD, supported words declined from 48 to 35 while other words rose from 53 to 71. The two-second displaced correction scored 39 and 30 ordered hits on these passages, respectively. Any use of this split in an estimator requires a separate prospective evaluation.

The estimator learns a correction to the existing seven-donor model's distribution over possible musical repeat rates. It uses the 322 fixed directly observed features, observable TCX period bounds and the same temporal decoder. Each forest probability receives a multiplier between exp(−2.5) and exp(2.5), predicted by a 128-unit neural network. Each usable donor receives equal probability when choosing training examples. Of 119 enrolled recordings, 118 provided 112,722 eligible 20 ms frames. One FMA track (006677) supplied no windows at the registered minimum correlation and level. All 119 appear in the training receipt. The expanded correction occupies 227,363 compressed bytes. [Registered procedure](protocol.md) · [Donor hashes and fit](training.json)

The 30 frozen archives include 23 different FMA artists, two independently filled pairs of mixed programmes covering eight musical pieces, the two independently received November 27 frequencies, and the November 19 duet. Both frequencies and both filler pairs produced identical forecast arrays. The pitch estimator consumes 22 directly received octets per native word. The audible broadband comparison applies each rate track to an identical fixed broadband signal with the previously frozen harmonic amplitude and residual parameters. The zero-change baseline rendered identical signed samples to its earlier archive on every recording. [Forecast hashes and native coordinates](forecasts.json)

## Reproduce

Use the existing music-donor-spectrum, artist-diversity and November 19 and 27 reference packages. The training command reads only the original seven donors and the explicitly marked FMA training recordings. The forecast command reads the held-out word-only projections and prior IQ-only estimates. Evaluation verifies every forecast archive before reading the stock and external comparison audio. Use a fresh study work directory when reproducing the whole chain. The first two commands write to the standard work path.
 
```sh
study=examples/dec01/direct-acoustics/music-pitch/period-trajectory/artist-diversity
output=work/dec02-spectrum/music-period-trajectory/artist-diversity
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/train.py"
python -B "$study/forecast.py"
python -B "$study/evaluate.py" "$output/results.json"
python -B "$study/verify_cd.py" "$output/check.json"
```

A measured repeat rate can be a harmonic or subharmonic of an instrument in a polyphonic recording. The signed oscillator exposes the audible rate by itself. The separate broadband estimate tests whether changing that rate improves music playback on the existing receiver. [Prior receiver](../receiver/README.md) · [Previously published broadband-plus-bass method](../../../music-donor-spectrum/artist-diversity/README.md)
