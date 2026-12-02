# Train and freeze a broader speech/music router

Use only visible codec-word fields as classifier inputs. Fit on the earlier 112 FMA training artists and 16 Seoul speaker-diversity donor identities. Accept no music test artist, synthetic montage source identity, public archive performance, recovered broadcast or AM audio in the fit. The sixteen Seoul training speakers are the familiar and new cohorts named in the earlier donor preparation's manifest. Freeze sealed native-word projections and whole-source identities. The current normal protected pitch-synchronous speech and corrected 10 ms music are the two signed specialist outputs. They remain independent of the route.

Use the unchanged 282 received-field features of the previous selector, including its symmetric radii of 10 and 40 words. Train a deterministic scikit-learn histogram gradient-boosting binary classifier, with log loss, 80 iterations at rate 0.08, at most 15 leaves, minimum 25 rows per leaf, L2 penalty 4 and seed 2026120327. Select every tenth word, starting at word zero, in every training source. Give speech and music equal total weight, and equal weight to each recording within its class. Run four separate source-disjoint evaluation folds by sorting music artists within genre and speech speakers by identity and assigning successive sources modulo four. Refit on all sources for the final model. Fix numerical model before scoring any new programme or broadcast.

Use the two previous authored montages only as development for switch handling. On each contiguous run take the predicted music probabilities. Apply a trailing exponential smooth with 6-word half-life, reset at each RF gap. Initialize at the first smoothed probability and use symmetric class-entry thresholds 0.60, 0.70 or 0.80. Confirm a change only after 8, 16 or 24 consecutive words beyond the opposite threshold. After a change require at least 25 or 75 words before another change. Coalesce decision jitter through a centered five-word linear amplitude transition between the signed specialists. Measure the finite future context. Compare all 18 settings on the earlier two known montages. Minimize, in order: the number of true changes missing ±1 second, total unmatched transitions, negative lower of the two pooled class-interior accuracies, then total absolute matched boundary error; tie-break by listed ascending threshold, confirmation and lockout. No new montage or radio labels participate. Freeze states, weights and signed PCM before opening the fresh scoring references.

For the new continuous programme alternate four FMA recordings from the separate recording-spectrum registration and four unused Seoul speakers. Fixed order, source start in seconds and duration in seconds are shown below. Use recording 1 for each Seoul speaker and the existing unmodified MP3 for each FMA track. Downmix, resample to 32 kHz, normalize each cut to RMS 0.10 with a −1 dBFS peak ceiling and apply fixed 5 ms fades at boundaries. Encode the resulting 96-second programme exactly once at 13.2 kb/s EVS SWB. Create two independent IQ transmissions from its 22 direct octets using the established DRM modulator and filler seeds [2026120327,1] and [2026120327,2]. Recover both through the ordinary listening receiver from the IQ files alone. The transmitter and offline scorer may inspect source labels. The receiver, router and hyperparameter selector receive no new test labels or stock target.

| Source | Start | Duration |
| --- | ---: | ---: |
| FMA 126588, Instrumental | 3 s | 12 s |
| Seoul s02 | 120 s | 10 s |
| FMA 011204, Hip-Hop | 4 s | 14 s |
| Seoul s07 | 150 s | 12 s |
| FMA 054465, International | 6 s | 10 s |
| Seoul s04 | 180 s | 14 s |
| FMA 086634, Pop | 5 s | 12 s |
| Seoul s09 | 210 s | 12 s |

Evaluate the original programme-selection A1 holds and real November 27/28 quality checks with signed specialist controls and a record of the actual model used. Also report stable class coverage on the November 19 solo at its identified primary time and the November 28 externally established speech intervals when available. Use the independent comparison rules in evaluate-protocol.md.
