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
- **E2 — roles 2–3 front end on role-1 real geometry → STOP.** Pooled over 907 real role-1 roles,
  truth-in-set at K=64 is **24.3%** (3205 28.9%, 6140 8.7%), far below the 40% kill line. The binding
  factor is **j3 (IGF continuity)**, the design's unmeasured `q3`: top-2 only 47.2%. Even an **oracle
  j3** (perfect prior) gives only 53.1% at K=64 — below the 70% build threshold. **Decision: stop
  TCX20 roles 2–3, do not build the checkpointed probe.** This matches the memo's ranking (roles 2–3
  were rank 4, gated behind exactly this test) and frees the budget for the coverage floor, HQ in
  HQ-rich roles, and the free-truth decode.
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
transfers conservatively. j0 header exact 0.998; j2 LTP in-set 0.830; **j3 IGF top-2 0.472**; j4 top-4
0.557 (shuffled control 0.179). Empirical joint (no independence assumption): K=64 **0.243**, K=256
0.323; oracle-j3 K=64 0.531, K=256 0.681.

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

*(To be appended when the adversarial review workflow completes; this handoff was committed while it
ran so no work was left untracked. Check `git log` for a follow-up commit titled "music review:".)*
