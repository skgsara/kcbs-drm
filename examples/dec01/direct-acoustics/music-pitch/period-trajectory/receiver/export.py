"""Refit the registered donor-only forest and export primitive numerical arrays."""
import argparse
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import predict as frozen


def pack(forest):
    roots=[];features=[];thresholds=[];left=[];right=[];leaves=[]
    nodes=leaf_offset=0
    for tree in forest.estimators_:
        branch=tree.tree_
        terminal=branch.children_left==-1
        left_child=branch.children_left.astype(np.int32)+nodes
        right_child=branch.children_right.astype(np.int32)+nodes
        leaf_ids=-1-leaf_offset-np.arange(terminal.sum(),dtype=np.int32)
        left_child[terminal]=right_child[terminal]=leaf_ids
        level=branch.threshold.astype(np.float32)
        # sklearn compares float32 features with float64 thresholds. Rounding
        # the thresholds down to the nearest float32 preserves every such split.
        high=level.astype(float)>branch.threshold
        level[high]=np.nextafter(level[high],np.float32(-np.inf))
        roots.append(nodes)
        features.append(branch.feature.astype(np.int16));thresholds.append(level)
        left.append(left_child);right.append(right_child)
        leaves.append(branch.value[terminal,:,0].astype(np.float32))
        nodes+=len(terminal);leaf_offset+=int(terminal.sum())
    return dict(roots=np.asarray(roots,np.int32),feature=np.concatenate(features),
                threshold=np.concatenate(thresholds),left=np.concatenate(left),right=np.concatenate(right),
                distribution=np.concatenate(leaves),n_features=np.int32(forest.n_features_in_))


def main(weights,work):
    work.mkdir(parents=True,exist_ok=True)
    forest,donors=frozen.train()
    prior=frozen.WORK/'forecast/forecast.json'
    import json
    seal=json.loads(prior.read_bytes())
    if (frozen.digest(frozen.HERE/'protocol.md')!=seal['protocol_sha256'] or
            frozen.digest(Path(frozen.__file__))!=seal['predictor_sha256'] or donors!=seal['training']):
        raise ValueError('Different frozen training specification')
    data=pack(forest)
    with weights.open('xb') as dest:np.savez_compressed(dest,**data)
    receipts={}
    for name,source,pin,start,n,_ in frozen.fit.inputs():
        with np.load(source,allow_pickle=False) as z:
            coords=(z['ticks'][:,None]*20+np.arange(20)).ravel()
            take=(coords>=start)&(coords<start+n)
            words=z['direct_octets'].reshape(-1,33)[take]
            seen=z['direct_octet_mask'].reshape(-1,33)[take]
        if not np.all(seen==frozen.VISIBLE):raise ValueError('Incomplete reference projection')
        x=frozen.features(words);distribution=forest.predict(x)
        _,allowed=frozen.physical(words)
        scores=np.maximum(distribution,1e-12)*np.where(allowed,1.,.04)
        with np.load(frozen.WORK/'forecast'/seal['forecasts'][name]['file'],allow_pickle=False) as expected:
            seq=frozen.path(scores)
            if not np.array_equal(seq,expected['sequence']) or not np.array_equal(frozen.sonify(seq),expected['waveform']):
                raise ValueError(f'Original refit differs on {name}')
        with (work/(name+'.npz')).open('xb') as out:np.savez_compressed(out,x=x,scores=scores)
        receipts[name]=dict(input=str(source.relative_to(frozen.ROOT)),projection_sha256=pin,first=start,words=n,
                            original_npz_sha256=seal['forecasts'][name]['sha256'])
    frozen.write_json(work/'export.json',dict(forecast_seal_sha256=frozen.digest(prior),model_sha256=frozen.digest(weights),
            trees=len(data['roots']),nodes=len(data['feature']),leaves=len(data['distribution']),bytes=weights.stat().st_size,
            observations=receipts,sklearn_version=__import__('sklearn').__version__))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('weights',type=Path);p.add_argument('work',type=Path)
    a=p.parse_args()
    with threadpool_limits(limits=1): main(a.weights,a.work)
