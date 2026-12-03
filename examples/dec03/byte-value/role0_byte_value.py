#!/usr/bin/env python3
"""What one exact ACELP byte is worth (--late: bytes j5-j10 from the previous role-0 word) on real broadcast speech: degrade role-0 words byte by byte.

    work/venv311/bin/python examples/dec03/byte-value/role0_byte_value.py work/nov28/keyed work/nov28/bytevalue

Starts from the keyed_listen.py stream (exact role 0, role-1 ACELP fill, roles 2-3 concealed). For each
variant, the masked byte(s) of every ACELP role-0 word are replaced by the same byte of the role-1 word
after it (exact j0-j4: a realistic neighbour fill). Each variant is decoded and its WAV written, for
score_am.py. The drop against the unmodified stream measures what exact knowledge of that byte class
is worth, as a proxy for hidden roles 2-3.
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import KEYED, write_g192  # noqa: E402
from keyed_listen import decode, is_acelp  # noqa: E402

VARIANTS = {'j0': [0], 'j1': [1], 'j2': [2], 'j3': [3], 'j4': [4], 'j01': [0, 1], 'j34': [3, 4], 'j01234': [0, 1, 2, 3, 4]}
LATE = {'late': [5, 6, 7, 8, 9, 10], 'gains579': [5, 7, 9]}


def read_g192(path):
    data = np.fromfile(path, '<u2')
    frames, keep, k = [], [], 0
    while k < len(data):
        sync, n = data[k], data[k+1]
        if sync == 0x6b21:
            frames.append(np.packbits(data[k+2:k+2+n] == 0x81))
            keep.append(True)
        else:
            frames.append(np.zeros(33, np.uint8))
            keep.append(False)
        k += 2 + n
    return np.array(frames), np.array(keep)


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])   # add --late for the j5-j10 variants
    out.mkdir(parents=True, exist_ok=True)
    frames, keep = read_g192(src/'keyed.192')
    slots = np.arange(len(frames))
    target = keep & (slots % 4 == 0) & is_acelp(frames[:, 0])
    nxt = np.minimum(slots + 1, len(frames) - 1)
    target &= keep[nxt]
    print('ACELP role-0 words with a kept role-1 neighbour:', int(target.sum()))
    info = {}
    variants = LATE if '--late' in sys.argv else VARIANTS
    if '--late' in sys.argv:
        # role-1 late bytes are copies of the role-0 word, so take them from the previous role-0 word
        prv = np.maximum(slots - 4, 0)
        target &= keep[prv]
        nxt = prv
        print('with a kept role-0 word 4 slots earlier:', int(target.sum()))
    for name, js in variants.items():
        f = frames.copy()
        cols = 1 + KEYED[js]
        f[np.ix_(np.flatnonzero(target), cols)] = frames[np.ix_(nxt[target], cols)]
        write_g192(out/f'{name}.192', f, keep)
        decode(out/f'{name}.192', out/f'{name}.wav', 32, ROOT/'work/evs_gcc_independent/EVS_dec')
        changed = int((f[target] != frames[target]).any(1).sum())
        info[name] = dict(bytes=js, words_changed=changed)
        print(name, changed)
    if '--late' in sys.argv:
        (out/'variants-late.json').write_text(json.dumps(dict(target_words=int(target.sum()), variants=info), indent=1))
        return
    (out/'variants.json').write_text(json.dumps(dict(target_words=int(target.sum()), variants=info), indent=1))


if __name__ == '__main__':
    main()
