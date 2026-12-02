# Korean recognition of the neural-vocoder estimates

The vocoder yielded **one exact word out of 181** across 32 Korean readings by one speaker. Six of 31 wrong transcript rotations also yielded one word. On the two November 28 broadcast passages the independently received AM recognizer agreed on zero words and one word respectively. Rotating the second DRM hypothesis by half a passage retained its single word match. Neither registered lexical criterion passed. [Recognition protocol](protocol.md) · [Acoustic protocol and signal paths](../protocol.md)

## Known Korean readings

The clean source, full stock EVS decode, original IQ estimator and calibrated IQ estimator came from the earlier KSS readback. The two independent KSS transmission receipts use different identifiers for source filenames. Their 32 source waveforms, clocks, four delivered WAVs and complete recognized token streams all matched. The resampling and vocoder arms used the calibrated receiver estimate as input. The recognizer listened to each full 151.2-second recording without boundaries, target words or vocabulary prompts. The scorer compared 501 reference syllables from 32 source intervals totaling 125.312 seconds. [Prior KSS method and controls](../../kss-readback/scoring.md) · [Measured results by prompt and all 32 assignments](kss-result.json)

| Signal | Exact words / 181 | Syllable edits / 501 | Character error rate | Utterances with ≥3 consecutive matching syllables |
|---|---:|---:|---:|---:|
| Clean source | 55 | 176 | 35.1% | 30 |
| Complete stock EVS decode | 55 | 176 | 35.1% | 31 |
| Original IQ estimate | 1 | 476 | 95.0% | 1 |
| Calibrated IQ estimate | 0 | 477 | 95.2% | 2 |
| Calibrated estimate through sample-rate conversion | 0 | 477 | 95.2% | 2 |
| Calibrated estimate through Vocos | 1 | 474 | 94.6% | 2 |
| Complete stock decode through sample-rate conversion | 55 | 176 | 35.1% | 31 |
| Complete stock decode through Vocos | 54 | 191 | 38.1% | 32 |

Paired with either the calibrated estimate or the conversion-only control, Vocos saved three syllable edits and added one exact word. The 95% paired bootstrap interval for Vocos minus control was −16 to +10 edits and 0 to +3 words. The correct Vocos assignment took 474 edits compared with 502–529 across wrong rotations. Correct pairing preserves the relationship between prompt length and received speech duration, so that result alone does not establish word recovery. A separate implementation repeated all 96 true and wrong assignments for the three principal arms. Two fresh recognition runs returned the same KSS treatment tokens and times. [KSS scorer](kss.py) · [Receipt](kss-result.json)

Applying the same fixed vocoder to cleanly decoded Korean gave 54 exact words, compared with at most four on any wrong assignment. This positive control shows that the recognizer can recover words through this vocoder when the input already contains intelligible speech. The complete EVS decode was opened for vocoding only after forecasts from the IQ estimates had been sealed. [Positive control registration](positive.md) · [Results](positive-result.json)

## November 28 broadcast

The scorer used the published DRM intervals and the existing independent AM recognitions at the fixed offset of −5.26 seconds −326/12,800 seconds. The AM supplies automatic comparison strings of 74 and 72 syllables. Each table cell gives **syllable edits / exact words in order**. The within-passage test rotates the received DRM token midpoints by 9.5 seconds before comparison with the matching AM. [Broadcast counts, hashes and previous waveform identities](broadcast-result.json)

| Signal | DRM interval | Matching AM | Other passage’s AM | Half-shifted DRM vs matching AM |
|---|---|---:|---:|---:|
| Calibrated IQ estimate | 57–76 s | 72 / 0 | 68 / 1 | 68 / 0 |
| Conversion only | 57–76 s | 72 / 0 | 68 / 1 | 68 / 0 |
| Vocos | 57–76 s | 70 / 0 | 69 / 1 | 72 / 0 |
| Calibrated IQ estimate | 95–114 s | 67 / 0 | 71 / 1 | 67 / 0 |
| Conversion only | 95–114 s | 67 / 0 | 71 / 1 | 67 / 0 |
| Vocos | 95–114 s | 66 / 1 | 70 / 0 | 68 / 1 |

The received source, converted and vocoded tracks were frozen before evaluating their references. Each broadcast arm was recognized in a separate process in fixed passage order. Repeating all six recognitions gave identical tokens and timestamps. The matched Vocos comparisons did not outperform all wrong-time controls in both passages. These figures do not identify any broadcast words. [Broadcast scorer](broadcast.py)

## Reproduce

Use the original KSS work directories and the pinned optional Korean Vosk environment. Run the acoustic study’s forecast and stock render stages first. The example writes fresh token and score files in a new scratch directory and compares all three final score receipts. [Vosk environment](../../open-korean-recognition/README.md) · [Signal renderer](../render.py)

```sh
study=examples/dec01/direct-acoustics/neural-vocoder/recognition
trial=work/dec02-spectrum/neural-vocoder/recognition-replay
mkdir -p "$trial"
export PYTHONPATH=work/dec02-spectrum/open-speech/python
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$study/kss.py" recognize --tokens "$trial/kss.json"
python -B "$study/broadcast.py" recognize "$trial/radio.json"
python -B "$study/positive.py" recognize --tokens "$trial/stock.json"
python -B "$study/kss.py" score --tokens "$trial/kss.json" --broadcast-tokens "$trial/radio.json" --output "$trial/kss-result.json"
python -B "$study/broadcast.py" score "$trial/radio.json" "$trial/kss.json" "$trial/broadcast-result.json"
python -B "$study/positive.py" score --tokens "$trial/stock.json" --main-result "$trial/kss-result.json" --output "$trial/positive-result.json"
cmp "$trial/kss-result.json" "$study/kss-result.json"
cmp "$trial/broadcast-result.json" "$study/broadcast-result.json"
cmp "$trial/positive-result.json" "$study/positive-result.json"
```
