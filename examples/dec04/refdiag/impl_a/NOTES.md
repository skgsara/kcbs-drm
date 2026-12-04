# Reference-check diagnosis, implementation A (descriptive; decides nothing)

Sessions 2-4 are development data now that the capture test has ended. This note lists every number in
`results_a.json` and how it was computed. All correlations are on `score_capture.log_envelope` (imported, not
copied): 300-3400 Hz band-pass, 10 ms RMS, log10. "Window correlation" is score_capture's formula: the
normalised dot product of a mean-removed 19.2 s (1920-frame) keyed window with the mean-removed AM segment.
The implementation computes it with FFTs (`common.ncc_all`). It matches the direct formula to 4.6e-12 on 2,000
random checks. Where a segment is numerically constant (digital silence in a keyed render, up to 32 s in s4
Edogawa), it returns 0, as the direct formula does.

Inputs read: `work/cap-dec03/eval-s{2,3,4}{,-edo}/` (am-*.wav and json, keyed-*/keyed.wav, report.json,
ref_check.json, centre.txt), and `work/amend2-dryrun-s1e/am-*` (session 1 AM, M4 only). Timing came from the 6100
kHz JSON receipts in `raw-s2|s3|s4`. The `.timing.csv` was opened only to confirm `t0` for the three failed
runs. The registered `score_capture.select()` and `ref_check.check()` were called; they read keyed-*/rx/transport
and keys.npz themselves. No raw I/Q recording was opened. Outputs are in `work/refdiag/a/` (m0-m5 JSON, envelope
cache `env/`, select() cache). Reproduce with `sh examples/dec04/refdiag/impl_a/run_all.sh`. It takes about 4-5
CPU-minutes under nice 19, with at most 2 workers.

## Time base
- **AM sample 0**: t0 = first_timestamp_unix_ns/1e9 − first_timestamp_sample/48000 from the receipt. This equals
  `score_capture.station_t0`; checked on the three failed runs, with difference 0.
- **Keyed sample 0**: the counter clock `T_REF + (first_counter − 44,000,000)·1.2 s` (amend2/counter_centre.py).
- **Check**: t_first − t0 reproduces centre.txt exactly: 0.2, −0.334 and 3.819 s.
- **Session 1 AM**: uses the file-name stamp (±2 s), because its receipts are not among the allowed inputs.
- **"lag"**: lag = D − centre in the registered notation, relative to the counter-clock expectation. Negative
  means the AM carried the content before the DRM render did. November 28 and session 1 put the normal
  DRM-vs-AM lag at about −5.3 and −4.45 s.
- **Session grids** (`common.session_grid`): one receiver's AM envelopes of one session, laid on a 10 ms
  station-time grid. Gaps are masked. A window that touches a gap is excluded at that shift.

## M0: regression (m0_regression.py → m0.json)
`ref_check.check()` re-run on the registered keyed dir, am.wav and centre:

| run | peak | runner-up beyond 0.5 s | offset / runner-up offset (s) | primary windows | max abs diff vs registered |
|---|---|---|---|---|---|
| s2 Edogawa 222046Z | 0.093218 | 0.086703 | −26.171 / 24.19 | −0.0333, 0.0276 | 8.3e-17 |
| s4 JL1EDU 102501Z | 0.057963 | 0.055636 | 0.673 / 5.13 | 0.0930, −0.1691 | 8.3e-17 |
| s4 Edogawa 102501Z | 0.098120 | 0.086531 | −7.061 / −15.59 | 0.0146, 0.0515 | 1.1e-16 |

- **Windows**: the same as registered (10, 30 and 10 secondary). `all_reproduced = true`.
- **Independent check**: this implementation's FFT machinery, on am.wav with the registered windows and
  centre ± 30 s, gives the same peaks to ≤ 2.5e-15 (m3.json `registered_reproduction`).

## M1: cross-receiver AM agreement (m1_am_cross.py → m1.json)
**Method.** Every JL1EDU/Edogawa AM pair of sessions 2-4 that overlaps by at least 49.2 s.
- **Windows**: JL1EDU 19.2 s windows, tiled every 19.2 s, placed so that the whole ±15 s lag range lies in the
  Edogawa file.
- **Expected shift**: s0 = round((t0_jl − t0_edo)·100).
- **(i)**: the mean over windows of the window correlation at a common lag (the registered statistic),
  maximised over ±15 s. Parabola-refined. The runner-up is the best more than 0.5 s from the peak.
- **(ii)**: each window's best over the 3001 lags.
- **Null**: the same windows against the time-reversed Edogawa segment.
- **Carrier**: each file's minimum block figures over the 60 s blocks that intersect the overlap
  (over-median / re-other, dB).

| s | JL1EDU | Edogawa | overlap s | n | common-shift peak (lag, refined s) | runner-up | rev-null peak | per-window best p25/p50/p75 | null p50 | JL carrier | Edo carrier |
|---|---|---|---|---|---|---|---|---|---|---|---|
| s2 | 202236Z | 202929Z | 344.8 | 16 | 0.619 (0, 0.004) | 0.221 | 0.055 | 0.553/0.688/0.772 | 0.359 | 40.8/−4.4 | 40.8/−4.1 |
| s2 | 202236Z | 203825Z | 63.9 | 2 | 0.502 (0, 0.004) | 0.271 | 0.131 | 0.492/0.502/0.513 | 0.317 | 39.9/−8.4 | 43.9/−3.1 |
| s2 | 210230Z | 210026Z | 1075.8 | 55 | 0.700 (0, 0.004) | 0.028 | 0.025 | 0.641/0.709/0.788 | 0.203 | 28.8/−15.4 | 29.4/−17.3 |
| s2 | 210230Z | 212030Z | 118.7 | 5 | 0.567 (0, 0.004) | 0.105 | 0.096 | 0.400/0.502/0.693 | 0.208 | 32.8/−9.2 | 42.1/1.5 |
| s2 | 212237Z | 212030Z | 1074.7 | 55 | 0.535 (0, 0.003) | 0.073 | 0.029 | 0.401/0.555/0.682 | 0.263 | 32.8/−11.8 | 39.6/−8.3 |
| s2 | 212237Z | 214035Z | 119.8 | 5 | 0.265 (0, 0.002) | 0.164 | 0.170 | 0.265/0.281/0.433 | 0.311 | 41.2/−2.6 | 39.7/−4.4 |
| s2 | 214243Z | 214035Z | 1073.8 | 55 | 0.441 (0, 0.003) | 0.102 | 0.043 | 0.385/0.456/0.582 | 0.310 | 36.1/−10.4 | 37.1/−10.7 |
| s2 | 214243Z | 220040Z | 105.8 | 4 | 0.835 (0, 0.003) | 0.107 | 0.147 | 0.777/0.822/0.880 | 0.238 | 50.2/8.3 | 52.6/18.2 |
| s2 | 220232Z | 220040Z | 1089.6 | 55 | 0.781 (0, 0.003) | 0.041 | 0.024 | 0.764/0.798/0.835 | 0.223 | 46.0/17.2 | 50.4/19.3 |
| s2 | 220232Z | 222046Z | 105.0 | 4 | 0.786 (0, 0.003) | 0.092 | 0.131 | 0.727/0.772/0.831 | 0.209 | 52.6/24.5 | 55.3/26.5 |
| s2 | 230204Z | 230057Z | 1134.3 | 58 | 0.170 (0, 0.001) | 0.081 | 0.107 | 0.430/0.528/0.673 | 0.557 | 42.3/−7.5 | 39.4/−9.0 |
| s2 | 230204Z | 232103Z | 60.4 | 2 | 0.603 (11.56) | 0.575 | 0.510 | 0.604/0.610/0.615 | 0.522 | 42.8/−2.0 | 46.4/−0.8 |
| s2 | 232211Z | 232103Z | 469.0 | 23 | 0.167 (0, 0.001) | 0.120 | 0.097 | 0.477/0.566/0.654 | 0.515 | 41.6/−6.0 | 43.6/−3.5 |
| s3 | 002500Z | 002500Z | 1199.0 | 60 | 0.093 (0, 0.001) | 0.043 | 0.060 | 0.446/0.534/0.638 | 0.526 | 40.2/−2.7 | 44.6/−4.9 |
| s3 | 004507Z | 004508Z | 1198.2 | 60 | 0.092 (15.0, edge) | 0.083 | 0.118 | 0.406/0.480/0.588 | 0.499 | −5.1/−52.0 | −8.1/−58.7 |
| s4 | 102501Z | 102501Z | 1188.4 | 60 | 0.381 (0, 0.004) | 0.126 | 0.034 | 0.355/0.411/0.553 | 0.345 | 43.9/35.2 | 41.6/33.9 |
| s4 | 104500Z | 104500Z | 1070.7 | 54 | 0.408 (0, 0.005) | 0.084 | 0.048 | 0.381/0.449/0.541 | 0.336 | 41.8/−0.7 | 37.3/−0.8 |
| s4 | 110500Z | 111736Z | 433.7 | 21 | 0.385 (0, 0.004) | 0.066 | 0.080 | 0.356/0.430/0.520 | 0.277 | 29.4/−8.4 | 25.7/−9.1 |
| s4 | 112500Z | 112500Z | 1162.8 | 59 | 0.393 (0, 0.004) | 0.027 | 0.035 | 0.319/0.376/0.500 | 0.251 | 28.0/−10.7 | 29.7/−8.9 |
| s4 | 120500Z | 120500Z | 1186.8 | 60 | 0.668 (0, 0.003) | 0.036 | 0.030 | 0.611/0.682/0.742 | 0.215 | 26.3/−12.8 | 28.9/−10.8 |
| s4 | 122500Z | 123857Z | 353.0 | 16 | 0.591 (0, 0.002) | 0.193 | 0.117 | 0.517/0.641/0.720 | 0.320 | 34.8/−6.2 | 33.6/−5.9 |
| s4 | 124500Z | 124858Z | 698.1 | 35 | 0.417 (0, 0.002) | 0.117 | 0.055 | 0.351/0.439/0.597 | 0.310 | 33.9/−7.5 | 36.8/−2.9 |
| s4 | 130500Z | 131736Z | 427.9 | 20 | 0.581 (0, 0.002) | 0.046 | 0.035 | 0.549/0.594/0.616 | 0.185 | 21.6/−17.4 | 19.9/−19.4 |
| s4 | 134500Z | 135205Z | 349.0 | 16 | 0.575 (0, 0.002) | 0.034 | 0.033 | 0.536/0.564/0.620 | 0.173 | −7.9/−49.2 | −6.2/−46.2 |

**Pooled per-window values (800 windows)**, as the median at each pair's common peak, by the lower of the two
files' re-other figures at the window:

| lower re-other | windows | median at common peak |
|---|---|---|
| ≥ 10 dB | 160 | 0.547 |
| 0-10 dB | 70 | 0.302 |
| −10-0 dB | 424 | 0.480 |
| < −10 dB | 146 | 0.476 |

The per-window best medians are 0.52-0.57 in every bin, against reversed-null medians of 0.25-0.44.

**Reading.**
- **The AM channel is common to both receivers.**
  - **Clear**: in 18 of 24 pairs the AM channel is one programme at both receivers, with a clear peak at lag 0
    (0.38-0.83, runner-up ≤ 0.27).
  - **Weak**: 4 more pairs peak at lag 0 only weakly (0.09-0.26).
  - **No peak**: 2 pairs have no peak inside ±15 s (2 and 60 windows).
  - **Timing**: all 22 lag-0 peaks are at 0.00 s on the 10 ms grid, and at +0.001 to +0.005 s refined. The
    receivers' receipt timestamps therefore agree to a few ms.
- **This includes blocks without a KCBS carrier.** In s4 13:45, with no KCBS carrier, agreement is 0.575: the
  coherent detector then passes whatever station dominates.
- **So agreement does not identify the programme as KCBS's.**
- **The failed runs' segments.**
  - s4 10:25 (KCBS dominant by 34-35 dB): 0.381.
  - s2 22:02-22:20 (KCBS dominant by 17-26 dB): 0.78.
- **Exceptions with no common programme.** s2 23:02 (0.170) and 23:22 (0.167), and s3 00:25 (0.093), all show
  per-window bests at null level. These are blocks where the KCBS carrier is 40-45 dB over the median but
  3-9 dB below another carrier.

## M2: cross-receiver DRM agreement (m2_drm_cross.py → m2.json)
**Method.**
- **Expected shift**: s0 = (first_counter_ref − first_counter_other)·120 frames, which is exact.
- **Windows**: from the JL1EDU render's select() tiling. 'eligible' is the passage rule; 'keyed8' is ≥ 8 of 16
  groups keyed.
- **Statistic**: the registered one over s0 ± 120 s (24,001 shifts).
- **Null**: the other render, time-reversed.

| pair | set (n) | peak (lag s) | runner-up (lag) | reversed-null peak | per-window at s0: p25/p50/p75/max |
|---|---|---|---|---|---|
| s4 JL1EDU vs s4 Edogawa | eligible (32) | 0.394 (0.00) | 0.056 (−94.48) | 0.060 | 0.022/0.386/0.676/0.998 |
| s4 JL1EDU vs s4 Edogawa | keyed8 (48) | 0.346 (0.00) | 0.064 (25.2) | 0.052 | 0.002/0.259/0.604/0.998 |
| s2 JL1EDU 220232Z vs Edogawa 220040Z | eligible (3) | 0.247 (0.00) | 0.193 | 0.193 | 0.138/0.337/0.401/0.465 |
| s2 JL1EDU 220232Z vs Edogawa 220040Z | keyed8 (12) | 0.250 (0.00) | 0.145 | 0.184 | −0.013/0.328/0.463/0.692 |
| s2 JL1EDU 220232Z vs Edogawa 222046Z | keyed8 (1) | 0.728 (0.00) | 0.336 | 0.353 | 0.728 |

**s4 split by keying** (the "other" count is for the tile that covers the same first group):

| windows | eligible set | keyed8 set |
|---|---|---|
| both renders ≥ 11 keyed groups | median 0.900 (n=7) | median 0.796 (n=14) |
| other render ≤ 3 keyed groups | median 0.029 (n=17) | median 0.032 (n=23) |

**Reading.** Where both receivers keyed the window, the two renders agree at 0.90-0.998, at exactly the
counter-clock lag. The method and the renders are consistent across receivers. Where one render is concealment,
the agreement is about 0.

## M3: AM vs DRM over all session lags (m3_am_drm_wide.py → m3.json)
**Method.**
- **Windows**: select() tiles. 'keyed12' is ≥ 12 keyed groups in any codec mode; 'eligible' is the passage rule;
  'registered_secondary' is used for the three failed runs.
- **Statistic**: the registered mean over windows at a common shift, generalised to masked grids. A window on a
  gap is excluded at that shift, and at least half the windows are required.
- **Shifts**: every shift allowed by the session grid, about 0.6-1.3 million per target.
- **Targets**: own = the same receiver's session AM; other = the other receiver's.
- **Nulls** (same windows, all shifts of the null target):
  - reversed = own grid time-reversed;
  - other_day = the same receiver's grid of s4 for s2 keyed, or of s2 for s4 keyed;
  - s3 = session 3's JL1EDU grid.
- **Null columns**: max over all shifts / max over the first n shifts, where n is the real count.

**Results** (n = windows; peak, lag (s); runner-up beyond 0.5 s; null maxima):

| keyed | target | set (n) | peak | lag s | runner-up (lag) | lag range s | best within ±30 s | nulls rev / other-day / s3 |
|---|---|---|---|---|---|---|---|---|
| s2 JL1EDU 220232Z | own | keyed12 (4) | 0.363 | +2951.47 | 0.326 (+2667.85) | −8445..+4654 | 0.110 | 0.315 / 0.271 / 0.302 |
| s2 JL1EDU 220232Z | own | eligible (3) | 0.238 | −7938.39 | 0.235 | −8042..+4654 | 0.130 | 0.265 / 0.288 (0.240) / 0.241 |
| s2 JL1EDU 220232Z | other | keyed12 (4) | 0.280 | +2999.79 | 0.276 | −6557..+4655 | 0.106 | as above |
| s2 Edogawa 220040Z | own | keyed12 (5) | 0.230 | −1007.79 | 0.229 | −6280..+4529 | 0.131 | 0.223 / 0.253 / 0.311 |
| s2 Edogawa 220040Z | own | eligible (3) | 0.365 | +4532.12 | 0.356 | −6203..+4606 | 0.179 | 0.329 / 0.306 / 0.350 |
| s2 Edogawa 222046Z | own | keyed12 (21) | 0.285 | **−260.39** | 0.144 (+3231.85) | −7095..+3605 | 0.068 | 0.226 / 0.175 / 0.177 |
| s2 Edogawa 222046Z | own | eligible (12) | **0.460** | **−260.39** | 0.312 (−3671.48) | −6916..+3912 | 0.077 | 0.146 / 0.162 / 0.152 |
| s2 Edogawa 222046Z | own | registered secondary (10) | 0.409 | **−260.39** | 0.286 (−3671.48) | −6974..+3893 | 0.093 | 0.164 / 0.162 / 0.174 |
| s2 Edogawa 222046Z | other | eligible (12) | **0.548** | **−260.39** | 0.187 (−3671.49) | −8804..+3911 | n/a | 0.146 / 0.162 / 0.152 |
| s2 Edogawa 222046Z | other | registered secondary (10) | 0.514 | **−260.39** | 0.185 | −8809..+3892 | n/a | 0.164 / 0.162 / 0.174 |
| s4 JL1EDU 102501Z | own | keyed12 (47) | 0.076 | +620.12 | 0.073 | −471..+12279 | 0.061 | 0.105 / 0.115 / 0.101 |
| s4 JL1EDU 102501Z | own | eligible (32) | 0.085 | −587.83 | 0.077 | −625..+12144 | 0.052 | 0.089 / 0.090 / 0.104 |
| s4 JL1EDU 102501Z | own | registered secondary (30) | 0.085 | −587.83 | 0.084 | −644..+12125 | 0.058 | 0.093 / 0.091 / 0.096 |
| s4 JL1EDU 102501Z | other | keyed12 (47) | 0.110 | +8835.43 | 0.093 | −471..+8867 | 0.061 | as above |
| s4 Edogawa 102501Z | own | keyed12 (18) | 0.165 | +8835.27 | 0.158 | −514..+12216 | 0.072 | 0.156 / 0.174 (0.113) / 0.158 |
| s4 Edogawa 102501Z | own | registered secondary (10) | 0.203 | +4180.76 | 0.201 | −917..+12216 | 0.098 | 0.253 / 0.228 (0.146) / 0.239 |
| s4 Edogawa 102501Z | other | eligible (12) | 0.146 | +1376.14 | 0.132 | −937..+11832 | 0.102 | 0.146 / 0.151 (0.116) / 0.151 |

All other rows are in results_a.json (`summary.M3`).
- **Per-window bests over all own-grid shifts**: the largest number of windows whose best lags fall within one
  2 s span is 10 of 21 for s2 Edogawa 222046Z (null clusters 1-2). It is 1, 1, 3 and 1 for the other four renders
  (nulls 1-2).
- **Blocks of 4 windows (s2 Edogawa 222046Z, own)**: 0.588 and 0.599 at −260.39, and 0.473 at −260.04. Later
  blocks peak elsewhere (0.52 at −7170, and 0.26).
- **s4**: no block's lag repeats across blocks.
- **Reading.**
  - **s2 Edogawa 222046Z**: its DRM matches the AM at −260.39 s, at both receivers' AM.
    - For the eligible and registered sets, the peak is 2.3-3.4 times the largest null maximum: 0.409-0.548
      against 0.162-0.174.
    - The keyed12 set adds music-mode tiles that do not match, and its peak is 1.26 times the null maximum.
  - **s2 JL1EDU 220232Z and Edogawa 220040Z**: these have only 3-5 usable windows, and their peaks are at null
    level.
  - **s4 (both renders)**: the peaks are at or below the null maxima, at every lag from about −8 min to
    +3.4 h, against either receiver's AM.

### M3 follow-up: the −260 s lag (m3b_lag260.py → m3b_lag260.json; post hoc)
**Method.** For every tile with ≥ 4 keyed groups, the best correlation within lags [−275, −245] s, plus the
values at fixed lags −260.39 and −260.04. The null is the best over the same 3001 lags of the reversed grid,
with the threshold at its 99th percentile.

**s2 Edogawa 222046Z, own AM** (null p99 0.519): 14 of 52 windows exceed the null p99.
- **Segment 1**: 17 windows, DRM 22:21:19.6-22:28:02.8 (window starts), refined lag −260.386 s (−260.379 to
  −260.396).
- **Segment 2**: 6 windows, DRM 22:28:22.0-22:30:17.2, lag −260.045 s.
- **The step**: a +0.34 s step falls between DRM 22:28:02.8 and 22:28:22.0 (AM file time 173-193 s). It lies
  inside one continuous AM recording; that receipt's largest timestamp jump is 27 µs. The step is on the DRM
  side.
- **Correlations**: 0.71/0.58/0.60 (30-68 s), 0.67 (222 s), 0.74 (298.8 s), 0.66/0.59/0.65 (510-548 s), and
  0.85 at 567.6 s, a mixed speech/non-speech window.
- **No match from DRM 22:30:36 on.** The DRM codec modes turn non-speech there (speech_types 0-0.09 for windows
  586.8-836.4 s).

**Against the other receiver's (JL1EDU) AM**: 12 of 17 windows exceed the null p99 (0.375), all at −260.38 to
−260.40.

**The registered windows at the M3 lag** (`registered_windows_s2_edo_222046Z`):

| AM | set | at −260.39 | with the 0.34 s step (−260.04 for windows ≥ 450 s) |
|---|---|---|---|
| own (Edogawa) | 10 secondary (9 usable; one falls in the 5 s gap between Edogawa files) | mean 0.409 | mean 0.581 |
| own (Edogawa) | primary 30-49.2 / 222-241.2 | 0.715 / 0.669 | same |
| JL1EDU | secondary (7 usable; JL1EDU AM ends 22:22:33) | mean 0.514 | same |
| JL1EDU | primary | 0.665 / 0.671 | same |

**s2 JL1EDU 220232Z**: only its last two windows match.
- DRM 22:20:47: 0.457 own / 0.373 other.
- DRM 22:21:06: 0.358 / 0.441.
- Earlier windows (DRM 22:07-22:20:28) are at null level: per-window best median 0.255, null 0.265.

**s2 Edogawa 220040Z** (DRM 22:02-22:19:41): 1 of 35 windows is above the null p99, at a different lag. No
match.

**s4**: 0-1 windows above the null p99 for each render and target.

### M3 follow-up: other candidate lags (m3c_lag_probe.py → m3c_lag_probe.json; post hoc)
Each probe takes the best within ±2 s of the candidate, with the null from the reversed grid over the same
401 lags.
- **+713.55 s (s4).**
  - JL1EDU tiles 318.0, 337.2, 356.4 and 375.6 s (DRM 10:30:20-10:32:15) give 0.583, 0.518, 0.286 and 0.539
    against JL1EDU AM, all at 713.54-713.55 s. The null p99 is 0.322.
  - Tile 318.0 gives 0.518 at 713.553 against Edogawa AM.
  - Edogawa's render, tile 375.6, gives 0.429 at 713.547 against JL1EDU AM.
  - Neighbouring tiles are 0. So about 60-80 s of DRM speech at 10:30:20 matches AM about 11.9 minutes later.
    It is short and weaker than s2.
- **−508.0 s (s2)**: one music tile (817.2 s, 0.889). No other tile is consistent: chance or a music pattern.
- **−3671.48 s (s2)**: s2 Edogawa 222046Z tiles 106.8, 183.6, 202.8, 222.0 and 241.2 give 0.49-0.53 at exactly
  −3671.48. Tile 222.0 gives 0.533 against JL1EDU AM. The JL1EDU render's tile 1086.0 gives 0.448. These are the
  same DRM windows that match at −260.39. So the AM itself repeated about 2.5 min of material 3411.09 s
  (56.9 min) apart, and the DRM matches both copies. The later copy matches better (−260 s: 0.58-0.74).

## M4: repeat search over all AM of sessions 1-4 (m4_repeat.py → m4.json)
**Method.**
- **Windows**: every tile with ≥ 8 keyed groups (149 windows), against all 56 AM files of sessions 1-4, both
  receivers: 5,530,738 positions per window.
- **Correlation**: FFT normalised correlation with the registered per-window formula.
- **Hits**: the top 3 per window, separated by more than 1 s. Implied lag = AM station time − DRM station time.
- **Null**: each window time-reversed, over the same positions.

**Per-window maxima** (p50/p90/p95/p99/max):

| | p50 | p90 | p95 | p99 | max |
|---|---|---|---|---|---|
| null | 0.512 | 0.714 | 0.769 | 0.876 | 0.932 |
| real | 0.560 | 0.739 | 0.772 | 0.893 | 0.903 |

**Lag clusters**: the most windows whose best hits share one lag within ±1 s.
- **s2 Edogawa 222046Z**: 13 windows at −260.39 (15 if the top-3 hits are used). The null gives 1.
- **The other four renders**: 1, 1, 2 (s4 JL1EDU, at +713.55) and 2. The nulls give 1-2.

**Top real hits** (0.90, 0.90, 0.88, ...) are isolated windows.
- **Mostly music-mode tiles.** Several land on AM with no KCBS carrier (over-median 0-2 dB).
- **"Attractors".** Several tiles that are hundreds of seconds apart hit the same AM spot, for example s2 JL1EDU
  202236Z at 382-388 s, and s1 125521Z at 117.6 s. These are envelope features, not repeats.
- **Reading.** No time-shifted repeat of AM content in the DRM was found beyond chance, other than s2's −260 s
  (and the +713.55 s fragment).

## M5: content descriptors (m5_content.py → m5.json)
**Descriptors.** Per select() tile, using the registered log-envelope:
- **pause_frac**: frames more than 20 dB below the window's 95th percentile.
- **mod_share_2_8**: the Hann-windowed modulation power of the mean-removed log-envelope in 2-8 Hz, relative to
  0.5-50 Hz.
- **DRM codec class**: from select()'s mode-byte shares. 'speech' if speech_types ≥ 0.9, 'non-speech' if ≤ 0.3.
- **AM**: the same receiver's grid at lag 0, and also at −260.39 s for session 2.

**Class rule, fixed before looking**: speech if pause ≥ 0.10 and mod share ≥ 0.30; music if pause < 0.05 and
mod share < 0.30; otherwise ambiguous.

**Limits of the descriptors.**
- **AM pause fraction is nearly always 0**: the median is 0-0.09, because of the AM noise floor and processing.
- **DRM pause fraction is inflated by concealment**: the median is 0.54-0.64 in tiles with ≥ 8 keyed groups. So
  the envelope class of the DRM is unreliable, and the codec class is the better DRM label.

| render | report.json keyed / erased share of slots | codec classes speech / mixed / non-speech | AM median pause / mod share | AM class vs DRM codec class agree (lag 0) | at −260.39 |
|---|---|---|---|---|---|
| s2 JL1EDU 220232Z | 0.129 / 0.871 | 44/2/12 | 0.001 / 0.514 | 4/4 | 5/10 |
| s2 Edogawa 220040Z | 0.173 / 0.827 | 50/4/1 | 0.088 / 0.515 | 22/23 | 17/18 |
| s2 Edogawa 222046Z | 0.252 / 0.748 | 33/12/14 | 0.022 / 0.424 | 15/25 | **32/32** |
| s4 JL1EDU 102501Z | 0.339 / 0.661 | 36/1/17 | 0.000 / 0.287 | **7/26** | n/a |
| s4 Edogawa 102501Z | 0.174 / 0.826 | 35/0/22 | 0.000 / 0.278 | **13/30** | n/a |

**Keyed and erased shares.**
- Keyed = (exact role-0 + role-1 fill)/timeline slots. Erased = erased_slots/timeline slots; the two sum to the
  timeline exactly.
- Exact role-0 shares: 0.068, 0.091, 0.142, 0.201 and 0.102. Role-1 fill: 0.061, 0.082, 0.110, 0.138 and 0.072.
- Digital-silence frames over each whole render: 0.003, 0.035, 0.003, 0.001 and 0.123 (s4 Edogawa has silent
  runs of up to 32 s).

**s4 AM class.** The s4 AM is never 'speech' at lag 0: it is music in 27 of 54 and 30 of 57 windows, the rest
ambiguous. Its modulation share is low (0.28-0.29) whether the DRM codec says speech (from 318 s on) or
non-speech (30-299 s). The s2 AM modulation share is 0.42-0.51.

**Spearman correlations** (tiles with ≥ 8 keyed groups; ρ, n):

| render | descriptor | lag 0 | at −260.39 |
|---|---|---|---|
| s2 Edogawa 222046Z | AM pause vs DRM speech_types | 0.32 (n=35) | 0.67 (n=34) |
| s2 Edogawa 222046Z | AM vs DRM pause | 0.10 (n=35) | 0.56 (n=34) |
| s2 Edogawa 222046Z | AM vs DRM mod share | 0.11 (n=35) | 0.52 (n=34) |
| s4 | AM vs DRM pause | −0.03 / 0.14 | n/a |
| s4 | AM vs DRM mod share | −0.09 / 0.36 | n/a |

**Reading.**
- **The DRM render is plausible broadcast audio.** It has speech and non-speech codec modes in long runs, it
  agrees across receivers where both keyed it (M2), and in s2 it tracks the AM at −260 s.
- **s4**: the DRM codec reports speech while the AM shows continuous low-modulation content. Window by window,
  the two classes disagree.

## Surprises
1. **s2 Edogawa 222046Z matches its AM, at −260.39 s.** DRM 22:20:47-22:30:36 is the AM programme with a
   −260.39 s lag, not about −5 s. A +0.34 s step on the DRM side occurs at about 22:28:10. The registered ±30 s
   search could not see this lag. At it, the registered windows give 0.41 (0.58 with the step) on own AM, and
   0.51 on the other receiver's AM.
2. **The shared feed is time-limited.** It is absent in DRM 22:02-22:20:28 and from 22:30:36 on.
3. **The AM repeats material.** The first programme repeated about 2.5 min of material 56.9 min apart (−3671.48 vs
   −260.39 s).
4. **Receiver timestamps agree to a few ms.** JL1EDU's and Edogawa's 6100 kHz receipt timestamps agree to +1 to
   +5 ms in all 22 AM pairs that peak at lag 0.
   - Amendment 2's "at least 1.25 s" difference comes from DRM edge-group bounds.
   - It therefore does not reflect the receivers' I/Q timestamps.
5. **s4: no match anywhere.** The DRM matches neither receiver's AM at any lag from about −8 min to +3.4 h, nor
   any AM of sessions 1-4. The only exception is a ~60-80 s fragment at +713.55 s. The s4 AM is low-modulation
   (music-like) content seen by both receivers (M1 0.381).

## Limitations
- **Untested lags for s4**: DRM delays between about 8 min and 6.4 h were not tested (no AM between s3's end at
  about 04:00 and 10:25 UTC).
- **Too few windows in early session 2**: s2 JL1EDU 220232Z and Edogawa 220040Z have only 3-5 well-keyed
  windows.
- **Post hoc**: the follow-up probes (m3b, m3c) chose their lags after looking at M3 and M4. The null p99 values
  they quote do not correct for that selection, except where a second receiver's AM or render confirms.
- **Window mapping in M2**: "other_keyed_groups_in_tile" uses the other render's tile that contains the same
  first group. It is approximate, because the tilings differ by first_counter mod 16.
