# Choosing the music or speech waveform from directly received mode families

A mode-only rule preserved the measured specialist quality on the existing music and speech broadcast passages, but it frequently chose the wrong profile on an 88.8-second authored programme with real changes of content. It detected only **two of seven** scheduled changes within one second. The mixed-IQ criterion failed, and this rule is an experiment. [Registration](protocol.md) · [Mixed programme results](mixed-result.json) · [Original A1 and RF controls](references.json)

Each 20 ms word contributes one vote from its directly observed EVS first octet. A 41-word window selects music when at least 40% of votes are HQ or TCX. A short five-word filter and sample interpolation crossfade the two frozen PCM estimates. The lookahead is at most 460 ms and runs restart at reception gaps. The classifier sees no annotation, audio reference, estimated waveform energy or source name.

## Continuous mixed IQ

Four unseen Korean interview speakers alternated with four independent recordings of drums and bass, choir, solo trumpet and a five-instrument arrangement. A single stock EVS encoder processed all 88.8 seconds, preserving continuous state at all seven content changes. Two authored IQs used independently randomized unobserved octets. Their separate native receivers recovered the same 4,440 projected words. The two speech WAVs, music WAVs, automatic mixtures and weights matched byte-for-byte before stock scoring. [Authored sources and timing](controls-protocol.md)

| Content | Correct routing at least 0.5 s inside each segment | Median change in the correct specialist's metric |
| --- | ---: | ---: |
| Speech | 42.82% | 0.00471 lower eSTOI |
| Music | 68.15% | 0.185 dB higher spectral distance |

The rule entered the required new profile 0.90 s after the change at 20.4 s, and 0.10 s after the change at 34.8 s. It missed the other five and made 23 additional changes. It selected music on 23.1% of the choir interior, raising music spectral distance by 1.984 dB. On speaker s40 it selected speech on 17.1% of the interior and lost 0.0422 eSTOI. The registered quality limits used median losses, while the separate routing and transition requirements exposed these failures.

## Original recordings

The automatic mixture used music on all 600 November 27 benchmark words and reproduced 10.041 dB on both independently received IQs. On the fixed November 28 speech windows it scored 0.2613 and 0.2119 eSTOI, compared with 0.2613 and 0.2073 for speech alone. All seven A1 comparisons used source-excluded specialist folds. Their median deterioration was below the registered limits in both content classes. The pure-source quality checks passed, while the source classification on the independent mixed transmission missed the integration requirement.

The two broadcast speech windows remain below 0.60 eSTOI, and the 12-second music comparison is above the 3.516 dB roadmap target. Programme type, verified broadcast words and the number of complete EVS payloads are separate questions. [Source-excluded evaluation](reference-protocol.md)

A separately registered source-trained classifier was then evaluated with four different music recordings and four different Korean speakers. [Follow-up trial](source-trained/README.md)

## Reproduction

The previous validated specialist archives and the original A1, Seoul, November 27 and November 28 data supply the pinned source inputs. The following commands use the registered default work directories. Repeat builds should use fresh output locations where existing receipts are protected.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
study=examples/dec01/direct-acoustics/programme-selection
python -B "$study/controls_prepare.py" fetch
python -B "$study/controls_prepare.py" prepare
python -B "$study/controls_receive.py"
python -B "$study/controls_reference.py"
python -B "$study/evaluate_control.py"
python -B "$study/evaluate_reference.py" prepare
python -B "$study/evaluate_reference.py" score
```

The authored build, both complete transmissions, their received projections, the six forecast arrays, and the final stock reference reproduced byte-for-byte. [Repeat audit](controls-replay.json)
