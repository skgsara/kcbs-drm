# Handoff — 2026-12-05 night (keying correction, blind re-listen, M1 freeze draft; merged to main)

Development session. Sealed `contrib/kcbsdrm/reference|keys` untouched; listener v3 frozen; no registered
result changed. All work below is committed and **merged to `main`** (`d2b6522`). **Supersedes the evening
and overnight handoffs on one point:** the estimator is **no longer** the received-unkeyed gap fill — it is
**off by default** (owner listen). Start from [`roadmap.md`](roadmap.md) and
[`M1-protocol-2026-12-05.md`](M1-protocol-2026-12-05.md).

## Done this session

1. **KoryoFront licence/derivation memo** ([`upstream-koryofront-licence-2026-12-05.md`](upstream-koryofront-licence-2026-12-05.md)).
   The original Python decoder is all-rights-reserved. The on-path salvage/assembly chain is the liability;
   the per-group key solver and merge look clean. Clean-room rebuild is feasible from the documented spec and
   the owner approved it (aim to beat them). Owner decisions on authorship/direction still open.

2. **Keying reality corrected** ([`gap-strategy-2026-12-05.md`](gap-strategy-2026-12-05.md),
   [`examples/dec05/keying/`](../examples/dec05/keying/README.md)). An earlier dwell framing was oversold and an
   adversarial fact-check caught it. Truth: the frozen per-group solver (`group_text_keys.py`,
   `ACCEPT_MARGIN=5.0`) already keys **~90 % of received groups live, in seconds, no carousel**, and is
   history-independent (~flat, no warm-up). Carousel rescue is a small top-up (XOR-link 2–7 %, already dropped).
   **Coverage — never-received groups — is the lever, not single-receiver dwell.**

3. **Mythos keying consult** sent and reply recorded/applied
   ([briefing](consult/mythos-briefing-2026-12-05-keying.md), [reply](consult/mythos-keying-reply-2026-12-05.md)).
   Key answers: the frozen `margin≥5` gate is **live-safe** (bound 0/1,782 labelled ~0.17 %; covers key bytes
   0–11 only, so role-1 bytes 12–15 need separate accuracy); M1 is the **live receiver at a few-seconds
   latency**, not a buffered-progressive one; carousel-confirm stays out of the upstream artifact.

4. **Blind re-listen** ([`examples/dec05/music/listen/RELISTEN.md`](../examples/dec05/music/listen/RELISTEN.md),
   [`blind_relisten.py`](../examples/dec05/music/listen/blind_relisten.py)). Owner scored blind, 2 excerpts × 5
   arms. The floor anchor ranked last (coarse resolution OK); exact vs 12 %-erasure was **not** separated (fine
   end below listening resolution); the **deployable committer gave no reliable audible benefit over conceal**
   (split one excerpt each way). → committer and estimator both **off by default**.

5. **M1 protocol FROZEN** ([`M1-protocol-2026-12-05.md`](M1-protocol-2026-12-05.md); owner sign-off 2026-12-05). Folds
   the six conditions with Mythos's Q1/Q6 and the re-listen: live receiver at 3–5 s latency; coverage as three
   numbers per class (received, keyed|received, committed|keyed); conditions 2–3 are **listening checks** for
   fallback arms (every listen embeds a hidden reference + a floor anchor; tie = pass; fine differences out of
   scope); gap rule conceal + PLC; committer off by default; role-1 byte 12–15 accuracy reported separately.

## Next (Mythos's order, owner follows it)

1. **M1 freeze — DONE (owner sign-off, 2026-12-05).** The protocol is frozen; the registered capture is taken
   and measured against it next (truth = role-0-as-hidden; ≥ 3 programmes, ≥ 2 sessions, one TCX-heavy one
   HQ-heavy). M1 is *met* only once that capture is measured.
2. **Two-receiver packet merge — the next build and the coverage lever.** `scripts/merge_transports.py` already
   unions CRC-checked data units (Dec-4: best receiver 22 % → merged 33 % complete groups, +51 %, 0 conflicts).
   Wire it into the scheduled/live path and measure soft combining across receivers (kill: < +10 % units over
   the union); then partial-group keying on DEV. See [`iq-only-roadmap.md`](iq-only-roadmap.md) item 1 and
   [`examples/dec05/live-map/README.md`](../examples/dec05/live-map/README.md).
3. **Real-content gap-only estimator-vs-conceal** blind listen (decides whether the estimator is retired; it's
   off by default meanwhile).
4. **Registered capture** under the frozen protocol.
5. **Clean-room rebuild** of the salvage/assembly chain from the documented spec (owner-approved), carousel-confirm
   left out per Mythos.

## Working notes

- Branch per your environment's instructions; `main` has all merged work (code + docs). **Data lives on
  `data-*` branches** (e.g. `data-dec05-reflabel`); a fresh container rebuilds the env + restores data — see the
  environment-rebuild steps in the earlier handoffs and `work/` restore scripts. Music harnesses need
  `work/phase1/streams` and `work/devsets`.
- Sealed: never open/list/hash/grep `contrib/kcbsdrm/reference|keys`; v3 frozen; no raw audio in the repo
  (*.wav gitignored); no PR unless asked.
- **Mythos** (model `claude-mythos-5-2`) is available for complex protocol/strategy questions via
  `mcp__claude-code-remote__create_session` + `send_message`, or by continuing the music-coverage consult
  session `session_01Afh4hYqss1t5fEUnJtg1CL`. Its advice decides nothing — the owner decides.
