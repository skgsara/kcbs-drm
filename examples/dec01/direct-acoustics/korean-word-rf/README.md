# Which of five known Korean words can be distinguished from IQ?

Across 386 word tokens from 16 previously unseen speakers, an IQ-based classifier identified the annotated word with **50.8% balanced accuracy**. Chance was 20%. The observed mode octets alone yielded **49.4%**. This test supplies the word boundaries and a vocabulary of five items from spontaneous Seoul interviews. It measures what the received codec fields reveal once those two pieces of information are available. [Registered protocol](protocol.md) · [Measurements and confusion matrices](result.json)

| Input to the classifier | Five-class balanced accuracy | 95% speaker-bootstrap interval | Matched original durations, 115 words |
| --- | ---: | ---: | ---: |
| Ordered directly observed EVS features | 50.8% | 46.9–55.2% | 47.8% |
| Exact received mode octets | 49.4% | 43.3–56.1% | 45.2% |
| Received features with frame order shuffled | 37.5% | 33.5–41.8% | 36.8% |
| Original duration in complete frames, supplied offline | 27.4% | 23.5–31.6% | 20.0% |
| Original PCM spectrum, supplied offline | 83.3% | 77.4–88.2% | 76.5% |

Each IQ trial contains six 20 ms EVS frames in their original order, sampled at even intervals within a single annotated word. The receiver has equal time for every trial. The duration-matched column also equalizes the distribution of the word's *original* length among classes. The blind classifier reads each block of six received frames independently. [Trial preparation](prepare_words.py) · [Blind receiver](classify_words.py)

| Orthographic word | Approximate English meaning in isolation | Tokens | Correct from received features |
| --- | --- | ---: | ---: |
| 네 | yes | 112 | 60.7% |
| 많이 | a lot | 75 | 61.3% |
| 그 | that | 68 | 47.1% |
| 뭐 | what | 68 | 50.0% |
| 어 | uh | 63 | 34.9% |

The ordered direct features gained 13.3 percentage points over shuffling their six frames (95% interval 9.5–17.0). The difference against the mode-only classifier was 1.4 points (−2.8 to +5.0), below the ten-point target. Direct features beat mode in one of the two disjoint speaker folds. The RF result therefore supports five-way discrimination and a role for frame order. It leaves the incremental acoustic information in later payload bytes uncertain for these words.

The class vocabulary was fixed from transcript frequencies before model fitting. Only the Hangul `pWord.ortho.` tier supplied target labels and original boundaries. Each eight-speaker group was tested twice with a different trial permutation and independent filler. Across four IQ recordings the native receiver matched all **101,904 lexical octets**, plus 1,056 octets in fixed padding trials. Each blind decision was reproduced exactly after the trial order was reversed offline. The 17 chronology shuffles and the duration and PCM comparisons use the same speaker disjointness as the primary classifier. [Independent verification](evaluate_words.py)

On the same 386 tokens, a classifier trained on clean waveforms identified 29.5% of the word labels from IQ-derived audio after synthesis. The ordered estimates reached median 0.229 eSTOI across 64 continuous minutes of authored IQ. [Waveform assay and listening sample](waveform/README.md)

## Reproduce

Use the 16 prepared interviews from Yun et al., *The Korean Corpus of Spontaneous Speech* (CC BY-NC 2.0), the existing file-only EF0201 modulator, and the project's finite-input Dream receiver. Use the scripts below from the repository root in the project Python environment. Every classifier invocation takes a single IQ recording and a frozen model. [Corpus preparation, attribution and exact source files](../vowel-korean/README.md) · [File-only modulator preparation](../vowel-rf/README.md)

```sh
d=examples/dec01/direct-acoustics/korean-word-rf
w=work/korean-word-replay
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python -B "$d/prepare_words.py" "$w/tokens"
for fold in 0 1; do
  python -B "$d/send_fit.py" "$w/tokens" "$fold" "$w/model-$fold.npz"
  for variant in 0 1; do
    i="$fold$variant"
    python -B "$d/send_fit.py" "$w/tokens" "$fold" "$w/tx-$i" --transmit "$variant"
    python -B "$d/classify_words.py" "$w/tx-$i/challenge.wav" "$w/model-$fold.npz" "$w/rx-$i"
  done
done
python -B "$d/evaluate_words.py" "$w" "$w/result.json"
cmp "$d/result.json" "$w/result.json"
```
