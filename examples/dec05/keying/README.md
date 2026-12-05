# Keying coverage vs dwell time (2026-12-05)

Does staying on frequency longer improve audio? Yes — not because keys arrive later (the per-group solver
keys ~94 % of *complete* groups from one group's three phases, no carousel), but because time lets you
(1) **safely accept marginal keys** once the ~4.7-min text carousel repeats and confirms them, and
(2) **rescue incomplete groups** from a complete copy seen elsewhere in the pass.

[`dwell_headroom.py`](dwell_headroom.py) → [`results.txt`](results.txt). On two clean Dec-4 captures the
strict live gate keys ~54 %, the batch gate ~90 %, and carousel-confirmation lifts the ceiling to ~97 % of
received groups (~78 % of rejects are marginal and confirmable). On a rough night the same headroom is the
whole difference. Full write-up and the resulting latency/quality knob:
[`../../../docs/gap-strategy-2026-12-05.md`](../../../docs/gap-strategy-2026-12-05.md).

Not measured here: the live **warm-up curve** (coverage vs elapsed time for an incrementally-learning
receiver) — the batch devsets already know the whole carousel. That needs the carousel-identity mechanics
(a Mythos question) first.
