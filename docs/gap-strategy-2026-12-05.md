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

**Consequence: the estimator is dropped as the default** (gap rule = conceal + PLC) — **but not retired.** *(Update, later the same day: the real-content gap-only listen it asks for was run and the owner retired the estimator as an M1 gap fill; see `examples/dec05/music/listen/GAPONLY-RESULTS.md` and M1 protocol section 4.)*
Mythos (reply, [`mythos-keying-reply-2026-12-05.md`](consult/mythos-keying-reply-2026-12-05.md)) notes
the listen does not close the line: it used syn-dev content with an imposed pattern, whereas the
estimator's only adopted use is received-unkeyed gaps, so the test that matters is estimator vs conceal on
**real broadcast content, gap stretches only, blind**. And "exact ≈ f1 ≈ f0.5" may mean the listen was
not discriminating (a forgiving excerpt or a coarse listen). Also: the committed arms that sounded good are
the **idealized** ones (all three roles); the **deployable** committer (role-1-only, effective f ≈
0.10–0.15) has **not** been heard — so "committer good" is not yet a shippable claim. Next step is the
blind re-listen with proper anchors.

## 2. Keying reality: the per-group solver already does the live heavy lifting

The owner asked whether quality improves the longer a listener stays, since keys accumulate. Qualified
yes — and it is the right *replacement* for the estimator — but the baseline is already high and the dwell
gain is smaller than a first look suggested.

- **Live baseline ~90 %, in seconds, no carousel.** The frozen per-group solver
  ([`scripts/group_text_keys.py`](../scripts/group_text_keys.py), `ACCEPT_MARGIN=5.0`, frozen
  2026-12-02) keys ~88–90 % of *received* groups on the two clean Dec-4 captures (93.8 % of *complete*
  groups on sealed TEST; Mythos refines the error bound to 0 in the 1,782 *labelled* of 2,272 accepted →
  one-sided 95 % bound ~0.17 %), solving each group from its own three phases. It is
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

- **Owner-confirmed:** estimator off by default; conceal > estimator by ear on the syn-dev-with-pattern
  listen (not yet the real-content gap-only test).
- **Blind re-listen (owner, 2026-12-05;
  [`RELISTEN.md`](../examples/dec05/music/listen/RELISTEN.md#results-owner-blind-2026-12-05)):** floor anchor
  clearly last (listen resolves coarse differences); exact vs 12 %-erasure **not** separated (fine end out of
  listening's resolution); the **deployable committer gave no reliable audible benefit over conceal** (split,
  one excerpt each way) → **committer stays off by default.**
- **Established:** the frozen per-group solver is the live baseline (~90 % of received on clean captures,
  history-independent → ~flat, no warm-up ramp).
- **Small / deprioritized:** carousel rescue (XOR-link 2–7 %, already "dropped" per the Dec-1 memo).
- **The actual music lever remains coverage** → multi-receiver packet merge (Mythos's step 4).

Mythos answered the consult ([`mythos-keying-reply-2026-12-05.md`](consult/mythos-keying-reply-2026-12-05.md)):

- **Q1 — live-safe, with four additions.** The `margin≥5` gate is per-group and history-free, so batch and
  live make the same decisions; a wrong key costs one 1.2 s group and does not propagate. Additions: (a)
  state the bound as 0/1,782 labelled → ~0.17 %; (b) the gate covers key bytes 0–11 only, so role-1 bytes
  **12–15 (j1–j4) are accepted on neither the margin nor the EVS audit** — report their accuracy separately
  and require the full eight-column margin wherever role-1 bytes are used; (c) add the exact TCX20/HQ
  termination checks as a per-group codec audit in transform groups; (d) log accept rate + margin histogram
  for drift. **A 3–5 s playout buffer is the sensible stated latency.**
- **Q3/Q4 — if carousel-confirm is ever used:** confirm by a **known-plaintext crib** (accepted non-fill
  block → key → other two phases must decode to previously-adjacent accepted blocks), never on CRC-16 alone
  (~2⁻¹⁶ × trials). Make it **content-addressed**, not period-indexed, so a period change costs nothing.
- **Q6 — M1 is the live receiver, not a buffered progressive one.** Buffered/late-key is a separate,
  optional recording layer, reported apart, never holding live audio (conceal at the playout deadline).
  Coverage reported per class as **three numbers: received, keyed|received, committed|keyed.**
- **Q7 — leave carousel-confirm out of the upstream artifact** (2–7 % yield); and a session that read the
  KF port cannot "clean-room" it in the strict sense — a licence call for the owner.
- **Buildable now but deprioritized:** the live warm-up curve (counter-windowed replay) — expected ~flat.
- **Licence:** `recover_carousel_keys.py` is an explicit KoryoFront port — it **cannot be the clean-room
  artifact** ([`upstream-koryofront-licence-2026-12-05.md`](upstream-koryofront-licence-2026-12-05.md)).

**Next (Mythos's updated order):** (1) **blind re-listen** with proper anchors — the deployable
role-1-only committer arm (f ≈ 0.10–0.15) and a gap-only estimator-vs-conceal comparison on real content,
blinded with a hidden reference + a damaged anchor + a second excerpt; (2) protocol freeze with the Q6
changes; (3) two-receiver merge; (4) registered capture; (5) optional codec-gate alternative-selection and
the HQ uniqueness test.
