# Open-vocabulary Korean recognition of IQ-derived playback

An offline Korean recognizer made **2,671 character edits for 2,836 annotated Hangul syllables** on the delivered PCM16, a **94.2% character error rate**. It made 1,356 edits (47.8%) on the same clean recordings. The four fully held-out interviews span 16 minutes. The recognizer received the continuous waveforms without a vocabulary prompt, transcripts or supplied word boundaries. [Registered comparison](protocol.md) · [Measured counts and file hashes](result.json)

| Waveform | Recognized syllables in scored regions | Character edits | Character error rate |
|---|---:|---:|---:|
| Clean encoder input | 2,471 | 1,356 | 47.8% |
| Calibrated IQ estimate, delivered PCM16 | 1,687 | 2,671 | 94.2% |
| Earlier IQ estimate | 1,383 | 2,694 | 95.0% |
| Calibrated recognition times rotated by two minutes | 948 | 2,732 | 96.3% |

The scorer compares Unicode Hangul syllables in eight consecutive fixed 30-second bins per speaker. It excludes marked interviewer, private-information and noise intervals where the manual word tier supplies no text. This leaves 535.44 seconds including silence. Rotating the token times also changes how many recognized characters fall in excluded intervals. Two fresh recognizer runs produced identical tokens and timestamps across every arm. An independent line-oriented TextGrid reader and bit-vector edit-distance implementation reproduced every bin and all four totals. [Corpus, annotations and license](../vowel-korean/README.md) · [Five-word test with supplied boundaries](../intelligibility-training/held-out-words/README.md)

On the actual November 28 DRM broadcast, the recognizer yielded 75 and 72 characters on the two previously confirmed 19-second intervals. The separately received AM yielded 74 and 72. Matching those strings required 73 and 70 character edits. Swapping the AM intervals required 74 and 72 edits. The close acoustic timing already established on these passages did not give usable open-vocabulary transcription. The AM recognizer output has no manual ground truth. [Independent broadcast timing and waveform scores](../simulcast-validation/pulse-envelope/README.md) · [Second interval and boundary controls](../simulcast-validation/extended/README.md)

## Reproduce

Use the four held-out authored IQ replays, the predecessor's WAVs, the original Seoul PCM and annotation archive, and the paired November 28 receiver outputs described in the linked studies. `recognize.py` processes the waveforms before `score.py` reads annotations. Only the aggregate scorer output is tracked. Install the optional recognizer in a study directory with the project Python, and use the exact public Korean model archive whose SHA-256 is `eea36124087fed26c59996a4761519458e3bd185e8ea9d9865ad8760c4a1d989`. [Vosk models and publication](https://alphacephei.com/vosk/models) · [Korean model archive](https://alphacephei.com/vosk/models/vosk-model-small-ko-0.22.zip)

```sh
w=work/dec02-spectrum/open-speech
d=examples/dec01/direct-acoustics/open-korean-recognition
mkdir -p "$w"
python -m pip install --target "$w/python" vosk==0.3.45
curl -fL https://alphacephei.com/vosk/models/vosk-model-small-ko-0.22.zip -o "$w/vosk-model-small-ko-0.22.zip"
unzip -q "$w/vosk-model-small-ko-0.22.zip" -d "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PYTHONPATH="$w/python" python -B "$d/recognize.py" "$w/vosk-model-small-ko-0.22" "$w/new-tokens.json"
python -B "$d/score.py" "$w/new-tokens.json" "$w/new-score.json"
cmp "$w/new-score.json" "$d/result.json"
```
