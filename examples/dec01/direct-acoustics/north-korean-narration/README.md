# Northern broadcast narration as a training source

This study tests whether older Korean Central Television narration can improve the protected speech waveform reconstructed from a 2026 KCBS broadcast. The candidate adjusts five frequency bands using acoustic levels in the existing speech estimate and the 22 observed EVS octets on each 20 ms word. The stock reference decoder and AM recording are used for evaluation. [Prospective source and quality criteria](protocol.md) · [Frozen estimator and selection methods](methods.md)

## Measured acoustic quality

The registered test failed. On both real passages the northern adaptation slightly increased eSTOI against independently received AM audio. The mean gain was +0.00196, below the registered +0.005, and the shuffled control scored higher than the candidate in the first passage. The programme still falls far below the roadmap speech criterion of 0.60. The single-command receiver continues to use its previously validated protected speech model. [Primary acoustic results and controls](results.json) · [Frozen forecasts](forecasts.json)

| Held-out source and reference | Assessed time | Protected baseline | Northern adaptation |
| --- | ---: | ---: | ---: |
| November 28 broadcast, AM at 57–76 s | 19 s | 0.27032 | 0.27054 |
| November 28 broadcast, AM at 95–114 s | 19 s | 0.21459 | 0.21829 |
| 2018 New Year address, stock | 48 s | 0.24003 | 0.23752 |
| 2020 weather, stock, source-disjoint only | 96 s | 0.34975 | 0.35130 |
| 2021 snowfall, stock, source-disjoint only | 24 s | 0.21780 | 0.22047 |

The 2018 address also fell from 0.23704 to 0.23495 against the original source. Weather rose from 0.34441 to 0.34537 and snowfall rose from 0.21679 to 0.21863 against their originals. All six programmes naturally selected the broadcaster's superwideband mode in all 4,800 frames each. Full stock decoding scored 0.892 on the address, 0.911 on the weather and 0.830 on the snowfall against the original source excerpts. The candidate stayed within 1.71 dB of baseline RMS and produced zero PCM rail samples on all four primary forecast streams. A separate run starting from the original 6140 kHz CF32 IQ recreated all 9,497,600 signed candidate samples (296.8 s) byte for byte. [Raw IQ replay receipt](broadcast-replay.json) · [Stock ceilings and signed replay check](verified.json)

Thirty-two training blocks (256 seconds) met the registered speech-activity and source-language checks. The archived address had six eligible blocks and all six passed the anonymous overlap cutoff. All twelve weather blocks passed the activity criterion, but every one exceeded the 0.40 maximum donor-similarity cutoff (0.460–0.545). That result prevents a two-independent-voice pass. The independent-source weather result is descriptive. Only three of the twelve snowfall blocks qualified as speech. Background music can coexist with detected speech. [Activity and overlap measurements](screening.json)

The same correction lowered eSTOI on each of eight external Seoul test speakers using precisely the same protected baseline and their independent 60-second authored transmissions. The median paired change was −0.00329 against stock (95% speaker-bootstrap interval −0.00735 to −0.00179), and −0.00358 against original source (−0.00721 to −0.00182). [Secondary cohort registration](cross-dialect.md) · [Eight-speaker results](seoul-results.json) · [Secondary forecasts](seoul-forecasts.json)

## A second independently attributed northern voice

A separately registered test held all northern model weights fixed and used the United Nations' original-language floor recording of Ri Yong Ho's September 23, 2017 address. This is podium speech by a North Korean speaker in a different recording environment. The authored IQ receiver recovered all 4,800 words. Seven of twelve 8-second blocks met the fixed activity and donor-voice separation checks, giving 56 seconds of evaluated audio. Two otherwise speech-eligible blocks exceeded the 0.40 similarity cutoff.

Stock-reference eSTOI increased from **0.24243 to 0.24618** (static 0.24345, shuffled 0.24549). Original-source eSTOI increased from 0.20490 to 0.20714. The candidate exceeded both controls on this speaker and fell short of the separately registered +0.010 improvement. Together with the 2018 address decline, the two source-attributed voices show inconsistent transfer. [Registration and public source](independent-address/protocol.md) · [Frozen independent forecast](independent-address/forecasts.json) · [Result and all block comparisons](independent-address/results.json)

## Archive material and test separation

| Programme | Archive date | Role |
| --- | --- | --- |
| [Moving into flats](https://archive.org/details/youtube-zlSjdaezcIQ) | April 18, 2017 | Training |
| [Trolley bus factory](https://archive.org/details/youtube-CVdZOVIsEEs) | February 2, 2018 | Training |
| [Amusement facilities](https://archive.org/details/youtube-rF2enjc4vDk) | May 2, 2016 | Training |
| [New Year address](https://archive.org/details/youtube-nDoUNvK0i2w) | January 1, 2018 | Primary held-out speaker |
| [Weather presenter](https://archive.org/details/new-weather-girl-in-kctv-weather-forecast) | 2020 | Primary held-out presenter |
| [Snowfall report](https://archive.org/details/youtube-cGlKsP4xFtI) | November 22, 2021 | Additional held-out programme |

The Internet Archive records these as KCTV material archived by third parties. It provides a checksum for each selected media file. The repository stores numerical receipts, selection code and source links. Downloads stay in the ignored work directory. We selected one 96-second excerpt from each original before measuring output quality. All three held-out programmes were separately encoded with stock EVS, packetized with independent random filler, transmitted as authored EF0201 IQ and received by native Dream. Every held-out reception recovered all 4,800 complete projected words. [Source and RF receipts](sources.json)

## Reproduction

Use the numerical project environment, finite-input Dream, the stock floating EVS encoder and decoder built as in the previous speech studies, and the prepared layer-nine speech graph. This research check also uses FFmpeg, Silero VAD v5.1.2, the fixed WeSpeaker VoxCeleb ONNX, and Vosk with the public Korean small v0.22 model. The activity and anonymous voice-overlap checks operate exclusively on the archived source for partitioning. Neither Vosk nor WeSpeaker operates on the receiver waveform. [Receiver and acoustic graph setup](../../../receiver-control/programme-listening/README.md) · [Existing Vosk setup](../korean-readback/README.md) · [Verified Vosk registry](speech-screen-model.json)

Use a fresh study work directory at `work/dec02-spectrum/north-korean-narration/`. Run from the repository root. The CF32 listening replay in `work/dec02-spectrum/programme-listening/expanded/cf32` supplies the already verified full 2026 baseline for the common forecast. The protected baseline is identical to the preceding broadcast measurement. The standalone replay below starts again from the original raw IQ.

```sh
s=examples/dec01/direct-acoustics/north-korean-narration
python "$s/fetch.py"
python "$s/prepare.py"
python "$s/screen.py"
python "$s/baseline.py"
python "$s/model.py"
python "$s/score.py"
python "$s/cross_dialect.py"
python "$s/replay_iq.py" 6140-12k.cf32 work/dec02-spectrum/north-korean-narration/replay \
  --sample-rate 12000 --weights work/dec02-spectrum/north-korean-narration/weights.npz
python "$s/verify.py"
python "$s/independent-address/check.py"
```
