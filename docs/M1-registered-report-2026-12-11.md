# M1 Registered Report (revision 3, owner decisions of 2026-12-11)

**Status: revision 3, accepted by an independent verifier on 2026-12-11; the later edits that record the owner's
confirmation of the label were checked again before the merge.** The owner answered the decisions of section 10 on 2026-12-11 (record in
[`owner-decisions-2026-12-11.md`](owner-decisions-2026-12-11.md)). This report changes no registered result, no frozen
text and no policy. Revision 2 applied the findings of four independent verifiers and four fact extractors and weighed
an adviser consult ([`consult/mythos-m1-report-reply-2026-12-11.md`](consult/mythos-m1-report-reply-2026-12-11.md);
advice, not a decision). Revision 3 applies a role-1 verifier and a completeness verifier on revision 2, then two
rounds of final checks, and records the owner's answers. After the owner accepted the label of revision 2 (commit `bf54d44`), revision 3 narrowed and
qualified it in five places, adding no figure that is not elsewhere in this report (section 8.1, notes); the owner
confirmed the revised label later the same day (D5).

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
frequencies (protocol section 6). Every statement about the listening result is made about a single listener,
aware of the hypotheses (amendment A-7), and every music figure carries the frozen music caveat of 5.3 (LISTEN-SESSION-SPEC
6.1, A4): 17 of 50 music windows qualified on 3205 kHz and 20 of 58 on 6140 kHz.

## 1. Bottom line

| M1 condition (protocol, as amended) | standing on the registered capture | where |
|---|---|---|
| 1. Complete policy table, 0 unnamed slots | **MET.** 0 unnamed, 0 inconsistent, 0 slot gaps in every one of the 6 frequency-blocks (1,693,740 decided slots on 3205 kHz and 2,047,500 on 6140 kHz **[derived]**); the decision files hold fewer slots than airtime (section 3) | `step7/condition1_counter.json` |
| 2. Never worse than conceal-only and estimator-alone (listening check) | **NOT MET: NOT_MEASURED** (`CONDITION2_LISTEN = NOT_MEASURED (conceal-only half under-sampled: 0 informative of 20)`, 20 = `N_C_MIN`). Printed beside it, as LISTEN-SESSION-SPEC 11.6 requires (single listener, aware of the hypotheses; not a blind test): estimator-alone half **PASS** in 6 of 6 listened programmes (20 of 20 excerpts: shipped preferred 20, alternative 0, tie 0 **[derived: sum over programmes]**); conceal-only half `C_NOT_TESTED` in 6 of 6 (`C_TESTED = 0`), so "never worse than conceal-only" was neither shown nor refuted. Session `status = VALID`. Listened: 6 of 17 programmes, all from block 1 (night 2026-12-06). Music caveat: 17 of 50 (3205 kHz) and 20 of 58 (6140 kHz) music windows qualified. One recorded deviation: at most 63 s between sittings instead of at least 1 h **[derived]** | `listen/listen-result.json`, `listen/selection.json`, `listen/answers-m1.csv` |
| 3. Gaps defined and measured: three numbers per class | **REPORTED** (pass rule "reported"; the sums are printed without a verdict and reading them is the owner's, ANALYSIS-SPEC 4.9 item 7); **the owner reads them as met** (D1a, 2026-12-11). Received / keyed given received / committed given keyed per frequency and per label class; N1 and N2 per block; per word class keyed given received only (a per-word-class received figure exists only as the imputed N1_hat, ANALYSIS-SPEC 4.6). Under amendment A-8 the reception gaps (S3, S4, S6, S7) are covered by these numbers only, and the received-unkeyed part is heard only inside the condition-2 excerpts. Music rows carry the frozen caveat (section 5.3) | `analysis/aggregate/aggregate.json` |
| 4. Wrong commits bounded; committer off | **MET, vacuously.** The committer shipped **off**, so nothing was committed and there is nothing to bound: `N3_committer = 0/8,325` (3205 kHz) and `0/11,917` (6140 kHz) keyed groups | `aggregate.json` |
| 5. Truth, controls, programme rule (>= 3 music programmes, >= 2 nights, TCX-heavy and HQ-heavy, HQ share) | **MET** on both frequencies: `meets_condition_5 = True` (3205 kHz: 8 programmes, 2 nights, 4 TCX-heavy, 1 HQ-heavy, HQ share 43.92 %; 6140 kHz: 9 programmes, 2 nights, 3 TCX-heavy, 1 HQ-heavy, HQ share 45.40 %); role-0-as-hidden truth `measured = True` on all 6 frequency-blocks (exact and conceal arms at draw 0 on all six; random-fill arms on one; section 3). This breadth belongs to the truth set, not to what was listened | `aggregate.json`, `step7/role0_*.json` |
| 6. Honest label (pass rule: text review) | **MET on the owner's text review** (D5, 2026-12-11): the owner accepted the revision-2 label (commit `bf54d44`) and then confirmed the revision-3 wording now in section 8.1 (section 8.1, notes). The label (section 8.1) states the figure inside keyed groups with key coverage beside it, says "one word in four (role 0) is exact when the group key is right", and prints the key failures the ROLE1 audit observed; the unconditional "one word in four is exact" is not used: not every received group is keyed, and the ROLE1 audit found CRC failures among accepted groups, a few of which a language-model localisation places in a role-0 key byte (exploratory) | section 8.1 |
| Section 7 gate audits (drift, role-1 bytes 12-15, codec gate) | **REPORTED.** Drift: F3 flags only. Role-0 transform codec gate (T11): 0 flagged among accepted groups, which is zero by construction (D3-7); the informative row, `audit_failed`, holds 326 and 474 groups, every one with flagged frames. ROLE1 read-out **RR1 (F_ge_1) on both frequencies**: the audit does not support default-on role-1 fill; the protocol section 1 policy row is unchanged until the owner amends it (contract C-8). The record CRC failed for 48 and 72 accepted M8HI groups (conservative count), all of which had passed the isolated role-0 audit; for one recurring carousel slot a language-model localisation points at role-0 key byte 0, a possible false negative of that audit (exploratory, section 8.3) | `role1/role1_report_{3205,6140}.txt`, per-block `report.json` |

**Reading.** Conditions 1 and 5 hold as written; condition 3's numbers are reported and the owner reads them as met
(D1a); condition 4 holds vacuously (nothing was committed); condition 6, a text review, holds on the owner's sign-off
of the label (D5: the revision-2 text accepted, then the revised wording in section 8.1 confirmed, both on 2026-12-11). Condition 2 is NOT_MEASURED: its estimator-alone half passed in every listened programme (single listener, aware of the
hypotheses; not a blind test), and its conceal-only half was not tested
at all, because no programme had the 3 excerpts with at least 12 role-1 fill slots that a conceal-only trial needs
(section 4.3). NOT_MEASURED is a reporting outcome, not a pass: the session line "declines to call the condition
measured" (LISTEN-SESSION-SPEC 11.6, amendment A-3). **M1 is recorded as not met on this capture (owner decision D1a,
2026-12-11): conditions 1, 3, 5 and 6 met (6 on the owner's sign-off of the label, its revised wording
confirmed) and condition 4 met vacuously; condition 2 NOT_MEASURED (estimator-alone
half PASS, single listener aware of the hypotheses; conceal-only half not tested).** The half is unmeasurable under the frozen excerpt rule on music of this kind
(section 4.3), not shown unmeasurable by every design. The owner chose (section 10): for the music path, a
prospective amendment that makes shipped identical to conceal-only inside music, tested on a fresh registration (D1b
(i)), and meanwhile the codec-free and key-free upstream work, which by the roadmap does not wait for M1 (D1b (iii),
D7); the role-1 fill row unchanged for this registration (D2 (a)); the VALID session standing with the sitting-gap
deviation recorded (D3 (a)); the block-3 cells packed if they still exist (D4 (a)); the label signed off, the
revision-2 text accepted and the revised wording confirmed (D5); and no
upstream contact before the shared core is tested (D8).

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
- Block 2: Edogawa was out on both channels from 21:03:07Z to about 21:05:23Z (a gap of about 118 s, then two of
  about 8 to 9 s between refused reconnects, on each channel); 18 of 56 cells ended
  with a dropped connection.
- Block 3: for the first 20 minutes the pure-Python PCM decoder could not keep up with four streams (keepalive
  timeouts on all four channels) until the native decoder was installed at 20:57:40Z and all four loops were on it by
  21:05:00Z; Edogawa was out from 21:18:52Z to 21:20:59Z. Two early JL1EDU cells carry a stderr traceback inside their
  receipt and were left open and unstaged on the data branch, pending an owner decision recorded in the block record.
  The block manifest (`13137c8`) lists all 124 cells, and the registered replay read those two as `no_receipt` cells
  (their receipts do not parse as JSON, and the replay treated them like a missing receipt: span from the file stamp,
  clock tier K3 (none), arrival tier A3; ANALYSIS-SPEC 1.2, 1.5). The branch head is still `a1b97224`, so the branch
  holds 122 cells and the two are not on it (section 10, D4).

The live receiver of protocol section 0 is replayed causally with the playout deadline **D = 4 s** after the arrival
of a group's last data unit at the first-arriving receiver (capture plan section 5). On every frequency-block the late
counts are zero: `N1_late = 0/37,000` on both frequencies (taxonomy rows S3 = S4 = 0; check C2 also finds no late
group at D = 3, 4 and 5 s). This was measured in the **offline causal replay** of the recorded cells, not by a
receiver running live; ANALYSIS-SPEC notes that the late layer was not exercised by the Dec-4 development data either.
Check C1 printed its INFO line on every applicable cell: the offset between the receivers' recording clock and the
station's counter clock (Kd) was 5.22 to 6.18 s against the Dec-4 prior of 3.72 s (61 cells on 3205 kHz and 71 on
6140 kHz **[derived]**). By the
frozen rule this is information, never a gate (ANALYSIS-SPEC check C1): Kd is measured per cell and D is counted from
arrival, so `N1_late` is unaffected, but a listener's delay from air is that much longer than on Dec-4.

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
| **3205 kHz, 3 blocks [derived]** | **1,693,740** | **0** | **0** | **0** | **1,861** |
| **6140 kHz, 3 blocks [derived]** | **2,047,500** | **0** | **0** | **0** | **2,451** |

By treatment per frequency **[derived]**: 3205 kHz exact 124,875 (role 0 keyed), fill 63,790 (role-1 fill in
M8-usable groups), conceal 1,505,075 (everything else, of which 1,105,100 are slots of missing groups, which go to EVS
PLC); 6140 kHz exact 178,755, fill 78,680, conceal 1,790,065 (of which 1,225,240 missing). The M8LO sums 1,861 and
2,451 equal the role-1 fill words of the M8LO groups that the ROLE1 sentences say are concealed (section 8.3). Every
slot has a named rule; no decoder default was reached.

What the count covers. The decision files hold 1,693,740 and 2,047,500 slots against 2,220,000 airtime words per
frequency (37,000 groups of 60 words) **[derived]**: airtime outside the decision files (for example block 3 at
3205 kHz, with no received group from 22:25Z to 23:55Z) carries no decided slot, and its missing groups fall to EVS
PLC by the same table. The replay does **not run the hidden-role solver**: every role-2/3 ACELP slot of a keyed group
is named `hidden_gate_none` and concealed (131,342 slots on 3205 kHz, 162,293 on 6140 kHz **[derived]**), and the
names `m8lo_role2_solved` and `m8lo_role3_solved` never occur. X1a therefore shows a complete table for the replayed
policy, in which no slot is solved; solved slots occur only in the listening renders (section 4).

X1b (role-0-as-hidden truth): all six `step7/role0_<block>_<kHz>.json` files are `measured = true`. Each declares
12 arms, 3 draws and an erasure sweep of 0 to 75 %, but five of the six hold only the exact and conceal arms at
draw 0, `role0_20261208T204500Z_3205.json` adds three random-fill arms, no file has erasure-sweep rows, every
`eq_*` field is null and `calibration` is null. ANALYSIS-SPEC 8.6 item 6 describes a fuller run (exact, conceal and
ten random-fill arms with a 3-draw sweep). The protocol's minimum truth (role 0 as hidden, exact against conceal) is
present on all six; nothing beyond it is claimed. X1c (the protocol section 3 "3-point clause") is `NOT MEASURED`
(`step7/three_point_clause.json`: reasons `no_estimator_alone_number`, `no_end_to_end_number`,
`no_inside_keyed_number`, scale null). No estimator-alone number can exist, because the estimator is retired as an
M1 gap fill (protocol section 4); the clause is a reported metric, not a gate (protocol section 3).

## 4. Condition 2: never worse than the simple alternatives (listening)

### 4.1 The session line (verbatim, `listen/listen-result.json`)

The whole `session_line` field, verbatim (LISTEN-SESSION-SPEC 11.6 prints these lines together, never alone; long
lines are not wrapped):

```text
CONDITION2_LISTEN = NOT_MEASURED (conceal-only half under-sampled: 0 informative of 20) | single listener, aware of the policy, the arms and the hypotheses; not a blind test
halves_beside_not_measured: E_halves=[p0:PASS(4/0/0), p1:PASS(4/0/0), p2:PASS(3/0/0), p3:PASS(3/0/0), p4:PASS(3/0/0), p5:PASS(3/0/0)] C_halves=[p0:C_NOT_TESTED(0/0/0), p1:C_NOT_TESTED(0/0/0), p2:C_NOT_TESTED(0/0/0), p3:C_NOT_TESTED(0/0/0), p4:C_NOT_TESTED(0/0/0), p5:C_NOT_TESTED(0/0/0)]
programmes_listened: 6 of K=17 | halves: BOTH=0 E_ONLY=6 NEITHER=0 | C_TESTED=0 | n_info=0 of N_C_MIN=20 | total_excerpts=20 of 20 | null_by_construction=0
per_programme_counts: p0(music-mixed:E_ONLY C=C_NOT_TESTED[n=0,null=0] E=PASS[n=4] verdict=PASS); p1(music-TCX-heavy:E_ONLY C=C_NOT_TESTED[n=0,null=0] E=PASS[n=4] verdict=PASS); p2(music-HQ-heavy:E_ONLY C=C_NOT_TESTED[n=0,null=0] E=PASS[n=3] verdict=PASS); p3(music-TCX-heavy:E_ONLY C=C_NOT_TESTED[n=0,null=0] E=PASS[n=3] verdict=PASS); p4(music-TCX-heavy:E_ONLY C=C_NOT_TESTED[n=0,null=0] E=PASS[n=3] verdict=PASS); p5(music-mixed:E_ONLY C=C_NOT_TESTED[n=0,null=0] E=PASS[n=3] verdict=PASS)
families: listened=[music-HQ-heavy, music-TCX-heavy, music-mixed] present_not_listened=[none]
qualifiers: unused=11 refused=0 thin_programmes=0
unused: 20261206T085500Z 3205 kHz 2026-12-06T12:25:00Z (beyond_P_MAX); 20261206T085500Z 3205 kHz 2026-12-06T13:10:00Z (beyond_P_MAX); 20261206T085500Z 3205 kHz 2026-12-06T13:40:00Z (beyond_P_MAX); 20261206T085500Z 6140 kHz 2026-12-06T12:50:00Z (beyond_P_MAX); 20261206T085500Z 6140 kHz 2026-12-06T13:10:00Z (beyond_P_MAX); 20261206T085500Z 6140 kHz 2026-12-06T13:40:00Z (beyond_P_MAX); 20261206T204500Z 3205 kHz 2026-12-06T20:50:00Z (beyond_P_MAX); 20261206T204500Z 6140 kHz 2026-12-06T21:25:00Z (beyond_P_MAX); 20261206T204500Z 6140 kHz 2026-12-06T22:40:00Z (beyond_P_MAX); 20261208T204500Z 3205 kHz 2026-12-08T21:30:00Z (beyond_P_MAX); 20261208T204500Z 6140 kHz 2026-12-08T23:15:00Z (beyond_P_MAX)
voids: total=0 (T-C=0 T-E=0 VF-R=0 VF-S=0 VI=0 VR=0)
r_hat: 0.1667 (upper95=0.5818, n_id=6, pref=1) | null_r_hat=None (n_null=0, pref_null=0)
excerpt_totals: fill_m8lo=4 m8lo_removed_fill=4 m8lo_removed_solved=(5,0) padded_groups=1 mixed_receiver=1 other_e8_f7=0 | strata: S1_m8hi=100 S1_idle=0 S1_m8lo=13
frequency 3205 kHz: 3 of 3 blocks measured | Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with at least two such windows. Music heard through weaker reception is not in this row; 17 of 50 music windows qualified. | mixed_receiver_all=[20261206T085500Z:31/6898, 20261206T204500Z:2/1988, 20261208T204500Z:0/498] | RR1 The audit does not support default-on role-1 fill from M8HI groups at 3205 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).
frequency 6140 kHz: 3 of 3 blocks measured | Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with at least two such windows. Music heard through weaker reception is not in this row; 20 of 58 music windows qualified. | mixed_receiver_all=[20261206T085500Z:15/8034, 20261206T204500Z:14/3996, 20261208T204500Z:1/1290] | RR1 The audit does not support default-on role-1 fill from M8HI groups at 6140 kHz (rule RR1, reason: F_ge_1): at least one failure, or the group-level bound above 2.00 percent, which at zero failures happens for n_crc <= 148. The protocol section 1 policy row for role-1 fill is unchanged until the owner amends it (contract C-8).
listen.n3_solved_sample: 86 solved of 192 eligible slots (sample over excerpt windows; outside every coverage sum)
```

Status `VALID`, attempt 1, 0 voids, 40 trials **[derived: sum of `counts_by_kind`]**, 20 per sitting **[derived
from `key.json`]**: 20 test trials (all `T-E`, shipped versus estimator-alone) and 20 validity trials **[derived]** (4
`VF-S`, 4 `VF-R`, 6 `VR`, 6 `VI`); no `T-C` trial existed. The arm and the position of each clip were hidden per
trial (seeded trial order, clip names without the arm, S first in 10 and second in 10 of the `T-E` trials); the
hypothesis was not (amendment A-7).

### 4.2 Estimator-alone half: PASS in 6 of 6 programmes (single listener, aware of the hypotheses)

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
excerpts and does not ask the listen to span nights or frequencies, so this is a scope statement, not a failure; the
estimator-alone result is not generalised beyond the programmes heard. Music caveat (LISTEN-SESSION-SPEC 6.1, A4):
music figures cover well-received music only; 17 of 50 music windows qualified on 3205 kHz and 20 of 58 on 6140 kHz.

### 4.3 Conceal-only half: NOT_MEASURED, and why

Under the shipped policy (protocol section 1) a transform word (TCX20, HQ or other) in roles 1 to 3 is concealed,
exactly as in the conceal-only arm C: in role 1 because role 1 knows only `j0-j4` (the TCX20 role-1 committer that
could commit there ships off), and in roles 2 and 3 in any key state. Shipped S and conceal-only C therefore differ
only in ACELP (and inactive) words inside music programmes: role-1 fill and role-2/3 solved slots in M8-usable keyed
groups. The frozen rule (LISTEN-SESSION-SPEC 6.8, 11.6 and D12; amendment A-3) makes a programme C_TESTED only when
at least `MIN_C_INFO = 3` of its excerpts carry at least `FILL_MIN = 12` role-1 fill slots, and only C_TESTED
programmes get shipped-versus-conceal-only (`T-C`) trials. An excerpt is informative for the conceal-only half when
its `T-C` trial in a C_TESTED programme is neither null nor void, and `CONDITION2_LISTEN` reads NOT_MEASURED
(conceal-only half under-sampled) whenever the informative excerpts number fewer than `N_C_MIN = 20`, whatever the
estimator-alone half says. The "20" in "0 informative of 20" is `N_C_MIN`.

Fill slots per excerpt (`selection.json`, `excerpts[].fill_slots`): 0 in every excerpt of p0, p1 and p2 except one
excerpt of p2 with 1; p3 12, 14, 0; p4 12, 14, 4; p5 17, 0, 18 (per programme 0, 0, 1, 26, 30, 35, the sums in
`listen-result.json`, `programmes[].fill_slots`). So **6 of the 20 excerpts reached 12 fill slots, two in each of
p3, p4 and p5, one short of the 3 per programme that the rule asks** **[derived]**; no programme was C_TESTED, no
`T-C` trial was built, and `n_info = 0`. The conceal-only question was not tested at all.

Why the half stayed unmeasured. `N_C_MIN = N_EX = 20` is also the number of excerpts the session builds, so, in the
spec's words, "with N_C_MIN = N_EX the line can read PASS or FAIL only if every one of the 20 excerpts is a
non-null, non-void T-C trial of a C_TESTED programme; a null excerpt, an excerpt of a C_NOT_TESTED programme or one
void is enough to prevent it, which on TCX- and HQ-heavy music is likely" (LISTEN-SESSION-SPEC 6.8). In this capture
12 of the 20 excerpts had no fill and no solved slot at all (S and C identical) and would have been null pairs even
in a C_TESTED programme **[derived from `selection.json`]**. The spec foresaw the outcome (section 12: "on
transform-heavy music this session will often measure the estimator half only, and says so"). The conceal-only half
is therefore **unmeasurable under the frozen excerpt rule** on music of this kind, and more nights of the same music
are unlikely to change that. It is not shown that no design could measure it. The selection already ranks windows with
`gap_words >= 60` and `fill_slots >= 12` first (6.4), and only 6 such excerpts existed in the listened programmes
(fill per programme 0, 0, 1, 26, 30, 35). FC19's 20 of 20 (structures A and E) is a hypothetical structural best
case, not a development result; the one development TCX-heavy programme had 0 of 257 eligible windows with
`fill_slots >= 12` (FC6). A pre-registered design that pools differing windows across programmes is an open option
(section 10, D1b (ii)), and whether it is feasible is uncounted.

Two further facts limit the six qualifying excerpts. p3 (3205 kHz) and p4 (6140 kHz) are the same broadcast moment
on two frequencies (both start at 10:10Z with `c_origin = 44514491`; e12/e15 and e13/e16 share `c0`), so they are
four distinct moments **[derived]**. And over the 20 excerpts the arms differ by 92 fill and 86 solved slots in all,
1 to 18 fill and 0 to 23 solved slots per excerpt in the 8 excerpts where they differ **[derived]**.

Where shipped could be worse than conceal-only on music: only in the role-1 ACELP fill and the solved role-2/3 ACELP
slots, both built on the role-1 key bytes. The first is what the ROLE1 audit examines, and it fired RR1 (section
8.3). Inside music (ROLE1 T8b, M8HI groups in windows inside music programmes, with T8, all music-labelled windows (37 and 50), beside it;
`role1_report_<kHz>.txt`): on 3205 kHz T8b 9 failing (F_cons) of 1,117 CRC-checked of 1,770 accepted groups, bound
H_g 1.41 %, and T8 18 of 2,116 of 3,451, 1.26 %; on 6140 kHz T8b 16 of 1,280 of 1,952, 1.90 %, and T8 36 of 4,178 of
5,778, 1.14 %; tier partial on all four rows; 17 of 50 and 20 of 58 music windows qualified. Audit coverage of the
music rows **[derived]**: T8b 63.11 % and 65.58 %, T8 61.32 % and 72.31 % of accepted; the bounds count repeats of a
carousel text as separate trials, and the dictionary-only and Uc shares are not printed for the music subset. The
wrong rate of the second (solved role-2/3 slots) inside music is not measured on this capture (section 8.3).

### 4.4 Validity and listener checks

- Gates (amendment A-6): **G1** floor rejected in 7 of 8 floor trials (`VF-S` 3 of 4, `VF-R` 4 of 4): pass.
  **G2** (sanity line) reference preferred in 6 of 6, `S_dev = 0`: pass. **G3** identical pairs: 1 of 6 preferred
  (at most 1 allowed): pass. `all_pass = true`, `failed_gates = []`. G1 and G3 passed exactly at their thresholds:
  one more floor tie or one more identical-pair preference would have discarded the session. No Amendment 1 was
  made, so the frozen gate values, which were set from assumed listener models, apply ("The gate values are
  statements about assumed listeners, not evidence", LISTEN-SESSION-SPEC 11.2).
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
  sealed key was opened, then `key.json`, `selection.json`, `listen-result.json` and the updated `custody.json`
  (attempt record, `result_sha256`) after the VALID scoring (`dfc628b`). The Stage 3 analysis outputs were committed
  after the scoring (`323c8ef`), but the sha256 of each block's `report.json` had been pinned in
  `session-manifest.json` (`a10bbb3`) before the listen.
- Listener (amendment A-7): one listener, the owner, who knows the policy, the arms and the hypotheses; the arm of each
  clip and the trial order were hidden, the hypothesis was not. This check is never called blind. ("Aware of the
  arms" in the fixed statement means knowing what the arms are, not which clip was which.) 20 of 20 is this single
  listener's preference (aware of the policy, the arms and the hypotheses; not a blind test) for shipped over
  estimator-alone on these clips; it says nothing about other listeners, nights or programmes, and the estimator's
  own timbre can identify its arm ("Arm identity is audible", LISTEN-SESSION-SPEC 12).
- Pace and gear: the sittings took 295 s and 313 s from first to last saved answer, against about 8 to 11 minutes
  planned (9.1); 27 of the 38 intervals between saves are shorter than 19.2 s, the length of the two 9.6 s clips of a
  trial (shortest 5 s) **[derived from `answers-m1.csv`]**. Playback was a laptop's built-in speaker at fixed volume
  in both sittings (notes on `s1_01` and `s2_01`). The spec sets no minimum listening time; this is a caveat, not a
  rule breach.
- Excerpt e20 (p5, 3205 kHz) is at -49.20 dBFS, just above the near-silence limit of -50 dBFS (`selection.json`).
  The notes on its two trials say it was barely audible, and the note on its `T-E` trial (`s2_02`) contains the word
  "correction"; the recorded answer stands as the first answer (9.6 step 6). Notes on five other trials say both clips
  were (pretty) broken: `s1_11` (VI, e12), `s1_15` (VF-S, e11), `s1_16` (T-E, e09, counted in the 20 of 20), `s1_17`
  (VI, e01) and `s2_20` (VF-S, e19, the one floor tie) (`answers-m1.csv`, `key.json`).
- Excerpt independence: p3 and p4, and p0 (6140 kHz) and p5 (3205 kHz), cover the same clock times on the two
  frequencies. The spec counts frequencies as separate programmes, but the 20 excerpts are not 20 independent
  broadcast moments.

### 4.5 Recorded deviation: the break between sittings

`answers-m1.csv` shows sitting 1 saved from 01:23:21Z to 01:28:16Z and sitting 2 from 01:29:19Z to 01:34:32Z on
2026-12-11: **63 s** **[derived]** between the last saved answer of sitting 1 and the first saved answer of
sitting 2. The first answer of sitting 2 was saved after its trial was heard, so the real break was shorter still.
LISTEN-SESSION-SPEC 9.6 step 6 asks for a break of at least one hour: "Two, separated by at least 1 hour (a day is
better); each in one go, volume fixed." Both sittings were played on the same gear at fixed volume (notes on trial
`s1_01`, "gear=Macbook Air M2 speaker; volume=fixed", and on `s2_01`, "gear=Macbook Air M2 Speaker; volume=fixed").
Timestamps and answers are preserved verbatim; the deviation is recorded in the message of commit `e937902` and
here, and nowhere in `custody.json` or `listen-result.json`.

The one-hour break is a procedure step, not a validity gate: the scorer's status rules (11.1 structure and voids,
11.2 gates) do not test it, and the spec defines no consequence for it, so the status `VALID` is the frozen rule's
outcome. The deviation is the owner's to dispose of (section 10, D3).

A diagnostic computed for this report from the published `key.json` and `answers-m1.csv` **[derived; not a registered
statistic]**: each sitting held 10 S-versus-E trials, with S first in 5 and second in 5, and S was preferred in 10 of 10
in each sitting (single listener, aware of the hypotheses). The one floor trial not rejected (a tie, `VF-S`) was in sitting 2; the one identical pair answered
with a preference was in sitting 1. With a break of at most 63 s the two sittings are one listening occasion in
practice: this report counts the session as 20 excerpts, 20 of 20 (single listener, aware of the hypotheses), from one
sitting-equivalent, and does not cite the agreement of the two sittings as an independent replication.

## 5. Condition 3: three numbers per class

Definitions (ANALYSIS-SPEC 4.4): **N1** received given airtime = complete-in-time groups / airtime groups (250 per
300 s window); **N2** keyed given received = accepted groups / received groups; **N3_committer** committed given keyed =
groups with a hidden-role commit / keyed groups (0 by construction, committer off). N2_m8 is the share of received
groups that are keyed **and** have usable role-1 bytes (`S1_m8`: eight-column margin M8 >= 5.0 or idle provenance;
protocol section 7, ANALYSIS-SPEC 4.2; `S1_idle = 0` here).

### 5.1 Totals per frequency (all windows, 3 of 3 blocks)

| | 3205 kHz | 6140 kHz |
|---|---|---|
| airtime groups | 37,000 | 37,000 |
| N1 received / airtime | 9,384 / 37,000 = **25.36 %** (ci95 24.92-25.81 %) | 13,320 / 37,000 = **36.00 %** (ci95 35.51-36.49 %) |
| N1_rec (inside recorded span) | 9,384 / 35,295 = 26.59 % | 13,320 / 35,166 = 37.88 % |
| N1_unit (data units held) | 32,362 / 111,000 = 29.15 % | 43,922 / 111,000 = 39.57 % |
| N1_late (late at D = 4 s) | 0 / 37,000 | 0 / 37,000 |
| N1 Edogawa alone / JL1EDU alone | 7,568 (20.45 %) / 3,317 (8.96 %) | 9,614 (25.98 %) / 7,460 (20.16 %) |
| merge gain over the better site (Edogawa) [derived] | +1,816 groups (+24.0 % of Edogawa alone; +4.91 points of airtime); `mixed_receiver` 33 | +3,706 groups (+38.5 %; +10.02 points); `mixed_receiver` 30 |
| N2 keyed / received | 8,325 / 9,384 = **88.71 %** (ci95 88.06-89.35 %) | 11,917 / 13,320 = **89.47 %** (ci95 88.93-89.98 %) |
| N2_m8 (keyed with usable role-1 bytes) | 8,083 / 9,384 = 86.14 % | 11,559 / 13,320 = 86.78 % |
| N3_committer committed / keyed | 0 / 8,325 (committer off) | 0 / 11,917 (committer off) |

The intervals are informational (Clopper-Pearson; they assume independent groups, which fades violate).

N3_solved (hidden roles solved by v3) is not measured by the replay (section 3) and is not a coverage row. The
listening sample (`listen.n3_solved_sample`, ANALYSIS-SPEC 4.4: 86 solved of 192 eligible slots over the excerpt
windows, one sample over both frequencies; 49 of 129 on 3205 kHz and 37 of 63 on 6140 kHz **[derived from
`programmes[]`]**) is outside every coverage sum (4.1).

Merged receivers. N1 merges JL1EDU and Edogawa at packet level. A receiver that listens to one site gets at most the
single-site figures (Edogawa alone 20.45 % and 25.98 % of airtime), so the merged N1 is an **upper bound** for a
single-site live receiver; `kcbsd` is designed to merge any number of receivers (roadmap), which is where the merged
figure applies.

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
| other | 4,368 / 4,968 = 87.92 % | 6,482 / 6,915 = 93.74 % |

Inside the music row: ACELP 31,225 / 35,520 = 87.91 %, HQ 77,602 / 88,074 = 88.11 %, TCX20 104,233 / 117,126 =
88.99 %, no word of class other (3205 kHz); ACELP 46,601 / 53,764 = 86.68 %, HQ 135,300 / 149,805 = 90.32 %, TCX20
174,379 / 194,758 = 89.54 %, other 1,080 / 1,093 = 98.81 % (6140 kHz). Music caveat: 17 of 50 (3205 kHz) and 20 of 58
(6140 kHz) music windows qualified. Of class other, 902 (3205 kHz) and 2,170 (6140 kHz) words carry a mode byte
0xE8-0xF7 that the frame policy treats as transform (`other_e8_f7`, ANALYSIS-SPEC 4.3).

Per-class received estimates N1_hat (imputed, all windows): on 3205 kHz ACELP 0.357, HQ 0.377, TCX20 0.333 and
other 0.169, all marked reliable (in the label-class rows, music-HQ-heavy ACELP and HQ and too-few-words ACELP are
marked unreliable, reason bias); on 6140 kHz ACELP, HQ and TCX20 are marked **unreliable (reason: bias)** by the rule
shared with check C11 (section 8.2), so no per-class received figure is quoted for them (other 0.356, reliable).

### 5.3 The music label caveat (verbatim) and what it covers

> Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with at
> least two such windows. Music heard through weaker reception is not in this row; 17 of 50 music windows qualified.

(3205 kHz; on 6140 kHz the same sentence ends "20 of 58 music windows qualified".)

What the numbers in the caveat count (aggregate.json `music_qualified` {n, m}): m (50 or 58) is every non-edge window
with at least one held word whose held words are at least half transform words, whatever its word count; n (17 or 20)
is those of them inside a music programme. The **music row** of 5.2 is wider than n: it covers every window that
carries a music label (at least 2,000 held words, that is words of every held unit whatever its group status,
ANALYSIS-SPEC 4.5(a), and a transform share of at least 0.50), 37 windows on 3205 kHz and 50 on 6140 kHz, of which 17
and 20 are inside programmes. The caveat says "received words", but 3 of the 37 music windows on 3205 kHz and 4 of the
50 on 6140 kHz have fewer than 2,000 words in received (S1 + S2) groups **[derived]**, among them the two HQ-heavy
programme windows at 12:45Z (3205 kHz) and 23:15Z (6140 kHz). The 13 (3205) and 8 (6140) **[derived: 50 - 37 and
58 - 50]** transform-majority windows with fewer than 2,000 held words are labelled too-few-words. The programme rows themselves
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
45 %. Block 3 (night 2026-12-08) was a poor night for reception on both bands: on 3205 kHz 31 of its 38 windows are
too-few-words, and on 6140 kHz JL1EDU alone (1,042 groups) received more than Edogawa alone (342), unlike the totals
of 5.1 (`coverage_<kHz>.json`, `N1_site`; `labels_<kHz>.json`).

## 6. Condition 4: wrong commits; the committer

The TCX20 role-1 `j5..j8` committer shipped **off** (protocol section 5): `N3_committer` is 0 at group level (0/8,325
and 0/11,917 keyed groups; 0/8,083 and 0/11,559 keyed groups with usable role-1 bytes) and at word level (0/32,502 and
0/52,287 committer-eligible role-1 TCX20 words; 0/31,552 and 0/50,728 in M8-usable groups), on 3205 and 6140 kHz. A
solver that ships off needs no wrong-commit bound (protocol section 5; capture plan section 4), so condition 4 holds
**vacuously**: it bounds nothing, because nothing was committed.
The committer bound was not pursued (owner, capture plan section 7 item 5).

## 7. Condition 5: truth, controls, programme rule

`meets_condition_5 = True` on both frequencies (`aggregate.json`, `frequencies.<kHz>.condition_5`), counted per
frequency over measured frequency-blocks only:

| | 3205 kHz | 6140 kHz |
|---|---|---|
| nights | 2 (2026-12-06, 2026-12-08) | 2 (2026-12-06, 2026-12-08) |
| music programmes | 8 (>= 3 required) | 9 |
| TCX-heavy / HQ-heavy | 4 / 1 | 3 / 1 |
| HQ share of transform words (held words of all windows, all group statuses) | 131,948 / 300,405 = 43.92 % | 209,179 / 460,751 = 45.40 % |
| HQ-heavy programme | block 1, 12:40Z, 15 min, HQ share 0.769 | block 3, 23:15Z, 10 min, HQ share 0.679 |
| programmes on night 2026-12-08 | 1 (TCX-heavy, 21:30Z) | 1 (HQ-heavy, 23:15Z) |

Per-programme HQ shares are in `condition_5.hq_share_per_programme`. The HQ-heavy class rests on one programme per
frequency: on 3205 kHz block 1, 12:40Z (N1 208 / 750), on 6140 kHz block 3, 23:15Z (N1 72 / 500), a single 10-minute
programme on a poor night. Truth: role-0-as-hidden runs measured on all six frequency-blocks
(`step7/role0_<block>_<kHz>.json`, X1b), which is the protocol's minimum truth and needs no reference; they hold the
exact and conceal arms at draw 0, with random-fill arms on one file only (section 3). No reference label was used.

## 8. Condition 6: honest label and the section 7 audits

### 8.1 The honest label (text for the documentation; the owner accepted the revision-2 text under D5 and then confirmed this revised text, both on 2026-12-11)

> KCBS-2 music on the M1 live receiver (3 to 5 s playout; D = 4 s): **one word in four (role 0) is exact when the
> group key is right**, inside keyed groups; the other three are concealed for music (TCX20 and HQ), because no hidden
> transform byte is recovered on broadcast and the committer is off. In the registered capture (two Japanese
> receivers merged, two nights, 2026-12-06 and 2026-12-08), complete groups covered 25.36 % of airtime at 3205 kHz and
> 36.00 % at 6140 kHz (one receiver alone: at most 20.45 % and 25.98 %), and 88.71 % and 89.47 % of the received
> groups were keyed, so about 5.6 % and 8.1 % of all broadcast words were role-0 words of keyed groups, exact where
> the group key was right. Over music-labelled windows (37 at 3205 kHz and 50 at 6140 kHz, of which 17 and 20 lie
> inside music programmes), 4,012 / 9,250 = 43.37 % and 6,657 / 12,500 = 53.26 % of the airtime was received and
> 88.51 % and 89.47 % of that was keyed; inside the music programmes alone, 2,067 / 4,250 = 48.64 % and 2,267 / 5,000 =
> 45.34 % was received and 88.00 % and 88.80 % keyed. Music figures cover well-received music only: windows with at
> least 2,000 received words, in programmes with at least two such windows. Music heard through weaker reception is
> not in this row; 17 of 50 music windows qualified at 3205 kHz and 20 of 58 at 6140 kHz (the 50 and 58 count every
> non-edge window whose held words are at least half transform words, whatever its word count; section 5.3). Beside the music
> rows: speech 40 windows, 5,046 / 10,000 = 50.46 % of airtime received, and too-few-words 71 windows, 326 / 17,750 =
> 1.84 %, at 3205 kHz; speech 51 windows, 6,464 / 12,750 = 50.70 %, and too-few-words 47 windows, 199 / 11,750 =
> 1.69 %, at 6140 kHz. The key is not always right: of the accepted groups with usable role-1 bytes (M8 >= 5.0) that the record
> CRC could check (63 % and 70 % of them), 48 of 5,095 (3205 kHz) and 72 of 8,108 (6140 kHz) failed the full 16-byte
> key check in the conservative count (20 and 26 after attribution), all within 4 carousel texts on each frequency;
> of the 242 and 358 accepted groups with M8 < 5.0, 14 of 146 and 27 of 248 CRC-checked groups failed. For one
> recurring carousel slot (8 and 10 of the failing groups) a language-model localisation points at a role-0 key byte,
> so some accepted groups may have had wrong role-0 words (exploratory). No error bound is claimed for the live key
> gate. Everything else is concealed (received but unkeyed groups) or filled by EVS packet-loss concealment (missing
> groups).

Notes on the label:

- Sign-off. The owner accepted the label of revision 2 (commit `bf54d44`) under D5 on 2026-12-11. After that
  acceptance, following verifier findings, revision 3 changed it in five places. None makes a claim stronger, and
  every figure added is elsewhere in this report:
  1. the airtime share: "were exact role-0 words" became "were role-0 words of keyed groups, exact where the group key
     was right";
  2. the music sentence: it drops the lead "Over well-received music only," (the caveat sentence keeps the phrase),
     names the window population (37 and 50 music-labelled windows, 17 and 20 inside programmes), adds the
     programme-window sums of 5.3 and the integer pairs, and explains the 50 and 58 of the caveat;
  3. a new sentence quotes the speech and too-few-words classes beside the music rows; the three music labels
     (TCX-heavy, HQ-heavy, mixed) are not in the label and are given in 5.2;
  4. the key-failure sentence is scoped to accepted groups with M8 >= 5.0, says "full 16-byte key check" and "on each
     frequency", and adds the M8LO failures (14 of 146 and 27 of 248 CRC-checked, of the 242 and 358 accepted M8LO
     groups);
  5. the role-0 sentence: "in a subset of the failures the error is very probably in a role-0 key byte (about 0.12 to
     0.16 % of the checked groups), so a few accepted groups had wrong role-0 words" became "For one recurring
     carousel slot (8 and 10 of the failing groups) a language-model localisation points at a role-0 key byte, so
     some accepted groups may have had wrong role-0 words (exploratory)", because the localisation is a
     language-model diagnostic on one recurring carousel slot (section 8.3).
  The owner confirmed the revised text on 2026-12-11 ("yes, I confirm the label").
- The protocol's wording, "one word in four is exact" (protocol section 6), is kept and qualified. Without the
  condition it is not supported: not every received group is keyed, and the ROLE1 audit found CRC failures among
  accepted groups (section 8.3). "Exact when the group key is right" alone would be
  true by definition and say nothing about how often the key is right, so the observed failure counts stand beside it.
  Amendment A-1 forbids claiming a bound for the live gate; it does not forbid reporting what this capture observed.
- The figure inside keyed groups (one word in four) stands with key coverage beside it (88.71 % and 89.47 % keyed
  given received), as the protocol asks.
- Role-0 share of airtime **[derived]**: N1 x N2 / 4 = 0.2536 x 0.8871 / 4 = 5.62 % (3205 kHz) and 0.3600 x
  0.8947 / 4 = 8.05 % (6140 kHz); the same as the exact slots of X1a over 2,220,000 airtime words (124,875 and
  178,755). It counts role-0 words of all keyed groups, before the key failures above, so it is exact only where the
  group key was right. It is what a listener of the merged receivers gets; "one in four" alone overstates it.
- Merged receivers: a live receiver on one site gets at most the single-site figures (5.1).
- The failure counts are what this capture observed on CRC-checked groups only. CRC-checked groups are probably not
  a random sample of accepted groups (a check needs a complete record), the two frequencies carry largely the same
  failing texts, and the role-0 localisation is exploratory (section 8.3).

### 8.2 Gate, drift and replay checks

- Live accept rule LA (amendment A-2): only the top key candidate may be accepted, after the isolated per-candidate
  role-0 audit and margin5 >= 5.0, with no alternative fallback; `rescue = 0` on every frequency.
- The audit wording fixed by amendment A-1 (ANALYSIS-SPEC 3.6, quoted verbatim):
  > Outputs say isolated per-candidate role-0 audit. The 0.17 percent bound of protocol 7 (0 errors in 1,782 labelled
  > sealed-TEST groups) was measured with the batch harness (shared decoder state, alternative-candidate fallback,
  > neighbour pass); the live gate is a different decision function; on 757 development groups it differs on 1; no
  > bound is claimed for the live gate until a registered capture measures its own error rate.

  Three further statements go with it (ANALYSIS-SPEC 3.6): the 1,782 labelled groups are not stratified by family
  (speech versus transform), so the bound is not a transform-group bound; "the text model was trained on general
  Korean text plus the two DEV captures; overlap with the 1,782 sealed-TEST groups is not verified"; and 44406886 is
  the group behind the one wrong reference label of `examples/dec05/reflabel`: that the label was right and the batch
  key wrong is probable, not CRC-proven, and the published 885 of 886 stays until rescored by whoever holds the sealed
  data.
- Drift (C7, rules F1 to F3): no F1 (accept rate) or F2 (strong-margin share) flag on any frequency-block. **F3 (margin
  shape) flagged** 8 windows on each frequency (3205 kHz: 5 in block 1, 3 in block 2; 6140 kHz: 6 in block 1, 2 in
  block 2; whole-block rows included), none in block 3. The frozen reading: F3 means the margin distribution moved
  against the Dec-4 reference without the accept rate moving; "None of them says a wrong key was accepted." The
  pooled accept rate of each frequency-block, with its 99.9 % interval, is in the table of section 5.4. One drift
  window (block 1, 3205 kHz, 10:00Z: F1 p = 0.0003, accept rate 0.877) and three whole-block rows reach p < 0.001
  without the effect floor of 0.05, so none is a flag: block 1 at 3205 kHz (F1 p = 6.4e-7, rate 0.882; F2 p = 0.0006,
  share 0.232), block 1 at 6140 kHz (F1 p = 2.6e-8, rate 0.881; F2 p = 4.5e-6, share 0.228) and block 3 at 6140 kHz
  (F1 p = 0.0002, rate 0.930) (`analysis/<block>/drift_<kHz>.json`, `tests`). The thresholds were not tuned on Dec-4:
  ACCEPT_MARGIN = 5.0 was frozen on 2026-12-02 (`docs/gap-strategy-2026-12-05.md`) and is reused as M8_MIN; REF_HIST5
  is only the Dec-4 reference histogram for F3. They were never checked on a margin distribution of this shape, so
  every bound in this report is for this capture only.
- C1 (counter clock, structural): PASS on all six frequency-blocks.
- C9 (causal replay against the unmodified frozen batch path, run on block 1, the first block of each frequency):
  accept-set differences 32 of 6,898 complete groups (0.46 %) on 3205 kHz and 31 of 8,034 (0.39 %) on 6140 kHz
  (tolerance 1.0 %); `ks[0..10]` differences 0 of 6,073 and 0 of 7,074 both-accepted groups (tolerance 0.5 %);
  float32/float64 margin differences 0 and 0. Within every tolerance. The differences do not come from time
  admission (no late group, C2); they are groups accepted by one path only (batch only 24 and 28, replay only 8 and 3),
  as expected from the different context and the live accept rule LA (amendment A-2). Blocks 2 and 3: not applicable
  by design (`c9_not_requested`).
- C5 (timing-pass integrity): status FAIL on all six frequency-blocks. Every failing cell fails the same sub-check,
  `E0_not_below_10_percent` (the first timing record of the cell lies later than 10 % of the cell, as when the
  cell starts in a fade or an outage); such a cell's timing pass is voided (`void_E`) and its units are timed by
  arrival tier A3. Voided cells: 11 and 12 (block 1), 3 and 6 (block 2), 10 and 16 (block 3) on 3205 and 6140 kHz,
  24 cells on 3205 kHz and 34 on 6140 kHz [derived]. The spot checks pass (`failed_pairs = []`) and no block-level void occurred
  (`void_E_block = false`). By the frozen rule (ANALYSIS-SPEC check C5) a failed sanity condition voids the timing
  pass of that cell only, which then falls to arrival tier A3; only a failed spot check would void a whole block. The
  FAIL status is the frozen per-cell rule at work (the E[0] condition, meant to catch a probe-seek mis-parse, also
  trips on cells that start in a fade or an outage), not an invalid block.
- C11 (class-mix bias): FAIL on both frequencies in the aggregate (13 failing per-class estimates in 7 rows on 3205 kHz, 3 in label rows and
  10 in programme rows; 23 in 11 rows on 6140 kHz, among them the totals and the music row **[derived: entries of
  `c11_bias.failing`]**); its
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
| M8LO (counts only, no bound): CRC-checked / failing F_cons | 146 / 14 | 248 / 27 |
| CRC-checked (n_crc), coverage | 5,095, 63.04 % | 8,108, 70.15 % |
| CRC-verified V | 5,047 | 8,036 |
| failing, conservative F_cons (W + U + Uc) / adjudicated F | 48 (12 + 8 + 28) / 20 | 72 (17 + 9 + 46) / 26 |
| distinct texts holding the failures | 4 | 4 |
| bound H_g (conservative) / A_g (adjudicated) | 1.20 % / 0.58 % | 1.08 % / 0.45 % |
| cluster-level sensitivity H_c over texts | 3.97 % over 228 | 3.63 % over 250 |
| tier | partial (coverage below 0.80) | partial |
| planted-error control | passed: 48 of 60 flagged, 0 left V or D | passed: 52 of 60, 0 left V or D |
| Tier C codec gate P1 (diagnostic) | ACELP 9 of 2,807, TCX20 0 of 1,801: supported | ACELP 11 of 3,655, TCX20 9 of 3,413: supported |
| music subset T8b (inside programmes) / T8 (music windows): F_cons of n_crc, H_g | 9 of 1,117, 1.41 % / 18 of 2,116, 1.26 % | 16 of 1,280, 1.90 % / 36 of 4,178, 1.14 % |
| T11 role-0 transform codec gate | 0 flagged of 4,209 M8HI groups tested (zero by construction, D3-7); `audit_failed` row: 326 groups, all with flagged frames (ACELP 344, HQ 445, TCX20 646) | 0 of 6,820 (by construction); `audit_failed`: 474 groups, all flagged (ACELP 369, HQ 678, TCX20 1,091) |
| read-out | **RR1 (F_ge_1)** | **RR1 (F_ge_1)** |

Where the W failures sit [derived from the T2 localisation table; diagnostic, not a registered statistic]: of the 12
W groups in M8HI on 3205 kHz, 8 have their single plausible CRC-valid repair in key byte 0 and 4 in bytes 12-13; on
6140 kHz 10 of 17 in byte 0 and 7 in bytes 12-13. Byte 0 is a role-0 key byte, covered by the margin and by the
role-0 audit (protocol section 7: the margin covers bytes 0-11, the role-0 audit sees `ks[0..10]`), and it masks the
first masked byte of every role-0 word. A W group whose only plausible repair is in byte 0 may therefore have carried
a wrong role-0 key byte that passed both the margin and the isolated role-0 audit. This is exploratory, for two
reasons. W status uses the language model (ROLE1-TRUTH-SPEC 3.7 and D1: localisation is diagnostic), so it is not a
CRC proof. And the byte-0 W groups are one carousel slot recurring, not independent groups: their counters are
multiples of 793 apart (44510897 + k x 793: 44510897, 44511690, 44512483, ...) and they share one repair signature
(gain 3.610) on both frequencies. The audit itself settles nothing either way: every byte-0 W recurrence was accepted, so
it passed the isolated role-0 audit (rule LA; hence the zero of D3-7), and no recurrence of the slot is among the 326 and 474
audit-failed groups **[derived from the `choice -1` lists of `role1_report_<kHz>.txt`]**. Feasibility on development
data (not evidence for this capture): a wrong byte 0 was flagged on a TCX20 or HQ role-0 frame in 85.31 % of the
1,218 development M8HI V groups holding such a frame (ROLE1-TRUTH-SPEC 7.5); whether these recurrences hold a TCX20
or HQ role-0 word is not in the committed outputs. In numbers [derived]: 8 of 5,095 CRC-checked M8HI groups (0.16 %)
on 3205 kHz and 10 of 8,108 (0.13 %, rounded up as D11) on 6140 kHz, recurrences of one slot. The bytes-12-13 W
groups share another signature (gain -5.809); failures in bytes 12-15 are outside the role-0 audit's scope. This is
the reason for the wording of the label in 8.1. No role-0 error bound is claimed here (amendment A-1).

Reading the audit.

- RR1 fired on its first clause, F >= 1 (20 and 26 adjudicated failures), not on the group-level bound (1.20 % and
  1.08 %, both below 2.00 %); the "n_crc <= 148" clause of the sentence is fixed template text. Percentages in the
  ROLE1 sentences are rounded up (ROLE1-TRUTH-SPEC D11).
- Lead with the conservative counts and the text-level figures. The failures sit in 4 texts, so the group-level
  bounds, which count repeats of a text as separate trials, are optimistic; the cluster-level figures (3.97 % over
  228 texts and 3.63 % over 250) are the less optimistic reading, and both are above 2 %, though the cluster-level
  line does not enter the RR rule (ROLE1-TRUTH-SPEC 6.9). Adjudicated counts (F, A_g) rest on the language-model
  attribution (pre-registered: PLAUS = -10 was fixed from development data before any registered data,
  ROLE1-TRUTH-SPEC 3.7) and are secondary.
- Largely the same texts on both frequencies: 12 of the 18 W groups on 3205 kHz and 12 of the 34 on 6140 kHz (8 of
  12 and 8 of 17 in M8HI) share a group counter and repair signature with a W group on the other frequency, and three
  of the five repair signatures occur on both **[derived from the T2 tables]**, so the two frequencies are not two
  independent findings. Cluster ids are not in the committed outputs, so that the 4 failing
  texts are the same 4 on both frequencies is not shown (T10 shows a 3205 kHz failure on night 2026-12-08 with none
  on 6140 kHz that night).
- A possible false negative of the role-0 audit (exploratory): every accepted group passed the isolated role-0
  audit (rule LA), so all 48 and 72 CRC failures had passed it, but the record CRC tests all 16 key bytes while the
  audit sees `ks[0..10]`; only the W groups whose single plausible repair lies in byte 0 (8 and 10, one recurring
  slot) point at a byte the audit checks. This localisation was looked at after the data were seen, and U, Uc and
  unlocalised failures could hold role-0 byte errors too.
- Bounds cover CRC-checked groups only (63.04 % and 70.15 % of accepted M8HI groups), which are probably not a random
  sample of accepted groups, since a check needs a complete record.
- Solved role-2/3 slots inside music, the other place where shipped can differ from conceal-only: their wrong rate
  is **not measured** on this capture. The replay does not run the hidden-role solver (section 3) and the
  role-0-as-hidden truth holds the exact and conceal arms at draw 0 (random-fill arms on one file only); the solved slots occur only in the listening renders
  (86 solved of 192 eligible slots in the sample).

## 9. Deviations and limitations

1. Condition 2, conceal-only half NOT_MEASURED (section 4.3); M1 not met on this capture.
2. Inter-sitting break of at most 63 s instead of at least 1 h (section 4.5): a procedure step (LISTEN-SESSION-SPEC
   9.6 step 6), not a validity gate (the scorer's status rules, 11.1 and 11.2, do not test it); recorded only in a
   commit message and here; no replication is claimed. The sittings took about 5 minutes each, on a laptop speaker.
3. One informed listener; never blind (amendment A-7). The arm and position of each clip were hidden per trial.
   Older documents (the protocol section 6, the capture plan and the 2026-12-11 brief) still say "blind"; A-7
   overrides them for every report sentence.
4. The listen covers 6 of 17 programmes, all from block 1 on night 2026-12-06: no second-night and no 6140 kHz
   HQ-heavy music was heard, and the estimator-alone result is not generalised beyond the programmes heard. Condition
   5's breadth (two nights, TCX-heavy and HQ-heavy) is a property of the truth set, not of the listen. Two pairs of
   programmes cover the same clock times on the two frequencies, so the 20 excerpts are not 20 independent moments.
   Validity gates G1 and G3 passed exactly at their thresholds.
5. ROLE1 RR1 on both frequencies; tier partial; the failures sit in 4 texts on each frequency. 12 of the 18 W groups
   on 3205 kHz and 12 of the 34 on 6140 kHz (8 of 12 and 8 of 17 in M8HI) share a counter and repair signature with
   a W group on the other frequency, and three of the five repair signatures occur on both, so the two frequencies are
   not independent findings (section 8.3) **[derived from the T2 tables]**.
6. Music rows are well-received music only (label caveat); the music row and the caveat count different window sets,
   and the caveat's "received words" are held words (section 5.3). The HQ-heavy class rests on one programme per
   frequency (3205 kHz: block 1, 12:40Z; 6140 kHz: block 3, 23:15Z, N1 72 / 500).
7. C11 bias: some per-class N1_hat estimates are unreliable on both frequencies (13 failing estimates in 7 rows on
   3205 kHz, all in label and programme rows; 23 in 11 rows on 6140 kHz, including the totals and the music row)
   **[derived: entries of `c11_bias.failing`]**.
8. F3 drift flags on blocks 1 and 2: the margin distribution differs from the Dec-4 reference histogram (REF_HIST5)
   without the accept rate moving. The thresholds were frozen before Dec-4 (ACCEPT_MARGIN = 5.0 on 2026-12-02,
   reused as M8_MIN) and never checked on a distribution of this shape; every bound in this report is for this
   capture only.
9. Block 3: two open cells read by the registered replay are not on the data branch (section 2; D4).
10. The 0.17 % bound of protocol 7 was measured with the batch harness (shared decoder state, alternative-candidate
    fallback, neighbour pass) and is not claimed for the live gate, a different decision function (amendment A-1;
    full wording in 8.2).
11. Some accepted keys were wrong (M8HI conservative: 48 and 72 CRC failures; M8LO: 14 and 27). For one recurring
    carousel slot the language-model localisation points at role-0 key byte 0, a possible false negative of the
    isolated role-0 audit (exploratory, section 8.3). The label is qualified accordingly (8.1).
12. Merged two-receiver coverage is an upper bound for a single-site receiver (5.1).
13. "Late groups 0" (`N1_late`) was measured in the offline causal replay of the recorded cells, not live; the
    receivers lagged the counter clock by 5.2 to 6.2 s against 3.7 s on Dec-4 (C1 INFO, section 2).
14. The replay does not run the hidden-role solver (section 3): no solved slot occurs in X1a, and the wrong rate of
    solved role-2/3 slots inside music is not measured. X1b holds the exact and conceal arms at draw 0 (random-fill
    arms on one file only, no erasure sweep); X1c is not measured.
15. Reproducibility: the per-slot decision files of the replay (`work/m1-out/step7`, named in
    `condition1_counter.json` without a hash) and the ROLE1 status CSVs (sha256 pinned in `role1_manifest.json`) are
    not committed, so the counts cannot be re-derived from the repository
    without restoring the data and re-running; the `ci95_label` field of ANALYSIS-SPEC 8.6 item 4 is absent from the
    outputs (this report adds the independence caveat in words); the ROLE1 reports still carry the drafting-era
    phrase "pending decision R9" and "pending decision R11" although both were decided.
16. Order of work: all three blocks were recorded before the Stage 2 freeze commit `dba4e55` and analysed after it, as
    capture plan section 9 allows once the programme rule and D are committed (they were). The Stage 3 outputs were
    committed after the listening scoring, with each block's `report.json` hash pinned before it (section 4.4).
17. The label qualifies the frozen wording "one word in four is exact" (protocol section 6; capture plan section 1,
    row 6, whose pass rule is the text review) as "exact when the group key is right", because not every received
    group is keyed and the ROLE1 audit observed wrong keys; the owner accepted this wording under D5 (section 8.1).

## 10. Decisions for the owner

Each item gives the options and a recommendation. **The owner answered on 2026-12-11: "I'll take your
recommandations"** (after accepting the licence recommendation of D6 earlier the same day); the record is
[`owner-decisions-2026-12-11.md`](owner-decisions-2026-12-11.md). Each item below states what was decided. The
decisions dispose of this capture's result and set the route; none re-reads the registered data, and the
amendments they call for are drafted, frozen and committed before any new registered block.

**D1. How M1 is recorded, and how to go on.** DECIDED: D1a (a); D1b (i) for the music path, with (iii) now.
Conditions 1 and 5 hold, condition 3's numbers are read by the owner as met, 4 holds vacuously, 6 holds on the owner's
sign-off of the label (D5: revision 2 accepted, revised wording confirmed); condition 2 is NOT_MEASURED: estimator-alone half PASS in 6 of 6 programmes (single listener, aware
of the hypotheses; not a blind test), conceal-only half not tested (section 4.3).

D1a, the record. Options:

- (a) *M1 not met on this capture* (recommended; **DECIDED**). Record text: "M1 not met. Conditions 1, 3, 5 met; 4 met vacuously
  (committer off); 6 met (label signed off, section 8.1); condition 2: estimator-alone half PASS (single listener,
  aware of the hypotheses; not a blind test; 6 of 6 programmes, 20 of 20 excerpts, all from night 2026-12-06), and
  conceal-only half NOT_MEASURED (0 informative of N_C_MIN = 20; no programme had the 3 excerpts with at least 12
  fill slots that a conceal-only trial needs: fill slots per programme 0, 0, 1, 26, 30, 35). Music figures cover
  well-received music only; 17 of 50 (3205 kHz) and 20 of 58 (6140 kHz) music windows qualified." (The sign-off
  covered the revision-2 label, commit `bf54d44`; the owner then confirmed the revised wording now in section 8.1,
  D5.) This is what
  amendment A-3 and LISTEN-SESSION-SPEC 11.6 say: NOT_MEASURED is a reporting outcome, not a pass.
- (b) *M1 met with one stated exception* (not recommended). It reads an unmeasured half as satisfied after the data
  were seen; "tie = pass" covers listened ties, not comparisons that were never made. The adviser consult reached the
  same view.

D1b, the route to a measured condition 2 (any choice is a new registration; none re-reads this capture):

- (i) *Make shipped identical to conceal-only inside music by construction* (recommended): a numbered amendment that
  turns role-1 fill **and** solved role-2/3 slots off inside music, with a live-computable definition of "inside
  music" (for example from the codec modes of the role-0 words of neighbouring groups) frozen before use. Then
  "never worse than conceal-only" holds by identity on music, which is stronger than any listening result, and the
  conceal-only half is null by construction. Under the frozen text a wholly identical conceal-only half is never a
  PASS (LISTEN-SESSION-SPEC OQ9; 6.8, 11.6): the session line would read NOT_MEASURED (0 informative of 20) on every
  capture. Route (i) therefore also needs a second numbered amendment, to protocol section 2 and LISTEN-SESSION-SPEC
  6.8, 11.6 and OQ9, frozen before use, that lets the shipped-equals-conceal-only identity inside music stand for the
  conceal-only half; that amendment is a further departure from frozen text, decided after this capture was seen,
  and applies only to new registrations. It needs a fresh registered capture and
  either a re-listen of the estimator-alone half or a pre-stated argument that the listened arm changed by at most N
  slots per programme. Cost: speech inside music loses role-1 fill and solved slots; the amendment and the new
  registration take a capture night and a listening session. It also removes, inside music, the very slots that the
  ROLE1 audit did not support (D2).
- (ii) *Keep the policy and pre-register a listening design that can measure the half*: excerpts chosen where the
  arms differ, pooled across programmes rather than per programme. First count, without listening, whether enough
  windows reach 12 differing slots; that needs the per-slot decision files, which are not in the repository (D4,
  section 9). If too few do, (ii) is dead and (i) is the route. Cost: a new listening spec and amendment, a new
  capture or restored data, and a session.
- (iii) *Leave the music path at "M1 not met"* and go on with the codec-free and key-free upstream preparation,
  which by the roadmap does not wait for M1 (only the music path does). This can run alongside (i) or (ii).

Recommended and **DECIDED**: D1a (a); D1b (i) for the music path, with (iii) now. The two amendments of (i) are
drafted later, before any new registered capture; capture and listening blocks need the owner's approval.

**D2. ROLE1 RR1 (F_ge_1) on both frequencies.** DECIDED: (a). The audit does not support default-on role-1 fill; by contract C-8 the
policy row stays unchanged until the owner amends it.

- (a) *Keep the row unchanged for this registration* (recommended). The listened shipped arm played fill; changing
  the policy now would make the registered result describe a policy that no longer exists. Print both RR1 sentences
  wherever the policy is documented and do not describe role-1 fill as "supported" anywhere. Change the fill rule
  only through a new numbered amendment and a fresh registered audit. Cost: the shipped receiver keeps playing role-1
  fill in M8-usable groups, with 48 and 72 failing groups of 5,095 and 8,108 CRC-checked ones in the conservative
  count (one-sided 95 % bound 1.20 % / 1.08 % over CRC-checked groups only, audit coverage 63.04 % / 70.15 % of
  accepted M8HI; repeats of 228 / 250 carousel texts counted as separate trials, cluster-level 3.97 % / 3.63 %;
  dictionary-only (D) 29.83 % / 22.95 % and Uc 0.39 % / 0.44 % of audited; tier partial).
- Going forward, in order of preference: (1) fill and solved slots off inside music, as D1b (i); (2) outside music,
  restrict role-1 fill to CRC-verified groups (status V), but only if the record CRC is known before the 4 s playout
  deadline; this needs checking, and 30 to 37 % **[derived: 100 % minus coverage 70.15 % / 63.04 %]** of accepted
  M8HI groups were never CRC-checked in this capture;
  (3) role-1 fill off by default, at a cost in speech intelligibility. Not recommended: a blocklist of the 4 failing
  texts, which would fit the gate to the failures seen.

**D3. The break of at most 63 s between sittings.** DECIDED: (a).

- (a) *The VALID session stands with the deviation recorded, and no replication is claimed* (recommended): the
  scorer, which has no check on the break, scored it VALID under 11.1 and 11.2; the one-hour break is a procedure
  step, not a validity gate; the report counts 20 excerpts, 20 of 20 (single listener, aware of the hypotheses), from
  one sitting-equivalent (section 4.5).
- (b) *Run a second session (attempt 2)*: new SALT, new excerpts (every window of attempt 1 and within MIN_SEP of one
  excluded), the validity panel of 5.3 labelled memory-assisted, `follow_up_reason` committed to `custody.json` first,
  and a break of at least 1 h. The frozen text (9.7 item 3, 11.8) provides the one follow-up after a FAIL, DISCARD or
  INCOMPLETE session, so using it after a VALID session with no FAIL is outside the frozen text: it would need a
  numbered amendment to LISTEN-SESSION-SPEC 9.7 item 3, committed before phase select, not only an owner decision. It is reported beside session 1, never replacing it, and cannot change session 1's `CONDITION2_LISTEN`
  (11.8 item 2, 9.7 item 5), so it does not remove the deviation. It would very probably re-test only the
  estimator-alone half (section 4.3), and it spends the single follow-up that the amended policy of D1b may need.

**D4. Block 3's two open cells.** DECIDED: (a), if the files still exist; the push needs its own go-ahead naming the
branch and size. The registered block-3 replay read all 124 cells of the committed manifest
(`13137c8`), the two stderr-polluted JL1EDU cells (`jl1edu-6140-20261208T204635Z`, 34.2 s, and
`jl1edu-3205-20261208T205523Z`, 34.7 s) as `no_receipt` cells; the data branch `data-dec08-m1-block3` (head
`a1b97224`) holds only the 122 staged cells, so block 3 cannot be replayed byte for byte from the branch. Their
files were on the machine that recorded block 3; this container does not have them. Options: (a) if the owner still
has `work/m1-blocks/20261208T204500Z/` with those two cells, stage them with their raw receipt bytes unchanged (`pack_block.py` classes them as open, so this needs a manual
stage or a packer option; stripping the stderr lines, the record's own option, would break the sha256 the manifest
pins) and push them as one fast-forward commit to `data-dec08-m1-block3` (about 13 MB of WAV
before FLAC; needs the owner's go-ahead for the push) (recommended); (b) record the gap in the block record and leave
the branch as it is. Related: the per-slot decision files of the replay (`work/m1-out/step7`, named in `condition1_counter.json` without a
hash) and the ROLE1 status CSVs (sha256 pinned in `role1_manifest.json`) were not committed either; if the owner still has `work/m1-out/`,
the same go-ahead could cover adding them to a data branch, which would let D1b (ii) be counted without a re-run.

**D5. The honest label.** DECIDED: signed off (the revision-2 text, commit `bf54d44`), and the revised text
confirmed later the same day. The text of section 8.1 as revised (see the notes there): "one word in four (role 0) is exact when the
group key is right", with the figure inside keyed groups, the key coverage, the role-0 share of airtime (about 5.6 %
and 8.1 %, exact where the group key was right) and the key failures the ROLE1 audit observed beside it. The
protocol's unconditional "one word in four is exact" is not used (section 9 item 17). Condition 6 is met on that
acceptance. Revision 3 changed the label in five places after the acceptance, none stronger and no figure new to this
report (section 8.1, notes); the owner confirmed the revised text on 2026-12-11 ("yes, I confirm the label"), so
condition 6 is met on the text now in section 8.1.

**D6. Shared-core licence and clean room.** **Licence DECIDED (owner, 2026-12-11; record in
[`owner-decisions-2026-12-11.md`](owner-decisions-2026-12-11.md)):** `libkcbs-core`, `libkcbs-keys` and `kcbsd` are
new files under **GPL-2.0-or-later**; the EVS plug-in wrapper (the one file that links against 3GPP EVS, built by the
user) and the KCBX wire-format header and spec are **MIT**; the existing research code stays GPL-3.0-only for now.
GPL-2.0-or-later fits every host on the list (Dream, KiwiSDR's Dream copy, DecDRM, SDRangel, and OpenWebRX+ behind a
pipe); MIT at the two boundaries removes the need for a GPL linking exception for EVS and lets any program speak KCBX.
Also DECIDED (owner, 2026-12-11): `scripts/group_text_keys.py` (written in this repository; judged clean of
KoryoFront derivation by the desk study of 2026-12-05, `upstream-koryofront-licence-2026-12-05.md`: self-contained,
later than the KoryoFront snapshot, no KoryoFront attribution) is additionally offered under GPL-2.0-or-later through a separate
notice file, without touching the frozen, hash-pinned file.

Clean room (recommended, unchanged): leave out `contrib/kcbsdrm` (martynw, GPL-3.0) and anything derived from
KoryoFront (no licence; 26 of its scripts are byte-identical in `scripts/` and 20 modified, a separate clean-up
item); and make the clean room two-person this time: one agent writes an interface and format spec from this
repository's own documents and black-box behaviour, and a fresh agent that has never read the fenced sources
implements from that spec only. No agent on our side reads the `core/*.cpp` or embedded data headers of
PWxDev/kcbs2-drm-player either, since they mix KoryoFront, martynw and our lineage. Earlier flag (owner decisions
2026-12-06 section 5): the existing clean-room core was specified and implemented by the same agent. Whether that is
legally sufficient is the owner's call; this is not legal advice. Licences of model weights (the Korean key model
from CC BY-SA text; speech models trained on non-commercial data) are separate decisions and are not settled by the
code licence. EVS and FDK-AAC stay out of everything we distribute.

**D7. First upstream contributions codec-free and key-free?** DECIDED: yes. Recommended: yes (recognition notice, station-list fix,
frame and unit export, salvage); the key layer is offered as a separate build switch only after a maintainer says
yes; no EVS code anywhere upstream.

**D8. Contacting maintainers.** DECIDED as recommended. Recommended: no contact until `libkcbs-core` and `kcbsd` exist and are tested in this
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
