#!/usr/bin/env python3
"""What a falsely accepted key byte costs on real broadcast speech: random XOR per group and byte.

    work/venv311/bin/python examples/dec03/byte-value/random_xor.py work/nov28/keyed work/nov28/randxor

Starts from the keyed_listen.py stream (exact role 0, role-1 ACELP fill, roles 2-3 concealed). A wrong
key byte applies one fixed XOR to every word of its role in the group, so each variant draws one
non-zero random byte per group and per masked byte j and XORs it into byte j of every ACELP role-0
word of that group. Variants j0, j1, j2, j01 and j012, three seeds each, plus 'conceal' (every
ACELP role-0 word erased), which is the alternative to a commit. Scored with score_am.py.
--late: variant 'late' only (bytes j5-j10, one random XOR each per group).
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from group_key_audit import KEYED, write_g192  # noqa: E402
from keyed_listen import decode, is_acelp  # noqa: E402
from role0_byte_value import read_g192  # noqa: E402

VARIANTS = {'j0': [0], 'j1': [1], 'j2': [2], 'j01': [0, 1], 'j012': [0, 1, 2]}
LATE = {'late': [5, 6, 7, 8, 9, 10]}
SEEDS = (20261203, 20261204, 20261205)


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    frames, keep = read_g192(src/'keyed.192')
    slots = np.arange(len(frames))
    target = keep & (slots % 4 == 0) & is_acelp(frames[:, 0])
    group = slots // 60
    ng = int(group[-1]) + 1
    print('ACELP role-0 words:', int(target.sum()), 'groups', ng)
    info = {}
    late = '--late' in sys.argv
    if not late:
        k = keep.copy()
        k[target] = False
        write_g192(out/'conceal.192', frames, k)
        decode(out/'conceal.192', out/'conceal.wav', 32, ROOT/'work/evs_gcc_independent/EVS_dec')
        info['conceal'] = dict(words_erased=int(target.sum()))
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        x = rng.integers(1, 256, size=(ng, 5)).astype(np.uint8)          # draws of the j0-j4 run
        x = np.concatenate([x, rng.integers(1, 256, size=(ng, 6)).astype(np.uint8)], 1)
        for name, js in (LATE if late else VARIANTS).items():
            f = frames.copy()
            t = np.flatnonzero(target)
            for j in js:
                f[t, 1 + KEYED[j]] ^= x[group[t], j]
            tag = f'{name}-s{seed}'
            write_g192(out/f'{tag}.192', f, keep)
            decode(out/f'{tag}.192', out/f'{tag}.wav', 32, ROOT/'work/evs_gcc_independent/EVS_dec')
            info[tag] = dict(bytes=js, seed=seed)
            print(tag)
    (out/('variants-late.json' if late else 'variants.json')).write_text(json.dumps(dict(target_words=int(target.sum()), variants=info), indent=1))


if __name__ == '__main__':
    main()
