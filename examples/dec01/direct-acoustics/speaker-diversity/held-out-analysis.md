# Held-out Korean waveform comparison

Across eight newly held-out speakers, the diverse-training model reached a median eSTOI of **0.2792**. Its median within-speaker increase was **0.00140 over the frozen prior** (4 of 8 improved, 95% bootstrap interval −0.00072 to +0.00530) and **0.00114 over familiar-speaker training** (6 of 8, −0.00120 to +0.00553). The registered increases were 0.010 and 0.005, with at least six of eight improvements for each. The correctly timed correction beat its within-mode shuffle on all eight recordings, with a median increase of 0.00752 (0.00214 to 0.01192). [All scores, waveform hashes and gates](results.json)

| Interviewee or reading | Frozen prior | Familiar training | Diverse training | Shuffled change | Diverse RMS vs stock | Diverse preclip count |
|---|---:|---:|---:|---:|---:|---:|
| New s05 | 0.23705 | 0.23972 | 0.23633 | 0.23419 | +3.28 dB | 0 |
| New s10 | 0.27519 | 0.27611 | 0.27491 | 0.27303 | -1.15 dB | 8 |
| New s15 | 0.27871 | 0.27576 | 0.28354 | 0.27162 | -0.64 dB | 80 |
| New s20 | 0.32828 | 0.32982 | 0.33358 | 0.32463 | +0.87 dB | 68 |
| New s25 | 0.25901 | 0.25843 | 0.25843 | 0.25233 | -1.39 dB | 0 |
| New s30 | 0.29822 | 0.30025 | 0.30131 | 0.29162 | -0.06 dB | 0 |
| New s35 | 0.26579 | 0.26297 | 0.26420 | 0.25892 | -1.09 dB | 29 |
| New s40 | 0.31727 | 0.32101 | 0.32653 | 0.31381 | -3.51 dB | 30 |
| Hyun, Korean A1 | 0.30260 | 0.29739 | 0.30050 | 0.29717 | +0.29 dB | 383 |
| Earlier s02 | 0.19844 | 0.19638 | 0.19939 | 0.19468 | +0.81 dB | 0 |
| Earlier s11 | 0.19093 | 0.19687 | 0.20104 | 0.19045 | -2.42 dB | 10 |
| Earlier s27 | 0.27533 | 0.28107 | 0.28292 | 0.27392 | +2.68 dB | 14 |
| Earlier s36 | 0.30562 | 0.31748 | 0.31241 | 0.30086 | +4.81 dB | 35 |

Every new source contains 1,920,000 samples. The largest preclip count for the diverse model was 80 (0.00417% on s15), and its delivered RMS was −3.51 to +3.28 dB relative to stock. All eight met the registered level limits. On the four earlier Seoul recordings, median eSTOI was 0.24198, with a median paired increase of 0.00719 over the prior. On the 150-second Hyun reading the diverse model reached 0.30050, below both the frozen prior’s 0.30260 and the 0.60 roadmap threshold. The prior waveform and eSTOI reproduced for all five older controls. The transfer gate failed, ending this comparison before the three additional A1 folds and the broadcast. [Per-source results](results.json)

An independent check recalculated the bootstrap with sorted scalar speaker differences and explicit interpolation of the order statistics. All three intervals agreed to within 10⁻¹⁵ eSTOI. The registered scoring command is shown below. It takes the complete fit and prediction receipts plus the named IQ fixtures as inputs and requires a fresh output filename.

```sh
d=examples/dec01/direct-acoustics/speaker-diversity
w=work/dec02-spectrum/speaker-diversity
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B "$d/score.py" "$w" "$w/replayed-scores.json"
cmp "$d/results.json" "$w/replayed-scores.json"
```

## Scoring conditions

The primary cohort consists of eight one-minute Korean recordings, one named interviewee from each of the age and sex strata. Each recording contributed 3,000 consecutive 20 ms frame slots recovered from its own authored IQ. The scorer verified the IQ and projection hashes, all 22 expected received octets, their receipt masks, consecutive coordinates and all 600 source-packet receipts. Each of the four conditions used the same ordered excitation carrier, fallback phase seed, fold-zero donor gain (2.374780461594655) and 32 kHz sample grid. For the timing control, only the diverse-network correction relative to the prior moved among frames of the same exact transmitted mode. The scorer independently reproduced the within-mode permutation and tested the resulting 32 bands for exact equality. [Frozen protocol](protocol.md) · [Scorer](score.py)

The comparison uses whole-recording eSTOI on the delivered symmetric PCM16. Before rounding, the scorer counted the raw samples whose absolute value exceeded 32,767 PCM units. It separately counted samples that saturated after round-to-nearest-even and samples delivered exactly at either rail. Output RMS comparisons are relative to unmodified stock PCM on the same sample clock. Each of the eight held-out references was decoded from the complete sender-side EVS recording with the stock 32 kHz decoder after all 13 band sets and 52 prospective waveform estimates were complete. The sender audio and its codec word stream did not supply any new speaker's model input or carrier. [RF fixture preparation](holdout.py) · [Published training-duration controls](../speech-donor-duration/README.md)

Speaker-level differences use diverse-training eSTOI minus the other condition on that same speaker. The new-speaker median bootstrap used 10,000 shared index draws with replacement from the eight interviewees (PCG64 seed 20261229), a fresh median on each draw and the 2.5th and 97.5th percentiles. This describes variation across these eight recordings. A shared interviewer can appear in more than one recording. The older Seoul sources and the separate Hyun reading are reported independently of this bootstrap. [Scorer](score.py)
