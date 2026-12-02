# Can a received glottal onset anchor the next pitched word?

The original 3205 and 6140 kHz recordings contain **68 and 313** directly measured glottal onsets followed immediately by a supported harmonic run. Together those runs span 397 and 1,722 words. The first glottal pulse falls in the first 5 ms of its 20 ms transition word. Its position and sign are known; the six bits that set its initial pitch lag are unavailable. Even where the next word starts a pitched run, the oscillator must bridge **15–20 ms** of unmeasured timing. [Native adjacency and event coordinates](coverage.json) · [Existing stock-verified onset reader](../README.md)

| Single-IQ projection | Exact 0x62/63 onsets | Immediately adjoining runs | Following supported words |
| --- | ---: | ---: | ---: |
| Original 3205 kHz | 93 | 68 | 397 |
| Original 6140 kHz | 382 | 313 | 1,722 |
| November 28, 6140 kHz CF32 | 274 | 199 | 830 |
| 57–76 s of that CF32 | 40 | 27 | 108 |
| 95–114 s of that CF32 | 47 | 35 | 149 |
| Eight Seoul studio minutes | 275 | 187 | 1,026 |
| KSS authored IQ | 287 | 242 | 1,280 |
| FLEURS authored IQ | 268 | 191 | 939 |

On each main broadcast passage every immediately succeeding pitched word uses a bounded VOICED pitch estimate. None has an exact late GENERIC period. The stock decoder’s TC_0_0 pitch index zero selects lag 64, suppressing the second onset, and index 1 selects 33.5 core samples. Both choices fit exactly the same 22-octet broadcast observation and the same signed first pulse. The other ordinary transition classes 0x60/61 leave the onset subframe or position ambiguous. [Public code and complete phase criteria](protocol.md) · [Other transition classes](../../transition-innovation/README.md)

## A stock counterexample with identical received observations

We supplied two complete stock streams for each Seoul source. They differed only in the six unavailable initial-lag bits of each eligible transition. The first pulse and **all four stock subframe periods in all 187 successor words** agreed across both streams. Nevertheless every one of the **47,872 adaptive-excitation samples** in the successor words changed. At the stock periods, median absolute fundamental phase displacement was **96.3°**. It exceeded 45° on 144 of 187 words, with a range of 2.9°–179.7°. Every successor had a measurable change in both signed 32 kHz PCM and 100–3,400 Hz band energy of the difference. The observer reproduced the unchanged decoder’s signed PCM for each test stream. [Actual lag and phase traces](stock.json) · [Stock instrumentation](build.py) · [Signed comparison](stock.py)

Later examples in each continuous stream retain decoder history from earlier changes. For the first eligible example in each of eight speakers the history was identical up to that transition. The successor’s 256 adaptive samples differed on every speaker with all its periods identical. Even this common-history subset ranged from 18.9° to 164.7° in fundamental phase displacement. The direct first pulse and the following pitch periods therefore do not physically fix the next excitation phase. The output timing uses the stock decoder’s normal compensation, which advances its 32 kHz output 74 samples. [Stock delay control](../../speech-alignment/README.md)

## Donor-held estimate

We predicted the phase of the acoustic fundamental at the center of the first following pitched word. The input was the complex Fourier coefficient of the signed, time-positioned glottal prototype at the receiver’s next pitch. The estimator advanced that coefficient to the following word at constant frequency. One fixed phase offset was learned from the other seven speakers in each fold. All native estimates were sealed before their stock acoustic phases were measured. The controls used coordinate-seeded receiver phase, reversed impulse polarity and a rotated onset from the same speaker. [Estimated-bridge protocol](estimated-protocol.md) · [Frozen native estimates](phase-seal.json) · [Independent stock scoring](phase-calibration.json)

| Pooled result on 187 studio anchors | Mean cosine of phase error | Within 45° |
| --- | ---: | ---: |
| Time-matched signed prototype | +0.047 | 49/187 |
| Rotated onset prototype | −0.046 | 44/187 |
| Reversed polarity | −0.047 | 38/187 |
| Existing coordinate-seeded oscillator | −0.170 | 32/187 |

Five of the eight held speakers favored the time-matched phase over both the rotated prototype and the existing oscillator. The preregistered thresholds required six, pooled mean cosine 0.25, and an advantage of 0.10 over both controls. The observed advantage was 0.093. Signed broadcast synthesis therefore continues to use the measured pitches and the existing oscillator. These phase scores apply to the following word’s fundamental.

## Reproduction

Prepare the existing [studio pairs and the KSS, FLEURS and November 28 fixtures](../../voiced-pitch/broadcast-prosody/envelope-diagnostic/estimator/README.md), both current original listening deliveries, and stock TS 26.443. Run from the repository root in the scientific Python environment.

```sh
study=examples/dec01/direct-acoustics/transition-glottal/phase-continuity
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/inventory.py"
python -B "$study/calibrate.py" freeze
python -B "$study/calibrate.py" score
python -B "$study/build.py"
python -B "$study/stock.py"
```
