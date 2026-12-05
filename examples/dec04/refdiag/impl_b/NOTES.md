# Reference-check diagnosis, implementation B

Descriptive diagnosis of why the coarse AM-vs-DRM alignment check failed in the three registered runs
(s2 Edogawa 20261203T222046Z, s4 JL1EDU 20261204T102501Z, s4 Edogawa 20261204T102501Z). Development
data only; no verdicts on registered outcomes are changed. All numbers are in
`examples/dec04/refdiag/impl_b/results_b.json` (identical copy at `work/refdiag/b/results_b.json`); M0 in
`work/refdiag/b/m0/`; receipt timing fields in `work/refdiag/b/timing_receipts.json`.

## Files

- `m0_regression.py`: M0, runs the registered `examples/dec03/capture/amend2/ref_check.py` unchanged (subprocess) on the
  three failed runs; writes `work/refdiag/b/m0/{name}.json`, `m0_summary.json`, `m0.log`.
- `common_b.py`: time axis, the two own envelope features, AM grids, keyed metadata, FFT normalised cross-correlation.
- `features_b.py`: caches features of 56 AM files and 5 keyed WAVs (`work/refdiag/b/cache/*.npz`, 2 workers).
- `run_b.py`: M1-M5, registered-window check, supplementary AM self-repeat, derived K3 numbers; writes
  `results_b.json` (both locations), compact curves in `work/refdiag/b/curves/`, log `work/refdiag/b/run_b.log`
  (wall 4 min 10 s, 2 workers, nice 19).
- `timing_b.py`: copies receipt status/timing fields for every AM file used in sessions 2-4.

Run order: `nice -n 19 python3 m0_regression.py`, `nice -n 19 python3 features_b.py`, `nice -n 19 python3 run_b.py`,
`python3 timing_b.py` (paths are absolute; nothing else is needed).

## Data read, and one disclosure

Read: `work/cap-dec03/eval-s2|eval-s2-edo|eval-s3|eval-s3-edo|eval-s4|eval-s4-edo` (am-*.wav, am-*.json, keyed-*/keyed.wav,
keyed-*/report.json, keyed-*/rx/*.json, ref_check.json, selection.json, centre.txt), `work/amend2-dryrun-s1e/am-*.wav|json`
(session 1, JL1EDU only), and the receipts `work/cap-dec03/raw-s2|raw-s3|raw-s4/*.wav.json` (fields
`first_timestamp_sample_and_unix_ns`, `started_utc`, `sample_seconds`, packet/jump counters). No raw IQ recording was opened.
Disclosure: early in exploration the status/timing fields of the session-1 receipts `work/cap-dec03/raw/*.wav.json`
(which are not on the allowed list) were printed once. No signal content was involved and nothing from them is used:
session-1 AM is placed by the filename stamp of `work/amend2-dryrun-s1e/am-*.wav` (see below), and session 1 only
serves as null / repeat-search material.

## Conventions

- **AM time axis.** AM sample 0 station time = receipt `first_timestamp_sample_and_unix_ns`: ns/1e9 - sample/48000
  (sessions 2-4). Session 1: filename stamp (receipt not on the allowed list); session 1 is used only in nulls and M4.
- **Keyed time axis.** Keyed sample 0 = T_REF + (first_counter - C_REF) x 1.2 s, T_REF = 1795934381.232, C_REF = 44,000,000.
  Segments: K1 = s2 JL1EDU keyed-20261203T220232Z (first counter 44334150, t0 22:02:41.232Z); K2 = s2 Edogawa
  keyed-20261203T220040Z (44334111, 22:01:54.432Z); K3 = s2 Edogawa keyed-20261203T222046Z (44335057, 22:20:49.632Z,
  centre 0.2 s); K4 = s4 JL1EDU keyed-20261204T102501Z (44371268, 10:25:02.832Z, centre -0.334 s); K5 = s4 Edogawa
  keyed-20261204T102501Z (44371272, 10:25:07.632Z, centre 3.819 s). K3-K5 are the three failed registered runs.
- **Lag.** L = AM station time - keyed station time at the match (s). For M1, L = Edogawa time - JL1EDU time; for M2,
  L = time in B - time in A. The registered offset is D = centre + L (checked: K3 -26.372 + 0.2 = -26.172; K4
  1.008 - 0.334 = 0.674; K5 -10.882 + 3.819 = -7.063). L < 0 means the DRM carries the content later than the AM.
- **F1 (own envelope).** firwin FIR 300-3400 Hz (20 ms, oaconvolve 'same'), 10 ms RMS, 20 log10, floored 70 dB below the
  file's 99.5th percentile; 100 frames/s. Not `score_capture.log_envelope`.
- **F2 (second, coarser feature).** 100 ms Hann STFT, 50 ms hop; band powers 300-800, 800-1500, 1500-2500, 2500-3400 Hz,
  10 log10, each floored 70 dB below its own 99.5th percentile; 20 frames/s. Window correlation = cosine of the per-band
  mean-removed 4 x N matrices.
- **Correlation.** Normalised cross-correlation (Pearson over the window, FFT-based). Lags where the AM segment has any
  missing frame, or variance below 0.01 dB^2 per frame, are invalid (NaN).
- **Keyed windows.** 19.2 s = 16 DRM groups, tiled from group 25 in steps of 16 (window start = 30.0 s + 19.2 s k).
  Group presence (a group carried data) from `rx/native-text.json` native_runs for K2-K5. K1 has no usable native_runs;
  presence is an audio proxy: mean |diff| of the 10 ms F1 envelope within the group > 2.10 dB. The proxy agrees with
  native_runs on K2-K5 in 0.808 of groups (K2 0.896, K3 0.805, K4 0.707, K5 0.822).
  good window = >= 12 of 16 groups with data; loose = >= 4 groups. Good/loose/total windows: K1 3/31/58, K2 9/36/55,
  K3 23/52/59, K4 47/49/54, K5 19/35/57. registered_secondary = the windows `ref_check.json` lists as secondary
  (K3 10, K4 30, K5 10).
- **Common-lag statistic.** Mean over windows of the per-window correlation at one common lag; a lag counts only if
  >= 75 % of the windows are valid there (variant `_min5`: >= 5 windows valid). "peak" = maximum over valid lags,
  "runner-up" = highest valid value more than 0.5 s from the peak. (The registered-window check requires all windows valid at a lag.)
- **Per-window best.** Highest correlation of one window over the lag range; clusters = windows whose best lags agree
  within +-1 s (reported: largest cluster and its lag).
- **Nulls for M3 (chance level for a max over the same number of lags).** The same keyed windows against (i) every AM grid of
  the other sessions (s1 J; s2/s3/s4 J and E) and (ii) every session's AM grid time-reversed (own session included): 12
  null grids per segment. For a null grid the common-lag curve is cut into consecutive blocks of k valid lags,
  k = number of valid lags of the real own-receiver curve rounded to a multiple of 500; `block_max_max` = the largest block
  maximum (if a null grid has fewer than k valid lags, its overall maximum). The tables give the range of block_max_max
  over the 12 null grids.
- **Probe p-values.** For each window and probe lag range (-262..-258 s, "K3 cluster"; -7..-3 s, "usual DRM delay"),
  value = max correlation inside the range; p_emp = (1 + number of equally wide blocks of valid lags elsewhere in the own
  session curve whose max >= value) / (1 + number of blocks).

## M0: regression of the registered check

`ref_check.py` as registered, on the registered keyed WAV, AM WAV and centre.txt of each run; compared with the run's
`ref_check.json`. All agree within 1e-9 (maximum absolute difference 8.3e-17 / 8.3e-17 / 1.1e-16; float summation
order, so not bit-identical); primary windows and secondary windows identical; exit code 8 in all three.

| run | peak | D at peak (s) | runner-up | D runner-up (s) | primary window correlations |
|---|---|---|---|---|---|
| s2 Edogawa 222046Z (K3) | 0.093218 | -26.17 | 0.086703 | +24.19 | 30-49.2 s: -0.033; 222-241.2 s: 0.028 |
| s4 JL1EDU 102501Z (K4) | 0.057963 | +0.67 | 0.055636 | +5.13 | 414-433.2 s: 0.093; 471.6-490.8 s: -0.169 |
| s4 Edogawa 102501Z (K5) | 0.098120 | -7.06 | 0.086531 | -15.59 | 970.8-990 s: 0.015; 990-1009.2 s: 0.051 |

These match the brief (0.093/0.087, 0.058/0.056, 0.098/0.087), so the analysis continued.

**Own-feature reproduction of the registered statistic** (`registered_window_check`): registered secondary windows,
common-lag statistic over +-30 s, own features.

| run | F1 peak (L, D) | F1 runner-up | F1, absent groups masked | F2 peak (L, D) | F2 masked | F1 max in L -7..-3 s |
|---|---|---|---|---|---|---|
| K3 | 0.0935 (-26.372, -26.172) | 0.0876 @ +23.988 | 0.0929 | 0.0728 (+24.018, +24.218) | 0.0694 | 0.085 |
| K4 | 0.0578 (+1.008, +0.674) | 0.0557 @ +5.468 | 0.0559 | 0.0494 (+5.518, +5.184) | 0.0513 | 0.026 |
| K5 | 0.0964 (-10.882, -7.063) | 0.0855 @ -19.422 | 0.0847 | 0.0907 (-22.782, -18.963) | 0.0881 | 0.040 |

F1 reproduces the registered peaks and their lags; F2 gives the same (null-level) picture. Masking the groups without
data (keyed frames in absent groups are excluded from the correlation) does not raise any peak, so the failure is not
caused by comfort-noise segments diluting a real match.

## M1: cross-receiver AM agreement (+-15 s)

For every JL1EDU/Edogawa AM file pair of the same session overlapping >= 60 s: 19.2 s windows from JL1EDU, tiled from
overlap start + 15 s, each correlated with the Edogawa AM over L = -15..+15 s (only windows with complete AM on both).
Reported: (i) common-lag peak = mean of per-window correlations at a common shift, and runner-up; (ii) median, q25 and
q75 of the per-window bests, and the fraction of windows whose best lag is within 0.5 s of the common peak. Null: the
same JL1EDU windows against the time-reversed Edogawa grid at the mirrored position (same +-15 s), common-lag peak and
per-window best median. Carrier figures: from each AM sidecar (am-*.json `blocks`), the minimum over the blocks inside
the overlap of the KCBS-line level over the spectrum median (dB) / relative to the strongest other line (dB).
Envelope range: median over windows of p95 - p10 of the F1 envelope (dB).

| session | JL1EDU | Edogawa | overlap s | n win | F1 peak @lag (runner-up) | F1 per-window best median [q25,q75] | F1 frac best-lag within 0.5 s | F1 null (reversed) | F2 peak @lag | F2 per-window median | J carrier worst block over median / re other (dB, overlap blocks) | E same | env range J/E dB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s2 | 202236Z | 202929Z | 344.8 | 16 | 0.624 @0.0 (0.224) | 0.692 [0.553,0.774] | 0.812 | 0.054 / pw 0.359 | 0.700 @0.0 | 0.705 | 40.78 / -4.41 | 40.84 / -4.13 | 9.2909/10.2208 |
| s2 | 202236Z | 203825Z | 63.9 | 1 | 0.508 @0.0 (0.317) | 0.508 [0.508,0.508] | 1.000 | 0.306 / pw 0.306 | 0.596 @-0.05 | 0.596 | 39.93 / -8.39 | 43.92 / -3.12 | 7.3569/6.1331 |
| s2 | 210230Z | 210026Z | 1075.8 | 54 | 0.699 @0.0 (0.026) | 0.726 [0.618,0.797] | 1.000 | 0.029 / pw 0.205 | 0.697 @0.0 | 0.709 | 28.79 / -15.38 | 29.42 / -17.28 | 12.0544/17.6749 |
| s2 | 210230Z | 212030Z | 118.7 | 4 | 0.491 @0.0 (0.112) | 0.447 [0.390,0.548] | 1.000 | 0.114 / pw 0.214 | 0.559 @0.0 | 0.574 | 32.77 / -9.2 | 42.07 / 1.45 | 8.8726/15.6086 |
| s2 | 212237Z | 212030Z | 1074.7 | 54 | 0.529 @0.0 (0.065) | 0.529 [0.382,0.678] | 0.889 | 0.030 / pw 0.254 | 0.517 @-0.05 | 0.535 | 32.75 / -11.84 | 39.62 / -8.26 | 9.1853/10.801 |
| s2 | 212237Z | 214035Z | 119.8 | 4 | 0.271 @0.0 (0.146) | 0.276 [0.249,0.329] | 0.750 | 0.140 / pw 0.279 | 0.427 @0.0 | 0.478 | 41.23 / -2.64 | 39.65 / -4.39 | 6.718/8.1464 |
| s2 | 214243Z | 214035Z | 1073.8 | 54 | 0.462 @0.0 (0.120) | 0.455 [0.399,0.587] | 0.870 | 0.046 / pw 0.271 | 0.528 @0.0 | 0.532 | 36.11 / -10.37 | 37.1 / -10.69 | 9.2455/9.7771 |
| s2 | 214243Z | 220040Z | 105.8 | 3 | 0.796 @0.0 (0.123) | 0.775 [0.765,0.816] | 1.000 | 0.126 / pw 0.231 | 0.767 @0.0 | 0.752 | 50.24 / 8.3 | 52.57 / 18.23 | 17.0844/18.2233 |
| s2 | 220232Z | 220040Z | 1089.6 | 55 | 0.777 @0.0 (0.041) | 0.797 [0.765,0.828] | 1.000 | 0.029 / pw 0.223 | 0.677 @-0.05 | 0.696 | 45.97 / 17.24 | 50.35 / 19.26 | 16.0937/19.8993 |
| s2 | 220232Z | 222046Z | 105.0 | 3 | 0.805 @0.0 (0.104) | 0.818 [0.771,0.845] | 1.000 | 0.127 / pw 0.233 | 0.758 @0.0 | 0.760 | 52.56 / 24.45 | 55.33 / 26.49 | 17.9103/24.7464 |
| s2 | 230204Z | 230057Z | 1134.3 | 57 | 0.203 @0.0 (0.113) | 0.550 [0.450,0.673] | 0.123 | 0.127 / pw 0.542 | 0.329 @0.0 | 0.454 | 42.28 / -7.48 | 39.36 / -8.97 | 11.1673/12.4305 |
| s2 | 230204Z | 232103Z | 60.4 | 1 | 0.600 @11.87 (0.585) | 0.600 [0.600,0.600] | 1.000 | 0.467 / pw 0.467 | 0.426 @10.55 | 0.426 | 42.78 / -1.95 | 46.42 / -0.84 | 9.9444/11.9532 |
| s2 | 232211Z | 232103Z | 469.0 | 22 | 0.200 @0.0 (0.137) | 0.592 [0.422,0.681] | 0.045 | 0.128 / pw 0.563 | 0.301 @0.0 | 0.467 | 41.57 / -5.98 | 43.64 / -3.49 | 12.229/13.3021 |
| s3 | 002500Z | 002500Z | 1199.0 | 60 | 0.089 @0.0 (0.044) | 0.533 [0.450,0.642] | 0.017 | 0.059 / pw 0.525 | 0.158 @0.0 | 0.444 | 40.18 / -2.71 | 44.55 / -4.89 | 11.8054/14.0565 |
| s3 | 004507Z | 004508Z | 1198.2 | 60 | 0.093 @15.0 (0.083) | 0.484 [0.410,0.589] | 0.050 | 0.119 / pw 0.501 | 0.128 @0.05 | 0.429 | -5.06 / -51.96 | -8.08 / -58.68 | 11.2072/12.1029 |
| s4 | 102501Z | 102501Z | 1188.4 | 60 | 0.379 @-0.01 (0.124) | 0.407 [0.354,0.549] | 0.500 | 0.034 / pw 0.344 | 0.499 @0.0 | 0.509 | 43.94 / 35.16 | 41.6 / 33.94 | 9.7332/8.3046 |
| s4 | 104500Z | 104500Z | 1070.7 | 54 | 0.406 @-0.01 (0.084) | 0.444 [0.380,0.540] | 0.648 | 0.048 / pw 0.329 | 0.512 @0.0 | 0.520 | 41.76 / -0.66 | 37.34 / -0.8 | 10.3679/8.6396 |
| s4 | 110500Z | 111736Z | 433.7 | 21 | 0.383 @-0.01 (0.067) | 0.425 [0.358,0.520] | 0.714 | 0.081 / pw 0.272 | 0.445 @0.0 | 0.454 | 29.4 / -8.4 | 25.71 / -9.14 | 9.627/10.4471 |
| s4 | 112500Z | 112500Z | 1162.8 | 58 | 0.394 @-0.01 (0.028) | 0.375 [0.319,0.501] | 0.776 | 0.036 / pw 0.248 | 0.416 @-0.05 | 0.423 | 28.0 / -10.65 | 29.65 / -8.85 | 10.0718/9.9543 |
| s4 | 120500Z | 120500Z | 1186.8 | 60 | 0.668 @-0.01 (0.036) | 0.686 [0.612,0.743] | 1.000 | 0.029 / pw 0.217 | 0.607 @0.0 | 0.612 | 26.27 / -12.8 | 28.9 / -10.78 | 13.7438/12.3012 |
| s4 | 122500Z | 123857Z | 353.0 | 16 | 0.587 @-0.01 (0.189) | 0.635 [0.512,0.717] | 0.875 | 0.117 / pw 0.314 | 0.648 @0.0 | 0.687 | 34.75 / -6.18 | 33.6 / -5.88 | 6.8944/6.8161 |
| s4 | 124500Z | 124858Z | 698.1 | 34 | 0.425 @-0.01 (0.121) | 0.431 [0.349,0.597] | 0.735 | 0.056 / pw 0.307 | 0.510 @0.0 | 0.517 | 33.92 / -7.51 | 36.83 / -2.91 | 6.6293/7.5169 |
| s4 | 130500Z | 131736Z | 427.9 | 20 | 0.585 @-0.01 (0.046) | 0.598 [0.551,0.619] | 1.000 | 0.036 / pw 0.184 | 0.665 @0.0 | 0.680 | 21.63 / -17.4 | 19.88 / -19.44 | 6.6882/4.6962 |
| s4 | 134500Z | 135205Z | 349.0 | 16 | 0.580 @-0.01 (0.035) | 0.570 [0.540,0.627] | 1.000 | 0.033 / pw 0.178 | 0.664 @0.0 | 0.671 | -7.94 / -49.16 | -6.2 / -46.21 | 7.425/4.473 |

Reading: in sessions 2 and 4 the two receivers' AM agree at L = 0.00 s (all F1 peaks at 0.00 or -0.01 s, F2 at
0.00 / -0.05 s, i.e. within one frame), far above the time-reversed null (0.03-0.05 for full-length pairs), with
per-window bests mostly at the same lag. Pairs relevant to the failed runs:

- s2 J 220232Z vs E 220040Z (keyed K1/K2, AM for K3's -260 s match): common-lag 0.777 (F1) / 0.677 (F2), per-window best
  median 0.797 [0.765, 0.828], every best lag within 0.5 s of 0; null 0.029. Carriers J 45.97 / +17.24 dB, E 50.35 / +19.26 dB.
- s2 J 220232Z vs E 222046Z (K3's own file, 105 s overlap, 3 windows): 0.805 / 0.758; null 0.127.
- s4 J 102501Z vs E 102501Z (K4/K5): 0.379 / 0.499, per-window best median 0.407 [0.354, 0.549] / 0.509; null 0.034 (F1);
  half the windows have their best lag within 0.5 s of 0. Carriers J 43.94 / +35.16 dB, E 41.6 / +33.94 dB; envelope
  range 9.7 / 8.3 dB (low modulation depth, which caps the correlation).
- Other s2 pairs 20:22-22:00 UTC: 0.27-0.80 (F1); other s4 pairs: 0.38-0.67 (F1), including 134500Z/135205Z at 0.580 although the
  KCBS line is below the spectrum median there (block minimum -7.9 / -6.2 dB).
- Exceptions: the full-length s2 23:02-23:30 pairs give 0.203 and 0.200 (F1), per-window best medians 0.550 / 0.592 against
  reversed-null medians 0.542 / 0.563, and best lags scattered (12 % / 5 % within 0.5 s of the common peak); a single-window
  60 s pair (230204Z vs 232103Z) gives 0.600 at +11.87 s, equal to its runner-up 0.585 within noise; s3 002500Z 0.089 / 0.158 and s3 004507Z 0.093 / 0.128, per-window
  medians at null level, although the s3 002500Z carriers are 40.2 / 44.6 dB over the median (re other -2.7 / -4.9 dB).
  So late s2 and s3 AM do not carry a common programme at both receivers (or one receiver hears something else); s3 is
  not one of the failed runs.

So for the failed runs (s2 22:00-22:22, s4 10:25-10:45) both receivers hear the same programme on 6100 kHz AM;
hypothesis (b) (AM is noise) is not supported there.

## M2: keyed vs keyed across receivers (+-120 s)

Windows of A (19.2 s) where both A and B have >= 8 jointly present groups; common-lag statistic over L = -120..+120 s
(75 % rule). Also: the same with A's absent groups masked, per-window at L = 0 with and without masking the groups
absent in either segment.

| pair | windows | F1 common-lag peak @L (runner-up @L) | F1 A-masked peak | F1 per-window at L=0: unmasked median / jointly-masked median [min, max] | F1 frac best lag within 0.05 s of 0 | F2 peak @L (runner-up) | F2 jointly-masked median |
|---|---|---|---|---|---|---|---|
| K4 vs K5 (s4 J vs E) | 24 | 0.620 @0.00 (0.095 @-0.51) | 0.683 | 0.567 / 0.987 [0.932, 0.998] | 0.708 | 0.629 @0.00 (0.100) | 0.985 |
| K1 vs K2 (s2 J 220232Z vs E 220040Z) | 2 | 0.671 @0.00 (0.295 @-118.81) | 0.993 | 0.671 / 0.993 [0.992, 0.995] | 1.000 | 0.676 @0.00 (0.287) | 0.996 |
| K1 vs K3 (s2 J 220232Z vs E 222046Z) | 1 | 0.726 @0.00 (0.339 @+111.62) | 0.994 | 0.726 / 0.994 | 1.000 | 0.718 @0.00 (0.372) | 0.994 |

Where both receivers decoded a group, the keyed audio is the same (0.93-1.00 correlation at exactly L = 0, the counter
time axis); the unmasked values are lower only because a group present at one receiver is comfort noise at the other.
This shows the decode is deterministic and receiver-independent; it does not by itself show the audio is what was
broadcast (M3/M5 address that).

## M3: AM vs DRM over all lags of the session

Each keyed segment's windows were correlated against the whole session AM grid (both receivers, session span +-120 s
pad) at every lag where AM exists. Rows: good, loose, registered_secondary (K3-K5) and good_min5. Lag range of the
common-lag curve = lags where >= 75 % of the windows are valid; n lags at 100 or 20 frames/s. The null column is the
range of block_max_max over the 12 null grids (see Conventions).

| segment | AM | feature | set | n win | n lags | peak @lag s | runner-up @lag | peak within ±30 s @lag | null max over same no. of lags: range over null grids [block_max_max] | curve sd |
|---|---|---|---|---|---|---|---|---|---|---|
| K1_s2_J_220232Z | s2J | F1 | good | 3 | 685618 | 0.294 @-6815.142 | 0.288 @-6425.102 | 0.134 @-27.002 | 0.241–0.334 | 0.078 |
| K1_s2_J_220232Z | s2J | F1 | loose | 31 | 736534 | 0.137 @3882.598 | 0.128 @3881.758 | 0.044 @-10.772 | 0.092–0.163 | 0.030 |
| K1_s2_J_220232Z | s2J | F1 | good_min5 | 3 | 685618 | 0.294 @-6815.142 | 0.288 @-6425.102 | 0.134 @-27.002 | 0.241–0.334 | 0.078 |
| K1_s2_J_220232Z | s2E | F1 | good | 3 | 914697 | 0.321 @3355.238 | 0.308 @3354.718 | 0.162 @13.738 | 0.241–0.334 | 0.071 |
| K1_s2_J_220232Z | s2E | F1 | loose | 31 | 985471 | 0.139 @3698.408 | 0.132 @3697.568 | 0.041 @5.228 | 0.092–0.163 | 0.027 |
| K1_s2_J_220232Z | s2E | F1 | good_min5 | 3 | 914697 | 0.321 @3355.238 | 0.308 @3354.718 | 0.162 @13.738 | 0.241–0.334 | 0.071 |
| K2_s2_E_220040Z | s2E | F1 | good | 9 | 984259 | 0.210 @4294.158 | 0.200 @-1887.812 | 0.095 @-9.062 | 0.137–0.226 | 0.043 |
| K2_s2_E_220040Z | s2E | F1 | loose | 36 | 998465 | 0.113 @3847.308 | 0.108 @3463.448 | 0.062 @24.158 | 0.088–0.160 | 0.026 |
| K2_s2_E_220040Z | s2E | F1 | good_min5 | 9 | 1056773 | 0.253 @4328.848 | 0.210 @4294.158 | 0.095 @-9.062 | 0.154–0.242 | 0.043 |
| K2_s2_E_220040Z | s2J | F1 | good | 9 | 802673 | 0.240 @2946.268 | 0.213 @2946.788 | 0.069 @-9.072 | 0.137–0.226 | 0.044 |
| K2_s2_E_220040Z | s2J | F1 | loose | 36 | 736158 | 0.122 @-7176.102 | 0.117 @3759.168 | 0.056 @24.188 | 0.088–0.160 | 0.027 |
| K2_s2_E_220040Z | s2J | F1 | good_min5 | 9 | 886708 | 0.240 @2946.268 | 0.213 @2946.788 | 0.069 @-9.072 | 0.154–0.242 | 0.046 |
| K3_s2_E_222046Z | s2E | F1 | good | 23 | 958417 | 0.306 @-260.392 | 0.165 @-3671.482 | 0.070 @24.018 | 0.095–0.162 | 0.028 |
| K3_s2_E_222046Z | s2E | F1 | loose | 52 | 998467 | 0.203 @-260.392 | 0.145 @-3671.482 | 0.046 @-6.022 | 0.080–0.131 | 0.022 |
| K3_s2_E_222046Z | s2E | F1 | registered_secondary | 10 | 971085 | 0.409 @-260.392 | 0.286 @-3671.482 | 0.093 @-26.372 | 0.131–0.182 | 0.034 |
| K3_s2_E_222046Z | s2E | F1 | good_min5 | 23 | 1146094 | 0.306 @-260.392 | 0.201 @-7170.412 | 0.070 @24.018 | 0.117–0.268 | 0.031 |
| K3_s2_E_222046Z | s2J | F1 | good | 23 | 657438 | 0.141 @2346.038 | 0.135 @2345.238 | — @None | 0.095–0.162 | 0.029 |
| K3_s2_E_222046Z | s2J | F1 | loose | 52 | 701153 | 0.106 @2748.928 | 0.103 @2748.328 | — @None | 0.080–0.131 | 0.023 |
| K3_s2_E_222046Z | s2J | F1 | registered_secondary | 10 | 789233 | 0.184 @-8678.592 | 0.155 @-8678.062 | — @None | 0.131–0.182 | 0.035 |
| K3_s2_E_222046Z | s2J | F1 | good_min5 | 23 | 1132345 | 0.546 @-260.392 | 0.206 @1891.588 | — @None | 0.117–0.268 | 0.036 |
| K4_s4_J_102501Z | s4J | F1 | good | 47 | 1228899 | 0.076 @620.128 | 0.073 @164.058 | 0.062 @5.648 | 0.060–0.100 | 0.016 |
| K4_s4_J_102501Z | s4J | F1 | loose | 49 | 1228899 | 0.074 @164.058 | 0.071 @1266.998 | 0.062 @5.648 | 0.057–0.098 | 0.016 |
| K4_s4_J_102501Z | s4J | F1 | registered_secondary | 30 | 1221759 | 0.083 @164.628 | 0.078 @165.148 | 0.058 @1.008 | 0.068–0.109 | 0.017 |
| K4_s4_J_102501Z | s4J | F1 | good_min5 | 47 | 1349859 | 0.128 @-833.292 | 0.100 @-841.882 | 0.062 @5.648 | 0.149–0.309 | 0.017 |
| K4_s4_J_102501Z | s4E | F1 | good | 47 | 387563 | 0.075 @8598.658 | 0.073 @8599.168 | 0.061 @2.648 | 0.060–0.100 | 0.018 |
| K4_s4_J_102501Z | s4E | F1 | loose | 49 | 383663 | 0.076 @445.688 | 0.070 @542.408 | 0.064 @2.538 | 0.057–0.098 | 0.018 |
| K4_s4_J_102501Z | s4E | F1 | registered_secondary | 30 | 454883 | 0.076 @80.908 | 0.076 @3693.048 | 0.068 @-16.512 | 0.068–0.109 | 0.019 |
| K4_s4_J_102501Z | s4E | F1 | good_min5 | 47 | 1169463 | 0.183 @9133.898 | 0.182 @9005.988 | 0.061 @2.648 | 0.149–0.309 | 0.025 |
| K5_s4_E_102501Z | s4E | F1 | good | 19 | 317369 | 0.130 @3190.668 | 0.127 @500.548 | 0.070 @14.468 | 0.092–0.152 | 0.030 |
| K5_s4_E_102501Z | s4E | F1 | loose | 35 | 318294 | 0.093 @3048.728 | 0.092 @3620.438 | 0.055 @-5.542 | 0.081–0.149 | 0.025 |
| K5_s4_E_102501Z | s4E | F1 | registered_secondary | 10 | 415449 | 0.149 @-488.432 | 0.131 @8272.518 | 0.096 @-10.882 | 0.118–0.158 | 0.036 |
| K5_s4_E_102501Z | s4E | F1 | good_min5 | 19 | 1078322 | 0.205 @9030.738 | 0.186 @9081.038 | 0.070 @14.468 | 0.124–0.266 | 0.035 |
| K5_s4_E_102501Z | s4J | F1 | good | 19 | 1165527 | 0.114 @1824.548 | 0.111 @-96.922 | 0.073 @29.798 | 0.092–0.152 | 0.025 |
| K5_s4_E_102501Z | s4J | F1 | loose | 35 | 1204886 | 0.117 @1299.058 | 0.107 @1298.098 | 0.060 @-7.052 | 0.081–0.149 | 0.022 |
| K5_s4_E_102501Z | s4J | F1 | registered_secondary | 10 | 1172819 | 0.148 @2325.488 | 0.138 @853.268 | 0.109 @-10.872 | 0.118–0.158 | 0.031 |
| K5_s4_E_102501Z | s4J | F1 | good_min5 | 19 | 1346019 | 0.134 @1361.508 | 0.125 @-508.332 | 0.073 @29.798 | 0.124–0.266 | 0.026 |
| K1_s2_J_220232Z | s2J | F2 | good | 3 | 137133 | 0.241 @3780.068 | 0.239 @3695.368 | 0.121 @13.018 | 0.205–0.322 | 0.065 |
| K1_s2_J_220232Z | s2J | F2 | loose | 31 | 147311 | 0.118 @3882.318 | 0.116 @3882.868 | 0.039 @-10.832 | 0.083–0.160 | 0.024 |
| K1_s2_J_220232Z | s2J | F2 | good_min5 | 3 | 137133 | 0.241 @3780.068 | 0.239 @3695.368 | 0.121 @13.018 | 0.205–0.322 | 0.065 |
| K1_s2_J_220232Z | s2E | F2 | good | 3 | 182956 | 0.260 @-890.282 | 0.258 @3422.718 | 0.167 @13.018 | 0.205–0.322 | 0.062 |
| K1_s2_J_220232Z | s2E | F2 | loose | 31 | 197103 | 0.109 @3698.318 | 0.106 @3697.768 | 0.038 @5.068 | 0.083–0.160 | 0.023 |
| K1_s2_J_220232Z | s2E | F2 | good_min5 | 3 | 182956 | 0.260 @-890.282 | 0.258 @3422.718 | 0.167 @13.018 | 0.205–0.322 | 0.062 |
| K2_s2_E_220040Z | s2E | F2 | good | 9 | 196855 | 0.168 @4294.168 | 0.157 @3011.168 | 0.082 @17.618 | 0.118–0.217 | 0.037 |
| K2_s2_E_220040Z | s2E | F2 | loose | 36 | 199701 | 0.090 @3463.468 | 0.086 @3462.418 | 0.048 @24.118 | 0.073–0.161 | 0.022 |
| K2_s2_E_220040Z | s2E | F2 | good_min5 | 9 | 211357 | 0.197 @4329.068 | 0.168 @4294.168 | 0.082 @17.618 | 0.132–0.217 | 0.037 |
| K2_s2_E_220040Z | s2J | F2 | good | 9 | 160537 | 0.199 @2946.118 | 0.180 @2946.818 | 0.056 @-9.332 | 0.118–0.217 | 0.036 |
| K2_s2_E_220040Z | s2J | F2 | loose | 36 | 147235 | 0.108 @3759.118 | 0.101 @3758.568 | 0.039 @24.168 | 0.073–0.161 | 0.022 |
| K2_s2_E_220040Z | s2J | F2 | good_min5 | 9 | 177344 | 0.199 @2946.118 | 0.180 @2946.818 | 0.056 @-9.332 | 0.132–0.217 | 0.038 |
| K3_s2_E_222046Z | s2E | F2 | good | 23 | 191689 | 0.275 @-260.382 | 0.139 @-3671.482 | 0.059 @24.068 | 0.086–0.155 | 0.025 |
| K3_s2_E_222046Z | s2E | F2 | loose | 52 | 199695 | 0.184 @-260.382 | 0.124 @-3671.482 | 0.046 @-5.882 | 0.070–0.126 | 0.019 |
| K3_s2_E_222046Z | s2E | F2 | registered_secondary | 10 | 194219 | 0.359 @-260.382 | 0.234 @-3671.482 | 0.073 @24.018 | 0.101–0.168 | 0.030 |
| K3_s2_E_222046Z | s2E | F2 | good_min5 | 23 | 229220 | 0.275 @-260.382 | 0.157 @-7170.432 | 0.059 @24.068 | 0.098–0.275 | 0.027 |
| K3_s2_E_222046Z | s2J | F2 | good | 23 | 131491 | 0.114 @2346.018 | 0.109 @2469.868 | — @None | 0.086–0.155 | 0.024 |
| K3_s2_E_222046Z | s2J | F2 | loose | 52 | 140234 | 0.096 @2749.168 | 0.089 @2748.618 | — @None | 0.070–0.126 | 0.019 |
| K3_s2_E_222046Z | s2J | F2 | registered_secondary | 10 | 157849 | 0.133 @-8678.632 | 0.131 @2728.418 | — @None | 0.101–0.168 | 0.030 |
| K3_s2_E_222046Z | s2J | F2 | good_min5 | 23 | 226471 | 0.505 @-260.382 | 0.189 @1891.768 | — @None | 0.098–0.275 | 0.031 |
| K4_s4_J_102501Z | s4J | F2 | good | 47 | 245781 | 0.067 @1622.768 | 0.062 @164.068 | 0.053 @5.868 | 0.056–0.103 | 0.013 |
| K4_s4_J_102501Z | s4J | F2 | loose | 49 | 245781 | 0.063 @1622.768 | 0.062 @164.068 | 0.053 @5.868 | 0.053–0.103 | 0.013 |
| K4_s4_J_102501Z | s4J | F2 | registered_secondary | 30 | 244362 | 0.067 @164.968 | 0.067 @1173.918 | 0.049 @5.518 | 0.055–0.097 | 0.015 |
| K4_s4_J_102501Z | s4J | F2 | good_min5 | 47 | 269973 | 0.089 @-852.832 | 0.080 @-817.782 | 0.053 @5.868 | 0.117–0.290 | 0.014 |
| K4_s4_J_102501Z | s4E | F2 | good | 47 | 77515 | 0.060 @445.668 | 0.060 @1591.368 | 0.059 @2.568 | 0.056–0.103 | 0.015 |
| K4_s4_J_102501Z | s4E | F2 | loose | 49 | 76735 | 0.064 @445.668 | 0.061 @2.568 | 0.061 @2.568 | 0.053–0.103 | 0.015 |
| K4_s4_J_102501Z | s4E | F2 | registered_secondary | 30 | 90979 | 0.070 @3693.118 | 0.066 @80.868 | 0.047 @-16.482 | 0.055–0.097 | 0.017 |
| K4_s4_J_102501Z | s4E | F2 | good_min5 | 47 | 233895 | 0.175 @9133.818 | 0.158 @9133.268 | 0.059 @2.568 | 0.117–0.290 | 0.021 |
| K5_s4_E_102501Z | s4E | F2 | good | 19 | 63479 | 0.111 @3190.668 | 0.109 @-96.432 | 0.059 @14.418 | 0.081–0.147 | 0.025 |
| K5_s4_E_102501Z | s4E | F2 | loose | 35 | 63662 | 0.081 @3048.718 | 0.079 @3620.368 | 0.044 @-5.582 | 0.069–0.140 | 0.021 |
| K5_s4_E_102501Z | s4E | F2 | registered_secondary | 10 | 83092 | 0.125 @-387.182 | 0.125 @-488.432 | 0.091 @-22.782 | 0.106–0.152 | 0.031 |
| K5_s4_E_102501Z | s4E | F2 | good_min5 | 19 | 215669 | 0.150 @9030.918 | 0.145 @1964.818 | 0.059 @14.418 | 0.098–0.255 | 0.029 |
| K5_s4_E_102501Z | s4J | F2 | good | 19 | 233110 | 0.106 @-96.882 | 0.102 @1524.618 | 0.060 @9.118 | 0.081–0.147 | 0.021 |
| K5_s4_E_102501Z | s4J | F2 | loose | 35 | 240979 | 0.092 @1298.868 | 0.087 @1297.918 | 0.042 @-6.882 | 0.069–0.140 | 0.018 |
| K5_s4_E_102501Z | s4J | F2 | registered_secondary | 10 | 234569 | 0.121 @-162.332 | 0.119 @618.118 | 0.079 @-26.532 | 0.106–0.152 | 0.026 |
| K5_s4_E_102501Z | s4J | F2 | good_min5 | 19 | 269205 | 0.108 @1361.518 | 0.106 @-96.882 | 0.060 @9.118 | 0.098–0.255 | 0.022 |

**M3, per-window bests and probes.** Largest cluster of per-window best lags agreeing within +-1 s, and the number of
windows with p_emp < 0.01 in each probe range (n = windows where the range is valid).

| segment | AM | feature | windows (good/loose) | largest ±1 s best-lag cluster good (lag) | loose (lag) | probe −262..−258 s: n p<0.01 / n | probe −7..−3 s: n p<0.01 / n |
|---|---|---|---|---|---|---|---|
| K1_s2_J_220232Z | s2J | F1 | 3/31 | 1 (-7952.462) | 2 (-7953.242) | 1/31 | 0/31 |
| K1_s2_J_220232Z | s2E | F1 | 3/31 | 1 (-834.852) | 1 (855.088) | 1/31 | 0/30 |
| K2_s2_E_220040Z | s2E | F1 | 9/36 | 1 (3881.268) | 1 (4751.508) | 0/35 | 1/36 |
| K2_s2_E_220040Z | s2J | F1 | 9/36 | 1 (-7738.492) | 1 (4706.048) | 0/35 | 0/35 |
| K3_s2_E_222046Z | s2E | F1 | 23/52 | 11 (-260.392) | 12 (-260.392) | 17/51 | 0/52 |
| K3_s2_E_222046Z | s2J | F1 | 23/52 | 9 (-260.392) | 10 (-260.392) | 11/17 | 0/4 |
| K4_s4_J_102501Z | s4J | F1 | 47/49 | 3 (713.558) | 3 (713.558) | 1/37 | 2/49 |
| K4_s4_J_102501Z | s4E | F1 | 47/49 | 2 (-215.742) | 2 (-215.742) | 1/37 | 1/49 |
| K5_s4_E_102501Z | s4E | F1 | 19/35 | 1 (8195.518) | 1 (8668.398) | 0/26 | 1/35 |
| K5_s4_E_102501Z | s4J | F1 | 19/35 | 1 (9147.128) | 1 (9047.578) | 0/26 | 2/35 |
| K1_s2_J_220232Z | s2J | F2 | 3/31 | 1 (3988.168) | 2 (3068.568) | 0/31 | 0/31 |
| K1_s2_J_220232Z | s2E | F2 | 3/31 | 1 (1229.568) | 1 (1259.318) | 1/31 | 1/30 |
| K2_s2_E_220040Z | s2E | F2 | 9/36 | 1 (4852.818) | 2 (2960.868) | 0/35 | 1/36 |
| K2_s2_E_220040Z | s2J | F2 | 9/36 | 1 (3982.368) | 1 (4139.618) | 0/35 | 0/35 |
| K3_s2_E_222046Z | s2E | F2 | 23/52 | 12 (-260.432) | 14 (-260.432) | 18/51 | 0/52 |
| K3_s2_E_222046Z | s2J | F2 | 23/52 | 9 (-260.382) | 10 (-260.382) | 12/17 | 0/4 |
| K4_s4_J_102501Z | s4J | F2 | 47/49 | 2 (713.518) | 2 (713.518) | 0/37 | 2/49 |
| K4_s4_J_102501Z | s4E | F2 | 47/49 | 1 (3225.168) | 1 (3225.168) | 1/37 | 3/49 |
| K5_s4_E_102501Z | s4E | F2 | 19/35 | 1 (8195.568) | 1 (8668.418) | 1/26 | 1/35 |
| K5_s4_E_102501Z | s4J | F2 | 19/35 | 1 (100.318) | 1 (716.168) | 1/26 | 2/35 |

**M3, per-window chance.** Median per-window best over a whole grid (good windows) for the 12 null grids, compared with
the own-receiver AM grid. A per-window best of 0.6-0.9 occurs by chance for music or stationary windows, which is why
single-window maxima are not evidence; only clusters at a common lag and the common-lag curve are.

| segment | AM grid | feature | null grids | per-window best over a whole null grid, good windows: median of medians | max over null grids |
|---|---|---|---|---|---|
| K1_s2_J_220232Z | null | F1 | 12 | 0.426 | 0.625 |
| K1_s2_J_220232Z | own (s2J) | F1 | - | 0.427 | 0.616 |
| K2_s2_E_220040Z | null | F1 | 12 | 0.468 | 0.712 |
| K2_s2_E_220040Z | own (s2E) | F1 | - | 0.453 | 0.688 |
| K3_s2_E_222046Z | null | F1 | 12 | 0.413 | 0.931 |
| K3_s2_E_222046Z | own (s2E) | F1 | - | 0.599 | 0.887 |
| K4_s4_J_102501Z | null | F1 | 12 | 0.420 | 0.886 |
| K4_s4_J_102501Z | own (s4J) | F1 | - | 0.440 | 0.838 |
| K5_s4_E_102501Z | null | F1 | 12 | 0.433 | 0.784 |
| K5_s4_E_102501Z | own (s4E) | F1 | - | 0.424 | 0.690 |
| K1_s2_J_220232Z | null | F2 | 12 | 0.394 | 0.642 |
| K1_s2_J_220232Z | own (s2J) | F2 | - | 0.381 | 0.578 |
| K2_s2_E_220040Z | null | F2 | 12 | 0.401 | 0.701 |
| K2_s2_E_220040Z | own (s2E) | F2 | - | 0.385 | 0.632 |
| K3_s2_E_222046Z | null | F2 | 12 | 0.370 | 0.880 |
| K3_s2_E_222046Z | own (s2E) | F2 | - | 0.548 | 0.846 |
| K4_s4_J_102501Z | null | F2 | 12 | 0.368 | 0.783 |
| K4_s4_J_102501Z | own (s4J) | F2 | - | 0.370 | 0.723 |
| K5_s4_E_102501Z | null | F2 | 12 | 0.388 | 0.695 |
| K5_s4_E_102501Z | own (s4E) | F2 | - | 0.374 | 0.616 |

### M3 reading

- **K3 (s2 Edogawa 222046Z, failed run): a strong match at L = -260.39 s, outside the +-30 s registered range.** Own-receiver
  common-lag peak 0.306 (good, 23 windows; F2 0.275 at -260.38), 0.409 (registered secondary, 10 windows; F2 0.359),
  0.203 (loose, 52 windows), against null maxima 0.095-0.162 / 0.131-0.182 / 0.080-0.131 over the same number of lags.
  Runner-up at L = -3671.48 s (0.165 good, 0.286 registered secondary), which is -260.39 - 3411.09 s, the same item one AM
  airing earlier (see supplement). With JL1EDU AM (which ends at 22:22:34 UTC) only the min5 rule has enough windows:
  0.546 (F1) / 0.505 (F2) at -260.39. Per-window: 11 of 23 good windows (12 of 52 loose) have their best lag at
  -260.39 +- 1 s (F2: 12 / 14 at -260.43); 9 with JL1EDU AM. Within +-30 s the best common-lag value is 0.070 (good) at +24.0 s.
- **K1, K2, K4, K5: no common-lag peak above the null over the whole testable lag range**, no per-window best-lag cluster
  larger than 3 (null clusters reach 3-4), and 0-2 windows with p_emp < 0.01 in either probe (chance: about 1 % of
  windows). K4 good 0.076 at +620 s (null 0.060-0.100); K5 good 0.130 at +3191 s (null 0.092-0.152); K1 good 0.294
  at -6815 s (3 windows, null 0.241-0.334); K2 good 0.210 at +4294 s (null 0.137-0.226). good_min5 rows: K4 0.128 (below
  its null 0.149-0.309), K5 0.205 (inside 0.124-0.266); K2 0.253 at +4328.8 s is marginally above its null range
  (0.154-0.242), but only 5 of the 9 good windows have AM at that lag (the rest run past the end of the s2 Edogawa AM) and
  no per-window cluster supports it.
- Exception inside K1: windows 1086.0 and 1105.2 s (DRM 22:20:47-22:21:26 UTC, the same DRM time as K3's first windows) have
  their probe maximum at exactly -260.392 s (F1 own AM 0.453 / 0.360, p_emp 0.038 / 0.012; with Edogawa AM 0.366 / 0.443,
  p_emp 0.084 / 0.0012).
- **Testable range in s4.** The s4 AM starts with the keyed segments (JL1EDU AM 10:25:03, keyed 10:25:02.8 / 10:25:07.6).
  The K4 common-lag curve covers L = -240.9 .. +12048.1 s; per window, negative lags reach only down to about minus the
  window start (about -30 s for the first window and -950 s for the last). A DRM delay of the s4 content by more than
  about 4 minutes (common-lag rule) to 16 minutes (individual late windows) relative to the AM cannot be tested in s4.
  Positive lags (AM later than DRM) up to +3.3 h are covered and show nothing.

### Derived K3 numbers (`derived_k3_shared_stretch`)

From the per-window probe (-262..-258 s) with own-receiver AM, F1 (F2 in brackets):

- 17 of 51 windows have p_emp < 0.01 (F2 18), at keyed 30.0-567.6 s: 30.0, 49.2, 68.4, 106.8, 145.2, 164.4, 183.6, 222.0,
  298.8, 318.0, 375.6, 394.8, 490.8, 510.0, 529.2, 548.4, 567.6 (F2 adds 279.6). Probe values of these windows 0.383-0.849,
  median 0.592 (F2 0.500).
- Their lag is -260.392 s (median, windows before keyed 450 s; F2 -260.382) and -260.042 s from 450 s on (F2 -260.032): a
  0.35 s step between the windows at keyed 433.2 s (probe maximum still at -260.38, p_emp 0.11) and 452.4 s (-260.05),
  i.e. near DRM 22:28:22 UTC (AM about 22:24:02 UTC). The AM file
  in that stretch (am-20261203T222046Z) is continuous; its receipt shows 179991 of 180000 packets timestamped and a
  maximum timestamp jump of 27.3 us (`timing_receipts.json`; 29.0 us maximum over all 52 AM files of sessions 2-4).
  The keyed time axis moves in 1.2 s group steps. So the 0.35 s step is in the programme content (e.g. a re-cut or
  different playout of the item), not a recording-timing artifact. The window at 241.2 s has no probe value because its
  AM falls into the 5.5 s gap between am-20261203T220040Z and am-20261203T222046Z; windows on both sides of that gap
  match at the same -260.39 s, so the two AM files are placed consistently.
- Mean of the per-window maximum within -262..-258 s over the registered secondary windows: 0.583 (9 windows with a value;
  F2 0.533). The registered statistic is a single common lag, so the step costs it: 0.409 at -260.39 s.
  The same mean for K4 / K5 registered secondary windows: 0.138 / 0.120 (F2 0.113 / 0.102), chance level.
- Shared stretch: DRM about 22:20:47 to 22:30:37 UTC (K1 windows 1086/1105 and K3 windows 30-567.6 s), i.e. AM about
  22:16:27 to 22:26:20 UTC. After about 22:30:30 UTC the DRM is music-coded (selection.json speech types) and nothing matches.
- K4 had 1 window (798.0 s, L -259.62) and K5 1 window (F2: 740.4 s) with p_emp < 0.01 in this probe: chance level.

## M4: repeat search over all AM of sessions 1-4

Every loose window of each keyed segment against every AM grid of sessions 1-4 (s1 J; s2, s3, s4 J and E) at all lags;
the top 5 per-window peaks per grid (at least 5 s apart) are kept as hits. Chance: the same against the time-reversed
grids (per-window best over all reversed grids: maximum and 95th percentile), and the same cluster count on reversed-grid
hits. Cluster = hits on the same grid whose offsets (AM time - DRM time) agree within +-1 s, counted in distinct windows.

| segment | feature | loose windows | best single hit (window, grid, AM time, offset s) | reversed-null per-window max / p95 | windows above reversed max | largest clusters (n windows, grid, offset s, mean corr) | largest reversed-null cluster |
|---|---|---|---|---|---|---|---|
| K1_s2_J_220232Z | F1 | 31 | 0.7779 (356.4, s3J, 2026-12-04T00:37:38.070Z, 8940.438) | 0.7782 / 0.7297 | 0 | 2, s2J, 3789.028, 0.713; 2, s3E, 8489.648, 0.6764; 2, s2J, 3197.518, 0.6599 | 2 |
| K2_s2_E_220040Z | F1 | 36 | 0.8418 (625.2, s3E, 2026-12-04T00:58:06.730Z, 9947.098) | 0.8506 / 0.7313 | 0 | 2, s3J, 14947.378, 0.6813; 2, s4J, 44560.228, 0.643; 2, s3J, 15041.798, 0.6374 | 3 |
| K3_s2_E_222046Z | F1 | 52 | 0.9013 (817.2, s4J, 2026-12-04T10:27:08.050Z, 42761.218) | 0.9307 / 0.7878 | 0 | 17, s2E, -260.042, 0.5864; 11, s2J, -260.402, 0.5439; 8, s2E, -3671.482, 0.4249 | 3 |
| K4_s4_J_102501Z | F1 | 49 | 0.8862 (145.2, s1J, 2026-12-03T13:58:08.400Z, -73759.632) | 0.8243 / 0.6983 | 1 | 3, s4J, 713.558, 0.5487; 3, s4J, 435.218, 0.5185; 3, s4J, 65.338, 0.4868 | 3 |
| K5_s4_E_102501Z | F1 | 35 | 0.9295 (49.2, s3J, 2026-12-04T03:22:01.510Z, -25435.322) | 0.8964 / 0.7846 | 1 | 3, s1J, -76031.912, 0.3957; 3, s1J, -75941.992, 0.3782; 3, s4J, 3.568, 0.3405 | 3 |
| K1_s2_J_220232Z | F2 | 31 | 0.7515 (356.4, s3J, 2026-12-04T00:37:38.050Z, 8940.418) | 0.736 / 0.6648 | 1 | 3, s2J, 3699.518, 0.4974; 3, s2J, 3781.918, 0.4245; 2, s3E, 11953.218, 0.5904 | 2 |
| K2_s2_E_220040Z | F2 | 36 | 0.8173 (625.2, s3J, 2026-12-04T00:37:34.350Z, 8714.718) | 0.8234 / 0.6972 | 0 | 2, s3J, 10073.568, 0.71; 2, s3J, 19693.318, 0.6544; 2, s3J, 14947.968, 0.6534 | 3 |
| K3_s2_E_222046Z | F2 | 52 | 0.8705 (817.2, s3J, 2026-12-04T02:24:44.300Z, 13817.468) | 0.8969 / 0.7526 | 0 | 17, s2E, -260.382, 0.5391; 11, s2J, -260.382, 0.4993; 6, s2E, -3671.532, 0.3626 | 3 |
| K4_s4_J_102501Z | F2 | 49 | 0.7829 (145.2, s3J, 2026-12-04T02:28:59.450Z, -28708.582) | 0.7727 / 0.6078 | 2 | 3, s3E, -35963.482, 0.4859; 3, s4J, 713.518, 0.4709; 3, s2J, -40524.782, 0.3893 | 4 |
| K5_s4_E_102501Z | F2 | 35 | 0.9236 (49.2, s3J, 2026-12-04T03:22:01.500Z, -25435.332) | 0.8875 / 0.7272 | 2 | 3, s1J, -74964.082, 0.3831; 2, s2E, -41034.182, 0.6731; 2, s2J, -39822.482, 0.6089 | 2 |

Reading: the only multi-window clusters clearly above the reversed null (3-4 windows) are K3's: 17 windows at
s2 Edogawa -260.04 (mean 0.586; F2 17 at -260.38, 0.539), 11 at s2 JL1EDU -260.40 (F2 11), and 8 at s2 Edogawa -3671.48
(mean 0.425; F2 6). The best single hits of all segments (0.75-0.93) are no higher than the best reversed-grid hits
(0.74-0.93). At most 1-2 windows per segment exceed the reversed maximum, by 0.01-0.06: K4 145.2 s (F1 0.886, s1 JL1EDU,
offset -73759.6 s; with F2 the same window hits s3 JL1EDU at -28708.6 s instead), K5 49.2 s (F1 0.930 / F2 0.924, s3 JL1EDU
AM 03:22:01 UTC, offset -25435.3 s), K5 126.0 s (F2 0.897, s3 JL1EDU AM 03:22:09, -25504.9 s), K4 298.8 s (F2 0.778, s3
JL1EDU, -25431.6 s), K1 356.4 s (F2 0.752, s3 JL1EDU, +8940.4 s). The K4/K5 hits near s3 JL1EDU 03:22-03:26 UTC do not
share an offset within +-1 s (two K5 windows 77 s apart in DRM time map to AM times 7 s apart), so they read as repetitive
music matching rather than a time-consistent repeat; a repeated music item there cannot be excluded from single windows.
No multi-window repeat of K1, K2, K4 or K5 content was found anywhere in the AM of sessions 1-4.

## Supplement: AM self-repeat (`supp_am_self_repeat`)

The s2 AM stretch that matched K3 (AM 22:16:50-22:26:30 UTC, 19.2 s windows) slid over the whole s2 AM of the same and the
other receiver (same receiver: lags within +-30 s excluded); per-window top 3 peaks (5 s apart).

| source -> target | windows | largest best-lag cluster (+-1 s) at lag (F1) | windows with a top-3 hit at -3411.1 +- 2 s (F1) | F2 cluster at lag | F2 top-3 hits |
|---|---|---|---|---|---|
| Edogawa -> Edogawa | 29 | 19 at -3411.09 s | 20 | 18 at -3411.10 | 19 |
| Edogawa -> JL1EDU | 29 | 15 at 0.00 s (same time, other receiver) | 14 | 15 at +0.05 | 12 |
| JL1EDU -> Edogawa | 17 | 14 at 0.00 s | 15 | 15 at -0.05 | 15 |
| JL1EDU -> JL1EDU | 17 | 6 at -3411.09 s | 7 | 7 at -3411.10 | 8 |

The AM itself aired the same roughly 10-minute item twice, 3411.1 s apart (about 21:19:36-21:29:29 and 22:16:27-22:26:20 UTC),
and the DRM aired it once more, 260.4 s after the second AM airing. (JL1EDU has only 17 source windows because its AM
file ends at 22:22:34, and its carrier was weaker at 21:20, M1.) No dedicated null was run for this supplement; the M4
reversed-null clusters (at most 3-4 windows) are the relevant comparison.

## M5: speech/music descriptors and keyed reports

Per keyed 19.2 s window (AM taken at the same station time, L = 0, own receiver and other receiver), on the F1
envelope: pause fraction = share of 10 ms frames more than 20 dB below the window's 95th percentile; 2-8 Hz modulation
share = power in 2-8 Hz / power in 0.5-20 Hz of the Hann-windowed, mean-removed envelope spectrum; range = p95 - p10 (dB). Classification rule calibrated on the keyed
audio: speech-like iff mod share > 0.315 (midpoint of the keyed speech-coded / music-coded medians). DRM codec labels from
selection.json speech_types per window (>= 0.9 speech, <= 0.1 music, otherwise mixed; no label below 480 received
words). AUCs and agreements use good windows with a speech or music label.

Calibration on keyed audio (K3-K5 good windows, 62 speech-coded / 21 music-coded): mod share medians 0.442 vs 0.188,
AUC 0.898; pause fraction 0.600 vs 0.115, AUC 1.000. Per segment keyed AUC vs codec label: pause 1.0 / 1.0 / 1.0, mod share
1.0 / 0.79 / 1.0 (K3 / K4 / K5). So the keyed audio has the speech/music structure the encoder signalled.

| segment | codec speech / music windows | AUC AM own: mod share / pause | AUC AM other (mod / pause) | agreement codec vs AM-own class | agreement codec vs keyed class | agreement keyed vs AM-own class (good windows) | AM own median pause / range p95-p10 dB | keyed median pause / range dB |
|---|---|---|---|---|---|---|---|---|
| K1 | - | - | - | - | - | 1.00 (3 windows) | - | - |
| K2 | - | - | - | - | - | 0.56 | 0.229 / 21.8 | 0.590 / 45.8 |
| K3 | 17 / 1 | 0.47 / 0.76 | - | 0.72 | 1.00 | 0.74 | 0.039 / 17.7 | 0.549 / 46.3 |
| K4 | 32 / 14 | 0.40 / 0.53 | 0.60 / 0.50 | 0.50 | 0.76 | 0.51 | 0.000 / 10.2 | 0.565 / 49.8 |
| K5 | 13 / 6 | 0.69 / 0.54 | 0.27 / 0.57 | 0.58 | 0.84 | 0.42 | 0.000 / 8.3 | 0.601 / 50.5 |

Pause fraction is not comparable across channels: the AM envelope range is 8-22 dB against 46-50 dB for keyed audio (AM
AGC/noise floor), so AM pause fraction is near 0. Class sequences per window (S speech-like / M music-like; codec S/M/x
mixed; '.' no data) are stored in results_b.json. K3: AM own class turns music-like at window 15 (keyed 318 s, 22:26:08 UTC)
and the codec label turns music at window 29 (586.8 s, 22:30:36 UTC), about 270 s apart, consistent with the -260 s match.
K4/K5: AM own and codec classes agree at chance level (0.50 / 0.58), consistent with different programmes.

Keyed reports (report.json; fractions of timeline slots unless stated):

| segment | timeline groups | groups with data (frac) | exact role-0 | role-1 fill | received hidden/unkeyed | erased/concealed | audio share of received slots | presence source |
|---|---|---|---|---|---|---|---|---|
| K1 | 993 | 457 (0.460) | 0.068 | 0.061 | 0.244 | 0.871 | 0.346 | audio proxy |
| K2 | 939 | 580 (0.618) | 0.091 | 0.082 | 0.325 | 0.827 | 0.347 | native_runs |
| K3 | 997 | 817 (0.820) | 0.142 | 0.110 | 0.465 | 0.748 | 0.352 | native_runs |
| K4 | 919 | 832 (0.905) | 0.201 | 0.138 | 0.549 | 0.661 | 0.382 | native_runs |
| K5 | 970 | 569 (0.587) | 0.102 | 0.072 | 0.339 | 0.826 | 0.339 | native_runs |

About a third of received slots carry audio (role-0 exact plus role-1 fill); the hidden role is concealed. From spot
checks during exploration (not stored in results_b.json): absent groups render as low-level comfort-noise-like output
(about -60 to -75 dBFS, frame-to-frame std about 1 dB), not digital silence; the service label in rx/report.json is
"조선중앙제2라지오방송" (the second programme); the SDC time entity carries local time labelled as UTC (e.g. 07:01Z at
22:01 UTC).

## Hypotheses (descriptive)

- **Leading (DRM = second programme, 6100 AM = first programme):** consistent with everything measured. K1, K2, K4, K5
  match the AM at no testable lag (M3) and nowhere in sessions 1-4 (M4); the service label names the second programme; the
  AM programme is common to both receivers (M1). The one match (K3) is a shared ~10-minute item, not a common feed: outside
  it, K3 does not match either, and codec/AM classes diverge.
- **(a) delay outside +-30 s:** for K3 the shared item appears at L = -260.4 s (with a 0.35 s step mid-item); this is
  not a constant network delay (no match elsewhere in s2 at that lag, M3/M4). In s4, delays of the DRM by more than about
  4-16 minutes cannot be tested (AM starts with the keyed segment); positive lags to +3.3 h show nothing.
- **(b) AM is noise or another station:** not supported for the failed runs; the two receivers agree at L = 0 in s2 22:00-22:22
  (0.78-0.81) and s4 10:25-10:45 (0.38 / 0.50 F1 / F2, low modulation depth), and the s2 AM shares an item with the DRM.
  Late s2 and s3 AM disagree across receivers despite strong carrier lines (not failed runs).
- **(c) keyed audio garbled:** not supported. Decode identical across receivers (M2, 0.93-1.00 where both have data); keyed
  audio carries the signalled speech/music structure (M5, AUC 1.0 pause, 0.79-1.0 mod share); K3 keyed audio matches
  AM content at per-window 0.38-0.85.
- **(d) time-shifted repeat:** K3's match is a repeat: the AM aired the item at about 21:20 and 22:16 UTC and the DRM about 22:21
  UTC. No other repeats (M4).

## Caveats

- K1 group presence is an audio proxy (agreement 0.81 with native_runs elsewhere); K1 has only 3 good windows.
- s4 cannot test DRM-later-than-AM delays beyond about 4 minutes (common lag) / up to 16 minutes (late windows).
- M2 shows decode determinism, not that the audio is broadcast audio; M3 (K3) and M5 supply that evidence.
- Session 1 AM is placed by filename stamp. In sessions 2-4 the first-sample time differs from the stamp by -2.2 to +5.8 s
  (median +2.3 s, 52 files), so session-1 times carry a few seconds of uncertainty. Session 1 is used only in nulls and M4,
  where this affects absolute offsets, not cluster detection within one grid.
- p_emp blocks are consecutive blocks of valid lags of the own-session curve and include the true lag region of other
  windows; with few windows per segment, probe counts are descriptive.
- Per-window maxima of 0.6-0.9 are common at chance (music, stationary windows); only clusters and common-lag curves are used
  as evidence.
