# First glottal impulse in EVS TRANSITION frames

The two IQ captures supply the first glottal excitation impulse on 91 and 372 frames using the receiver’s three-pass combination. Each observation gives all 64 samples of the first 5 ms subframe at the 12.8 kHz core rate, at the point where the stock decoder has placed and scaled the first impulse. The remainder of the excitation and the speech synthesis filter are needed for programme audio. [Receiver archive writer](../../../../scripts/received_transition_glottal.py) · [Stock and reception receipt](result.json)

| Original reception | Receiver | TRANSITION/TBE words | First subframe class `TC_0_0` | Complete impulses |
| --- | --- | ---: | ---: | ---: |
| 3205 kHz | Default | 336 | 86 | 86 |
| 3205 kHz | Diversity | 344 | 91 | 91 |
| 6140 kHz | Default | 502 | 344 | 342 |
| 6140 kHz | Diversity | 552 | 374 | 372 |

In 13.2 kb/s primary EVS, the first octets `0x62` and `0x63` select SWB TRANSITION with TBE. Word bit 6 selects `TC_0_0` in one bit. The first and second impulses both lie in subframe zero. Bit positions below start at zero at the high bit of the 33-octet word. The receiver requires observed octets 0, 8 and 9. The normal receiver and the diversity receiver use the same reader. [Direct field decoder](../../../../scripts/evs_transition_glottal.py)

| Word bits, end exclusive | Archive field | Interpretation |
| --- | --- | --- |
| 64–67 | `shape_index` | One of eight 17-sample glottal prototypes |
| 67–73 | `position` | Center at sample 0 through 63 in subframe zero |
| 73–74 | `sign_bit` | Zero applies negative gain, one applies positive gain |
| 74–77 | `gain_index` | One of eight stock excitation gains |

The archive `direct-transition-glottal.npz` has one row per received impulse. `ticks`, `slots` and `mode_octets` preserve native coordinates and the observed signalling. The four field arrays are uint8. Each row of the float32 `prototype` array holds 64 samples in the stock decoder’s excitation amplitude units. The decoder clips the 17-sample prototype at either subframe edge, then calls `pred_lt4_tc()` to construct the second impulse. The archive records the excitation immediately before that call. The receiver report links the archive under `direct_transition_glottal`.

## Stock comparison

An observer at that instruction in TS 26.443 `lib_dec/transition_dec.c` recorded the four actual decoded indices, their bit position, and the complete subframe in hexadecimal floating point. An independent run of the direct reader used the usual 22-octet projection of each locally encoded LibriVox development recording. All 339 impulses and 21,696 excitation samples matched stock bit for bit. The study covered all eight shapes, all eight gains, both signs and 64 impulses clipped at a subframe edge. The instrumented decoder produced the published clean PCM hash on each recording. [Observer](observe.c) · [Reproduction script](verify.py) · [Per-source hashes](result.json)

| Open development recording | Matched impulses | Matched samples |
| --- | ---: | ---: |
| Korean, Hyun chapter 1 | 272 | 17,408 |
| English, During Music | 5 | 320 |
| English, With a Flower | 30 | 1,920 |
| English, Anticipation | 32 | 2,048 |

From the repository root with the stock TS 26.443 source, the four A1 inputs and the native projections available, run

```sh
python -B scripts/test_evs_transition_glottal.py
python -B examples/dec01/direct-acoustics/transition-glottal/verify.py /tmp/transition-glottal.json
cmp /tmp/transition-glottal.json examples/dec01/direct-acoustics/transition-glottal/result.json
```
