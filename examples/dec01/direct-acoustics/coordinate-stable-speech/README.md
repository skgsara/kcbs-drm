# Reproducible estimated speech across simultaneous KCBS receivers

A word-coordinate-stable research renderer produced **2,487,680 identical signed PCM samples** from the overlapping interiors of the independently received Edogawa 6140 kHz and member 3205 kHz recordings. The shipping estimated speech had a correlation of 0.8563 on the same 77.74 seconds and zero identical complete words. Each forecast used one recording’s directly observed words and native positions. [Original cross-receiver comparison](../../../receiver-control/long-broadcast/peer.json) · [Registration](protocol.md) · [Frozen forecasts](forecasts.json) · [Scores](results.json)

## Where the difference came from

The speech synthesizer starts the same PCG64 stream at the first row of every run or internal synthesis block. Each 20 ms word consumes 641 random phases. Bands with a usable received-pulse carrier replace the noise phase with the carrier’s normalized complex spectrum. Other bands retain the random phases. Receiving the same native word at a different offset from a gap therefore changes the synthesized waveform, even when all nearby received octets agree. [Shipping fusion implementation](../voiced-pitch/trajectory/band-fusion/score.py) · [Receiver run and chunk handling](../../../../scripts/estimate_kcbs_speech.py)

| Method | Exact interior words / 3,887 | Exact interior samples / 2,487,680 | Maximum absolute PCM difference | Correlation at wrong +5 s |
|---|---:|---:|---:|---:|
| Shipping run-relative phases | 0 | 16,755 | 35,606 | 0.00130 |
| Change only to word-coordinate phases | 3,886 | 2,487,679 | 1 | 0.00040 |
| Word-coordinate phases and fixed 25-word blocks | 3,887 | 2,487,680 | 0 | 0.00040 |

The phase-only change advances the same generator by 641 draws per native word. The single remaining difference occurred at native word 2634491690, sample 144 (−5,774 versus −5,773). All 1,920 carrier samples affecting its two synthesis frames and both eligibility flags were equal. One of the 64 predicted spectral band values differed by 0.000000954 between original context lengths of 3,770 and 110 words. This was sufficient to change the signed output by one count. [Residual trace](residual.json) · [Independent generator address checks](check_rng.py)

The candidate processes 25-word blocks aligned on the native clock and includes up to 24 available neighboring words on each side. A word depends on at most 48 earlier and 48 later word positions. Runs stop at reception gaps. Across all 6,319 shared words, including edges with unequal neighbor availability, 5,682 words matched exactly (89.9%) and waveform correlation was 0.99374. An interior word has at least 50 consecutive shared words on each side. No phase is taken from a comparison recording.

## Quality and cost

| Evaluation | Shipping eSTOI | Stable eSTOI | Paired change |
|---|---:|---:|---:|
| Eight Seoul speakers, cohort medians | 0.31155 | 0.31089 | +0.00189 median within speaker, 6/8 improved |
| 32 KSS sentences from one speaker, cohort medians | 0.39723 | 0.39642 | +0.00170 median within sentence, 22/32 improved |
| November 28, 57–76 s | 0.26131 | 0.25671 | −0.00460 |
| November 28, 95–114 s | 0.20726 | 0.21041 | +0.00314 |

Scoring used full native context, the published stock controls for Korean, and a separate 6100 kHz analogue recording for the two registered off-air intervals. The aligned AM scores exceeded their +5 s controls (−0.00819 and −0.01370). The registered cohort and AM eSTOI tolerances and the whole-file rail tolerance passed. The eight estimated Seoul levels were −5.81 to +1.72 dB relative to stock. Whole-file PCM rail occupancy peaked at 0.117%. One short KSS sentence reached the rails on 1.451% of samples (shipping 1.449%), exceeding a stricter 1% guard on every scored sentence. The two cohorts’ medians decreased slightly, despite positive median paired changes. This evidence establishes reproducibility with similar measured quality. Intelligible programme words and original acoustic phase remain unverified.

On one numerical thread, the 60-second s05 control took 5.05 CPU seconds with fixed short contexts and 1.52 seconds with the former long context using the same streamlined research DSP. This counts prediction and waveform synthesis after model loading and the one-time native filter compilation. The 3.3-fold difference reflects actual overlap and additional per-block work on this machine. [Timing receipt](throughput.json)

## Reproduction

Run from the project root with the original named receiver outputs available. Each source’s render uses only that source’s verified projection, its originating IQ hash, and the published speech models. The score step checks the full forecast seal before opening reference audio. Signed PCM rows in the output archives are keyed by native word coordinate. Positions missing from a single-IQ projection have no synthesized row. The two long-receiver output sets cover the fixed clock range [2634489000, 2634498500).

```sh
study=examples/dec01/direct-acoustics/coordinate-stable-speech
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B "$study/check_rng.py"
out=work/coordinate-stable-speech-replay
python -B "$study/replay.py" "$out"
python -B "$study/residual.py" "$out/residual.json"
python -B "$study/throughput.py" "$out/timing.json"
```
