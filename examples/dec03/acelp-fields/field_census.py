#!/usr/bin/env python3
"""Which EVS fields the masked bytes j0-j10 carry, per mode byte, from exact role-0 words received from IQ.

    work/venv311/bin/python examples/dec03/acelp-fields/field_census.py KEYED_DIR OUT.json

KEYED_DIR is a keyed_listen.py output (keys.npz and report.json with the receiver transport). The
exact role-0 words of accepted groups are decoded in broadcast order by the instrumented reference
decoder (scripts/mask_method_params.py --build), with every other slot erased. Each bit-reader call is
attributed to its source site via addr2line. For every mode byte and every masked byte j (frame bits
8+24j .. 15+24j) the census counts which sites read those bits. Context dependence is not modelled:
the hidden roles' real neighbours differ from the erasures used here.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from mask_method_params import open_decoder, parse_logs, site_names, RATE, KIND_BIT, KIND_NEXT, KIND_ABS, KIND_ABS1  # noqa: E402
from group_key_audit import KEYED  # noqa: E402
from keyed_listen import load_transport, words  # noqa: E402


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    rep = json.loads((src/'report.json').read_text())
    counters, du, present = load_transport(rep['transport'])
    with np.load(src/'keys.npz') as z:
        ks, acc = z['ks'], z['accepted']
    first, last = int(counters[0]), int(counters[-1])
    n = (last-first+1)*60
    frames, good = np.zeros((n, 33), np.uint8), np.zeros(n, bool)
    for i, c in enumerate(counters):
        if not acc[i] or not present[i].all():
            continue
        m, p = words(du[i])
        p = p.copy()
        p[0::4][:, KEYED] ^= ks[i][:11]
        b = (int(c)-first)*60
        frames[b:b+60, 0], frames[b:b+60, 1:] = m, p
        good[b:b+60:4] = True
    dec = open_decoder(1)
    dec.reset(RATE)
    pcm, diag = dec.feed(frames, good)
    dec.close()
    L = parse_logs(pcm)
    readers = np.isin(L['kind'], (KIND_BIT, KIND_NEXT, KIND_ABS, KIND_ABS1))
    names = site_names(np.unique(L['addr'][readers]))
    census = defaultdict(lambda: defaultdict(Counter))
    nwords = Counter()
    for r in np.flatnonzero(good):
        nwords[int(frames[r, 0])] += 1
    for row, addr, nb, pos in zip(L['row'][readers], L['addr'][readers], L['nbits'][readers], L['pos'][readers]):
        if not good[row]:
            continue
        mode = int(frames[row, 0])
        lo, hi = int(pos), int(pos) + max(int(nb), 1)
        for j in range(11):
            a, b = 8 + 24*j, 16 + 24*j
            if lo < b and hi > a:
                census[mode][j][names[int(addr)].split(' ')[0] + ' ' + names[int(addr)].split(' ')[-1]] += 1
    res = {}
    for mode in sorted(census):
        res['0x%02x' % mode] = dict(words=nwords[mode], core=Counter(map(int, diag['core'][good & (frames[:, 0] == mode)])).most_common(2),
                                    coder_type=Counter(map(int, diag['coder_type'][good & (frames[:, 0] == mode)])).most_common(3),
                                    bytes={str(j): census[mode][j].most_common(6) for j in range(11)})
    out.write_text(json.dumps(res, indent=1) + '\n')
    for mode, v in res.items():
        if v['words'] >= 30:
            print(mode, v['words'], v['core'], v['coder_type'])
            for j in range(5):
                print('   j%d' % j, [(k.split(' ')[0], c) for k, c in v['bytes'][str(j)][:4]])


if __name__ == '__main__':
    main()
