# Gap strategy — owner listen verdict + keying reality (2026-12-05)

Supersedes the estimator half of the E3 hybrid gap policy. Written after the owner listened to the
anchor arms ([`examples/dec05/music/listen/LISTEN.md`](../examples/dec05/music/listen/LISTEN.md)) and
asked whether dwell time on frequency can raise quality.

> **Correction note (same day, after adversarial fact-check).** An earlier draft of §2 oversold dwell: it
> anchored "live" at a 30–55 % figure that is the *superseded* strict-carousel-gate method, presented a
> gate-strictness curve as a latency curve, and treated ~97 % as a demonstrated ceiling. The corrected §2
> below leads with the frozen per-group solver (~90 % live, seconds, no carousel) and bounds the carousel
> top-up by its *measured* yield. The listen verdict (§1) is unaffected.

## 1. The owner's listen verdict (authoritative)

Mythos's adopted rule (evening reply, Q8): no music go/no-go rests on the equivalent-erasure scale until a
human confirms it orders the arms the way the ear does. The owner listened. Ranking by ear:

> **exact ≈ `commit_f1` ≈ `commit_f0.5` (good) > `conceal` (acceptable) > `hybrid` (bad) > `estimator` (worst).**

**Both metrics mis-ranked the fallbacks.** Equivalent-erasure *and* MBLSD both put `hybrid` best and
`conceal` worst; the ear puts `conceal` **above** both estimator arms. Per the adopted rule the ear wins:
the music **estimator lowers spectral distance while sounding worse** — the classic confident-but-wrong
fill. The metrics are kept for ordering *committed* arms (where they agree with the ear: f0.5/f1 are
genuinely good), not for grading the estimator against concealment.

**Consequence: the estimator is withdrawn from the gap policy.** The committed path (recovering hidden
roles → f0.5/f1) is perceptually validated and is where the quality lives.

## 2. Keying reality: the per-group solver already does the live heavy lifting

The owner asked whether quality improves the longer a listener stays, since keys accumulate. Qualified
yes — and it is the right *replacement* for the estimator — but the baseline is already high and the dwell
gain is smaller than a first look suggested.

- **Live baseline ~90 %, in seconds, no carousel.** The frozen per-group solver
  ([`scripts/group_text_keys.py`](../scripts/group_text_keys.py), `ACCEPT_MARGIN=5.0`, frozen
  2026-12-02) keys ~88–90 % of *received* groups on the two clean Dec-4 captures (93.8 % of *complete*
  groups on sealed TEST, 0 adjudicated errors), solving each group from its own three phases. It is
  **history-independent**, so this fraction is ~flat from the first ~minute — there is no dramatic warm-up
  to wait through. (The roadmap's "30–55 % live" is the *superseded* strict-carousel-gate method, not this
  solver.)
- **Dwell adds a small top-up via carousel rescue of the unkeyed remainder** — not via keys arriving
  later. The measured mechanism (XOR-link in [`scripts/recover_carousel_keys.py`](../scripts/recover_carousel_keys.py))
  rescued only **5/264 (session M) and 39/540 (session E)** keys (~2–7 %), and the project already resolved
  to deprioritize it ([`next-steps-memo-2026-12-01.md`](next-steps-memo-2026-12-01.md)). So on clean
  captures the realistic dwell gain is a couple of points on top of ~90 %, larger only on rough nights
  where the per-group baseline is lower.
- **The ~97 % figure is a loose upper bound, not a demonstrated ceiling.**
  [`examples/dec05/keying/`](../examples/dec05/keying/) shows ~70–78 % of the ~8–10 % rejects are *marginal
  per-group solves* (margin ≥ 0.5); whether a recurring carousel record exists to *confirm* each is
  unverified and bounded below by the 2–7 % XOR-link yield. It is a **gate-strictness** curve, not a
  latency curve.
- **The real limiter is coverage, not keying.** The received fraction (22–69 % on the rough Dec-4 gap
  patterns) — never-received groups — is a reception problem dwell cannot fix; the lever is multi-receiver
  packet merge (roadmap item 5; Mythos's step 4).

So a few-seconds-latency receiver is already ~90 % keyed on a clean capture — **low latency is fine**,
which answers the owner's question. Longer dwell is a modest refinement (strongest on rough nights). The
estimator is retired regardless: for a received-unkeyed gap the per-group solver already keyed most; for
the rest, conceal (the measured carousel top-up is small, and guessing is worse by ear).

## 3. New gap policy (replaces the E3 hybrid estimator arm)

- **keyed group** (the ~90 % baseline) → role-0 exact + hidden roles via the committer where available.
- **received-unkeyed group** → **conceal** (not estimator); optionally promote to role-0-exact if a
  *confirmed* carousel record is available, but the measured yield is small.
- **missing group** → EVS PLC (no bits — unchanged).

## 4. Status / open

- **Owner-confirmed:** estimator out; conceal > estimator by ear; committed arms good.
- **Established:** the frozen per-group solver is the live baseline (~90 % of received on clean captures,
  0 adjudicated errors on sealed TEST, history-independent → ~flat, no warm-up ramp).
- **Small / deprioritized:** carousel rescue (XOR-link 2–7 %, already "dropped" per the Dec-1 memo).
- **The actual music lever remains coverage** → multi-receiver packet merge (Mythos's step 4).
- **Needs Mythos:** (a) is the frozen `margin≥5` gate safe to deploy *live* with no adjudication? (b) what
  fraction of `margin 0.5–5` rejects actually carry a confirmable carousel record (reconciling the ~97 %
  upper bound with the 2–7 % measured yield)? (c) carousel period is session-dependent (601–969 blocks ×
  0.4 s = **4.0–6.5 min**, and changed mid-session in M) — how should a buffered receiver handle a period
  change? (d) is M1 best expressed as a buffered progressive receiver at a stated latency? Consult sent
  2026-12-05.
- **Buildable now (not blocked):** the live warm-up curve, by counter-windowed replay of the existing
  tools — but expected ~flat given per-group independence, so low priority vs the coverage/merge lever.
- **Licence:** `recover_carousel_keys.py` is an explicit KoryoFront port (its own docstring) — it **cannot
  be the clean-room artifact**; any adopted carousel-confirm must be reimplemented from the documented spec
  ([`upstream-koryofront-licence-2026-12-05.md`](upstream-koryofront-licence-2026-12-05.md)).
