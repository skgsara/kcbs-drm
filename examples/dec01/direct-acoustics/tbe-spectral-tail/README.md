# Superhigh-band spectral parameters carried in the KCBS payload

The ordinary receiver now exports four controls from the final observed octet of a 13.2 kb/s SWB/TBE GENERIC or VOICED word. On the five-minute 6140 kHz IQ it read that octet on **8,018 frames**. On **1,648 frames** another directly received bit also fixed the stock decoder’s exact tenth quantized line spectral frequency (LSF), after its minimum-spacing adjustment. An LSF describes the high-band synthesis filter. Reconstructing programme audio also requires its time-varying excitation, gain and other filter parameters. [Original radio results](radio.json) · [Executable field reader](../../../../scripts/evs_direct_tbe.py)

| 20 ms EVS word bits, zero-based MSB first | Information in the normal acoustic CSV |
|---|---|
| 256 | Low bit of the fourth three-bit lower spectral spacing index |
| 257–259 | Fifth lower spacing index and corresponding increment in cycles/sample |
| 260–261 | Mirror-point index and additive offset from the fifth lower LSF |
| 262–263 | Selection of one of four five-point upper spectral smoothing grids |
| 243–247 | First prototype and leading bit of the second index. If the latter is one, the highest post-spacing LSF is uniquely determined. |

The fixed layout applies to signalling octets `50–53`, `58–5B` and `98–9B` hexadecimal. The first four fields require the mode and octet 32. The exact highest LSF requires the mode and octet 30 only. The value uses the 16 kHz internal synthesis clock. [Stock codebook and independent verification](envelope/README.md) · [Study registration](protocol.md)

| Single IQ and reception profile | Frames with the final-octet controls | Frames with exact highest LSF |
|---|---:|---:|
| Supplied 3205 kHz, primary | 2,969 | 475 |
| Same 3205 kHz IQ with reacquisition | 3,116 | 492 |
| Supplied 6140 kHz, primary | 6,082 | 1,015 |
| Same 6140 kHz IQ with reacquisition | 6,863 | 1,116 |
| November 28 five-minute 6140 kHz CF32, primary | 8,018 | 1,648 |

The stock source observer checks the four information fields, both spacing-table values and the claimed highest LSF against TS 26.443 while reproducing the uninstrumented decoder’s PCM. The CSV checker examined all 103 earlier columns in each previous row on all five receptions. The five-minute IQ produced the same 296.8 seconds of packaged speech samples as before. [Stock and sparse-input test](../../../../scripts/test_evs_direct_tbe.py) · [Radio comparison and receipt checker](verify_radio.py)

## Reproduce

From the repository root, use the standard receiver installation. New columns appear in `transport/acoustic-fields.csv`. The last two commands recheck the reference and prior archive studies when their local files are present. [Receiver setup](../../../../README.md)

```sh
python scripts/receive_drm_iq.py 6140-12k.cf32 work/listen --sample-rate 12000 --waveform-speech
EVS_DIRECT_STOCK=1 python -m unittest discover -s scripts -p test_evs_direct_tbe.py
python -B examples/dec01/direct-acoustics/tbe-spectral-tail/verify_radio.py work/tbe-radio-check.json
```
