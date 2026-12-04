# hq-beam: review of the adversarial critique, and what was changed (2026-12-04)

This records the synthesis-stage check of the adversarial critique of the Q1 and Q2 write-ups
([q1-exact/NOTES.md](q1-exact/NOTES.md), [q2-evidence/NOTES.md](q2-evidence/NOTES.md)). Every
must-fix / should-fix was re-verified here before the [README.md](README.md) was written. Nothing in
the study code or its committed outputs was changed; the corrections live in the README and, for the
one measurement gap, in a new run under `work/hq-beam/`.

**Verification basis.** The critic's own recomputations in `work/hq-beam/critic/` (q1check, q1extra,
q2check, envcheck, emax_spot) were read and re-run, and the driving numbers were spot-checked against
the run files and the committed `results.json`. The critic's numbers all reproduce.

**Data and CPU.** No new data was read (same DEV npz sets, `work/h3/syn`, and the saved v4-k64
outputs the runs already used). The only new compute was the N3 arm (finding 5), run through
`heavy.py` (flock on `work/hq-beam/heavy.lock`, `nice -n 19`, logged to `cpu.jsonl`). Study total
after N3: **1.872 CPU-h** of the 4.0 h budget. Nothing under `contrib/`, no capture recording and no
session E / November 27–28 data was touched. Nothing was committed or pushed.

## Disposition

All eight findings were verified as substantively correct. None was rejected outright. Three carry a
qualification (noted below): an alternative reading must not be allowed to override a label the plan
fixed before the runs, and two post-hoc / in-sample observations are reported as descriptions, not
decisions.

### 1 (must-fix) — the reports frame the key search as the deferred music beam, and omit the deferral reason. ACCEPTED.
- Checked against the sources. The deferred item is H3 README line 57: "The role-2/3 envelope beam
  (stage ii) is not built", because exact envelopes would close only about 0.2 dB (3–5% of the gap).
  The handoff (Issue #6) adds that the music track needs its own registered protocol and a reference
  (November 27 is spent, or a new music capture).
- What ran here is a development measurement of j0..j3 recovery. PLAN §1 says it "decodes no PCM". No
  envelopes were fed to concealment, no dB were measured, nothing was registered.
- The two NOTES conflate the two: q1-exact/NOTES line 74 ("The SYN arms are the roles-2–3 music
  beam ... has now been run") and q2-evidence/NOTES line 44 ("could the music beam be done at the
  same time? Yes, and it was"). The critic's quotations are light paraphrases of these two lines; the
  substance is accurate. Neither NOTES states the deferral's second reason (registered protocol and a
  reference).
- **Change.** The README answers the user's question in the order the critic set out: what was
  deferred (stage ii, the search so roles 2–3 HQ frames can be envelope-shaped as role 1's in H3);
  why (≈0.2 dB ceiling, plus the protocol-and-reference requirement); yes, the search part can and did
  run alongside the rest (0.39 CPU-h SYN, 1.03 CPU-h DEV); what it found; and that the music
  application stays deferred for its value, not for compute.

### 2 (should-fix) — a second reading also makes DEV 7.1 CONSISTENT. ACCEPTED, with a qualification.
- Re-ran `critic/q1extra.py`. Calibrating G6's τ_Δ on the N1 false-commit share over *anchored* N1
  roles only (arguably what "calibrated against wrong-anchor music" means, since 448/950 DEV and
  620/1,082 SYN N1 roles have no anchor and abstain for free): DEV G6 commits 623, exact 579/623 =
  92.9% [90.6, 94.8] → CONSISTENT, with N2 296/950 = 31.2%; SYN 59/144 = 41.0% → still NOT REPRODUCED.
- DEV is thus CONSISTENT under two of three readings: this one, and the runner-up→+∞ reading already
  in the NOTES (86.5%). The plan's literal reading (null over all roles, runner-up absence →
  abstain) gives 84.85% → INCONCLUSIVE.
- **Qualification.** The plan (PLAN 5.3) fixed the all-roles denominator before the runs. The
  README keeps INCONCLUSIVE as the plan-rule label and reports the two CONSISTENT readings as
  sensitivities. It does not let an alternative reading rewrite the fixed-rule label.
- **Change.** The README adds the anchored-N1 reading, states "CONSISTENT under two of three
  readings", and notes that even a reproduced 90% says nothing about false-commit control: the same
  gate commits on 31–49% of roles when the truth is absent (N2).

### 3 (should-fix) — "like-for-like" overstates the issue #6 comparison; "cannot" is over-general. ACCEPTED.
- Confirmed: issue #6's data, denominator and definition of "exact" are unknown, so the comparison is
  not like-for-like. H3 critique item 11 already flagged that this synthetic music has a lower HQ
  share than the broadcast (12% of role-1 slots vs 27% on DEV); here that shows as 3.2 frames/role on
  SYN vs 9.0 on DEV, with 55% of SYN roles at 1–2 frames.
- Re-ran the frame-matched reweighting (`critic/q1extra.py`): matched to DEV's frame-count mix, SYN
  no-gate top-1 is 41.8% (DEV 70.5%) and G6 exactness 60.5% (DEV 84.9%). So SYN is weaker even at
  equal frame count, as the NOTES already says (line 64).
- **Change.** The README says "the closest analogue under our implementation", scopes NOT REPRODUCED
  to this synthetic music under this score model, and says live broadcast roles 2–3 are likely closer
  to DEV (same broadcast words, many HQ frames, anchors at least as good) but their exactness is
  unmeasured.

### 4 (should-fix) — Q2's "No threshold fixes it" sets a stricter bar than rule 7.3. ACCEPTED, as a description.
- Re-ran `critic/q2check.py`. The NOTES sentence requires *every* truth-deleted acceptance flagged
  (100%); rule 7.3 only needs a flag rate ≥ 0.50 (lower bound ≥ 0.30). Under 7.3's actual bar, a
  post-hoc τ_D in [4.42, 6.57) gives 4/49 = 0.082 false flags [0.023, 0.196] and 26/28 = 0.929
  truth-deleted flags — meeting every WORTH ADDING condition in sample.
- The sentence as written is literally true but misleading.
- **Qualification / change.** The planned, pre-specified τ_D (0.911 / 0.759, calibrated on the
  non-P2 calibration roles, which have 8–10 frames) gives 6/49 and keeps **REAL BUT COSTLY**. No
  *pre-specifiable* percentile fixes it (95th → 6/49, 99th → 5/49, both > 0.10). The README says the
  planned τ_D is too low for P2's few-frame roles, and that a post-hoc τ_D of ≈4.4–6.5 would meet 7.3
  in sample — stated as a description, not a decision. The label stays REAL BUT COSTLY, two false
  flags from WORTH ADDING.

### 5 (should-fix) — N3 was dropped without budget pressure. ACCEPTED; N3 was run.
- Confirmed: PLAN 5.2/5.3 lists N3 false-commit rates as reported metrics, and PLAN 8 drops N3 only
  under budget pressure. Q2 was finished at 1.672 CPU-h of 4.0, so there was no pressure.
- **Change.** N3 was run with the exact commands in q1-exact/NOTES ("Not done"), through `heavy.py`.
  New outputs: `work/hq-beam/q1-exact/runs/{syn,dev}-n3.jsonl` (+`.meta.json`) and a fresh analysis
  `work/hq-beam/q1-exact/results-n3.json` (written to a new path so the committed `results.json` and
  its mirror are untouched). The analysis reproduced every main-arm commit/exact/N1/N2 count exactly,
  and added N3: G6 false commits SYN 14/400 = 3.5% [1.9, 5.8] and DEV 9/400 = 2.25% [1.0, 4.2];
  G-both 0/400 on both. N3 enters no decision rule; the README reports it as a description and notes
  it was run during synthesis, later than PLAN 8's order (a deviation not forced by budget).

### 6 (nit) — G-both "DEV passes every condition" depends on pooling. ACCEPTED.
- Confirmed from `critic/q1check.py`: the dev1246 test fold alone has N2 38/346 = 11.0% [7.9, 14.8]
  against 2.6% in calibration, so it fails the N2 ≤ 0.05 condition read per fold. The pooled rule
  passes, as the plan specifies, and the overall label is unchanged (SYN fails 7.2 anyway).
- **Change.** The README keeps the per-fold caveat in the same breath as "DEV passes".

### 7 (nit) — "every reported number is out of fold" needs a caveat. ACCEPTED.
- A test fold's calibration records are scored with the model fitted on the other (test) fold, so
  τ_F and τ_Δ depend very weakly on that fold's truth envelopes through σ. Q2 already discloses this
  (its deviation 10); Q1 does not.
- **Change.** The README carries the same weak-dependence caveat for Q1 as well as Q2.

### 8 (nit) — the model-error split includes ties. ACCEPTED; already accurate in the NOTES.
- From `critic/q1extra.py`: of the SYN wrong top-1s, 3 are search errors, 25 are exact score ties
  with the winner, 938 are strictly lower (DEV: 1 / 7 / 272). The NOTES already say the model error
  "scores at least as high as the truth" (line 66), which is correct; "strictly higher" would be
  938/966.
- **Change.** The README uses the accurate "at least as high" phrasing. No substantive correction was
  needed.

## Checks that found nothing (consistent with the critic's "no finding" list)
- The headline labels, thresholds, G6 / G-both pooled and per-fold counts, the no-gate strata, the
  margin curve, the (j0,j1)-exact counts, G264 power, and the Q2 τ_D / C / false-flag / n_td numbers
  all reproduce.
- Re-running the committed `analyse.py` over the six original arms plus the two new N3 arms returned
  byte-for-byte the same main-arm numbers (see finding 5).
- No breach of the data or CPU rules was found, here or in the study runs.
