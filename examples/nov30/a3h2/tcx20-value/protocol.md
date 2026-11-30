# Protocol: what exact TCX20 bytes buy in A1's steady-state harness, and what the j9/j10 fill costs

Fixed on 2026-11-30 before any evaluation-split decode was run. Study directory `work/a3h2/tcx20-value/`
(untracked). Development measurement; not a registered A1 re-run. Any change made after the evaluation runs
start is listed at the end under "Amendments", with both versions reported.

## Questions

- **Q1 (value).** In A1's steady-state harness, how much equivalent erasure do exact TCX20 hidden-role frames
  remove, compared with the same policy without the commits (concealment for every uncommitted hidden-role frame)?
- **Q2 (fill cost).** How much of that gain is lost when j10, or j9 and j10, are filled with a wrong value
  (random, or a wrong value that passes the exact TCX20 gate) instead of resolved?
- **Q3 (25% line).** Does any condition reach A1's 25% equivalent-erasure line, on LSD below 8 kHz or on ESR?
- **Q4 (broadcast-like j10).** On DEV broadcast role 0 (exactly known), how much does a wrong j10 (and,
  separately, a wrong j9) on the TCX20 frames damage the decode, relative to the exact decode and in units of
  concealing those frames, and how does that compare with syn-dev music under the identical construction?
  Which syn-dev sources (if any) resemble broadcast in escape-LSB share, and what does j10 cost there?

## Data and split (by source)

- **Tuning source (pipeline development and pilot only):** `prior/wjs-01-happy-country`. Its numbers are reported
  separately, labelled TUNING, and do not enter any evaluation summary or decision.
- **Evaluation sources (9):** A1's five music sources (`eval/librosa-brahms`, `eval/librosa-fishin`,
  `eval/librosa-vibeace`, `eval/nov27-programme`, `eval/wangjaesan-02-seashore`) and four further syn-dev music
  sources (`prior/wjs-04-merry-laughter`, `prior/wjs-07-wellside`, `prior/wjs-10-return-voyage`, `prior/wjs-13-cuckoos`).
  Speech sources are not used (TCX20 is almost absent in speech: 69 frames in the TCX20 study).
- **Broadcast (Q4 only, evaluation only, no tuning on it):** DEV captures `sf_2026-11-25_0448KST_3205_hik.bin` +
  `sf_2026-11-25_0457KST_3205_hik.bin` (keys `keys_2026-11-25.npz`) and `sf_2026-11-25_1246KST_6140_merged.bin`
  (keys `keys_2026-11-25_1246KST_merged.npz`). Groups used: unique counters with all of ks[0..10] CRC-supported,
  minus the 11 groups in `work/a3h/tcx20/results/wrong_key_check.json`. Each file is read once (bytes read once,
  SHA-256 and parse from the same buffer); reads are logged in `results/broadcast_prep.json`.
- No TEST capture, sealed file, syn-test or March dump is opened, listed, stat-ed or hashed.

## Frame classes (all blind: from the clear mode byte)

- **TCX20 frame:** mode byte 0xFC–0xFF. **HQ frame:** mode byte 0xF8–0xFB. A control checks that every TCX20 frame
  decodes as TCX20 spectrum in the probe (kind 1) on the clean streams.
- **TCX20 eligibility (A3.1-T scope, "K5"):** role r ∈ {1,2,3} of a group is TCX-eligible if in at least 5 of its 15
  cycles both the role-r frame and the same-cycle role r−1 frame are TCX20 (the L2 continuity test's pairing rule,
  with the transition-frame exclusion dropped because bit 8 is masked for roles 2–3).
- **HQ eligibility (A3.H scope):** at least 5 frames with mode byte 0xF8 in the role (as in `work/a3h/a1-value`).

## Wrong values (all with every other byte true: ORACLE base)

Per (draw d, group g, role r), seeded by (source, d):
- **j10 random:** uniform nonzero XOR on payload byte 30 (mask j10), roles 1–2 only (role 3 j10 is clear).
- **j10 gate:** uniform over the nonzero XORs for which every TCX20 frame of (g, r) passes the strict exact TCX20 gate
  (`tcxprobe.canonical(strict=True)`, all other bytes true). If no wrong value passes, the true value is used and the
  case is counted ("pinned by the gate").
- **j9 random / j9 gate:** the same for payload byte 27 (mask j9), roles 1–3, with j10 true in the class enumeration.
- **j9+j10 gate:** j9 drawn from the j9 gate class and j10 from the j10 gate class, then the pair is checked jointly
  on all TCX20 frames of (g, r); up to 64 redraws; if no passing wrong pair is found, j9 falls back to the truth
  (counted) with j10 from its class.
- The XOR is applied to the frames a condition decodes exactly: TCX20 frames only in frame-level conditions, all
  15 frames of the role in whole-role conditions (a wrong mask byte acts on all 15 frames).

## Conditions (syn-dev, Q1–Q3)

Every group in A1's receiver state (role 0 exact, role 1 j0..j4 exact, role 3 j10 clear). Hidden-role frames are
exact, filled (XOR as above) or erased (concealed). Decoded from reset by stock `EVS_dec -q 32` through A1's
`steady.decode`; compared with the clean decode.

| Condition | Hidden-role frames exact | Fill | Draws |
|---|---|---|---|
| `conceal` | none (A1 code, A1 seed) | – | 1 |
| `all_exact` | all (control, must be bit-identical) | – | 1 |
| `tcx_exact_conceal` | every TCX20 frame of roles 1–3 | – | 1 |
| `tcx_j10gate` / `tcx_j10rand` | as `tcx_exact_conceal` | j10 gate / random | 5 / 5 |
| `tcx_j9j10gate` / `tcx_j9j10rand` | as `tcx_exact_conceal` | j9+j10 gate / random | 5 / 5 |
| `tcx_k5_conceal` | TCX20 frames of TCX-eligible roles | – | 1 |
| `r1_tcx_exact_conceal` | every TCX20 frame of role 1 | – | 1 |
| `r1_tcx_j10gate` / `r1_tcx_j9j10gate` | as `r1_tcx_exact_conceal` | j10 gate / j9+j10 gate | 5 / 5 |
| `r1_tcx_k5_conceal` | TCX20 frames of role 1 when TCX-eligible | – | 1 |
| `hq_exact_conceal` | every HQ frame of roles 1–3 (reference for additivity) | – | 1 |
| `tcx_hq_exact_conceal` | every TCX20 and HQ frame of roles 1–3 | – | 1 |
| `tcx_role_k5` | all 15 frames of TCX-eligible roles | – | 1 |
| `tcx_role_k5_j10gate` / `_j10rand` / `_j9j10gate` | as `tcx_role_k5` | on all 15 frames | 5 / 5 / 5 |
| `r1_tcx_role_k5` | all 15 frames of role 1 when TCX-eligible | – | 1 |
| `r1_tcx_role_k5_j10gate` / `_j9j10gate` | as `r1_tcx_role_k5` | on all 15 frames | 5 / 5 |
| `tcxhq_role_k5` | all 15 frames of roles that are TCX- or HQ-eligible | – | 1 |
| `clean_tcx_j10gate` | all hidden frames exact; j10 gate fill on TCX20 frames of roles 1–2 only (sensitivity on a fine scale; not a realizable single mask byte) | j10 gate | 5 |
| `erasure_p` | A1 calibration, p ∈ {0,2,5,10,25,50,75}%, A1 seeds 0–2 | – | 3 |

## Metrics and statistics (Q1–Q3)

- Equivalent i.i.d. frame erasure exactly as A1 and `work/a3h/a1-value`: per source, mean calibration curve over
  A1's three seeds, monotone envelope, linear interpolation, "> 75%" beyond the last level.
- **Primary metric: LSD below 8 kHz** (A1's music metric). Secondary: ESR (A1's 25% line is "ESR or LSD") and LSD above 8 kHz.
- 95% intervals: per source, percentile bootstrap (2,000 replicates) jointly resampling 1.2 s blocks of 60 output
  frames, the condition's draws and the three calibration seeds; differences are paired (same resample).
  Pooled: median over the 9 evaluation sources, and a hierarchical bootstrap of the mean over sources.
- **TCX20 share** of hidden-role frames per source is reported.

## Decision rules (fixed now)

- **D1 (TCX20 commits have value):** yes if `conceal − tcx_exact_conceal` (LSD lo) has a paired 95% CI above 0 in at
  least 7 of the 9 evaluation sources. The same count is reported for `tcx_k5_conceal`, `r1_tcx_*` and `tcx_role_k5`.
- **D2 (fill cost):** for each fill F against its exact counterpart X, cost share = (eq(F) − eq(X)) / (eq(conceal) − eq(X)),
  per source and as the median over sources. A fill is **cheap** if the median cost share is ≤ 10% and the fill
  condition's own gain over `conceal` has CI > 0 in at least 7 of 9 sources; **costly but positive** if the median
  share is > 10% and the gain CI > 0 in at least 7 of 9; **not acceptable** otherwise.
- **D3 (25% line):** a condition **reaches** the line in a source if its point estimate is < 25% on LSD lo or on ESR
  (metric named); **robustly** if the CI upper bound is < 25%. Reported for every condition and source.
- **D5 (additivity, descriptive):** gain of `tcx_hq_exact_conceal` against the sum of the TCX20-only and HQ-only gains.

## Q4: broadcast-like j10 (fixed now)

**Construction (identical on broadcast and on every syn-dev source):** role 0 is the target; roles 1–3 are erased in
every arm (the real receiver state for role 0 when no hidden byte is recovered). One stream per broadcast capture:
the kept groups concatenated in counter order (splices at gaps are identical in all arms).

| Arm | Role-0 frames | Draws |
|---|---|---|
| `E` (reference) | exact | 1 |
| `J10g` / `J10r` | TCX20 role-0 frames get a j10 gate / random wrong value (per group) | 5 / 5 |
| `J9g` / `J9r` | TCX20 role-0 frames get a j9 gate / random wrong value (per group), j10 true | 5 / 5 |
| `J10g_all` | the j10 gate value on all 15 role-0 frames (a realizable wrong mask byte) | 3 |
| `C_q` | a random q of the TCX20 role-0 frames erased, q ∈ {2, 5, 10, 25, 50}%, seeds 0–2; q = 100% once | 16 |

**Metric.** Damage is measured against the `E` output (the exact decode in the same receiver state), not against
any clean audio (broadcast has none): per 20 ms window LSD below 8 kHz between the arm's output and `E`'s, averaged
over windows where `E` is active (A1's −60 dBFS rule); and ESR of the difference relative to `E`. **Primary unit:
equivalent erased share of role-0 TCX20 frames (EQ-T)**, read off the arm's own `C_q` curve (q = 0 is `E`, damage 0;
monotone envelope; linear interpolation; "> 100%" beyond q = 100%). This is A1's impulse-map logic (EERF: damage in
units of concealing the role's frames) applied to the TCX20 frames of role 0. EQ-T is approximately the share of a
TCX20 commit's gain that a wrong j10 gives back. Intervals: block bootstrap (blocks of 60 frames, draws, calibration
seeds), 2,000 replicates.

**Per-frame stratification (descriptive):** for each role-0 TCX20 frame at position k, its damage is the mean LSD lo
over windows k..k+3 (the frame and the three concealed frames after it); frames are split by whether the drawn
wrong j10 changes the decoded |x| (escape LSBs) or not, and by whether the frame's escape-LSB region reaches j10
(`lsb_next + 1 ≤ 255` in the probe).

**Decisions.**
- **D4a (A1 tier transfers):** A1's "guess acceptable" tier for TCX20 j10 holds on broadcast if EQ-T(J10g) is below
  100% (a wrong value is not worse than concealing those frames) with CI upper bound below 100% in both captures;
  "must exact" if the point estimate is ≥ 100% in both; otherwise undetermined.
- **D4b (magnitude transfers):** the syn-dev j10 cost transfers to broadcast if the broadcast EQ-T(J10g) of each capture
  lies within the range of the 9 evaluation sources' EQ-T(J10g) point estimates; "larger on broadcast" if both captures
  are above that range's maximum; "smaller" if both are below its minimum.
- **Broadcast-like syn-dev source (part b):** a source is broadcast-like if at least 25% of its TCX20 frames (all four
  roles) have an escape-LSB region that reaches j10. If no evaluation source qualifies, the two with the highest
  share are reported as "closest", explicitly not broadcast-like, and their Q2 j10 costs are reported separately.

**What Q4 can and cannot show (stated in advance).** It can show how much a wrong j10/j9 damages *role-0* TCX20
frames of real broadcast relative to their exact decode, in the receiver's concealment state. It cannot show the
value of TCX20 commits on broadcast (no hidden-role labels), cannot price j10 inside a whole-role commit on broadcast,
and its unit (EQ-T) is relative to concealment of role-0 frames with roles 1–3 concealed, not A1's clean-history EERF.

## Compute

At most 2 worker processes. Draws as in the tables (5, or 3 for `J10g_all`). If the budget (about 2 hours) does not
fit, conditions are dropped in this order and reported: `J9r`, `tcx_j9j10rand`, `r1_tcx_j9j10gate`,
`clean_tcx_j10gate`; then draws are cut from 5 to 3.

## Amendments

(none yet)
