# How much the stock speech synthesis filter contributes

Knowing the current endpoint of the EVS speech synthesis filter substantially improved the development vocoder. It outperformed the decoder’s previous endpoint on all four recordings, by a median 0.020 eSTOI. Using the actual four interpolated subframe filters added another 0.009–0.014 over the current endpoint. A model trained to predict their frequency response from directly observed inputs fell short of the original vocoder on three of the four recordings. [Registered protocol](protocol.md) · [Scores and hashes](receipt.json)

| Recording | Eligible / total frames | Untouched | Previous endpoint | Current endpoint | Four filters | Four filters shuffled | Visible-only model | Model shuffled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Hyun, Korean | 4,751 / 7,500 | 0.086 | 0.297 | 0.312 | 0.322 | 0.037 | 0.072 | 0.038 |
| During Music, English | 1,473 / 2,284 | 0.259 | 0.483 | 0.508 | 0.521 | 0.142 | 0.264 | 0.134 |
| With a Flower, English | 1,354 / 2,412 | 0.230 | 0.436 | 0.474 | 0.483 | 0.094 | 0.223 | 0.098 |
| Anticipation, English | 1,805 / 2,422 | 0.259 | 0.457 | 0.470 | 0.484 | 0.158 | 0.247 | 0.113 |
| **Median eSTOI** | | **0.245** | **0.447** | **0.472** | **0.484** | **0.118** | **0.235** | **0.105** |

The four-filter response improved on the untouched vocoder by a paired median of 0.244 eSTOI, and on its same-mode timing control by 0.352. The visible-only model gained 0.127 over its own shuffle but lost 0.010 against the untouched vocoder. Its median frame-level spectral error ranged from 6.20–7.12 dB across recordings. The stock current endpoint had 1.20–1.36 dB error against the four-filter response. These measurements resolve 23 low-frequency bands. Individual formant frequencies were outside the scope of the comparison.

An instrumented TS 26.443 decoder recorded the previous endpoint as held in decoder state, the newly decoded endpoint, and the four actual synthesis filters just before generic/voiced excitation decoding. All four traced PCM outputs matched the original stock PCM hashes. The diagnostic changes only spectral shape through 6 kHz on eligible SWB GENERIC and VOICED frames. The original received-driven low-band power, higher-frequency bins, random phases, frame positions and all other modes carry through. Maximum relative power error across all interventions was 6.67 × 10⁻¹⁶. The controls permute whole shapes within each exact mode octet and recording.

The visible-only model learns continuous acoustic response magnitudes from the other three public A1 recordings in each fold. Korean has English-only donors in this experiment. The original predicted spectra and untouched waveforms reproduced their earlier hashes in all four folds. The exact filters are available from fully supplied development streams and establish the value of that acoustic information under this vocoder. How to predict it accurately enough from an IQ capture remains open.

## Reproduce

Run the scorer from the repository root with the four previously prepared open development streams and reference PCM in `work/dec01-iq/issue4-acelp/run1/`, the stock TS 26.443 C source in `work/ref/evs/src/c-code/`, GCC, GNU Make and the Python dependencies from the speech synthesis experiments. The work argument must name a fresh directory. All generated decoder sources, traces and PCM stay there.

```sh
python examples/dec01/direct-acoustics/speech-endpoint-control/score_endpoints.py \
  work/dec01-iq/speech-endpoint-replay
cmp work/dec01-iq/speech-endpoint-replay/receipt.json \
  examples/dec01/direct-acoustics/speech-endpoint-control/receipt.json
```
