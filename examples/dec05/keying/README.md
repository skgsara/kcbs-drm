# Keying coverage — gate strictness, and what dwell adds (2026-12-05)

Does staying on frequency longer improve audio? A qualified yes, but the per-group solver already does the
live heavy lifting, so dwell is a modest top-up — not the big lever. The honest picture:

- **Live baseline ~90 %, in seconds, no carousel.** The frozen per-group solver
  ([`../../../scripts/group_text_keys.py`](../../../scripts/group_text_keys.py), `ACCEPT_MARGIN=5.0`) keys
  ~88–90 % of *received* groups on these two clean captures (93.8 % of *complete* groups on sealed TEST, 0
  adjudicated errors), from one group's three phases. It is history-independent → ~flat, no warm-up ramp.
- **Dwell top-up is small and bounded by measurement.** The only measured carousel mechanism (XOR-link in
  `recover_carousel_keys.py`) rescued 5/264 and 39/540 keys (~2–7 %) and was deprioritized
  (`docs/next-steps-memo-2026-12-01.md`).

[`dwell_headroom.py`](dwell_headroom.py) → [`results.txt`](results.txt) is a **gate-strictness** curve (not
a latency curve): coverage of received groups at acceptance gates margin ≥ 15 / 5 / 0.5 → ~54 % / ~90 % /
~97 %. The ~97 % at the loosest gate is an **upper bound** on marginal rejects (margin ≥ 0.5, ~70–78 % of
rejects), *not* a demonstrated ceiling — whether each marginal reject carries a confirmable carousel record
is unverified and bounded below by the 2–7 % XOR-link yield. The frozen deployed gate is margin ≥ 5.

Full write-up: [`../../../docs/gap-strategy-2026-12-05.md`](../../../docs/gap-strategy-2026-12-05.md). The
real music lever is **coverage** (never-received groups → multi-receiver merge), not single-receiver dwell.
