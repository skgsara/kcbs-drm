"""n-frame curves for A2 (post hoc, as allowed in protocol.md): how hidden-byte identifiability falls when only n of
a role's 15 frames carry evidence (frames lost in reception, or a shorter window).

    python nframes.py FULL_DIR OUT.json [--draws 8]

For each non-null item on a hidden byte and each n in (1, 3, 5, 8, 11, 15), `draws` random n-frame subsets are
drawn (seeded per item). The four component scores are summed over the subset, and the combined logit is rebuilt
from them with the registered weights. The output is the mean tie-aware top-1 per (condition, core family, score, n).
Scores come from items.npz (float16 per frame), so prior and diag figures carry the rounding noted in analyze.py.
Exploratory: not part of the registered decision. Dropping a frame here removes only its evidence terms; the decode
itself still saw every frame, so this overstates what a receiver with lost frames would get.
"""
import argparse
import json
import sys
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle import HIDDEN, SCORES, core_family, standardise, tie_top1  # noqa: E402

NS = (1, 3, 5, 8, 11, 15)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('full')
    ap.add_argument('out')
    ap.add_argument('--draws', type=int, default=8)
    a = ap.parse_args()
    full = Path(a.full)
    weights = json.loads((full / 'summary.json').read_text())['weights']
    z = np.load(full / 'items.npz')
    meta = [json.loads(m) for m in z['meta']]
    pf = {k: z[f'pf_{k}'] for k in SCORES}
    hidden = set(HIDDEN)
    acc = defaultdict(list)
    for i, m in enumerate(meta):
        if m['null'] or (m['role'], m['j']) not in hidden:
            continue
        fam = core_family(m['family'])
        w = np.asarray(weights.get(fam, weights['ALL']))
        rng = np.random.default_rng([20261130, i, zlib.crc32(m['source'].encode())])
        comp = {k: pf[k][i].astype(np.float64) for k in SCORES}       # (256, 15)
        for n in NS:
            for _ in range(1 if n == 15 else a.draws):
                sel = np.sort(rng.choice(15, n, replace=False))
                tot = {k: comp[k][:, sel].sum(axis=1) for k in SCORES}
                tot['combined'] = np.stack([standardise(tot[k]) for k in SCORES], axis=1) @ w
                for k, s in tot.items():
                    acc[(m['cond'], fam, k, n)].append(tie_top1(s))
                    acc[(m['cond'], 'ALL', k, n)].append(tie_top1(s))
    out = defaultdict(lambda: defaultdict(dict))
    for (cond, fam, k, n), v in sorted(acc.items()):
        out[f'{cond}|{fam}'][k][n] = dict(top1=round(float(np.mean(v)), 3), draws=len(v))
    Path(a.out).write_text(json.dumps(out, indent=1))
    for key in sorted(out):
        print(key, {k: [out[key][k][n]['top1'] for n in NS] for k in ('combined', 'acoustic', 'prior')})


if __name__ == '__main__':
    main()
