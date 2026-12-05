"""Keying coverage of received groups vs acceptance-gate strictness -- a GATE-STRICTNESS curve, NOT a
latency curve (2026-12-05).

    work/venv311/bin/python examples/dec05/keying/dwell_headroom.py

Grounds the owner's question "does staying longer improve quality?". The frozen per-group solver
(scripts/group_text_keys.py, ACCEPT_MARGIN=5.0) keys ~88-90% of RECEIVED groups here from each group's own
three phases, in seconds, no carousel (93.8% of COMPLETE groups on sealed TEST, 0 adjudicated errors); it
is history-independent, so the live fraction is ~flat -- there is no dramatic warm-up. This prints coverage
at several gates (margin>=15/5/0.5 -> ~54/90/97%) and splits the rejects into 'rescuable' (marginal
per-group solve, margin>=0.5) vs 'likely-dead'. CAVEAT: 'rescuable' means a marginal self-solve, NOT that a
recurring carousel record exists to confirm it; the only measured carousel mechanism (XOR-link) yielded
~2-7% (5/264, 39/540; docs/next-steps-memo-2026-12-01.md, since deprioritized), so the ~97% loosest-gate
figure is an UPPER BOUND, not a demonstrated ceiling. Development data (work/devsets/{dev0448,dev1246});
CLEAN captures; descriptive. The live warm-up curve (coverage vs elapsed time) is buildable by
counter-windowed replay but expected ~flat given per-group independence -- the real limiter is coverage.
"""
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GATES = (15, 10, 5, 2, 1, 0.5)


def main():
    for name in ('dev0448', 'dev1246'):
        d = np.load(ROOT / f'work/devsets/{name}.npz', allow_pickle=True)
        m = d['margin']; acc = d['accepted'].astype(bool); n = len(m)
        print(f"=== {name}  (n={n} received groups) ===")
        for th in GATES:
            print(f"   gate margin>={th:>4}: keyed {np.mean(m >= th):.3f}")
        rej = ~acc
        rescuable = rej & (m >= 0.5)
        dead = rej & (m < 0.5)
        print(f"   frozen gate (margin>=5, deployed): {np.mean(m >= 5):.3f}")
        print(f"   rejects {rej.mean():.3f}: marginal/self-solve(>=0.5) {rescuable.sum()}/{rej.sum()}"
              f"  likely-dead(<0.5) {dead.sum()}/{rej.sum()}")
        print(f"   loosest-gate UPPER BOUND: ~{np.mean(m >= 0.5) * 100:.1f}% "
              f"(confirmability unverified; measured XOR-link rescue only ~2-7%)\n")
    print("Carousel period is session-dependent: 601-969 blocks x 0.4 s = 4.0-6.5 min, and changed")
    print("mid-session in M (897->601). The real music lever is coverage (merge), not single-receiver dwell.")


if __name__ == '__main__':
    main()
