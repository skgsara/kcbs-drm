# Registered re-measurement and out-of-time live test (November 28)

This page reports a registered re-measurement of the four frozen methods. All
runs were made after the freezes at `f79d70f`.

- **Registration.** [`registration/registration.json`](registration/registration.json),
  SHA-256 `a17a823a…cb13`, written at 17:24:46Z before any stage ran. It fixes
  the hashes, the common subset, the threshold rule, the live-set rule and kill
  criteria K1–K6.
- **Review.** An adversarial reviewer recomputed the headline numbers from the
  saved prediction, PCM and metrics files with its own scorer. Its verdict:
  *results stand, with corrections*. The corrections are folded in below.
- **Not opened.** No sealed `test` / `syn-test` / `transfer` file was opened.

## Thresholds

Each method has a fixed cutoff per unit (bytes, bits) and per precision target
(0.995 primary, 0.98 secondary).

- The cutoff is the stricter of the two per-capture at-precision cutoffs. These
  are computed on `dev.T1` groups outside the common subset.
- Floors are 0.6 for bytes and 0.9 for bits.
- A missing prediction is an abstention. It is never called and counts as
  uniform in log loss.
- The reviewer refitted all 24 cutoffs independently. They agree to 6
  decimals.

## DEV common subset (200 groups, 1,000 T1 items, untouched by any method's tuning)

| method | top-1 [95% CI] | log2 loss | Δlog2 vs ModePrior | bytes @T995 called/correct | bits/group @T995 |
|---|---|---|---|---|---|
| params | 0.647 [0.600, 0.693] | 2.385 | −6.20 | 259/258 | 20.4 |
| rule-prior | 0.309 | 5.018 | −3.56 | 99/99 | 9.59 |
| learned-disc (full; trained on all DEV, so in-sample) | 0.198 | 5.656 | −2.92 | 13/13 | 7.14 |
| acoustic (50-group sub-subset, registered before its run) | 0.156 | 6.762 | −2.03 | 19/19 | 0.08 |
| ModePrior | 0.036 | 8.580 | — | 0/0 | 2.1 |

Every within-capture derangement control falls to top-1 ≤ 0.008, with 0
called bytes correct.

**Params wrong-group control (K1).** Top-1 is 1/200 on 40 groups and 9/1,000 on
the common subset, so K1 did not fire. The 0.45 / 9.94 rerun quoted by the
original panel came from a prediction file written before the freeze. The
frozen 20-group model scores 0.67 / 2.28.

## Live set: out-of-time, sealed before any method run

**What it contains.**

- 455 groups labelled by the fill crib at ≥15/16, giving 2,275 T1 items.
- The groups come from 8 recording sessions in 74 registered archives: CRC-valid
  data units only, no repair.
- Sealed at 19:10:54Z. The run plan was written at 19:49:21Z.
- No counter is in DEV or near a contributed key range. The nearest sealed-split
  window is 90,647 counters away.

**Checks on the labels.**

- The role-0 decoder check passed: 0 of 6,825 frames were flagged, against 34.8%
  under the wrong-key control.
- The reviewer rebuilt the set from scratch and got the same 455 groups and
  keys.
- Neighbour keys never pass the gate: 0 of 2,376 trials, maximum score 11/16.
- The decrypted text recurs at another counter for key bytes 8–15, which
  include all five targets, in 374 of 455 groups. A wrong key matched 0 of 908
  times.

### Results

| method | top-1 [95% CI] | log2 loss | Δlog2 vs ModePrior [95% CI] | bytes @T995 called/correct (precision; CP95 lower) | bits @T995 called (precision) | bits/group @T995 |
|---|---|---|---|---|---|---|
| **params** | **0.551 [0.518, 0.582]** | 2.962 | −5.95 [−6.29, −5.59] | **461/459 (0.996; 0.984)** | 8,016 (0.9978) | **17.6** |
| learned-disc (out-of-sample here) | 0.163 [0.149, 0.176] | 5.673 | −3.24 | 16/16 (1.000; 0.794) | 2,696 (0.9970) | 5.93 |
| rule-prior | 0.150 [0.137, 0.164] | 6.010 | −2.90 | **10/8 (0.800; 0.444): K6 retraction** | 2,793 (0.9925) | 6.14 |
| acoustic | 0.105 [0.086, 0.123] | 7.401 | −1.51 | 71/57 (0.803): cutoff miscalibrated | 114 (1.000) | 0.25 |
| ModePrior | 0.026 | 8.909 | — | 0/0 | 719 (0.9972) | 1.58 |

**Controls.** Wrong-group controls score top-1 0.004 (rule-prior), 0.006
(params) and 0.004 (learned-disc). The acoustic wrong-key control scores 0.015
on 6 of 13 chunks; the other chunks were cut by a deadline set before the runs.
All derangements score 0.003.

**What the results mean.**

1. **Params holds out of time.** K6 did not fire for it (bar 0.40).
   - Its bytes called at the 99.5% cutoff are 459/461 correct.
   - Its drop from 0.647 is a change in item mix. Within each mode-byte class,
     live accuracy matches DEV: groups mostly in 0x5x modes score 0.197 live vs
     0.219 DEV, and the rest 0.713 vs 0.725.
   - Live has twice DEV's share of 0x5x groups: 31% vs 15.5%. This split was a
     diagnostic, not registered. The draft TEST amendment pre-declares it as a
     stratum.
2. **Rule-prior's byte claim is retracted** under K6 (precision below 0.97).
   - It made 10 calls with 2 errors. Both errors are role-1 j=2 in s06, off by
     1–2 low bits.
   - The evidence is thin: only one of the two errors lies in a group whose
     label the text-repeat check confirms. On confirmed groups it scores 7/8,
     which alone does not reject 0.97 (p = 0.22).
   - It does reject the DEV 0.995 claim (p = 0.001).
   - Its bits at T995 reached 0.9925, also short of 0.995.
3. **Acoustic's byte cutoff fails.** The cutoff of 0.696 was fitted on only 26
   DEV groups. On live it gave 57/71 correct, so its byte calls should not be
   used. Its bit calls are 114/114.
4. **Params confidence does not detect foreign ciphertext.** On the wrong-group
   control it still calls 98 bytes (1 correct). Calls mean something only for
   complete, CRC-valid groups.
5. **Missed secondary targets** that stage S did not state:
   - params bytes at T98: 742/760 = 0.976
   - acoustic bits at T98: 0.955

**Caveats.**

- The pooled numbers are mostly one recording: s06 supplies 336 of 455 groups.
  Params ranges from 0.154 in s03 to 0.867 in s05.
- Pooled CIs resample groups and ignore clustering by session.
- The K5 decoder check is coarse. A single wrong key bit is flagged in at most
  9 of 455 groups, so a pass shows only that the keys are not grossly wrong.
- The ≥15/16 gate is conservative and favours fills in phase 0 or 2. All 196
  groups scoring 14/16 also decode cleanly; they are excluded, not mislabelled.

## What the hidden bytes are worth (stage D, oracle decodes on syn-dev.TH)

- **Reachable bytes.** Only j0, j2 and j10 are reachable from the panel's
  predictions, and j1, j3 and j4 partly. j5, j6 and j8 are at chance for every
  method. The TL predictions are bit-identical to T0.
- **Value of a correct role.** An exact role-1 mask raises STOI by +0.205
  [0.189, 0.221] over erasing the role. Supplying only its j0–4 while j5–10 stay
  wrong is no better than erasure (+0.033, CI spans 0).
- **Cost of one error.** A single wrong byte in an otherwise exact role costs
  0.06–0.30.
- **Implication.** Further work should target whole-role masks, for example by
  reference-aided or joint search seeded by j0, j2 and j10, not per-byte
  accuracy.

## Decoder equivalence (stage E)

Under erasure, the candidate decoder matches the stock EVS decoder frame for
frame:

- 80,280 of 80,280 frames identical, max |diff| 0.
- 10,760 erased-frame comparisons identical. The stage report said 5,694;
  corrected.
- MLC4 re-demodulation added no groups.

## Files

The working outputs are untracked and live under `work/catchup/next/`. They
include the following subfolders:

- `B/` (thresholds, common-subset predictions)
- `C/` (live seal)
- `S/` (run plan, predictions, scored reports)
- `R/` (review, re-derivations, draft TEST amendment, IQ request sheet)
