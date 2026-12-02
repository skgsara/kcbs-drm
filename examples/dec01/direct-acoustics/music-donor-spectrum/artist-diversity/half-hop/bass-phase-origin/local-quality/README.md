# Local quality of the 110-second IQ-only solo

None of the 55 consecutive two-second windows from *Mother's Voice* reached its local 25% frame-erasure target. Forty-eight windows had at least 75 active, fully received words. All 55 had enough received sound for a comparison. The receiver came closest to its local target at 60–62 s, scoring **10.972 dB** against a **4.074 dB** target for those same words. Lower distances indicate closer spectral agreement with the independent performance. [Every native window and its eight stock-erasure controls](results.json)

Advancing the reference by five seconds worsened the score in 32 of 55 windows, including 28 of the 48 with at least 75 active received words. The evaluation used the 110-second stable music waveform already identified in the twenty-song catalogue. Its whole-passage received-word distance reproduced **12.202 dB**. All eight full-history 25% stock erasure draws reproduced their previous whole-passage scores within 0.00001 dB. The corresponding 110-second target was 3.944 dB. The independent master and stock codec were used after the receiver's waveform had been fixed. [Full-passage calibration](../erasure.json) · [Catalogue outcome](../catalogue/README.md) · [Registered local test](protocol.md)

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B \
  examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/bass-phase-origin/local-quality/measure.py
```
