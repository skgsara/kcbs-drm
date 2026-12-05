# Why the reference check failed: a descriptive diagnosis (sessions 2–4, development only)

**This decides nothing.** The capture test ended with no evaluation, and nothing here changes a registered
result. After the test, sessions 2–4 are development data. This note describes why the coarse alignment
between the keyed DRM render (`keyed.wav`) and KCBS's 6100 kHz AM (`am.wav`) stayed at 0.06–0.10 in the
three failed runs, against the 0.45 threshold.

Two implementations were written independently (`impl_a/`, `impl_b/`) and then reconciled. Three critics
then reviewed the reconciled result; this version applies their valid findings (`REVIEW.md` lists what was
changed and what was rejected, and why). `refdiag.py` is the single script that reproduces the numbers
below, and `results.json` holds them. The only exception is the November 28 figures, quoted from
amendment 2.

## Scope and data rules followed

- **Read:**
  - `work/cap-dec03/eval-s{2,3,4}{,-edo}/`: `am-*.wav` and `am-*.json`, `ref_check.json`,
    `selection.json`, `centre.txt`;
  - in each keyed directory: `keyed.wav`, `report.json`, `rx/native-text.json`, `rx/report.json`;
  - the JSON receipts (timing and status fields only) of the 6100 kHz recordings named by each `am-*.json`,
    and of the 6140 kHz recordings named by each `rx/report.json` (for the counter-clock bound);
  - session 1 AM in `work/amend2-dryrun-s1e/`.
- **Indirect reads:**
  - **M0** calls the registered `ref_check.check()`, as asked. Its `select()` reads the keyed directory's
    `transport` and `keys.npz` itself. M0 also repeats the coarse search with
    `score_capture.coarse_offset` on `ref_check.json`'s windows, which needs neither.
  - **The two early session-2 renders** (220232Z, 220040Z) have no `selection.json`. Their passage tiling
    is the registered `select()` output, shipped in `select/`. Only if that copy is missing does the script
    call `select()`, which reads `transport` and `keys.npz`.
- **Not opened:**
  - no raw I/Q recording, nor `contrib/kcbsdrm/reference/` or `contrib/kcbsdrm/keys/`;
  - no session E, November 27 or November 28 data;
  - no session-1 receipt. Session 1 AM is placed by its file-name stamp, and is used only in nulls and
    in M4.
- **Changed:** only this directory. `refdiag.py`, `results.json` and `README.md` are this workflow's own
  outputs (committed mid-run by earlier WIP commits); `REVIEW.md` and `select/` are new. No file under
  `examples/dec03/` changed.
- **Compute:** all jobs ran under `nice -n 19` with at most two workers. The last full run of
  `refdiag.py` took about 5.5 CPU-minutes, or 3.4 minutes wall. The runtime is in
  `work/refdiag/final/run.log`; the library versions are in `results.json`.

## Question

Why did the decoded DRM audio not align with the 6100 kHz AM? The leading reading is that the DRM service
is KCBS's second programme (SDC label "조선중앙제2라지오방송" in sessions 2 and 4), while 6100 kHz AM carries
the first. Under that reading the two match only when they share a feed. The alternatives tested were:
- (a) the same programme, but at a delay outside the ±30 s search;
- (b) the AM reference is noise or another station, not a stable programme;
- (c) the keyed DRM audio is broken;
- (d) the DRM repeats AM content after a time shift.

## Answer

1. **The failures reproduce exactly, and they are at chance level.**
   - The peaks are 0.093 / 0.058 / 0.098 and the runner-ups 0.087 / 0.056 / 0.087.
   - On the same AM, time-reversed, the maximum over a block of 6,000 shifts (the size of the registered
     search) has a median of 0.088 / 0.048 / 0.095 (p 0.38 / 0.20 / 0.46). The real curve away from the
     tested lags gives the same picture (0.088 / 0.048 / 0.098).
   - With a 1 Hz high-pass on the envelope (a post-hoc variant, see M1), the best values within ±30 s are
     0.061 / 0.034 / 0.056, also at chance (p 0.15 / 0.33 / 0.47).
2. **Where it could be checked, the AM was a stable programme at the failed runs' times, so (b) does not
   fit there.**
   - **Both receivers' AM carry the same programme at lag 0:**
     - s2 22:02–22:22: 0.78–0.79;
     - s4 10:25–10:45: 0.38 with the registered envelope; the per-window median rises from 0.38 to 0.52
       with the 1 Hz high-pass;
     - the time-reversed null is 0.02–0.03 (0.13 for the 4-window pair at 22:20).
   - **Coverage:** the cross-receiver check covers s2 22:02–22:22:33 and s4 10:25–10:45. JL1EDU has no
     AM from 22:22:33 to 23:02:04, so for the rest of K3's AM file (to 22:40:49) only the carrier screen
     and K3's own match (point 4) apply.
   - **Carrier:** KCBS's line was 17–27 dB (s2) and 34–35 dB (s4) above any other line.
   - This does not show which programme that is.
3. **The DRM renders are consistent and follow the signalled codec modes. Their content is confirmed only
   where they match the AM.**
   - **Consistency (M2):** the two receivers' renders agree at exactly the counter-clock lag: 0.66 in s4,
     and a per-window median of 0.98 with incomplete or absent groups masked. Both renders decode the same
     transmitted bits with the same deterministic decoder, so this shows consistency, not correct audio.
   - **Codec modes (M5):** the keyed audio follows the signalled speech / non-speech modes (AUC 0.89 for
     modulation share, 0.997 for pause fraction). The modes are sent in the clear and any decode follows
     them. Also, 20 of the 23 non-speech windows come from one s4 music stretch, counted in both renders.
   - **Content:** the DRM matches real AM content in K3's item (point 4) and, probably, in an s4 stretch
     (point 5). So (c) is not supported where it can be checked; elsewhere it is neither confirmed nor
     excluded.
4. **One failed run (K3) did match its AM, but outside the search (a and d, for one item).** In s2
   Edogawa 222046Z, the DRM matches the AM at L = −260.39 s (AM first):
   - **Registered secondary windows:** 0.409 (9 of 10 usable).
   - **Chance:** the same AM time-reversed reaches at most 0.152; the real curve away from this lag 0.156;
     each of the 12 null grids at most 0.181 (8.3 M null shifts in all).
   - **Post hoc values:** 0.581 when a 0.34 s step inside the item is allowed (two parameters fitted
     afterwards); 0.548 on JL1EDU's AM with the eligible windows (7 of the 10 registered windows are usable
     there, below the 75 % rule).
   - **Extent:** K3's windows with p < 0.01 span DRM 22:21:19–22:30:36 (window starts 22:21:19–22:30:17,
     about 9.3 minutes). K1's window from 22:20:47 also gives 0.46 (p 0.04); its window from 22:20:28 does
     not (0.12). Nothing before or after matches.
   - **The AM aired the first part earlier:** Edogawa AM windows from 22:16:59 to 22:23:42 match the AM
     3,411.09 s earlier, so this part also aired at about 21:20:08–21:27:11. The windows from 22:24:01 on
     do not repeat.
   - **The 0.34 s step falls where that repeat ends** (DRM about 22:28:22, AM about 22:24:02). This fits
     two consecutive recorded clips, played out with a gap that differs by 0.34 s on the two services. It
     does not fit a common feed with a fixed long delay, because nothing before or after matches.
5. **In s4, a second, shorter shared stretch is probable (found post hoc), with the DRM first.**
   - **Where:** DRM 10:30:21–10:31:38 (K4 tiles 318.0–375.6 s) matches AM 713.55 s later
     (10:42:14–10:43:31).
   - **Registered envelope (edge of chance):** three K4 windows have their best lag over the whole grid at
     +713.55 s (0.58 / 0.52 / 0.54 against JL1EDU's AM). A cluster this size has permutation p 0.019 (one
     of 8 render-by-AM tests outside K3). The best 4-window block (0.48) is matched or exceeded by 1 of the
     12 null grids (median 0.44, max 0.49).
   - **1 Hz high-pass (post-hoc variant):** the best 4-window block is 0.43 against JL1EDU's AM and 0.36
     against Edogawa's, against a null-grid maximum of 0.17. The global maximum of the common-shift
     statistic falls at +713.55 s in 7 of the 16 s4 combinations (2 renders × 2 AM receivers × 4 window
     sets); in the others it falls at scattered lags.
   - **Agreement:** the lag agrees to 0.01 s across both renders and both AM receivers. This rules out a
     receiver artefact. It is not an independent check against a chance content match, because the two
     AM receptions carry one programme and the two renders the same bits.
   - **Content class:** at +713.55 s the AM's modulation share rises where the DRM switches to speech
     coding (from 0.22–0.35 to 0.40–0.59 at JL1EDU, 0.20–0.28 to 0.44–0.53 at Edogawa). But the AM is
     speech-like in most earlier windows too, and over the whole segment its class does not follow the
     DRM codec class (AUC 0.61–0.63, circular-shift p 0.13–0.20).
   - **Opposite sign to K3's item** (AM first by 260 s in s2, DRM first by 714 s in s4). So no single
     fixed-delay relay explains both.
6. **Apart from these stretches, no match was found for s4 or for the two early s2 renders (K1, K2).**
   - **No constant delay above chance:** in s4 the common-shift statistic covers −241 to −495 s up to
     +2.4–3.3 h, and single windows reach −932 s (K4) and −1,071 s (K5).
   - **The s4 test had power:**
     - A stand-in render that carries the AM programme (JL1EDU AM at K4's tile times, run against the
       Edogawa grid) gives 0.378 at lag 0.00, against 0.145 elsewhere over 455 k shifts.
     - A model based on K3's item predicts about 0.39 per window for a DRM render of a shared s4
       programme (0.28 on a pessimistic scaling).
     - The s4 maxima are 0.084 / 0.150 on the registered secondary windows (K3's item: 0.409) and
       0.076 / 0.132 on keyed12 (K3: 0.284), at chance.
     - So a shared programme at a constant delay in the tested range would have stood out.
   - **Repeat search (M4):** no render other than K3 repeats consistently anywhere in the AM of
     sessions 1–4 (about 15.7 receiver-hours). K4's largest cluster (3 windows, the +713.55 s stretch) is
     what the permutation null gives typically (median 3, p 0.62); the M4 statistic is too coarse for it.
   - **Not tested:** DRM-later-than-AM delays from 16–18 min up to 6.6–6.9 h (no AM was recorded from
     03:51 to 10:25 UTC), and delays that drift by more than about 2 s across windows.
7. **The content descriptors add no independent evidence.**
   - **K3:** at −260.39 s the AM is speech-like in all 15 labelled windows, and 14 of the 15 are
     speech-coded. The agreement (14 of 15) equals the base rate, and the AUC (0.93) rests on one
     non-speech window, at 817.2 s, outside the item (circular-shift p 0.27). The descriptors cannot test
     K3.
   - **s4 at lag 0:** the DRM codec class has one change point (non-speech for 14 windows, then speech from
     10:30:21). The AM shows no relation to it (AUC 0.28–0.72, circular-shift p 0.22–0.83). With one change
     point, that is about two segments of evidence.
8. **Taken together, the results fit the leading reading.** For most of the time, the DRM service carries
   a different programme from the 6100 kHz AM. The two shared at least one recorded item (about 9–10
   minutes in s2, AM first by 260 s) and probably a second (about 77 s in s4, DRM first by 714 s).
   - **Clock error excluded:** the 6140 kHz recording span bounds each render's counter clock to an
     interval of 6.0 s (K3), 88.6 s (K4) and 27.4 s (K5), so neither −260 s nor +714 s is a clock error.
   - **Not established:** which programme 6100 kHz carries. The "first programme" part of the reading is
     not measured here.

## Method in brief

- **Envelope:** `score_capture.log_envelope`. This is a 300–3400 Hz band-pass, then 10 ms RMS, then log10.
- **Post-hoc variant "hp1":** the same envelope after a zero-phase 2nd-order Butterworth 1 Hz high-pass,
  applied to each AM file and each render separately. It was added after critique (see M1) and is used
  only as a robustness check.
- **Window:** one 19.2 s passage tile of `select()`.
- **Correlation:** score_capture's normalised dot product, computed with FFTs. It matches the direct
  formula of `ref_check.window_correlation` to 4e-14 (500 comparisons, `results.json` → `checks`).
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
- **Chance levels:**
  - **Primary, same AM:** the same windows against the time-reversed grid of the same AM (same length,
    same gaps). For the registered ±30 s search, its curve is cut into blocks of 6,000 shifts; the block
    maxima give a median and an empirical p.
  - **Primary, off-match:** the real curve itself, without the parts within 60 s of its peak, of the
    tested lags (−260.39, −260.04, −3,671.48, +713.55 s) and of the ±30 s search.
  - **Sensitivity, 12 null grids:** the seven AM grids of sessions 1–4 time-reversed, and the five forward
    grids of the other sessions; each grid's maximum over all its shifts. The grids differ in length and
    in chance width (s3 is the widest), so exceeding all 12 is weak evidence on its own: it happens at
    chance lags too.
  - **Clusters of per-window best lags:** a permutation null that keeps each window's best AM position and
    permutes which keyed time it belongs to (2,000 permutations; the smallest p it can show is 0.0005).

## M0: regression

`ref_check.check()` was re-run on the three failed runs (`work/refdiag/final/m0_ref_check_*.json`). All
three exit as fails, with the same windows. The largest difference from `ref_check.json` is 1.1e-16. The
coarse search alone (`coarse_offset` on `ref_check.json`'s windows, no `select()`) gives the same peaks to
within 4e-17.

| run | peak (D s) | runner-up (D s) | primary windows |
|---|---|---|---|
| s2 Edogawa 222046Z (K3) | 0.093218 (−26.171) | 0.086703 (+24.19) | −0.033, 0.028 |
| s4 JL1EDU 102501Z (K4) | 0.057963 (+0.673) | 0.055636 (+5.13) | 0.093, −0.169 |
| s4 Edogawa 102501Z (K5) | 0.098120 (−7.061) | 0.086531 (−15.59) | 0.015, 0.051 |

## M1: AM vs AM across receivers (±15 s)

**Method.**
- **Pairs:** every JL1EDU/Edogawa AM file pair of sessions 2–4 that overlaps.
- **Windows:** JL1EDU windows, 19.2 s each, tiled across the overlap.
- **Statistics:** the common-shift peak (L in ms, Edogawa time minus JL1EDU time), the per-window value at
  that lag, and the per-window best.
- **Null:** the same windows against the time-reversed Edogawa segment.
- **Screen figures:** the worst 60 s block within the overlap, as KCBS line over median / re strongest
  other line (dB).

| s | JL1EDU | Edogawa | overlap s | n | peak (L ms) | runner-up | rev. null | per-window at peak lag, median [p25, p75] | per-window best median (null) | JL1EDU dB | Edogawa dB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| s2 | 202236Z | 202929Z | 345 | 16 | 0.619 (+2.8) | 0.221 | 0.055 | 0.684 [0.550, 0.771] | 0.688 (0.359) | 40.8 / −4.4 | 40.8 / −4.1 |
| s2 | 202236Z | 203825Z | 64 | 2 | 0.502 (+2.4) | 0.271 | 0.131 | 0.502 [0.491, 0.513] | 0.502 (0.317) | 39.9 / −8.4 | 43.9 / −3.1 |
| s2 | 210230Z | 210026Z | 1076 | 55 | 0.700 (+2.2) | 0.028 | 0.025 | 0.709 [0.640, 0.787] | 0.709 (0.203) | 28.8 / −15.4 | 29.4 / −17.3 |
| s2 | 210230Z | 212030Z | 119 | 5 | 0.567 (+2.2) | 0.105 | 0.096 | 0.502 [0.400, 0.693] | 0.502 (0.208) | 32.8 / −9.2 | 42.1 / +1.4 |
| s2 | 212237Z | 212030Z | 1075 | 55 | 0.535 (+1.5) | 0.073 | 0.029 | 0.554 [0.392, 0.682] | 0.555 (0.263) | 32.8 / −11.8 | 39.6 / −8.3 |
| s2 | 212237Z | 214035Z | 120 | 5 | 0.265 (0.0) | 0.164 | 0.170 | 0.265 [0.235, 0.281] | 0.281 (0.311) | 41.2 / −2.6 | 39.6 / −4.4 |
| s2 | 214243Z | 214035Z | 1074 | 55 | 0.441 (+0.7) | 0.102 | 0.043 | 0.449 [0.330, 0.582] | 0.456 (0.310) | 36.1 / −10.4 | 37.1 / −10.7 |
| s2 | 214243Z | 220040Z | 106 | 4 | 0.835 (+1.0) | 0.107 | 0.147 | 0.822 [0.777, 0.880] | 0.822 (0.238) | 50.2 / +8.3 | 52.6 / +18.2 |
| s2 | **220232Z** | **220040Z** | 1090 | 55 | **0.781** (+1.2) | 0.041 | 0.024 | 0.797 [0.764, 0.835] | 0.797 (0.223) | 46.0 / +17.2 | 50.4 / +19.3 |
| s2 | **220232Z** | **222046Z** | 105 | 4 | **0.786** (+1.3) | 0.091 | 0.131 | 0.772 [0.727, 0.831] | 0.772 (0.209) | 52.6 / +24.4 | 55.3 / +26.5 |
| s2 | 230204Z | 230057Z | 1134 | 58 | 0.170 (+2.2) | 0.081 | 0.107 | 0.158 [−0.077, 0.455] | 0.528 (0.557) | 42.3 / −7.5 | 39.4 / −9.0 |
| s2 | 230204Z | 232103Z | 60 | 2 | 0.603 (+11.56 s) | 0.575 | 0.510 | 0.603 [0.594, 0.611] | 0.610 (0.522) | 42.8 / −1.9 | 46.4 / −0.8 |
| s2 | 232211Z | 232103Z | 469 | 23 | 0.167 (+1.8) | 0.120 | 0.097 | 0.221 [−0.011, 0.365] | 0.566 (0.515) | 41.6 / −6.0 | 43.6 / −3.5 |
| s3 | 002500Z | 002500Z | 1199 | 60 | 0.092 (+1.9) | 0.043 | 0.060 | 0.122 [−0.109, 0.286] | 0.534 (0.526) | 40.2 / −2.7 | 44.5 / −4.9 |
| s3 | 004507Z | 004508Z | 1198 | 60 | 0.092 (+15.00 s) | 0.083 | 0.118 | 0.161 [−0.085, 0.299] | 0.480 (0.499) | −5.1 / −52.0 | −8.1 / −58.7 |
| s4 | **102501Z** | **102501Z** | 1188 | 60 | **0.381** (+1.0) | 0.126 | 0.034 | 0.377 [0.259, 0.531] | 0.411 (0.345) | 43.9 / +35.2 | 41.6 / +33.9 |
| s4 | 104500Z | 104500Z | 1071 | 54 | 0.408 (+1.7) | 0.084 | 0.048 | 0.438 [0.292, 0.537] | 0.449 (0.336) | 41.8 / −0.7 | 37.3 / −0.8 |
| s4 | 110500Z | 111736Z | 434 | 21 | 0.385 (+0.3) | 0.066 | 0.080 | 0.417 [0.266, 0.520] | 0.430 (0.277) | 29.4 / −8.4 | 25.7 / −9.1 |
| s4 | 112500Z | 112500Z | 1163 | 59 | 0.393 (−0.1) | 0.027 | 0.035 | 0.367 [0.291, 0.496] | 0.376 (0.251) | 28.0 / −10.7 | 29.6 / −8.8 |
| s4 | 120500Z | 120500Z | 1187 | 60 | 0.668 (−0.9) | 0.036 | 0.030 | 0.682 [0.611, 0.742] | 0.682 (0.215) | 26.3 / −12.8 | 28.9 / −10.8 |
| s4 | 122500Z | 123857Z | 353 | 16 | 0.591 (−1.8) | 0.193 | 0.117 | 0.641 [0.513, 0.720] | 0.641 (0.320) | 34.8 / −6.2 | 33.6 / −5.9 |
| s4 | 124500Z | 124858Z | 698 | 35 | 0.416 (−1.4) | 0.117 | 0.055 | 0.404 [0.315, 0.597] | 0.439 (0.310) | 33.9 / −7.5 | 36.8 / −2.9 |
| s4 | 130500Z | 131736Z | 428 | 20 | 0.581 (−0.5) | 0.046 | 0.035 | 0.594 [0.549, 0.616] | 0.594 (0.185) | 21.6 / −17.4 | 19.9 / −19.4 |
| s4 | 134500Z | 135205Z | 349 | 16 | 0.575 (−1.0) | 0.034 | 0.033 | 0.564 [0.536, 0.620] | 0.564 (0.173) | −7.9 / −49.2 | −6.2 / −46.2 |

**Lag 0 with the registered envelope and with the 1 Hz high-pass, and the slow part of the envelope.**
Per-window value at lag 0 (best within 30 ms), median, with the reversed null at the same positions in
brackets; the share of windows above the null's 95th percentile (hp1); the share of each window's
envelope power below 1 Hz (median, JL1EDU / Edogawa); and the per-window agreement of the parts below and
above 1 Hz.

| s | JL1EDU | Edogawa | registered (null) | hp1 (null) | hp1 above null p95 | power below 1 Hz J / E | agreement below / above 1 Hz |
|---|---|---|---|---|---|---|---|
| s2 | 202236Z | 202929Z | 0.688 (−0.058) | 0.713 (0.030) | 1.00 | 0.58 / 0.57 | 0.58 / 0.71 |
| s2 | 202236Z | 203825Z | 0.502 (0.016) | 0.606 (0.032) | 1.00 | 0.62 / 0.44 | 0.42 / 0.61 |
| s2 | 210230Z | 210026Z | 0.709 (0.029) | 0.742 (0.034) | 1.00 | 0.23 / 0.24 | 0.62 / 0.74 |
| s2 | 210230Z | 212030Z | 0.502 (0.035) | 0.532 (0.035) | 1.00 | 0.42 / 0.23 | 0.63 / 0.53 |
| s2 | 212237Z | 212030Z | 0.555 (0.004) | 0.635 (0.043) | 1.00 | 0.37 / 0.43 | 0.39 / 0.64 |
| s2 | 212237Z | 214035Z | 0.265 (−0.089) | 0.424 (0.039) | 1.00 | 0.55 / 0.70 | 0.14 / 0.42 |
| s2 | 214243Z | 214035Z | 0.449 (−0.012) | 0.627 (0.026) | 1.00 | 0.56 / 0.59 | 0.35 / 0.63 |
| s2 | 214243Z | 220040Z | 0.822 (−0.045) | 0.874 (0.055) | 1.00 | 0.42 / 0.45 | 0.74 / 0.87 |
| s2 | 220232Z | 220040Z | 0.797 (0.023) | 0.854 (0.039) | 1.00 | 0.30 / 0.32 | 0.67 / 0.85 |
| s2 | 220232Z | 222046Z | 0.772 (0.041) | 0.878 (0.003) | 1.00 | 0.30 / 0.27 | 0.46 / 0.88 |
| s2 | 230204Z | 230057Z | 0.158 (−0.021) | 0.369 (0.033) | 1.00 | 0.86 / 0.86 | 0.07 / 0.37 |
| s2 | 230204Z | 232103Z | −0.178 (0.365) | 0.489 (0.032) | 1.00 | 0.78 / 0.83 | −0.38 / 0.49 |
| s2 | 232211Z | 232103Z | 0.221 (0.009) | 0.415 (0.019) | 1.00 | 0.88 / 0.87 | 0.13 / 0.42 |
| s3 | 002500Z | 002500Z | 0.122 (0.040) | 0.333 (0.018) | 1.00 | 0.90 / 0.84 | 0.06 / 0.33 |
| s3 | 004507Z | 004508Z | 0.138 (−0.001) | 0.277 (0.026) | 0.97 | 0.90 / 0.77 | 0.09 / 0.28 |
| s4 | 102501Z | 102501Z | 0.378 (−0.024) | 0.515 (0.022) | 1.00 | 0.70 / 0.69 | 0.29 / 0.52 |
| s4 | 104500Z | 104500Z | 0.444 (0.008) | 0.573 (0.039) | 1.00 | 0.63 / 0.59 | 0.31 / 0.56 |
| s4 | 110500Z | 111736Z | 0.417 (−0.005) | 0.645 (0.029) | 1.00 | 0.47 / 0.51 | 0.13 / 0.65 |
| s4 | 112500Z | 112500Z | 0.367 (−0.005) | 0.570 (0.038) | 1.00 | 0.45 / 0.53 | 0.19 / 0.57 |
| s4 | 120500Z | 120500Z | 0.682 (0.004) | 0.771 (0.021) | 1.00 | 0.32 / 0.32 | 0.48 / 0.77 |
| s4 | 122500Z | 123857Z | 0.641 (−0.137) | 0.651 (0.033) | 1.00 | 0.54 / 0.49 | 0.65 / 0.65 |
| s4 | 124500Z | 124858Z | 0.404 (0.031) | 0.543 (0.027) | 1.00 | 0.48 / 0.68 | 0.31 / 0.54 |
| s4 | 130500Z | 131736Z | 0.594 (0.022) | 0.587 (0.021) | 1.00 | 0.22 / 0.21 | 0.54 / 0.59 |
| s4 | 134500Z | 135205Z | 0.564 (0.025) | 0.597 (0.029) | 1.00 | 0.18 / 0.21 | 0.46 / 0.60 |

- **With the registered envelope, a clear common programme at lag 0 in 18 of 24 pairs.**
  - Their peaks range from 0.38 to 0.84. One more pair is marginal: 21:40 (5 windows), 0.265, with its
    per-window best (0.281) below its null (0.311). Five pairs look weak or absent (late s2 and s3).
  - 22 pairs peak at lag 0, at L = −1.8 to +2.8 ms. So the two receivers' 6100 kHz timestamps agree to
    within about 5 ms.
  - The bold rows are the failed runs' times.
- **With the 1 Hz high-pass, every pair shares a programme at lag 0.** In 23 of the 24 pairs every window
  is above the null's 95th percentile (97 % in the 24th, s3 00:45). This includes the five weak pairs:
  for example s2 23:02 rises from 0.158 to 0.369, and s3 00:25 from 0.122 to 0.333, against nulls of
  0.02–0.03.
- **A common programme does not identify the station.**
  - At the times of the five weak pairs, KCBS's line is 39–45 dB over the median but 1–9 dB below another
    carrier, or absent (s3 00:45, 5–8 dB below the median).
  - The pairs also agree where KCBS's carrier is absent (s4 13:45, 0.575). The coherent AM then carries
    whatever dominates.
  - None of these pairs comes from a failed run.
- **Why s4 10:25 is lower (0.38) than s2 22:00 (0.78): mostly slow variation that differs between the
  receivers.**
  - Below 1 Hz lies 70 % / 69 % of each s4 10:25 AM window's envelope power, against 30 % / 32 % at s2
    22:02.
  - The receivers agree less below 1 Hz (0.29, against 0.67 at s2 22:02) than above it (0.52, against
    0.85).
  - Across the 24 pairs, the slow share and the lag-0 agreement have a Spearman correlation of −0.81.
  - The cause is not tested; independent fading at the two receivers is one possibility.
  - So the chance levels and sensitivities below depend on the envelope. The registered one is used for
    all main results, the high-pass only as a check.

## M2: DRM vs DRM across receivers (±120 s, positive control)

**Method.**
- **Reference:** the JL1EDU render's tiles. The expected shift is exact in counter terms.
- **Window sets:**
  - joint12 / joint8: the reference tile has at least 12 / 8 keyed groups, and the other render has at
    least 12 / 8 complete groups (`native_runs` in `rx/native-text.json`) among the same 16;
  - ref_eligible / ref_keyed8: implementation A's sets, which use the reference render only.
- **Masked:** frames in groups that are not complete at the other render are left out (also at the
  reference, where known). For K1 only the other render's gaps are masked, because K1 has no
  `native-text.json`.
- `native_runs` counts complete groups (373 / 620 / 797 / 433 for K2–K5, equal to `complete_groups` in
  `report.json`), not all groups with data (580 / 817 / 832 / 569).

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
- **The s4 renders agree almost perfectly where both receivers have the same complete groups:** a masked
  median of 0.98.
  - Unmasked values are lower because a group keyed at one receiver is concealment at the other.
  - In s4, where the other render has 3 or fewer complete groups, the median at L = 0 is 0.00–0.02.
- **What this shows and does not show.**
  - It shows that the decode and the method are consistent across receivers.
  - It does not show that the audio is the broadcast audio: the same bits through the same deterministic
    decoder would agree even if the decode were wrong. Only the matches with the AM (M3) show content.

## M3: AM vs DRM over every lag the session allows

**Method.**
- **Targets:** each render against its own receiver's AM grid ("own") and the other receiver's ("other").
- **Rule:** 75 %. "At centre" is the statistic at L = 0.
- **Chance:** see *Method in brief*. "±30 s chance" is the same-AM reversed level for a maximum over the
  registered search (median of 6,000-shift block maxima, with the empirical p of the real value).

**Registered envelope.**

| render | AM | windows (n) | at centre | best within ±30 s (L) | ±30 s chance median (p) | best over all lags (L s) | shifts, lag range (s) | same AM reversed, max | off-match max | 12 null grids max median / max (n ≥ real) |
|---|---|---|---|---|---|---|---|---|---|---|
| K1 s2 J 220232Z | own | keyed12 (4) | 0.061 | 0.110 (−0.35) | 0.144 (0.91) | 0.230 (−1142.31) | 0.77 M, −8042..+4251 | 0.256 | 0.222 | 0.241 / 0.291 (8) |
|  | other | keyed12 (4) | 0.012 | 0.106 (+22.98) | 0.142 (0.96) | 0.280 (+2999.79) | 0.98 M, −6045..+4252 | 0.232 | 0.244 | 0.241 / 0.291 (1) |
| K2 s2 E 220040Z | own | keyed12 (5) | −0.001 | 0.131 (+17.69) | 0.128 (0.47) | 0.230 (−1007.79) | 1.00 M, −5915..+4351 | 0.206 | 0.225 | 0.217 / 0.251 (4) |
|  | other | keyed12 (5) | 0.011 | 0.143 (−9.31) | 0.134 (0.41) | 0.247 (+3230.91) | 0.81 M, −8077..+4355 | 0.231 | 0.234 | 0.217 / 0.251 (1) |
| **K3 s2 E 222046Z** | own | registered secondary (10) | −0.004 | 0.093 (−26.37) | 0.088 (0.38) | **0.409** (−260.39) | 0.97 M, −6692..+3624 | 0.152 | 0.156 | 0.150 / 0.181 (0) |
|  | own | eligible (12) | 0.009 | 0.077 (−26.38) | 0.078 (0.53) | **0.460** (−260.39) | 1.01 M, −6705..+3816 | 0.132 | 0.132 | 0.145 / 0.175 (0) |
|  | own | keyed12 (21) | 0.022 | 0.068 (+24.02) | 0.070 (0.59) | **0.284** (−260.39) | 0.97 M, −6724..+3163 | 0.126 | 0.127 | 0.130 / 0.168 (0) |
|  | other | eligible (12) | — | — | — | **0.548** (−260.39) | 0.85 M, −8747..+3815 | 0.140 | 0.154 | 0.145 / 0.175 (0) |
| **K4 s4 J 102501Z** | own | registered secondary (30) | 0.002 | 0.058 (+1.00) | 0.048 (0.20) | 0.084 (+164.62) | 1.22 M, −490..+11952 | 0.092 | 0.076 | 0.090 / 0.109 (7) |
|  | own | keyed12 (47) | 0.005 | 0.061 (+5.64) | 0.043 (0.06) | 0.076 (+620.12) | 1.23 M, −241..+12048 | 0.081 | 0.073 | 0.084 / 0.101 (9) |
|  | other | registered secondary (30) | 0.044 | 0.067 (−16.51) | 0.054 (0.13) | 0.076 (+80.91) | 0.45 M, −490..+8540 | 0.080 | 0.075 | 0.090 / 0.109 (10) |
|  | other | keyed12 (47) | 0.022 | 0.061 (+2.65) | 0.048 (0.14) | 0.075 (+8599.09) | 0.39 M, −240..+8636 | 0.070 | 0.073 | 0.084 / 0.101 (9) |
| **K5 s4 E 102501Z** | own | registered secondary (10) | −0.058 | 0.098 (−10.88) | 0.095 (0.46) | 0.150 (−488.43) | 0.42 M, −495..+8382 | 0.141 | 0.129 | 0.152 / 0.167 (7) |
|  | own | keyed12 (18) | −0.060 | 0.072 (+14.47) | 0.077 (0.62) | 0.132 (+1396.95) | 0.32 M, −245..+8143 | 0.129 | 0.131 | 0.136 / 0.158 (7) |
|  | other | registered secondary (10) | −0.085 | 0.109 (−10.88) | 0.086 (0.10) | 0.147 (+2325.49) | 1.17 M, −495..+11794 | 0.157 | 0.135 | 0.152 / 0.167 (8) |
|  | other | keyed12 (18) | −0.078 | 0.069 (−10.85) | 0.070 (0.51) | 0.117 (+1432.76) | 1.17 M, −246..+11794 | 0.141 | 0.115 | 0.136 / 0.158 (10) |

- **K3 "other" has no ±30 s values.** Only K3's first 3 tiles have JL1EDU AM at L = 0, fewer than the
  75 % rule needs.
- **Exceeding all 12 null grids is not enough on its own.** K3's registered secondary windows on JL1EDU's
  AM peak at 0.185 at −8,678.59 s (at the grid edge, 8 of 10 windows usable). That is above all 12 null
  grids (maximum 0.181), but no per-window cluster forms there, and the same-AM reversed level (0.149)
  and the off-match level (0.153) are close below it. It is not a match.

**1 Hz high-pass (post-hoc variant).**

| render | AM | windows (n) | best within ±30 s (L) | ±30 s chance median (p) | best over all lags (L s) | same AM reversed, max | off-match max | 12 null grids max median / max (n ≥ real) |
|---|---|---|---|---|---|---|---|---|
| K1 s2 J 220232Z | own | keyed12 (4) | 0.082 (−0.91) | 0.087 (0.70) | 0.118 (−417.53) | 0.131 | 0.113 | 0.129 / 0.148 (8) |
|  | other | keyed12 (4) | 0.090 (+22.45) | 0.088 (0.44) | 0.137 (−1906.12) | 0.148 | 0.113 | 0.129 / 0.148 (3) |
| K2 s2 E 220040Z | own | keyed12 (5) | 0.089 (+25.35) | 0.078 (0.18) | 0.105 (+368.31) | 0.110 | 0.102 | 0.102 / 0.128 (5) |
|  | other | keyed12 (5) | 0.084 (+16.15) | 0.078 (0.30) | 0.115 (−3119.33) | 0.105 | 0.104 | 0.102 / 0.128 (2) |
| **K3 s2 E 222046Z** | own | registered secondary (10) | 0.061 (+17.00) | 0.054 (0.15) | **0.388** (−260.39) | 0.077 | 0.073 | 0.073 / 0.085 (0) |
|  | own | eligible (12) | 0.051 (−5.22) | 0.049 (0.44) | **0.439** (−260.39) | 0.071 | 0.068 | 0.067 / 0.075 (0) |
|  | own | keyed12 (21) | 0.039 (−5.19) | 0.037 (0.33) | **0.244** (−260.39) | 0.051 | 0.053 | 0.048 / 0.052 (0) |
|  | other | eligible (12) | — | — | **0.589** (−260.39) | 0.071 | 0.071 | 0.067 / 0.075 (0) |
| **K4 s4 J 102501Z** | own | registered secondary (30) | 0.034 (+18.23) | 0.032 (0.33) | **0.053** (+713.56) | 0.045 | 0.045 | 0.042 / 0.046 (0) |
|  | own | keyed12 (47) | 0.026 (+18.22) | 0.025 (0.40) | **0.039** (+713.56) | 0.034 | 0.034 | 0.034 / 0.036 (0) |
|  | other | registered secondary (30) | 0.026 (−25.54) | 0.031 (0.96) | **0.047** (+713.56) | 0.042 | 0.040 | 0.042 / 0.046 (0) |
|  | other | keyed12 (47) | 0.022 (−26.54) | 0.025 (0.83) | 0.038 (+6397.41) | 0.035 | 0.033 | 0.034 / 0.036 (0) |
| **K5 s4 E 102501Z** | own | registered secondary (10) | 0.056 (+13.66) | 0.055 (0.47) | 0.071 (+236.43) | 0.073 | 0.065 | 0.073 / 0.082 (8) |
|  | own | keyed12 (18) | 0.037 (+13.66) | 0.040 (0.80) | 0.051 (+1060.40) | 0.055 | 0.051 | 0.055 / 0.058 (10) |
|  | other | registered secondary (10) | 0.056 (+14.02) | 0.056 (0.46) | **0.087** (+713.55) | 0.078 | 0.081 | 0.073 / 0.082 (0) |
|  | other | keyed12 (18) | 0.040 (+21.84) | 0.042 (0.71) | 0.059 (+9061.34) | 0.056 | 0.058 | 0.055 / 0.058 (0) |

- The registered search still fails at chance with the high-pass (best within ±30 s, p 0.15–0.96).
- The global maximum falls at +713.55 s in 4 of 4 window sets for K4 against JL1EDU's AM, 2 of 4 against
  Edogawa's, and 1 of 4 for K5 against JL1EDU's (eligible and keyed8 sets are in `results.json`).
- Its margins over the same-AM and off-match levels are small (for K4 own, registered secondary: 0.053
  against 0.045), because only 4 of 30–47 windows match. The per-window statistics below are sharper.

**Per-window best lag over the whole grid** (windows with at least 8 keyed groups):
- **Cluster size:** the largest number of windows whose best lags fall within one 2 s span, with the
  permutation p.
  - K3: 13 of 35 windows at −260.39 s against its own AM, 10 against the other (p 0.0005 each; the
    12 null grids give at most 2).
  - K4, registered envelope: 3 of 48 at +713.55 s against JL1EDU's AM (318.0, 337.2 and 375.6 s;
    p 0.019). Against Edogawa's AM: 2 at −215.79 s (p 0.59).
  - K4, hp1: 4 against JL1EDU's AM (three at +713.55 s, one at +711.6 s; p 0.0005); 3 at +713.55 s
    against Edogawa's (318.0–356.4 s; p 0.012).
  - K5: 1 (registered); hp1: 2 at +713.55 s against JL1EDU's AM (p 0.12).
  - K1 and K2: 1 (registered). hp1: K1 2 at −260.39 s (its last two windows, inside K3's item; p 0.09);
    K2 2 at −8.85 s (p 0.14).
- **Best block of 4 consecutive keyed12 windows,** over all lags:

  | render, AM | registered: block (L s) | null grids median / max | hp1: block (L s) | null grids median / max |
  |---|---|---|---|---|
  | K3, own | 0.688 (−260.04) | 0.458 / 0.554 | 0.647 (−260.38) | 0.137 / 0.156 |
  | K4, own (JL1EDU) | 0.482 (+713.55) | 0.440 / 0.488 | 0.426 (+713.55) | 0.141 / 0.168 |
  | K4, other (Edogawa) | 0.462 (+8172.95) | 0.440 / 0.488 | 0.356 (+713.55) | 0.141 / 0.168 |
  | K5, other (JL1EDU) | 0.335 (+9126.72) | 0.385 / 0.440 | 0.220 (+713.55) | 0.140 / 0.164 |

  On the other renders the hp1 blocks stay within their nulls (K1 0.118–0.137, K2 0.130–0.131,
  K5 own 0.156).
- **Probe at +711.5…+715.5 s** (post hoc, each window's p from blocks of the same width elsewhere on its
  curve): 6 of 48 K4 windows have p < 0.01 against JL1EDU's AM, about 0.5 expected. Three of them are the
  cluster above, at +713.552…+713.558 s; the other three are at other lags in the probe. Against
  Edogawa's AM, 318.0 s (0.518) and 337.2 s (0.325) are at +713.554 s; for K5 against JL1EDU's AM,
  375.6 s (0.429) is at +713.551 s.
- **Per-window values at +713.55 s,** registered envelope, K4 against JL1EDU's AM: 0.583 / 0.518 / 0.286 /
  0.539 for the tiles from 318.0 to 375.6 s, and −0.065 and −0.197 for the tiles just before and after.
- **No drifting delay.** The longest run of adjacent windows whose best lags lie within 3 s of each other:
  - K3: 5 windows (3 against JL1EDU's AM with the registered envelope); the null grids give at most 2.
  - Registered envelope, other renders: at most 2 (K4: +713.55 s against JL1EDU's AM, −215.79 s against
    Edogawa's), which the null grids also give.
  - hp1: 3 for K4 against Edogawa's AM and 2 for K4 and K5 against JL1EDU's, all at +713.55 s, and 2 for
    K1 at −260.39 s (inside K3's item); the null grids give at most 1.
  - No run follows a lag that changes from window to window.

**The 50 % rule is not used for the conclusions.** It lets a lag count when half the windows are usable.
With few windows this gives edge maxima, for example:
- K1: 0.36 at +2,951 s, from 2 adjacent windows, which beats its nulls;
- K4: 0.085 at −588 s;
- K5: 0.203 at +4,181 s.

**Testable range in s4.** The s4 AM starts with the keyed segments (10:25:03).
- **Common-shift statistic:** it reaches L = −241 to −495 s, depending on the window set.
- **Single windows:** keyed8 windows reach −932 s (K4) and −1,071 s (K5), i.e. 16–18 min.
- **Untested:** DRM-later-than-AM delays from 16–18 min up to 6.6–6.9 h. The s3 AM ends at 03:51:27 and
  the s4 AM starts at 10:25:03.
- **Tested by M4 only:** longer delays, against the AM of sessions 1–3.

**Power of the s4 test.**
- **Stand-in render:** JL1EDU AM windows at K4's tile times, run through the same whole-grid scan against
  the Edogawa s4 grid, give 0.378 at lag 0.00 against 0.145 elsewhere (registered secondary times, 455 k
  shifts), and 0.381 against 0.090 (keyed12 times). With hp1: 0.498 against 0.038.
- **Render fidelity, from K3's item** (post hoc; 10 tiles with all three signals): DRM against Edogawa AM
  0.593, DRM against JL1EDU AM 0.536, AM against AM 0.803 (medians). If each correlates with the clean
  programme independently, the render's envelope correlates with the programme at about 0.63.
- **Expected in s4:** 0.63 × √0.377 ≈ 0.39 per window for a DRM render of a shared programme (0.28 if
  K3's DRM-vs-AM value is scaled linearly by the AM-vs-AM ratio). The +713.55 s windows give 0.29–0.58,
  in that range.
- **So:** a shared programme at a constant delay within the tested s4 range would have given values about
  2–5 times the s4 maxima found (0.08–0.15). This rests on the stand-in and on the model's assumptions.

### Follow-up on K3's match (post hoc: lags chosen after M3)

- **Where the match holds.** Within L = −262…−258 s, 17 of 51 windows have p < 0.01 against Edogawa's AM,
  and 11 of the 17 windows that have JL1EDU AM at that lag.
  - **Values:** 0.38–0.85, median 0.59.
  - **Time:** window starts from DRM 22:21:19 to 22:30:17; the last window ends 22:30:36.
  - **K1's windows at the same DRM time:** 22:20:28 gives 0.12 (p 0.55), 22:20:47 gives 0.46 (p 0.04),
    22:21:06 gives 0.36 (p 0.013), the last two at −260.39 s. So the item starts in the DRM between about
    22:20:28 and 22:20:47.
- **A step inside the item.** The lag is −260.385 s (median) before keyed 450 s and −260.043 s after.
  The window from 22:28:02 (433.2 s) is still at −260.378 s, the one from 22:28:22 (452.4 s) already at
  −260.049 s. So the 0.34 s step falls near DRM 22:28:22, AM 22:24:02.
- **Not in the AM recording's timing.** The receipt of K3's AM file shows a largest timestamp jump of
  27 µs and a net drift of 0.16 ms over 1,200 s.
- **The registered windows at −260.39 s:**
  - secondary mean 0.409, from 9 usable windows; 0.581 with the step;
  - primary windows 0.715 and 0.669;
  - against JL1EDU's AM: secondary 0.514 (7 usable), primary 0.665 and 0.671.
- **The AM's own repeat.** Edogawa AM windows across the matched stretch (22:16:59–22:25:56) were slid
  over the s2 AM.
  - 19 of 28 windows find their best match at −3,411.09 s: those from 22:16:59 to 22:23:42 (0.35–0.82 at
    that lag). One of the remaining earlier windows falls on a gap of the earlier recording, and one has
    its best elsewhere.
  - The windows from 22:24:01 to 22:25:56 do not repeat (−0.33 to 0.19 at that lag).
  - So the earlier airing ran from about 21:20:08 to 21:27:11. It covers about 7 of the 9–10 minutes that
    the DRM shared.
  - The K3 runner-up at −3,671.48 s (0.286, registered secondary windows) is that earlier airing
    (−3,411.09 − 260.39). 9 of 51 windows have p < 0.01 there.
- **The step and the end of the repeat coincide.** The DRM's step lies between the windows from 22:28:02
  and 22:28:22 (AM 22:23:42–22:24:02), and the AM's repeat ends between its windows from 22:23:42 and
  22:24:01. This fits a boundary between two clips, played out with gaps that differ by 0.34 s. A fault
  in the DRM render's timeline at that point is not excluded.
- **Which carrier had the earlier airing.** At 21:20–21:27, Edogawa's KCBS line was −0.7 to +5.5 dB
  relative to the strongest other line, and its AM matched 0.35–0.82. JL1EDU's line was 0.9–9.2 dB below
  another line, and its AM matched 0.07–0.70 (weakest where its line was lowest). This fits the item
  being on KCBS's line, but does not prove it.
- **Before and after the item.** Nothing matches before 22:20:47 (K2, and K1's earlier windows) or after
  the item. The last matching window (from 22:30:17) is coded as mixed; from 22:30:36 the DRM is coded
  as non-speech, where labelled.

## M4: repeat search over all AM of sessions 1–4

**Method.**
- **Windows:** every tile with at least 8 keyed groups, 149 in all.
- **Search:** each window against all AM of sessions 1–4, both receivers: 5,530,738 positions per window.
- **Hits:** the top 3 per AM grid, at least 5 s apart.
- **Clusters:** windows whose hits on one grid share an offset (AM time minus DRM time) within ±1 s.
- **Nulls:**
  - the same against the time-reversed grids;
  - for the largest cluster, a permutation null: each window keeps its hits, and the keyed times are
    permuted (2,000 permutations).
- **Per-window best, pooled:**
  - real: p50 0.560, p95 0.772, p99 0.893, max 0.903;
  - null: p50 0.512, p95 0.769, p99 0.876, max 0.931.
  - Single-window maxima of 0.7–0.9 occur at chance with this envelope.

| render | n | per-window best median / max | reversed null median / max | windows above null max | largest clusters (windows, grid, offset s, mean r) | reversed null largest | largest cluster: permutation median / p95 (p) |
|---|---|---|---|---|---|---|---|
| K1 | 14 | 0.559 / 0.780 | 0.558 / 0.780 | 1 | 2, s2 J, −7953.24 (0.50); 2, s1 J, −30084.18 (0.45); 1, s3 J, +8940.46 (0.78) | 1 | 2: 2 / 2 (0.91) |
| K2 | 23 | 0.602 / 0.740 | 0.573 / 0.722 | 1 | 2, s2 E, +3012.48 (0.62); 2, s3 E, +8358.05 (0.59); 2, s3 J, +17294.44 (0.59) | 2 | 2: 2 / 3 (1.00) |
| K3 | 35 | 0.608 / 0.903 | 0.497 / 0.931 | 0 | **15, s2 E, −260.39 (0.61); 10, s2 J, −260.39 (0.56); 7, s2 E, −3671.48 (0.44)** | 2 | 15: 2 / 3 (0.0005) |
| K4 | 48 | 0.469 / 0.885 | 0.451 / 0.825 | 1 | 3, s4 J, +713.55 (0.55); 3, s4 E, −215.84 (0.39); 2, s2 J, −50847.48 (0.72) | 2 | 3: 3 / 3 (0.62) |
| K5 | 29 | 0.502 / 0.901 | 0.532 / 0.888 | 1 | 2, s3 E, −34532.43 (0.74); 2, s2 J, −50599.87 (0.53); 2, s4 J, +146.92 (0.51) | 2 | 2: 2 / 3 (1.00) |

- **K3's item is the only clear repeat** (15 / 10 / 7 windows; permutation median 2).
- **3-window clusters are common here.** K3 also has 3-window clusters on s1 JL1EDU at −30,922.73 s and
  on s4 Edogawa at +43,555.16 s, and the permutation median for K4 is 3. So M4 cannot pick out K4's
  +713.55 s stretch or its −215.84 s cluster; M3's per-window statistics do better (the −215.84 s cluster
  does not appear with hp1).
- **No other render's windows repeat** consistently anywhere in the AM of sessions 1–4. The top single
  hits are isolated windows, and each such window scores 0.70–0.90 at several unrelated AM times.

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
- **What it shows:** that the audio follows the signalled modes, which are sent in the clear. It does not
  show that the content is the broadcast content.
- **Composition:** 20 of the 23 non-speech windows are the s4 music stretch, counted in both renders
  (K4 14, K5 6). On s2 alone (3 non-speech windows) the AUCs are 0.905 and 0.937.
- **Pause fraction:** about two thirds of the slots are erased or concealed, so the pause fraction may
  partly reflect codec-dependent concealment rather than speech pauses. This is not tested.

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
label). "Constant call" is the agreement of always calling the majority label; the AUC's p is two-sided,
from circular shifts of the AM sequence against the labels.

| render | AM | lag | labelled (speech / non-speech coded) | codec runs | AM speech-like | agree | constant call | AM AUC mod (p) | AM median mod share / envelope range dB | Spearman AM vs DRM, mod / pause |
|---|---|---|---|---|---|---|---|---|---|---|
| K3 | own | 0 | 16 (15 / 1) | 3 | 13 | 12 / 16 | 0.94 | 0.47 (1.00) | 0.44 / 16.8 | 0.11 / 0.10 |
| K3 | own | −260.39 s | 15 (14 / 1) | 3 | 15 | 14 / 15 | 0.93 | 0.93 (0.27) | 0.51 / 18.7 | 0.51 / 0.56 |
| K4 | own | 0 | 46 (32 / 14) | 2 | 25 | 23 / 46 | 0.70 | 0.41 (0.72) | 0.34 / 10.3 | −0.07 / −0.03 |
| K4 | other | 0 | 46 (32 / 14) | 2 | 23 | 29 / 46 | 0.70 | 0.60 (0.83) | 0.31 / 8.2 | 0.06 / — |
| K4 | own | +713.55 s | 45 (31 / 14) | 2 | 37 | 29 / 45 | 0.69 | 0.61 (0.13) | 0.40 / 9.9 | −0.03 / 0.06 |
| K4 | other | +713.55 s | 45 (31 / 14) | 2 | 37 | 31 / 45 | 0.69 | 0.63 (0.20) | 0.40 / 9.2 | −0.08 / −0.10 |
| K5 | own | 0 | 18 (12 / 6) | 2 | 8 | 10 / 18 | 0.67 | 0.72 (0.22) | 0.31 / 8.3 | 0.34 / 0.14 |
| K5 | other | 0 | 18 (12 / 6) | 2 | 10 | 6 / 18 | 0.67 | 0.28 (0.28) | 0.33 / 10.0 | −0.16 / 0.06 |
| K5 | own | +713.55 s | 18 (12 / 6) | 2 | 12 | 8 / 18 | 0.67 | 0.49 (1.00) | 0.38 / 9.0 | 0.15 / — |
| K5 | other | +713.55 s | 18 (12 / 6) | 2 | 15 | 13 / 18 | 0.67 | 0.74 (0.17) | 0.41 / 10.3 | 0.26 / 0.30 |

- **The AM channel is compressed.** Its envelope range is 8–19 dB, against 44–51 dB for the keyed audio,
  so its pause fraction is nearly always 0. The modulation share is the usable AM descriptor.
- **K3:** the agreement at −260.39 s equals the constant call, and the AUC rests on one non-speech window
  (817.2 s, DRM 22:34:27, outside the item). The descriptors cannot test K3. Agreement at a lag chosen by
  maximising the envelope correlation is partly circular in any case.
- **s4:** the DRM codec class runs non-speech for 14 windows, then speech from 10:30:21 to the end: one
  change point. At lag 0 the AM's relation to it is at chance with either receiver.
- **s4 at +713.55 s:** the AM's modulation share rises at the switch (JL1EDU: 0.35 / 0.22 / 0.28 in the
  three windows before, 0.40 / 0.59 / 0.53 after; Edogawa: 0.28 / 0.22 / 0.20, then 0.48 / 0.53 / 0.44).
  But 37 of 45 AM windows are speech-like at this lag, and the AUC is not significant.
- **K1 and K2:** each has only 4 labelled windows, so no result.

## What it means for a new capture test

- **A 6100 kHz AM reference can align only when the DRM service carries the same audio.** In sessions 2–4
  that was true for one recorded item of about 9–10 minutes and, probably, a stretch of about 77 s, out
  of about 58 minutes of DRM broadcast time:
  - the five renders cover s2 22:02–22:41 and s4 10:25–10:45;
  - the shared audio came at −260 s and +714 s, not at November 28's −5 s.
- **The carrier screen cannot predict this.** It measures KCBS's line, not programme identity. Both s4
  runs had KCBS 34–35 dB above other lines, and both receivers heard one stable AM programme.
- **The ±30 s search missed both shared stretches.** K3's item also had a 0.34 s step inside it.
- **The registered envelope is sensitive to slow, receiver-specific variation.** In s4 it held AM–AM
  agreement to 0.38, against 0.52 with a 1 Hz high-pass.
- **Points a new protocol could weigh** (nothing is decided here):
  - a reference that carries the DRM programme itself;
  - a check of programme identity on development data before registering, with a wide lag search
    against same-AM nulls as in M3;
  - an envelope that removes slow variation;
  - a decode-consistency control such as M2 (two receivers' renders agree at L = 0). This checks the
    decode, not the content.
- **November 28 matched at 0.69–0.86** (amendment 2's figures). So the services do sometimes share a feed.
  In the windows tested here, sessions 2–4 show no shared feed, apart from the shared stretches above.

## What it does not show

- **Which programme 6100 kHz AM carries.** The DRM label says "second programme"; that the AM is the
  first is not measured.
- **That the s4 DRM never matches the AM elsewhere.** Delays of DRM after AM from 16–18 min to 6.6–6.9 h
  are untested. A delay that drifts by more than about 2 s across the windows would not form a cluster,
  and would weaken the common-shift statistic.
- **That the +713.55 s stretch is established.** It was found after looking at the data. With the
  registered envelope it is at the edge of chance; it stands out only with the post-hoc high-pass and
  in the per-window statistics.
- **Where the 0.34 s step comes from.** It is not in the AM recording's timing, and it coincides with the
  end of the AM's own repeat. A playout difference fits; a fault in the DRM render's timeline is not
  excluded.
- **A strong test of early s2 (22:02–22:20).** K1 and K2 have only 4–5 windows with at least 12 keyed
  groups, and 14–23 with at least 8.
- **Unbiased values.** The window sets, the 75 % rule, the chance levels, the high-pass variant and the
  permutation nulls were fixed after both implementations, and then the critics, had looked at the data.
  The K3 follow-up and the +713.55 s values are post hoc.
- **Measured power.** The power figures rest on an AM stand-in and on a model fitted to K3's item.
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
| M1 s4 10:25 AM–AM peak (per-window best median) | 0.381 (0.411) | 0.379 (0.407) | 0.381 (0.411) |
| M1 s2 220232Z–220040Z | 0.781 | 0.777 | 0.781 |
| M1 late s2 23:02 / s3 00:25 | 0.170 / 0.093, "weak at lag 0" | 0.203 / 0.089, "no agreement" | 0.170 / 0.092 with the registered envelope; with hp1, 0.369 / 0.333 per window at lag 0: a common programme |
| M1 lag-0 timing | +1 to +5 ms | 0.00 / −0.01 s (grid) | −1.8 to +2.8 ms |
| M2 s4 K4–K5 | 0.394 (32) / 0.346 (48) | 0.620 (24 joint) | 0.656 (15 joint12), 0.618 (23 joint8); A's sets reproduce 0.394 / 0.346; all at L = 0.00 |
| M2 masked per-window median, s4 | — (0.900 unmasked, both ≥ 11 groups) | 0.987 | 0.981 |
| M2 K1–K2 | 0.247 (3) / 0.250 (12) | 0.671 (2) | 0.563 (4 joint8) |
| M3 K3 own, registered secondary | 0.409 at −260.39 | 0.409 at −260.392 | 0.409 at −260.386 |
| M3 K3 null | 0.162–0.174 (null max) | 0.131–0.182 | same AM reversed 0.152; off-match 0.156; 12 null grids at most 0.181 |
| M3 K3 own, eligible / keyed12 | 0.460 / 0.285 | 0.306 (23 "good") | 0.460 / 0.284 |
| M3 K3, JL1EDU AM | 0.548 (eligible), 0.514 (secondary) | 0.546 (good, ≥ 5 windows) | 0.548, 0.514 (7 of 10 usable) |
| M3 K4 own, registered secondary | 0.085 at −587.83 | 0.083 at +164.63 | 0.084 at +164.62 (75 %); 0.085 at −587.82 (50 %) |
| M3 K5 own, registered secondary | 0.203 at +4180.76 | 0.149 at −488.43 | 0.150 at −488.43 (75 %); 0.203 at +4180.76 (50 %) |
| K3 step | −260.386 → −260.045 | −260.392 → −260.042 | −260.385 → −260.043 |
| K3 windows matched in −262…−258 s | 14 of 52 (above null p99) | 17 of 51 (p < 0.01) | 17 of 51 (p < 0.01) |
| AM self-repeat | −3671.48 probe, 0.49–0.53 | 19 of 29 at −3411.09 | 19 of 28 at −3411.09, from 22:16:59 to 22:23:42 |
| s4 +713.55 s | "fragment, 60–80 s" | cluster 3 = null 3, not flagged | probable second shared stretch, about 77 s (post hoc; edge of chance with the registered envelope, clear with hp1) |
| M4 per-window best, pooled | real p99 0.893 / null 0.876 | per segment | identical to A |
| M4 K3 clusters | 13 (15 with top-3) | 17 / 11 / 8 | 15 / 10 / 7 (permutation median 2) |
| M5 keyed fraction (report.json) | 0.129 / 0.173 / 0.252 / 0.339 / 0.174 | same | same |
| M5 AM vs codec agreement K3 / K4 / K5 | 15/25 (32/32 at −260) / 7/26 / 13/30 | 0.72 / 0.50 / 0.58 | 12/16 (14/15 at −260, equal to the base rate) / 23/46 / 10/18 |
| s4 untested DRM delay | beyond ~8 min | beyond 4–16 min | beyond −241 to −495 s (common shift) or −932 / −1,071 s (single windows), up to 6.6–6.9 h |

**Root causes of the disagreements.**
1. **M2 window choice.** A took windows from one render only, so many windows met concealment at the other
   receiver: in s4 the median at L = 0 is 0.00–0.02 where the other render has 3 or fewer complete
   groups. B required complete groups at both receivers. The final reports both. The joint sets are the
   consistency control.
2. **M3 usable-window rule.** A counted a shift if 50 % of windows were usable; B required 75 %. With gappy
   grids, the 50 % rule puts maxima at range edges, where half the windows contribute. This explains A's
   K4 −587.8 s, K5 +4,180.8 s and the s4 range "−8 min". The final uses 75 %. Neither rule changes a
   conclusion.
3. **B's null label.** B called its null "a max over the same number of lags". But most null grids have
   fewer usable lags than the real curve, and their chance widths differ. After critique, the final uses
   the same AM time-reversed and the off-match curve as the primary chance levels, and keeps each null
   grid's overall maximum as a sensitivity check. B's conclusions stand.
4. **+713.55 s.** A's probe null covered only ±2 s around a lag chosen after M3/M4, and A counted the
   second receiver's AM as confirmation. B's cluster null was a single reversed replicate. With a
   permutation null and the high-pass variant (both added after critique), the stretch is probable but
   post hoc.
5. **M5 class rule.** A's rule needed AM pause fraction ≥ 0.10 for "speech", which the compressed AM almost
   never reaches. So A's AM classes were music or ambiguous by construction (32/32 at −260 s counts few
   decided windows). The final uses one modulation-share threshold calibrated on the keyed audio, plus
   AUCs. None of the three is informative for K3, where the agreement equals the base rate.
6. **M1 lag refinement (A, minor).** A's refined lags left out the sub-frame residual of the rounded
   expected shift (up to 5 ms). Corrected, the receivers agree to −1.8 to +2.8 ms.
7. **Window counts.** B's "good" windows used complete groups (`native_runs`); A and the final use groups
   with an accepted key (`select()`). For K3 that is 23 against 21 windows.
8. **M4 cluster counts.** These differ through the window sets (≥ 8 keyed groups against ≥ 4 complete
   groups) and the top-k hits (3 across all files, 3 per grid, 5 per grid).

## Files

- **This directory:**
  - `refdiag.py`: the canonical script (M0–M5, the hp1 variant, the K3 follow-up, the AM self-repeat and
    the s4 power check). Run it with `nice -n 19 python3 examples/dec04/refdiag/refdiag.py`.
  - `results.json`: the numbers above, plus the library versions.
  - `REVIEW.md`: the critics' findings, what was changed, and what was rejected and why.
  - `select/`: the registered `select()` tiling of K1 and K2 (window metadata only), so that the script
    does not need to read `transport` or `keys.npz` for them.
  - `impl_a/` and `impl_b/`: the two independent implementations, unchanged, with their own notes and
    results. They predate the reconciliation and the critique.
- **`work/refdiag/final/`:**
  - `results.json`, a copy;
  - `m0_ref_check_*.json`, the M0 re-runs;
  - `env/`, the envelope cache (rebuilt when a source file changes);
  - `run.log`, with the runtime.
- **`work/refdiag/critic-*/`:** the critics' scratch code and numbers.
