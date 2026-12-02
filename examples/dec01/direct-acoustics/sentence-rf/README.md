# Can the receiver tell two natural English sentences apart?

The received mode pattern identified **311 of 384 spoken sentences (81.0%)** in a two-choice test. A classifier given all 22 received octets identified **300 (78.1%)**. The two choices were “Kids are talking by the door” and “Dogs are sitting by the door.” All 24 actors were held out from their respective models. These results measure identification between two known scripts in a file-only DRM transmission. [Protocol](protocol.md) · [Measurements and RF receipts](result.json)

| Classifier input | Correct utterances | Actor-bootstrap 95% interval | Matched actor/emotion pairs correctly assigned |
| --- | ---: | ---: | ---: |
| Full received features | 78.1% | 74.2–82.0% | 87.0% |
| Exact received mode over time and active span | 81.0% | 76.6–85.2% | 90.1% |
| Received active span and onset | 50.5% | 46.9–54.2% | 48.4% |
| Full features with payload timing shuffled within mode | 72.7% | 69.9–75.4% | 82.1% |
| Original uncropped duration, supplied offline | 54.9% | 51.3–58.9% | 59.1% |
| Clean stock-PCM spectrum, supplied offline | 91.9% | 89.1–94.5% | 97.4% |

Every transmitted trial consisted of the first 150 uninterrupted 20 ms words, or exactly three seconds. Each actor recorded both scripts in each of eight emotions. The direct model using the first half of the estimated active interval scored 72.9%, compared with 62.5% using its last half. The early parts of the scripts contain the differing words. These broad time regions have no individual word annotations. [Features](features.py)

The full classifier beat its within-mode shuffle by 5.4 percentage points (actor-bootstrap 95% interval 3.0–7.7). Its difference from the stronger mode-only classifier was −2.9 points (−7.0 to +1.0). The registered ten-point gain over the strongest nuisance control was missed. The 81.0% mode result measures how consistently these scripts elicited different sequences of encoder decisions across speakers. This experiment supplied neither an unfamiliar sentence nor any KCBS programme to classify.

Three disjoint eight-actor groups each provided 128 held-out trials. Each group was transmitted twice with a fresh trial permutation and independent filler at all unavailable positions. The native receiver recovered all **2,534,400** expected directly visible octets across six distinct IQ files. Every blind score, including each of 17 shuffle controls, was bit-identical between the two transmissions after matching the trials offline. Models saw only received words within the fixed trial window. The scorer opened the test labels and comparison PCM after all predictions had been saved. [Fitting](fit.py) · [IQ classifier](classify_iq.py) · [Offline checks](score.py)

## Reproduce

Use the registered RAVDESS preparation, finite-input Dream receiver and file-only EF0201 modulator. Livingstone and Russo distribute the recordings under CC BY-NC-SA 4.0. Source PCM, derived training data, IQ files and model weights are kept in the work directory. [Preparation, attribution and exact source hashes](../speech-generalization/training-protocol.md) · [Modulator build](../vowel-rf/README.md)

From the repository root use a fresh work directory and the project Python environment. The classifier can take a single IQ recording and frozen weights with `classify_iq.py --iq recording.wav weights.npz output`. For an independently assembled receiver directory, use `--received` as in the paired experiment below.

```sh
d=examples/dec01/direct-acoustics/sentence-rf
w=work/sentence-replay
mkdir -p "$w"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
for fold in 0 1 2; do
  python -B "$d/fit.py" "$fold" "$w/model-$fold.npz"
  for variant in 0 1; do
    i="$fold$variant"
    python -B "$d/transmit_trials.py" "$fold" "$variant" "$w/tx-$i"
    python -B "$d/../vowel-rf/receive.py" "$w/tx-$i/challenge.wav" "$w/rx-$i"
    python -B "$d/classify_iq.py" --received "$w/rx-$i" "$w/model-$fold.npz" "$w/blind-$i"
  done
done
python -B "$d/score.py" "$w" "$w/result.json"
cmp "$d/result.json" "$w/result.json"
```
