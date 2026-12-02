# Five known Korean words in the calibrated playback

The packaged model improved four-minute waveform eSTOI on all four Korean speakers excluded from its training. The median rose from **0.221 to 0.268**. On 89 annotated tokens, a five-word classifier recognized **35.3%** from the new PCM16 compared with **34.9%** from the earlier IQ-only waveform. The clean reference gave **90.3%**. These recordings provide limited evidence of improved word identification despite the higher waveform score. [Protocol](protocol.md) · [Confusion matrices and per-speaker scores](result.json)

| Classifier input | Balanced accuracy |
|---|---:|
| Clean waveform | 90.3% |
| Calibrated speech estimate | 35.3% |
| Earlier speech estimate | 34.9% |
| Annotated duration alone | 28.9% |
| Calibrated estimate shifted by 20 s | 13.3% |

The classifier learned clean spectral examples from the other 12 Seoul speakers. Every test supplied the word boundaries and the same fixed vocabulary. The word counts were 29, 4, 23, 24 and 9 for 네, 많이, 그, 뭐 and 어 respectively. The small count of 많이 especially limits precision. Every delivered sample was rendered before the scorer read the annotations. The four full source transmissions, received native projections and stock EVS references reproduced the fingerprints from the earlier 64-minute study. [Original word study and corpus attribution](../../korean-word-rf/README.md)

From the repository root, run the four single-IQ replays and then the scorer. Use a fresh output directory and the original word study's installed assets.

```sh
w=work/dec02-spectrum
d=examples/dec01/direct-acoustics/intelligibility-training
mkdir -p work/strong-word-replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for p in s02 s11 s27 s36
do
    python -B "$d/receiver.py" "$w/korean-word-wave/$p/challenge.wav" "work/strong-word-replay/$p" --model models/received-speech-v1.npz --dream work/dream-clear-control/dream
done
python -B "$d/held-out-words/score.py" work/strong-word-replay "$w/korean-word-wave" "$w/korean-word-rf/tokens" work/repeated-strong-words.json
cmp work/repeated-strong-words.json "$d/held-out-words/result.json"
```
