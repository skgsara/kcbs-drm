# Excitation energy and the released station speech waveform

Directly received EVS excitation energy explained some remaining errors in the 1–2 kHz speech band on November 28. The comparison first accounted for the signed, graph-free station waveform at the current word and its neighbours, and for GENERIC versus VOICED coding. In the two primary passages, adding the literal field reduced relative upper-sideband level prediction error by **2.7% and 4.4%** and lower-sideband error by **2.3% and 10.1%**. All six held passages showed smaller error in this band on each sideband. Each passage was predicted using different parts of the broadcast. [Registered measurement](protocol.md) · [All bands, rotations and received-word counts](results.json)

| Speech interval | Eligible words | Upper conditional correlation | Lower conditional correlation | Upper improvement in mean square error | Lower improvement |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6–12 s | 209 | .344 | .379 | 10.7% | 12.7% |
| 38–51 s | 446 | .310 | .335 | 8.8% | 10.5% |
| 54–57 s | 91 | .372 | .352 | 12.4% | 11.8% |
| 57–76 s | 696 | .170 | .177 | 2.7% | 2.3% |
| 76–95 s | 625 | .281 | .266 | 7.4% | 6.7% |
| 95–114 s | 639 | .210 | .328 | 4.4% | 10.1% |

The 200–3000 Hz broadband field-to-AM correlations before conditioning were .584 and .538 on the two upper-sideband primaries. The respective conditional correlations were .241 and .128. The later passage missed the registered .15 correlation and 2% error-reduction thresholds. Among four fixed subdivisions, only 1–2 kHz passed both primaries on both sidebands, including the maximum-over-bands displaced control. These scores measure relative levels inside a mode on one day's independently timed, received speech. They do not measure audio intelligibility.

The public stock codec tables map four or five transmitted bits to residual excitation energy. Earlier pulse-LPC synthesis scaled the received innovation pulses by this field. The released station model already accepts the field's value at native word offsets 0, −2, −1, +1 and +2. In that order the corresponding input columns are 37, 242, 343, 444 and 545. All five survived training-column selection and had nonzero direct regression coefficients. The largest absolute coefficient across its fifteen outputs at each position was 3.521, 1.895, 2.750, 1.651 and 1.133. Its nonlinear basis uses these inputs as well. [Field decoder](../../../../../../../../scripts/evs_direct_acoustics.py) · [Station inputs](../../../../../../../../scripts/kcbs_station_fields.py) · [Station model application](../../../../../../../../scripts/kcbs_station_speech.py) · [Earlier pulse synthesis](../../../../../pulse-lpc-waveform/README.md)

## Independent waveform test

The November 28 result selected the frequency band. Seven historical November 15 station excerpts supplied the independent training pool. Six contributed **5,309** eligible words after the fixed 0.2-second edge exclusion. The seventh had zero eligible interior words. The fitted gain was +0.9463 dB per dB of excitation above the value predicted from the signed station waveform. The correction applied a maximum adjustment of ±6 dB to its 1–2 kHz component. A control rotated that same gain within each coder family. [Waveform protocol](correction.md) · [Fitted coefficients, donor hashes and counts](donor-model.json)

| Held domain | Cases | Eligible words | Change in band error vs station (dB²) | Change vs rotation (dB²) | Paired median eSTOI change vs station | Cases with higher eSTOI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Historical KCBS | 5 | 4,619 | −5.57 | −11.02 | +.00631 | 4 |
| KSS Korean readings | 32 | 4,752 | −3.96 | −6.53 | −.00185 | 13 |
| FLEURS Korean readings | 24 | 9,368 | −3.34 | −8.48 | −.00357 | 4 |

Every domain had a lower median relative 1–2 kHz level error. The five held KCBS excerpts had median eSTOI of .3457 from the station receiver and .3529 with the excitation correction. Both independent reading sets lost eSTOI, and zero of the 61 corrected clips reached .60. The registered waveform test therefore stopped at the fixture stage. The measured broadcast result above concerns envelope prediction. An intelligibility gain on the live broadcast remains unverified. [Scores for every clip and control](donor-results.json)

From the repository root, use the locally built stock EVS tools and recorded project fixtures.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics/station-transfer/excitation-residual
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/measure.py"
python -B "$study/correction.py"
```
