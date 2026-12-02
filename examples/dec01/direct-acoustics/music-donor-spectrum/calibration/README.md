# Music envelope calibration on independent recordings

The earlier seven-donor estimator reduced spectral distance on both previously unscored November 27 intervals and on all four newly recorded test tracks. A stronger low-frequency correction, chosen solely from seven out-of-recording donor fits, increased error on both radio intervals and three of the four new public music tracks. Neither calibration met its registered promotion criteria. The best tested waveform on the original 12-second passage remains the earlier seven-donor estimate at **9.624 dB**. The roadmap threshold is 3.516 dB. [Waveform scores](results.json) · [Original registration](protocol.md) · [Low-frequency follow-up registration](level-protocol.md)

| Source or interval | Released profile (dB) | Earlier seven-donor profile (dB) | Calibrated low shelf (dB) |
| --- | ---: | ---: | ---: |
| November 27, original 5.20–17.20 s | 10.041 | 9.624 | 10.332 |
| November 27, 21.00–22.00 s | 10.375 | 9.734 | 10.580 |
| November 27, 27.00–27.92 s | 11.655 | 11.099 | 12.005 |
| Bach harpsichord concerto | 10.342 | 9.925 | 9.769 |
| Claude Reid, Jazz Funk no1 | 10.398 | 10.024 | 10.101 |
| Antti Luode, The Marimba Gang | 10.166 | 10.113 | 10.221 |
| The Joy Drops, RollJordanRoll guitar/mandolin | 10.876 | 10.385 | 10.472 |

Lower distances indicate closer agreement with the reference on the same 20 ms clock. Each real frequency was processed independently. The two later intervals supply 96 complete, disjoint words from the same November broadcast, and their local 25% extra-erasure distances are 3.892 and 3.349 dB. The historical comparator incorporates earlier cross-recording reconstruction. The fresh music comparison used a single uninterrupted 80-second EVS session, with no encoder resets at transitions. Two authored IQ captures with different filler gave byte-identical ordered waveforms for all 4,000 music words. [Fresh source credits and licenses](fresh-sources.json) · [IQ and direct-projection fingerprints](transmitter.json) · [Signed forecast commitments](forecasts.json)

No tested strength met the original donor-level guard on every held-out recording, so the registered procedure retained the earlier 0.65 strength. The follow-up added a shelf below 1.5 kHz to correct the source-excluded receiver's low music levels. The donor-only selection chose strength 0.85, a 9 dB shelf below 250 Hz and no final gain. It met the fresh ±6 dB RMS and clipping guards, but its median gain over the earlier profile was −0.082 dB on those four tracks. All seven donor fits, both selections and the four complete receiver forecast files reproduced byte for byte. [Original donor selection](selection.json) · [Shelf and gain selection](level-selection.json) · [Independent replay](replay.json)

From the repository root, with the parent study available, use the project Python environment. The fresh sources in the local research cache retain their source-specific licenses. The optional `--fetch` flag retrieves a missing recording after verifying its published identity.

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum/calibration
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$study/select_strength.py"
python -B "$study/level.py"
python -B "$study/author.py" --fetch
python -B "$study/predict.py"
python -B "$study/score.py" --output work/dec02-spectrum/music-donor-spectrum/calibration/score-replay.json
```
