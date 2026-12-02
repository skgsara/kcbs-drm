"""Directly estimate conditional voiced-speech resonance medians across held-out recordings."""
import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from model import endpoint_formants
from prepare import CACHE, HERE, ROOT, digest
from study import references


def acoustic_input(s):
    mode=s['mode']
    kinds=np.r_[0x50:0x54,0x58:0x5c,0x98:0x9c]
    x=np.column_stack([mode[:,None]==kinds,s['features'][:,232:315],s['features'][:,315:363],s['anchor']])
    context=np.zeros_like(x)
    count=np.zeros(len(mode),int)
    good=s['layout']>=0
    for row in np.flatnonzero(good):
        for side in (-1,1):
            for distance in (1,2):
                near=row+distance*side
                if not 0<=near<len(mode) or not good[near] or s['coords'][near]!=s['coords'][row]+distance*side:
                    break
                context[row]+=x[near]
                count[row]+=1
    return x,context/np.maximum(1,count[:,None])


def predict(feats,labels,targets):
    outputs=[]
    for j in range(2):
        model=HistGradientBoostingRegressor(loss='quantile',quantile=.5,learning_rate=.05,max_iter=80,max_leaf_nodes=7,
                min_samples_leaf=25,l2_regularization=5.,max_bins=32,early_stopping=False,random_state=443)
        model.fit(feats,labels[:,j])
        outputs.append(model.predict(targets))
    return np.column_stack(outputs)


def quality(abs_error):
    return dict(windows=len(abs_error),median_abs_hz=np.median(abs_error,axis=0).tolist(),
                mean_abs_hz=abs_error.mean(axis=0).tolist(),joint_within_100_200=float(np.mean((abs_error<=[100,200]).all(axis=1))))


def run(directory,output):
    if digest(HERE/'resonance-protocol.md')!='a9195b80882da8aab99801d33214be8c5fd480fe9459c9adb85f4ba95f87a87d':
        raise ValueError('resonance protocol changed')
    physical=json.loads((directory/'physical.json').read_bytes())
    allx,allc,labels,stock,modes=[],[],[],[],[]
    for r in physical['development']:
        archive=directory/(r['source']+'.npz')
        pcmfile=CACHE/r['source']/'clean.pcm'
        if digest(archive)!=r['archive_sha256'] or digest(pcmfile)!=r['matching_stock_pcm']:
            raise ValueError('derived input changed')
        with np.load(archive,allow_pickle=False) as z:
            s={k:z[k] for k in z.files}
        _,(rows,y)=references(s,np.fromfile(pcmfile,'<i2'))
        x,c=acoustic_input(s)
        allx.append(x[rows]); allc.append(c[rows]); labels.append(y)
        modes.append(s['mode'][rows])
        stock.append(endpoint_formants(s['truth'][rows]))
    records=[]
    all_errors={}
    for i in range(len(labels)):
        other=[j for j in range(len(labels)) if j!=i]
        def donors(seq):
            return np.concatenate([seq[j] for j in other])
        y=donors(labels)
        x=donors(allx)
        c=donors(allc)
        tests=allx[i]
        testc=allc[i]
        mode=modes[i]
        shuffled=np.arange(len(mode))
        for k in np.unique(mode):
            candidates=np.flatnonzero(mode==k)
            order=np.random.default_rng([443,20261203,i,int(k)]).permutation(candidates)
            shuffled[order]=np.roll(order,1)
        local=predict(x,y,tests)
        alltests=np.vstack([np.column_stack([tests,testc]),np.column_stack([tests,testc[shuffled]])])
        ordered,sham=np.split(predict(np.column_stack([x,c]),y,alltests),2)
        pred=dict(median=np.broadcast_to(np.median(y,axis=0),labels[i].shape),local=local,ordered=ordered,shuffled=sham)
        scores={}
        stock_ok=np.isfinite(stock[i]).all(axis=1)
        for k,v in pred.items():
            error=np.abs(v-labels[i])
            all_errors.setdefault(k,[]).append(error)
            scores[k]=dict(pcm=quality(error),against_stock_endpoint=quality(abs(v[stock_ok]-stock[i][stock_ok])))
        records.append(dict(source=physical['development'][i]['source'],donor_windows=len(y),arms=scores,
                            changed_neighbor_tuples=int(np.sum(shuffled!=np.arange(len(shuffled))))))
        print(records[-1]['source'], {k:np.round(v['pcm']['median_abs_hz']).tolist() for k,v in scores.items()},flush=True)
    pooled={k:quality(np.concatenate(v)) for k,v in all_errors.items()}
    wins={}
    primary=np.array(pooled['ordered']['median_abs_hz'])
    for k in ('median','local','shuffled'):
        counts=sum(np.array(r['arms']['ordered']['pcm']['median_abs_hz'])<r['arms'][k]['pcm']['median_abs_hz'] for r in records)
        wins[k]=dict(sources_with_lower_error=counts.tolist(),pooled_improvement=(1-primary/pooled[k]['median_abs_hz']).tolist())
    context=all(min(v['sources_with_lower_error'])>=3 and min(v['pooled_improvement'])>0 for v in wins.values())
    files=[HERE/k for k in ('prepare.py','model.py','study.py','resonance.py','resonance-protocol.md')]
    with output.open('x') as out:
        json.dump(dict(folds=records,pooled=pooled,ordered_comparison=wins,context_improvement=context,
                       waveform_test_eligible=bool(context and min(wins['local']['pooled_improvement'])>=.1),
                       physical_receipt_sha256=digest(directory/'physical.json'),
                       sha256={str(p.relative_to(ROOT)):digest(p) for p in files}),out,indent=2,allow_nan=False)
        out.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    with threadpool_limits(limits=1):
        run(a.inputs,a.output)
