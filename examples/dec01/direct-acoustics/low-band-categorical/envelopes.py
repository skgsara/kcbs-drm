"""Evaluate frozen target spectra from the categorical residual study independently of fitting."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.append(str(HERE.parent/'speech-bound-features'))
from labels import load_mel

A1=('librivox-ko-hyun-01','librivox-en-spc160-duringmusic','librivox-en-spc160-withaflower','librivox-en-spc160-anticipation')
SEOUL=('s02','s11','s27','s36')
ARMS=('baseline','additive','joint','shuffle')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(work):
    frozen={}
    core=digest(HERE/'protocol.md')
    for i in range(4):
        path=work/'out'/f'fit-{i}.json'
        fit=json.loads(path.read_bytes())
        expected=(A1[i],)+(SEOUL if i==0 else ())
        if fit['protocol_sha256']!=core or fit['fold']!=i or tuple(fit['predictions'])!=expected:
            raise ValueError('incomplete preregistered assignment')
        for name in expected:
            file=work/'out'/(name+'.npz')
            rec=fit['predictions'][name]
            if rec['sha256']!=digest(file):
                raise ValueError('unfrozen prediction')
            frozen[name]=(file,rec,digest(path))
    return frozen


def score(work,output):
    data=verify(work)
    rows={}
    for name in A1+SEOUL:
        file,rec,fit_hash=data[name]
        with np.load(file,allow_pickle=False) as z:
            modes=z['modes']
            values={k:z[k] for k in ARMS}
        truth=load_mel(name,rec['frames'],evaluation=True)[:,:19].astype(np.float64)
        supported=np.isin(modes&0xfc,(0x50,0x58,0x98))
        if int(supported.sum())!=rec['eligible']:
            raise ValueError(f'{name}: different eligibility when scoring')
        result={}
        for group,mask in [('all',np.ones(len(modes),bool)),('supported',supported)]:
            mse={};shape={}
            for arm,val in values.items():
                delta=val[mask,:19].astype(np.float64)-truth[mask]
                mse[arm]=float(np.mean(delta**2));shape[arm]=float(np.var(delta,axis=1).mean())
            result[group]=dict(frames=int(mask.sum()),band_mse=mse,shape_mse=shape,
                  band_reduction_percent={arm:100*(1-mse['joint']/mse[arm]) for arm in ('baseline','additive','shuffle')},
                  shape_reduction_percent={arm:100*(1-shape['joint']/shape[arm]) for arm in ('baseline','additive','shuffle')})
        rows[name]=dict(groups=result,fit_receipt_sha256=fit_hash,predictions_sha256=rec['sha256'])
    med={name:{group:{metric:{arm:float(np.median([rows[n]['groups'][group][metric][arm] for n in names]))
                     for arm in ('baseline','additive','shuffle')} for metric in ('band_reduction_percent','shape_reduction_percent')}
              for group in ('all','supported')} for name,names in [('a1',A1),('seoul',SEOUL)]}
    result=dict(protocol_sha256=digest(HERE/'protocol.md'),scorer_sha256=digest(Path(__file__)),sources=rows,
                median_paired_percent_reduction=med)
    with output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')
    print(json.dumps(med),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args();score(args.work,args.output)
