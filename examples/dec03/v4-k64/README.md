# v4-k64: a longer candidate list for the hidden-role key search (development only)

**Verdict: STOP.** Widening the chain re-score list from K=32 to K=64 does not meet the go criteria
fixed before the measurement. K=256 looks better on synthetic data, but it is not measured well enough
to freeze. Nothing here changes the frozen v3 listener or any registered test.

**Scope.** Development data only:
- the synthetic sets vb05 and am02 (500 groups each, roles 2 and 3 hidden);
- the DEV proxy (dev1246 and dev0448, role 1 pseudo-hidden, 490 roles).

No sealed TEST data, session-E, November 27/28 or `work/cap-dec03` recording was read. Every job ran
under `nice -n 19`, and no frozen file was modified.

## What was measured

- **The change.** The v3 joint search keeps the top 32 keys of each role's LSF table and re-scores
  them by chain decode and re-ranker. `lsf_joint_k.py` is a copy of `lsf-pair/lsf_joint.py` with
  `--chain-k K`. `rerank_k.py` is a copy of `lsf-pair/rerank.py` that builds features for any K.
- **Exact K=32 inside every run.** `--emulate-k 32` writes the result a frozen K=32 run would give.
  - At K=32 the copies reproduce the frozen code bit for bit.
  - A K=64 run's emulated K=32 output is byte-identical to a K=32 run, npz and candidate pickle.
  - Where role 2's pick differs between K=32 and K=64, role 3 is re-solved on the K=32 track. That
    happened in 8 vb05 groups and 1 am02 group.
  - The vb05 K=32 output reproduces the frozen held-out log `live-v3/heldout-vb05.log` and its eSTOI
    floats exactly.
- **Re-ranker variants on DEV** (two-fold, cross-capture):
  - A: the v3 recipe at K=32 (it equals `rerank-cv-v3.json` role for role);
  - B: v3 weights applied to K=64 lists;
  - C: refit on K=64 lists. The decision rule picked C. Its weights are close to v3's.
  - The band rule gives the threshold 0.7 for all three.
- **Nulls.** Two kinds, each on both K tracks:
  - truth-deleted (`td`): the truth's key class is removed from the key space, roles 2 and 3;
  - random-mask (`rm`, vb05 only).

## Results, K=32 → K=64

| | K=32 | K=64 | fixed / lost |
|---|---|---|---|
| vb05 role 3: truth in list | 0.930 | 0.943 | |
| vb05 role 3: top-1 (v3) | 0.918 | 0.928 | 5 / 0 |
| vb05 role 2: top-1 (v3) | 0.951 | 0.949 | 2 / 3 |
| am02 role 3: top-1 (v3) | 0.980 | 0.982 | 1 / 0 |
| am02 role 2: top-1 (v3) | 0.962 | 0.962 | 0 / 0 |

Go criteria, as fixed before the measurement:
- **(a) Synthetic pooled role-3 top-1:** +0.0061 [+0.0020, +0.0111], 6 fixed / 0 lost, McNemar
  p 0.031. **Passes,** but 5 of the 6 fixes are on vb05, the set on which the "93% truth in top-32"
  diagnosis that motivated K=64 was made.
- **(b) DEV top-1, C − A:** +0.0102 [−0.0041, +0.0245], 9 / 4, p 0.27. **Fails.**
- **(c) Role-3 correct among accepted does not fall:** pooled +0.008, vb05 +0.016, am02 0.000,
  DEV +0.025. **Passes.**
- **(d) Truth-deleted acceptance does not rise:** C at K=64 minus v3 at K=32 is −0.004 to −0.037,
  every interval including 0. **Passes.**

The audible gain is small. eSTOI (solver_p_g):
- vb05: +0.0022 [+0.0005, +0.0042];
- am02: +0.0002 [−0.0011, +0.0015].

The planning memo put the possible gain at about +0.01. The cost is about 23% more per group.

## Finding: v3's confidence does not detect an absent truth

The v3 re-ranker's confidence is conditional on the truth being in the list. With the truth's key
class deleted, every pick is wrong, yet most still pass the 0.7 threshold:

| null | v3 at K=32 | v3 at K=64 | C at K=64 | v1 rule (K=32) |
|---|---|---|---|---|
| vb05 td3 | 0.830 | 0.799 | 0.813 | 0.078 |
| vb05 td2 | 0.774 | 0.749 | 0.766 | 0.099 |
| am02 td3 | 0.792 | 0.772 | 0.788 | 0.116 |
| am02 td2 | 0.768 | 0.754 | 0.758 | 0.102 |
| vb05 rm3 | 0.747 | 0.710 | 0.710 | 0.029 |
| vb05 rm2 | 0.747 | 0.701 | 0.726 | 0.017 |

On DEV the truth-deleted acceptance is 0.584 (A), 0.547 (B) and 0.563 (C).
- **What it means.** At 0.7, "accepted" says little about whether the truth was found when it might
  be missing from the list. On these sets the truth is missing for 1–7% of roles. The older v1 rule
  rejects 88–98% of the null picks.
- **What it does not change.** This is a property of the frozen v3 listener, found on development
  data after its freeze. The registered tests are scored as registered. Any later version should
  report this null and use a gate that is tested against it.

Calibration (from the critique):
- The top band is overconfident. On DEV, the ≥ 0.9 band holds about 78% of roles at 0.95–0.97
  correct, with mean confidence 0.995.
- The middle is poorly resolved: the 0.8–0.9 band is 0.50 correct at mean confidence 0.85.

## K=256 (first 250 groups of each set)

K=256 was run with the exact K=64 result emulated inside it.

**Over K=64:**
- pooled role-3 top-1 +0.0102 [+0.0020, +0.0204], 5 / 0, McNemar p 0.0625 (vb05 4, am02 1). The
  fixed roles had truth at table ranks 77–157.
- 7 / 0 over K=32;
- role-3 truth in list 0.967 → 0.980;
- correct among accepted 0.969 → 0.983;
- truth-deleted role-3 acceptance falls about 6 points, pooled 0.788 → 0.731 (v3).

**Why it is not freezable:**
- criterion (b) is unmeasured, since there was no DEV run at K=256;
- the threshold was not re-derived at K=256;
- no eSTOI was computed;
- the K=64 refit, applied at K=256, loses two role-2 picks whose truth is at table rank 0. That is a
  sign it does not transfer to a list four times longer;
- the cost about doubles, from 9.6 to 19.5 s per group.

It is a candidate for a new pre-registered development round, not evidence for a v4.

## Independent critique

`critique.py` recomputed every reported figure from the saved arrays and fitted models. Nothing failed
to reproduce; see `critique.json`.

**Before any v4 freeze**, it lists:
1. **The DEV proxy at the chosen K:** cross-capture refit, band-rule threshold, policy rule and
   truth-deleted null. Criterion (b) cannot be waived.
2. **How LSF-identical keys are scored.** On DEV, 30 of A's 84 wrong picks decode to the truth's
   LSF vectors. Counting them as right moves the band-rule threshold from 0.7 to 0.0 and flips the
   policy rule.
3. **Calibrating the DEV proxy against role 3,** for example by running role 1 (`synr1`) and role 3
   on the same synthetic audio.
4. **A powered rule, stated before looking.** Only about 1% of role-3 roles change between K=32 and
   K=64, so one fresh set yields a handful of discordant pairs. Pool sets, or frame the change as
   non-inferiority with the eSTOI prize stated in advance.
5. **Fresh held-out data.** Every set used here is spent or development. A v4 needs a new synthetic
   set chosen by a rule fixed before download, and a prospective capture made after the v4 freeze.

## Files

- **Setup and regression:** `setup.json`.
- **Measurement driver and job log:** `measure_run.py` and `measure.json`.
- **Analysis:** `analyse.py`, `analyse_listen.sh`, `analyse_timing.sh`, and `results.json` with the
  go/stop table.
- **Null regression:** `null_regress.py` and `null_summary.py`.
- **K=256 stage:** `wider_run.py`, `wider_analyse.py`, `wider_timing.sh`, and `wider.json`.
- **Critique:** `critique.py` and `critique.json`.
- **Tools:** `lsf_joint_k.py`, `lsf_joint_w.py`, `rerank_k.py`, `rerank_regress.py`, `compare_runs.py`
  and `run_k64.sh`.
- **Outputs** are in `work/v4-k64/`, which is not committed.
