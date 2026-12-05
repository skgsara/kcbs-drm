# Pre-registered plan — first music-coverage experiments (2026-12-05)

This plan fixes the question, data, method, controls and **kill criterion** for each of
the three experiments in `docs/consult/mythos-music-strategy.md` §4, and is committed
**before any of their data is scored**. Nothing here is a registered confirmatory test
(those need a fresh capture under a frozen protocol, per the standing hygiene rules);
these are descriptive measurements on development data, pre-registered so the decision
rule cannot move after the numbers are seen.

Standing hygiene that binds this plan:

- Data used: `work/devsets/{dev0448,dev1246}.npz` (the pre-extracted DEV captures, with
  clear per-frame `modes` and the text/CRC keys `ks`), and the December 4 keyed captures
  under `work/reflabel/` (merged-2200 and the per-receiver `keyed/` transports). The sealed
  `contrib/kcbsdrm/reference/` and `contrib/kcbsdrm/keys/` are **not** opened, listed or
  hashed.
- November 27/28 are spent: descriptive use only, never as a gate.
- The listener v3 picks stay frozen. No key or reference file is created here.
- Results and this plan are committed on `claude/funny-brahmagupta-uipedz`.

Definitions used throughout:

- **Music word** = a transform-coded frame, mode byte in `0xF8..0xFF`
  (HQ `0xF8..0xFB`, TCX20 `0xFC..0xFF`). A super-frame has 60 words, role = slot % 4.
- **Hidden role** = roles 1, 2, 3 (role 0's keys come from the text tails / CRC).
- **Transform words** weighting = each (group, role) contributes its count of music words.
- **Gate frame** = a TCX20 frame **without** ctx-HM (the exact arithmetic-termination gate
  applies). For role 1 the ctx-HM flag is read from the known `j0..j4` + clear octets with the
  TCX20 probe (`work/a3h/tcx20/probe/tcx_probe`, hash `05f429eb…`). For roles 2–3 the flag is
  not readable (its bits sit in masked `j0`); it is **bounded** from the same group's ctx-HM
  rate in roles 0–1.
- **HQ LR frame** = a low-rate-MDCT, non-transient HQ frame (the TCQ-termination gate applies).
  The HQ probe (`hq_enum_probe`/`term_probe`) is **not built yet**, so LR is taken from the
  clear mode byte as the `0xF8` count, an **upper-bound proxy** (roles 0–1 show only ~0.3% of
  `0xF8` frames are transient; `docs/handoff-review-2026-11-30.md:104`). The proxy is validated
  against the probe-derived control (below); if it misses the control badly the LR columns are
  reported as proxy-only and E1-HQ reruns them once the probe is rebuilt.
  - **Correction (post-run, 2026-12-05, from the independent review; does not change any kill rule):**
    the direction above is wrong. The controls show the `0xF8` proxy **under-counts** true LR frames by
    ~2% (accepted ≥9-LR groups 506/504/501 vs the memo's 513/518/512), because some LR frames are
    `0xF9/0xFA` non-transient, not because `0xF8` is a superset. So the H-columns slightly **under-count**
    and `CEIL` is not a strict upper bound on the HQ axis. The 0.3% transient figure is about `0xF8`
    frames only and does not bound the `0xF9/0xFA` LR frames the proxy misses. The kill threshold
    (T6 ∪ H9 < 70% on both DEV) is unchanged.

---

## Experiment 1 — Eligibility-ceiling census

**Question.** What share of hidden music words lies in role-groups that any gate-accepted
solver could in principle commit? Turns the §1 estimate into a count and decides whether the
25% line (M2) is an IQ-only goal at all.

**Data.** `work/devsets/dev0448.npz`, `work/devsets/dev1246.npz`; the December 4 keyed
captures (merged-2200 and per-receiver). Clear mode bytes of all four roles; the ctx-HM flag
where known (roles 0–1).

**Method.** For each (group, hidden role) count TCX20 frames, gate frames and HQ LR frames.
Report, weighted by transform words and per capture and role, the share in:

- **T6** ≥ 6 gate frames; **T8** ≥ 8 gate frames;
- **H9** ≥ 9 LR frames; **H13** ≥ 13 LR frames;
- the unions **T6 ∪ H9**, **T8 ∪ H13**;
- a **joint** class ≥ 4 gate frames **and** ≥ 5 LR frames.

Repeat over all received groups (keyed or not), since the mode bytes are clear.

**Controls (reproduce first).**

- Role 0 = 25.0% of music words (dev0448 16,491/65,985; dev1246 5,240/20,959). **Reproduced
  2026-12-05: 25.0% on both, accepted-only 25.0%.**
- TCX20 eligibility on the role-0 proxy ≈ 49.3% / 25.3% at ≥ 6 gate frames (3205 / 6140).
- ≈ 513 / 518 / 512 of 1,805 groups with ≥ 9 LR frames (roles 1 / 2 / 3). The LR proxy must
  land near these counts, or the LR columns are flagged proxy-only.

**Kill.** If the lenient union **T6 ∪ H9 is under 70%** of hidden music words on **both** DEV
captures, M2 is declared out of reach for gate-accepted IQ-only commits; solver work then
continues only as opportunistic exact commits under M1. If ≥ 70% on one capture, M2 stays a
goal for that content class.

**Forecast (memo).** 45–65% at 3205 kHz, 30–45% at 6140 kHz.

---

## Experiment 2 — Roles 2–3 front end on real geometry (role 1 with `j0..j4` hidden)

**Question.** Does the front end of `examples/dec01/roles23-design/design.md` §6.2 put the true
`j0..j4` into a set of 64 on real broadcast — the roadmap's own gate for roles 2–3?

**Data.** DEV role-1 TCX20 roles with ≥ 5 scored cycles (805 cases;
`examples/nov30/a3h/tcx20/scripts/l2_broadcast_role1.py`). Truth = `ks[11..15]`. The rebuilt
TCX20 probe suffices (no `(j8,j9)` enumeration in the front end).

**Method.** Hide `j0..j4`; then predict header bits from the previous slot's mode octet; rank
`j2` by the LTP prior with the 4 clear lag bits (`examples/dec01/roles23-design/scripts/explore_ltp_prior.py`);
rank `j3` by IGF continuity against role 0; rank `j4` by determined-line continuity; leave the
14 invisible LSF bits out of the search. Report truth-in-set at K = 8, 64, 256, split by frame
count and capture. Separately pick the 14 LSF bits with an LSF-continuity chooser + the LVQ
range check, and report exact rates for `j0` b2–b7 and `j1`.

**Controls.** Shuffled reference (role 0 from another group): continuity steps must fall to
prior-only level. Exclude the 11 groups failing codec gates under their text keys
(`examples/nov30/a3h/tcx20/README.md` §3a). On syn-dev, run the same code in both geometries.

**Kill.** Truth-in-set **< 40% at K = 64** → stop TCX20 roles 2–3, do not build the
checkpointed probe. **≥ 70%** → build it and run role 3. In between → one iteration at K = 256,
only if the projected checkpointed-probe cost stays < 30 CPU-min per role. LSF chooser: keep at
≥ 80% of roles with `j0` b2–b7 exact, drop under 50%.

**Forecast (memo).** 25–45% at K = 64, near the kill line.

---

## Experiment 3 — Coverage floor with real gap patterns

**Question.** Does the hybrid remove the gap penalty, and which fill is best inside keyed
groups?

**Data.** The syn-dev music streams (`work/phase1/streams`), with keyed/unkeyed group patterns
taken from the DEV and December 4 captures and imposed on them. November 27 only as a
descriptive check afterwards.

**Arms.** (a) today's policy (role 0 exact, the rest concealed, gaps concealed); (b) the
estimator alone (`scripts/listen_kcbs_iq.py --stable-music`); (c) hybrid ((a) inside keyed
groups, estimator in unkeyed groups and gaps); (d) role 0 exact + estimator in hidden roles
inside keyed groups. Score with `examples/nov30/byte-sensitivity/steady.py`'s calibration,
keyed and gap frames separately and end to end, ESR beside LSD.

**Controls.** Zero-gap pattern must reproduce A1's 64% for arm (a). Arm (c) must equal arm (a)
on keyed frames wherever decoder state allows; report the difference at the joins.

**Kill.** Drop the hybrid if (c) does not beat (a) on gap frames, or if the joins cost more than
the gaps gain end to end. Drop (d) unless it beats (a) inside keyed groups by ≥ 2 points.

**Follow-on.** Erasure-aware `j9`/`j10` decode with the probe's per-line dependency masks,
priced in the same harness with exact `j0..j8`; keep only if its cost is under two thirds of the
random fill's.

---

## Queued (not part of tonight's run)

- **E1-HQ** — after `hq_enum_probe` is rebuilt. DEV role 0 posing as role 1, roles with ≥ 9 LR
  frames. Kill: hand-on < 60%, or any wrong accept in truth-removed pools at ≥ 13 LR frames.
- **Blind `j10` kill test** — syn-dev, oracle `j0..j9`. Kill at top-1 < 0.3.
- **Song-library recurrence check** — after the owner rules on archive / November-19 data status.
