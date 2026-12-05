#!/usr/bin/env python3
"""Score the frozen hidden-role listener v3's LSF key picks against reference labels (descriptive;
development data).

    python compare_v3.py OUT.json --pair LABELS.npz V3_DIR [--pair ...]

Labels pass summarise.accept(); per (counter, role) the final labelling pass is used. v3's picks come
from V3_DIR/joint.npz (gid indexes V3_DIR/live.npz counters). Reports, per role: labels matched to a
v3 pick, v3 top-1 exact (j0 and j1), j0 exact, label in v3's chain top 32, v3's gate (conf >= 0.7)
coverage and accuracy, and the same for v1's pick (v1_k0, v1_k1) saved alongside.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from summarise import accept, strict  # noqa: E402


def strict_(z, i):
    return bool(strict({k: v[i:i+1] for k, v in z.items() if hasattr(v, 'shape') and v.shape and len(v) == len(z['counter'])})[0])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out')
    ap.add_argument('--pair', nargs=2, action='append', required=True)
    a = ap.parse_args()
    rows = []
    for lab_path, v3 in a.pair:
        z = dict(np.load(lab_path))
        acc = accept(z)
        lab = {}
        for i in range(len(z['counter'])):
            if z['val'][i]:
                continue
            m = z['modes'][i][:int(z['nframes'][i])]
            fam = [('G' if (0x50 <= x <= 0x53 or 0x98 <= x <= 0x9b) else 'V' if 0x58 <= x <= 0x5b else
                    'T' if 0x60 <= x <= 0x63 else 'I' if 0x70 <= x <= 0x77 else 'O') for x in m]
            maj = max(set(fam), key=fam.count) if fam else 'O'
            lab[(int(z['counter'][i]), int(z['role'][i]))] = ((int(z['k0'][i]), int(z['k1'][i])), bool(acc[i]), float(z['margin'][i]),
                                                              maj, bool(strict_(z, i)))
        live = np.load(Path(v3)/'live.npz')
        J = dict(np.load(Path(v3)/'joint.npz'))
        cn = live['counters']
        for i in range(len(J['gid'])):
            c, r = int(cn[int(J['gid'][i])]), int(J['role'][i])
            if (c, r) not in lab or not lab[(c, r)][1]:
                continue
            t = lab[(c, r)][0]
            tk = (t[0] << 8) | t[1]
            top = J['top_keys'][i]
            rows.append(dict(src=Path(v3).name, counter=c, role=r, label=t, v3=(int(J['k0'][i]), int(J['k1'][i])),
                             v1=(int(J['v1_k0'][i]), int(J['v1_k1'][i])), conf=float(J['conf'][i]),
                             in_top=bool((top == tk).any()), nframes=int(J['nframes'][i]),
                             family=lab[(c, r)][3], strict=lab[(c, r)][4]))
    res = {}
    strata = [(2, None), (3, None), ('all', None)]
    strata += [('all', ('nframes', lo, hi)) for lo, hi in ((4, 9), (10, 14), (15, 15))]
    strata += [('all', ('family', f)) for f in 'GVTIO']
    strata += [('all', ('strict',))]
    for r, st in strata:
        R = [x for x in rows if r == 'all' or x['role'] == r]
        if st and st[0] == 'nframes':
            R = [x for x in R if st[1] <= x['nframes'] <= st[2]]
        elif st and st[0] == 'family':
            R = [x for x in R if x['family'] == st[1]]
        elif st and st[0] == 'strict':
            R = [x for x in R if x['strict']]
        key = str(r) if st is None else '_'.join(str(v) for v in st)
        if not R:
            continue
        g = [x for x in R if x['conf'] >= 0.7]
        res[key] = dict(
            n=len(R),
            v3_top1=sum(x['v3'] == x['label'] for x in R) / len(R),
            v3_j0=sum(x['v3'][0] == x['label'][0] for x in R) / len(R),
            v1_top1=sum(x['v1'] == x['label'] for x in R) / len(R),
            label_in_top32=sum(x['in_top'] for x in R) / len(R),
            gate_coverage=len(g) / len(R),
            gate_accuracy=(sum(x['v3'] == x['label'] for x in g) / len(g)) if g else None,
            gate_wrong=sum(x['v3'] != x['label'] for x in g),
            ungated_wrong=sum(x['v3'] != x['label'] for x in R if x['conf'] < 0.7))
    out = dict(pairs=a.pair, summary=res, rows=[{k: (list(v) if isinstance(v, tuple) else v) for k, v in x.items()} for x in rows])
    Path(a.out).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
