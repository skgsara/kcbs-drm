"""Optimize paired residual models on matching donor-only speech sequences."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from inputs import A1_PINS, HERE, PROTOCOL_SHA, SEOUL_DONORS, WITHHELD, digest, direct_input, donor_targets, feature_matrix
from model import Corrector
from objective import gradient_check

BLOCK=48
ARMS=('intelligibility','mse')


@dataclass
class Donor:
    features: np.ndarray
    ridge: np.ndarray
    mel: np.ndarray
    octave: np.ndarray
    threshold: float


def prepare_external(out):
    out.mkdir(parents=True,exist_ok=False)
    records={}
    for name in SEOUL_DONORS:
        m,t=donor_targets(name,2400)
        x=direct_input(name,2400)
        path=out/(name+'.npz')
        np.savez_compressed(path,physical=x,mel=m,octave=t)
        records[name]=digest(path)
    (out/'manifest.json').write_text(json.dumps(records,indent=2)+'\n')


def train_fold(work,fold,receiver_dir):
    if digest(HERE/'protocol.md')!=PROTOCOL_SHA:
        raise ValueError('unexpected study protocol')
    ridge_dir=work/'ridge'/f'fold-{fold}'
    manifest_path=work/'ridge/manifest.json'
    manifest=json.loads(manifest_path.read_bytes())
    prefix=f'fold-{fold}/'
    for fit in manifest['fits']:
        for output in fit['outputs']:
            if output['file'].startswith(prefix):
                if digest(work/'ridge'/output['file'])!=output['sha256']:
                    raise ValueError('ridge input differs from its registered fit')
                name=Path(output['file']).stem
                excluded={list(A1_PINS)[fold]}
                if name in A1_PINS:
                    excluded.add(name)
                if set(fit['excluded_A1'])!=excluded or excluded.intersection(fit['training_A1']):
                    raise ValueError('held-out A1 source entered the initial fit')
    external=work/'external'
    checks=json.loads((external/'manifest.json').read_bytes())
    target=list(A1_PINS)[fold]
    a1=[name for name in A1_PINS if name!=target]
    donors=a1+list(SEOUL_DONORS)
    rows=[]
    provenance={}
    for name in donors:
        ridge_path=ridge_dir/(name+'.npy')
        base=np.load(ridge_path,allow_pickle=False)
        if name in a1:
            physical=direct_input(name)
            mel,octave=donor_targets(name,len(base))
        else:
            path=external/(name+'.npz')
            if digest(path)!=checks[name]:
                raise ValueError('external donor cache changed')
            with np.load(path,allow_pickle=False) as z:
                physical,mel,octave=(z[k] for k in ('physical','mel','octave'))
        threshold=float(.02*np.percentile(octave.sum(axis=1),95))
        x=feature_matrix(base,physical)
        rows.append(Donor(x,base,mel,octave,threshold))
        provenance[name]=dict(frames=len(x),ridge_sha256=digest(ridge_path))
    x_all=np.vstack([r.features for r in rows])
    mean=x_all.mean(axis=0,dtype=np.float64).astype(np.float32)
    scale=np.maximum(x_all.std(axis=0,dtype=np.float64),.1).astype(np.float32)
    del x_all
    for r in rows:
        r.features=np.clip((r.features-mean)/scale,-6,6)
    local=[(i,s) for i,r in enumerate(rows[:len(a1)]) for s in range(0,len(r.features)-BLOCK+1,BLOCK)]
    extra=[(i,s) for i,r in enumerate(rows) if i>=len(a1) for s in range(0,len(r.features)-BLOCK+1,BLOCK)]
    models={arm:Corrector(len(mean),20261231+fold) for arm in ARMS}
    trace=[]
    for epoch in range(18):
        rng=np.random.default_rng([20261231,fold,epoch])
        blocks=local+[extra[i] for i in rng.choice(len(extra),min(len(extra),2*len(local)),replace=False)]
        rng.shuffle(blocks)
        totals={arm:0. for arm in ARMS}
        for n in range(0,len(blocks),8):
            batch=blocks[n:n+8]
            mats=[np.stack([getattr(rows[i],key)[s:s+BLOCK] for i,s in batch])
                  for key in ('features','ridge','mel','octave')]
            threshold=np.array([rows[i].threshold for i,_ in batch],np.float32)
            for arm in ARMS:
                loss=models[arm].update(*mats,threshold,arm,.001 if epoch<12 else .00035)
                totals[arm]+=len(batch)*loss
        trace.append(dict(epoch=epoch+1,blocks=len(blocks),**{k:v/len(blocks) for k,v in totals.items()}))
        if (epoch+1)%6==0:
            print(f'{target} epoch {epoch+1}: {trace[-1]}',flush=True)
    model_dir=work/'models'
    model_dir.mkdir(exist_ok=True)
    parameter_file=model_dir/f'fold-{fold}-weights.npz'
    params={f'{k}_{i}':v for k,net in models.items() for i,v in enumerate(net.weights)}
    with parameter_file.open('xb') as stream:
        np.savez_compressed(stream,mean=mean,scale=scale,**params)
    outputs={}
    for name in [target]+(list(WITHHELD) if fold==0 else []):
        base=np.load(ridge_dir/(name+'.npy'),allow_pickle=False)
        physical=direct_input(name,len(base),receiver_dir)
        x=np.clip((feature_matrix(base,physical)-mean)/scale,-6,6)
        bands={k:net.forward(x,base)[0] for k,net in models.items()}
        if any(v.shape != base.shape or not np.isfinite(v).all() for v in bands.values()):
            raise ValueError('invalid envelope prediction')
        output=model_dir/(name+'.npz')
        with output.open('xb') as stream:
            np.savez_compressed(stream,**bands)
        outputs[name]=dict(sha256=digest(output),frames=len(x),ridge_sha256=digest(ridge_dir/(name+'.npy')))
    result=dict(fold=fold,target=target,protocol_sha256=PROTOCOL_SHA,ridge_manifest_sha256=digest(work/'ridge/manifest.json'),
                external_cache_sha256=digest(external/'manifest.json'),donors=provenance,
                gradient_check=gradient_check(),training=trace,weights_sha256=digest(parameter_file),predictions=outputs)
    with (model_dir/f'fold-{fold}.json').open('x') as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--external',action='store_true')
    p.add_argument('--fold',type=int,choices=range(4))
    p.add_argument('--seoul-iq',type=Path,default=Path('work/dec02-spectrum/korean-word-wave'))
    a=p.parse_args()
    if a.external:
        prepare_external(a.work/'external')
    elif a.fold is not None:
        train_fold(a.work,a.fold,a.seoul_iq)
    else:
        p.error('choose --external or --fold')
