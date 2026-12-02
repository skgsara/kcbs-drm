# November 28, 20:27 UTC programme and RF measurements

A second programme-time reception supplied **14,840/14,840 received slots across the 296.8 s signed timeline** from five minutes of Edogawa IQ. The ordinary isolated 6140 kHz listener recovered 742 CRC-valid assigned units and 247 complete counters. It returned 9,497,600 signed samples at 32 kHz, with zero complete 264-bit EVS words. No packet timestamp step exceeded one source sample. The first 960 sample pairs lacked a direct station time tag. This reception was on the same calendar day as the 02:02 UTC development sample. [Receiver command, hashes and ranges](receiver.json) · [Frozen timing criteria](protocol.md)

The initial 6100 kHz sample at nominal carrier frequency passed the analogue-only gate on 6 of 12 cells. The default full-recording carrier detector selected −87 Hz. The two carriers were within 0.12 dB of one another in the 300-second spectrum. Repeating the sideband measurement specifically at 0 Hz, the independently selected short-sample frequency, recovered coherent modulation late in the file. At physical seconds 225–287, the common 200–1400 Hz modulation had median signed upper/lower r = 0.623, with 21 of 31 two-second cells above 0.50. At −87 Hz, the same interval had median 0.209, with 2 of 31 cells above threshold. [Bounded source-only lead](../reference-access/results.json) · [Carrier check registration](prefix-carrier.md) · [Both carrier measurements](prefix-carrier.json)

The fixed native-mode calibration window had 86/195 supported bins, below the required 127, despite complete coverage of the signed timeline. Direct excitation energy nominated the same −9.96 s offset for both analogue demodulations. The training correlations, 0.220 at −87 Hz and 0.204 at 0 Hz, both fell below 0.25. No held timing window passed. At 0 Hz, the last panel passed the sideband check even at the fitted −9.96 s clock (median r = 0.543), while its 2,033 independent DRM energy observations correlated only 0.076 with the AM programme. This recording supplies a positive measurement of AM modulation and zero eligible speech-intelligibility trials. The station model's public IQ-only waveform was sealed before timing checks. The model comparison team released this study for reference testing without making an additional model forecast. [Default carrier](results.json) · [Preselected carrier](prefix-carrier-programme.json)

| DRM timeline | Direct energy observations | r at −87 Hz AM carrier | r at nominal AM carrier |
| --- | ---: | ---: | ---: |
| 76–114 s | 58 | 0.437 | 0.320 |
| 138–201 s | 2,484 | −0.029 | −0.037 |
| 225–287 s | 2,033 | 0.068 | 0.076 |

The first held window had fewer than the 150 observations required for an interpretable energy comparison. All eight registered 19-second cells had full native slot coverage. No interval qualified for speech recognition or eSTOI.

```sh
study=examples/receiver-control/programme-listening/nov29-common-clock
workdir=work/dec02-spectrum/public-reference-access/session-m
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/reference-access/check.py"
python -B "$study/session-m/fetch_part.py" "$workdir"
python -B "$study/listen.py" 7l4iou "$workdir/recordings" /tmp/kcbs-session-m-listen
python -B "$study/reference.py" "$workdir/recordings" "$workdir/recordings/offline-am" 7l4iou 1
python -B "$study/session-m/score.py" "$workdir"
python -B "$study/session-m/prefix_carrier.py" "$workdir"
python -B "$study/session-m/score.py" "$workdir" --prefix-carrier
```
