"""Compare pre-frozen band predictions with held-out speech references."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from inputs import A1, HELD_SEOUL, fold_sources, score_mel

HERE = Path(__file__).resolve().parent
CONTROL = 'baseline'
TEST = 'augmented'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def fold_receipts(work):
    freezes = {}
    for fold in range(4):
        root = work/f'fold-{fold}'
        fit = json.loads((root/'fit.json').read_bytes())
        donors, tests = fold_sources(fold)
        if (fit['fold']!=fold or tuple(fit['donors'])!=donors or tuple(fit['test'])!=tests
                or fit['protocol_sha256']!=digest(HERE/'protocol.md')
                or fit['weights_sha256']!=digest(root/'weights.npz')):
            raise ValueError(f'fold {fold} has inconsistent training or test hashes')
        for name in tests:
            path = root/(name+'.npz')
            if digest(path)!=fit['test'][name]['prediction_file_sha256']:
                raise ValueError(f'{name} held-out file hash changed')
            freezes[name]=dict(path=path, fold=fold, fit_sha256=digest(root/'fit.json'), columns=fit['columns'])
    return freezes


def reduction(base, candidate):
    return float(100*(1 - candidate/base))


def measure(target, estimates, mode):
    errors = {k:est.astype(np.float64)-target for k,est in estimates.items()}
    frame = {k:np.mean(e*e, axis=1) for k,e in errors.items()}
    shape = {k:np.var(e, axis=1) for k,e in errors.items()}
    masked = dict(all=np.ones(len(target), dtype=bool), generic=np.isin(mode & 0xfc,[0x50,0x98]), voiced=(mode & 0xfc)==0x58)
    outputs = {}
    for group, valid in masked.items():
        if valid.any():
            mse = {k:float(v[valid].mean()) for k,v in frame.items()}
            centered = {k:float(v[valid].mean()) for k,v in shape.items()}
            outputs[group]=dict(frames=int(valid.sum()), mse=mse, centered_shape_mse=centered,
                                percent_reduction_vs_baseline={k:reduction(mse[CONTROL],v) for k,v in mse.items() if k!=CONTROL})
    block = np.arange(len(target))//50
    n = int(block[-1])+1
    sums = {k:np.bincount(block,weights=frame[k],minlength=n) for k in (CONTROL,TEST)}
    draws = np.random.default_rng([20261204,501,n]).integers(n,size=(10000,n))
    pct = 100*(1-sums[TEST][draws].sum(axis=1)/sums[CONTROL][draws].sum(axis=1))
    return dict(groups=outputs, block_bootstrap=dict(draws=10000,blocks=n,frames_per_block=50,
                        reduction_pct_ci95=np.quantile(pct,[.025,.975]).tolist()))


def score(work, output):
    # Resolve and hash every frozen test prediction before opening any score targets.
    frozen=fold_receipts(work)
    rows={}
    for name, record in frozen.items():
        path=record['path']
        with np.load(path,allow_pickle=False) as z:
            coords, mode = z['coordinates'], z['mode']
            if not len(coords) or np.any(np.diff(coords)!=1) or len(coords)!=len(mode):
                raise ValueError('this bootstrap requires contiguous score coordinates')
            estimates={k:z[k] for k in z.files if k not in ('coordinates','mode')}
        target=score_mel(record['fold'], name)
        if target.shape!=(len(coords),32) or not np.isfinite(target).all():
            raise ValueError(f'{name} invalid evaluation target')
        if any(v.shape!=target.shape or not np.isfinite(v).all() for v in estimates.values()):
            raise ValueError(f'{name} incompatible frozen estimate array')
        rows[name]=dict(**measure(target,estimates,mode), fit_receipt_sha256=record['fit_sha256'],
                        predictions_sha256=digest(path), coordinates=[int(coords[0]),int(coords[-1])],
                        target_sha256=sha256(np.ascontiguousarray(target).tobytes()).hexdigest(),
                        feature_columns=record['columns'])
    def summarize(names):
        metrics=[rows[n]['groups']['all'] for n in names]
        delta=np.array([m['percent_reduction_vs_baseline'][TEST] for m in metrics])
        shuffled=np.array([reduction(m['mse']['shuffle'],m['mse'][TEST]) for m in metrics])
        return dict(positive_sources=int((delta>0).sum()), material_sources=int((delta>=.5).sum()),
                    median_paired_percent=float(np.median(delta)), median_vs_shuffle_percent=float(np.median(shuffled)),
                    median_by_group_pct={k:float(np.median([m['percent_reduction_vs_baseline'][k] for m in metrics]))
                                         for k in ('pitch','gain','lsf','residual')})
    groups={k:summarize(v) for k,v in [('A1',A1),('Seoul',HELD_SEOUL)]}
    gate=bool(rows[next(iter(A1))]['groups']['all']['percent_reduction_vs_baseline'][TEST]>0 and
              all(g['positive_sources']>=3 and g['median_paired_percent']>=.5 and g['median_vs_shuffle_percent']>0 for g in groups.values()))
    result=dict(protocol_sha256=digest(HERE/'protocol.md'),scorer_sha256=digest(Path(__file__)),
                cohorts=groups, passes_screen=gate, sources=rows)
    with output.open('x') as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write('\n')
    print(json.dumps(groups), 'passes',gate,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    score(args.work,args.output)
