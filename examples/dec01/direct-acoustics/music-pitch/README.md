# Visible codec words predict some musical pitch classes

A model trained only on synthesized notes and chords identified the correct pitch class on 46–56% of single notes played with three withheld timbres. Chance was 8.3%. It recovered 46–49% of the constituent classes in major and minor triads, against 25% chance. On seven untrained recordings, two passed the registered pitch-change and dominant-class timing criteria. The two November 27 receivers generated identical forecasts, but the study required four successful recordings and stronger synthetic performance before evaluating the broadcast. The historical reference stayed unopened and the study produced no broadcast note rendering. [Protocol](protocol.md) · [Full results](results.json)

| Withheld synthesis | Single note, learned | Single note, predictor periods alone | Triad classes, learned | Triad classes, predictor periods alone |
|---|---:|---:|---:|---:|
| Soft mallet | 45.8% | 10.7% | 48.8% | 28.3% |
| Vibrato string | 56.3% | 23.0% | 47.6% | 28.0% |
| Bright pipe | 45.8% | 15.2% | 46.4% | 29.2% |

Each held-out family supplied 96 isolated notes and 192 chords with balanced roots across four octaves. Each estimate used only the 22 observable octets of a 20 ms stock EVS word. Its inputs included coarse TCX long-term predictor possibilities, generic adaptive pitch alternatives and voiced lag bounds. The learner could use other visible bits as well. Training comprised 15,552 interior words selected from six different synthesis families. The required medians were 65% on single notes and 62% on triads. The observed medians were 45.8% and 47.6%. [Generated corpus and encoder hashes](corpus.json) · [Forecast hashes and field coverage](forecasts.json)

| Untrained recording | Active pitch-change correlation | Time-shift 95th percentile | Best wrong transposition | Dominant agreement | Shifted agreement, 95th percentile | Passed |
|---|---:|---:|---:|---:|---:|:---:|
| Brahms | .106 | .019 | .022 | 11.9% | 11.3% | No |
| Fishin | .185 | .017 | .072 | 16.6% | 11.4% | Yes |
| Vibeace | .058 | .023 | .064 | 7.8% | 7.2% | No |
| Choice | .077 | .032 | .045 | 14.4% | 11.3% | No |
| Solo trumpet | .281 | .069 | .105 | 33.1% | 7.7% | Yes |
| Drese | .131 | .025 | .056 | 22.1% | 14.8% | No |
| Choir | −.0001 | .022 | .024 | 18.2% | 13.9% | No |

The original-frequency change correlation had to reach .15 and exceed both the 95th percentile of time shifts and all eleven wrong pitch transpositions. Aligned dominant-class agreement also had to exceed 1/12 and its time-shift threshold. Correlation measures 100 ms changes in a 12-component pitch-class vector. The reference extracts harmonic peaks from time-aligned stock audio. Simultaneous instruments, harmonics and overtones can affect that measure. The short trumpet recording lasts 5.34 s, which limits its set of ≥2 s circular shifts. Its result establishes transfer on this excerpt. The pitch-class metric combines notes separated by an octave and measures each change on a fixed clock. [Reference measurement and earlier waveform results](../music-chroma/README.md)

The period-only baseline passed on Fishin, where its change correlation was .160 and dominant-class agreement was 26.8%. The forest also passed on solo trumpet. Repeating the synthetic-only fit reproduced all twelve forecasts and their seal byte-for-byte. No external reference waveform participated in the fit or in forecasting.

A separate experiment trained on stock chroma from the seven natural recordings and tested eight different recordings. Four recordings passed at the pitch-class level and one passed after rendering those classes to audio. [Natural music study and listening example](natural/README.md)

Run from the repository root using the existing Python environment and stock EVS encoder. The public recordings use the previously verified seven-recording cache in `work/dec02-spectrum/music-donor-spectrum/donors`.

```sh
study=examples/dec01/direct-acoustics/music-pitch
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/corpus.py"
python -B "$study/forecast.py"
python -B "$study/score.py" --out work/dec02-spectrum/music-pitch/scores.json
cmp "$study/results.json" work/dec02-spectrum/music-pitch/scores.json
```
