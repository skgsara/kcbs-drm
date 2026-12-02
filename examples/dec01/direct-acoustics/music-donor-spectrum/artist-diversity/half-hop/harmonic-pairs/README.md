# Estimating the contrast between adjacent 50 Hz music bins

The adjacent-bin correction lowered spectrally measured error on 14 of 16 held FMA artists and on three of the four independent broadcast-master comparisons. On the historical November 27 excerpt it moved the receiver from **8.9279 to 8.9238 dB**, against the 3.516 dB roadmap criterion. The following independently timed CD passage deteriorated. The normal listening command retains its existing music synthesis. [Listen to the 12-second IQ-only candidate](nov27-pair-contrast.flac) · [Full measurements and signed waveform checks](results.json)

| Fixed comparison | Current listener | Harmonic correction | Local-only correction | Rotated repeat rates |
| --- | ---: | ---: | ---: | ---: |
| November 27 historical spectrum | 8.9279 | 8.9238 | 8.9243 | 8.9241 |
| November 27 CD, first 12 s | 10.5177 | 10.5155 | 10.5156 | 10.5156 |
| Same CD, following 12 s | 15.6572 | 15.6601 | 15.6603 | 15.6597 |
| November 19 duet, 6 s | 9.3734 | 9.3694 | 9.3692 | 9.3692 |
| November 19 solo, 101.08 received seconds | 11.8608 | 11.8576 | 11.8577 | 11.8576 |

Each value is mean 50–7,950 Hz log-spectral error in dB, using the same signed production baseline, fixed archive clock and amplitude calibration as the original receiver evaluation. On the historical 12 s case the 0.0040 dB gain had a paired one-second bootstrap interval of 0.0019–0.0066 dB. On the solo an intact stock EVS encoding of the independently aligned master gave 12.2150 dB compared with a 25%-erasure threshold of 3.9439 dB. [Historical receiver calibration](../README.md) · [Radio and intact-stock results](results.json)

Of the 112 registered training artists, 93 contained qualifying active words, yielding 17,207 sampled 10 ms analysis windows. The eight development artists selected strength 1 with a median broadband gain of 0.00258 dB. The 16 held artists gave a median gain of 0.00552 dB (artist-bootstrap interval 0.00157–0.01136) against the registered 0.10 dB criterion. Median advantages over the competing local-only and conditional-rotation treatments were 0.000007 and 0.000005 dB. Both corresponding intervals included zero. These are the same participants previously scored in the half-hop study. [Training counts and calibration](fit.json) · [Full signed forecasts](forecasts.json)

The model admits TCX20 words with a directly enabled long-term prediction flag in both possible layouts. The received bits determine the union of two possible pitch-index intervals. It estimates a repeat rate within that union from the harmonic peaks in 80 ms of signed receiver output, then samples spectral slopes at one and two such frequencies on both sides of each frequency pair. Local signed slopes and levels are available to both the full and local-only fits. A third arm rotates the estimated rates across windows with the same direct prefix and signed energy half. Resynthesis preserves each preprojection pair's total power and carrier phase, using two overlapping Hann analysis grids. All other native words match the original signed PCM exactly. [Fixed design](protocol.md) · [Estimator](harmonics.py)

Of the 600 words in the historical comparison, 236 supplied both direct enable flags. On those words the RMS error of the adjacent-bin contrasts fell from **8.1734 to 8.1202 dB**, compared with 8.1215 for the local model and 8.1202 for rotated periods. Among held artists with eligible words, the corresponding median gain over baseline was 0.0565 dB. Both the physical frequency condition and local spectral context can redistribute detail; the strict controls found little added predictive value from the time-local frequency alignment. [Adjacent-bin and overall errors](results.json)

A separate ordinary listener run demodulated the entire 360,000-sample November 27 3205 kHz IQ. Applying the fixed 3.9 kB weights to its 1,320 directly received words and signed production music reproduced all 844,800 samples of every sealed arm. There were 369 eligible TCX20 words and zero complete EVS words. The separately sampled 6140 kHz carrier reproduced the same four waveforms on the common native timeline. The synthetic harmonic controls selected frequencies inside the independently decoded native intervals for all 16 fixtures, with median zero and maximum 10.2 cents error. [Single-IQ signed replay](iq-replay.json) · [Independent interval and fixture checks](verification.json)

## Reproduction

Use the parent study's prepared FMA sources, signed production training carriers and November 19 and 27 comparison recordings. Run the following from the repository root. The scorer opens broadcast and studio reference audio after the signed predictions have been sealed. The final two commands illustrate how to repeat the November 27 receiver replay on a fresh output directory. [Preparation of the signed training carriers](../mode-residual/prepare.py)

```sh
lab=examples/dec01/direct-acoustics/music-donor-spectrum/artist-diversity/half-hop/harmonic-pairs
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B "$lab/train.py"
python -B "$lab/freeze.py"
python -B "$lab/score.py"
python -B "$lab/verify.py"
python -B scripts/listen_kcbs_iq.py work/dec01-iq/nov27-research/KCBS2_20261127T061722Z_3205kHz_IQ.wav work/harmonic-pairs-normal
python -B "$lab/replay.py" work/harmonic-pairs-normal
```
