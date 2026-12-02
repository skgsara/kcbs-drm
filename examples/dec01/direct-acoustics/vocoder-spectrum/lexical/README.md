# Korean words and acoustic transfer after spectral correction

Directly received EVS fields improved eSTOI on 32 different readings by the KSS training narrator. On the corrected IQ estimate, Korean recognition matched **1 of 181 words**, and the shuffled correction matched **2**. On two independently timed passages of the real November 28 broadcast, the corrected estimate matched **zero words** from the AM recognition. Neither lexical test passed. [Recognition registration](protocol.md) · [Estimator and acoustic registration](../protocol.md)

| Acoustic evaluation | Released | Uncorrected Vocos | Static correction | Received-field correction | Shuffled correction |
|---|---:|---:|---:|---:|---:|
| KSS, median eSTOI on 32 readings | 0.3972 | 0.3985 | 0.3972 | 0.4149 | 0.3769 |
| Seoul, median eSTOI on eight other voices | 0.3116 | 0.3125 | 0.3139 | 0.2987 | 0.2855 |

The corrected KSS median within-prompt gain was +0.0161 over the released estimator, +0.0158 over the static correction and +0.0388 over the shuffled correction. These prompts and source files were excluded from training, but the same narrator supplied one third of the donor weight. On eight separate Seoul speakers, the correction lost 0.0085 against the released estimator and 0.0082 against the static correction in median paired eSTOI. Seven of eight recordings fell outside the ±6 dB stock-relative RMS range. On the known broadcast grid the eSTOI values fell from 0.2613 and 0.2073 to 0.2579 and 0.2055. No KSS utterance, Seoul speaker or tested broadcast passage reached 0.60. [Acoustic results and level guards](../acoustic.json)

## 32 Korean readings

The pinned unprompted Korean recognizer processed each complete 151.2-second recording without word or sentence boundaries. The evaluation applied the original time bins and compared every transcript against the correct prompt and all 31 wrong cyclic assignments.

| Signal | Correct exact words / 181 | Syllable edits / 501 | Utterances with ≥3 consecutive matching syllables | Wrong rotations matching at least as many words |
|---|---:|---:|---:|---:|
| Clean source | 55 | 176 | 30 | 0 / 31 |
| Full stock EVS decode | 55 | 176 | 31 | 0 / 31 |
| Released IQ estimate | 0 | 477 | 2 | 31 / 31 |
| Uncorrected Vocos | 1 | 474 | 2 | 6 / 31 |
| Static correction | 1 | 474 | 2 | 4 / 31 |
| Received-field correction | 1 | 472 | 3 | 6 / 31 |
| Shuffled correction | 2 | 470 | 2 | 1 / 31 |

The received-field correction made five fewer edits than the shipped estimator. The 95% paired utterance interval for the change was −14 to +4 edits. Relative to the shuffled control, the correction made two additional edits and matched one fewer word. Its correct pairing had fewer character edits than every wrong assignment, but correct pairing also preserves the relation between utterance duration and the length of the expected text. A separate edit-distance and word-order implementation reproduced all 96 rotation comparisons and 96 matched utterance pairs for the new arms. [Per-utterance scores, every rotation and paired changes](kss-result.json)

## November 28 broadcast

Each cell gives **Hangul syllable edits / exact ordered words** against the AM recognition. The comparison uses the same two registered DRM intervals and the same independently received AM at the fixed −5.26 seconds −326/12,800 seconds offset. No manual broadcast transcript is available.

| Signal | Correct AM, 57–76 s | Correct AM, 95–114 s |
|---|---:|---:|
| Released IQ estimate | 72 / 0 | 67 / 0 |
| Uncorrected Vocos | 70 / 0 | 66 / 1 |
| Static correction | 71 / 0 | 67 / 0 |
| Received-field correction | 72 / 0 | 69 / 0 |
| Shuffled correction | 71 / 0 | 67 / 0 |

Pairing the corrected DRM recognition with the *other* passage’s AM gave 68 edits / 0 words and 72 / 1, respectively. Rotating DRM tokens halfway around each 19-second passage before pairing with the correct AM gave 73 / 0 and 69 / 0. The results supply no verified broadcast wording. [Full broadcast comparisons and waveform provenance](broadcast-result.json)

## Reproduce the recognition scores

First complete the donor fit and all forecast stages in the acoustic study. Reuse the original KSS readback, its independently labelled replay, the previous Vocos study and the pinned Korean Vosk environment. The following commands from the repository root save a new token seal for every arm before the two offline scorers run. Each recognizer worker receives one complete Korean track or the two registered intervals from one broadcast track. The live radio receiver never receives the Korean scripts or AM audio. [Prior environment and artifacts](../../neural-vocoder/recognition/README.md) · [Forecast model](../estimate.py)

```sh
study=examples/dec01/direct-acoustics/vocoder-spectrum/lexical
trial=work/dec02-spectrum/vocoder-spectrum/lexical-replay
mkdir -p "$trial"
export PYTHONPATH=work/dec02-spectrum/open-speech/python
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$study/readings.py" recognize --tokens "$trial/kss.json"
python -B "$study/broadcast.py" recognize "$trial/radio.json"
python -B "$study/readings.py" score --tokens "$trial/kss.json" --broadcast-tokens "$trial/radio.json" --output "$trial/kss-result.json"
python -B "$study/broadcast.py" score "$trial/radio.json" "$trial/kss.json" "$trial/broadcast-result.json"
cmp "$trial/kss-result.json" "$study/kss-result.json"
cmp "$trial/broadcast-result.json" "$study/broadcast-result.json"
```
