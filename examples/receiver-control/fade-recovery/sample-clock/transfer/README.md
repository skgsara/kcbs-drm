# Clock measurements on nine additional recordings

The March 16 Daegu 3205 kHz recording qualified for a prospective native receiver replay at **+74.810606 ppm**. Its late-half guard estimate was +75.00 ppm. All 448 two-second windows identified mode B, with 7,178 long-separation guard slopes in each half. All three frequency pairs were measurable in each of the 56 independent 16-second spectra. Their early medians were +75.46, +74.54 and +71.76 ppm. The late medians were +74.48, +76.97 and +78.27 ppm. Positive ppm means the apparent pilots are farther apart on the nominal IQ clock. [Unchanged estimator](../wide/measure_wide.py) · [All counts, medians and gates](results.json)

| Recording | 16 s panels | Mode | Guard support | Early ppm | Late ppm | Gates that failed |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| November 27 13:17:09 | 111 | B | 100.0% | -13.26 | -13.26 | spectral replication |
| November 15 original 3205 | 12 | B | 100.0% | -13.46 | -13.89 | spectral support, spectral replication |
| November 28 Edogawa 6140 | 11 | B | 100.0% | -33.85 | -16.03 | guard replication, spectral replication |
| November 27 12:15:02 | 38 | B | 100.0% | -13.89 | -12.50 | spectral support, spectral replication |
| November 27 12:11:22 | 11 | B | 100.0% | -12.93 | -9.06 | spectral support, spectral replication |
| November 28 Yokohama 13:00 part 1 | 71 | B | 100.0% | -12.15 | -14.58 | spectral support, spectral replication |
| November 27 13:58:03 | 15 | B | 18.3% | -28.85 | — | guard support, guard replication, spectral support, spectral replication |
| March 16 Daegu 19:53:42 | 56 | B | 100.0% | 74.81 | 75.00 | All passed |
| November 19 17:31:39 | 20 | B | 100.0% | -22.44 | -20.83 | spectral replication |

The metadata screen covered 23 original files. Thirteen had fewer than the required eight complete windows. The 127.872-second November 27 12:09:09 recording had seven. The two short Daegu recordings had five and six. The undated CF32 release was excluded. No segments were joined, padded or retuned. The November 27 long 3205 recording had 111 windows with replicated guard timing, but the three-pair frequency check failed. [Source hashes and duration exclusions](inputs.json) · [Registered protocol](protocol.md)

The qualifying Daegu source supplied 10,921,472 nominal 12 kHz sample pairs. Its previously published pilot centering applied a 31.35493 Hz translation, with no clipped component. The strongest archived comprehensive union has 8,908 packets, 2,216 complete units and 728 complete groups. The four transport file hashes and the centered IQ hash were verified against the historical report as baseline provenance for any native comparison. [Matched source and transport receipts](context.json)

From the repository root, run the following in an evidence copy with fresh result paths.

```sh
study=examples/receiver-control/fade-recovery/sample-clock/transfer
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/survey.py"
python -B "$study/measure_transfer.py"
python -B "$study/context.py"
```
