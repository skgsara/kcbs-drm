"""Dwell/carousel headroom: coverage of received groups vs acceptance-gate strictness (2026-12-05).

    work/venv311/bin/python examples/dec05/keying/dwell_headroom.py

Grounds the owner's question "does staying on frequency longer improve quality?". The per-group
solver (scripts/group_text_keys.py) keys a group from its own three phases, no carousel needed
(~94% of COMPLETE groups). What time-on-frequency buys is (1) a SAFELY looser acceptance gate --
the text carousel repeats ~4.7 min, so a repeat independently confirms a marginal key that a live
receiver would reject to avoid a track-killing wrong key -- and (2) rescue of incomplete groups
from complete copies seen elsewhere in the carousel. This prints the coverage-vs-gate curve and
splits the current rejects into carousel-rescuable (marginal) vs likely-dead. Development data
(work/devsets/{dev0448,dev1246}); descriptive; these are CLEAN captures so the ceiling here is
optimistic vs a rough live night (the 30-55% figure in docs/iq-only-roadmap.md). The live warm-up
curve (coverage vs elapsed time for an incrementally-learning receiver) is NOT measured here --
the batch devsets already know the whole carousel.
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
        print(f"   current keyed (batch gate): {acc.mean():.3f}")
        print(f"   rejects {rej.mean():.3f}: carousel-rescuable(>=0.5) {rescuable.sum()}/{rej.sum()}"
              f"  likely-dead(<0.5) {dead.sum()}/{rej.sum()}")
        print(f"   dwell headroom (clean capture): +{rescuable.mean() * 100:.1f} pts"
              f"  -> ceiling ~{(acc.mean() + rescuable.mean()) * 100:.1f}%\n")
    print("Carousel period ~4.7 min (docs/received-hq-blind-recovery-handoff-2026-11-30.zh.md):")
    print("a full pass is the dwell needed to harvest one complete copy of every carouselling record.")


if __name__ == '__main__':
    main()
