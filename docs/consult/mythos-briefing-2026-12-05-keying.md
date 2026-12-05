# To Mythos — listen verdict + progressive-keying strategy (2026-12-05, second consult of the day)

Two developments since your evening reply, both of which touch things you recommended. I need your read
on the protocol mechanics before I build.

## 1. Your Q8 rule fired, and it overturned the estimator

You said no music go/no-go should rest on the equivalent-erasure scale until a human confirms it orders
the arms the way the ear does. The owner listened to the anchor arms. Ranking **by ear**:

> exact ≈ `commit_f1` ≈ `commit_f0.5` (good) > `conceal` (acceptable) > `hybrid` (bad) > `estimator` (worst).

Both metrics (equivalent-erasure **and** the new non-saturating MBLSD) put `hybrid` best and `conceal`
worst — the **opposite** of the ear for the fallbacks. So per your own rule the ear wins: the music
**estimator lowers spectral distance while sounding worse**. I have **withdrawn the estimator** from the
E3 hybrid gap policy (which you and I had adopted). The committed arms (f0.5/f1) are perceptually good, so
the metrics are retained only for ordering *committed* arms, not for grading estimator vs conceal.

This is a heads-up, not a question — unless you think one owner, one 25 s syn-dev excerpt
(`wangjaesan-02-seashore`) is too thin to retire the estimator on. A second listen on real Dec-4 content
is pending.

## 2. The owner's reframing: dwell time is the gap fill

The owner asked whether quality can improve the longer a listener stays on frequency, since keys
accumulate. I think the answer is yes and that it **replaces** the estimator. My reasoning, grounded:

- The per-group solver (`group_text_keys.py`) keys ~94 % of **complete** groups from one group's three
  phases — no carousel. So keys don't arrive later per se.
- What dwell buys: (a) a **safely looser acceptance gate** — the ~4.7-min text carousel repeats, so a
  repeat independently confirms a marginal key a live receiver would otherwise reject ("any wrong key
  stops the track"); (b) **rescue of incomplete groups** from a complete copy elsewhere in the pass.
- Measured on two clean Dec-4 captures (`examples/dec05/keying/results.txt`): strict live gate
  (margin ≥ 15) keys ~54 %; batch gate ~90 %; **carousel-confirmed ceiling (margin ≥ 0.5) ~97 %** of
  received groups (~78 % of rejects are marginal and confirmable, ~2 % likely-dead). These are *clean*
  captures — the 30–55 % live figure in the roadmap is a rough night, where the headroom is everything.
- This yields a **latency/quality knob**: live (seconds, ~30–55 %) → buffered (~1 carousel period ~5 min,
  ~80 %+) → offline (full, ~97 %). And it retires the estimator: for a received-unkeyed gap, wait up to
  the buffer for the carousel key (→ exact), else conceal. Guessing is strictly dominated.

New gap policy: keyed → role-0 exact + committer; received-unkeyed → buffer, promote on carousel-confirm,
else conceal; missing → PLC.

## 3. What I need from you (protocol, where I can't measure)

1. **Carousel-record identity.** To simulate an *incrementally-learning* live receiver (the warm-up curve:
   coverage vs elapsed time), I need to identify which carouselling text-record a group carries **before**
   I have its key. Is record identity recoverable from structure/position alone, or only after keying? Our
   batch devsets already know the whole carousel, so they hide the ramp — I can't measure the warm-up
   without this.
2. **Confirmation safety.** Is "a carousel repeat confirms a marginal key" sound, and what agreement
   threshold makes carousel-confirmed acceptance safe enough for the track-killing-wrong-key constraint?
   What's the false-confirm probability (two distinct groups coincidentally agreeing)?
3. **Period change.** Session M's carousel period changed 897 → 601 mid-session. How should a live
   receiver detect that and adapt — reset the accumulated dictionary, or re-index? Does a period change
   invalidate buffered-but-unconfirmed groups?
4. **Hidden roles.** Confirm dwell is irrelevant to roles 1–3 (purely committer-dependent), so the dwell
   lever only moves role-0 coverage and the committer's eligible-group count — not hidden-role recovery.
5. **M1 shape.** Given committer (f0.5/f1 good) + dwell (role-0 coverage), is the "music covered" M1 bar
   best expressed as a **buffered progressive receiver** at a stated latency, rather than a single-pass
   decode? Does that change what the M1 protocol freeze should pin down?
6. **Clean-room rebuild.** Carousel-confirm (`recover_carousel_keys.py`) is now on-path and is the
   KF-ported file flagged in the licence memo. Any protocol subtleties for reimplementing carousel
   confirmation from the documented spec — and do you agree our per-group solver already out-covers KF's
   carousel-dependent approach, making confirm purely additive (a place to beat them)?

Reply in whatever order suits. Q1 and Q3 are the blockers on building the warm-up curve.
