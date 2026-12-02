# VOICED pitch trajectories in reconstructed speech

Using pitch periods from neighboring received words improved reconstructed speech periodicity on all four public development recordings. With donor-predicted synthesis filters, the median improvement in pitch agreement was **22.4 percentage points over the arithmetic midpoint** and **13.1 points over shuffled neighbors**. Whole-clip eSTOI improved on every recording, but the paired medians were only **0.0049** and **0.0080**, below the registered 0.02 threshold for intelligibility. [Protocol](protocol.md) · [Per-source results, paired differences and hashes](result.json)

The periodicity measurement compares pitch estimated independently in each synthesized waveform and its stock reference. It counts the share of eligible 60 ms windows within one semitone. Each cell below gives **midpoint / ordered / shuffled-neighbor** results. All three use identical synthesis filters, received-pulse amplitudes, feedback gains and sample times.

| Source | LPC filters | Periodic windows | Whole-clip eSTOI | Pitch agreement |
| --- | --- | ---: | --- | --- |
| Korean, Hyun | Donor-predicted | 1,728 | 0.0833 / 0.0918 / 0.0676 | 40.5% / 61.8% / 27.9% |
| English, During Music | Donor-predicted | 345 | 0.2339 / 0.2390 / 0.2342 | 55.7% / 79.7% / 63.5% |
| English, With a Flower | Donor-predicted | 360 | 0.2222 / 0.2269 / 0.2174 | 41.1% / 59.2% / 49.2% |
| English, Anticipation | Donor-predicted | 380 | 0.2636 / 0.2644 / 0.2578 | 37.6% / 61.1% / 53.4% |
| Korean, Hyun | Clean | 1,728 | 0.4150 / 0.4252 / 0.3944 | 46.6% / 66.6% / 34.2% |
| English, During Music | Clean | 345 | 0.6032 / 0.6091 / 0.6029 | 54.2% / 81.7% / 69.3% |
| English, With a Flower | Clean | 360 | 0.5574 / 0.5629 / 0.5524 | 43.3% / 61.1% / 53.1% |
| English, Anticipation | Clean | 380 | 0.5843 / 0.5868 / 0.5798 | 41.8% / 57.6% / 54.5% |

The following paired differences weight each recording equally. The correlation measurement is the mean absolute error in normalized autocorrelation at the independently selected reference lag, with lower error indicating closer agreement. Full per-source values are in the receipt.

| Ordered trajectory compared with | eSTOI difference, mean / median | Pitch agreement difference, mean / median | Correlation error difference, mean / median |
| --- | ---: | ---: | ---: |
| Donor filters, midpoint | +0.0048 / +0.0049 | +21.7 / +22.4 pp | −0.0864 / −0.0900 |
| Donor filters, shuffled | +0.0113 / +0.0080 | +16.9 / +13.1 pp | −0.1114 / −0.0856 |
| Clean filters, midpoint | +0.0060 / +0.0057 | +20.3 / +18.8 pp | −0.0778 / −0.0815 |
| Clean filters, shuffled | +0.0136 / +0.0087 | +14.0 / +10.3 pp | −0.1048 / −0.0734 |

The ordered trajectory changed 12,228 of 12,861 bounded feedback delays by more than 10⁻⁸ core samples. All 8,567 directly known changes between subframes were preserved to within 7.2 × 10⁻¹⁵ core samples. The same-mode shuffle restores each smoothed interval row to its original word, keeping its own bounds and giving it different neighbors. The estimate uses the complete contiguous run, including later received words. Waveform hashes and scores for all eight midpoint conditions reproduced the earlier experiment. The clean filter uses coefficients from the fully supplied target and measures how the same excitation performs with a known vocal-tract filter. [Original VOICED waveform experiment](../../../pulse-lpc-waveform/voiced/README.md) · [Trajectory solver and pitch-period measurements](../README.md)

## Replay

From the repository root, use the four open development encodings and stock filter traces prepared for the preceding waveform experiment. Supply a fresh JSON output path. The script uses NumPy, SciPy, scikit-learn, pystoi, threadpoolctl and a C compiler for the same native all-pole synthesis filter.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python -B \
  examples/dec01/direct-acoustics/voiced-pitch/trajectory/waveform/score.py work/trajectory-waveform-check.json
cmp work/trajectory-waveform-check.json \
  examples/dec01/direct-acoustics/voiced-pitch/trajectory/waveform/result.json
```
