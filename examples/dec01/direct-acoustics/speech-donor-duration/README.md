# Training on additional minutes of Korean speech

Adding **48 minutes of new speech from the same 12 Korean training speakers** raised whole-waveform PCM16 eSTOI on all eight held-out recordings. On four independent Seoul IQ recordings, median eSTOI reached **0.237**, up from **0.224** with the previous model and **0.222** when training continued for the same number of updates on the original material. On the 150-second Korean Hyun reading, the respective scores were **0.303, 0.296 and 0.290**. Hyun’s 0.00686 gain over the previous model fell below the preregistered minimum of 0.010. The receiver retains the previous speech model. The roadmap threshold is 0.60 for both Hyun and the four-source A1 median. [Registered experiment](protocol.md) · [Waveform measurements](results.json)

| Held-out recording | Previous model | Equal updates on original data | Equal updates with later audio | Later-audio prediction shuffled within mode |
| --- | ---: | ---: | ---: | ---: |
| Hyun, Korean | 0.2957 | 0.2900 | **0.3026** | 0.0857 |
| During Music, English | 0.3429 | 0.3315 | **0.3551** | 0.1373 |
| With a Flower, English | 0.3427 | 0.3394 | **0.3509** | 0.0760 |
| Anticipation, English | 0.3585 | 0.3551 | **0.3680** | 0.1457 |
| **A1 median** | **0.3428** | **0.3355** | **0.3530** | **0.1115** |
| Seoul s02 | 0.1861 | 0.1873 | **0.1984** | 0.0449 |
| Seoul s11 | 0.1853 | 0.1824 | **0.1909** | 0.0570 |
| Seoul s27 | 0.2612 | 0.2576 | **0.2753** | 0.0889 |
| Seoul s36 | 0.2938 | 0.2941 | **0.3056** | 0.0910 |
| **Seoul median** | **0.2236** | **0.2225** | **0.2369** | **0.0729** |

Compared recording by recording, the median Seoul gain was +0.01208 over the previous model and +0.01129 over continued training on the earlier excerpts. The A1 median paired gains were +0.00886 and +0.01278. The four Seoul scores use the first 60 seconds from each separately demodulated authored IQ file. A1 uses the complete direct-word projection of each known encoded source. All eight outputs preserved exact duration. RMS stayed within −2.30 to +5.36 dB of stock, and the largest fraction of samples beyond full scale was 0.1033% (With a Flower). [Per-source levels, clipping and exact waveform hashes](results.json)

Five-second chunk scores offer a separate view of variation within each recording. On Hyun, the mean paired chunk gain was +0.00635 over the previous model (95% bootstrap interval +0.00353 to +0.00907) and +0.01132 over matched training (+0.00880 to +0.01372). These are intervals for the chunk means. Whole-recording eSTOI was computed directly on the complete PCM timeline. [Chunk observations and intervals](results.json)

## Training data and controls

The earlier model used 48 seconds from each Seoul donor, or 9.6 minutes total. For each of those same donors we separately encoded minutes 4–8 from the original hash-verified recording. At the new crop boundary the resampler and stock 13.2 kb/s EVS encoder started afresh. The first four minutes supplied the frozen amplitude gain for each speaker. Reapplying that gain reproduced all twelve earlier encoder-input checksums. In the new crops, 298 of 92,160,000 input samples clipped. The full later cohort provided 144,000 new 20 ms frames. A separate two-speaker replay reproduced the complete encoder inputs, encoded streams, decoded PCM, direct projections and FFT targets at the beginning, middle and end of each file. [Donor preparation and checksums](training.json) · [Seoul Corpus attribution and license](../vowel-korean/README.md)

The two training arms started from identical previously fitted weights. They retained the same 32-band initial predictor, 539 inputs, 96-unit hidden layer, loss and fixed waveform gain. Each received 24 additional passes with identical numbers of updates, speaker assignments, minibatch positions and A1 blocks. On the Korean fold, the only changed training examples were the Korean donor blocks assigned to earlier or later excerpts. The candidate saw 2,592 distinct late 48-frame blocks out of 3,000 available. Both arms received 1,344 optimizer updates. Earlier held-out Ridge checks on all 12 donor prefixes reproduced byte for byte on all four folds. A1 test sources and the four Seoul test speakers were excluded from their respective trained models. [Source isolation and training records](training.json) · [Original model and waveform procedure](../intelligibility-training/README.md)

After the waveform decision, we measured the 32 predicted log-mel magnitudes against each source’s stock spectrum. Relative to equal-update training on the original excerpts, adding the later audio lowered mean squared band error on all eight recordings. Relative to the previous model, it lowered error on seven, including all four Seoul IQ excerpts (2.85% to 5.45%). On Hyun, absolute band error rose by 5.11% despite the increase in waveform eSTOI. [Frozen-band comparison](envelopes.json)

## Reproduction

Start with the registered Seoul first-recording FLACs, stock encoder and decoder, A1 and RAVDESS open donors, cached original fold weights and the four independent Seoul IQ projections from the previous study. The score checks all four previously published A1 waveforms and four Seoul waveforms against their original PCM16 and WAV hashes. Two training runs reproduced every fit receipt, weight archive and predicted spectrum for the eight recordings. Repeating the scoring from the second set of weights also reproduced both results files byte for byte. [Prior inputs and preparation](../intelligibility-training/README.md) · [Scorer](score.py)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
d=examples/dec01/direct-acoustics/speech-donor-duration
w=$(mktemp -d)
python -B "$d/prepare.py" --output "$w/later"
for f in 0 1 2 3; do
    python -B "$d/later_ridge.py" fit --work "$w" --fold "$f"
    python -B "$d/later_ridge.py" project --work "$w" --fold "$f"
    python -B "$d/train_duration.py" "$w" --fold "$f"
done
python -B "$d/score.py" "$w" "$w/results.json" --all-a1
python -B "$d/envelopes.py" "$w" "$w/envelopes.json"
cmp "$d/results.json" "$w/results.json"
cmp "$d/envelopes.json" "$w/envelopes.json"
```
