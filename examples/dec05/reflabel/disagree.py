#!/usr/bin/env python3
"""Where v3 and a standard-tier label disagree: score both keys on the label's reference term and on
withheld codec evidence (LSF invalid-index flag, pre-sort inversions), in the label's final-pass decode
context (other hidden role decoded with its label). Development; descriptive.

    python disagree.py COMPARE.json LABELS.npz KEYED_DIR ALIGN.json TRACK.npz FIT.json OUT.json
"""
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import load_keyed, is_acelp, KEYED, Lags, RefTrack  # noqa: E402
from common import safe_sweep as sweep  # noqa: E402
from reflabel import group_frames, neighbour, frame_table, key_scores  # noqa: E402
from summarise import accept  # noqa: E402


def main():
    cmp_p, lab_p, kd, al, tr, fit_p, out = sys.argv[1:8]
    rows = [r for r in json.loads(Path(cmp_p).read_text())['rows'] if r['v3'] != r['label']]
    z = dict(np.load(lab_p))
    acc = accept(z)
    lab = {}
    for i in range(len(z['counter'])):
        if not z['val'][i] and acc[i]:
            lab[(int(z['counter'][i]), int(z['role'][i]))] = (int(z['k0'][i]), int(z['k1'][i]))
    K = load_keyed(kd)
    lags, T = Lags(al), RefTrack(tr)
    fj = json.loads(Path(fit_p).read_text())
    fit = dict(bias=np.array(fj['bias']), scale=np.array(fj['scale']))
    idx = {int(c): i for i, c in enumerate(K['counters'])}
    res = []
    for row in rows:
        c, r = row['counter'], row['role']
        i = idx[c]
        base = (c - K['first'])*60
        L = lags.at(base + 30)
        ref = np.array([T.get((K['t0'] + (base + s)*0.02 + L - T.t0)*T.rate - 32) for s in range(60)], np.float64)
        fr, cipher = group_frames(K['du'][i], K['ks'][i])
        good = np.zeros(60, bool)
        good[0::4] = good[1::4] = True
        rf = fr.copy()
        other = 5 - r
        for rr in (r, other):
            for s in range(rr, 60, 4):
                rf[s, 1 + KEYED] = fr[neighbour(rr, s), 1 + KEYED]
        if (c, other) in lab:
            ko = lab[(c, other)]
            good[other::4] = True
            for s in range(other, 60, 4):
                rf[s, 1] = cipher[s, 1] ^ ko[0]
                rf[s, 4] = cipher[s, 4] ^ ko[1]
        good[r::4] = True
        slots = [s for s in range(r, 60, 4) if is_acelp(fr[s, 0])]
        c0, c1 = cipher[slots, 1].astype(int), cipher[slots, 4].astype(int)
        kl, kv = tuple(row['label']), tuple(row['v3'])
        rf[slots, 1] = (c0 ^ kl[0]).astype(np.uint8)
        rf[slots, 4] = (c1 ^ kl[1]).astype(np.uint8)
        _, tables = sweep(rf, good, slots)
        S = key_scores([frame_table(tables[s], ref[s], fit) for s in slots], c0, c1)

        def ev(k):
            ix = ((c0 ^ k[0]) << 8) | (c1 ^ k[1])
            return dict(ref_score=round(float(S[k]), 1), rank=int((S.ravel() > S[k]).sum()),
                        ber=round(float(np.mean([tables[s][v, 16] > 0 for s, v in zip(slots, ix)])), 3),
                        inv=round(float(np.mean([tables[s][v, 17] > 0 for s, v in zip(slots, ix)])), 3),
                        mingap=round(float(np.mean([tables[s][v, 18] for s, v in zip(slots, ix)])), 1))
        rec = dict(counter=c, role=r, family=row['family'], nframes=len(slots), conf=row['conf'],
                   label=list(kl), v3=list(kv), xor=[kl[0] ^ kv[0], kl[1] ^ kv[1]],
                   base_inv=round(float(np.mean([(tables[s][:, 17] > 0).mean() for s in slots])), 3),
                   label_eval=ev(kl), v3_eval=ev(kv))
        res.append(rec)
        print(json.dumps(rec), flush=True)
    Path(out).write_text(json.dumps(res, indent=1) + '\n')


if __name__ == '__main__':
    main()
