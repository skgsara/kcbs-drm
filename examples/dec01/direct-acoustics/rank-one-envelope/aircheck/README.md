# Domestic Korean radio speech through a known transmitter

Four contiguous 24-second excerpts of archived KCBS radio were transmitted independently using the file-only EF0201 fixture. The strongest original-source speech evidence came from two different days recorded on 819 kHz in Pyongyang. Dream recovered **all 105,600 visible EVS octets**, 22 per 20 ms frame. Each fresh reception yielded 768,000 signed 32 kHz samples from the ordinary protected speech renderer. The separately stored stock control contains the unmodified 3GPP decoder output for the same source. [Transmitter and receiver hashes](transmissions.json)

| Archive source | Original file seconds | YAMNet speech seconds | Silero speech seconds | Confident source Vosk tokens | 99% of original AC power below |
| --- | ---: | ---: | ---: | ---: | ---: |
| 819 kHz, October 8, 2013 | 720–744 | 23.04 | 21.38 | 43 | 2,141 Hz |
| 819 kHz, October 9, 2013 | 780–804 | 23.04 | 21.79 | 37 | 2,031 Hz |
| 6140 kHz hourly ID, uploaded October 2022 | 66–90 | 17.28 | 10.59 | 18 | 5,344 Hz |
| 3205 kHz, October 4, 2022 | 106.8–130.8 | 18.72 | 5.41 | 6 | 5,750 Hz |

The first two full excerpts begin at approximately 20:00 and 06:00 local time from the uploader's stated recording starts. The 2022 MP3s are Mark Fahey’s receiver audio, with reported DRM lock dropouts. The contemporaneous October 4 recording on the other frequency, 6140 kHz, yielded zero qualifying windows. Recognizer counts describe the original source screening and carry no asserted wording. The two detector columns count different frame grids. The source power quantile includes any noise the original receiver captured. [Source-only selections, including failures](source-selection.json) · [2013 provenance](https://www.behindthecurtain-northkorea.com/audio-koreancentralbroadcatingstation) · [2022 file inventory](https://archive.org/metadata/6140-dprk-drm)

An earlier registered search tested the post-pip regions of the Williams 2010 and Reiff 2016 domestic sign-ons. None of 220 and 368 candidate windows, respectively, met the complete duration, VAD and corroboration requirements. Reiff documented spoken announcements, but his source gave at most 0.128 Silero-positive seconds in a 24-second candidate. The two separately registered 2013 dates supplied stronger evidence for contiguous announcer speech. [First registration](protocol.md) · [Second registration](second-protocol.md)

The original broadcasts provide an authentic acoustic source. The 22-octet emission, RF file and received test waveforms were all created in this experiment. The 2022 archive supplies MP3 listening audio. Its receiver’s original IQ is unavailable in the public item. Only hashes, source timings and scripts are distributed here. The 2013 source publisher describes conditions for reuse. [Archive reuse guidance](https://www.behindthecurtain-northkorea.com/onlineresources)

The rank-one envelope correction scored below the protected waveform on all four excerpts. In table order, whole-excerpt eSTOI changed from 0.13712 to 0.13698, 0.21456 to 0.21193, 0.05025 to 0.04895 and 0.05378 to 0.05322. The independent check used the stock decoder as the reference and preserved the original sample clock. All scores remain below the roadmap’s 0.60 speech criterion. [Independent quality check](quality-check.json)

## Reproduction

The research scripts expect the existing finite Dream, EF0201 transmitter, stock EVS tools, pinned Korean Vosk and Silero models, and the production protected-speech graph. The secondary detector uses Google's MediaPipe YAMNet float32 release 1, SHA-256 `4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf`, and `ai-edge-litert==1.4.0`. Use fresh output directories under the study's work root for transmissions. The 2013 sources are hashed 32 MiB HTTP prefixes beginning at byte zero. The selected windows are fully represented and were decoded on their original file clocks. [MediaPipe audio classifier](https://ai.google.dev/edge/mediapipe/solutions/audio/audio_classifier) · [Source files and retrieval](fetch_domestic.py)

```bash
study=examples/dec01/direct-acoustics/rank-one-envelope/aircheck
out=work/dec02-spectrum/rank-one-envelope/aircheck
mkdir -p "$out/secondary-deps"
/workspace/.venv/bin/python -m pip install --no-deps --target "$out/secondary-deps/py" ai-edge-litert==1.4.0
curl -fLsS https://storage.googleapis.com/mediapipe-models/audio_classifier/yamnet/float32/1/yamnet.tflite -o "$out/secondary-deps/yamnet.tflite"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
/workspace/.venv/bin/python -B "$study/source_screen.py"
/workspace/.venv/bin/python -B "$study/fetch_domestic.py"
/workspace/.venv/bin/python -B "$study/second_screen.py"
/workspace/.venv/bin/python -B "$study/transmit_domestic.py"
```
