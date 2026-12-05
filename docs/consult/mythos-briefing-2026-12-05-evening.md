# Consult briefing for Mythos · progress against your two 2026-12-05 memos

Development context. Decides and registers nothing. Sealed `contrib/kcbsdrm/reference|keys` untouched; listener v3
frozen; no registered result changed this session (`docs/handoff-2026-12-05-evening.md:3-6`). Figures are
development/descriptive. Items I could not measure are marked *(estimate)*; nothing unverified is claimed. This
memo was assembled by six file-anchored readers over the committed artifacts and passed through accuracy and
completeness critics before sending — the caveats in §4 are theirs, carried forward, not papered over.

Framed against your two memos: the **music-strategy memo** (`docs/consult/mythos-music-strategy.md` — ranking,
M1/M2, experiments E1–E3) and the **next-direction memo** (`docs/consult/mythos-next-direction.md` —
coverage-first ranking, speech). Your E1–E3 were pre-registered with kill criteria before any data was scored
(`examples/dec05/music/PLAN.md`; `docs/handoff-2026-12-05-overnight.md:6-9`).

**Current state to verify against:** branch `claude/jolly-johnson-bzatfi` @ `e5d9749`. New files this session:
`examples/dec05/music/ea/{FREETRUTH.md,TCX20-POLICY.md,policy_price.json,freetruth_role0.json}`,
`examples/dec04/hq-beam/Q1-DEV-2026-12-05.md`, `examples/dec05/music/E3.md`, `examples/dec05/stream-test/`.

## 0. Constraints you should prioritize against

- **No hard owner deadline.** The owner's directive is open-ended: decode KCBS-2 from raw IQ to good audio for
  **both** music (TCX20 + HQ) **and** speech, and contribute upstream. The "two weeks / this winter" horizon is
  *your* earlier framing, not an owner constraint — treat it as a planning aid, not a deadline.
- **Seasonal reception is the one real time bound.** KCBS-2 is a night-path catch on the Japanese receivers
  (edo, jl1edu); daytime reception from Japan is nil. The precise nightly window, and whether a better site or
  antenna is in scope, are **owner inputs** I do not have — flag where that gates your advice.
- **Effort is this-session-sized.** One cloud session at a time; heavy rebuilds (e.g. `work/h3` for the G264
  gate, a full A3.1-T pipeline re-run) are multi-hour and I hold them for owner go-ahead.

## 1. What was done against your recommendations, and what each returned

The **foundation** is unchanged and re-verified: transport (two-receiver agreement on all 10,560 directly carried
bits), role-0 text-tail keys `ks[0..15]` (93.8% of complete groups, 0 adjudicated errors on sealed TEST), role-0
exact audio, gate C closed (`docs/roadmap.md:45-48`; `README.md:15`).

**Rank 1 — Free truth (role 0 posed as hidden): DONE; the session's highest-value deliverable.**
`freetruth_role0.py` → `FREETRUTH.md` gives exact-truth per-class prefix curves on **real Dec-4 on-air content**,
no reference recording, no new capture — your Tier-0 item. TCX20 usable only from `j8` (`randomfill_8` **29.8%**
equivalent erasure; `randomfill_9` **18.6%**); HQ graceful (`randomfill_9` **8.7%**, no barred byte); ACELP hinges
on `j2` (44.3%→27.4% at `randomfill_1`→`_2`), floor 2.1% (`FREETRUTH.md:24,30-31`). It also confirmed the EA-kill
transfers syn-dev→real (`FREETRUTH.md:45-46`).

**Rank 2a — Erasure-aware TCX20 decode: built, proven bit-exact, then KILLED.** `tcx_ea` validated
(`validate.json` `all_ok:true`), priced, and beaten by plain random-fill at every knowledge state (at `j0..j8`:
random-fill 27.6% vs EA-best 34.3%); your implied keep-rule (cost ≤ ⅔ of random-fill) is not met
(`examples/dec05/music/ea/README.md:24-54`). Adopted: conceal until `j5..j8` commits, then random-fill `j9/j10`,
no EA. This is the one recommendation that reversed on measurement.

**Rank 2b — Coverage floor (E3): DONE.** Zero-gap control reproduces A1 (64.3% ≈ 64%). The one win is
received-unkeyed groups, where the music estimator cuts LSD ~55→~10 (DEV end-to-end 14.6→10.5 / 16.0→10.4).
Arm d (estimator in hidden roles of keyed groups) killed (<2 pt); arm b (estimator everywhere) dominated
(`E3.md:28-34,60-65`). Adopted gap table: keyed → role-0 exact + hidden concealed; received-unkeyed → estimator;
missing → EVS PLC (`E3.md:70-74` → `roadmap.md:84-87`).

**E1 — eligibility census: RUN. Read on the decision base, the ceiling is already at or below what M2 needs.**
The headline union `T6∪H9` = 86.0%/66.0% DEV is a **word-share** figure *(estimate: roles-2-3 ctx-HM component
modelled; HQ column via an 0xF8 proxy that under-counts ~1.5-2% because the HQ probe is not rebuilt)*
(`handoff-2026-12-05-overnight.md:13-19,52-54`). Your 70–80% commit target is defined in **role-groups**, and on
that base eligibility is only **~47%/32%**, with the harder-role ceiling `T8∪H13` = **73%/41%**
(`handoff-2026-12-05-overnight.md:128-129`). So your pre-registered kill (<70% on both DEV) "not firing" is a
**base artifact** of the word-share count — on the base the M2 commit target actually lives in, the eligibility
*ceiling* is already at or under M2's requirement, before any question of solver capability inside eligible
groups. This is the opposite of an encouraging result, and I want to flag that I nearly sent it to you as one.

**E2 — TCX20 roles 2–3 front end on real geometry: RUN; STOP.** K=64 truth-in-set **25.1%** (3205 29.8%, 6140
9.8%), below your 40% kill line; binding factor is `j3` (IGF continuity), top-2 only **46.8%**; oracle-`j3` reaches
**57.7%** — below your 70% build line but inside the 40–70% "one redesign" band. Decision: **stop; reopen only on
a dedicated IGF prior** (`handoff-2026-12-05-overnight.md:20-29`). Two E2 bugs (bit-reversed `j2` mask; dead
wrong-key exclusion) were found by an adversarial review, fixed, and E2 re-run; verdict unchanged.

**Rank 3 — HQ in HQ-rich roles: STARTED; reliable envelope, no acceptance gate yet.** The DEV out-of-fold `j0..j3`
envelope beam is top-1 exact **79.6% (≥1) → 93.9% (≥4) → 99.4% (≥9 frames)**; a per-role margin gives a 0-wrong
committer on **~33% of ≥9-frame roles** (θ=35.92, in-sample), where a global score threshold gives ~0%
(`Q1-DEV-2026-12-05.md:14-24`). But this is **envelope-only** — exact envelopes close only **~3–5%** of the music
gap (fine structure is ~7.6 of 8.6 dB/frame; `Q1-DEV:32` "~2–5%" and `PLAN.md:12` "3–5%" are the same
`examples/dec03/h3` quantity, a rounding difference). The whole-role **Stage-2 fine-structure decode is broken at
the acceptance step** (13/20 pooled truth handed on; 2/6 on fresh sources; acceptance degrades with pool size;
`hq-stage2/README.md:5-6`), and the **G264 gate showed no discriminating power on beam finalists** in the P0 pilot
(all 64 finalists per role passed; `BUILD.md:204-206`). So HQ's reliable part is the cheap 3–5%; the 95% sits
behind an acceptance rule that has failed every attempt.

**New beyond your list — the `j5..j8` solver priced as music for the first time.** Earlier A3.1-T work measured
only correctness. `TCX20-POLICY.md` prices what committing is *worth*: stream equivalent erasure **64.0% (f=0) →
40.6% (f=0.72) → 28.2% (f=1.0)**. The full-commit floor (28.2%) matches the free-truth `j8` ceiling (29.8%).
Lesson: **the commit rate is the bottleneck, not per-role quality** — a perfect 100% commit only moves 40.6→28.2%,
and even that stays above your ~25% line because the tail is random. (Operating-point caveat in §4.)

**Your next-direction memo (coverage-first, speech):** the speech reflabel study is unchanged from the 12:48
baseline — no post-processor (your rank 2) and no reference-FCB probe (your rank 3/5) were built this session; the
session's new work was music + the coverage floor.

## 2. The two structural walls

**Wall A — real captures carry no hidden-byte truth; "it is accurate" and "it sounds like this on air" are never
the same measurement.** Solver correctness (A3.1-T: 132/170 exact `j5..j8`, 0/170 wrong, bound 1.75%) is
**syn-dev-only**; on real DEV `dev_broadcast.json` is **eligibility-only** (no accuracy claimed) because no truth
exists for role-1 `j5+` (`tcx20-pipeline/README.md:6`; `MAP.md:25`). Real-broadcast *quality* is reachable only
through the role-0 free-truth pose, which is **per-frame spectral LSD/ESR** (role-0 words are 80 ms apart) — not
contiguous-audio eSTOI. So a registered real-broadcast wrong-commit bound (your M1 condition 4) cannot be cleared
without a fresh capture, and any committing solver must ship OFF by default (`roadmap.md:65`).

**Wall B — TCX20 `j9` is unverifiable with the evidence types available today, which caps the IQ-only cheap path
at ~28%.** `j9` is ~41% arithmetic-coded magnitude and ~56% signs; on broadcast E1 bars it (whole-role truth-(b)
failure bound 5.89% > the 4% bar; a wrong `j9` passes the exact gate 60–72% of frames, so the gate supplies no
`j9` evidence); `j10` is blind (a wrong `j10` passes 0.998 of frames) (`MAP.md:22,29,142`; `TCX20-POLICY.md:46`).
**Important framing correction (reviewer-flagged):** this is "unverifiable with today's evidence," **not**
information-theoretically absent — the IQ carries the true bits; the limit is that guesses cannot be *checked*. A
same-performance **reference** recovers the signs (257/259 on Nov 27), and the census says plainly "only a new
acceptance evidence type, or a reference, lifts that ceiling." So the escape hatch is a new evidence type or the
optional non-IQ-only two-signal mode (your rank-5), not brute search.

## 3. Current frontier per class

- **Speech (ACELP):** **meets its bar and is the strongest class.** The roadmap bar is eSTOI ≥ 0.60 and
  never-worse-than-concealment; v3 is **0.699 / 0.750** on the two receivers (concealment 0.455 / 0.485; +0.244 /
  +0.265 uplift, bootstrap CIs clear), with LSF keys matching **98.3%** of reference labels and clean controls
  (shuffled-key 0.30/0.01, shifted-ref ≈0) (`reflabel/results/score-*.json`). So for M1/upstream, **speech is
  already shippable as-is, modulo a registered capture.** Frontier/upside: the fixed-codebook **j6–j9 pulse bits
  are unidentified on air** (the synthetic oracle attributes most of the 0.70→~0.92 gap to them — all three roles
  exact = +0.187 eSTOI), and your rank-2 **parameter-conditioned post-processor** (designed, ~1 week, kill
  criteria pre-set) is unbuilt.
- **Music TCX20:** cheap-path floor **28.2%** (full commit) / **40.6%** (verified commit); commit rate is the
  bottleneck; `j9` barred-to-verification, `j10` blind; roles 2–3 **stopped**; EA ruled out. No IQ-only route to
  25%.
- **Music HQ:** the one unexploited exact route (no barred byte). Envelope reliable but only ~3–5% of the gap; the
  fine-structure Stage-2 acceptance step is broken; G264 undiscriminating in the pilot. **The whole music M2
  question for HQ is really "is the Stage-2 acceptance problem tractable?"**
- **Coverage:** 22% complete groups one receiver, **33% merged across two** (+51% relative; 0 conflicts;
  `handoff-2026-12-05.md:80-81`); **reception-bound** in bursts up to 187 groups (~3.7 min) — a missing group
  carries no bits, so no fill moves it. The lever is multi-receiver **packet merge**, not a better fill. (A second
  receiver buys a listener, over 113 common windows, v3 covered-fraction 0.245/0.372 single → **0.510 merged**;
  `coverage-overlap.json`.)
- **Upstream / M1:** the **codec-free + key-free** path (recognition, export, salvage, role-0 text) is shippable
  now and does **not** require M1 (`roadmap.md:91-92`). Architecture is **one shared decoder, thin per-host
  adapters**, handing over at the raw **728-byte MSC frame**, **EVS always built by the user** (no redistribution
  licence; Via LA pool, GPLv2 §7 / GPLv3 §12 forbid shipping). Recommended order: **shared core + `kcbsd` →
  KiwiSDR → DecDRM → Dream → OpenWebRX+** (→ onair, SDRangel optional). Reach near Korea favours KiwiSDR (a merged
  release reaches ~97% of public units). Cross-decoder byte parity already holds (Dream 212/213, DecDRM 2194/2201
  CRC-good units identical). **No maintainer has been contacted and no issue opened.** M1 itself (the *music* bar)
  is **not met** — conditions 5 (registered capture) and 6 (blind A/B) outstanding, 4 (fresh-truth wrong-commit
  bound) blocked on a capture.

## 4. Caveats carried forward

- **No one has listened.** Every music go/no-go number is the single **equivalent i.i.d. erasure** scale, which
  **saturates above ~75%** (conceal/missing → ∞, dropping saturated sources from the mean) and **has never been
  checked against human listening** — no blind A/B (M1 cond 6) and no informal listen on any music render is on
  record. The 25% line, the 28.2% floor and the 40.6% figure are all one unvalidated saturating instrument. Treat
  "3 points above the line" as possibly perceptually meaningless until someone listens.
- **Speech headline is window-set and population dependent.** 0.699/0.750 is the 29/45 **labelled**-window set; the
  no-label set reads **0.675/0.731** (36/52 windows). Labelled roles are the better-received, reference-fitting
  ones (291 of 315 with all 15 ACELP frames), so the on-air figure over hard/partial groups is unmeasured. The
  0.922/0.942 ceiling is a **re-encode of the stream against itself**, so "closes ≥52%/58% of the gap" is a lower
  bound, not an exact fraction (`reflabel/README.md:113-117,146,F.6`).
- **TCX20 operating-point base mismatch.** `TCX20-POLICY.md:31` labels f=0.72 "the verified rate," but 0.72 is the
  Nov-30 study's n_gate≥2 rate (72/100); the verifier-endorsed n_gate≥4 scope is 132/170 = **77.6%**, which reads
  **~36–37%** e2e, not 40.6%. (We will cite f≈0.78 / ~36–37% as the deployable figure unless you object — this is
  a documentation fix, not an open strategic question.) `294/514` is **not** a commit count — it is beam
  truth-retention in the E1 adapter; do not read it as accuracy.
- **Two "coverage" numbers, two "51"s.** Merged complete groups 676/2026 = **33%**; a different metric
  (received-in-transport) is 1051/2026 = **51.88%**; the "+51%" is the 676/449 = +50.6% *relative* gain, which
  `E3.md:57` mis-attributes to the 51.88% figure. Same span, different definitions.
- **`j2` is loose shorthand.** The remaining FCB unknown is the **j6–j9 pulses**; `j2` itself (coarse pitch) is
  already solved by v3.
- **HQ Q1 is in-sample and gateless** (needs a held-out threshold + `work/h3` G264 rebuild); the E1 census used an
  0xF8 HQ proxy pending the probe rebuild; minor doc base differences (HQ role 941 vs 950; LSF denominator 765 vs
  821) do not change any rounded figure.

## 5. Open questions, ranked — where your judgement changes what we do next

**Q0 (the synthesis fork — please answer first).** Your music-strategy memo forecast M2 (25% IQ-only) at "<2% in
two weeks, probably not this winter." The session now has it measured on **both** families and both are blocked:
TCX20 caps at 28.2% with `j9` unverifiable and roles 2–3 stopped; HQ's reliable part is 3–5% and its fine-structure
acceptance is broken; and on the **role-group** base the eligibility ceiling (≈47%/32%, 73%/41% on hard roles) is
already at/under M2's 70–80% requirement. **Do you now formally confirm M2 is not an IQ-only goal this winter for
either family, lock the ship bar to M1, and stop all M2-directed solver spend?** Q1–Q2 are inputs to this; if you
say keep pushing, which specific lever and why.

**Q1 — Registered capture as priority #1?** A fresh capture under the frozen protocol is the common dependency
behind Wall A, M1 conditions 4/5/6, and the speech on-air gap — almost every "cannot verify on air" resolves to
it. The nightly reception window / site / antenna is an owner input. **Is securing one capture the highest-leverage
next action, ahead of any further decode work?**

**Q2 — Coverage vs more decode: which of your two memos governs now?** Your next-direction memo ranks coverage #1
(listener silent/concealed 67–78% of the time; a second receiver roughly doubles covered-fraction, ≈ v3's whole
single-receiver gain); your music-strategy memo ranks free-truth and the floor first. The session strengthened the
coverage case (reception-bound bursts) and weakened the hidden-byte case (`j9` barred, roles 2–3 stopped). Merge is
packet-level engineering, not decode. **Is the next build the multi-receiver packet-merge path (your kills: <+10%
units over the union; partial-group keying <80% accept at 0 errors), or a solver?**

**Q3 — HQ Stage-2 acceptance: tractable research bet, or a sink?** HQ is the only exact-music route with no barred
byte, but its value is entirely behind an acceptance rule that has failed every attempt (degrades with pool size;
G264 undiscriminating on finalists). Rebuilding `work/h3` + a held-out threshold + a self-checking acceptance that
does not degrade with pool size is the **single largest proposed music investment**. **Is the acceptance problem
worth that bet, or is HQ's exact-music route as closed as TCX20's — in which case HQ stays an opportunistic M1
committer only?**

**Q4 — Speech: ship v3 as-is in the first PRs?** v3 meets its bar on both receivers and does not require M1.
**Is speech "done enough" to ship in the first codec-free/key-free contributions, with the FCB pulses and the
post-processor as clearly-optional upside — or must some higher internal target be crossed first?**

**Q5 — Speech post-processor (your rank-2) go/no-go.** It is the largest speech-quality lever you identified
(0.70 → 0.75–0.80, ~1 week, kill criteria pre-designed: gain <+0.03 eSTOI with no listening preference, or
hallucination / shuffled-key controls failing). **Build it now, or hold until a registered capture exists so it is
tuned and killed on real truth rather than synthetic?**

**Q6 — Upstream: start the first PRs now, in the recommended order?** Shared core + `kcbsd` → KiwiSDR → DecDRM →
Dream → OpenWebRX+, handing over at the 728-byte MSC frame, EVS user-built. **Do the first contributions start now
as codec-free AND key-free (music/key layer deferred until M1 is genuinely cleared and each maintainer agrees), and
when may maintainers be contacted** (none have been)? Also: onair is in the owner's host list but absent from the
desk study — worth the same per-host analysis before it is promised?

**Q7 — Roles 2–3 and the optional two-signal mode.** Confirm roles 2–3 **shelved** (reopen only if an IGF prior can
plausibly move `j3` from 0.468 toward ~0.7)? And separately: your rank-5 **reference-assisted "two-signal" mode**
is the only route that could reach 25% on TCX-heavy passages (a reference recovers signs), but it is **not
IQ-only**. The owner's data decision on reference labels / a song library was not taken this session (sealed
reference untouched). **Pursue it as a clearly-labeled optional non-IQ-only deliverable, or formally shelve it?**

**Q8 (methodology, underpins Q0).** Given no listening check exists and the eq-erasure scale saturates, **should a
second non-saturating music metric plus an early informal listen be a gate before any further music go/no-go?** If
you agree M2 is research-only (Q0), this becomes the main thing standing between "music covered (M1)" and a claim
anyone can trust.
