# Pitch-synchronous speech with the bundled receiver models

`--bundled-pitch` produces the pitch-synchronous speech estimate from a single IQ recording using the models in the repository. It requires no acoustic graph or ONNX runtime. On the two primary November 28 passages this profile scored **0.3004 and 0.2558 eSTOI**, compared with **0.2613 and 0.2073** from the original bundled profile. The default graph-assisted receiver scored 0.3033 and 0.2578. The roadmap threshold is 0.60. [Listen to 57–76 s](nov28-57-76-bundled-harmonic.flac) · [Listen to 95–114 s](nov28-95-114-bundled-harmonic.flac) · [All comparisons](results.json)

```sh
python scripts/listen_kcbs_iq.py recording.wav work/listen-bundled --bundled-pitch
```

The receiver applies the fixed 80–4,000 Hz harmonic synthesis on words carrying the applicable VOICED fields or an unambiguous late GENERIC pitch. On the 12 kHz 6140 kHz CF32, the receiver recovered 14,840 words (296.8 s) and applied this treatment to 3,150 of them. The full output contains 9,497,600 signed mono samples at 32 kHz. The earlier bundled waveform remains available in the radio output and the new listening report records its hash. On this recording the new headroom factor was 0.4744 and the candidate RMS was −29.93 dBFS. The original bundled RMS was −23.14 dBFS and the graph-assisted output measured −26.91 dBFS. [Whole-waveform hashes and gains](forecasts.json)

A fresh installation containing all 115 files in the published runtime manifest, finite-input Dream and one original CF32 reproduced the entire signed WAV and both listening excerpts. All staged files matched the published manifest. The process was denied access to the source checkout, the original stage contained no graph, and it completed with zero attempted imports of either ONNX package. The original IQ supplied all 3,600,000 input sample pairs. [Isolated command and signed delivery receipt](isolated.json) · [Repeating the isolated check](verify_rx.py)

| November 28 DRM time | Original bundled | Bundled pitch | Pitch rotated in time | Default graph + pitch |
| --- | ---: | ---: | ---: | ---: |
| 57–76 s | 0.2613 | 0.3004 | 0.2236 | 0.3033 |
| 95–114 s | 0.2073 | 0.2558 | 0.1691 | 0.2578 |
| 6–12 s | 0.2193 | 0.2623 | 0.2072 | 0.2703 |
| 38–51 s | 0.2350 | 0.2719 | 0.1991 | 0.2798 |
| 54–57 s | 0.2642 | 0.3008 | 0.2228 | 0.3109 |
| 76–95 s | 0.2381 | 0.2818 | 0.1984 | 0.2887 |

These scores use the independently timed full 6100 kHz AM reference. On the lower sideband the two main passages improved from 0.2652 and 0.2122 to 0.3019 and 0.2586. Moving the reference five seconds later yielded 0.0086 and −0.0054. All four additional passages improved on both references; the duration-weighted eSTOI gain was 0.0409 on full AM and 0.0381 on the lower sideband. The AM and stock speech enter scoring only. [Predeclared test design](protocol.md) · [Scorer and timing controls](score_bundled.py)

All eight Seoul studio minutes improved. The paired median gains on previously held Korean readings were **0.0807 eSTOI** for KSS (32/32 improved) and **0.0176** for FLEURS (23/24 improved). None of those readings reached 0.60. These scores measure estimated speech; no complete 33-octet air word was verified on the broadcast input. The harmonic synthesis preserves the timing of missing words and applies one whole-file headroom gain. The baseline, ordered treatment and rotated control were separately hashed before scoring.

On all 79 seconds with independent analogue timing, blind Korean CTC and Vosk returned 57 and 73 multisyllabic tokens from the new signed output. Neither reader matched a same-time word on AM. Both readers still emitted words on phase-scrambled noise. [Blind readback and controls](readback/README.md)

A subsequent graph-free transfer of the fixed station correction scored 0.3067 and 0.2692 on the two primary intervals. [Transfer scores and signed listening excerpts](station-transfer/README.md)

## Reproduction

Prepare the [native speech and pitch fixtures](../README.md) and the [frozen studio pairs](../envelope-diagnostic/estimator/README.md). From the repository root, run the following in the scientific Python environment. The isolated receiver stages its release files and the original CF32 separately from the comparison fixtures.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/bundled-harmonics
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$study/freeze.py"
python -B "$study/score_bundled.py"
python -B "$study/verify_rx.py" work/dec02-spectrum/simulcast-validation/6140-12k.cf32 \
  work/dream-clear-control/dream work/bundled-pitch-isolated.json
```
