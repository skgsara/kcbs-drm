# TCX20 value study: what exact TCX20 bytes buy in A1's steady-state harness, and what the j9/j10 fill costs

> **Verified 2026-11-30, verdict: partly.** Corrections are in [`verify/report.md`](verify/report.md) and [`verify/README.md`](verify/README.md).
>
> - The comparison with HQ mixes modes. HQ's fill costs 1–4% of its gain at frame level and 3–8% under whole-role output; TCX20's j10 fill costs 20% and 16%. TCX20's cost is about 5–20× HQ's at frame level and 2–6× under whole-role output. HQ's fill is cheaper mainly because a wrong j10 does little damage in HQ frames: even a fully random HQ j10 costs 3–5% of the frame-level gain. A wrong HQ j10 byte on a whole role costs 8–14%.
> - "Random j9 costs 59%" is the condition where j9 and j10 are both random. On top of a random j10, a random j9 adds about 40% of the gain; a gate-passing j9, where the gate leaves one, adds about 3.5%.
> - "21–27% on escape-LSB-heavy content" rests on one source (vibeace). In the Q4 units, escape-LSB share does not order the streams: vibeace sits at the syn-dev median, nov27 (10%) is highest, and the 3205 capture (60%) is inside the syn-dev range. The within-frame effect (2.0–2.8× damage where j10 changes |x|) is confirmed in each of the 7 streams tested (of 12). brahms, which was not tested, has about one changed frame per draw, so "every stream" is not shown.
> - D4a's "< 100%" criterion is a weak test of the transfer, since the values are 6–21%.
> - With a denser calibration (60/65/70% points added), conceal rises to 66.9% and the median gain to 55.1 points, inside the disclosed "coarse above 50%" limit. The j10 cost shares barely move (19.2% / 16.1%).
> - **Sealed-data breach, metadata only, disclosed by the study.** One `find work/a3h work/handoff-check examples scripts contrib -newer protocol.md -type f` walk stat-ed every file under `contrib/` and `examples/`, including the TEST captures and keys, the March transfer dump(s), and any syn-test or other sealed file under `examples/`. The rules forbid stat-ing sealed data. No content was opened, read or hashed, and the walk printed nothing.

**Status:** development measurement under A1's steady-state harness, 2026-11-30. Not a registered A1 re-run, not held-out.
Directory `work/a3h2/tcx20-value/` (untracked; no tracked file edited, nothing committed). The protocol, decision rules and
thresholds were fixed in [protocol.md](protocol.md) before any evaluation decode; no amendment was needed. Every number below
is copied from a JSON receipt in `results/` (the tables are printed by `scripts/tables.py`).

## Bottom line

All commits below are ORACLE exact bytes with zero false accepts. Medians are over the 9 evaluation sources; brackets are 95% CIs.

1. **Exact TCX20 commits have large value on these sources (D1: yes, CI above zero in 9/9).** With concealment for every
   uncommitted hidden-role frame, committing every hidden-role TCX20 frame cuts equivalent erasure (LSD below 8 kHz) from
   about 64% by a median **52.6 points**: 48.9–58.3 in the eight TCX20-heavy sources, **27.0 [20.6, 33.9] in `nov27-programme`**.
   Whole-role output for TCX-eligible roles gains a median 63.1 points, leaving 0.0–5.0% in those eight sources and 28.0%
   [16.5, 40.6] in `nov27`. **Composition caveat:** TCX20 is 74–91% of hidden-role frames in eight sources (81.6% pooled)
   but about a third on the broadcast. Only `nov27` (42% TCX20, 56% HQ) has a broadcast-like mix, so the gain on broadcast
   is not measured here.
2. **Role 1 alone (A3.1-T's first scope) buys a median 12.3 points** at frame level (7.7–14.7) and 15.2 with whole-role
   output, and never reaches A1's 25% line (frame level 50.2–57.6%, whole role 47.8–55.2%).
3. **The j10 fill is not cheap for TCX20 (D2: "costly but positive" for every fill).** A wrong j10 gives back a median **20%
   of the frame-level gain** (10.4 points; 18–27% per source), 16% under whole-role output and 14% for role 1 alone. The fill
   still keeps most of the gain (CI above zero in 9/9). A gate-passing j10 costs the same as a random one: the exact gate
   never pins j10 (0 of 1,404 role-groups; 95% upper bound 0.26%) and passes 98.6% of random values. For HQ the
   comparable fill cost was 1–4% (`work/a3h/a1-value` verifier). **j9:** the gate pins j9 in 68% of role-groups. Filling it
   where the gate leaves it open brings the cost to 22% of the gain. A random j9 without the gate costs 59%.
4. **25% line (D3).** Frame-level TCX20 commits reach it in 8/9 sources on LSD (CI upper bound below 25% in all 8), but not
   in `nov27` (38.3% [30.9, 45.6]). With the j10 fill, 7/9 reach it by point estimate (6 on LSD). Whole-role output with the
   j10 fill: 8/9 robustly on LSD (median 12.5%), `nov27` 33.1% [22.6, 43.8]. `nov27` reaches it only with TCX20 and HQ
   commits together: 1.3% [0.5, 2.5] at frame level, 2.8% [0.2, 7.0] whole-role. ESR agrees (tables below).
5. **Broadcast-like j10 (Q4).**
   - **A1's "guess acceptable" tier for TCX20 j10 transfers (D4a)**, on both DEV captures and both metrics. On role 0, a wrong j10
     costs as much as concealing **21.1% [20.1, 22.0]** of the role-0 TCX20 frames in the 3205 kHz capture, and 6.2% (poorly
     resolved) in the 6140 kHz capture. The syn-dev median is 16.7% (range 13.0–32.4).
   - **The registered magnitude rule (D4b) does not show a larger broadcast cost:** "mixed" on LSD, "within range" on ESR.
   - **The mechanism is visible, though.** In every stream, frames whose escape LSBs fall in j10 take about twice the j10 damage
     (5.5–6.3 against 2.8–3.2 dB). They are 59% of the 3205 capture's role-0 TCX20 frames, against 3% at 6140 and 0.2–10%
     in most syn-dev sources.
   - **The one broadcast-like syn-dev source, `vibeace`** (50% escape-LSB share), shows the cost in the harness. There the j10 fill
     gives back 27% of the frame-level gain and 21% under whole-role output, against medians of 20% and 16%.
6. **Decision.**
   - **TCX20 recovery is worth building, once its false-accept rate is near zero.** That rate is not priced here.
   - **Output whole roles, conceal the rest of the hidden-role music frames, and gate-check j9 rather than guess it.**
   - **j10 is the costliest byte left.** A fill gives back about a fifth of the TCX20 gain, and 21–27% in the one escape-LSB-heavy
     syn-dev source (`vibeace`). The 3205 capture's per-frame damage suggests broadcast content of that kind behaves similarly. Any evidence that can resolve j10 (or its sign bits) is worth more for TCX20 than for HQ.

## Question

Plan step 2 of the [handoff review](../../../docs/handoff-review-2026-11-30.md#next-steps) asks what A3.1-T (TCX20 role
recovery) would buy "in A1's harness, including the j9/j10 fill, on content where j10 carries escape LSBs, as broadcast
does". This study prices it the way `work/a3h/a1-value` priced HQ recovery:

- **Q1.** How much equivalent erasure do exact TCX20 hidden-role frames remove, against the same policy without the commits
  (concealment for every uncommitted hidden-role frame; not role-1 donor fill, which A1 found worse for music)?
- **Q2.** What does filling j10, or j9 and j10, with a wrong value cost instead of resolving them?
- **Q3.** Does any condition reach A1's 25% line, on which metric, with what interval?
- **Q4.** A1 rated TCX20 j10 "guess acceptable" (median 2.15 equivalent erased role frames of 15). The TCX20 verifier found
  that j10 changes decoded magnitudes through escape LSBs on 47% of DEV broadcast role-0 frames against 6% of syn-dev music.
  Does the rating, and the j10 cost, transfer to broadcast?

## Method

**Harness.** A1's steady-state design, imported from [steady.py](../../../examples/nov30/byte-sensitivity/steady.py) and not
modified (`strategy_frames` for `conceal` and the erasure calibration with A1's own seeds, `decode`, `metrics`). Whole streams
are decoded from reset by stock `EVS_dec -q 32`. Every group is in the receiver's knowledge state (role 0 exact, role 1
j0..j4 exact, role 3 j10 clear). Each hidden-role frame is exact, filled (a wrong XOR on payload byte 27 = j9 and/or 30 = j10)
or erased. Damage is measured against the clean decode and expressed as A1's equivalent i.i.d. frame-erasure rate (mean
calibration curve over A1's three seeds, monotone envelope, linear interpolation, "> 75%" beyond the last level). Primary
metric LSD below 8 kHz (A1's music metric); ESR is secondary (A1's 25% line is "ESR or LSD"); LSD above 8 kHz is in the JSON.

**Data, split by source** ([protocol.md](protocol.md)):
- tuning (pipeline development and pilot only, reported separately): `wjs-01-happy-country`;
- evaluation (9 sources): A1's five music sources (`librosa-brahms`, `librosa-fishin`, `librosa-vibeace`, `nov27-programme`,
  `wangjaesan-02-seashore`) and `wjs-04-merry-laughter`, `wjs-07-wellside`, `wjs-10-return-voyage`, `wjs-13-cuckoos`
  (syn-dev streams in `work/phase1/streams`, stock-encoder encodes; 714 complete groups, 42,840 frames, 32,130 hidden-role frames);
- broadcast, Q4 only: the two DEV captures (below), role 0 only.

**Frame classes (blind, from the clear mode byte).** TCX20 = mode 0xFC–0xFF; HQ = 0xF8–0xFB. TCX eligibility ("K5", the
A3.1-T scope): at least 5 cycles in which the role-r frame and the same-cycle role r−1 frame are both TCX20 (the L2
continuity test's pairing rule). HQ eligibility (A3.H scope): at least 5 0xF8 frames in the role, as in `a1-value`.

**Wrong values** (`scripts/plan.py`; every other byte true, an oracle base). Per (draw, group, role), 5 draws:
- *random*: a uniform nonzero XOR (j10 on roles 1–2, since role 3 j10 is clear; j9 on roles 1–3);
- *gate*: uniform over the nonzero XORs under which every TCX20 frame of that role in that group passes the strict exact
  TCX20 gate (`tcxprobe.canonical`, all 255 values enumerated with the probe). If no wrong value passes, the gate pins the byte
  and the true value is used (counted);
- *j9+j10 gate*: j9 from its class and j10 from its class, checked jointly on all the role's TCX20 frames (up to 64 redraws).
A frame-level fill applies the XOR to the committed TCX20 frames only; a whole-role fill applies it to all 15 frames, as a
wrong mask byte would act.

**Conditions** (`scripts/run.py`; full table in [protocol.md](protocol.md)): `conceal`; `tcx_exact_conceal` (every hidden-role
TCX20 frame exact, everything else concealed) and its fills `tcx_j10gate`, `tcx_j10rand`, `tcx_j9j10gate`, `tcx_j9j10rand`;
`tcx_k5_conceal` (TCX20 frames of eligible roles only); role-1-only variants (`r1_tcx_exact_conceal`, `r1_tcx_k5_conceal`,
`r1_tcx_j10gate`, `r1_tcx_j9j10gate`); `hq_exact_conceal` and `tcx_hq_exact_conceal`; whole-role output `tcx_role_k5`
(all 15 frames of eligible roles), `r1_tcx_role_k5`, `tcxhq_role_k5` (roles eligible for A3.1-T or A3.H), with fills
`tcx_role_k5_j10gate`, `_j10rand`, `_j9j10gate`, `r1_tcx_role_k5_j10gate`, `_j9j10gate`; the sensitivity condition
`clean_tcx_j10gate` (every hidden byte exact except a gate-passing wrong j10 on TCX20 frames of roles 1–2: a fine-scale
measurement, not a realizable single mask byte); `all_exact` (control).

**Intervals** (`scripts/analyze_main.py`). Per source, a 95% percentile bootstrap (2,000 replicates) jointly resampling
1.2 s blocks of 60 output frames, the condition's draws and the three calibration seeds; differences are paired. Pooled: the
median over the 9 evaluation sources and a hierarchical bootstrap of the mean over sources (coarse with 9 sources).
Cost share = (eq(fill) − eq(exact)) / (eq(conceal) − eq(exact)).

**Q4 construction** (`scripts/broadcast_prep.py`, `run.py --part q4`, `analyze_q4.py`). Identical on broadcast and on every
syn-dev source: role 0 is the target and roles 1–3 are erased in every arm (the receiver's real state for role 0 when no
hidden byte is recovered). Arms: `E` (role 0 exact, the reference); `J10g`/`J10r` (a gate-passing / random wrong j10 per group
on the role-0 TCX20 frames, 5 draws); `J9g`/`J9r` (the same for j9, j10 true); `J10g_all` (the j10 gate value on all 15 role-0
frames, 3 draws); `C_q` (a random q ∈ {2, 5, 10, 25, 50}% of the role-0 TCX20 frames erased, 3 seeds; q = 100% once). Damage is
measured against `E`'s output (broadcast has no clean audio). **Unit: EQ-T**, the equivalent erased share of role-0 TCX20
frames, read off the stream's own `C_q` curve. This is A1's impulse-map logic (damage in units of concealing the role's frames)
applied to role 0's TCX20 frames; EQ-T is approximately the share of a TCX20 commit's gain that the wrong byte gives back.
Each broadcast capture is one stream: kept groups concatenated in counter order (84 and 36 splices at counter gaps, identical
in all arms). A per-frame breakdown splits role-0 TCX20 frames by whether the drawn j10 changes the decoded |x|.

## Results (Q1–Q3, syn-dev; receipts `results/plan_eval.json`, `results/main_eval.json`, tuning `results/*_tuning.json`)

### Composition: these sources are far more TCX20-heavy than the broadcast

|  | brahms | fishin | vibeace | nov27 | seashore | wjs04 | wjs07 | wjs10 | wjs13 | wjs01 (TUNING) |
|---|---|---|---|---|---|---|---|---|---|---|
| hidden-role frames | 1710 | 3375 | 2295 | 1125 | 5625 | 4500 | 4500 | 4500 | 4500 | 4500 |
| TCX20 share of hidden-role frames | 77.0% | 85.5% | 80.5% | 41.6% | 88.4% | 73.6% | 81.8% | 81.0% | 90.7% | 89.0% |
| HQ share of hidden-role frames | 17.7% | 9.3% | 13.6% | 56.3% | 11.1% | 26.1% | 17.7% | 18.6% | 8.2% | 9.9% |
| TCX-eligible role-groups (K5) | 98 / 114 | 220 / 225 | 149 / 153 | 43 / 75 | 372 / 375 | 280 / 300 | 291 / 300 | 288 / 300 | 300 / 300 | 297 / 300 |
| TCX20 frames in eligible roles | 1311 / 1316 | 2862 / 2886 | 1836 / 1848 | 391 / 468 | 4963 / 4975 | 3251 / 3312 | 3655 / 3682 | 3610 / 3646 | 4081 / 4081 | 4003 / 4005 |
| escape LSBs reach j10 (TCX20 frames, all roles) | 0.5% | 3.9% | 50.5% | 7.1% | 0.7% | 3.4% | 4.7% | 0.9% | 1.6% | 4.7% |
| j10 gate value changes abs(x) (roles 0-2, mean of 5 draws) | 0.4% | 3.2% | 41.9% | 6.5% | 0.5% | 2.6% | 3.7% | 1.0% | 1.3% | 3.8% |
| j9 pinned by the gate (role-groups, roles 1-3) | 81 / 99 | 174 / 225 | 29 / 153 | 38 / 63 | 304 / 375 | 174 / 294 | 195 / 300 | 191 / 297 | 246 / 300 | 208 / 299 |
| j10 pinned by the gate (roles 1-2) | 0 / 66 | 0 / 150 | 0 / 102 | 0 / 42 | 0 / 250 | 0 / 196 | 0 / 200 | 0 / 198 | 0 / 200 | 0 / 199 |

- **TCX20 is 74–91% of hidden-role frames in 8 of the 9 evaluation sources, and 41.6% in `nov27-programme`.** Pooled it is
  26,214 / 32,130 = 81.6% (`results/counts.json`). On the broadcast, TCX20 is about a third of all frames (census, handoff
  review), and 50.6% / 25.1% of the role-0 frames of the two DEV captures (`results/broadcast_prep.json`). `nov27-programme`,
  broadcast audio re-encoded with the stock encoder, is the only evaluation source with a broadcast-like family mix
  (42% TCX20, 56% HQ). The per-source figures below are therefore not a broadcast-weighted estimate.
- **The exact gate never pins j10** (0 of 1,404 hidden role-groups; 95% Clopper-Pearson upper bound 0.26%, `counts.json`),
  but **it pins j9 in most role-groups** with several TCX20 frames: no wrong j9 passes on every TCX20 frame of the role in
  1,432 of 2,106 role-groups (68%). Where it pins j9, the j9+j10 fill uses the true j9 (protocol), so `*_j9j10gate` prices
  "j9 filled only where the gate leaves it open". A random j9 passes the gate on all of a role's TCX20 frames in 49 of
  2,106 role-groups (2.3%); a random j10 in 1,384 of 1,404 (98.6%).

### Equivalent erasure per condition (% i.i.d. frame erasure; LSD below 8 kHz; point [95% CI])

| condition | brahms | fishin | vibeace | nov27 | seashore | wjs04 | wjs07 | wjs10 | wjs13 | median | wjs01 (TUNING) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `conceal` | 64.2 [61.8, 66.9] | 63.1 [61.6, 64.7] | 64.0 [61.9, 66.3] | 65.4 [62.4, 68.7] | 65.6 [64.3, 67.1] | 66.4 [64.9, 67.9] | 65.1 [63.8, 66.5] | 64.1 [62.2, 66.1] | 63.2 [61.9, 64.5] | 64.2 | 63.3 [61.7, 64.9] |
| `tcx_exact_conceal` | 11.6 [6.5, 18.2] | 10.5 [7.7, 13.5] | 14.7 [11.3, 18.5] | 38.3 [30.9, 45.6] | 7.3 [5.5, 9.1] | 17.6 [14.7, 20.7] | 12.3 [9.7, 15.0] | 11.9 [9.5, 14.6] | 6.3 [5.0, 7.7] | 11.9 | 7.2 [5.5, 8.9] |
| `tcx_j10gate` | 22.4 [17.9, 27.6] | 21.0 [18.6, 23.4] | 28.2 [25.0, 31.6] | 43.9 [37.8, 49.8] | 18.0 [16.5, 19.6] | 26.5 [23.9, 29.6] | 22.7 [20.6, 25.0] | 22.4 [20.3, 24.6] | 16.8 [15.5, 18.3] | 22.4 | 17.8 [16.5, 19.3] |
| `tcx_j10rand` | 22.3 [17.7, 27.4] | 21.0 [18.8, 23.5] | 28.8 [25.7, 32.2] | 43.9 [37.9, 49.8] | 18.2 [16.8, 19.8] | 26.6 [24.0, 29.7] | 22.8 [20.7, 25.0] | 22.3 [20.2, 24.6] | 16.9 [15.5, 18.4] | 22.3 | 17.8 [16.4, 19.3] |
| `tcx_j9j10gate` | 23.4 [18.9, 28.8] | 22.2 [19.8, 24.8] | 30.6 [27.5, 33.9] | 45.6 [39.7, 51.2] | 20.5 [18.8, 22.2] | 28.4 [25.5, 31.5] | 23.9 [21.7, 26.4] | 24.2 [22.0, 26.9] | 17.5 [16.1, 19.1] | 23.9 | 19.1 [17.6, 20.6] |
| `tcx_j9j10rand` | 45.4 [42.3, 49.0] | 41.6 [39.7, 43.9] | 38.7 [36.2, 41.3] | 54.6 [50.9, 58.5] | 42.0 [40.6, 43.4] | 43.8 [41.8, 46.1] | 41.6 [40.0, 43.3] | 43.3 [41.7, 45.1] | 39.9 [38.6, 41.2] | 42.0 | 39.5 [37.8, 41.1] |
| `tcx_k5_conceal` | 11.9 [6.6, 18.4] | 11.1 [7.9, 14.5] | 14.9 [11.2, 18.9] | 43.5 [35.1, 51.7] | 7.5 [5.6, 9.3] | 18.5 [15.3, 22.0] | 12.7 [9.9, 15.7] | 12.4 [9.7, 15.4] | 6.3 [5.0, 7.7] | 12.4 | 7.2 [5.6, 9.0] |
| `r1_tcx_exact_conceal` | 52.0 [49.7, 54.2] | 51.1 [49.7, 52.3] | 52.1 [50.8, 53.4] | 57.6 [54.3, 61.3] | 50.9 [50.0, 51.9] | 53.9 [52.6, 55.2] | 52.5 [51.5, 53.5] | 52.3 [51.3, 53.3] | 50.2 [48.9, 51.1] | 52.1 | 50.2 [48.5, 51.3] |
| `r1_tcx_j10gate` | 53.8 [51.8, 55.8] | 52.6 [51.5, 53.8] | 54.6 [53.3, 55.9] | 58.9 [55.7, 62.5] | 53.0 [52.1, 53.9] | 55.4 [54.3, 56.7] | 54.2 [53.2, 55.2] | 54.0 [53.0, 55.1] | 51.9 [51.0, 52.8] | 54.0 | 52.0 [50.7, 53.1] |
| `r1_tcx_j9j10gate` | 54.0 [52.0, 56.0] | 52.8 [51.6, 54.0] | 54.9 [53.6, 56.3] | 59.3 [56.3, 62.9] | 53.4 [52.5, 54.3] | 55.7 [54.6, 57.0] | 54.4 [53.4, 55.4] | 54.3 [53.3, 55.4] | 52.0 [51.0, 52.9] | 54.3 | 52.1 [50.9, 53.3] |
| `r1_tcx_k5_conceal` | 52.0 [49.7, 54.2] | 51.2 [49.8, 52.4] | 52.1 [50.8, 53.4] | 59.5 [56.0, 63.6] | 51.0 [50.0, 51.9] | 54.2 [52.9, 55.7] | 52.6 [51.6, 53.7] | 52.4 [51.4, 53.5] | 50.2 [48.9, 51.1] | 52.1 | 50.2 [48.5, 51.3] |
| `hq_exact_conceal` | 54.7 [48.7, 59.6] | 58.0 [56.4, 59.7] | 55.7 [53.3, 58.2] | 26.5 [19.9, 33.8] | 58.6 [57.0, 60.4] | 50.5 [47.1, 53.0] | 54.8 [52.8, 56.7] | 54.1 [51.9, 56.0] | 58.6 [57.2, 59.9] | 54.8 | 57.6 [56.1, 59.2] |
| `tcx_hq_exact_conceal` | 0.8 [0.1, 1.9] | 3.5 [1.8, 5.5] | 2.9 [1.5, 6.0] | 1.3 [0.5, 2.5] | 0.2 [0.1, 0.5] | 0.1 [0.0, 0.3] | 0.2 [0.1, 0.4] | 0.1 [0.0, 0.3] | 0.5 [0.1, 1.2] | 0.5 | 0.7 [0.4, 1.0] |
| `tcx_role_k5` | 5.0 [1.0, 10.8] | 1.3 [0.1, 3.0] | 1.0 [0.6, 1.4] | 28.0 [16.5, 40.6] | 0.3 [0.0, 0.9] | 3.3 [1.3, 6.4] | 1.1 [0.2, 2.7] | 1.9 [0.4, 4.3] | 0.0 [0.0, 0.0] | 1.3 | 0.6 [0.4, 1.0] |
| `tcx_role_k5_j10gate` | 16.2 [12.3, 21.0] | 12.1 [10.3, 14.1] | 14.2 [12.6, 15.7] | 33.1 [22.6, 43.8] | 10.4 [9.5, 11.6] | 13.2 [10.9, 15.9] | 11.6 [9.7, 13.8] | 12.5 [10.6, 14.6] | 10.3 [9.6, 11.0] | 12.5 | 11.1 [10.1, 11.9] |
| `tcx_role_k5_j10rand` | 16.0 [12.1, 20.9] | 12.1 [10.4, 14.0] | 14.8 [13.3, 16.4] | 33.1 [22.6, 43.9] | 10.7 [9.8, 11.9] | 13.2 [11.0, 15.9] | 11.6 [9.7, 13.9] | 12.4 [10.5, 14.5] | 10.3 [9.7, 11.1] | 12.4 | 11.0 [10.1, 11.9] |
| `tcx_role_k5_j9j10gate` | 17.9 [14.0, 22.4] | 13.8 [12.1, 15.8] | 18.9 [17.6, 20.5] | 36.1 [26.2, 46.0] | 13.7 [12.4, 15.0] | 16.7 [14.5, 19.3] | 14.4 [12.6, 16.6] | 16.0 [14.1, 18.2] | 11.6 [10.8, 12.3] | 16.0 | 13.3 [12.3, 14.2] |
| `r1_tcx_role_k5` | 49.8 [47.0, 52.0] | 48.5 [47.0, 50.2] | 47.8 [46.2, 49.6] | 55.2 [51.0, 60.0] | 48.6 [47.6, 49.7] | 50.5 [49.0, 51.9] | 49.9 [48.5, 50.9] | 49.7 [48.2, 50.8] | 48.1 [46.9, 49.1] | 49.7 | 47.8 [46.3, 49.2] |
| `r1_tcx_role_k5_j10gate` | 51.8 [49.5, 53.8] | 50.7 [49.5, 51.9] | 51.3 [50.1, 52.4] | 56.3 [52.5, 60.8] | 51.0 [50.2, 51.8] | 52.1 [50.9, 53.4] | 51.6 [50.7, 52.6] | 51.5 [50.6, 52.5] | 50.4 [49.3, 51.2] | 51.5 | 50.3 [48.8, 51.3] |
| `r1_tcx_role_k5_j9j10gate` | 52.2 [50.1, 54.2] | 51.0 [49.9, 52.1] | 52.0 [50.7, 53.1] | 57.0 [53.4, 61.4] | 51.5 [50.7, 52.3] | 52.8 [51.7, 54.1] | 52.1 [51.1, 53.1] | 52.2 [51.2, 53.2] | 50.6 [49.5, 51.4] | 52.1 | 50.6 [49.2, 51.6] |
| `tcxhq_role_k5` | 0.0 [0.0, 0.1] | 0.8 [0.0, 1.8] | 0.1 [0.0, 0.3] | 2.8 [0.2, 7.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 0.6 [0.4, 1.0] |
| `clean_tcx_j10gate` | 9.9 [8.4, 11.5] | 9.4 [8.2, 10.8] | 12.1 [10.3, 13.7] | 4.7 [3.4, 6.1] | 9.6 [9.1, 10.3] | 8.3 [7.5, 9.2] | 9.2 [8.4, 10.3] | 9.5 [8.9, 10.2] | 10.0 [9.4, 10.8] | 9.5 | 10.5 [9.7, 11.3] |
| `all_exact` | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 0.0 [0.0, 0.0] |

ESR-equivalent for the main conditions (A1's 25% line is "ESR or LSD"):

| condition | brahms | fishin | vibeace | nov27 | seashore | wjs04 | wjs07 | wjs10 | wjs13 | median | wjs01 (TUNING) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `conceal` | >75 [>75, >75] | >75 [>75, >75] | >75 [73.5, >75] | >75 [>75, >75] | >75 [>75, >75] | >75 [>75, >75] | >75 [>75, >75] | >75 [>75, >75] | >75 [>75, >75] | >75 | >75 [>75, >75] |
| `tcx_exact_conceal` | 11.4 [4.7, 20.6] | 16.7 [11.8, 20.4] | 15.6 [11.0, 19.4] | 52.0 [39.3, 67.7] | 16.3 [9.6, 21.4] | 23.6 [20.4, 29.1] | 23.2 [17.3, 30.4] | 20.4 [16.9, 23.6] | 9.5 [7.4, 14.0] | 16.7 | 7.7 [4.6, 11.9] |
| `tcx_j10gate` | 19.6 [13.5, 25.6] | 18.9 [14.9, 22.1] | 16.6 [12.4, 20.2] | 57.5 [44.7, 70.4] | 29.7 [24.4, 35.2] | 29.8 [24.6, 35.3] | 27.8 [22.1, 35.0] | 26.0 [23.2, 31.3] | 17.3 [13.9, 20.6] | 26.0 | 16.4 [12.6, 19.9] |
| `tcx_j9j10gate` | 22.0 [16.1, 29.8] | 22.9 [19.3, 27.1] | 30.7 [24.2, 37.1] | 60.4 [47.0, 72.0] | 34.7 [28.8, 39.9] | 35.1 [30.1, 40.0] | 33.0 [24.8, 39.7] | 32.8 [27.7, 37.4] | 18.9 [15.7, 21.9] | 32.8 | 20.4 [17.0, 23.8] |
| `tcx_k5_conceal` | 11.8 [4.8, 20.9] | 17.3 [12.2, 21.2] | 15.9 [11.1, 19.7] | 57.3 [42.1, 73.0] | 17.0 [9.6, 22.7] | 24.1 [20.9, 30.4] | 23.3 [17.6, 30.7] | 20.8 [17.2, 24.1] | 9.5 [7.4, 14.0] | 17.3 | 7.7 [4.6, 11.9] |
| `r1_tcx_exact_conceal` | 54.1 [49.1, 58.9] | 55.8 [51.9, 59.0] | 56.6 [48.8, 66.0] | 73.8 [68.9, >75] | 56.4 [52.3, 60.0] | 61.7 [59.1, 64.7] | 60.2 [56.5, 63.6] | 60.6 [58.0, 63.0] | 53.7 [50.2, 56.6] | 56.6 | 52.3 [49.0, 57.1] |
| `tcx_hq_exact_conceal` | 1.9 [1.7, 2.4] | 5.0 [2.9, 8.4] | 2.8 [2.0, 5.8] | 1.9 [1.8, 1.9] | 1.8 [1.1, 1.9] | 1.8 [0.0, 1.8] | 1.8 [1.1, 1.9] | 1.8 [0.0, 1.9] | 1.8 [1.6, 1.8] | 1.8 | 1.9 [1.2, 1.9] |
| `tcx_role_k5` | 2.0 [1.8, 4.8] | 2.0 [1.7, 4.5] | 1.9 [1.5, 2.0] | 40.0 [21.2, 58.9] | 3.6 [0.9, 11.0] | 5.9 [2.0, 11.5] | 1.9 [1.8, 2.0] | 3.9 [1.9, 7.8] | 0.0 [0.0, 0.0] | 2.0 | 1.8 [1.4, 1.9] |
| `tcx_role_k5_j10gate` | 10.3 [7.5, 15.1] | 5.5 [2.3, 14.1] | 2.0 [1.9, 2.6] | 43.5 [26.4, 61.4] | 19.6 [15.5, 24.3] | 12.6 [8.3, 17.9] | 5.9 [4.6, 7.5] | 11.8 [8.7, 15.9] | 7.2 [5.9, 8.2] | 10.3 | 8.2 [6.5, 9.8] |
| `tcx_role_k5_j9j10gate` | 16.7 [11.8, 21.0] | 14.8 [8.4, 23.1] | 26.0 [21.9, 33.0] | 47.8 [35.3, 63.9] | 24.6 [21.4, 31.6] | 22.1 [18.7, 26.1] | 17.3 [12.1, 21.7] | 21.2 [18.6, 23.9] | 9.4 [8.2, 11.8] | 21.2 | 15.4 [11.8, 18.5] |
| `r1_tcx_role_k5` | 49.6 [47.2, 54.4] | 50.6 [48.2, 54.5] | 50.1 [46.2, 59.1] | 65.5 [58.4, 72.5] | 50.7 [48.3, 54.7] | 53.9 [50.7, 57.3] | 50.0 [48.5, 52.8] | 51.6 [49.3, 54.3] | 49.6 [48.1, 52.0] | 50.6 | 49.7 [47.6, 54.0] |
| `tcxhq_role_k5` | 1.4 [0.0, 1.4] | 2.0 [1.6, 3.4] | 1.5 [0.0, 1.5] | 3.6 [1.2, 9.9] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 | 1.8 [1.4, 1.9] |
| `clean_tcx_j10gate` | 8.4 [5.3, 12.1] | 2.0 [2.0, 3.0] | 1.9 [1.9, 2.0] | 5.8 [3.8, 8.7] | 16.8 [14.4, 19.2] | 5.9 [4.7, 7.3] | 5.0 [4.1, 6.5] | 8.1 [7.1, 9.0] | 7.1 [5.9, 8.2] | 5.9 | 8.1 [6.3, 9.7] |

For context, A1's own rows on its five sources (`steady.json`, LSD lo): role 1 exact 46.9–48.5%, roles 1–2 exact
26.3–27.7%, prefix j ≤ 8 exact 27.5–37.7%, prefix j ≤ 9 exact (j10 random on all frames of roles 1–2) 6.2–14.0%
(`main_eval.json` → `a1_context_eq_lsd_lo`).

### Gains and costs (paired differences in equivalent-erasure points; LSD below 8 kHz; point [95% CI])

`gain_X` = eq(`conceal`) − eq(X); `cost_F` = eq(F) − eq(exact counterpart). Pooled columns: median over the 9 sources,
mean with a hierarchical bootstrap CI, and the number of sources whose CI excludes zero on each side.

| difference | brahms | fishin | vibeace | nov27 | seashore | wjs04 | wjs07 | wjs10 | wjs13 | median | mean [hier. CI] | CI>0 | CI<0 | wjs01 (TUNING) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `gain_tcx_exact_conceal` | 52.6 [45.9, 58.5] | 52.6 [49.3, 56.0] | 49.3 [45.0, 53.5] | 27.0 [20.6, 33.9] | 58.3 [56.2, 60.6] | 48.9 [45.7, 51.8] | 52.8 [50.0, 55.5] | 52.2 [49.1, 55.2] | 56.9 [55.0, 58.8] | 52.6 | 50.1 [42.8, 55.0] | 9 | 0 | 56.1 [53.9, 58.3] |
| `gain_tcx_k5_conceal` | 52.4 [45.7, 58.3] | 52.1 [48.4, 55.8] | 49.1 [44.6, 53.7] | 21.9 [14.4, 30.0] | 58.2 [56.0, 60.5] | 47.9 [44.5, 51.2] | 52.4 [49.4, 55.3] | 51.6 [48.2, 54.8] | 56.9 [55.0, 58.8] | 52.1 | 49.2 [41.0, 54.8] | 9 | 0 | 56.1 [53.9, 58.3] |
| `gain_r1_tcx_exact_conceal` | 12.3 [9.9, 15.1] | 12.1 [10.5, 14.0] | 11.9 [10.0, 14.3] | 7.7 [5.8, 10.0] | 14.7 [13.3, 16.3] | 12.6 [11.2, 13.9] | 12.5 [11.3, 13.8] | 11.8 [10.1, 13.6] | 13.1 [11.8, 14.6] | 12.3 | 12.1 [10.7, 13.5] | 9 | 0 | 13.1 [11.5, 14.9] |
| `gain_r1_tcx_k5_conceal` | 12.3 [9.9, 15.1] | 12.0 [10.3, 14.0] | 11.9 [10.0, 14.3] | 5.8 [3.5, 8.2] | 14.7 [13.3, 16.3] | 12.2 [10.8, 13.6] | 12.4 [11.2, 13.8] | 11.7 [10.0, 13.5] | 13.1 [11.8, 14.6] | 12.2 | 11.8 [10.0, 13.3] | 9 | 0 | 13.1 [11.5, 14.9] |
| `gain_hq_exact_conceal` | 9.6 [5.0, 16.0] | 5.2 [3.9, 6.6] | 8.3 [6.2, 10.8] | 38.9 [30.0, 47.3] | 7.0 [5.5, 8.7] | 15.9 [13.0, 19.8] | 10.2 [8.1, 12.7] | 10.0 [7.8, 12.9] | 4.7 [3.6, 5.9] | 9.6 | 12.2 [7.2, 19.7] | 9 | 0 | 5.7 [4.4, 7.3] |
| `gain_tcx_hq_exact_conceal` | 63.4 [60.9, 66.2] | 59.6 [57.2, 62.0] | 61.1 [57.4, 64.0] | 64.1 [60.9, 67.6] | 65.4 [64.0, 66.9] | 66.3 [64.8, 67.8] | 64.8 [63.5, 66.3] | 64.0 [62.1, 66.0] | 62.7 [61.2, 64.2] | 64.0 | 63.5 [61.7, 65.1] | 9 | 0 | 62.6 [61.0, 64.3] |
| `gain_tcx_role_k5` | 59.2 [53.3, 64.0] | 61.8 [59.8, 63.8] | 63.1 [61.0, 65.4] | 37.4 [25.4, 48.7] | 65.3 [63.7, 66.9] | 63.1 [60.0, 65.5] | 63.9 [62.1, 65.5] | 62.2 [59.2, 64.7] | 63.2 [61.9, 64.5] | 63.1 | 59.9 [53.3, 63.8] | 9 | 0 | 62.7 [61.0, 64.3] |
| `gain_r1_tcx_role_k5` | 14.4 [11.8, 17.5] | 14.7 [12.6, 16.8] | 16.2 [13.9, 18.9] | 10.2 [6.5, 14.2] | 17.0 [15.4, 18.7] | 15.9 [14.3, 17.7] | 15.2 [13.7, 16.9] | 14.4 [12.5, 16.8] | 15.2 [13.7, 16.6] | 15.2 | 14.8 [13.2, 16.3] | 9 | 0 | 15.5 [13.7, 17.2] |
| `gain_tcxhq_role_k5` | 64.2 [61.8, 66.8] | 62.4 [60.6, 64.2] | 64.0 [61.8, 66.2] | 62.6 [57.3, 67.2] | 65.6 [64.3, 67.1] | 66.4 [64.9, 67.9] | 65.1 [63.8, 66.5] | 64.1 [62.2, 66.1] | 63.2 [61.9, 64.5] | 64.1 | 64.2 [62.8, 65.4] | 9 | 0 | 62.7 [61.0, 64.3] |
| `cost_tcx_j10gate` | 10.8 [9.0, 12.5] | 10.4 [9.3, 11.4] | 13.4 [11.9, 15.2] | 5.5 [4.0, 7.3] | 10.7 [10.2, 11.3] | 9.0 [8.3, 9.8] | 10.4 [9.3, 11.8] | 10.4 [9.4, 11.5] | 10.5 [9.9, 11.2] | 10.4 | 10.1 [8.6, 11.5] | 9 | 0 | 10.7 [9.8, 11.4] |
| `cost_tcx_j10rand` | 10.7 [8.9, 12.3] | 10.5 [9.4, 11.5] | 14.1 [12.5, 15.9] | 5.6 [4.0, 7.3] | 10.9 [10.3, 11.6] | 9.1 [8.4, 9.9] | 10.5 [9.3, 11.8] | 10.4 [9.4, 11.5] | 10.5 [9.9, 11.2] | 10.5 | 10.2 [8.7, 11.8] | 9 | 0 | 10.6 [9.8, 11.5] |
| `cost_tcx_j9j10gate` | 11.8 [9.9, 13.7] | 11.6 [10.5, 12.8] | 15.8 [14.3, 17.7] | 7.3 [5.3, 9.4] | 13.2 [12.2, 14.2] | 10.9 [10.1, 11.8] | 11.6 [10.4, 13.1] | 12.3 [11.2, 13.6] | 11.2 [10.5, 11.8] | 11.6 | 11.7 [10.2, 13.2] | 9 | 0 | 11.9 [11.0, 12.8] |
| `cost_tcx_j9j10rand` | 33.8 [29.4, 37.5] | 31.1 [29.1, 33.1] | 23.9 [22.0, 26.0] | 16.3 [12.1, 20.9] | 34.6 [33.3, 36.0] | 26.2 [24.2, 28.3] | 29.3 [27.5, 31.2] | 31.4 [29.4, 33.5] | 33.5 [32.1, 34.9] | 31.1 | 28.9 [24.7, 32.3] | 9 | 0 | 32.4 [30.5, 34.2] |
| `cost_r1_tcx_j10gate` | 1.9 [1.5, 2.3] | 1.6 [1.3, 1.9] | 2.5 [2.0, 3.1] | 1.3 [0.9, 1.8] | 2.1 [1.8, 2.3] | 1.5 [1.4, 1.7] | 1.7 [1.5, 1.9] | 1.7 [1.4, 1.9] | 1.8 [1.6, 2.1] | 1.7 | 1.8 [1.5, 2.1] | 9 | 0 | 1.8 [1.5, 2.3] |
| `cost_r1_tcx_j9j10gate` | 2.0 [1.6, 2.5] | 1.7 [1.5, 2.0] | 2.8 [2.3, 3.5] | 1.7 [1.2, 2.4] | 2.4 [2.1, 2.7] | 1.9 [1.6, 2.1] | 1.9 [1.6, 2.1] | 2.0 [1.7, 2.3] | 1.8 [1.6, 2.2] | 1.9 | 2.0 [1.8, 2.3] | 9 | 0 | 1.9 [1.7, 2.4] |
| `cost_tcx_role_k5_j10gate` | 11.1 [9.6, 12.4] | 10.8 [9.6, 11.8] | 13.2 [11.7, 14.6] | 5.1 [3.1, 6.6] | 10.1 [9.4, 10.9] | 9.9 [8.9, 10.6] | 10.4 [9.1, 11.7] | 10.6 [9.6, 11.2] | 10.3 [9.6, 11.0] | 10.4 | 10.2 [8.4, 11.4] | 9 | 0 | 10.4 [9.6, 11.2] |
| `cost_tcx_role_k5_j9j10gate` | 12.9 [11.2, 14.3] | 12.5 [11.3, 13.6] | 18.0 [16.7, 19.4] | 8.1 [4.9, 11.0] | 13.3 [12.3, 14.5] | 13.4 [12.3, 14.3] | 13.3 [12.1, 14.4] | 14.1 [12.9, 15.1] | 11.6 [10.8, 12.3] | 13.3 | 13.0 [11.1, 14.6] | 9 | 0 | 12.7 [11.8, 13.5] |
| `cost_r1_tcx_role_k5_j10gate` | 2.0 [1.5, 2.7] | 2.3 [1.6, 2.7] | 3.5 [2.7, 4.1] | 1.1 [0.6, 1.7] | 2.4 [2.1, 2.7] | 1.6 [1.4, 2.0] | 1.8 [1.5, 2.2] | 1.8 [1.5, 2.3] | 2.4 [2.0, 2.6] | 2.0 | 2.1 [1.7, 2.6] | 9 | 0 | 2.5 [2.0, 2.7] |
| `cost_r1_tcx_role_k5_j9j10gate` | 2.4 [1.9, 3.2] | 2.5 [1.8, 3.0] | 4.2 [3.4, 4.8] | 1.8 [0.9, 2.9] | 2.9 [2.5, 3.3] | 2.3 [2.0, 2.8] | 2.2 [1.9, 2.7] | 2.5 [2.0, 3.1] | 2.5 [2.2, 2.8] | 2.5 | 2.6 [2.1, 3.1] | 9 | 0 | 2.8 [2.3, 3.1] |
| `cost_clean_tcx_j10gate` | 9.9 [8.4, 11.5] | 9.4 [8.2, 10.8] | 12.1 [10.3, 13.7] | 4.7 [3.4, 6.1] | 9.6 [9.1, 10.3] | 8.3 [7.5, 9.2] | 9.2 [8.4, 10.3] | 9.5 [8.9, 10.2] | 10.0 [9.4, 10.8] | 9.5 | 9.2 [7.7, 10.5] | 9 | 0 | 10.5 [9.7, 11.3] |
| `whole_role_bonus_tcx_k5` | 6.8 [3.7, 10.4] | 9.8 [7.2, 12.4] | 13.9 [10.4, 17.7] | 15.5 [9.8, 20.4] | 7.2 [5.5, 8.9] | 15.2 [12.9, 17.4] | 11.6 [9.2, 13.9] | 10.5 [8.4, 12.5] | 6.3 [5.0, 7.7] | 10.5 | 10.8 [8.3, 13.6] | 9 | 0 | 6.6 [5.0, 8.3] |
| `whole_role_bonus_r1_k5` | 2.1 [1.1, 3.5] | 2.7 [1.8, 3.5] | 4.3 [3.0, 5.6] | 4.3 [2.4, 6.4] | 2.4 [1.8, 2.9] | 3.7 [3.0, 4.6] | 2.8 [2.1, 3.6] | 2.7 [2.1, 3.5] | 2.1 [1.5, 2.5] | 2.7 | 3.0 [2.4, 3.8] | 9 | 0 | 2.4 [1.8, 2.8] |
| `hq_on_top_of_tcx` | 10.8 [5.7, 17.1] | 7.0 [5.0, 9.1] | 11.8 [8.7, 14.5] | 37.0 [29.5, 44.5] | 7.1 [5.3, 8.8] | 17.5 [14.7, 20.6] | 12.1 [9.5, 14.7] | 11.8 [9.4, 14.6] | 5.8 [4.6, 7.1] | 11.8 | 13.4 [8.6, 20.0] | 9 | 0 | 6.5 [4.9, 8.2] |
| `eligibility_loss_tcx` | 0.2 [0.0, 0.8] | 0.5 [0.0, 1.2] | 0.2 [-0.5, 0.7] | 5.2 [2.4, 8.2] | 0.1 [0.0, 0.5] | 0.9 [0.3, 1.6] | 0.5 [0.1, 1.0] | 0.6 [0.1, 1.1] | 0.0 [0.0, 0.0] | 0.5 | 0.9 [0.2, 2.3] | 5 | 0 | 0.0 [-0.0, 0.1] |

### Fill cost as a share of the commit's gain (LSD below 8 kHz; point [95% CI])

| fill | brahms | fishin | vibeace | nov27 | seashore | wjs04 | wjs07 | wjs10 | wjs13 | median | wjs01 (TUNING) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `tcx_j10gate` | 21% [18, 23] | 20% [18, 21] | 27% [24, 30] | 20% [17, 24] | 18% [17, 19] | 18% [17, 20] | 20% [18, 22] | 20% [18, 22] | 18% [17, 20] | 20% | 19% [18, 20] |
| `tcx_j10rand` | 20% [18, 23] | 20% [18, 22] | 29% [25, 32] | 21% [17, 25] | 19% [18, 20] | 19% [17, 20] | 20% [18, 22] | 20% [18, 22] | 19% [17, 20] | 20% | 19% [18, 20] |
| `tcx_j9j10gate` | 22% [19, 26] | 22% [20, 24] | 32% [29, 35] | 27% [22, 32] | 23% [21, 24] | 22% [20, 24] | 22% [20, 24] | 24% [21, 26] | 20% [18, 21] | 22% | 21% [20, 23] |
| `tcx_j9j10rand` | 64% [60, 69] | 59% [56, 62] | 49% [45, 52] | 60% [54, 66] | 59% [57, 61] | 54% [51, 57] | 56% [53, 58] | 60% [57, 63] | 59% [57, 61] | 59% | 58% [55, 61] |
| `r1_tcx_j10gate` | 15% [13, 17] | 13% [12, 14] | 21% [19, 23] | 17% [13, 20] | 14% [13, 15] | 12% [12, 13] | 13% [12, 14] | 14% [13, 15] | 13% [13, 15] | 14% | 14% [13, 16] |
| `r1_tcx_j9j10gate` | 16% [15, 18] | 14% [13, 16] | 24% [21, 26] | 22% [17, 27] | 16% [15, 18] | 15% [14, 16] | 15% [14, 16] | 17% [16, 18] | 14% [13, 16] | 16% | 15% [14, 17] |
| `tcx_role_k5_j10gate` | 19% [17, 21] | 17% [15, 19] | 21% [18, 23] | 14% [11, 17] | 16% [14, 17] | 16% [14, 17] | 16% [14, 18] | 17% [15, 18] | 16% [15, 17] | 16% | 17% [15, 18] |
| `tcx_role_k5_j10rand` | 19% [16, 21] | 18% [16, 19] | 22% [20, 24] | 14% [10, 17] | 16% [15, 17] | 16% [14, 17] | 16% [14, 19] | 17% [15, 18] | 16% [15, 18] | 16% | 17% [15, 18] |
| `tcx_role_k5_j9j10gate` | 22% [19, 24] | 20% [18, 22] | 28% [26, 31] | 22% [16, 27] | 20% [19, 22] | 21% [20, 23] | 21% [19, 23] | 23% [21, 24] | 18% [17, 20] | 21% | 20% [19, 22] |
| `r1_tcx_role_k5_j10gate` | 14% [12, 17] | 15% [12, 18] | 21% [18, 24] | 11% [8, 14] | 14% [13, 16] | 10% [10, 12] | 12% [11, 13] | 13% [12, 15] | 16% [14, 17] | 14% | 16% [14, 18] |
| `r1_tcx_role_k5_j9j10gate` | 16% [15, 20] | 17% [14, 20] | 26% [23, 28] | 18% [12, 24] | 17% [15, 19] | 15% [13, 16] | 15% [13, 17] | 17% [16, 20] | 17% [15, 19] | 17% | 18% [16, 20] |

### Decisions (fixed in protocol.md)

- **D1, value: yes.** `conceal − tcx_exact_conceal` has its CI above zero in **9/9** evaluation sources (median gain 52.6
  points; 27.0 in `nov27`). So do `tcx_k5_conceal`, the role-1-only conditions, `tcx_role_k5` and the TCX20+HQ conditions (9/9 each).
- **D2, fill cost: "costly but positive" for every fill.** The fills keep a gain with CI above zero in 9/9 sources, but no fill
  is "cheap" (≤ 10% of the gain):
  - j10 gate fill, frame level: **20%** of the gain (median; 18–27% per source), 10.4 points; whole-role output 16%
    (14–21%); role 1 only 14% (frame) and 14% (whole role), 1.7–2.0 points.
  - j9+j10 gate fill: 22% (frame), 21% (whole role), 16–17% (role 1).
  - A random j10 costs the same as a gate-passing one (20% vs 20%): the gate removes almost no j10 value.
  - A random j9 (no gate) costs 59% of the gain: never fill j9 without the gate.
- **D3, 25% line.** With exact commits it is passed widely on these TCX20-heavy sources (table above), but:
  - **Role 1 alone never reaches it** (frame-level 50.2–57.6%, whole role 47.8–55.2%).
  - Frame-level TCX20 commits reach it in 8/9 sources on LSD (all 8 with CI upper bound below 25%), not in `nov27` (38.3%,
    CI 30.9–45.6). On ESR, 8/9 by point estimate, 6 with CI below 25%.
  - With the j10 fill, frame level: 7/9 reach it by a point estimate (LSD in 6, ESR only in `vibeace`); `nov27` (43.9%) and
    `wjs04` (26.5%) do not.
  - Whole-role output (`tcx_role_k5`): 8/9 on LSD and ESR, robustly; `nov27` 28.0% (CI 16.5–40.6) does not. With the j10
    fill, 8/9 robustly on LSD; `nov27` 33.1% (CI 22.6–43.8) does not.
  - `nov27` reaches it only with TCX20 and HQ commits together: 1.3% (CI 0.5–2.5) at frame level, 2.8% (CI 0.2–7.0) whole-role.
- **D5, additivity.** The sum of the TCX20-only and HQ-only gains is within 0–3.5 points of the joint gain (`decisions.D5_additivity`): e.g.
  `nov27` 27.0 + 38.9 = 65.9 against 64.1 joint, `vibeace` 49.3 + 8.3 = 57.6 against 61.1. The joint condition is bounded
  by the 64–66% concealment level it starts from.

## Results (Q4, broadcast-like j10; receipts `results/broadcast_prep.json`, `results/q4_{eval,bcast,tuning}.json`, `results/j10_broadcast.json`)

### (a) Role-0 damage of a wrong j10 / j9, in equivalent erased share of role-0 TCX20 frames (EQ-T, %; point [95% CI])

LSD below 8 kHz (primary):

| stream | split | role-0 TCX20 frames | LSBs reach j10 | j10 changes abs(x) | J10g | J10r | J10g_all | J9g | J9r |
|---|---|---|---|---|---|---|---|---|---|
| brahms | eval | – | 0.2% | 0.2% | 17.2 [14.2, 22.6] | 17.4 [14.4, 22.9] | 17.5 [14.5, 23.0] | 1.0 [0.2, 2.2] | 27.1 [23.4, 31.1] |
| fishin | eval | – | 4.2% | 3.1% | 13.0 [11.4, 14.4] | 13.2 [11.6, 14.7] | 14.2 [12.7, 15.7] | 1.5 [0.9, 2.5] | 20.9 [18.9, 23.4] |
| vibeace | eval | – | 49.8% | 42.4% | 16.3 [14.1, 18.6] | 16.9 [14.6, 19.3] | 18.6 [16.3, 21.4] | 8.3 [6.8, 10.0] | 17.1 [14.3, 20.0] |
| nov27 | eval | – | 10.2% | 7.9% | 32.4 [25.9, 38.6] | 32.6 [26.1, 38.8] | 34.4 [28.2, 40.4] | 10.0 [4.2, 23.0] | 37.3 [31.5, 43.4] |
| seashore | eval | – | 0.8% | 0.6% | 15.7 [14.5, 17.0] | 15.7 [14.5, 16.9] | 16.1 [14.8, 17.4] | 3.1 [1.9, 4.4] | 25.6 [23.8, 27.3] |
| wjs04 | eval | – | 2.9% | 2.0% | 17.6 [15.9, 19.5] | 17.6 [15.9, 19.5] | 18.5 [16.7, 20.8] | 6.3 [4.5, 8.0] | 25.3 [23.1, 27.7] |
| wjs07 | eval | – | 4.6% | 3.7% | 16.7 [15.2, 18.3] | 16.8 [15.2, 18.5] | 17.6 [16.0, 19.4] | 4.9 [3.5, 6.5] | 25.0 [22.8, 27.0] |
| wjs10 | eval | – | 1.0% | 0.9% | 17.0 [15.5, 18.7] | 16.9 [15.3, 18.7] | 17.6 [16.0, 19.4] | 5.1 [3.6, 6.8] | 25.9 [24.1, 27.7] |
| wjs13 | eval | – | 2.1% | 1.6% | 15.4 [14.0, 16.7] | 15.5 [14.2, 16.8] | 15.7 [14.3, 17.1] | 1.5 [0.8, 2.3] | 24.8 [22.8, 26.5] |
| **DEV 3205 (04:48+04:57)** | bcast | 8377 | 60.2% | 59.1% | 21.1 [20.1, 22.0] | 21.1 [20.1, 22.1] | 21.8 [20.9, 22.8] | 3.1 [2.5, 3.8] | 14.9 [13.7, 16.0] |
| **DEV 6140 (12:46)** | bcast | 2206 | 3.0% | 2.7% | 6.2 [1.9, 7.2] | 5.6 [1.8, 6.7] | 7.1 [4.2, 8.1] | 1.4 [1.2, 1.7] | 8.6 [6.9, 9.9] |
| wjs01 (TUNING) | tuning | – | 4.5% | 3.7% | 15.3 [14.0, 16.7] | 15.2 [14.0, 16.6] | 15.8 [14.5, 17.2] | 1.9 [1.3, 2.9] | 23.9 [21.9, 26.0] |

ESR:

| stream | split | role-0 TCX20 frames | LSBs reach j10 | j10 changes abs(x) | J10g | J10r | J10g_all | J9g | J9r |
|---|---|---|---|---|---|---|---|---|---|
| brahms | eval | – | 0.2% | 0.2% | 16.6 [10.0, 21.6] | 17.4 [11.7, 22.2] | 18.1 [11.9, 23.1] | 2.0 [1.7, 3.8] | >100 [95.3, >100] |
| fishin | eval | – | 4.2% | 3.1% | 4.5 [3.6, 6.0] | 4.6 [3.6, 6.3] | 7.9 [5.1, 11.3] | 5.5 [2.6, 9.4] | >100 [>100, >100] |
| vibeace | eval | – | 49.8% | 42.4% | 4.7 [2.6, 6.6] | 4.7 [2.5, 6.6] | 7.1 [4.9, 9.0] | 47.5 [17.6, 93.2] | 92.7 [69.2, >100] |
| nov27 | eval | – | 10.2% | 7.9% | 40.9 [26.6, 47.0] | 41.2 [26.8, 47.1] | 46.7 [36.7, 65.0] | 16.9 [4.7, 36.9] | >100 [84.3, >100] |
| seashore | eval | – | 0.8% | 0.6% | 35.5 [27.1, 42.9] | 35.1 [27.1, 41.1] | 38.0 [30.1, 45.4] | 7.6 [3.6, 12.2] | >100 [>100, >100] |
| wjs04 | eval | – | 2.9% | 2.0% | 20.7 [16.3, 26.9] | 20.9 [16.8, 27.1] | 27.3 [21.5, 43.5] | 11.5 [8.2, 17.0] | 98.1 [89.7, >100] |
| wjs07 | eval | – | 4.6% | 3.7% | 16.2 [10.6, 21.2] | 15.7 [10.4, 20.4] | 22.7 [17.6, 30.5] | 14.2 [8.7, 20.8] | >100 [>100, >100] |
| wjs10 | eval | – | 1.0% | 0.9% | 20.7 [18.0, 24.1] | 20.6 [17.9, 23.8] | 24.5 [21.9, 30.4] | 12.3 [7.9, 18.7] | >100 [95.4, >100] |
| wjs13 | eval | – | 2.1% | 1.6% | 15.8 [12.3, 18.8] | 15.9 [12.1, 18.8] | 18.2 [14.9, 21.1] | 4.5 [2.0, 8.8] | >100 [>100, >100] |
| **DEV 3205 (04:48+04:57)** | bcast | 8377 | 60.2% | 59.1% | 18.0 [15.9, 20.0] | 19.9 [17.6, 21.9] | 19.8 [17.7, 21.6] | 40.0 [35.3, 44.4] | 76.0 [69.8, 81.8] |
| **DEV 6140 (12:46)** | bcast | 2206 | 3.0% | 2.7% | 12.2 [9.3, 15.2] | 11.9 [9.2, 15.1] | 16.9 [13.6, 19.8] | 7.4 [4.5, 10.5] | 93.5 [80.5, >100] |
| wjs01 (TUNING) | tuning | – | 4.5% | 3.7% | 16.9 [9.3, 25.2] | 17.9 [9.4, 26.8] | 19.8 [9.7, 29.7] | 4.4 [2.0, 7.3] | >100 [>100, >100] |

`J10g`/`J10r`: gate-passing / random wrong j10 on the role-0 TCX20 frames; `J10g_all`: the same value on all 15 role-0 frames;
`J9g`: gate-passing wrong j9 where the gate leaves one (it pins role-0 j9 in 236 of 738 and 172 of 297 broadcast groups, and in
most syn-dev groups), else the true j9; `J9r`: random j9. "LSBs reach j10": share of role-0 TCX20 frames whose escape-LSB
region reaches j10; "j10 changes abs(x)": share where the drawn j10 changes a decoded magnitude (mean of 5 draws).

Per-frame view (descriptive, `J10g`; damage = mean LSD below 8 kHz over the frame's window and the next three, which are
concealed; ratio = that damage over the same frames' damage when concealed, `C_100`):

| stream | abs(x) changed: frames / dB / ratio | abs(x) unchanged | all |
|---|---|---|---|
| brahms | 1 / 6.03 / 0.130 | 438 / 3.02 / 0.056 | 439 / 3.03 / 0.056 |
| fishin | 30 / 6.04 / 0.110 | 928 / 2.82 / 0.058 | 958 / 2.92 / 0.060 |
| vibeace | 261 / 5.84 / 0.160 | 355 / 2.90 / 0.088 | 616 / 4.15 / 0.120 |
| nov27 | 11 / 6.20 / 0.336 | 126 / 2.96 / 0.099 | 137 / 3.21 / 0.111 |
| seashore | 10 / 5.55 / 0.127 | 1642 / 3.17 / 0.069 | 1652 / 3.18 / 0.070 |
| wjs04 | 22 / 5.90 / 0.214 | 1078 / 2.89 / 0.083 | 1100 / 2.95 / 0.086 |
| wjs07 | 46 / 6.26 / 0.222 | 1180 / 3.01 / 0.085 | 1226 / 3.13 / 0.089 |
| wjs10 | 11 / 6.31 / 0.225 | 1218 / 2.96 / 0.068 | 1229 / 3.00 / 0.068 |
| wjs13 | 21 / 6.08 / 0.191 | 1337 / 3.13 / 0.069 | 1358 / 3.17 / 0.070 |
| **DEV 3205 (04:48+04:57)** | 4951 / 5.92 / 0.139 | 3416 / 2.89 / 0.087 | 8367 / 4.69 / 0.121 |
| **DEV 6140 (12:46)** | 60 / 6.18 / 0.302 | 2145 / 3.10 / 0.107 | 2205 / 3.19 / 0.110 |
| wjs01 (TUNING) | 49 / 6.06 / 0.169 | 1280 / 3.04 / 0.072 | 1329 / 3.15 / 0.075 |

**What this shows.**
- **The escape-LSB effect is real but capture-specific.** In the 3205 kHz capture (04:48+04:57), escape LSBs reach j10 in
  60.2% of role-0 TCX20 frames and a wrong j10 changes a decoded magnitude in 59.1%; in the 6140 kHz capture (12:46) only 3.0%
  and 2.7%. The verifier's pooled 47% mixes the two. The syn-dev sources sit at 0.2–10.2%, except `vibeace` (49.8% / 42.4%).
- **Frames where j10 changes |x| take about twice the j10 damage, in every stream.** 5.5–6.3 dB per frame (frame + 3 windows)
  against 2.8–3.2 dB where |x| is unchanged, broadcast and syn-dev alike. So the 3205 capture's mean per-frame j10 damage,
  4.69 dB, is about 1.5 times that of the low-LSB syn-dev sources (2.92–3.21 dB) and above `vibeace` (4.15 dB).
- **In EQ-T units:** a wrong j10 on the 3205 capture costs as much as concealing **21.1% (CI 20.1–22.0)** of its role-0 TCX20
  frames (ESR: 18.0%, CI 15.9–20.0), against a syn-dev median of 16.7% (range 13.0–32.4) on LSD. On the 6140 capture it is
  6.2% (CI 1.9–7.2; ESR 12.2%). The 6140 figure is poorly resolved: its `C_2` and `C_5` calibration points are almost equal
  (2.87 and 2.95 dB; `q4_bcast.json`), so EQ-T below 10% is ill-conditioned there; its per-frame ratio (0.110) is in the
  syn-dev range (0.056–0.120).
- **Decisions (protocol):**
  - **D4a: A1's "guess acceptable" tier for TCX20 j10 transfers** to both captures, on LSD and on ESR: a wrong j10 is far
    better than concealing the frames (EQ-T 6–21%, CI upper bounds ≤ 22%).
  - **D4b, magnitude: "mixed" on LSD** (the 3205 capture lies inside the syn-dev range 13.0–32.4, the 6140 capture below it),
    **"within the syn-dev range" on ESR.** By the protocol's rule the broadcast j10 cost is not shown to be larger than
    syn-dev's. The per-frame view says it is larger on the escape-LSB-heavy capture by about the factor its |x|-change share
    predicts.
- **j9 on broadcast.** Where the gate leaves a wrong j9, filling it costs 3.1% / 1.4% EQ-T (syn-dev median 4.9%). A random j9
  costs 14.9% / 8.6% on broadcast against 17.1–37.3% on syn-dev: broadcast j9 bytes appear to carry fewer arithmetic-coded bits
  (consistent with more escape LSBs shifting the sign region earlier; not checked further).

### (b) Syn-dev sources that resemble broadcast in escape-LSB share

By the protocol rule (≥ 25% of TCX20 frames with escape LSBs reaching j10), **one evaluation source is broadcast-like:
`librosa-vibeace`** (50.5% over all roles; the 3205 capture's role 0: 60.2%). No other source exceeds 7.1%
(`j10_broadcast.json` → `part_b`). In the steady-state harness, the j10 fill costs more there than anywhere else:

| j10 cost (LSD below 8 kHz) | `vibeace` (broadcast-like) | median of the 9 evaluation sources |
|---|---|---|
| frame level, `tcx_j10gate − tcx_exact_conceal` | 13.4 points [11.9, 15.2]; **27% of the gain** [24, 30] | 10.4 points; 20% |
| whole-role output, `tcx_role_k5_j10gate − tcx_role_k5` | 13.2 points [11.7, 14.6]; **21%** [18, 23] | 10.4 points; 16% |
| role 1 whole-role, `r1_tcx_role_k5_j10gate − r1_tcx_role_k5` | 3.5 points [2.7, 4.1]; 21% [18, 24] | 2.0 points; 14% |
| j9+j10 gate fill, frame level | 15.8 points [14.3, 17.7]; 32% [29, 35] | 11.6 points; 22% |
| clean background, `clean_tcx_j10gate` | 12.1 points [10.3, 13.7] | 9.5 points |

`vibeace` is one electronic-music clip; one source cannot separate the escape-LSB effect from its other content. Its
Q4 EQ-T (16.3%, CI 14.1–18.6) is close to the syn-dev median. Its per-frame damage (4.15 dB) and its steady-state cost
(13.4 against 10.4 points) are both about a third above low-LSB content. That points the same way as the 3205 capture, whose
per-frame damage (4.69 dB) is about half above.

### What the broadcast measurement can and cannot show

- **Can:** how much a wrong j10 (or j9) damages *role-0* TCX20 frames of real broadcast relative to their exact decode, in the
  receiver's concealment state, with role 0's bytes known from the text side; that frames whose escape LSBs fall in j10 take
  about twice the damage; and that the escape-LSB share depends on the capture (programme), 60% against 3%.
- **Cannot:** the value of TCX20 commits on broadcast (there are no hidden-role labels); the j10 cost inside a whole-role
  commit with the other roles exact (roles 1–3 are concealed in every arm, so the decoder state around each role-0 frame is
  concealment-dominated); anything about roles 1–3's j10; and listening quality. Its unit is relative to concealing role 0's
  TCX20 frames, not A1's clean-history EERF, and the 6140 capture's EQ-T below 10% is poorly resolved. Two captures are two
  programme windows, not a population. Role 0's "truth" is the text-side key, with 11 suspected wrong-key groups excluded.

## Oracle conditions (what a blind receiver would not have)

- **Committed bytes are true (ORACLE).** Every "exact" frame gets the true bytes: A3.1-T (and A3.H in the `hq`/`tcxhq`
  conditions) is assumed exact with zero false accepts. No false accept, wrong prefix or wrong j4–j8 is priced.
- **Gate classes use the truth (ORACLE base).** The gate-passing wrong values are enumerated with every other byte of the role
  true; a receiver would face the same class only after resolving j0–j8 exactly. The truth also guarantees each fill is wrong.
- **`all_exact`, `clean_tcx_j10gate`:** every hidden byte true except the stated fill (ORACLE; upper bound / fine-scale sensitivity).
- **Reference audio:** syn-dev metrics are against the clean decode (truth), as in A1. Q4 metrics are against the exact
  role-0 decode `E`; on broadcast, role 0's "truth" is the text-side key (CRC-supported ks[0..10]), itself a label that is wrong
  in at least 11 of 1,700 DEV groups (excluded).
- **Blind inputs:** TCX20/HQ selection and both eligibility rules (clear mode bytes), concealment, role 0 (text-known).

## Controls

| Control | Result | Receipt |
|---|---|---|
| `all_exact` decode bit-identical to the clean decode | 9/9 evaluation sources (+ tuning 1/1) | `main_eval.json` → `controls` |
| Harness reproduces A1's `steady.json` rows (A1's `conceal` and erasure-calibration rows, same code and seeds) | 110/110 rows identical, max abs diff 0.0 | `main_eval.json` → `controls.reproduces_A1_steady_rows` |
| Calibration curves monotone (LSD lo, LSD hi, ESR) | 9/9 sources, all metrics; Q4 curves monotone on all 12 streams (LSD lo and ESR) | `main_eval.json`, `q4_*.json` → `calibration_monotone` |
| Clear mode byte 0xFC–0xFF equals the probe's TCX20 spectrum decode | 9/9 sources (+ tuning) | `plan_eval.json` |
| Genuine TCX20 frames pass the strict exact gate (truth) | 34,930/34,930 syn-dev eval frames (95% CP upper bound 0.011%); broadcast role 0: 8,377/8,377 and 2,206/2,206 | `counts.json` |
| The pilot on the tuning source ran the whole pipeline before the evaluation split; no protocol change was needed | — | `main_tuning.json`, `q4_tuning.json` |

## Limits

- **Oracle commits.** Every commit is exact with zero false accepts; A3.1-T's failure modes (wrong j5–j8, wrong prefix, false
  accepts that pass the gate) are not priced. A1 shows near misses in TCX20 j0–j8 are worse than concealment, so a false accept
  costs more than an abstention.
- **Composition.** The syn-dev music is TCX20-heavy (81.6% of hidden-role frames pooled) against roughly a third on the
  broadcast; only `nov27-programme` has a broadcast-like family mix. The size of the TCX20 gain on broadcast is therefore not
  measured here; it is bounded between the `nov27` figures and the TCX20-heavy sources' figures only informally.
- **Scale.** In conditions above about 50% the equivalent-erasure scale has only the 50% and 75% calibration points;
  ESR saturates beyond 75% (all `conceal` rows). The clean-background row (`clean_tcx_j10gate`) gives the j10 cost where the
  scale is fine, but it puts the wrong j10 on TCX20 frames only, which no single mask byte does.
- **Eligibility.** The K5 rule is a stand-in for A3.1-T's real eligibility, which that study defines; on these TCX20-heavy
  sources it keeps almost every role (eligibility costs 0.0–5.2 points, `eligibility_loss_tcx`).
- **Gate classes** are computed with every other byte true; the fills are uniform over the class, so they price a blind,
  unranked fill. A fill chosen by a continuity score could do better or worse; not tested.
- **Q4** prices role-0 damage in the concealment state, not a TCX20 commit on broadcast (no hidden-role labels exist there), and
  its unit is relative to concealing role 0's TCX20 frames with roles 1–3 concealed, not A1's clean-history EERF.
- **Sources.** Nine evaluation sources: five tracks of one DPRK light-music album (`wangjaesan-02-seashore`, `wjs-04/07/10/13`),
  three librosa clips and the re-encoded broadcast programme `nov27`. The tuning source `wjs-01` is another track of the same
  album: disjoint audio, but the same ensemble and production (nothing was tuned on its results beyond checking the pipeline).
  Too few, and too clustered, for a population interval. Per-source CIs cover content blocks, draws and calibration seeds only. Draws: 5 per random condition
  (3 for `J10g_all`), 3 calibration seeds (A1's).
- **Metrics** are A1's energy and spectrum measures, with no listening test.
- **Compute: nothing in the protocol was dropped.** 1,400 decodes (tuning 92 + 40, evaluation 828 + 360, broadcast 80) with at
  most 2 worker processes while another study shared the machine. Wall times: plan 34 s + 230 s, broadcast prep 79 s, tuning
  decodes 138 s, evaluation decodes 986 s (main and Q4 cumulative), broadcast decodes 702 s (`seconds` fields of the receipts).

## Data read

- **DEV captures, each file read exactly once** (bytes read once by `broadcast_prep.py`; SHA-256 and parse from the same buffer;
  logged in `results/broadcast_prep.json` → `capture_file_reads`):
  - `contrib/kcbsdrm/reference/sf_2026-11-25_0448KST_3205_hik.bin`: 1 read
  - `contrib/kcbsdrm/reference/sf_2026-11-25_0457KST_3205_hik.bin`: 1 read
  - `contrib/kcbsdrm/reference/sf_2026-11-25_1246KST_6140_merged.bin`: 1 read
  - `contrib/kcbsdrm/keys/keys_2026-11-25.npz`: 1 read
  - `contrib/kcbsdrm/keys/keys_2026-11-25_1246KST_merged.npz`: 1 read

  Everything later reads the derived `cache/bcast_*.npz`. Groups used: unique counters with ks[0..10] all CRC-supported, minus
  the 11 groups listed in `work/a3h/tcx20/results/wrong_key_check.json` (10 in the 3205 capture, 1 in the 6140 capture):
  1,104 and 585 groups.
- **Not read:** no TEST capture or TEST key file (`sf_2026-11-25_2242*`, `sf_2026-11-26_*`, `keys_2026-11-25_2242*`,
  `keys_2026-11-26_*`), nothing under `work/benchmark/`, no syn-test file, no March dump; `scripts/build_mask_benchmark.py`
  was not run. No other file under `contrib/kcbsdrm/reference` or `contrib/kcbsdrm/keys` was opened, read, listed or hashed (one metadata walk is disclosed below).
- **Hygiene incident (metadata only).** At the end, to confirm that nothing outside this directory had changed, one
  `find work/a3h work/handoff-check examples scripts contrib -newer protocol.md -type f` was run. It printed nothing (no file
  there is newer than the protocol), but `find` stats every file under those paths. That includes the TEST captures and key
  files and the March dump(s) under `contrib/kcbsdrm/`, and any sealed file that may sit under `examples/`. Their metadata
  (timestamps) was read by the filesystem walk. No content was opened, read, hashed or listed, and nothing under `work/benchmark/` was walked.
- **Syn-dev:** the ten music streams in `work/phase1/streams/{eval,prior}` (hashes in `results/plan_*.json`). They existed;
  `prepare_streams.py` was not re-run.
- **Imported read-only:** `examples/nov30/byte-sensitivity/steady.py` (and `steady.json`, `impulse-analysis.json` for A1
  context), `work/a3h/tcx20/probe/tcxprobe.py` and the built `tcx_probe` (SHA-256 `05f429eb…`), `contrib/kcbsdrm/scripts/pair_analyze.py`,
  `scripts/evs_candidates.py`, `work/a3h/tcx20/results/wrong_key_check.json`. All runs used `PYTHONDONTWRITEBYTECODE=1` and
  `sys.dont_write_bytecode`. Nothing was written outside this directory except throwaway files in the session scratchpad
  (one timing decode of the tuning source and the extracted table text); no tracked file was touched (`git status` clean).

## Reproduce

```bash
export PYTHONDONTWRITEBYTECODE=1
D=work/a3h2/tcx20-value/scripts
python3 $D/plan.py --split tuning && python3 $D/run.py --split tuning --part all   # pilot (tuning source)
python3 $D/analyze_main.py --split tuning && python3 $D/analyze_q4.py --split tuning
python3 $D/plan.py --split eval                  # gate classes and draws, 9 sources (~4 min)
python3 $D/broadcast_prep.py                     # reads each DEV capture file once (~1.5 min)
python3 $D/run.py --split eval --part all        # 828 + 360 decodes (~16 min, 2 workers)
python3 $D/run.py --split bcast                  # 80 broadcast decodes (~11 min)
python3 $D/analyze_main.py --split eval && python3 $D/analyze_q4.py --split eval && python3 $D/analyze_q4.py --split bcast
python3 $D/analyze_q4.py --summary && python3 $D/counts.py && python3 $D/tables.py
```

## Files

| File | Content |
|---|---|
| `protocol.md` | questions, split, conditions, metrics, decision rules (fixed before the evaluation runs) |
| `scripts/common.py` | paths, A1 harness and probe imports, eligibility, per-window metrics, A1's eq mapping |
| `scripts/plan.py` | frame classes, eligibility, exact-gate classes of j9/j10, every per-draw wrong value, abs(x) changes |
| `scripts/broadcast_prep.py` | DEV capture reads (once each), broadcast streams, role-0 gate classes and draws |
| `scripts/run.py` | all decodes (main conditions and Q4 arms) |
| `scripts/analyze_main.py`, `scripts/analyze_q4.py` | equivalent erasure / EQ-T, bootstrap CIs, decisions |
| `scripts/counts.py`, `scripts/tables.py` | count controls with Clopper-Pearson bounds; the README tables printed from the receipts |
| `results/plan_{tuning,eval}.json` | shares, eligibility, gate-class sizes and pinned counts, LSB and abs(x) shares, input hashes |
| `results/broadcast_prep.json` | DEV inputs (SHA-256), read counts, kept groups, role-0 shares, gate classes |
| `results/rows_{main,q4}_{tuning,eval,bcast}.json` | A1 aggregate metrics for every decode |
| `results/main_{tuning,eval}.json` | Q1–Q3: eq erasure per condition and source with CIs, differences, cost shares, decisions, controls |
| `results/q4_{tuning,eval,bcast}.json`, `results/j10_broadcast.json` | Q4 per stream, and the summary with D4a/D4b and part (b) |
| `results/counts.json` | count controls with 95% Clopper-Pearson intervals |
| `cache/` (intermediate, not a receipt) | per-source plan `.npz`, per-window metric arrays (`pf_*.npz`), broadcast streams with role-0 plaintext frames (`bcast_*.npz`), logs; the E reference PCM written by `run.py` was deleted after the analysis (it is regenerated by `run.py`) |
