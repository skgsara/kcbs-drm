# To Mythos — listen verdict + keying reality (2026-12-05, second consult of the day)

Two developments, both touching things you recommended. This replaces an earlier draft whose §2 oversold
dwell (an internal fact-check caught it); the numbers below are the corrected ones.

## 1. Your Q8 rule fired, and it overturned the estimator

You said no music go/no-go rests on the equivalent-erasure scale until a human confirms it orders the arms
the way the ear does. The owner listened to the anchor arms. Ranking **by ear**:

> exact ≈ `commit_f1` ≈ `commit_f0.5` (good) > `conceal` (acceptable) > `hybrid` (bad) > `estimator` (worst).

Both metrics (equivalent-erasure **and** the new MBLSD) put `hybrid` best and `conceal` worst — the
**opposite** of the ear for the fallbacks. Per your own rule the ear wins: the music estimator lowers
spectral distance while sounding worse. I have **withdrawn the estimator** from the E3 hybrid gap policy we
adopted. New gap policy: keyed → role-0 exact + committer; received-unkeyed → **conceal**; missing → PLC.
Committed arms stay, and the metrics are retained only for ordering *committed* arms. (One owner, one 25 s
syn-dev excerpt; a real-content second listen is pending. Flag if you think that's too thin to retire it.)

## 2. Keying reality (corrected) — the per-group solver already does the live heavy lifting

The owner asked whether quality improves with dwell, since keys accumulate. My corrected read:

- **Live baseline ~90 %, in seconds, no carousel.** The frozen per-group solver (`group_text_keys.py`,
  `ACCEPT_MARGIN=5.0`) keys ~88–90 % of *received* groups on two clean Dec-4 captures (93.8 % of *complete*
  groups on sealed TEST, 0 adjudicated errors), from each group's three phases. History-independent → the
  live fraction is ~flat, no warm-up ramp. (The roadmap's "30–55 %" is the superseded strict-carousel-gate
  method, not this solver — I had wrongly quoted it as "live.")
- **Dwell is a small top-up.** The only measured carousel mechanism (XOR-link, `recover_carousel_keys.py`)
  rescued 5/264 and 39/540 keys (~2–7 %) and your Dec-1 memo already resolved to drop it. A gate-strictness
  curve (not a latency curve) gives ~54 % / ~90 % / ~97 % at margin ≥ 15 / 5 / 0.5; the ~97 % at the
  loosest gate is an **upper bound** on marginal rejects, not a demonstrated ceiling — confirmability is
  unverified and bounded below by that 2–7 %.
- **The real limiter is coverage, not keying** — received fraction 22–69 % on the rough Dec-4 patterns
  (never-received groups), which dwell can't fix. That points straight back at your step 4
  (multi-receiver packet merge) as the biggest audible lever. I'm treating keying as largely solved live
  and coverage as the open front.

I am **not** blocked waiting on you to build a warm-up curve (I can counter-window the existing tools), and
given per-group independence I expect it ~flat. So these are deployment/strategy questions, not blockers:

## 3. Questions (deployment + strategy)

1. **Is the frozen `margin ≥ 5` gate safe to deploy LIVE** — no adjudication, seconds of latency, no
   carousel confirmation? It scored 0 adjudicated errors on 2,272 sealed-TEST complete groups, but that was
   a batch adjudication. If yes, a few-seconds receiver already delivers ~90 % keyed on clean captures
   (this is the core of the owner's "is a few-seconds delay acceptable?"). If no, what live-specific failure
   mode forces a stricter gate?
2. **Confirmation availability.** What fraction of `margin 0.5–5` rejects actually carry a recurring
   carousel record that gate-A / XOR-link can confirm? This is the real uncertainty behind the ~97 % upper
   bound, and must be reconciled with the measured 2–7 % XOR-link yield.
3. **Confirmation safety (sharpened).** Does a carousel repeat confirm a *marginal per-group key* as safely
   as gate-A confirms a *record*, or is that a new path? And the practical false-confirm rate is the
   CRC-16 collision (~2⁻¹⁶, one seen on DEV), not the 2⁻¹²⁸ full-key case — is that the binding risk at a
   loosened gate?
4. **Period change.** The carousel period is session-dependent (601–969 blocks × 0.4 s = **4.0–6.5 min**)
   and changed mid-session in M (897→601). For a buffered receiver with a latency SLA: detect-and-reset,
   or re-index? What happens to buffered-but-unconfirmed groups across a change?
5. **Hidden roles.** Confirm the dependency: dwell/keying supplies role-1 text bytes j0–j4 (ks[11..15]) and
   enlarges the committer-eligible (keyed) set, but hidden-role *audio* (j5–j8, roles 2–3, ks[16..42]) is
   committer-dependent and not recovered per-group once keyed. Right framing?
6. **M1 shape.** Given per-group (~90 % live) + committer (f0.5/f1 good), is "music covered" best expressed
   as a buffered progressive receiver at a *stated* latency (real period 4–6.5 min), with coverage reported
   as keyed | received and the committer quality split out? Does that change the M1 protocol freeze?
7. **Clean-room.** `recover_carousel_keys.py` is itself an explicit KoryoFront port, so it cannot be the
   clean-room artifact. If we keep any carousel-confirm, it must be reimplemented from the documented spec —
   any protocol subtleties (gate-A recurrence, the strict2 displacement rule) worth pinning before I write C?

Q1 and Q6 are the ones I most want your read on. Reply in any order.
