# Consult memo · music (TCX20 and HQ) strategy before upstreaming (2026-12-05)

Reviewer memo, development context. It decides and registers nothing.

**Read:** `examples/dec05/music/MAP.md` and `README.md`, `docs/prior-art-2026-12-05.md`, `docs/iq-only-roadmap.md` (December 5 section, track table, A1/A2), `docs/handoff-2026-12-05.md`, `examples/dec05/reflabel/README.md`, `docs/consult/mythos-next-direction.md`, `examples/nov30/a3h/tcx20/README.md`, `examples/dec01/a3t-v2-e1/addenda.md` and `results/dev_summary.json`, `examples/dec01/roles23-design/design.md` (sections 11–12 and the outline), `examples/nov30/a3h2/hq-stage2/README.md`, `examples/dec04/hq-beam/README.md`, `examples/nov30/byte-sensitivity/results.md`, `docs/nov27-mask-validation.md`, `examples/dec04/scheduler/DESIGN.md:55-69`, and the two mask tables in `dumps/`.

**Not verified.** The container I ran in has no `work/` directory. So the state of the rebuilt TCX20 probe, the syn-dev streams, the devsets and the December 4 keyed captures is as the request states it, and I ran no experiment. Figures marked *(estimate)* are my arithmetic or judgement, not measurements.

**Hygiene.** I did not deliberately open, list or hash `contrib/kcbsdrm/reference/` or `contrib/kcbsdrm/keys/`. One disclosure: two recursive `grep` runs from the repository root (for `nov19-measured-masks` in `*.md`, and for `stable-music` in `*.py`/`*.md`) walked the whole tree, `contrib/` included. They were limited to those file names, printed nothing from `contrib/`, and nothing from there is used here. The owner should judge whether that matters. Session E, November 27/28 and listener v3 were not touched; November 27 figures below are quoted from the MAP as descriptive.

## Summary

1. **The 25% line is not reachable IQ-only in two weeks, and probably not this winter.** It needs about 70–80% of hidden role-groups exact on all three hidden roles, in both families. The best measured pieces multiply to roughly 35% for role 1 and 15–25% for roles 2–3 *(estimate)*. The gap is structural (too few gate frames per role), not a matter of search effort.
2. **Use a different bar for upstreaming: "music covered" means handled deliberately, safely and measured, not "music sounds good".** Section 2 gives six conditions. The project can meet them in about two weeks. The 25% line stays the research target.
3. **Order of work:** free truth first (role 0 and role-1 `j0..j4` posed as hidden), the coverage floor second, then IQ-only kill tests in the order HQ-rich roles, TCX20 roles 2–3 front end, `j10`. Reference labels and the song library start with an owner decision today but are built only if a solver survives.
4. **Tonight:** an eligibility-ceiling census (minutes), a real-geometry front-end test on role 1 (hours), and the hybrid render with real gap patterns (hours, once syn-dev exists).

## 1. Is the 25% line reachable IQ-only?

**What the line requires** (`examples/dec05/music/MAP.md`, "The gap"; November 27 words, spent, descriptive):
- Role 0 only is 62.6%. Any three roles give 27–28%. Only all four give 0%.
- Each added role is worth more than the last (13.2, 21.8, 27.6 points). So partial progress pays little: a perfect role-1 solver alone moves 62.6 to 49.4.
- About 70% of hidden role-groups must be exact with `j10` exact, about 80% with a `j10` fill, at no more than about 5% wrong commits.
- HQ is needed at the census mix, and one missing group in ten costs 39.8% even with every word exact.

**What the best measured pieces give.**

| piece | measured | source |
|---|---|---|
| TCX20 role 1, eligible roles at 6 or more gate frames | 49.3% (3205 kHz), 25.3% (6140 kHz) of keyed DEV groups | MAP, "Capability against requirement" |
| TCX20 role 1, truth kept by the width-5 beam, role 0 posing as role 1 (reference 80 ms away) | 272 of 544 at m = 6, 294 of 514 at m = 7; 18 of 187 at 6140 kHz, m = 4 | `examples/dec01/a3t-v2-e1/results/dev_summary.json`, `truth_in_beam` (checked) |
| The same on syn-dev with the real 20 ms geometry | 132 of 170 roles exact `j5..j8` | `docs/iq-only-roadmap.md`, track table |
| TCX20 `j9` / `j10` | `j9` barred on broadcast; `j10` has no evidence type | E1 addenda; MAP item (5) |
| TCX20 roles 2–3 | design only; true `j5..j7` in the beam in 1 of 4 roles; `j4` top-1 0.39 and top-5 0.60 on real broadcast role 1 | `examples/dec01/roles23-design/design.md` §11; `examples/nov30/a3h/tcx20/README.md` §3c |
| HQ role 1 | 1 exact / 0 wrong / 19 abstain with the floor; 3 of 4 exact without it at 9 or more LR frames | `examples/nov30/a3h2/hq-stage2/README.md` |
| HQ-rich roles (9 or more LR frames) | about 28% of roles, holding 77.8% of hidden HQ words | MAP, "HQ-favourable regime" |

**The arithmetic** *(estimate; the bases differ between rows, so experiment 1 below replaces this with a count)*.
- TCX20 role 1: eligibility 25–49%, times truth-in-beam 0.5–0.8, gives 13–38% of TCX-bearing role-groups, and only for `j5..j8`.
- HQ role 1: 78% of words sit in eligible roles, times a hand-on rate near 0.65, times an acceptance rule that does not exist yet.
- Roles 2–3 multiply both by a front end that must also find `j0..j4`. Its `j4` step alone is at top-5 0.60 on real broadcast.
- Net: about 35% of role-1 and 15–25% of role-2/3 music role-groups in the best case, against 70–80% required on every role.

**Why this is structural.** Acceptance rests on exact gates pooled over a role's 15 frames. A role with too few gate frames cannot be accepted safely however good the search is: E1 leaked at m = 4 (29 of 624) and m = 5 (4 of 572). Eligibility is therefore a ceiling on coverage, and it sits below the requirement. Roles 2–3 test about K = 64 times more hypotheses per role than E1 did, so they need more gate frames than role 1, not the same number. Only a new acceptance evidence type, or a reference, lifts that ceiling.

**My estimates.**
- 25% inside keyed groups, IQ-only, at the census mix, within two weeks: under 2%.
- The same with the evidence types known today, at any time: about 5–10%.
- Realistic in two weeks if every kill test passes: exact commits on roughly 5–15% of hidden music role-groups, worth about 3–6 points, so about 57–60% against 62.6% today. The audible change in that period comes from the coverage floor, not from recovered bytes.
- With a clean same-performance reference: November 27 accepted 7 of 15 TCX-only group-positions (`docs/nov27-mask-validation.md`). A reference-assisted render could reach 25% on favourable TCX-heavy passages. That is development truth and an optional mode, not something an upstream decoder can depend on.

**Intermediate states worth shipping.**
1. A complete, safe music policy with the coverage floor (section 2). This is the upstream state.
2. An erasure-aware TCX20 decode, so exact `j0..j8` can be used without guessing `j9`/`j10`.
3. Exact-or-abstain committers behind a flag, off by default until they pass a registered wrong-commit bound.
4. The truth harness and a frozen measurement protocol. Every later claim needs them.

## 2. What "music covered" should mean

The owner's rule is that music must be covered before any upstream contribution. I would define covered as the six conditions below (call it **M1**) and keep the 25% line as a separate research milestone (**M2**). Making M2 the bar means no upstream contribution while no measured component is within a factor of two of what M2 needs.

**M1: music covered.** All six must hold.

1. **Complete policy.** Every cell of (role, family, key state, reception gap) has a named rule: exact, committed, partial decode, concealed, or estimator. It extends the table in `examples/dec04/scheduler/DESIGN.md:55-66`. No cell is left to decoder default. Mixed speech-and-music roles are included.
2. **Never worse than the simple alternatives.** On real-broadcast music, per programme, the shipped policy scores no worse than conceal-only and no worse than the estimator alone. This holds on both LSD- and ESR-equivalent erasure, inside keyed groups and end to end, with a block bootstrap over stretches.
3. **Gaps defined and measured.** Unkeyed groups and reception gaps use the stated gap rule. Gap frames are scored separately. The end-to-end figure at the capture's real key coverage is within 3 points of the worse of "inside keyed groups" and "estimator alone". Today it is over 75% (MAP: 14.28 dB with 2 of 10 groups unkeyed).
4. **Wrong commits bounded.** A committing solver is on by default only after 0 wrong in at least 300 commits on fresh truth (one-sided 95% bound 1%), and 0 accepts in at least 300 truth-deleted pools. Counts are per capture and on both frequencies, not pooled. This matches the E2/E3 bar already in the roadmap. A solver that has not passed ships switched off.
5. **Real-broadcast truth with controls.** Measurements cover at least three music programmes from at least two sessions, one TCX-heavy and one HQ-heavy, with the HQ share reported. Truth is role-0-as-hidden at minimum. Any reference label carries pseudo-hidden validation and shifted-reference nulls. The protocol is committed before its data.
6. **Honest label and a listening check.** The documentation gives the music figure inside keyed groups with key coverage beside it, and says that one word in four is exact. In a blind A/B on at least 20 music excerpts, listeners do not prefer conceal-only to the shipped policy.

**Why condition 6.** The 25% scale is close to exact-or-nothing: true bin magnitudes with a phase reconstruction score 37.75% (MAP, approach 9). No listening test has been run on music (`examples/nov30/byte-sensitivity/results.md`, Limits). A render can become less unpleasant without moving LSD, and the reverse.

**M2: music good.** 25% equivalent erasure inside keyed groups on registered real-broadcast truth. Keep reporting against it; do not gate upstreaming on it.

## 3. Ranking

| rank | line | MAP approach / prior-art item | verdict |
|---|---|---|---|
| 1 | **Free truth: role 0 and role-1 `j0..j4` posed as hidden** | approach 1(a), Tier 0 | Do first. Exact truth, no new data, feeds every line below |
| 2 | **Coverage floor and safe policy**: hybrid render, erasure-aware `j9`/`j10` decode | approach 8; approach 5(iv) | Do this week. Required by M1, almost no research risk |
| 3 | **HQ in HQ-rich roles**, role 1 first; mixed-role joint gate | approach 4; prior-art items 4 and 8 | Best IQ-only bet for whole-role exact commits |
| 4 | **TCX20 roles 2–3**: front-end test, then the checkpointed probe, LSF chooser, role chaining, the 32-hit discard | approach 3; prior-art items 1 and 2 | Gate behind the front-end test. Do not build the probe first |
| 5 | **Reference labels and the song library** | approaches 1(b) and 7; prior-art item 5 | Ask the owner for the data status now. Build the labeller only if rank 3 or 4 survives |
| 6 | **TCX20 role 1 v3** | approach 6 | By-product of rank 1. Small alone; needed as role 2's neighbour |
| 7 | **Blind `j10` sign evidence** | approach 5(i)–(ii); prior-art item 3(b) | One bounded kill test. Low prior |
| – | Cross-airing identity; keyless estimators | approaches 2 and 9 | Closed. Approach 2 was refuted today (`examples/dec05/music/README.md`) |

**Truth first (a), solvers (b) or the floor (c)?** Truth first, but the free kind. Then the floor. Then solvers as kill tests, not builds.

- **Rank 1.** Role-0-as-hidden gives exact labels for both families tonight. Its reference is 80 ms away, so its ranking results are conservative, while its gate statistics are exact. Add a second pose the MAP does not list: hide role 1's `j0..j4`, which the text reveals. Role 1 follows an exact role 0 by 20 ms, the mirror of role 3 before the next role 0. That is real geometry and real truth for the roles 2–3 front end, on every keyed group. `examples/dec04/hq-beam/data.py` already uses this pose for HQ envelopes, and `examples/nov30/a3h/tcx20/README.md` §3c for TCX20 `j4`.
- **Rank 2.** The gap penalty is larger than anything a solver will return in two weeks. An erasure-aware decode (zero or attenuate lines whose magnitude or sign depends on an unknown byte) turns exact `j0..j8` into usable audio without a `j9` commit, which E1 bars. On syn-dev, exact `j0..j8` with random late bytes scores 36% against 64% concealed and 10% with `j9` exact (`examples/nov30/byte-sensitivity/results.md`, steady state), so there is room. Its share is unmeasured.
- **Rank 3 above rank 4.** This departs from the prior-art note, which puts the new value on the TCX20 side. My reasons:
  - HQ has no unresolvable byte. Its `j10` is 6 TCQ tail bits and 2 fine-gain bits, the gate pins it to a small class, and a wrong value costs 1 EERF. TCX20 role 1 has `j9` barred and `j10` blind.
  - In roles with 13–15 HQ frames the termination gate left 0 false survivors of 2^22 (MAP), and the envelope beam's top-1 on DEV is 96.4% at 10–15 frames (`examples/dec04/hq-beam/README.md`). A wrong envelope desynchronises the TCQ parse, so the gate can do the accepting that the envelope gate G6 could not.
  - The earlier HQ failures came from synthetic sets with 3.2 HQ frames per role. DEV has 9.0. HQ has never been run where it is favourable.
  - Risk: the evidence is thin (3 of 4 roles), and the stateless probes may mis-gate frames that depend on `last_core` history. The positive control in experiment 4 checks that.
- **Rank 4.** Roles 2–3 are needed for any pass of M2, but the only real-broadcast front-end number is weak (`j4` top-5 0.60). Spend hours on the front-end test before days on the checkpointed probe. If it passes, adopt the prior-art recipe as written: solve the 14 invisible LSF bits last with an LSF chooser, chain R1 → R3 → R2, and discard prefixes with more than 32 tree hits.
- **Rank 5.** In my earlier memo I put music labels first. I now put the free labels first, because the December 4 window fits only two music groups and every other reference needs new data or an owner decision. Reference labels remain the only truth for real roles 1–3 at 20 ms, for `j10` of roles 1–2, and for pricing a realistic policy. Three things can start today at no build cost:
  - the owner's ruling on the Internet Archive items and November 19;
  - a check that the streams still work (the prior-art note reports an access code);
  - the recurrence check of approach 7 (kill under 20% of DEV music minutes).
- **Rank 6.** At full exactness role 1 TCX20 moves 62.6 to 51.1, and at measured eligibility perhaps 3–6 points. Rank 1's harness reproduces its numbers anyway.
- **Rank 7.** `j10` holds the last sign bits of the frame, which I read as the highest nonzero lines (not verified against the source). Those are the least predictable from a neighbour, and issue #4 reports flat boundary metrics. I put the chance of a usable blind ranking at 15–20%. With a reference the signs are readable (257 of 259 on November 27).

## 4. Experiments

Data status is as the request gives it; I could not check it. All data here are development data and nothing below is a registered test. Fix each kill criterion in a committed plan before the run.

### Experiment 1 · Eligibility-ceiling census (tonight; coding about 1 h, run time minutes)

**Question.** What share of hidden music words lies in role-groups that any gate-accepted solver could commit? This turns the estimate in section 1 into a count and decides whether M2 is an IQ-only goal at all.

- **Data.** `work/devsets/dev0448.npz` and `dev1246.npz` (present), the December 4 keyed captures. Only clear mode bytes of all four roles, plus the ctx-HM flag where known (roles 0 and 1).
- **Method.** For each (group, hidden role) count TCX20 frames, gate frames (TCX20 without ctx-HM; for roles 2–3 give bounds from the group's ctx-HM rate in roles 0–1) and HQ LR frames. Report, weighted by transform words and per capture and role, the share in:
  - T6: at least 6 gate frames (E1's safe point for role 1);
  - T8: at least 8 (my allowance for 64 times more hypotheses in roles 2–3, to be calibrated);
  - H9 and H13: at least 9 and 13 LR frames;
  - the unions, and a joint class with at least 4 gate frames and at least 5 LR frames.
  
  Repeat on all received groups, keyed or not, since the mode bytes are clear.
- **Controls.** Reproduce the MAP's figures first: role 0 is 25.0% of music words (16,491 of 65,985 and 5,240 of 20,959); TCX20 eligibility 49.3% / 25.3% at 6 gate frames on the role-0 proxy; 513 / 518 / 512 of 1,805 groups with at least 9 LR frames.
- **Kill.** If the lenient union (T6 ∪ H9) is under 70% of hidden music words on both DEV captures, M2 is declared out of reach for gate-accepted IQ-only commits. Solver work then continues only as opportunistic exact commits under M1. If it is 70% or more on one capture, M2 stays a goal for that content class.
- **My forecast.** 45–65% at 3205 kHz, 30–45% at 6140 kHz.

### Experiment 2 · Roles 2–3 front end on real geometry: role 1 with `j0..j4` hidden (tonight to tomorrow; about 4 h coding, 1–2 CPU-h)

**Question.** Does the front end of `examples/dec01/roles23-design/design.md` §6.2 put the true `j0..j4` in a set of 64 on real broadcast? This is the roadmap's own gate for roles 2–3, measured where truth and geometry are both real.

- **Data.** DEV role-1 TCX20 roles with at least 5 scored cycles (805 cases in `examples/nov30/a3h/tcx20/scripts/l2_broadcast_role1.py`). Truth is `ks[11..15]`. The rebuilt TCX20 probe (hash `05f429eb…`) suffices; the front end does not enumerate `(j8, j9)`.
- **Method.** Hide `j0..j4`. Then:
  - predict the header bits from the previous slot's mode octet;
  - rank `j2` by the LTP prior with the 4 clear lag bits (`scripts/explore_ltp_prior.py`);
  - rank `j3` by IGF continuity against role 0;
  - rank `j4` by determined-line continuity;
  - leave the 14 invisible LSF bits out of the search.
  
  Report truth-in-set at K = 8, 64 and 256, split by frame count and capture. Separately, pick the 14 LSF bits with an LSF-continuity chooser plus the LVQ range check and report exact rates for `j0` b2–b7 and for `j1`.
- **Controls.** A shuffled reference (role 0 from another group): the continuity steps must fall to their prior-only level. Exclude the 11 groups that fail the codec gates under their text keys (`examples/nov30/a3h/tcx20/README.md` §3a). When syn-dev is back, run the same code there in both geometries, to calibrate role-0-as-hidden results.
- **Kill.** Truth-in-set under 40% at K = 64: stop TCX20 roles 2–3 and do not build the checkpointed probe. At 70% or more: build it (1–2 days) and run role 3. In between: one iteration at K = 256, only if the projected cost with the checkpointed probe stays under 30 CPU-min per role. LSF chooser: keep at 80% or more of roles with `j0` b2–b7 exact, drop under 50%.
- **My forecast.** 25–45% at K = 64, near the kill line.

### Experiment 3 · Coverage floor with real gap patterns (tonight once syn-dev is regenerated; under 1 day)

**Question.** Does the hybrid remove the gap penalty, and which fill is best inside keyed groups?

- **Data.** The syn-dev music streams (`work/phase1/streams`, being regenerated), with keyed/unkeyed group patterns taken from the DEV and December 4 captures and imposed on them. Real patterns matter because fades are bursty. November 27 only as a descriptive check afterwards.
- **Arms.** (a) today's policy: role 0 exact, the rest concealed, gaps concealed. (b) the estimator alone (`scripts/listen_kcbs_iq.py --stable-music`). (c) hybrid: (a) inside keyed groups, the estimator in unkeyed groups and gaps. (d) role 0 exact with the estimator in hidden roles inside keyed groups too. Score with `examples/nov30/byte-sensitivity/steady.py`'s calibration, separately for keyed and gap frames and end to end, with ESR beside LSD.
- **Controls.** The zero-gap pattern must reproduce A1's 64% for arm (a). Arm (c) must equal arm (a) on keyed frames wherever the decoder state allows; report the difference at the joins.
- **Kill.** Drop the hybrid if (c) does not beat (a) on gap frames (the MAP's criterion), or if the joins cost more than the gaps gain end to end. Drop (d) unless it beats (a) inside keyed groups by 2 points or more.
- **Follow-on, about 1 day.** Erasure-aware `j9`/`j10` decode using the probe's per-line dependency masks, priced in the same harness with exact `j0..j8`. Keep it only if its cost is under two thirds of the random fill's cost.

### Queued

4. **E1-HQ** (after `hq_enum_probe` is rebuilt, under 1 day; a few CPU-h). DEV role 0 posing as role 1, roles with at least 9 LR frames.
   - Measure: truth passes the gate when decoded from reset (positive control for history dependence); the d2 hand-on rate; wrong-prefix survivors against frame count; a pool-relative acceptance rule with the truth removed.
   - Kill, as in the MAP: hand-on under 60%, or any wrong accept in truth-removed pools at 13 or more LR frames.
5. **Blind `j10` kill test** (1 day, syn-dev, oracle `j0..j9`). Rank the 256 values per role-group by overlap consistency with the exact role 0. Kill at top-1 under 0.3. The MAP's "within 2/256 of the shuffled control" would let a useless score live.
6. **Song-library recurrence check**, once the owner has ruled on the data.

### Two-week shape

| days | work |
|---|---|
| 1–2 | experiments 1–3; rebuild the HQ probes; owner rulings on archives and November 19 |
| 3–5 | E1-HQ; erasure-aware decode; `j10` kill test; draft the M1 protocol |
| 6–9 | build whichever solver passed; the reference labeller only if the recurrence check passed |
| 10–14 | a fresh music-hour capture under the frozen protocol; M1 measurements and write-up |

The registered capture needs no reference. Role 0 and role-1 `j0..j4` posed as hidden give exact truth on any fresh recording, so it does not depend on the streams being available or on the DRM carrying a streamed programme.

## 5. What I think is wrong or missing in the map

1. **It never multiplies its own numbers.** Eligibility, search retention and acceptance are listed separately. Their product is the finding (section 1; experiment 1).
2. **"Leak-safe at m ≥ 6" is quoted too strongly.**
   - It comes from one capture. Clustered by source the effective sample is about 10, and the one-sided bound is 0.26, not 0.0055 (`dev_summary.json`, `clustered_upper95`).
   - The 6140 kHz capture was tested only at m = 4 (0 of 187).
   - The count holds for role 1's hypothesis count and does not transfer to roles 2–3 (approach 3) or to joint gates. The design note budgets a leak calibration; the MAP drops it.
3. **The truth fails the strict gate in 3–4% of 3205 kHz roles** (17 of 544 at m = 6; 27 of 627 whole-role). The MAP reports this only as the `j9` bar. It is also a floor under every TCX20 gate solver: where the truth is rejected, any survivor is wrong. It needs explicit handling of ctx-HM overflow frames.
4. **Tier 0 omits role-1 `j0..j4` as hidden.** It is the only free truth with the real 20 ms geometry, and it gives a 40-bit check on any role-2/3-style commit.
5. **Tier 2 ties the registered test to a reference recording.** It does not need one (two-week shape, above). Reference labels are then a second, independent truth, not a precondition.
6. **The metric goes unquestioned.** One LSD-based scale, close to exact-or-nothing, with no listening test and no second metric beyond a mention of ESR. A coverage bar needs both (M1 condition 6).
7. **An estimator inside keyed groups, anchored on exact role 0, is not listed.** Approach 9 closes keyless estimators that stand alone, and approach 8 uses the estimator only in gaps. Role 0 with full coverage (8.36 dB) and the estimator alone (8.92 dB) are close, so the combination is worth one arm (experiment 3, arm d). Separately, `examples/dec04/scheduler/DESIGN.md:66-69` still advises switching to the estimator for music on the strength of 14.28 dB, which the MAP shows was a coverage artefact. Correct that note.
8. **Existing November 19 masks are not counted.** `dumps/nov19-measured-masks.json` holds 85 role-1, 20 role-2 and 17 role-3 masks, with all three hidden roles in 14 groups (my count). They are estimates, not truth, and November 19's status is undeclared. If the owner allows it, they are the cheapest regression set for a music labeller and a second descriptive ladder.
9. **Stream references are assumed good enough for sign labels.** November 27 used FM and CD copies. Whether a roughly 195 kb/s AAC stream keeps sign-level detail to several kHz is untested, and stream access itself is uncertain (`docs/prior-art-2026-12-05.md`, "Claims to verify"). The reference-assisted FCB study proposed for speech needs the same sub-sample alignment and equaliser, so build that tool once for both.
10. **The costs do not fit two weeks if run as listed.** The labeller (2–4 days), the checkpointed probe (1–2), the front-end study (1), the HQ rebuild and run, the `j10` study (1–2), v3 (1) and the hybrid (1) need the gating order of section 3, or most of the fortnight goes on builds whose kill tests were never run.

## Where I disagree with the project

- **"Music must reach the 25% line before upstreaming" should not be the reading of the owner's rule.** Use M1. Upstream decoders gain exact role-0 audio, text and a safe, documented music policy now; M2 can follow as an update.
- **TCX20 should not stay ahead of HQ by default.** On real broadcast, HQ-rich roles are where whole-role exact commits look most reachable.
- **Do not build before the kill tests.** The checkpointed TCX20 probe and the reference labeller are both good engineering and both premature tonight.
