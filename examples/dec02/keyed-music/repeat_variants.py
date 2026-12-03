#!/usr/bin/env python3
"""Exploratory policies for hidden-role slots in music, built from a keyed_listen.py run.

    work/venv311/bin/python examples/dec02/keyed-music/repeat_variants.py work/nov27-keyed-6140 work/nov27-variants-6140

Each policy writes OUT/<policy>/keyed.192 and report.json for score_music.py:
  repeat     every received hidden-role slot (roles 1-3) of an accepted group carries a copy of
             its cycle's exact role-0 word (mode byte and all 32 octets);
  bytefill   hidden-role slots keep their own clear mode byte and 21 clear octets; masked octets
             are filled from the cycle's role-0 word (role 1: only j5-j10, j0-j4 are exact);
  hybrid     bytefill when the slot's mode byte equals the role-0 word's mode byte, else repeat.
These are chosen on the scored passage itself, so any gain is exploratory.
"""
import json
from pathlib import Path
import shutil
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import KEYED, write_g192  # noqa: E402
from keyed_listen import load_transport, words  # noqa: E402


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    rep = json.loads((src/'report.json').read_text())
    counters, du, present = load_transport(rep['transport'])
    with np.load(src/'keys.npz') as z:
        ks, acc = z['ks'], z['accepted']
    first, last = int(counters[0]), int(counters[-1])
    assert first == rep['first_counter']
    for policy in ('repeat', 'bytefill', 'hybrid'):
        n = (last-first+1)*60
        frames, keep = np.zeros((n, 33), np.uint8), np.zeros(n, bool)
        for i, c in enumerate(counters):
            if not acc[i]:
                continue
            on = np.repeat(present[i], 20)
            modes, pl = words(du[i])
            pl = pl.copy()
            pl[0::4][:, KEYED] ^= ks[i][:11]
            pl[1::4][:, KEYED[:5]] ^= ks[i][11:16]
            base = (int(c)-first)*60
            for s in range(60):
                r, s0 = s % 4, s - s % 4
                if not on[s] or not on[s0]:
                    continue
                w = np.concatenate([[modes[s]], pl[s]])
                ref = np.concatenate([[modes[s0]], pl[s0]])
                if r:
                    fill = KEYED[5:] if r == 1 else KEYED if r == 2 else KEYED[:10]
                    filled = w.copy()
                    filled[1:][fill] = ref[1:][fill]
                    if policy == 'repeat' or (policy == 'hybrid' and modes[s] != modes[s0]):
                        w = ref
                    else:
                        w = filled
                frames[base+s], keep[base+s] = w, True
        d = out/policy
        d.mkdir(parents=True, exist_ok=True)
        write_g192(d/'keyed.192', frames, keep)
        (d/'report.json').write_text(json.dumps(dict(rep, policy=policy, stream_sha256=None), indent=1))
        print(policy, int(keep.sum()), 'kept of', n)


if __name__ == '__main__':
    main()
