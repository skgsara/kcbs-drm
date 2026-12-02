# A November 28 broadcast correction on independent Korean speech

Both frozen corrections passed the registered −.005 eSTOI margin on all three independent domains. All 64 original bundled baseline scores reproduced. Both corrections increased the paired median on KSS and FLEURS and decreased it on the eight Seoul speakers. None of the 64 corrected fixtures reached .60. [Per-utterance and per-speaker results](results.json)

| Independent fixtures | Cases | Dynamic paired change | Improved | Full paired change | Improved | Shuffled paired change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| KSS | 32 | +.00433 | 28 | +.00700 | 28 | −.00014 |
| FLEURS | 24 | +.00183 | 18 | +.00351 | 17 | −.00137 |
| Seoul | 8 | −.00155 | 3 | −.00369 | 3 | −.00234 |

These are paired changes against each recording’s signed baseline. The primary dynamic correction also exceeded its shuffled control by paired medians of .00562, .00293 and .00126 on KSS, FLEURS and Seoul respectively. The corresponding changes for the full correction were .00705, .00581 and −.00088. Applying either fit to broadcast audio remains conditional on independently measured broadcast quality.

The four arms use the same signed, non-station bundled-pitch receiver output. The primary correction applies only the time-varying part of the November 28 gain. The secondary full correction also applies the November 28 average spectral change. The control uses a fit with displaced targets. The weights were fixed before any of these fixture scores. [Original fit and signed broadcast forecasts](../forecasts.json) · [Fixture protocol](protocol.md)

All 40 complete signed fixture timelines preserved digital silence and had zero PCM rail samples. The maximum signed magnitude was 31,456. The KSS and FLEURS signed baselines contained 661 and 664 completely silent 20 ms words. Every corresponding sample stayed zero. The fixtures contained zero absent native words within their programme timelines. All eight studio projections matched their original RF outputs and their previously authored zero-based projections byte for byte. [Input identities and signed waveform hashes](forecasts.json)

## Reproduce the checks

From the repository root, run both stages in the same scratch environment using the pinned fixture files, model weights and project eSTOI installation. The freeze stage keeps its signed FLAC files in the study’s temporary memory-backed directory. The score stage checks the signed PCM hashes before reading the fixture references.

```sh
study=examples/receiver-control/programme-listening/original-auditions/article/alternate-air/cross-date-speech/fixtures
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/fixtures.py" freeze && python -B "$study/fixtures.py" score
```
