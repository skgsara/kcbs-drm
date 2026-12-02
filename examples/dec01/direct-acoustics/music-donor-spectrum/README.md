# Source-balanced coarse music spectrum

Training on seven named music recordings brought the 12-second November 27 music estimate from 10.041 to **9.624 dB** in active-frame log-spectral distance. Both independent IQ receptions produced the same 384,000 signed samples, with zero clipping. The 0.417 dB reduction had a one-second-block 95% interval of 0.257–0.585 dB. It fell short of the registered 0.50 dB improvement and the 3.516 dB roadmap threshold. The shipped model remains the published three-recording renderer. [Protocol](protocol.md) · [Scores](results.json)

| Scored programme | Active words | Released baseline (dB) | Matched three donors (dB) | Seven donors (dB) | Seven donors shuffled (dB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| November 27, 3205 kHz | 600 | 10.041 | 9.684 | 9.624 | 10.209 |
| November 27, 6140 kHz | 600 | 10.041 | 9.684 | 9.624 | 10.196 |
| Brahms | 2,162 | 10.877 | 10.614 | 10.337 | 11.300 |
| Fishin | 4,490 | 11.408 | 10.367 | 10.258 | 11.065 |
| Vibeace | 3,016 | 14.725 | 12.829 | 12.762 | 13.980 |
| Mozart quartet | 620 | 12.069 | 11.834 | 11.718 | 12.180 |
| Djembe | 437 | 13.316 | 14.694 | 13.066 | 13.890 |
| Choir | 740 | 9.833 | 9.579 | 9.362 | 10.322 |
| Chopin nocturne | 540 | 14.350 | 14.235 | 12.622 | 13.446 |

Lower distances are better. The three-recording comparator uses the same new 20 ms spectral objective as the seven-recording model. On the broadcast passage, adding four training recordings improved the reduction by 0.060 dB (95% interval −0.049 to 0.174). The seven-recording estimate improved over the released model on all seven held-out music sources and beat the within-mode shuffle on every source. On primary RF, a shifted-window check gained 0.248 dB and a 40 ms shape check gained 0.291 dB. The broadcast comparison uses the earlier programme reconstruction, which contains 150 text-supported words and 450 inferred words. Historical comparison audio enters scoring only. [Source and recording hashes](donors.json) · [Fold-specific donors and weights](fits.json) · [Frozen receiver outputs](forecasts.json)

Each A1 recording was omitted in its own fit. The four music segments in the second mixed programme came from different recordings and performers than the donors. The receiver estimated the complete mixed tape continuously, without the four segment boundaries. The second independently filled transmission gave the same waveform throughout. The seven prepares, eight fits and seven prediction archives reproduced byte for byte in a separate work directory. [Replay checks](replay.json) · [Fresh mixed-programme sources](../programme-selection/source-trained/controls-protocol.md)

From the repository root, using the original public sources, IQ captures, stock EVS tools and project Python environment, run the following in a fresh work directory. By default `prepare.py`, `model.py` and `forecast.py` use `work/dec02-spectrum/music-donor-spectrum`. `score.py` checks every committed waveform before opening the comparison references.

```sh
study=examples/dec01/direct-acoustics/music-donor-spectrum
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$study/prepare.py"
python -B "$study/model.py"
python -B "$study/forecast.py"
python -B "$study/score.py" --output work/dec02-spectrum/music-donor-spectrum/scores.json
cmp work/dec02-spectrum/music-donor-spectrum/scores.json "$study/results.json"
```
