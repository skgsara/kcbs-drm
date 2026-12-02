# Open-vocabulary recognition after waveform training

On eight one-minute Korean interviews transmitted through independent RF fixtures, the calibrated receiver made **1,229 character edits for 1,308 annotated Hangul syllables**, a 93.96% error rate. The previous duration-trained model made 1,236 edits. Shuffling the waveform correction within each received mode gave 1,220 edits. The comparison does not establish a lexical gain from the correction. The same receiver improved eSTOI on all eight voices. [Character counts by speaker and condition](interviews.json) · [Waveform scores](../../waveform-speech-objective/level-calibration/README.md)

| Signal recognized | Character edits | Error rate |
|---|---:|---:|
| Original encoder input | 643 | 49.16% |
| Previous duration-trained receiver | 1,236 | 94.50% |
| Matched band-error training | 1,242 | 94.95% |
| Calibrated waveform-trained receiver | 1,229 | 93.96% |
| Within-mode shuffle of the correction | 1,220 | 93.27% |
| Waveform-trained recognition shifted by 30 s | 1,248 | 95.41% |

On November 28 at 6140 kHz, the waveform-trained broadcast output at the original donor gain required 72 edits against the matching AM recognition and 69 against the other AM passage at 57–76 seconds. At 95–114 seconds it required 65 against its own AM passage and 70 against the other. The matching passage was closer in one of two comparisons. These distances use two automatic recognitions of different radio signals. No broadcast transcript was supplied. [Broadcast result](broadcast.json) · [Timing, acoustic scores and gain of this playback](../../simulcast-validation/waveform-objective/README.md)

## Reproduce

Install the same local Korean Vosk model and Python bindings from the parent study and prepare the sealed calibrated WAVs and Seoul annotation archive. Run recognition before reference scoring. The scorer aligns whole utterances into two 30-second bins per interview and handles untranscribed regions with the same rules as the earlier study. Raw hypotheses remain in the working directory. The broadcast command recreates the previous recognition order because the recognizer's acoustic dithering consumes process-wide random state. Its two previous duration-model hypotheses and their edit distances reproduce exactly. [Protocol](protocol.md) · [Scoring and recognizer](lexical.py) · [Original recognizer and source information](../README.md)

```sh
study=examples/dec01/direct-acoustics/open-korean-recognition/waveform-objective
out=work/dec02-spectrum/open-speech
python -B "$study/lexical.py" recognize "$out/replay-eight-tokens.json"
python -B "$study/lexical.py" score "$out/replay-eight-tokens.json" "$out/replay-eight-scores.json"
python -B "$study/lexical.py" broadcast work/simulcast-validation/waveform-objective "$out/replay-broadcast-scores.json"
```
