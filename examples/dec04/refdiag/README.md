# Why the reference check failed: a descriptive diagnosis (sessions 2–4, development only)

**This decides nothing.** The capture test ended with no evaluation, and nothing here changes a registered
result. After the test, sessions 2–4 are development data. This note describes why the coarse alignment
between the keyed DRM render (`keyed.wav`) and KCBS's 6100 kHz AM (`am.wav`) stayed at 0.06–0.10 in the
three failed runs, against the 0.45 threshold.

Two implementations were written independently (`impl_a/`, `impl_b/`) and then reconciled. `refdiag.py`
is the single script that reproduces the numbers below, and `results.json` holds them. The exceptions are
the November 28 figures, quoted from amendment 2, and the 27 µs timestamp check of one receipt.

## Scope and data rules followed

- **Read:**
  - `work/cap-dec03/eval-s{2,3,4}{,-edo}/`: `am-*.wav` and `am-*.json`, `ref_check.json`,
    `selection.json`, `centre.txt`;
  - in each keyed directory: `keyed.wav`, `report.json`, `rx/native-text.json`;
  - the 6100 kHz JSON receipts named by each `am-*.json` (timing and status fields only), and the
    `.timing.csv` of the Edogawa 22:20:47 recording (to check the 0.34 s step);
  - session 1 AM in `work/amend2-dryrun-s1e/`.
- **Indirect reads:**
  - **M0** calls the registered `ref_check.check()`. Its `select()` reads the keyed directory's
    `transport` and `keys.npz` itself.
  - **The two early session-2 renders** (220232Z, 220040Z) have no `selection.json`. Their passage
    tiling is the registered `select()` output, as cached by implementation A.
- **Not opened:**
  - no raw I/Q recording, nor `contrib/kcbsdrm/reference/` or `contrib/kcbsdrm/keys/`;
  - no session E, November 27 or November 28 data;
  - no session-1 receipt. Session 1 AM is placed by its file-name stamp, and is used only in nulls and
    in M4.
- **Unchanged:** no file under `examples/dec03/` and no other existing file.
- **Compute:** all jobs ran under `nice -n 19` with at most two workers. One full run of `refdiag.py`
  takes about 3 CPU-minutes, or 1 min 45 s wall.

## Question

Why did the decoded DRM audio not align with the 6100 kHz AM? The leading reading is that the DRM service
is KCBS's second programme (SDC label "조선중앙제2라지오방송" in sessions 2 and 4), while 6100 kHz AM carries
the first. Under that reading the two match only when they share a feed. The alternatives tested were:
- (a) the same programme, but at a delay outside the ±30 s search;
- (b) the AM reference is noise or another station, not a stable programme;
- (c) the keyed DRM audio is broken;
- (d) the DRM repeats AM content after a time shift.

## Answer

1. **The failures reproduce exactly, and they are at chance level.** The peaks are 0.093 / 0.058 / 0.098
   and the runner-ups 0.087 / 0.056 / 0.087. Inside the ±30 s search, these peaks are what a maximum over
   6,001 shifts gives by chance: the chance medians are 0.095 / 0.054 / 0.099.
2. **The AM was a stable programme at the failed runs' times, so (b) does not fit there.**
   - Both receivers' AM carry the same programme at lag 0:
     - s2 22:02–22:22: 0.78–0.79;
     - s4 10:25–10:45: 0.38, where the content has low modulation depth;
     - the time-reversed null is 0.02–0.03 (0.13 for the 4-window pair at 22:20).
   - KCBS's carrier line was 17–26 dB (s2) and 34–35 dB (s4) above any other line.
   - This does not show which programme that is.
3. **The DRM renders are real audio, so (c) is not supported.**
   - **The renders agree between receivers.** The two receivers' renders agree at exactly the
     counter-clock lag where both were keyed: 0.66 in s4, and a per-window median of 0.98 with absent
     groups masked.
   - **The audio carries the signalled structure.** The keyed audio follows the speech / non-speech
     coding that the codec signalled: AUC 0.89 for modulation share, 0.997 for pause fraction.
   - **It matches real AM content in s2** (point 4).
   - **Not checked in s4:** the s4 audio is not checked against any broadcast content. Only its
     consistency between receivers and its codec structure are.
4. **One failed run did match its AM, but outside the search (a and d, for one item only).** In s2 Edogawa
   222046Z, the DRM matches the AM at L = −260.39 s:
   - **Registered secondary windows:** 0.409. Allowing for a 0.34 s step inside the item, this is 0.58.
   - **The other receiver's AM:** 0.55, on the eligible windows.
   - **Chance level** for a maximum over the same ~1 million shifts: 0.14–0.18.
   - **Extent:** the matching windows start from 22:20:47 to 22:30:36 UTC, about 10 minutes of DRM.
     Nothing before or after matches.
   - **The AM aired the same item earlier.** It had aired it 3,411.1 s before (21:19–21:29 UTC). This fits
     a recorded item aired on both services. It does not fit a common feed with a fixed long delay,
     because nothing before or after matches at that lag.
5. **No match was found for s4 (both failed runs) or for the two early s2 renders.**
   - **Lags tested:** none of these segments matches at any lag tested within its session. In s4 the
     common-shift statistic covers −4 min to +3.3 h, and single windows reach −16 min.
   - **Repeat search (M4):** none matches anywhere in the AM of sessions 1–4
     (about 15.7 receiver-hours).
   - **Size of a miss:** the s4 maxima are 0.08–0.15, at chance level. For comparison, K3's shared item
     gives 0.41–0.55 here, and November 28's common feed gave a coarse peak of 0.69 (amendment 2). The s4
     AM has less modulation depth (envelope range 8–10 dB, against 16–21 dB in s2), so a match there could
     be weaker; how much weaker is not measured. A match below the search's chance level (0.09–0.17)
     would not stand out.
   - **One s4 candidate:** 3–4 windows (DRM 10:30:21–10:31:38) at L = +713.55 s. It is at the edge of
     chance and is not established.
6. **The content descriptors agree with the lag results.**
   - **In s4, the AM shows no relation to the DRM codec class,** window by window: agreement 0.33–0.63
     and AUC 0.28–0.72, and the two receivers are not consistent. The DRM switches from non-speech to
     speech coding at 10:30:20, while the AM shows no such change.
   - **In s2, the AM follows the DRM codec class at −260.39 s** (14 of 15 windows, AUC 0.93), but only
     weakly at lag 0.
7. **Taken together, the results fit the leading reading.** For most of the time, the DRM service carries
   a different programme from the 6100 kHz AM, and the two shared at least one recorded item.
   - **Not seen within the searched ranges:** a constant DRM-vs-AM delay for s4 and early s2 that stands
     above chance, and a repeat of their content in the recorded AM.
   - **Not established:** which programme 6100 kHz carries. The "first programme" part of the reading
     is not measured here.

## Method in brief

- **Envelope:** `score_capture.log_envelope`. This is a 300–3400 Hz band-pass, then 10 ms RMS, then log10.
- **Window:** one 19.2 s passage tile of `select()`.
- **Correlation:** score_capture's normalised dot product, computed with FFTs. It matches the direct
  formula to 2e-12.
- **Time base:**
  - AM sample 0 is taken from the receipt's first timestamp;
  - keyed sample 0 is taken from the group-counter clock.
- **Lag L:** AM time minus DRM time at a match. L = 0 is the counter-clock expectation, and the registered
  offset is D = centre + L. L < 0 means the AM carried the content first.
- **Window sets:**
  - registered secondary;
  - eligible (the passage rule);
  - keyed12: at least 12 of 16 groups with an accepted key, in any codec mode;
  - keyed8.
- **Statistic:** the registered one, the mean of the per-window correlations at one common shift.
  - On a session grid (one receiver's AM files laid on station time), a window that touches a gap is left
    out at that shift.
  - A shift counts if at least 75 % of the windows are usable there. The 50 % variant is in
    `results.json`.
- **Chance level** for a maximum over n shifts. The same windows are run against 12 null grids: the seven
  AM grids of sessions 1–4 time-reversed, and the five forward grids of the other sessions.
  - **Matched:** each null grid's maximum over its first n usable shifts, or over the whole grid where it
    has fewer. Most null grids are shorter than the real curve, so this level can be low.
  - **Resampled:** the maximum over n shifts drawn as random blocks of 500 shifts from all null grids, over
    2,000 draws. This gives a median, a p95 and an empirical p. The smallest p it can show is 0.0005.

## M0: regression

`ref_check.check()` was re-run on the three failed runs (`work/refdiag/final/m0_ref_check_*.json`). All
three exit as fails, with the same windows. The largest difference from `ref_check.json` is 1.1e-16.

| run | peak (D s) | runner-up (D s) | primary windows |
|---|---|---|---|
| s2 Edogawa 222046Z (K3) | 0.093218 (−26.171) | 0.086703 (+24.19) | −0.033, 0.028 |
| s4 JL1EDU 102501Z (K4) | 0.057963 (+0.673) | 0.055636 (+5.13) | 0.093, −0.169 |
| s4 Edogawa 102501Z (K5) | 0.098120 (−7.061) | 0.086531 (−15.59) | 0.015, 0.051 |

## M1: AM vs AM across receivers (±15 s)

**Method.**
- **Pairs:** every JL1EDU/Edogawa AM file pair of sessions 2–4 that overlaps.
- **Windows:** JL1EDU windows, 19.2 s each, tiled across the overlap.
- **Statistics:** the common-shift peak (L in ms, Edogawa time minus JL1EDU time) and the per-window best.
- **Null:** the same windows against the time-reversed Edogawa segment.
- **Screen figures:** the worst 60 s block within the overlap, as KCBS line over median / re strongest
  other line (dB).

| s | JL1EDU | Edogawa | overlap s | n | peak (L ms) | runner-up | rev. null | per-window best median [p25, p75] | null median | JL1EDU dB | Edogawa dB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| s2 | 202236Z | 202929Z | 345 | 16 | 0.619 (+3) | 0.221 | 0.055 | 0.688 [0.553, 0.771] | 0.359 | 40.8 / −4.4 | 40.8 / −4.1 |
| s2 | 202236Z | 203825Z | 64 | 2 | 0.502 (+2) | 0.271 | 0.131 | 0.502 [0.491, 0.513] | 0.317 | 39.9 / −8.4 | 43.9 / −3.1 |
| s2 | 210230Z | 210026Z | 1076 | 55 | 0.700 (+2) | 0.028 | 0.025 | 0.709 [0.640, 0.787] | 0.203 | 28.8 / −15.4 | 29.4 / −17.3 |
| s2 | 210230Z | 212030Z | 119 | 5 | 0.567 (+2) | 0.105 | 0.096 | 0.502 [0.400, 0.693] | 0.208 | 32.8 / −9.2 | 42.1 / +1.4 |
| s2 | 212237Z | 212030Z | 1075 | 55 | 0.535 (+2) | 0.073 | 0.029 | 0.555 [0.401, 0.682] | 0.263 | 32.8 / −11.8 | 39.6 / −8.3 |
| s2 | 212237Z | 214035Z | 120 | 5 | 0.265 (0) | 0.164 | 0.170 | 0.281 [0.265, 0.433] | 0.311 | 41.2 / −2.6 | 39.6 / −4.4 |
| s2 | 214243Z | 214035Z | 1074 | 55 | 0.441 (+1) | 0.102 | 0.043 | 0.456 [0.385, 0.582] | 0.310 | 36.1 / −10.4 | 37.1 / −10.7 |
| s2 | 214243Z | 220040Z | 106 | 4 | 0.835 (+1) | 0.107 | 0.147 | 0.822 [0.777, 0.880] | 0.238 | 50.2 / +8.3 | 52.6 / +18.2 |
| s2 | **220232Z** | **220040Z** | 1090 | 55 | **0.781** (+1) | 0.041 | 0.024 | 0.797 [0.764, 0.835] | 0.223 | 46.0 / +17.2 | 50.4 / +19.3 |
| s2 | **220232Z** | **222046Z** | 105 | 4 | **0.786** (+1) | 0.091 | 0.131 | 0.772 [0.727, 0.831] | 0.209 | 52.6 / +24.4 | 55.3 / +26.5 |
| s2 | 230204Z | 230057Z | 1134 | 58 | 0.170 (+2) | 0.081 | 0.107 | 0.528 [0.430, 0.673] | 0.557 | 42.3 / −7.5 | 39.4 / −9.0 |
| s2 | 230204Z | 232103Z | 60 | 2 | 0.603 (+11.56 s) | 0.575 | 0.510 | 0.610 [0.604, 0.615] | 0.522 | 42.8 / −1.9 | 46.4 / −0.8 |
| s2 | 232211Z | 232103Z | 469 | 23 | 0.167 (+2) | 0.120 | 0.097 | 0.566 [0.477, 0.654] | 0.515 | 41.6 / −6.0 | 43.6 / −3.5 |
| s3 | 002500Z | 002500Z | 1199 | 60 | 0.092 (+2) | 0.043 | 0.060 | 0.534 [0.446, 0.638] | 0.526 | 40.2 / −2.7 | 44.5 / −4.9 |
| s3 | 004507Z | 004508Z | 1198 | 60 | 0.092 (+15.00 s) | 0.083 | 0.118 | 0.480 [0.406, 0.588] | 0.499 | −5.1 / −52.0 | −8.1 / −58.7 |
| s4 | **102501Z** | **102501Z** | 1188 | 60 | **0.381** (+1) | 0.126 | 0.034 | 0.411 [0.355, 0.553] | 0.345 | 43.9 / +35.2 | 41.6 / +33.9 |
| s4 | 104500Z | 104500Z | 1071 | 54 | 0.408 (+2) | 0.084 | 0.048 | 0.449 [0.381, 0.541] | 0.336 | 41.8 / −0.7 | 37.3 / −0.8 |
| s4 | 110500Z | 111736Z | 434 | 21 | 0.385 (0) | 0.066 | 0.080 | 0.430 [0.356, 0.520] | 0.277 | 29.4 / −8.4 | 25.7 / −9.1 |
| s4 | 112500Z | 112500Z | 1163 | 59 | 0.393 (0) | 0.027 | 0.035 | 0.376 [0.319, 0.500] | 0.251 | 28.0 / −10.7 | 29.6 / −8.8 |
| s4 | 120500Z | 120500Z | 1187 | 60 | 0.668 (−1) | 0.036 | 0.030 | 0.682 [0.611, 0.742] | 0.215 | 26.3 / −12.8 | 28.9 / −10.8 |
| s4 | 122500Z | 123857Z | 353 | 16 | 0.591 (−2) | 0.193 | 0.117 | 0.641 [0.517, 0.720] | 0.320 | 34.8 / −6.2 | 33.6 / −5.9 |
| s4 | 124500Z | 124858Z | 698 | 35 | 0.416 (−1) | 0.117 | 0.055 | 0.439 [0.351, 0.597] | 0.310 | 33.9 / −7.5 | 36.8 / −2.9 |
| s4 | 130500Z | 131736Z | 428 | 20 | 0.581 (0) | 0.046 | 0.035 | 0.594 [0.549, 0.616] | 0.185 | 21.6 / −17.4 | 19.9 / −19.4 |
| s4 | 134500Z | 135205Z | 349 | 16 | 0.575 (−1) | 0.034 | 0.033 | 0.564 [0.536, 0.620] | 0.173 | −7.9 / −49.2 | −6.2 / −46.2 |

- **A common programme at lag 0 in 19 of 24 pairs.**
  - The peaks range from 0.27 to 0.84. The 0.265 pair (21:40, 5 windows) is close to its reversed null
    (0.17).
  - All 22 pairs that peak at lag 0 sit at L = −2 to +3 ms, so the two receivers' 6100 kHz timestamps
    agree to a few ms.
  - The bold rows are the failed runs' times.
  - **s4 10:25 is lower (0.38),** because the AM envelope has a small range there: 8–10 dB, against 16–21
    dB in s2 22:00. Even so, it is 11 times its reversed null.
- **A common programme does not identify the station.** The pairs agree even where KCBS's carrier is
  absent (s4 13:45, 0.575, with the line 6–8 dB below the median). The coherent AM then carries whatever
  dominates.
- **Weak or no common programme in 5 pairs.**
  - **Late s2 (23:02 and 23:22) and s3 00:25:** 0.17, 0.17 and 0.09 at lag 0.
    - **A weak common component:** each peak is above its runner-up and its reversed null.
    - **But most windows are unmatched:** the per-window bests are at null level (0.53–0.57 against
      0.51–0.56), and only 3–21 % of windows have their best within 0.5 s of lag 0.
    - **Carriers:** KCBS's line is 39–45 dB over the median there, but 3–9 dB below another carrier.
  - **s3 00:45:** no KCBS carrier (5–8 dB below the median). The peak is at the edge of the search
    (+15 s) and below its reversed null.
  - **s2 23:21 (2 windows):** the peak at +11.56 s is barely above its reversed null (0.60 against 0.51).
  - **Not failed runs:** none of these 5 pairs comes from a failed run.

## M2: DRM vs DRM across receivers (±120 s, positive control)

**Method.**
- **Reference:** the JL1EDU render's tiles. The expected shift is exact in counter terms.
- **Window sets:**
  - joint12 / joint8: the reference tile has at least 12 / 8 keyed groups, and the other render has data
    in at least 12 / 8 of the same 16 groups (`native_runs`);
  - ref_eligible / ref_keyed8: implementation A's sets, which use the reference render only.
- **Masked:** frames in groups absent at the other render are left out (also those absent at the
  reference, where known). For K1 only the other render's gaps are masked, because K1 has no
  `native-text.json`.

| pair | set | n | peak (L s) | runner-up (L s) | rev. null | per-window at L = 0, median | masked median [min, max] |
|---|---|---|---|---|---|---|---|
| s4 JL1EDU vs Edogawa (K4–K5) | joint12 | 15 | **0.656** (0.00) | 0.139 (−72.11) | 0.085 | 0.865 | 0.981 [0.932, 0.998] |
| | joint8 | 23 | 0.618 (0.00) | 0.096 (+0.51) | 0.083 | 0.583 | 0.981 [0.932, 0.998] |
| | ref_eligible | 32 | 0.394 (0.00) | 0.056 (−94.48) | 0.060 | 0.386 | 0.991 [0.932, 0.998] |
| | ref_keyed8 | 48 | 0.346 (0.00) | 0.064 (+25.20) | 0.052 | 0.295 | 0.984 [0.932, 0.998] |
| s2 JL1EDU 220232Z vs Edogawa 220040Z (K1–K2) | joint8 | 4 | 0.563 (0.00) | 0.224 (−39.54) | 0.185 | 0.556 | 0.671 [0.590, 0.755] |
| | ref_keyed8 | 12 | 0.250 (0.00) | 0.145 (−38.39) | 0.184 | 0.328 | 0.671 [0.269, 0.996] |
| s2 JL1EDU 220232Z vs Edogawa 222046Z (K1–K3) | joint8 | 1 | 0.728 (0.00) | 0.336 (+111.62) | 0.353 | 0.728 | 0.728 |

- **Every peak is at exactly L = 0.00 s,** the counter clock.
- **The s4 renders agree almost perfectly where both receivers keyed the same groups:** a masked median
  of 0.98.
  - Unmasked values are lower only because a group keyed at one receiver is concealment at the other.
  - Where the other render has 3 or fewer groups with data, the median at L = 0 is 0.00–0.02.
- **What this shows and does not show.**
  - It shows that the decode and the method are consistent across receivers.
  - On its own, it does not show that the audio is the broadcast audio. M3 and M5 address that.

## M3: AM vs DRM over every lag the session allows

**Method.**
- **Targets:** each render against its own receiver's AM grid ("own") and the other receiver's ("other").
- **Rule:** 75 %. "At centre" is the statistic at L = 0.
- **Chance:** see *Method in brief*. "±30 s chance" is the chance level for a maximum over the registered
  search's 6,001 shifts.

| render | AM | windows (n) | at centre | best within ±30 s (L) | ±30 s chance median / p95 | best over all lags (L s) | shifts, lag range (s) | null grids matched max median / max | resampled max median / p95 | p |
|---|---|---|---|---|---|---|---|---|---|---|
| K1 s2 J 220232Z | own | keyed12 (4) | 0.061 | 0.110 (−0.35) | 0.160 / 0.209 | 0.230 (−1142.31) | 0.77 M, −8042..+4251 | 0.241 / 0.268 | 0.249 / 0.291 | 0.93 |
| | other | keyed12 (4) | 0.012 | 0.106 (+22.98) | 0.160 / 0.209 | 0.280 (+2999.79) | 0.98 M, −6045..+4252 | 0.241 / 0.291 | 0.254 / 0.291 | 0.11 |
| K2 s2 E 220040Z | own | keyed12 (5) | −0.001 | 0.131 (+17.69) | 0.147 / 0.201 | 0.230 (−1007.79) | 1.00 M, −5915..+4351 | 0.217 / 0.251 | 0.232 / 0.251 | 0.58 |
| | other | keyed12 (5) | 0.011 | 0.143 (−9.31) | 0.147 / 0.201 | 0.247 (+3230.91) | 0.81 M, −8077..+4355 | 0.217 / 0.251 | 0.227 / 0.251 | 0.09 |
| **K3 s2 E 222046Z** | own | registered secondary (10) | −0.004 | 0.093 (−26.37) | 0.095 / 0.132 | **0.409 (−260.39)** | 0.97 M, −6692..+3624 | 0.148 / 0.181 | 0.156 / 0.181 | 0.0005 |
| | own | eligible (12) | 0.009 | 0.077 (−26.38) | 0.085 / 0.119 | **0.460 (−260.39)** | 1.01 M, −6705..+3816 | 0.142 / 0.175 | 0.145 / 0.175 | 0.0005 |
| | own | keyed12 (21) | 0.022 | 0.068 (+24.02) | 0.082 / 0.119 | **0.284 (−260.39)** | 0.97 M, −6724..+3163 | 0.130 / 0.168 | 0.152 / 0.168 | 0.0005 |
| | other | eligible (12) | — | — | — | **0.548 (−260.39)** | 0.85 M, −8747..+3815 | 0.142 / 0.175 | 0.144 / 0.175 | 0.0005 |
| **K4 s4 J 102501Z** | own | registered secondary (30) | 0.002 | 0.058 (+1.00) | 0.054 / 0.076 | 0.084 (+164.62) | 1.22 M, −490..+11952 | 0.090 / 0.109 | 0.092 / 0.109 | 0.97 |
| | own | keyed12 (47) | 0.005 | 0.061 (+5.64) | 0.051 / 0.071 | 0.076 (+620.12) | 1.23 M, −241..+12048 | 0.084 / 0.101 | 0.090 / 0.101 | 0.999 |
| | other | keyed12 (47) | 0.022 | 0.061 (+2.65) | 0.051 / 0.071 | 0.075 (+8599.09) | 0.39 M, −240..+8636 | 0.081 / 0.101 | 0.084 / 0.101 | 0.89 |
| **K5 s4 E 102501Z** | own | registered secondary (10) | −0.058 | 0.098 (−10.88) | 0.099 / 0.134 | 0.150 (−488.43) | 0.42 M, −495..+8382 | 0.143 / 0.158 | 0.152 / 0.167 | 0.58 |
| | own | keyed12 (18) | −0.060 | 0.072 (+14.47) | 0.082 / 0.116 | 0.132 (+1396.95) | 0.32 M, −245..+8143 | 0.125 / 0.158 | 0.130 / 0.150 | 0.44 |
| | other | keyed12 (18) | −0.078 | 0.069 (−10.85) | 0.082 / 0.116 | 0.117 (+1432.76) | 1.17 M, −246..+11794 | 0.136 / 0.158 | 0.144 / 0.158 | 0.9995 |

The K3 "other" row has no ±30 s values because JL1EDU's AM ends at 22:22:33, before K3's windows at L = 0.

**Per-window best lag over the whole own grid** (windows with at least 8 keyed groups):
- **Cluster size:** the largest number of windows whose best lags fall within one 2 s span.
  - K3: 13 of 35 windows, at −260.39 s (10 against the other receiver's AM).
  - K4: 3 of 48, at +713.55 s.
  - K1, K2 and K5: 1.
  - The 12 null grids give at most 2.
- **Best block of 4 consecutive keyed12 windows,** over all lags:
  - K3: 0.688 at −260.04 s.
  - K4: 0.482 at +713.55 s (tiles 318.0–375.6 s, DRM 10:30:21–10:31:38).
  - The best block on each null grid gives a median of 0.44 and a maximum of 0.49 for K4, and 0.46 /
    0.55 for K3.
- **The +713.55 s candidate is at the edge of chance:**
  - one null grid of twelve reaches it;
  - K4 also has a second 3-window cluster, at −215.84 s against the Edogawa AM;
  - the other receiver's AM carries the same programme (M1), so it is not an independent check against
    a chance content match.

**The 50 % rule is not used for the conclusions.** It lets a lag count when half the windows are usable.
With few windows this gives edge maxima, for example:
- K1: 0.36 at +2,951 s, from 2 adjacent windows, which beats its nulls;
- K4: 0.085 at −588 s;
- K5: 0.203 at +4,181 s.

**Testable range in s4.** The s4 AM starts with the keyed segments (10:25:03).
- **Common-shift statistic:** it reaches L = −241 s (keyed12) to −490 s (registered secondary).
- **Single late windows:** they reach −951 s (K4) and −1,071 s (K5).
- **Untested:** DRM-later-than-AM delays from about 16 min up to 6.4 h. No AM was recorded between 04:00
  and 10:25 UTC.
- **Tested by M4 only:** longer delays, against the AM of sessions 1–3.

### Follow-up on K3's match (post hoc: lags chosen after M3)

- **Where the match holds.** Within L = −262…−258 s, 17 of 51 windows have p < 0.01. Each window's p comes
  from its own curve's blocks elsewhere. 11 of 17 windows have p < 0.01 against the JL1EDU AM.
  - **Values:** 0.38–0.85, median 0.59.
  - **Time:** DRM windows from 22:21:19 to 22:30:36 UTC.
  - **K1's last two windows, at the same DRM time:** 0.46 and 0.36 at −260.39 s.
- **A step inside the item.** The lag is −260.385 s before keyed 450 s and −260.043 s after, so a 0.34 s
  step falls near DRM 22:28:10. The AM recording's receipt timestamps show no jump there (largest 27 µs
  over the file). So the step is not in the AM recording's timing. Whether it is in the programme or in
  the DRM render's timeline is not tested.
- **The registered windows at −260.39 s:**
  - secondary mean 0.409, from 9 usable windows; 0.581 with the step;
  - primary windows 0.715 and 0.669;
  - against the JL1EDU AM: secondary 0.514 (7 usable), primary 0.665 and 0.671.
- **The AM's own repeat.** Edogawa AM windows across the matched stretch (22:16:59–22:26:16) were slid
  over the s2 AM. 19 of 28 windows find their best match at −3,411.09 s, so the AM aired the item at
  about 21:20 and again at 22:16.
  - The K3 runner-up at −3,671.48 s (0.286, registered secondary windows) is that earlier airing.
  - 9 of 51 windows have p < 0.01 there.
- **Before and after the item.** Nothing matches before 22:20:47 (K2, and K1's earlier windows) or after the
  item. The window from 22:30:36 is coded as mixed; from 22:30:55 the DRM is coded mostly as non-speech.

## M4: repeat search over all AM of sessions 1–4

**Method.**
- **Windows:** every tile with at least 8 keyed groups, 149 in all.
- **Search:** each window against all AM of sessions 1–4, both receivers: 5,530,738 positions per window.
- **Hits:** the top 3 per AM grid, at least 5 s apart.
- **Clusters:** windows whose hits on one grid share an offset (AM time minus DRM time) within ±1 s.
- **Null:** the same against the time-reversed grids.
- **Per-window best, pooled:**
  - real: p50 0.560, p95 0.772, p99 0.893, max 0.903;
  - null: p50 0.512, p95 0.769, p99 0.876, max 0.932.
  - Single-window maxima of 0.7–0.9 are therefore common at chance.

| render | n | per-window best median / max | reversed null median / max | windows above null max | largest clusters (windows, grid, offset s, mean r) | null largest |
|---|---|---|---|---|---|---|
| K1 | 14 | 0.559 / 0.780 | 0.558 / 0.780 | 1 | 2, s2 J, −7953.24 (0.50) | 1 |
| K2 | 23 | 0.602 / 0.740 | 0.573 / 0.722 | 1 | 2, s2 E, +3012.48 (0.62) | 2 |
| K3 | 35 | 0.608 / 0.903 | 0.497 / 0.931 | 0 | **15, s2 E, −260.39 (0.61); 10, s2 J, −260.39 (0.56); 7, s2 E, −3671.48 (0.44)** | 2 |
| K4 | 48 | 0.469 / 0.885 | 0.451 / 0.825 | 1 | 3, s4 J, +713.55 (0.55); 3, s4 E, −215.84 (0.39) | 2 |
| K5 | 29 | 0.502 / 0.901 | 0.532 / 0.888 | 1 | 2, s3 E, −34532.43 (0.74) | 2 |

- **K3's item is the only clear repeat** (15 / 10 / 7 windows against a null of 2).
- **No other render's windows repeat** consistently anywhere in the AM of sessions 1–4. The top single
  hits are isolated windows, and each such window scores 0.75–0.90 at several unrelated AM times.

## M5: content descriptors and keyed reports

**Descriptors,** per 19.2 s window, on the registered envelope:
- **pause fraction:** the share of 10 ms frames more than 20 dB below the window's 95th percentile;
- **modulation share:** the 2–8 Hz share of the 0.5–20 Hz envelope modulation power;
- **DRM class:** from the codec modes: speech if speech types ≥ 0.9, non-speech if ≤ 0.1.
- **AM class:** "speech-like" if the modulation share is above 0.313. That is the midpoint between the
  keyed speech-coded and non-speech-coded medians (0.437 and 0.189).

**Calibration on keyed audio** (65 speech-coded, 23 non-speech-coded windows):
- modulation share: AUC 0.886;
- pause fraction: 0.586 against 0.119, AUC 0.997.

| render | groups with data | accepted keys | keyed slots | erased / concealed | audio share of received slots | silent frames | codec windows S / mixed / N | keyed AUC mod / pause |
|---|---|---|---|---|---|---|---|---|
| K1 | 0.46 | 0.27 | 0.129 | 0.871 | 0.35 | 0.003 | 19 / 1 / 1 | 1.00 / 1.00 |
| K2 | 0.62 | 0.36 | 0.173 | 0.827 | 0.35 | 0.035 | 22 / 4 / 1 | 0.33 / 1.00 |
| K3 | 0.82 | 0.57 | 0.252 | 0.748 | 0.35 | 0.003 | 27 / 12 / 7 | 1.00 / 1.00 |
| K4 | 0.91 | 0.80 | 0.339 | 0.661 | 0.38 | 0.001 | 34 / 1 / 14 | 0.81 / 1.00 |
| K5 | 0.59 | 0.41 | 0.174 | 0.826 | 0.34 | 0.123 | 21 / 0 / 8 | 1.00 / 1.00 |

- **Keyed and erased shares.** Keyed slots (exact role 0 plus role-1 fill) and erased slots sum to the
  timeline exactly.
- **Audio in received groups.** About a third of the slots in received groups carry audio, and the
  hidden role is concealed.
- **Silence.** K5 has 12 % digital-silence frames.

**AM against the DRM codec class** (windows with at least 12 keyed groups and a speech or non-speech
label):

| render | AM | lag | agree | AM AUC mod / pause | AM median mod share / envelope range dB | Spearman AM vs DRM, mod / pause |
|---|---|---|---|---|---|---|
| K3 | own | 0 | 12 / 16 | 0.47 / 0.80 | 0.44 / 16.8 | 0.11 / 0.10 |
| K3 | own | −260.39 s | **14 / 15** | **0.93 / 0.93** | 0.51 / 18.7 | **0.51 / 0.56** |
| K4 | own | 0 | 23 / 46 | 0.41 / 0.50 | 0.34 / 10.3 | −0.07 / −0.03 |
| K4 | other | 0 | 29 / 46 | 0.60 / 0.50 | 0.31 / 8.2 | 0.06 / — |
| K5 | own | 0 | 10 / 18 | 0.72 / 0.54 | 0.31 / 8.3 | 0.34 / 0.14 |
| K5 | other | 0 | 6 / 18 | 0.28 / 0.58 | 0.33 / 10.0 | −0.16 / 0.06 |

- **The AM channel is compressed.** Its envelope range is 8–21 dB, against 44–51 dB for the keyed audio,
  so its pause fraction is nearly always 0. The modulation share is the usable AM descriptor.
- **s4: no relation to the DRM class.**
  - The DRM codec class runs non-speech for 14 windows, then speech from 10:30:20 to the end.
  - The s4 AM shows no matching change, and its relation to the DRM class is at chance with either
    receiver.
- **s2: K3's AM tracks the DRM at −260.39 s,** not at lag 0.
- **K1 and K2:** each has only 4 labelled windows, so no result.

## What it means for a new capture test

- **A 6100 kHz AM reference can align only when the DRM service carries the same audio.** In sessions 2–4 that
  was true for one 10-minute recorded item, out of about 58 minutes of DRM broadcast time:
  - the five renders cover s2 22:02–22:41 and s4 10:25–10:45;
  - the item came at −260 s, not at November 28's −5 s.
- **The carrier screen cannot predict this.** It measures KCBS's line, not programme identity. Both s4
  runs had KCBS 34–35 dB above other lines, and both receivers heard one stable AM programme.
- **The ±30 s search missed the one shared item found here.** K3's item came at −260 s, with a 0.34 s step
  inside it.
- **Points a new protocol could weigh** (nothing is decided here):
  - a reference that carries the DRM programme itself;
  - a check of programme identity on development data before registering, with a wide lag search
    against nulls as in M3;
  - a decode-consistency control such as M2 (two receivers' renders agree at L = 0). This checks the
    decode, not speech quality.
- **November 28 matched at 0.69–0.86** (amendment 2's figures). So the services do sometimes share a feed.
  In the windows tested here, sessions 2–4 show no shared feed, apart from that one item.

## What it does not show

- **Which programme 6100 kHz AM carries.** The DRM label says "second programme"; that AM is the first is
  not measured.
- **That the s4 DRM never matches the AM.** Delays of DRM after AM from about 16 min to 6.4 h are
  untested. A delay that drifts by more than about 2 s across the windows would not form a cluster, and
  would weaken the common-shift statistic.
- **The +713.55 s s4 candidate.** It is at the edge of chance, and is not established.
- **Where the 0.34 s step comes from.** It is not in the AM recording's timing. Whether it is an edit,
  playout, or the DRM render's timeline is not tested.
- **A strong test of early s2 (22:02–22:20).** It is tested weakly: K1 and K2 have only 4–5 windows with at least 12
  keyed groups, and 14–23 with at least 8.
- **Unbiased follow-up values.** The window sets, the 75 % rule and the chance method were fixed after
  both implementations had looked at the data. The K3 follow-up values are post hoc.
- **Exact session-1 times.** Session 1 AM is placed by its file-name stamp, which is not checked against a
  receipt here. This moves M4's offsets on session 1 only.

## Reconciliation of the two implementations

**Two different envelopes.**
- **A** used the registered envelope.
- **B** used two features of its own:
  - F1, a FIR band-pass envelope in dB;
  - F2, a four-band STFT feature.
- **Effect:** F1 values differ from the registered envelope by up to about 0.03. Every difference larger
  than that has one of the causes below.

| quantity | A | B (F1) | final |
|---|---|---|---|
| M0 peaks / runner-ups | 0.093218 / 0.057963 / 0.098120; 0.086703 / 0.055636 / 0.086531 | same | same |
| M1 s4 10:25 AM–AM peak (per-window median) | 0.381 (0.411) | 0.379 (0.407) | 0.381 (0.411) |
| M1 s2 220232Z–220040Z | 0.781 | 0.777 | 0.781 |
| M1 late s2 23:02 / s3 00:25 | 0.170 / 0.093, "weak at lag 0" | 0.203 / 0.089, "no agreement" | 0.170 / 0.092: weak common component, most windows unmatched |
| M1 lag-0 timing | +1 to +5 ms | 0.00 / −0.01 s (grid) | −2 to +3 ms |
| M2 s4 K4–K5 | 0.394 (32) / 0.346 (48) | 0.620 (24 joint) | 0.656 (15 joint12), 0.618 (23 joint8); A's sets reproduce 0.394 / 0.346; all at L = 0.00 |
| M2 masked per-window median, s4 | — (0.900 unmasked, both ≥ 11 groups) | 0.987 | 0.981 |
| M2 K1–K2 | 0.247 (3) / 0.250 (12) | 0.671 (2) | 0.563 (4 joint8) |
| M3 K3 own, registered secondary | 0.409 at −260.39 | 0.409 at −260.392 | 0.409 at −260.386 |
| M3 K3 null | 0.162–0.174 (null max) | 0.131–0.182 | matched max median 0.148, max 0.181; resampled p95 0.181 |
| M3 K3 own, eligible / keyed12 | 0.460 / 0.285 | 0.306 (23 "good") | 0.460 / 0.284 |
| M3 K3, JL1EDU AM | 0.548 (eligible), 0.514 (secondary) | 0.546 (good, ≥ 5 windows) | 0.548, 0.514 (7 of 10 usable) |
| M3 K4 own, registered secondary | 0.085 at −587.83 | 0.083 at +164.63 | 0.084 at +164.62 (75 %); 0.085 at −587.82 (50 %) |
| M3 K5 own, registered secondary | 0.203 at +4180.76 | 0.149 at −488.43 | 0.150 at −488.43 (75 %); 0.203 at +4180.76 (50 %) |
| K3 step | −260.386 → −260.045 | −260.392 → −260.042 | −260.385 → −260.043 |
| K3 windows matched in −262…−258 s | 14 of 52 (above null p99) | 17 of 51 (p < 0.01) | 17 of 51 (p < 0.01) |
| AM self-repeat | −3671.48 probe, 0.49–0.53 | 19 of 29 at −3411.09 | 19 of 28 at −3411.09 |
| s4 +713.55 s | "fragment, 60–80 s" | cluster 3 = null 3, not flagged | at the edge of chance (block 0.48 against null 0.44–0.49) |
| M4 per-window best, pooled | real p99 0.893 / null 0.876 | per segment | identical to A |
| M4 K3 clusters | 13 (15 with top-3) | 17 / 11 / 8 | 15 / 10 / 7 (null 2) |
| M5 keyed fraction (report.json) | 0.129 / 0.173 / 0.252 / 0.339 / 0.174 | same | same |
| M5 AM vs codec agreement K3 / K4 / K5 | 15/25 (32/32 at −260) / 7/26 / 13/30 | 0.72 / 0.50 / 0.58 | 12/16 (14/15 at −260) / 23/46 / 10/18 |
| s4 untested DRM delay | beyond ~8 min | beyond 4–16 min | beyond −241 s (common shift) or −951 s (single windows), up to 6.4 h |

**Root causes of the disagreements.**
1. **M2 window choice.** A took windows from one render only, so many windows met concealment at the other
   receiver: the median at L = 0 is 0.00 where the other render has 3 or fewer data groups. B required data
   at both receivers. The final reports both. The joint sets are the positive control.
2. **M3 usable-window rule.** A counted a shift if 50 % of windows were usable; B required 75 %. With gappy
   grids, the 50 % rule puts maxima at range edges, where half the windows contribute. This explains A's
   K4 −587.8 s, K5 +4,180.8 s and the s4 range "−8 min". The final uses 75 %. Neither rule changes a
   conclusion.
3. **B's null label.** B called its null "a max over the same number of lags". But most null grids have
   fewer usable lags than the real curve, and for those B's figure is the grid's maximum over all its lags,
   i.e. over fewer lags. For the few longer grids it is a maximum over more lags. The final keeps this
   figure as the "matched" level and adds the "resampled" level, a maximum over the real number of shifts
   (to the nearest 500). The two medians differ by at most about 0.04, so B's conclusions stand.
4. **+713.55 s.** A's probe null covered only ±2 s around a lag chosen after M3/M4, and A counted the
   second receiver's AM as confirmation. Over all lags and blocks it is at the edge of chance, and both
   receivers' AM carry the same programme (M1).
5. **M5 class rule.** A's rule needed AM pause fraction ≥ 0.10 for "speech", which the compressed AM almost
   never reaches. So A's AM classes were music or ambiguous by construction (32/32 at −260 s counts few
   decided windows). The final uses one modulation-share threshold calibrated on the keyed audio, plus
   AUCs. All three give the same picture: agreement in s2 at −260 s, none in s4.
6. **M1 lag refinement (A, minor).** A's refined lags left out the sub-frame residual of the rounded
   expected shift (up to 5 ms). Corrected, the receivers agree to −2 to +3 ms.
7. **Window counts.** B's "good" windows used groups with data (`native_runs`); A and the final use groups
   with an accepted key (`select()`). For K3 that is 23 against 21 windows.
8. **M4 cluster counts.** These differ through the window sets (≥ 8 keyed groups against ≥ 4 groups with
   data) and the top-k hits (3 across all files, 3 per grid, 5 per grid).

## Files

- **This directory:**
  - `refdiag.py`: the canonical script (M0–M5, the K3 follow-up and the AM self-repeat). Run it with
    `nice -n 19 python3 examples/dec04/refdiag/refdiag.py`.
  - `results.json`: the numbers above (exceptions are named at the top).
  - `impl_a/` and `impl_b/`: the two independent implementations, unchanged, with their own notes and
    results.
- **`work/refdiag/final/`:**
  - `results.json`, a copy;
  - `m0_ref_check_*.json`, the M0 re-runs;
  - `select_K1_*.json` and `select_K2_*.json`, the cached registered tiling;
  - `env/`, the envelope cache;
  - `run.log`.
