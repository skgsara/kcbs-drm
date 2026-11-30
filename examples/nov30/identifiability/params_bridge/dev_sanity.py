"""DEV sanity check of the rebuilt params pipeline on the real T1 setting.

    python examples/nov30/identifiability/params_bridge/dev_sanity.py --groups 40 --seed 1 [--jobs 2]

The published DEV figure (method-panel README: 0.638 tie-aware top-1 on 1,000 items) is the frozen run
`--inputs dev.T1.inputs.npz --groups 200 --seed 11 --exclude v3g120` (registration.json, item2_tuning:
"final dev.T1 run equals --groups 200 --seed 11 --exclude v3g120"; v3g120 = the 120 groups the weights were
fitted on, = select_groups(--groups 120 --seed 7)).  This script
  1. checks that select_groups on the rebuilt dev.T1 inputs reproduces the registered v3g120 group list,
  2. reconstructs the seed-11 200-group evaluation set, draws a seeded random subset of --groups of it,
  3. runs the frozen predict path on exactly those groups (mp.predict with --exclude = every other target group),
     with the rebuilt model and the frozen weights, and
  4. scores the role-1 j0..4 predictions against the rebuilt DEV labels (dev.T1.truth.npz; read here only,
     never by predict): tie-aware top-1, mean log2 loss, per capture.
Groups outside the 200-set's warm-up chain are scored after a reset + 2-group warm-up, as in predict; the
published run sometimes continued from a neighbouring evaluated group, so per-item values can differ slightly.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from common import DEV_DIR, MODEL, OUT, ROOT, frozen_weight_vector, mp, sha256

REGISTRATION = ROOT/'examples/nov28/blind-mask-benchmark/method-panel/registration/registration.json'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--groups', type=int, default=40)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--model', default=str(MODEL))
    ap.add_argument('--out', default=str(OUT/'dev_sanity'))
    ap.add_argument('--rescore', action='store_true', help='re-score an existing dev.T1.pred.npz (no decoding)')
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    inputs, truth_path = DEV_DIR/'dev.T1.inputs.npz', DEV_DIR/'dev.T1.truth.npz'
    d = np.load(inputs)
    reg = json.loads(REGISTRATION.read_text())['item2_tuning']['per_method']['params']['sets']
    v3 = next(v['group_ids'] for k, v in reg.items() if k.startswith('dev.T1 v3g120'))
    g20 = next(v['group_ids'] for k, v in reg.items() if k.startswith('dev.T1 g20'))
    sel7 = [str(x) for x in d['group_id'][mp.select_groups(d, 120, 7)]]
    sel1 = [str(x) for x in d['group_id'][mp.select_groups(d, 20, 1)]]
    final200 = mp.select_groups(d, 200, 11, exclude=v3)
    rng = np.random.default_rng(a.seed)
    sub = np.sort(rng.choice(final200, min(a.groups, len(final200)), replace=False))
    all_targets = d['group_id'][mp.select_groups(d)]
    keep = set(d['group_id'][sub].tolist())
    exclude = [g for g in all_targets.tolist() if g not in keep]
    t0 = time.time()
    prev = json.loads((out/'dev_sanity.json').read_text()) if (out/'dev_sanity.json').exists() else {}
    if a.rescore:
        pred = dict(np.load(out/'dev.T1.pred.npz'))
        if sorted(set(pred['group'].tolist())) != sorted(keep):
            raise SystemExit('existing predictions are for other groups')
        elapsed = prev.get('seconds', float('nan'))
    else:
        pred = mp.predict(inputs, out/'dev.T1.pred.npz', model_path=Path(a.model), weights=frozen_weight_vector(),
                          jobs=a.jobs, exclude=exclude, log=lambda m: print(m, flush=True))
        elapsed = time.time() - t0
    t = np.load(truth_path)
    gid = {g: i for i, g in enumerate(t['group_id'])}
    y = np.array([t['truth'][gid[g], 11*r + j] for g, r, j in zip(pred['group'], pred['role'], pred['j'])])
    lp = pred['logp']
    lt = lp[np.arange(len(y)), y]
    greater = (lp > lt[:, None]).sum(1)
    ties = (lp == lt[:, None]).sum(1)
    top1 = np.where(greater == 0, 1.0/ties, 0.0)
    loss = -lt/np.log(2)
    cap = np.array([g.split(':')[0] for g in pred['group']])
    groups, gi = np.unique(pred['group'], return_inverse=True)
    cnt, tot = np.bincount(gi), np.bincount(gi, top1)
    brng = np.random.default_rng(20261128)
    boot = [tot[k].sum()/cnt[k].sum() for k in (brng.integers(0, len(groups), len(groups)) for _ in range(2000))]
    conf = np.exp(lp.max(1))
    res = dict(inputs=str(inputs), model=str(a.model), model_sha256=sha256(a.model),
               v3g120_reproduced=sel7 == v3, g20_reproduced=sel1 == g20,
               evaluation_set='select_groups(dev.T1, 200, seed 11, exclude v3g120) -> seeded subset',
               subset_seed=a.seed, groups=int(len(sub)), items=int(len(y)), top1=float(top1.mean()),
               top1_group_bootstrap_95ci=[float(x) for x in np.quantile(boot, [0.025, 0.975])],
               called_at_conf={str(th): dict(called=int((conf >= th).sum()),
                                             correct=int((top1[conf >= th] == 1).sum())) for th in (0.98, 0.995)},
               mean_log2_loss=float(loss.mean()), seconds=round(elapsed, 1),
               seconds_per_item=round(elapsed/max(1, len(y)), 2),
               per_capture={c: dict(items=int((cap == c).sum()), top1=float(top1[cap == c].mean()),
                                    mean_log2_loss=float(loss[cap == c].mean())) for c in np.unique(cap)},
               per_j={int(j): float(top1[pred['j'] == j].mean()) for j in np.unique(pred['j'])},
               published=dict(top1=0.638, log2_loss=2.47, items=1000, note='frozen run, groups 200 seed 11; '
                              'registered re-measurement on the common subset: 0.647 / 2.385; pre-freeze 20-group '
                              'rerun 0.45 / 9.94 (frozen 20-group model: 0.67 / 2.28)'),
               group_ids=[str(x) for x in d['group_id'][sub]])
    (out/'dev_sanity.json').write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != 'group_ids'}, indent=1))


if __name__ == '__main__':
    main()
