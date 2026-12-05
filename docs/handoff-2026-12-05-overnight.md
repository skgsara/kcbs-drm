# December 5 overnight handoff · first music-coverage experiments (E1–E3)

**Status.**
- Development study, descriptive, decides nothing registered. Listener v3 stays frozen; no registered
  result changes. Sealed `contrib/` TEST data was never opened. Nothing is recording or armed.
- Worked the music strategy from the Mythos consult memo (imported to the working branch at `9664bad`):
  pre-registered the first three experiments with kill criteria (`examples/dec05/music/PLAN.md`,
  committed before any data was scored), then ran E1 and E2 and laid E3's foundation.
- **Branch:** `claude/funny-brahmagupta-uipedz`, pushed. No pull request.

## Headline

- **E1 — eligibility-ceiling census.** The share of hidden music words sitting in a gate-eligible
  (role, codec family) is **86.0% (3205) / 66.0% (6140) DEV**, 53.5% on the Dec-4 merged 6140 hour.
  Three controls reproduce (role-0 25.0%; role-0 ≥6-gate 47.2/24.4% vs 49.3/25.3; ≥9-LR groups
  506/504/501 vs 513/518/512). The pre-registered kill (T6∪H9 < 70% on **both** DEV) is **not met** →
  M2 (the 25% line) stays a research goal. **Eligibility is not the binding constraint** — it is a
  ceiling that assumes a perfect gate-accepted solver with full `j0..j10` evidence, which does not
  exist. The gap is evidence and solver capability *inside* eligible groups.
- **E2 — roles 2–3 front end on role-1 real geometry → STOP (do not build now).** Pooled over 821
  accepted role-1 roles, truth-in-set at K=64 is **25.1%** (3205 29.8%, 6140 9.8%), below the 40% kill
  line. The binding factor is **j3 (IGF continuity)**, the design's unmeasured `q3`: top-2 only 46.8%.
  A *perfect* j3 (oracle) gives 57.7% at K=64 — below the 70% build threshold, so the probe is not
  worth building; but 57.7% sits in the design's 40–70% "one redesign" band, so roles 2–3 are a
  **redesign candidate (needs a dedicated IGF prior), not dead**. **Decision: stop TCX20 roles 2–3 and
  do not build the checkpointed probe; reopen only if an IGF prior lifts `q3`.** Frees the budget for
  the coverage floor, HQ in HQ-rich roles, and the free-truth decode. *(Numbers are post-review: the
  j2-extraction and wrong-key-exclusion bugs the review found were fixed and E2 re-run; the verdict is
  unchanged.)*
- **E3 — coverage floor, foundation laid.** Real gap patterns extracted: DEV coverage 0.96–1.00 with
  short gaps; **single-receiver Dec-4 coverage 0.24–0.69 with concealed-gap bursts up to 187 groups
  (~3.7 min)**; merged-2200 0.52. Confirms the memo's "fades are bursty": the gap model for any
  end-to-end music claim must use these run-length distributions, not i.i.d. erasure. The full 4-arm
  render (estimator-splice hybrid) is the next build; see "What's next".
- **Independent review.** An adversarial review workflow (4 reviewers + verify) over the E1/E2 code,
  metrics and conclusions was running at the time this handoff was committed; its confirmed findings
  and any fixes are appended in the "Review outcome" section below when it completes.

## What happened (overnight, UTC ~04:30–)

| step | artifact | commit |
|---|---|---|
| import Mythos memo + pre-register E1–E3 with kill criteria | `docs/consult/mythos-music-strategy.md`, `examples/dec05/music/PLAN.md` | `9664bad` |
| E1 eligibility-ceiling census (controls reproduce; M2 not killed) | `examples/dec05/music/{census.py,census.json,CENSUS.md}` | `9f3a4d8` |
| E2 roles 2–3 front end on role-1 real geometry → STOP | `examples/dec05/music/{roles23_frontend.py,roles23_frontend.json,ROLES23.md}` | `2cd2f29` |
| E3 foundation: real keyed/gap patterns (bursty fades) | `examples/dec05/music/{gap_patterns.py,gap_patterns.json}` | `1c7a7c8` |

## E1 — eligibility-ceiling census (detail)

Full writeup: `examples/dec05/music/CENSUS.md`. Metric: share of hidden music words (roles 1–3) in a
(role, family) that clears its exact gate — TCX20 words under ≥6/≥8 gate frames (T6/T8), HQ words under
≥9/≥13 LR frames (H9/H13), family-split so a TCX20 gate credits only TCX20 words. HQ LR uses a clear
`0xF8` proxy (the HQ probe is not rebuilt yet; proxy is ~1.5% below the probe count, so H-columns
slightly under-count). ctx-HM for roles 2–3 is bounded (est = group roles-0–1 rate; ceil = none).

| capture | band | hidden words | T6 | H9 | **T6∪H9 est** | ceil |
|---|---|---|---|---|---|---|
| dev0448 | 3205 | 44,082 | 0.517 | 0.343 | **0.860** | 0.889 |
| dev1246 | 6140 | 14,580 | 0.338 | 0.321 | **0.660** | 0.703 |
| Dec-4 merged | 6140 | 3,467 | 0.264 | 0.271 | **0.535** | 0.576 |

## E2 — roles 2–3 front end (detail)

Full writeup: `examples/dec05/music/ROLES23.md`. Role 1 is the only hidden role with broadcast truth
(`ks[11..15]`); its same-cycle role-0 reference is a *better* geometry than roles 2–3, so the STOP
transfers conservatively. j0 header exact 0.998; j2 LTP in-set 0.889; **j3 IGF top-2 0.468**; j4 top-4
0.565 (shuffled control 0.177). Empirical joint (no independence assumption): K=64 **0.251**, K=256
0.328; oracle-j3 K=64 0.577, K=256 0.739. The pre-registered LSF chooser for the 14 invisible bits was
**not** run (deferred with roles 2–3).

## What's next (in memo-ranked order, budget freed by the E2 STOP)

1. **Free truth** — role 0 is already exact; add role-1 `j0..j4` (text-known) as exact, and measure the
   combined listener gain. No new evidence needed. (Highest value, lowest risk.)
2. **Coverage floor (E3 full build).** Wire the estimator (`scripts/listen_kcbs_iq.py --stable-music`)
   into the keyed decode at group level and run the 4 arms — (a) current policy, (b) estimator alone,
   (c) hybrid, (d) estimator in hidden roles inside keyed groups — on syn-dev with the **real gap
   patterns** in `gap_patterns.json` imposed (not i.i.d.). Score with `examples/nov30/byte-sensitivity/
   steady.py` calibration, keyed vs gap frames separately, ESR beside LSD. Zero-gap control must
   reproduce A1's 64% for arm (a). Kills: drop (c) if it doesn't beat (a) on gap frames; keep (d) only
   at +2 pts. This is the CPU-heavy build (whole-stream EVS decodes + estimator renders).
3. **E1-HQ** — after `hq_enum_probe` is rebuilt: DEV role 0 posing as role 1, roles ≥9 LR frames;
   hand-on rate, truth-removed pools. HQ in HQ-rich roles is where the exact-commit value is.
4. **Erasure-aware `j9`/`j10` decode** with the probe's per-line dependency masks.
5. **Blind `j10` kill test** (top-1 < 0.3 kills).

## Owner questions / decisions needed (unchanged + new)

1. **Shared-core licence** for the upstream decoder: GPL-2.0-or-later or MIT? (Martyn's GPL-3.0 contrib
   stays out unless he agrees; no EVS code; `docs/upstream-hosts-2026-12-05.md`.)
2. **Data status rulings** needed before use: the Internet Archive items, and the **November 19**
   capture (85 role-1, 20 role-2, 17 role-3 masks) — may these be used, and only descriptively or in a
   registered test?
3. **Contacting people** (none done; awaiting your OK): the KoryoFront author (partial-group keying,
   no licence), the PWxDev ledger, the Chinese-handoff author, and Martyn (the March tone WAV).
4. **Adopt M1 as the upstream "music covered" bar?** (Six conditions in the memo §2; M2/25% stays a
   research target and does not gate upstreaming.)
5. **Correct `examples/dec04/scheduler/DESIGN.md:66-69`** (its 14.28 dB figure was a coverage artefact,
   per the Mythos review). Fix now or leave for you?
6. **E3 full build** is CPU-heavy (whole-stream renders). Proceed autonomously, or wait for your go?

## Hygiene

- `examples/dec05/music/PLAN.md` was committed (`9664bad`) before any experiment data was scored.
- E1/E2/E3 read only `work/devsets/*.npz` and the December 4 `work/reflabel/` transports/keys. The
  sealed `contrib/kcbsdrm/reference/` and `keys/` were never opened, listed or hashed.
- Truth (`ks`) was used only to de-mask the known reference/prefix (role 0, role-1 `j0..j4`) and to
  label rank targets; no hidden byte was read as known.
- Seeds fixed (census none needed; E2 rng seed 23). Listener v3 frozen. November 27/28 not used.

## Review outcome

An adversarial review workflow (4 reviewers over E1-metric, E2-geometry, hygiene, conclusions; each
finding then verified by an independent agent; 27 agents, read-only) ran over the E1/E2 code, metrics
and conclusions. **Both headline decisions survived** — E1 not-killed and E2 STOP are robust — but it
found two real E2 code bugs and several framing fixes, all now applied:

- **E2 bug — j2 LTP mask extraction was bit-reversed** (used `V&0x1F`/`(V>>5)&3` instead of
  `(V>>3)&0x1F`/`(V>>1)&3`; symptom: `j2_gain_rank==1` for every row). Fixed and E2 re-run. Corrected
  j2 in-set 0.889 (was a vacuous 0.830); the binding factor (j3) and the verdict are unchanged.
- **E2 bug — the wrong-key exclusion was a dead no-op** (`gi in bad` compared a 0-based array index to
  capture counters, so nothing was excluded). Fixed to match by counter; also added an accepted-key
  truth gate. Pooled joint K=64 moved 0.243 → 0.251 (STOP unchanged).
- **E1 — the `0xF8` LR proxy direction was backwards** in the plan and script (labelled an upper-bound
  over-count; it actually under-counts by ~2%). Corrected in `census.py`, `CENSUS.md`, and a dated
  correction appended to the pre-registered `PLAN.md` (kill threshold untouched).
- **E1 — base mismatch disclosed.** The 86/66/53% are word-shares; the memo's 70–80% commit target is
  in role-groups (eligibility ~47%/32% there). This is now stated, with the harder-role ceiling
  T8∪H13 = 73%/41%.
- **E2 — oracle-j3 overclaim corrected.** The earlier draft said "the STOP does not hinge on the IGF
  proxy." The oracle-j3 bound (57.7% at K=64) is below the 70% *build* line but above the 40% *kill*
  line, so it settles "do not build now," not "roles 2–3 are dead." ROLES23.md now classifies roles
  2–3 as a **redesign candidate needing a dedicated IGF prior**, the one measured lever that could
  reopen them.
- **Hygiene — provenance.** Input and probe SHA-256 hashes are now recorded in both
  `roles23_frontend.json` and `census.json`. The sealed-tree isolation and truth-usage checks passed
  with no findings; the PLAN was confirmed committed before any result.
- **E2 — LSF chooser not implemented.** The pre-registered LSF-continuity chooser for the 14 invisible
  bits was not run; ROLES23.md now says so and defers it with roles 2–3.

Review fixes are in commits titled `music review fixes …`. The full verified findings are in the
workflow result (not committed; 23 confirmed findings, 1 flagged fix-now).
