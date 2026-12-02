# Can codec modes establish an MP3’s frame origin?

The normalized spectral shapes of three independently held-out music recordings identified the correct 20 ms origin in **five of nine sections**. Four sections passed all registered timing and shuffled-control checks. The study required all nine to pass before opening the November 19 broadcast MP3. The positive controls therefore stopped the experiment before any broadcast comparison. [Predeclared method](protocol.md) · [Scores, input hashes and null controls](result.json)

| Held-out MP3 | First-half offset error (frames) | Second-half offset error | Held-out-window offset error | Sections passing |
| --- | ---: | ---: | ---: | ---: |
| Brahms | −114 | +445 | +592 | 0 / 3 |
| Fishin | 0 | 0 | 0 | 3 / 3 |
| Vibeace | 0 | +1 | 0 | 1 / 3 |

Each run scored the known middle half of a public A1 music recording against its full codec-class timeline. An ExtraTrees classifier trained on the two other recordings estimated ten coding classes from normalized spectral shapes of the decoded, MP3-compressed waveform. On Vibeace's held-out windows, the known coordinate won, but its margin over the adjacent frame was 0.000367 in mean centered log probability against a required 0.001. On Brahms, distant offsets beat the known time in all three sections. [Classifier and timing scorer](evaluate.py)

From the repository root with the three public A1 music recordings and stock EVS binaries prepared, reproduce the receipt with one model worker and one BLAS thread.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
  examples/dec01/direct-acoustics/on-air-level/nov19/mode-timing/evaluate.py \
  --output work/dec01-iq/nov19-mode-timing.json
```
