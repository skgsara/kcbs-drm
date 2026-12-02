# Readback of two pitch-driven receiver waveforms

**Neither pitch treatment yielded a verified spoken word over the 79 seconds of November 28 broadcast tested.** Both readbacks used Korean Wav2Vec2 CTC and Vosk, independently and without prompts. The test covers DRM seconds 6–12, 38–51 and 54–114. The 60-second passage was recognized continuously. All treatment, rotated-pitch and untreated hypotheses were sealed before comparison with the independent AM and authored texts. [Registration](protocol.md) · [Hypothesis identities](hypothesis-seals.json)

| Receiver waveform | Timed receiver words, CTC / Vosk | Same-time AM Whisper matches, CTC / Vosk | Matches also corroborated on AM, CTC / Vosk | Strict occurrences |
| --- | ---: | ---: | ---: | ---: |
| Fixed pitch mix | 78 / 88 | 0 / 0 | 0 / 0 | 0 |
| Fixed pitch mix, rotated pitch | 85 / 76 | 0 / 0 | 0 / 0 | 0 |
| Studio-selected pitch mix | 64 / 84 | 0 / 0 | 0 / 0 | 0 |
| Studio-selected pitch mix, rotated pitch | 68 / 75 | 0 / 0 | 0 / 0 | 0 |

The table counts multisyllabic Hangul words. A strict match requires both independent receiver recognizers, both Whisper language modes on AM, and an additional Korean CTC or Vosk reading on AM within a common second. The rotated-pitch control retained the speech background. Each of 199 wrong-clock trials shifted the two receiver transcripts together within the existing panel boundaries. Both controls produced zero strict words for each treatment. A second implementation enumerated every possible same-word pair within one second. It found zero pairs for each receiver recognizer on every panel and pitch treatment. [Every test and time control](results.json) · [Independent enumeration](pair-audit.json)

On the unchanged contextual waveform, CTC / Vosk produced 0 / 0 same-time AM Whisper pairs, with 0 strict words. Across the 35 seconds newly covered by the continuous study, CTC / Vosk pairs were fixed pitch mix 0 / 0, studio-selected pitch mix 0 / 0. Across both treatments, 0 verified words were absent from the untreated control. [Untreated comparison](baseline-protocol.md) · [All intervals](results.json)

## Recognition controls

| Complete-EVS source | Utterances | Multisyllabic source words | CTC ordered matches, true / maximum wrong | Vosk ordered matches, true / maximum wrong | Distinct words shared in time by both recognizers and in the text |
| --- | ---: | ---: | ---: | ---: | ---: |
| KSS | 3 | 15 | 5 / 0 | 5 / 0 | 1 |
| FLEURS | 4 | 61 | 31 / 0 | 23 / 0 | 9 |

CTC recovered the known word **퍼센트가** on FLEURS prompt 1566. Vosk missed that word. On the AM recording, CTC corroborated four distinct words returned by both Whisper language modes and Vosk corroborated one other word, compared with at most one across 199 displacements. Requiring both CTC and Vosk on the AM yielded zero matches even at the correct time. The individual-recognizer comparisons on the receiver also yielded zero. [Control scores](results.json)

## Speech quality on the same AM reference

| Waveform | 6–12 s | 38–51 s | 54–114 s | 57–76 s | 95–114 s | Six-second tile range | Tiles at 0.60 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Untreated contextual waveform | 0.241 | 0.254 | 0.256 | 0.280 | 0.220 | 0.205–0.320 | 0 / 13 |
| Fixed pitch mix | 0.253 | 0.255 | 0.266 | 0.287 | 0.233 | 0.220–0.323 | 0 / 13 |
| Fixed pitch mix, rotated pitch | 0.221 | 0.226 | 0.226 | 0.254 | 0.189 | 0.164–0.298 | 0 / 13 |
| Studio-selected pitch mix | 0.276 | 0.282 | 0.291 | 0.313 | 0.262 | 0.245–0.337 | 0 / 13 |
| Studio-selected pitch mix, rotated pitch | 0.219 | 0.219 | 0.214 | 0.240 | 0.179 | 0.146–0.285 | 0 / 13 |

These are extended STOI scores against the carrier-synchronous sideband-weighted AM on its frozen clock. The 13 complete tiles cover 78 of the 79 seconds. The two 19-second passages lie inside the 60-second passage. The original pitch study independently scored the same receiver waveforms against the envelope-demodulated AM, which gives different values. [Sideband scores and wrong-time controls](quality.json) · [Registration](quality-protocol.md) · [Prior AM sideband checks](../README.md)

## Reproduction

Run from the repository root with the assets and Korean model packages from the continuous study. The raw recognizer words and frame times stay under `work/dec02-spectrum/multilingual-radio/continuous/voiced-recheck`. The published seals identify both complete raw files and the signed 16 kHz input to each recognizer by SHA-256. [Parent study and model setup](../reproduce.md)

```sh
study=examples/dec01/direct-acoustics/korean-ctc/multilingual-radio/continuous/voiced-recheck
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/recognize.py" voiced
python -B "$study/recognize.py" selected
python -B "$study/baseline.py"
python -B "$study/compare.py"
python -B "$study/quality.py"
python -B "$study/verify_pairs.py"
```
