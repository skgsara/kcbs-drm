# Review of the reconciled result: what was changed, what was rejected

Three critics reviewed the reconciled `refdiag.py`, `results.json` and `README.md`, each through one
lens: alternative explanations, statistics, and reproducibility and data hygiene. Each finding was checked
again against the data or the code before it was applied. One bullet per finding:
- **Accepted:** the change was made.
- **Partly accepted:** what was applied, and what was not and why.
- **Rejected:** why.

Numbers refer to the regenerated `results.json`.

## Alternative explanations

- **A1 (must-fix), the s4 stretch at +713.55 s "is real, not at the edge of chance". Partly accepted.**
  - **Applied:**
    - The README now reports a probable second shared stretch: DRM 10:30:21–10:31:38, AM 713.55 s later.
    - The probe (6 of 48 windows with p < 0.01) and the per-window values are reported.
    - The hp1 variant was added (block 0.43 / 0.36 against a null maximum of 0.17).
    - The cluster has a permutation p.
    - Answers 3, 5, 6 and 8, M4 and "What it means" were updated.
    - Also adopted from the finding:
      - the opposite-sign argument against a single fixed-delay relay;
      - removing "not checked in s4";
      - the −215.84 s cluster disappears with hp1.
  - **Rejected, "real":** the README says "probable, found post hoc", because:
    - with the registered envelope, 1 of the 12 null grids reaches the best 4-window block;
    - the cluster's permutation p of 0.019 is one of 8 render-by-AM tests;
    - the high-pass was chosen after seeing the data;
    - over the whole segment, the AM class does not follow the DRM codec class at this lag (AUC 0.61–0.63,
      circular-shift p 0.13–0.20).
  - **Not adopted, the critic's per-window p of about 2e-5:** it comes from a ±0.05 s probe at a lag
    chosen after looking.
- **A2 (should-fix), slow, receiver-specific variation dominates the s4 envelope. Accepted, except for one
  claim.**
  - **Applied:**
    - M1 now reports, per pair, the share of envelope power below 1 Hz and the agreement below and above
      1 Hz (Spearman −0.81 between slow share and lag-0 agreement).
    - The s4 drop is attributed to this.
    - The chance levels are described as depending on the envelope.
    - The power is measured (see S4).
  - **Not adopted, "likely cause: independent fading; the coherent detector normalises phase, not
    amplitude":** the detector was not inspected here. The README calls the cause untested and fading one
    possibility.
- **A3 (should-fix), M1's five weak pairs are an envelope artefact. Accepted.**
  - M1 has an hp1 column: every pair shares a programme at lag 0. In 23 of the 24 pairs every window is
    above the null p95 (97 % in the 24th).
  - The README adds that a common programme does not identify the station.
- **A4 (should-fix), "the DRM renders are real audio" rests on checks that cannot show it. Accepted.**
  - Answer 3, M2 and M5 now say that the renders are consistent and follow the modes sent in the clear.
  - Content is confirmed only where they match the AM.
- **A5 (should-fix), the extent of the AM's self-repeat, and the 0.34 s step. Partly accepted.**
  - **Applied:**
    - 19 of 28 windows (22:16:59–22:23:42) repeat at −3,411.09 s. The windows from 22:24:01 on do not.
    - The earlier airing is now about 21:20:08–21:27:11.
    - The step (between DRM 22:28:02 and 22:28:22, AM about 22:24:02) coincides with the end of the repeat.
  - **Rejected, "refuted that the 21:20 copy came from the other carrier":** the paired difference
    favours KCBS's line, but JL1EDU still matched 0.07–0.70 with its line below another carrier. The
    README says "fits, does not prove".
  - **Rejected, "a clip boundary rather than a glitch":** the README says a playout difference fits, and
    a fault in the DRM render's timeline is not excluded.
- **A6 (nit), clock error not addressed. Accepted.**
  - `refdiag.py` now computes the counter-clock bound from each render's 6140 kHz receipt: K1 10.8, K2
    75.6, K3 6.0, K4 88.6, K5 27.4 s.
  - Answer 8 states that neither lag can be a clock error.
- **A7 (nit), robustness checks. Accepted.**
  - With hp1, the ±30 s search stays at chance (p 0.15 / 0.33 / 0.47).
  - Stable-lag runs occur only at the K3 lags and +713.55 s, apart from one raw run of 2 at −215.79 s,
    which the null grids also give.
  - K2's hp1 cluster at −8.85 s is reported with p 0.14.
  - K1's windows from 22:20:28 and 22:20:47 are reported.
  - The 22:21:19 / 22:20:47 wording is now consistent.
- **A8 (nit), M0 without reading `keys.npz` and `transport`. Partly accepted.**
  - **Applied:** M0 also runs `coarse_offset` on `ref_check.json`'s windows. This is within 4e-17.
  - **Not adopted, dropping `ref_check.check()`:** the task asks for the registered script to be re-run.
    Its indirect reads are disclosed in the README.

## Statistics

- **S1 (must-fix), M5's s2 claim has no statistical content. Accepted.**
  - It is removed as evidence.
  - M5 now reports, per column:
    - the constant-call agreement (0.93 against 14 of 15);
    - the number of codec runs;
    - the circular-shift p of the AUC (0.27).
  - The README says the descriptors cannot test K3.
- **S2 (should-fix), the pooled null mixes AM of different chance width. Partly accepted.**
  - **Applied:**
    - The primary chance levels are now the same AM time-reversed (same length and gaps) and the off-match
      real curve.
    - For the ±30 s search: block maxima over 6,000 shifts, giving medians 0.088 / 0.048 / 0.095 and
      p 0.38 / 0.20 / 0.46.
    - The 12 null grids are kept as a sensitivity check, with the caveat that exceeding all 12 is weak on
      its own.
    - The resampled level is gone.
  - **Not adopted, the locally standardised scan (c5):** the two primary levels already use the same AM.
    In the critic's own scan the conclusions do not change, and its one exception (K5 "other" at
    +2,325.49 s) is at chance under the primary levels (0.147 against 0.157 same-AM reversed).
- **S3 (should-fix), the resampled p95 and p saturate. Accepted.**
  - The resampled level was removed.
  - K3 is now stated as 0.409 against:
    - the same-AM reversed maximum, 0.152;
    - the off-match maximum, 0.156;
    - the null-grid maximum, 0.181, over 8.3 M null shifts.
  - The K3 "other" 0.185 at −8,678.59 s is discussed as a chance peak that beats all 12 null grids.
  - The permutation p is stated with its floor (0.0005).
- **S4 (should-fix), the s4 power is available. Accepted.**
  - **Stand-in:** JL1EDU AM at K4's tile times against the Edogawa grid gives 0.378 against 0.145
    elsewhere.
  - **Model:** render fidelity 0.63, so about 0.39 expected per window (0.28 pessimistic).
  - The README states the assumptions and lists "measured power" under what it does not show.
- **S5 (should-fix), small effective sample in M5's s4 and calibration statements. Accepted.**
  - M5 reports:
    - codec runs (2 in s4);
    - circular-shift p (0.22–0.83 at lag 0);
    - the calibration's composition (20 of 23 non-speech windows from s4);
    - the s2-only AUCs (0.905 / 0.937).
  - It adds the untested concealment caveat for the pause fraction.
- **S6 (nit), the +713.55 s evidence. Partly accepted.**
  - **Applied:**
    - the permutation null (p 0.019) and the multiplicity (1 of 8 tests);
    - the null grids' unequal length;
    - that the replications share the programme or the bits.
  - **Not adopted, "edge of chance is fair" as the overall verdict:** it holds for the registered envelope
    only. With hp1 the per-window cluster (p 0.0005, three of its four windows at +713.55 s), the blocks and
    7 of 16 global maxima point to the same lag. So the README says "probable, post hoc".
- **S7 (nit), 0.58 and 0.55 are not like for like. Accepted.**
  - Both are labelled post hoc in Answer 4.
  - The JL1EDU value is marked as 7 of 10 usable windows, below the 75 % rule.
- **S8 (nit), M1 yardsticks. Accepted.**
  - The "11 times its null" ratio is gone.
  - The per-window value at the common lag is added (median and quartiles).
  - The lag agreement now reads "within about 5 ms".
  - The 21:40 pair is called marginal.
- **S9 (nit), the M4 cluster null is a single reversed replicate. Accepted.**
  - M4 now gives a permutation null for the largest cluster: K3 p 0.0005, K4 0.62.
  - The README says 3-window clusters are common there.

## Reproducibility and data hygiene

- **H1 (must-fix), HEAD holds an inconsistent script/results pair. Accepted as wording; the pair itself
  was already fixed.**
  - Commit d2874bd, after the critique's snapshot, carried the matching `results.json`.
  - The revised `refdiag.py`, `results.json` and `README.md` must be committed together.
  - The Scope section now says that these three are this workflow's own outputs, committed by earlier WIP
    commits.
- **H2 (should-fix), Answer 4 mixes window starts and ends. Accepted.**
  - The README now gives: DRM 22:21:19–22:30:36 (starts 22:21:19–22:30:17, about 9.3 min).
  - K1's window from 22:20:47 is listed separately (0.46, p 0.04).
- **H3 (should-fix), off by one tile in the follow-up. Accepted.** The last matching window (from 22:30:17)
  is mixed; from 22:30:36 the DRM is non-speech where labelled.
- **H4 (should-fix), `native_runs` are complete groups. Accepted.**
  - The README now says "complete groups" and gives both counts.
  - It also says "incomplete or absent groups masked".
- **H5 (should-fix), Answer 2's coverage. Accepted.**
  - The cross-receiver check is stated to cover s2 22:02–22:22:33 and s4 10:25–10:45.
  - For the rest of K3's AM, only the carrier screen and K3's own match apply.
- **H6 (should-fix), statistics for +713.55 s and −215.84 s. Accepted.**
  - Each statistic has its own null.
  - The probe count is given with the post-hoc caveat.
  - The −215.84 s 3-cluster is attributed to M4. M3's best-lag cluster there is 2 at −215.79 s, p 0.59.
  - K3's extra 3-clusters in M4 (s1 JL1EDU, s4 Edogawa) are mentioned.
- **H7 (should-fix), not like for like with K3. Accepted.** The comparison is now set by set:
  - registered secondary: 0.409 against 0.084 / 0.150;
  - keyed12: 0.284 against 0.076 / 0.132.
- **H8 (should-fix), M1's "because the envelope has a small range" is unmeasured. Accepted.** It is
  replaced by the measured slow-share analysis (A2), with the cause called untested.
- **H9 (nit), the 21:40 pair. Accepted.** "18 of 24, plus one marginal".
- **H10 (nit), 04:00 and 6.4 h. Accepted.** "03:51" and "6.6–6.9 h".
- **H11 (nit), 21:19–21:29. Accepted, superseded by A5:** now about 21:20:08–21:27:11.
- **H12 (nit), K3 "other" ±30 s. Accepted.** Only the first 3 tiles have JL1EDU AM at L = 0, below the
  75 % rule.
- **H13 (nit), testable range. Accepted.** −241 to −495 s for the common shift; −932 s (K4) and −1,071 s
  (K5) for single windows.
- **H14 (nit), rounding and wording. Accepted.**
  - "17–27 dB";
  - the M4 null maximum is 0.931 in both places;
  - the codec switch is 10:30:21 throughout;
  - "0.70–0.90";
  - null median and maximum are named as such.
- **H15 (nit), "results.json holds them" is incomplete. Accepted, with one figure corrected.**
  - `results.json` now holds:
    - the M0 values at full precision, and the select-free check;
    - the FFT-against-direct check (500 comparisons, at most 3.7e-14);
    - per AM file, the receipt's `max_abs_timestamp_jump_ns` and the net drift between the first and last
      timestamped packets. The `.timing.csv` read is no longer needed.
  - **Not adopted, the critic's drift of about −0.8 ms:** for K3's AM the receipt gives 0.164 ms over
    1,199.9 s. The README uses that.
- **H16 (nit), reproducibility hazards. Accepted.**
  - `runtime_s` is moved to `work/refdiag/final/run.log`.
  - The K1/K2 `select()` tiling is shipped in `select/`, and the README states the fallback read.
  - Library versions are recorded.
  - `sys.dont_write_bytecode` is set before the dec03 imports.
  - Each cached envelope carries a sidecar (source, size, mtime) and is rebuilt when its source changes.
