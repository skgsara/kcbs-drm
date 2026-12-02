# Do the music estimates preserve notes?

The shipped renderer tracked acoustic attacks in the fixed November 27 passage. Its correlation with the historical comparison waveform's onset strength was **0.704**. The 95th percentile after shifting the estimate by at least two seconds was **0.115**. Pitch-class changes had a correlation of **−0.009** and the dominant pitch class agreed on **6.5%** of frames. Both pitch measures fell inside the time-shift controls. A single passage of this kind provides no basis for identifying a song from the synthesized notes. [Frozen protocol](protocol.md) · [Full measurements](result.json)

| Passage | Earlier pitch-change correlation | Shipped coarse pitch-change correlation | Coarse correlation, shift 95th percentile | Earlier / coarse dominant pitch agreement | Coarse onset-strength correlation |
|---|---:|---:|---:|---:|---:|
| Brahms, 45.84 s | −0.014 | −0.010 | 0.018 | 8.4% / 7.7% | 0.611 |
| Fishin, 90.00 s | 0.009 | 0.009 | 0.013 | 8.6% / 7.2% | 0.425 |
| Vibeace, 61.46 s | −0.009 | 0.005 | 0.015 | 7.8% / 7.9% | 0.611 |
| November 27, 12.00 s | 0.025 | −0.009 | 0.031 | 8.8% / 6.5% | 0.704 |

Each public recording was excluded from its own model fit. Neither renderer passed the pitch test on any of the four distinct passages. On the RF excerpt, the highest change correlation after applying a wrong pitch-class transposition was 0.036 for the coarse version. The time-shift 95th percentile for dominant agreement was 9.7%, and uniform pitch-class chance is 8.3%. The registered test required aligned change correlation of at least 0.15, above temporal and transposition controls, together with timed dominant-class agreement. The synthetic scale control recognized all interior notes under a change of harmonic balance and none after transposing the estimate by three semitones. Its correctly aligned change correlation was 0.997. [Implementation and controls](score.py)

The earlier output also tracked RF attack timing, with onset-strength correlation 0.725 versus a shifted 95th percentile of 0.119. Both renderers tracked attacks on all three public sources. The coarse output's broadband level correlated with the reference at 0.902 on Brahms, 0.252 on Fishin and 0.351 on Vibeace. RF level correlation was 0.141, below the registered 0.20 criterion. Changes in onset strength can follow percussion, amplitude or spectral changes across instruments. These measurements establish the timing of changes in sound energy. Beat, meter and tune recognition would each require a separate evaluation.

The native coordinates were fixed before scoring. Separate 3205 and 6140 kHz receiver WAVs matched all 384,000 signed samples of the shipped excerpt and its research forecast. They count as one passage. The scorer verified the estimates before opening any comparator. The RF comparison waveform was a historical reconstruction with 150 text-supported and 450 inferred programme frames, including contributions from external recordings. It is an offline comparator. The public targets were stock decoder outputs. The short passage and time dependence limit inference from the circular shifts. Their percentiles describe this fixed performance and recording. [Original PCM and RF provenance](../../../receiver-control/estimated-music/README.md) · [Source-disjoint music estimators](../music-error-budget/README.md)

Run the comparison from the repository root in the existing receiver environment.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
  python -B examples/dec01/direct-acoustics/music-chroma/score.py \
  work/dec02-spectrum/music-chroma/new-result.json
```
