# M1 Registered Report (draft for owner sign-off, 2026-12-11)

**Status: WIP (unreviewed) DRAFT.** Not signed off. This report changes no registered result, no frozen text and no
policy; the decisions it needs are listed in section 10 and are the owner's.

**What this is.** The report of the M1 registered capture against the frozen protocol
([`M1-protocol-2026-12-05.md`](M1-protocol-2026-12-05.md)), the signed-off capture plan
([`M1-capture-plan-2026-12-05.md`](M1-capture-plan-2026-12-05.md)), amendments A-1 to A-8
([`M1-amendments-2026-12-06.md`](M1-amendments-2026-12-06.md)) and the owner decisions of 2026-12-06
([`M1-owner-decisions-2026-12-06.md`](M1-owner-decisions-2026-12-06.md)), with the three analysis specs frozen at
commit `dba4e55` (F2).

**Sources.** Every number is read from the committed files under `examples/dec05/m1-capture/results/` on `main` at
`b6b1e32`. No raw I/Q was restored and no block was re-run for this report. A figure that this report computed from
committed numbers (a sum, a difference, a count over a table) is marked **[derived]**; everything else is quoted from
an artifact named beside it. File hashes are in section 11. Counts are per frequency and never pooled across
frequencies (protocol section 6).

## 1. Bottom line

| M1 condition (protocol, as amended) | standing on the registered capture | where |
|---|---|---|
| 1. Complete policy table, 0 unnamed slots | **MET.** 0 unnamed, 0 inconsistent, 0 slot gaps in 3,741,240 decided slots over the 6 frequency-blocks | `step7/condition1_counter.json` |
| 2. Never worse than conceal-only and estimator-alone (listening check) | **NOT FULLY MEASURED.** Estimator-alone half: **PASS** in 6 of 6 listened programmes (20 of 20 excerpts: shipped preferred 20, alternative 0, tie 0). Conceal-only half: **`CONDITION2_LISTEN = NOT_MEASURED (conceal-only half under-sampled: 0 informative of 20)`**, `C_TESTED = 0` programmes. Session `status = VALID`. Single listener, aware of the policy, the arms and the hypotheses; not a blind test. One recorded deviation (63 s between sittings instead of at least 1 h) | `listen/listen-result.json`, `listen/answers-m1.csv` |
| 3. Gaps defined and measured: three numbers per class | **MET (reported).** received / keyed given received / committed given keyed, per frequency, per block, per label class and per word class; music rows carry the frozen label caveat (section 5.3) | `analysis/aggregate/aggregate.json` |
| 4. Wrong commits bounded; committer off | **MET.** The committer shipped **off**: `N3_committer = 0/8,325` (3205 kHz) and `0/11,917` (6140 kHz) keyed groups | `aggregate.json` |
| 5. Truth, controls, programme rule (>= 3 music programmes, >= 2 nights, TCX-heavy and HQ-heavy, HQ share) | **MET** on both frequencies: `meets_condition_5 = True` (3205 kHz: 8 programmes, 2 nights, 4 TCX-heavy, 1 HQ-heavy, HQ share 43.92 %; 6140 kHz: 9 programmes, 2 nights, 3 TCX-heavy, 1 HQ-heavy, HQ share 45.40 %); role-0-as-hidden truth `measured = True` on all 6 frequency-blocks | `aggregate.json`, `step7/role0_*.json` |
| 6. Honest label; section 7 audits (gate drift, role-1 bytes 12-15, codec gate) | **MET as a report**, with the ROLE1 read-out **RR1 (F_ge_1) on both frequencies**: the audit does not support default-on role-1 fill; the protocol section 1 policy row is unchanged until the owner amends it. The honest label is written in section 8.1 | `role1/role1_report_{3205,6140}.txt`, per-block `report.json` |

**Reading.** Conditions 1, 3, 4 and 5 hold as written. Condition 6 holds as a report: the label is stated and every
section 7 audit ran, and one of them (ROLE1) fired its "does not support default-on" sentence. Condition 2 holds on
its estimator-alone half only; its conceal-only half is NOT_MEASURED, and section 4.3 explains why that is structural
for music under the shipped policy, not a shortfall of supply that more nights would fix. **This report therefore does
not declare M1 met.** Whether M1 is recorded as met, met with a stated exception, or not met is the owner's decision
(section 10, D1), together with the disposition of RR1 (D2) and of the sitting-gap deviation (D3).

## 2. The registered capture

Three registered blocks, recorded on two UberSDR sites (JL1EDU, Yokohama; Edogawa, Tokyo) at 6140 and 3205 kHz at
once, with the frozen grid loop (`examples/dec03/capture/amend3/record_loop_grid.sh`, 1,200 s cells), placed in advance
by the frozen rule, analysed only after the freeze commit F2 (`dba4e55`). Under owner decision A2 a night is the UTC
date of the block start, so blocks 1 and 2 form night 2026-12-06 and replacement block 3 forms night 2026-12-08.

| block | window (UTC) | night | cells | data branch | manifest commit | record |
|---|---|---|---|---|---|---|
| `20261206T085500Z` (block 1) | 2026-12-06 08:55-14:55 | 2026-12-06 | 308 | `data-dec06-m1-block1` | `22e8cf4` | `session/block-20261206T085500Z-record.md` |
| `20261206T204500Z` (block 2) | 2026-12-06 20:45-23:55 | 2026-12-06 | 56 | `data-dec06-m1-block2` | `6d938cf` | `session/block-20261206T204500Z-record.md` |
| `20261208T204500Z` (replacement block 3) | 2026-12-08 20:45-23:55 | 2026-12-08 | 124 in the manifest (122 staged on the branch, 2 open) | `data-dec08-m1-block3` | `13137c8` | `session/block-20261208T204500Z-record.md` |

All three blocks are in `session/recorded-blocks.txt` and pinned in `session/session-manifest.json` (sha256
`ffc7f371...`, commit `a10bbb3`); the aggregate reads "3 of 3 blocks measured" on both frequencies, and all six
frequency-blocks are `valid = True, partial = False`.

Events during recording (from the block records; all of them are inside the registered coverage numbers, because the
denominator is airtime, not recorded time):

- Block 1: the recording container restarted at 11:24:16Z; the loops were relaunched with the original grid at
  11:47:28Z after the owner said "Resume" (a gap of about 1,394 s on every channel). Edogawa closed every connection
  from 13:29:17Z to 13:50:28Z. Packing ran at `nice -n 19` while the recorders ran, with the owner's go-ahead.
- Block 2: 18 of 56 cells ended with a dropped connection.
- Block 3: for the first 20 minutes the pure-Python PCM decoder could not keep up with four streams (keepalive
  timeouts on all four channels) until the native decoder was installed at 20:57:40Z and all four loops were on it by
  21:05:00Z; Edogawa was out from 21:18:52Z to 21:20:59Z. Two early JL1EDU cells carry a stderr traceback inside their
  receipt and were left open and unstaged on the data branch, pending an owner decision recorded in the block record.
  The block manifest (`13137c8`) lists all 124 cells, and the registered replay read those two as `no_receipt` cells
  (span from the file stamp, clock tier A3; ANALYSIS-SPEC 1.2, check V3). The branch head is still `a1b97224`, so the branch
  holds 122 cells and the two are not on it (section 10, D4).

The live receiver of protocol section 0 is replayed causally with the playout deadline **D = 4 s** after the arrival
of a group's last data unit at the first-arriving receiver (capture plan section 5). On every frequency-block the late
counts are zero: `N1_late = 0/37,000` on both frequencies (taxonomy rows S3 = S4 = 0).

## 3. Condition 1: complete policy table

Step 7 X1a counted every decided slot of the replay decision files against the policy table of protocol section 1
(`step7/condition1_counter.json`, sha256 `d97568a0...`).

| frequency-block | slots | unnamed | inconsistent | slot gaps | M8LO role-1 fill slots (gated to conceal) |
|---|---:|---:|---:|---:|---:|
| block 1, 3205 kHz | 910,560 | 0 | 0 | 0 | 1,369 |
| block 1, 6140 kHz | 911,700 | 0 | 0 | 0 | 1,572 |
| block 2, 3205 kHz | 489,420 | 0 | 0 | 0 | 417 |
| block 2, 6140 kHz | 568,560 | 0 | 0 | 0 | 521 |
| block 3, 3205 kHz | 293,760 | 0 | 0 | 0 | 75 |
| block 3, 6140 kHz | 567,240 | 0 | 0 | 0 | 358 |
| **all six [derived]** | **3,741,240** | **0** | **0** | **0** | **4,312** |

By treatment over all six [derived]: exact 303,630 (role 0 keyed), fill 142,470 (role-1 fill in M8-usable groups),
conceal 3,295,140 (everything else, including 2,330,340 slots of missing groups, which go to EVS PLC). Every slot has a
named rule; no decoder default was reached. X1b: all six `step7/role0_<block>_<kHz>.json` files are `measured = true`.
X1c (the protocol section 3 "3-point clause") is `NOT MEASURED` (`step7/three_point_clause.json`: no estimator-alone,
end-to-end or inside-keyed number exists because the estimator is retired as an M1 gap fill, protocol section 4); the
clause is a reported metric, not a gate.

## 4. Condition 2: never worse than the simple alternatives (listening)

### 4.1 The session line (verbatim, `listen/listen-result.json`)

> CONDITION2_LISTEN = NOT_MEASURED (conceal-only half under-sampled: 0 informative of 20) | single listener, aware of
> the policy, the arms and the hypotheses; not a blind test

The next line of the same field, verbatim:

> halves_beside_not_measured: E_halves=[p0:PASS(4/0/0), p1:PASS(4/0/0), p2:PASS(3/0/0), p3:PASS(3/0/0),
> p4:PASS(3/0/0), p5:PASS(3/0/0)] C_halves=[p0:C_NOT_TESTED(0/0/0), p1:C_NOT_TESTED(0/0/0), p2:C_NOT_TESTED(0/0/0),
> p3:C_NOT_TESTED(0/0/0), p4:C_NOT_TESTED(0/0/0), p5:C_NOT_TESTED(0/0/0)]

Status `VALID`, attempt 1, 0 voids, 40 trials (20 per sitting): 20 test trials (all `T-E`, shipped versus
estimator-alone) and 20 validity trials (4 `VF-S`, 4 `VF-R`, 6 `VR`, 6 `VI`); no `T-C` trial existed.

### 4.2 Estimator-alone half: PASS in 6 of 6 programmes

Every excerpt's primary trial was shipped (S) versus estimator-alone (E), because no programme was C_TESTED
(amendment A-3). Programmes listened: 6 of K = 17; the other 11 were not used because they lay beyond `P_MAX`.

| p | block | kHz | label | programme start (UTC) | excerpts | shipped / alt / tie | verdict |
|---|---|---|---|---|---:|---|---|
| p0 | 20261206T085500Z | 6140 | music-mixed | 2026-12-06 10:20 | 4 | 4 / 0 / 0 | PASS |
| p1 | 20261206T085500Z | 6140 | music-TCX-heavy | 2026-12-06 11:45 | 4 | 4 / 0 / 0 | PASS |
| p2 | 20261206T085500Z | 3205 | music-HQ-heavy | 2026-12-06 12:40 | 3 | 3 / 0 / 0 | PASS |
| p3 | 20261206T085500Z | 3205 | music-TCX-heavy | 2026-12-06 10:10 | 3 | 3 / 0 / 0 | PASS |
| p4 | 20261206T085500Z | 6140 | music-TCX-heavy | 2026-12-06 10:10 | 3 | 3 / 0 / 0 | PASS |
| p5 | 20261206T085500Z | 3205 | music-mixed | 2026-12-06 10:20 | 3 | 3 / 0 / 0 | PASS |

`alt_preferences = []`. The three music families were all listened (HQ-heavy on 3205 kHz only). **All six listened
programmes come from block 1 (night 2026-12-06).** The 11 unused programmes (`beyond_P_MAX`) include every programme
of block 2 and of night 2026-12-08, among them the only HQ-heavy programme of 6140 kHz (block 3, 23:15Z), so no
HQ-heavy music of 6140 kHz and nothing from the second night was heard. The protocol asks for at least 20 music
excerpts and does not ask the listen to span nights or frequencies, so this is a scope statement, not a failure.

### 4.3 Conceal-only half: NOT_MEASURED, and why

Under the shipped policy (protocol section 1) a transform word (TCX20 or HQ) in roles 1 to 3 is concealed, exactly as
in the conceal-only arm C, because the committer is off. Shipped S and conceal-only C therefore differ only in ACELP
(and inactive) words inside music programmes: role-1 fill and role-2/3 solved slots in M8-usable keyed groups. The
frozen rule (LISTEN-SESSION-SPEC 6.8 and 11.6, amendment A-3) calls an excerpt informative only when it carries at
least 12 fill slots, and tests a programme's conceal-only half only when it has at least 3 informative excerpts. In
the six listened programmes the fill slots per programme were 0, 0, 1, 26, 30 and 35 (`listen-result.json`,
`fill_slots`), so no excerpt reached 12: `n_info = 0`, `C_TESTED = 0`, and the conceal-only verdict of every
programme is `C_NOT_TESTED`.

This is structural. On music, under this policy, the two arms are nearly the same audio, and the only place where
shipped could be worse than conceal-only is the role-1 ACELP fill and the solved role-2/3 ACELP slots. The first of
these is exactly what the ROLE1 audit (section 8.3) examines, and it fired RR1. More nights of the same music would
not make the conceal-only half measurable.

### 4.4 Validity and listener checks

- Gates (amendment A-6): **G1** floor rejected in 7 of 8 floor trials (`VF-S` 3 of 4, `VF-R` 4 of 4): pass.
  **G2** (sanity line) reference preferred in 6 of 6, `S_dev = 0`: pass. **G3** identical pairs: 1 of 6 preferred
  (at most 1 allowed): pass. `all_pass = true`, `failed_gates = []`.
- Reference and floor (amendment A-5): they are validity trials on a development-truth panel (the broadcast has no true
  audio); they show that this listener could tell reference from floor on development material through the same
  chain, not a reference for the broadcast.
- Calibration (LISTEN-SESSION-SPEC 11.5, informative, never a gate): `r_hat = pref / n_id = 1/6 = 0.1667` from
  the identical pairs, exact one-sided 95 % upper limit `0.5818`; the per-programme probability that a listener
  with that noise alone would fail a programme's estimator half is 0.19 to 0.23 (`p_noise_fail`). No null T-C
  trial existed, so the second estimate is absent. Position: 18 first and 16 second among 34 non-tie answers
  (52.94 % first).
- Pilot: the owner's pilot on development material (`listen-pilot/answers-pilot.csv`, commit `320c6b4`) led to no
  Amendment 1; LISTEN-SESSION-SPEC section 17 remains "None.".
- Custody: `listen-manifest.json` (`44420fb`), pre-kit `custody.json` (`b0b7f62`), post-kit `custody.json` and
  `trial-order.json` (`bae03ce`), the verbatim `answers-m1.csv` (`e937902`, sha256 `05d1c3d1...`) committed before the
  sealed key was opened, then `key.json`, `selection.json` and `listen-result.json` after the VALID scoring
  (`dfc628b`).
- Listener (amendment A-7): one listener, the owner, who knows the policy, the arms and the hypotheses; the arm of each
  clip and the trial order were hidden, the hypothesis was not. This check is never called blind.

### 4.5 Recorded deviation: the break between sittings

`answers-m1.csv` shows sitting 1 saved from 01:23:21Z to 01:28:16Z and sitting 2 from 01:29:19Z to 01:34:32Z on
2026-12-11: **63 s** between the last answer of sitting 1 and the first of sitting 2, where LISTEN-SESSION-SPEC 9.6
step 6 asks for a break of at least one hour. Both sittings were played on the same gear at fixed volume (note on
trial `s1_01`: "gear=Macbook Air M2 speaker; volume=fixed"). Timestamps and answers are preserved verbatim.
The spec's rule is "Two, separated by at least 1 hour (a day is better); each in one go, volume fixed." (9.6
step 6). The scorer has no check on the break and scored the session VALID; the deviation is recorded here and is
the owner's to dispose of (section 10, D3).

A diagnostic computed for this report from the published `key.json` and `answers-m1.csv` **[derived; not a registered
statistic]**: each sitting held 10 S-versus-E trials, with S first in 5 and second in 5, and S was preferred in 10 of 10
in each sitting. The one floor trial not rejected (a tie, `VF-S`) was in sitting 2; the one identical pair answered
with a preference was in sitting 1. The two sittings give the same reading.

## 5. Condition 3: three numbers per class

Definitions (ANALYSIS-SPEC 4.4): **N1** received given airtime = complete-in-time groups / airtime groups (250 per
300 s window); **N2** keyed given received = accepted groups / received groups; **N3_committer** committed given keyed =
groups with a hidden-role commit / keyed groups (0 by construction, committer off). N2_m8 is the share of received
groups that are keyed **and** have usable role-1 bytes (eight-column margin M8 >= 5.0, protocol section 7).

### 5.1 Totals per frequency (all windows, 3 of 3 blocks)

| | 3205 kHz | 6140 kHz |
|---|---|---|
| airtime groups | 37,000 | 37,000 |
| N1 received / airtime | 9,384 / 37,000 = **25.36 %** (ci95 24.92-25.81 %) | 13,320 / 37,000 = **36.00 %** (ci95 35.51-36.49 %) |
| N1_rec (inside recorded span) | 9,384 / 35,295 = 26.59 % | 13,320 / 35,166 = 37.88 % |
| N1_unit (data units held) | 32,362 / 111,000 = 29.15 % | 43,922 / 111,000 = 39.57 % |
| N1_late (late at D = 4 s) | 0 / 37,000 | 0 / 37,000 |
| N1 Edogawa alone / JL1EDU alone | 7,568 (20.45 %) / 3,317 (8.96 %) | 9,614 (25.98 %) / 7,460 (20.16 %) |
| merge gain over the better site [derived] | +1,816 groups (+24.0 %) | +3,706 groups (+38.5 %) |
| N2 keyed / received | 8,325 / 9,384 = **88.71 %** (ci95 88.06-89.35 %) | 11,917 / 13,320 = **89.47 %** (ci95 88.93-89.98 %) |
| N2_m8 (keyed with usable role-1 bytes) | 8,083 / 9,384 = 86.14 % | 11,559 / 13,320 = 86.78 % |
| N3_committer committed / keyed | 0 / 8,325 (committer off) | 0 / 11,917 (committer off) |
| N3_solved (hidden roles solved by v3) | not measured by the replay; listening sample only: 86 solved of 192 eligible slots | same |

The intervals are informational (Clopper-Pearson; they assume independent groups, which fades violate).

### 5.2 Per class: label classes (programme classes) and word classes

Label classes per frequency (windows, N1, N2), all three blocks:

| label class | 3205: windows | 3205: N1 | 3205: N2 | 6140: windows | 6140: N1 | 6140: N2 |
|---|---:|---|---|---:|---|---|
| music-TCX-heavy | 18 | 1,874 / 4,500 = 41.64 % | 1,669 / 1,874 = 89.06 % | 20 | 2,772 / 5,000 = 55.44 % | 2,469 / 2,772 = 89.07 % |
| music-HQ-heavy | 8 | 670 / 2,000 = 33.50 % | 592 / 670 = 88.36 % | 9 | 1,061 / 2,250 = 47.16 % | 963 / 1,061 = 90.76 % |
| music-mixed | 11 | 1,468 / 2,750 = 53.38 % | 1,290 / 1,468 = 87.87 % | 21 | 2,824 / 5,250 = 53.79 % | 2,524 / 2,824 = 89.38 % |
| **music (three labels)** | **37** | **4,012 / 9,250 = 43.37 %** | **3,551 / 4,012 = 88.51 %** | **50** | **6,657 / 12,500 = 53.26 %** | **5,956 / 6,657 = 89.47 %** |
| speech | 40 | 5,046 / 10,000 = 50.46 % | 4,477 / 5,046 = 88.72 % | 51 | 6,464 / 12,750 = 50.70 % | 5,773 / 6,464 = 89.31 % |
| too-few-words | 71 | 326 / 17,750 = 1.84 % | 297 / 326 = 91.10 % | 47 | 199 / 11,750 = 1.69 % | 188 / 199 = 94.47 % |

N3_committer is 0 in every row (committer off).

Word classes (keyed words / received words, all windows):

| word class | 3205 kHz | 6140 kHz |
|---|---|---|
| ACELP | 262,626 / 295,949 = 88.74 % | 324,549 / 364,442 = 89.05 % |
| HQ | 102,556 / 115,943 = 88.45 % | 175,119 / 194,209 = 90.17 % |
| TCX20 | 129,950 / 146,180 = 88.90 % | 208,870 / 233,634 = 89.40 % |

Inside the music row: ACELP 31,225 / 35,520 = 87.91 %, HQ 77,602 / 88,074 = 88.11 %, TCX20 104,233 / 117,126 =
88.99 % (3205 kHz); ACELP 46,601 / 53,764 = 86.68 %, HQ 135,300 / 149,805 = 90.32 %, TCX20 174,379 / 194,758 = 89.54 %
(6140 kHz).

Per-class received estimates N1_hat (imputed): on 3205 kHz all three classes are marked reliable; on 6140 kHz ACELP,
HQ and TCX20 are marked **unreliable (reason: bias)** by check C11 (section 8.2), so no per-class received figure is
quoted for 6140 kHz.

### 5.3 The music label caveat (verbatim) and what it covers

> Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with at
> least two such windows. Music heard through weaker reception is not in this row; 17 of 50 music windows qualified.

(3205 kHz; on 6140 kHz the same sentence ends "20 of 58 music windows qualified".)

What the numbers in the caveat count: M (50 or 58) is every window whose held words are at least half transform words,
whatever its word count; n (17 or 20) is those of them inside a music programme. The **music row** of 5.2 is wider than
n: it covers every window that carries a music label (at least 2,000 received words and a transform share of at least
0.50), 37 windows on 3205 kHz and 50 on 6140 kHz, of which 17 and 20 are inside programmes. The 13 (3205) and 8 (6140)
transform-majority windows with fewer than 2,000 received words are in too-few-words. The programme rows themselves
are registered one by one in `aggregate.json`; summed **[derived]**: 3205 kHz, 17 windows, N1 2,067 / 4,250 =
48.64 %, N2 1,819 / 2,067 = 88.00 %; 6140 kHz, 20 windows, N1 2,267 / 5,000 = 45.34 %, N2 2,013 / 2,267 = 88.80 %.

### 5.4 Per block

| block | kHz | N1 received / airtime | N2 keyed / received | N2_m8 | accept rate, 99.9 % interval (C7, against the Dec-4 reference 0.90) |
|---|---|---|---|---|---|
| block 1 | 3205 | 6,898 / 18,000 = 38.32 % | 6,081 / 6,898 = 88.16 % | 5,903 / 6,898 = 85.58 % | 88.16 % (86.83-89.40 %); 0.90 outside |
| block 1 | 6140 | 8,034 / 18,000 = 44.63 % | 7,077 / 8,034 = 88.09 % | 6,852 / 8,034 = 85.29 % | 88.09 % (86.86-89.25 %); 0.90 outside |
| block 2 | 3205 | 1,988 / 9,500 = 20.93 % | 1,797 / 1,988 = 90.39 % | 1,746 / 1,988 = 87.83 % | 90.39 % (88.04-92.44 %) |
| block 2 | 6140 | 3,996 / 9,500 = 42.06 % | 3,640 / 3,996 = 91.09 % | 3,553 / 3,996 = 88.91 % | 91.09 % (89.52-92.51 %) |
| block 3 | 3205 | 498 / 9,500 = 5.24 % | 447 / 498 = 89.76 % | 434 / 498 = 87.15 % | 89.76 % (84.58-93.71 %) |
| block 3 | 6140 | 1,290 / 9,500 = 13.58 % | 1,200 / 1,290 = 93.02 % | 1,154 / 1,290 = 89.46 % | 93.02 % (90.39-95.14 %); 0.90 outside |

The accept-rate interval is reported by check C7 (INFO); an F1 flag needs both p < 0.001 and a difference of at least
0.05 from 0.90, which no frequency-block reached.

Reception, not keying, limits coverage: N2 stays at 88-93 % in every frequency-block while N1 ranges from 5 % to
45 %. Block 3 (night 2026-12-08) was a poor night for reception on both bands.

## 6. Condition 4: wrong commits; the committer

The TCX20 role-1 `j5..j8` committer shipped **off** (protocol section 5): `N3_committer` is 0 at group level (0/8,325
and 0/11,917 keyed groups; 0/8,083 and 0/11,559 keyed groups with usable role-1 bytes) and at word level (0/32,502 and
0/52,287 committer-eligible role-1 TCX20 words; 0/31,552 and 0/50,728 in M8-usable groups), on 3205 and 6140 kHz. A
solver that ships off needs no wrong-commit bound (protocol section 5; capture plan section 4), so condition 4 holds.
The committer bound was not pursued (owner, capture plan section 7 item 5).

## 7. Condition 5: truth, controls, programme rule

`meets_condition_5 = True` on both frequencies (`aggregate.json`, `frequencies.<kHz>.condition_5`), counted per
frequency over measured frequency-blocks only:

| | 3205 kHz | 6140 kHz |
|---|---|---|
| nights | 2 (2026-12-06, 2026-12-08) | 2 (2026-12-06, 2026-12-08) |
| music programmes | 8 (>= 3 required) | 9 |
| TCX-heavy / HQ-heavy | 4 / 1 | 3 / 1 |
| HQ share of transform words | 131,948 / 300,405 = 43.92 % | 209,179 / 460,751 = 45.40 % |
| HQ-heavy programme | block 1, 12:40Z, 15 min, HQ share 0.769 | block 3, 23:15Z, 10 min, HQ share 0.679 |
| programmes on night 2026-12-08 | 1 (TCX-heavy, 21:30Z) | 1 (HQ-heavy, 23:15Z) |

Per-programme HQ shares are in `condition_5.hq_share_per_programme`. Truth: role-0-as-hidden runs measured on all six
frequency-blocks (`step7/role0_<block>_<kHz>.json`, X1b), which is the protocol's minimum truth and needs no reference.
No reference label was used.

## 8. Condition 6: honest label and the section 7 audits

### 8.1 The honest label (proposed text for the documentation)

> KCBS-2 music on the M1 live receiver (3 to 5 s playout; D = 4 s): **one word in four is exact** (role 0) inside
> keyed groups; the other three are concealed for music (TCX20 and HQ), because no hidden transform byte is recovered
> on broadcast and the committer is off. On the registered capture (two Japanese receivers merged, two nights,
> 2026-12-06 and 2026-12-08), complete groups covered 25.36 % of airtime at 3205 kHz and 36.00 % at 6140 kHz; of the
> received groups 88.71 % and 89.47 % were keyed. Over well-received music only (see the caveat), 43.37 % and 53.26 %
> of the airtime of music-labelled windows was received, and 88.51 % and 89.47 % of that was keyed. Everything else is
> concealed (received but unkeyed groups) or filled by EVS packet-loss concealment (missing groups).

The phrase "wherever the accepted key is right" is deliberate: the registered ROLE1 audit CRC-checked 63.04 % and
70.15 % of the accepted M8HI groups and found 48 and 72 failing groups (20 and 26 adjudicated), and some of them very
probably carried a wrong role-0 key byte (section 8.3). The label therefore does not say "exact wherever keyed".

### 8.2 Gate, drift and replay checks

- Live accept rule LA (amendment A-2): only the top key candidate may be accepted, after the isolated per-candidate
  role-0 audit and margin5 >= 5.0, with no alternative fallback; `rescue = 0` on every frequency.
- The audit wording fixed by amendment A-1 (ANALYSIS-SPEC 3.6, quoted verbatim):
  > Outputs say isolated per-candidate role-0 audit. The 0.17 percent bound of protocol 7 (0 errors in 1,782 labelled
  > sealed-TEST groups) was measured with the batch harness (shared decoder state, alternative-candidate fallback,
  > neighbour pass); the live gate is a different decision function; on 757 development groups it differs on 1; no
  > bound is claimed for the live gate until a registered capture measures its own error rate.
- Drift (C7, rules F1 to F3): no F1 (accept rate) or F2 (strong-margin share) flag on any frequency-block. **F3 (margin
  shape) flagged** 8 windows on each frequency (3205 kHz: 5 in block 1, 3 in block 2; 6140 kHz: 6 in block 1, 2 in
  block 2; whole-block rows included), none in block 3. The frozen reading: F3 means the margin distribution moved
  against the Dec-4 reference without the accept rate moving; "None of them says a wrong key was accepted." The
  pooled accept rate of each frequency-block, with its 99.9 % interval, is in the table of section 5.4.
- C1 (counter clock, structural): PASS on all six frequency-blocks.
- C9 (causal replay against the unmodified frozen batch path, run on block 1, the first block of each frequency):
  accept-set differences 32 of 6,898 complete groups (0.46 %) on 3205 kHz and 31 of 8,034 (0.39 %) on 6140 kHz
  (tolerance 1.0 %); `ks[0..10]` differences 0 of 6,073 and 0 of 7,074 both-accepted groups (tolerance 0.5 %);
  float32/float64 margin differences 0 and 0. Within every tolerance. Blocks 2 and 3: not applicable by design.
- C5 (timing-pass integrity): status FAIL on all six frequency-blocks. Every failing cell fails the same sub-check,
  `E0_not_below_10_percent` (the first timing record of the cell lies later than 10 % of the cell, as when the
  cell starts in a fade or an outage); such a cell's timing pass is voided (`void_E`) and its units are timed by the
  next clock tier. Voided cells: 11 and 12 (block 1), 3 and 6 (block 2), 10 and 16 (block 3) on 3205 and 6140 kHz,
  58 in all [derived]. The spot checks pass (`failed_pairs = []`) and no block-level void occurred
  (`void_E_block = false`). By the frozen rule (ANALYSIS-SPEC check C5) a failed sanity condition voids the timing
  pass of that cell only, which then falls to clock tier A3; only a failed spot check would void a whole block. The
  FAIL status is therefore designed behaviour for cells that start in a fade, not an invalid block.
- C11 (class-mix bias): FAIL on both frequencies in the aggregate (13 failing rows on 3205 kHz, 23 on 6140 kHz); its
  only effect by the frozen rule is to mark the affected N1_hat per-class estimates unreliable (5.2).

### 8.3 ROLE1: role-1 key bytes 12-15 (protocol section 7)

Run with `--rf-gate gated` (the receiver applies role-1 fill and role-2/3 solved slots only in M8-usable groups, rule
RF, conformance test T21). The sentences of each report, verbatim:

3205 kHz (`role1/role1_report_3205.txt`, block "== Sentences (6.5, 6.6, 6.9)"):

> Role-1 key bytes 12-15, 3205 kHz, capture ffc7f371b0a7 (2 night(s), 3 of 3 block(s) measured): of 8083 accepted groups with M8 >= 5.0 (M8HI), 5095 (63.04 %) were checked by the record CRC (audit coverage): 5047 CRC-verified and 48 failing (20 if groups cleared by attribution are not counted).
>
> One-sided 95 % upper bound on the failing fraction of the checked groups: 1.20 % (0.58 % with the adjudicated count); the bound speaks about CRC-checked groups only.
>
> Groups of one carousel text are not independent evidence: the 5095 checked groups hold 228 distinct texts (22.35 groups per text), so this bound counts repeats of a text as separate trials.
>
> Cluster-level sensitivity: 3.97 % over 228 texts (3.39 % with the adjudicated count).
>
> Groups confirmed only by the dictionary, which are not part of these bounds: 2165 (29.83 % of the 7260 audited groups); groups cleared by attribution and counted as failing in the conservative count: 28 (0.39 % of audited).
>
> Tier: partial (59 to 298 checked groups, or audit coverage below 0.80).
>
> The receiver applies role-1 fill and role-2 and role-3 solved slots only in M8-usable groups (M8HI and idle; rule RF; conformance test T21:examples/dec05/m1-capture/tests/test_step3_wrapper.py, sha256 13e0ccd3efa7353b0f3671817e4c3d66bbf9a590bfe7924943a984caefe33252); the 1861 role-1 fill words of the 242 M8LO groups are concealed.
>
> This CRC-verifies the 16-byte key of the 5047 verified groups, which contains bytes 12-15.
>
> It does not verify unchecked groups, the M8 < 5.0 stratum (M8LO), the hidden role-1 bytes or audio quality. Accepted means that the top candidate passed the isolated per-candidate role-0 audit and the margin test (rule LA); the 0.17 percent bound of protocol section 7 belongs to the batch harness and is not claimed for this gate (wording in T9).
>
> The audit found 48 failing group(s) (20 counting only groups not cleared by attribution) at 3205 kHz, in 4 text(s). The bound above is the statement; no reading of it as error-free is permitted.
>
> The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

6140 kHz (`role1/role1_report_6140.txt`, block "== Sentences (6.5, 6.6, 6.9)"):

> Role-1 key bytes 12-15, 6140 kHz, capture ffc7f371b0a7 (2 night(s), 3 of 3 block(s) measured): of 11559 accepted groups with M8 >= 5.0 (M8HI), 8108 (70.15 %) were checked by the record CRC (audit coverage): 8036 CRC-verified and 72 failing (26 if groups cleared by attribution are not counted).
>
> One-sided 95 % upper bound on the failing fraction of the checked groups: 1.08 % (0.45 % with the adjudicated count); the bound speaks about CRC-checked groups only.
>
> Groups of one carousel text are not independent evidence: the 8108 checked groups hold 250 distinct texts (32.44 groups per text), so this bound counts repeats of a text as separate trials.
>
> Cluster-level sensitivity: 3.63 % over 250 texts (3.08 % with the adjudicated count).
>
> Groups confirmed only by the dictionary, which are not part of these bounds: 2415 (22.95 % of the 10523 audited groups); groups cleared by attribution and counted as failing in the conservative count: 46 (0.44 % of audited).
>
> Tier: partial (59 to 298 checked groups, or audit coverage below 0.80).
>
> The receiver applies role-1 fill and role-2 and role-3 solved slots only in M8-usable groups (M8HI and idle; rule RF; conformance test T21:examples/dec05/m1-capture/tests/test_step3_wrapper.py, sha256 13e0ccd3efa7353b0f3671817e4c3d66bbf9a590bfe7924943a984caefe33252); the 2451 role-1 fill words of the 358 M8LO groups are concealed.
>
> This CRC-verifies the 16-byte key of the 8036 verified groups, which contains bytes 12-15.
>
> It does not verify unchecked groups, the M8 < 5.0 stratum (M8LO), the hidden role-1 bytes or audio quality. Accepted means that the top candidate passed the isolated per-candidate role-0 audit and the margin test (rule LA); the 0.17 percent bound of protocol section 7 belongs to the batch harness and is not claimed for this gate (wording in T9).
>
> The audit found 72 failing group(s) (26 counting only groups not cleared by attribution) at 6140 kHz, in 4 text(s). The bound above is the statement; no reading of it as error-free is permitted.
>
> The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).

Summary:

| | 3205 kHz | 6140 kHz |
|---|---|---|
| accepted M8HI groups / M8LO groups | 8,083 / 242 | 11,559 / 358 |
| CRC-checked (n_crc), coverage | 5,095, 63.04 % | 8,108, 70.15 % |
| CRC-verified V | 5,047 | 8,036 |
| failing, conservative F_cons (W + U + Uc) / adjudicated F | 48 (12 + 8 + 28) / 20 | 72 (17 + 9 + 46) / 26 |
| distinct texts holding the failures | 4 | 4 |
| bound H_g (conservative) / A_g (adjudicated) | 1.20 % / 0.58 % | 1.08 % / 0.45 % |
| cluster-level sensitivity H_c over texts | 3.97 % over 228 | 3.63 % over 250 |
| tier | partial (coverage below 0.80) | partial |
| planted-error control | passed: 48 of 60 flagged, 0 left V or D | passed: 52 of 60, 0 left V or D |
| Tier C codec gate P1 (diagnostic) | ACELP 9 of 2,807, TCX20 0 of 1,801: supported | ACELP 11 of 3,655, TCX20 9 of 3,413: supported |
| T11 role-0 transform codec gate | 0 flagged of 4,209 M8HI groups tested | 0 of 6,820 |
| read-out | **RR1 (F_ge_1)** | **RR1 (F_ge_1)** |

Where the W failures sit [derived from the T2 localisation table; diagnostic, not a registered statistic]: of the 12
W groups in M8HI on 3205 kHz, 8 have their single plausible CRC-valid repair in key byte 0 and 4 in bytes 12-13; on
6140 kHz 10 of 17 in byte 0 and 7 in bytes 12-13. Byte 0 is a role-0 key byte, covered by the margin and by the
role-0 audit (protocol section 7: the margin covers bytes 0-11, the role-0 audit sees `ks[0..10]`), and it masks the
first masked byte of every role-0 word. A W group whose only plausible repair is in byte 0 therefore very probably
carried a wrong role-0 key that passed both the margin and the isolated role-0 audit, and its role-0 words were not
exact. Caution: W status uses the language model (ROLE1-TRUTH-SPEC D1), so this is a diagnostic, not a CRC proof.
In numbers [derived]: 8 of 5,095 CRC-checked M8HI groups (0.16 %) on 3205 kHz and 10 of 8,108 (0.12 %) on 6140 kHz.
All of them share one repair signature (gain 3.610), and the bytes-12-13 W groups share another (gain -5.809), on
both frequencies: a few carousel texts recurring at the same alignment, consistent with "in 4 text(s)". This is
the reason for the wording of the label in 8.1. No role-0 error bound is claimed here (amendment A-1).

## 9. Deviations and limitations

1. Condition 2, conceal-only half NOT_MEASURED (section 4.3).
2. Inter-sitting break 63 s instead of at least 1 h (section 4.5).
3. One informed listener; never blind (amendment A-7).
4. The listen covers 6 of 17 programmes, all from block 1 on night 2026-12-06.
5. ROLE1 RR1 on both frequencies; tier partial; failures concentrated in 4 texts per frequency.
6. Music rows are well-received music only (label caveat); the music row and the caveat count different window sets
   (section 5.3).
7. C11 bias: per-class N1_hat unreliable on 6140 kHz.
8. F3 drift flags on blocks 1 and 2.
9. Block 3: two open cells read by the registered replay are not on the data branch (section 2; D4).
10. The batch 0.17 % key-error bound is not claimed for the live gate (amendment A-1).
11. Some accepted keys were wrong, including a few that very probably carried a wrong role-0 byte (section 8.3);
    "one word in four is exact" holds wherever the accepted key is right.

## 10. Decisions for the owner

Each item gives the options and a recommendation. Nothing below is applied before the owner answers. A recommendation
is advice; "recommended" changes no registered result.

**D1. How M1 is recorded, given condition 2.** Conditions 1, 3, 4, 5 and 6 hold; condition 2 holds on its
estimator-alone half (PASS 6 of 6) and is NOT_MEASURED on its conceal-only half (section 4.3).

- (a) *M1 met with one stated exception* (recommended): the record reads "M1 met on conditions 1, 3, 4, 5 and 6;
  condition 2 estimator-alone half PASS (6 of 6 programmes, 20 of 20 excerpts); conceal-only half NOT_MEASURED,
  structurally near-null on music under the shipped policy (shipped and conceal-only differ only in ACELP fill and
  solved slots inside music, fewer than 12 per excerpt)". The exception is printed wherever M1 is cited. Cost: M1 is
  not met as literally written; the residual risk (shipped worse than conceal-only) sits in the role-1 ACELP fill,
  which D2 addresses.
- (b) *M1 not met*: the music path does not go upstream until condition 2 is measured. Cost: under the shipped policy
  the conceal-only half cannot become measurable on music (more nights do not help), so this needs a policy or
  protocol change first; the codec-free and key-free layers are unaffected (roadmap).
- (c) *Make the half null by construction*: amend the policy so that role-1 fill and solved slots are off inside
  music (shipped = conceal-only on music), then re-register. Cost: a policy change after the data were seen, a new
  registered capture and listen; speech inside music loses fill.

**D2. ROLE1 RR1 (F_ge_1) on both frequencies.** The audit does not support default-on role-1 fill; by contract C-8 the
policy row stays unchanged until the owner amends it.

- (a) *Keep the row unchanged for M1* (recommended), with both RR1 sentences printed in the documentation; investigate
  the failures as post-M1 development work (they fall in 4 texts per frequency, and the W localisation in 8.3 points
  at one repeated text alignment), and change the fill rule only through a new numbered amendment and a fresh
  registered audit. Cost: the shipped receiver keeps playing role-1 fill in M8-usable groups with a measured failing
  fraction bound of 1.20 % / 1.08 % of CRC-checked groups (0.58 % / 0.45 % adjudicated).
- (b) *Restrict role-1 fill to CRC-verified groups (status V)*. Cost: fill drops to the 63-70 % of M8HI groups the
  record CRC reaches, and the record CRC is not always available by the playout deadline.
- (c) *Role-1 fill off by default.* Cost: speech intelligibility (role-1 fill is part of the listener path); on music,
  shipped becomes identical to conceal-only.

**D3. The 63 s break between sittings.**

- (a) *The VALID session stands with the deviation recorded* (recommended): the spec scores it VALID, and both sittings
  read the same (section 4.5).
- (b) *Run the one follow-up session that L11 allows* (new SALT, new excerpts, the reason written first, a break of at
  least 1 h). Cost: about 20 minutes of the owner's time; it can only re-test the estimator-alone half, because the
  conceal-only half has no informative excerpts in this capture.

**D4. Block 3's two open cells.** The registered block-3 replay read all 124 cells of the committed manifest
(`13137c8`), the two stderr-polluted JL1EDU cells (`jl1edu-6140-20261208T204635Z`, 34.2 s, and
`jl1edu-3205-20261208T205523Z`, 34.7 s) as `no_receipt` cells; the data branch `data-dec08-m1-block3` (head
`a1b97224`) holds only the 122 staged cells, so block 3 cannot be replayed byte for byte from the branch. Their
files were on the machine that recorded block 3; this container does not have them. Options: (a) if the owner still
has `work/m1-blocks/20261208T204500Z/` with those two cells, pack them unchanged (raw receipt bytes kept; the manifest
already pins their sha256) and push them as one fast-forward commit to `data-dec08-m1-block3` (about 13 MB of WAV
before FLAC; needs the owner's go-ahead for the push) (recommended); (b) record the gap in the block record and leave
the branch as it is.

**D5. The honest label.** Sign off the text of section 8.1, including the sentence on the key failures that the
ROLE1 audit found (role 0 is exact wherever the accepted key is right).

**D6. Shared-core licence and clean room.** The desk study recommends GPL-2.0-or-later for `libkcbs-core` and
`libkcbs-keys` (fits Dream, KiwiSDR's Dream copy, DecDRM, SDRangel; this repository is GPL-3.0-only). Recommended:
write the shared core as new files under GPL-2.0-or-later with the owner as copyright holder; leave out
`contrib/kcbsdrm` (martynw, GPL-3.0) and anything derived from KoryoFront (no licence); and make the clean room
two-person this time: one agent writes an interface and format spec from this repository's own documents and
black-box behaviour, and a fresh agent that has never read the fenced sources implements from that spec only.
Earlier flag (owner decisions 2026-12-06 section 5): the existing clean-room core was specified and implemented by
the same agent. Whether that is legally sufficient is the owner's call; this is not legal advice.

**D7. First upstream contributions codec-free and key-free?** Recommended: yes (recognition notice, station-list fix,
frame and unit export, salvage); the key layer is offered as a separate build switch only after a maintainer says
yes; no EVS code anywhere upstream.

**D8. Contacting maintainers.** Recommended: no contact until `libkcbs-core` and `kcbsd` exist and are tested in this
repository and a short proposal per host is drafted; then each contact (KiwiSDR forum, OpenWebRX Telegram chat, a
DecDRM issue, a Dream issue) is approved by the owner one by one.

## 11. Provenance

All paths are relative to the repository root; the hashes are of the files on `main` at `b6b1e32`.

| file | sha256 |
|---|---|
| `examples/dec05/m1-capture/ANALYSIS-SPEC.md` | `f36e243b693a0ee8b1e78019bbb98a7dfb1ab149a2a337d774b99818f686d4d4` |
| `examples/dec05/m1-capture/ROLE1-TRUTH-SPEC.md` | `b7dca063197613be8785490595dc734cecc4bca0b0cbfc8cf82af51d27250491` |
| `examples/dec05/m1-capture/LISTEN-SESSION-SPEC.md` | `56d448377338d2d11d059766a99e9b1758636e22f01e5d71221c3e0f52278b95` |
| `examples/dec05/m1-capture/receiver_m8.py` | `2718b57387e9e35a81605e5bfac1ad142b558fee3b305b935ce3f01fa0cee6f5` |
| `docs/M1-protocol-2026-12-05.md` | `febf2374018587be7e066f96c8e65a92544aed81385f779efabb6c542053cba1` |
| `docs/M1-capture-plan-2026-12-05.md` | `c8141a306f7bf333c4d01f295e346ef5446be253207f582390242753b19e7a40` |
| `docs/M1-amendments-2026-12-06.md` | `ded25349cea8eef70199cf7ac5ed5ea75e30b437859f6769d06214cbb2fbb421` |
| `docs/M1-owner-decisions-2026-12-06.md` | `8756219a9e6cfd5cf441663fe9e068f92f540dddb62e46f81bf9935757be8fdb` |
| `examples/dec05/m1-capture/results/session/session-manifest.json` | `ffc7f371b0a759f9686ccfd598ff9b6aafb1b4a3b0f03bf77b8148a51d980437` |
| `examples/dec05/m1-capture/results/session/recorded-blocks.txt` | `9261dffcdc03fd37ba5be833b4200c7bde7dafb024d772090243b4fa7f5da010` |
| `examples/dec05/m1-capture/results/analysis/20261206T085500Z/report.json` | `83e7ac973eba1386ecbf71d5b1921cb69f0787c16e22a0934032801246551ed6` |
| `examples/dec05/m1-capture/results/analysis/20261206T204500Z/report.json` | `75d48bd04b3778e21562a46108c799496f30ee2ac639a8e6349e7300b531e8e6` |
| `examples/dec05/m1-capture/results/analysis/20261208T204500Z/report.json` | `72ac464b91d53983671d8b66addef380780f560e64574a7dae81d1097aa7bdc7` |
| `examples/dec05/m1-capture/results/analysis/aggregate/aggregate.json` | `fb1671325da00c285cb1c3ef5d24985511216cb858778cdd2bed475d693f6fd2` |
| `examples/dec05/m1-capture/results/analysis/aggregate/aggregate_summary.txt` | `68c9d9623045ec73d5bc485aac49942df07f1c75d7d727b0b6c7c58ee1a22f93` |
| `examples/dec05/m1-capture/results/role1/role1_manifest.json` | `5664c3a4b0f4bc18a41cd018d1df184dd66b68ade98a515cab58e29b8182f2f8` |
| `examples/dec05/m1-capture/results/role1/role1_report_3205.txt` | `935176917d0d2f54f456fe08b1907b00e74f4f2a7fe1f01f264e0029f4e0dc89` |
| `examples/dec05/m1-capture/results/role1/role1_report_6140.txt` | `c5d7c331313ed1aa9278a3219321872f5009205e62c0d1ec53e47884d4be3570` |
| `examples/dec05/m1-capture/results/role1/role1_truth_3205.json` | `572d547d6eb3e6288a328d2d954ef17e42efb8a0d047e53c3e961b098487c123` |
| `examples/dec05/m1-capture/results/role1/role1_truth_6140.json` | `ce135c4ffa2567201d22b63eb726be972e80b5cacbc2f8cbe01474c5ae4c3460` |
| `examples/dec05/m1-capture/results/step7/condition1_counter.json` | `d97568a08991db49f8bd79896ac5cce720a6da685480c83210f6a4873d03b121` |
| `examples/dec05/m1-capture/results/step7/three_point_clause.json` | `d686e40457a77962263af6749d2b0b49eb2c15ef0d808e7d12598e319458a470` |
| `examples/dec05/m1-capture/results/step7/role0_20261206T085500Z_3205.json` | `41c870cabcfc695719e4e8d076c5dadbec7f2fddec761e193076edbc0972bb64` |
| `examples/dec05/m1-capture/results/step7/role0_20261206T085500Z_6140.json` | `428aed37fe797d1d78a9ee1eddce4bbe3e4654b5ed35d49a8f587cbad52d29d3` |
| `examples/dec05/m1-capture/results/step7/role0_20261206T204500Z_3205.json` | `a290b9ddcdf689db3847b572c3ac226ed4661b372c3e324009cec6b6a8e584e8` |
| `examples/dec05/m1-capture/results/step7/role0_20261206T204500Z_6140.json` | `ac604f947ed72c1fdda18e044c4a0a309829619a38a02c00bb2b5480f121c01b` |
| `examples/dec05/m1-capture/results/step7/role0_20261208T204500Z_3205.json` | `2cbe47e9f7d6be8e4515ee4d1ecacf964658d38fdc076a00f2b1cbab66c9b81d` |
| `examples/dec05/m1-capture/results/step7/role0_20261208T204500Z_6140.json` | `8c7bd29db806bd56597025cc20ebffdd6a34e35cf1b16462a798bb1b6ee324be` |
| `examples/dec05/m1-capture/results/listen/listen-manifest.json` | `531e5e45fee166586de97a7f1709145a6c3dffed83559a6f06554903bca81ef0` |
| `examples/dec05/m1-capture/results/listen/custody.json` | `ad723d0c4dea96bb82aaf2ee02b054aad565e26ee1e654551ac47f117d94a012` |
| `examples/dec05/m1-capture/results/listen/trial-order.json` | `c5e933fedf5cd62e081f70e2bca2d1381f5cd8d3ff8fbd790ae5cca4f90a5a0e` |
| `examples/dec05/m1-capture/results/listen/answers-m1.csv` | `05d1c3d1a905f5c11135aede1bed26d98ed34f9fc92bec2062996569b9066350` |
| `examples/dec05/m1-capture/results/listen/key.json` | `929b173cfc0c65ffeffa036ce66ef469f29b42be2a5362124296f3858728a396` |
| `examples/dec05/m1-capture/results/listen/selection.json` | `245217413fb6c42beef5aa459246223aa7a375b04c07afc41a1cedf51d718417` |
| `examples/dec05/m1-capture/results/listen/listen-result.json` | `ad21e0f5940378f2ad1d20ec5128637eb5514d72ca51345d6e6c5f14428291a5` |
| `examples/dec05/m1-capture/results/listen-pilot/answers-pilot.csv` | `2023fa0f930ec30fc0a8e3ca3ccd0d232d81bbbaa41bac97a436af025b1e8ac8` |
