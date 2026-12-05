# Gap strategy — owner listen verdict + progressive key accumulation (2026-12-05)

Supersedes the estimator half of the E3 hybrid gap policy. Written after the owner listened to the
anchor arms ([`examples/dec05/music/listen/LISTEN.md`](../examples/dec05/music/listen/LISTEN.md)) and
asked whether dwell time on frequency can raise quality. Both answers point the same way.

## 1. The owner's listen verdict (authoritative)

Mythos's adopted rule (evening reply, Q8): no music go/no-go rests on the equivalent-erasure scale
until a human confirms it orders the arms the way the ear does. The owner listened. Ranking by ear:

> **exact ≈ `commit_f1` ≈ `commit_f0.5` (good) > `conceal` (acceptable) > `hybrid` (bad) > `estimator` (worst).**

**Both metrics mis-ranked the fallbacks.** Equivalent-erasure *and* MBLSD both put `hybrid` best and
`conceal` worst; the ear puts `conceal` **above** both estimator arms. Per the adopted rule the ear
wins: the music **estimator lowers spectral distance while sounding worse** — the classic
confident-but-wrong fill. The metrics are kept for ordering *committed* arms (where they agree with the
ear: f0.5/f1 are genuinely good), not for grading the estimator against concealment.

**Consequence: the estimator is withdrawn from the gap policy.** The replacement is the *simpler* policy
below. The committer path (recovering hidden roles → f0.5/f1) is perceptually validated and is where the
quality lives.

## 2. The replacement: progressive key accumulation + conceal

The owner's question — *does staying on frequency longer improve quality, since we collect keys over
time?* — is **yes**, and it supplies the gap fill the estimator was wrongly doing.

**Mechanism.** Each group's role-0 key is solvable from that group alone — the per-group solver
([`scripts/group_text_keys.py`](../scripts/group_text_keys.py)) uses the group's three phases + known
Korean-text structure (CRC, zero-padding, 0xBB fill), ~94 % of *complete* groups, no carousel needed. So
keys do not literally "arrive later." What time-on-frequency buys:

1. **A safely looser acceptance gate.** Live, marginal solves must be *rejected* (one wrong key kills the
   track). The text carousel repeats **~4.7 min**, so a repeat independently confirms a marginal key,
   which can then be accepted without risk.
2. **Rescue of incomplete groups** from a complete copy of the same carouselling record seen elsewhere in
   the pass.

**Measured headroom** ([`examples/dec05/keying/`](../examples/dec05/keying/), two clean Dec-4 captures):

| gate | dev0448 keyed | dev1246 keyed |
|---|---|---|
| strict live (margin ≥ 15) | 0.55 | 0.53 |
| batch gate (current) | 0.90 | 0.92 |
| carousel-confirmed ceiling (margin ≥ 0.5) | **0.97** | **0.97** |

~78 % of current rejects are marginal (margin ≥ 0.5) and carousel-confirmable; only ~2 % are likely-dead.
These are **clean captures** — on a rough live night (the 30–55 % figure in
[`iq-only-roadmap.md`](iq-only-roadmap.md)) the same headroom is the difference between unusable and good.

**The latency/quality knob** (what the owner described):

| mode | latency | keyed coverage |
|---|---|---|
| live | seconds behind broadcast | ~30–55 % on a tough capture |
| buffered | ~one carousel period (~5 min) | approaches ~80 %+ (archive-level) |
| offline / recording | full session | ~97 % on clean captures |

**Two compounding levers.** Dwell (lever 1) raises how many groups get *role-0 exact* → the conceal-arm
quality (acceptable). The hidden-role committer (lever 2) lifts keyed groups to f0.5/f1 (good), and runs
only on keyed groups — so more dwell also enlarges the committer's reach.

**Why this retires the estimator.** For any received-unkeyed gap the dominant move is: wait up to the
buffer for the carousel key (→ *exact*), else conceal. Guessing is strictly worse on both the ear and the
strategy.

## 3. New gap policy (replaces the E3 hybrid estimator arm)

- **keyed group** → role-0 exact + hidden roles via the committer where available, else concealed.
- **received-unkeyed group** → hold in a buffer for up to the chosen latency; if the carousel confirms its
  key, promote to keyed; else **conceal** (not estimator).
- **missing group** → EVS PLC (no bits to work with — unchanged).

## 4. Status / open

- **Owner-confirmed:** estimator out; conceal > estimator by ear; committed arms good.
- **Proposed, not yet built:** the progressive-refinement receiver (buffer + carousel-confirm + re-render).
- **Needs Mythos:** exact carousel-identity mechanics and period-change handling (session M saw 897→601
  mid-session) — required to build the live **warm-up curve** (coverage vs elapsed time), which the
  batch devsets hide. Consult sent 2026-12-05.
- **Needs measurement:** the live warm-up curve (incrementally-learning receiver sim), once mechanics
  confirmed.
- **Licence:** the carousel-confirm code (`scripts/recover_carousel_keys.py`) is the KF-ported file flagged
  in [`upstream-koryofront-licence-2026-12-05.md`](upstream-koryofront-licence-2026-12-05.md). Adopting this
  strategy moves it **on-path**, so it joins the clean-room rebuild — and is a place to beat KoryoFront
  (our per-group solver already out-covers their carousel-dependent approach, so confirm is additive).
