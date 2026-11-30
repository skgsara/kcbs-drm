"""Merge score.py outputs and summarise params' oracle-mode top-1 by condition, byte group and j.

    python examples/nov30/identifiability/params_bridge/summarize.py OUT.json A.npz [B.npz ...]

Later files replace earlier ones item by item (key: source, group, role, j, condition), so a rerun of a subset
supersedes it.  Reported per condition: tie-aware top-1, mean log2 rank, mean log2 loss; split into the text-
revealed bytes (role 0, role-1 j0..4) and the 27 hidden bytes (role-1 j5..10, role 2, role-3 j0..9); per j; and
bytes called at max-probability >= 0.98 / 0.995 with the number correct.
"""
import json
import sys

import numpy as np


def load(paths):
    rows = {}
    for p in paths:
        d = np.load(p)
        for k in range(len(d['logp'])):
            key = (str(d['source'][k]), int(d['group'][k]), int(d['role'][k]), int(d['j'][k]), str(d['condition'][k]))
            rows[key] = (d['logp'][k], int(d['mask_true'][k]), float(d['top1'][k]), float(d['rank'][k]))
    keys = sorted(rows)
    return keys, np.array([rows[k][0] for k in keys]), np.array([rows[k][1] for k in keys]), \
        np.array([rows[k][2] for k in keys]), np.array([rows[k][3] for k in keys])


def block(sel, logp, truth, top1, rank):
    n = int(sel.sum())
    if not n:
        return dict(n=0)
    lp = logp[sel]
    conf = np.exp(lp.max(1))
    out = dict(n=n, top1=round(float(top1[sel].mean()), 4), mean_log2_rank=round(float(np.log2(rank[sel]).mean()), 3),
               mean_log2_loss=round(float(-lp[np.arange(n), truth[sel]].mean()/np.log(2)), 3))
    for th in (0.98, 0.995):
        c = conf >= th
        out[f'called_{th}'] = [int(c.sum()), int((top1[sel][c] == 1).sum())]
    return out


def main():
    out, paths = sys.argv[1], sys.argv[2:]
    keys, logp, truth, top1, rank = load(paths)
    role = np.array([k[2] for k in keys])
    j = np.array([k[3] for k in keys])
    cond = np.array([k[4] for k in keys])
    hidden = ((role == 1) & (j >= 5)) | (role == 2) | ((role == 3) & (j <= 9))
    revealed = (role == 0) | ((role == 1) & (j <= 4))
    res = dict(inputs=paths, items=len(keys), by_condition={})
    for c in np.unique(cond):
        m = cond == c
        res['by_condition'][str(c)] = dict(
            all=block(m, logp, truth, top1, rank),
            text_revealed_16=block(m & revealed, logp, truth, top1, rank),
            hidden_27=block(m & hidden, logp, truth, top1, rank),
            role_3_j10=block(m & (role == 3) & (j == 10), logp, truth, top1, rank),
            per_j={int(v): round(float(top1[m & (j == v)].mean()), 3) for v in np.unique(j[m])},
            per_role={int(v): round(float(top1[m & (role == v)].mean()), 3) for v in np.unique(role[m])})
    with open(out, 'w') as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
