# Training a speech-envelope estimator on archived KCBS-2 speech

The station-trained model raised eSTOI from **0.3033 to 0.3117** and **0.2578 to 0.2712** on the two November 28 broadcast passages, measured against separately received full AM. All four transfer intervals improved. Against the independent lower-sideband demodulation the primary gains were 0.0094 and 0.0143. The roadmap criterion is 0.60. [First 19-second passage](auditions/nov28-57-76-station-speech.flac) · [Second passage](auditions/nov28-95-114-station-speech.flac) · [Each interval and both time controls](results.json)

| Held source | Signed-waveform result |
| --- | --- |
| Four further November 28 intervals | Duration-weighted gain of 0.0057 against full AM and 0.0058 against the lower sideband |
| KSS | Positive gains on 30 of 32 readings, median paired change +0.0208 |
| FLEURS | Positive gains on 24 of 24 readings, median paired change +0.0236 |
| Five previously unused KCBS archive excerpts | All five improved; median paired change +0.0469 |
| November 19 and 20 excerpts from separate days | 0.2898 to 0.3341 and 0.3402 to 0.3871 against the complete stock decoder |

The candidate beat both controls on both primary passages and on each of the five unused archive clips. On FLEURS, mean band-level error fell from 9.48 to 7.52 dB. On KSS it increased from 8.64 to 8.95 dB, although within-reading correlations after subtracting each band's mean were 0.327 on KSS and 0.612 on FLEURS, compared with −0.007 and −0.004 when predictions were rotated. All nine held candidate/control WAVs had zero rail crossings or newly filled gaps. [Held archive scores](station-results.json) · [Band-level timing and errors](held-levels.json) · [Frozen model and donor hashes](training.json)

Seven 24-second excerpts from the November 15, 2026 KCBS-2 archive supplied 168 seconds of speech for training. A fixed Korean Vosk screen required at least six distinct multisyllabic words with confidence ≥0.75 and activity in three of four quarters. The seven clips began between archive times 4,620 and 19,020 seconds. Each clip received equal training weight. Their speakers have no independent attribution. An eighth accepted clip fell inside a known sign-on clock and was excluded before fitting. Three other November 15 clips and one each from November 19 and 20 were held out. The two original IQ attachments were excluded throughout. [Source and selection rules](protocol.md) · [Sign-on exclusion](opening-guard.md) · [Speech-screen outcomes and source hashes](screen.json) · [November 15 archive](https://archive.org/details/kcbs2.2026-11-15)

The stock 3GPP encoder received the archive's 32 kHz mono PCM at 13.2 kbps with a superwideband maximum. Of the 8,400 training words, 7,849 actually signaled SWB and 551 signaled WB in one donor. Complete stock decoding supplied training targets. Masking every middle octet retained the 22 observed octets of a KCBS word. These drive the same fixed waveform estimator, protected contextual equalizer and pitch-synchronous synthesis used in the current IQ listener. On a previously published Seoul fixture, that route reproduced all 1,920,000 signed samples and the complete WAV hash. The station model uses physically observed word summaries and the signed carrier to generate fifteen low-frequency gains every 10 ms. Independent source audio is used for training and evaluation only. [Carrier check](carrier-check.json) · [Source preparation](prepare.py) · [Earlier Seoul estimator](../estimator/README.md) · [Prior KCTV and UN adaptation](../../../../north-korean-narration/README.md)

The held broadcast tests use the November 28 receiver waveform reconstructed from one raw IQ, the previously fixed native clock, six published intervals, independently demodulated lower-sideband speech and the full AM reference. Each candidate is scored alongside the ordinary receiver output, a half-record circular shift of its predicted active gains, and a filter trained with target curves shuffled separately within each archive donor. KSS and FLEURS are independently encoded IQ fixtures on separate speakers and source data. For the station-specific validation, the same fixed models predict signed speech for the five selected unused recordings. The clear source supplies intact EVS targets for these controlled validation clips. [Held forecast generator](freeze_station.py) · [Studio and broadcast evaluator](evaluate_station.py) · [Held station evaluator](station_validation.py)

Across 79 seconds of independently timed November 28 Korean speech, a blind lexical check still found zero verified words in the improved receiver. The AM reference alone yielded five distinct corroborated multisyllabic words, while displaced timings reached at most one. Labeled intact-EVS controls also yielded words. [Readback results and controls](readback/README.md)

## Receiver use

With the normal listening command, select the station-trained speech profile using the following option.

```sh
python scripts/listen_kcbs_iq.py recording.wav work/station-listening --station-speech
```

The receiver reads the same radio’s direct octets, endpoint frequency intervals and estimated voiced periods. A 393 KiB inference asset contains the seven trained arrays for the accepted model. Spectral analysis, local features and overlap-add synthesis run in blocks. A replay on KSS, FLEURS, the November 28 IQ, a separate November 27 recording and the original 6140 kHz recording reproduced all 38,310,400 independently predicted signed samples and retained all 7,925 silence positions. [Five production replays](runtime.json)

Each speech file has its own native clock and headroom gain. The report retains the prior harmonic waveform hash, peak and gain beside the delivered waveform hash, peak and gain. The only programme input is the supplied IQ. [Receiver module](../../../../../../../scripts/kcbs_station_speech.py) · [Inference weights](../../../../../../../models/kcbs-station-speech-v1.npz)

## Reproduction

Use the project environment with the previously prepared stock codec, signed speech graph, fixed Korean Vosk model, full November 15 M4A, verified November 19 and 20 MP4 ranges and the prior estimator's three held native projections. Each training or station-validation clip is prepared in its own temporary directory and removed after use. The held IQ renderer recomputes signed PCM in memory for verification.

```sh
study=examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=work/dec02-spectrum/open-speech/python
python -B "$study/screen.py"
python -B "$study/prepare.py"
python -B "$study/train_station.py"
python -B "$study/freeze_station.py"
python -B "$study/evaluate_station.py"
python -B "$study/station_validation.py"
python -B "$study/verify_runtime.py"
python -B "$study/pack_model.py" models/kcbs-station-speech-v1.npz
```

Expanding to 32 station excerpts totaling 768 seconds increased the first November 28 score to 0.3142 and reduced the second to 0.2701. The registered improvement criteria preserved the seven-excerpt production model. [Full training-size comparison and four new held station excerpts](expanded-corpus/README.md)
