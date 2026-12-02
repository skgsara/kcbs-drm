# How much Korean word identity survives waveform reconstruction?

A classifier trained on clean Korean speech identified five known words with **29.5% balanced accuracy** from the reconstructed waveform. It scored 83.3% on the original recordings and 16.4% when the reconstructed audio was shifted by 20 seconds. The classifier had the manual word boundaries in every comparison. Its word decisions provide an acoustic proxy for intelligibility. [Registered assay](protocol.md) · [Results, word confusions and waveform hashes](result.json)

| Waveform or control | Five-choice balanced accuracy | 95% speaker-bootstrap interval | 115 duration-matched words |
| --- | ---: | ---: | ---: |
| Clean original waveform | 83.3% | 77.4–88.2% | 76.5% |
| Waveform reconstructed from IQ, ordered pulse carrier | 29.5% | 25.3–34.4% | 29.6% |
| Same waveform shifted by 20 s | 16.4% | 12.9–20.8% | 15.7% |
| Same IQ spectrum with noise phase | 28.5% | 24.1–32.9% | 29.6% |
| Noise-phase waveform shifted by 20 s | 15.6% | 12.5–20.0% | 15.7% |
| Original duration supplied offline | 27.4% | 23.5–31.6% | 20.0% |

The ordered waveform gained 13.1 percentage points over its shifted control (95% interval 8.3–18.2). Its 2.1-point advantage over duration alone had a confidence interval of −2.8 to +7.2. It fell short of the registered 40% lexical criterion. On the same 386 tokens, the earlier classifier trained directly on received codec features scored 50.8%. The clean-trained waveform classifier favored 그 and identified only 8% of 많이 tokens after reconstruction. These results apply to the specified five-word vocabulary. [Direct word-feature classification and source attribution](../README.md)

All **64 minutes** came through the file-only DRM receiver. Each of the 16 continuous, uncut four-minute transmissions used a separate single IQ file. The receiver recovered **192,000 EVS word projections**, matching all **4,224,000** expected direct octets. The acoustic model was frozen from English donors. The receiver produced both 32 kHz waveforms for each interview before the scoring process loaded its transcript, word boundaries or reference audio. The word classifier used six spectral observations per token and training speakers disjoint from the test speaker. [IQ source and receiver driver](run.py) · [English donor provenance](../../partial-speech-rf/model.json)

Across the full interviews, the ordered reconstruction's **median eSTOI was 0.229**, ranging from 0.175 to 0.266. With noise phase the median was 0.203, ranging from 0.156 to 0.241. Each comparison used the full four-minute, normal-delay stock decode and includes pauses and speech outside the scored word intervals. All 16 ordered scores fell below the 0.60 roadmap criterion. [Scoring implementation](score_wave.py)

An independent check parsed the original TextGrids, compared all 38,400 recovered packet bodies with the transmitters, and rederived all six word confusion matrices using a separate classifier implementation. It also matched every sample in the five-word illustration. [Independent verifier](check_wave.py) · [Verification receipt](independent-review.json)

## Replay and listening sample

Prepare the 16 Seoul recordings and word tokens from the parent study, the frozen English-only speech-synthesis model and the file-only transmitter. The Seoul Corpus was published by Yun et al. under CC BY-NC 2.0. The published speech training materials have separate attribution. [Seoul sources and word preparation](../README.md) · [Synthesizer model and dependencies](../../partial-speech-rf/README.md)

Use a fresh work directory and the project Python environment. The scorer creates a 3.4-second, mono float WAV containing five IQ-derived excerpts, in the order 네, 많이, 그, 뭐, 어. Each example has the median or nearest-to-median original duration in its word class. Selection is independent of the classifier's outcome. The result file records the source and exact sample span of each excerpt.

```sh
d=examples/dec01/direct-acoustics/korean-word-rf/waveform
w=work/korean-word-waveform-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python -B "$d/run.py" "$w" work/partial-speech-rf-replay/model.npz
python -B "$d/score_wave.py" "$w" work/korean-word-replay/tokens "$w/result.json" "$w/five-words.wav"
cmp "$d/result.json" "$w/result.json"
python -B "$d/check_wave.py" . "$w" "$w/review.json"
cmp "$d/independent-review.json" "$w/review.json"
```
