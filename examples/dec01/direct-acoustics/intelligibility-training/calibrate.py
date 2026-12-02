"""Fit one waveform amplitude scalar on equal-duration training donors per outer fold."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from inputs import A1, A1_PINS, HERE, ROOT, SEOUL, SEOUL_DONORS, SEOUL_PINS, digest, direct_input, feature_matrix, prior
from model import Corrector

PROTOCOL_SHA = 'b590b19aef7f0e82861f942affc5dd9d1c19704428e0a9312e3123a17c8425a7'
N=2000


def rms(a):
    return float(np.sqrt(np.mean(np.square(a,dtype=np.float64))))


@lru_cache(maxsize=16)
def stock_rms(name):
    if name in A1_PINS:
        path=A1/name/'clean.pcm'
        h=digest(path)
        if h!=A1_PINS[name]['normal_sha256']:
            raise ValueError('changed A1 calibration recording')
        samples=np.fromfile(path,'<i2',count=N*640)
    elif name in SEOUL_DONORS:
        stream=SEOUL/name/'speech.192'
        if digest(stream)!=SEOUL_PINS[name]['stream_sha256']:
            raise ValueError('changed Seoul donor stream')
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'stock.pcm'
            subprocess.run([ROOT/'work/evs_gcc_independent/EVS_dec','-q','32',stream,path],
                           check=True,capture_output=True)
            h=digest(path)
            if h!=SEOUL_PINS[name]['stock_pcm_sha256']:
                raise ValueError('changed Seoul donor stock recording')
            samples=np.fromfile(path,'<i2',count=N*640)
    else:
        raise ValueError('unknown calibration donor')
    if samples.shape!=(N*640,):
        raise ValueError('short calibration donor')
    return rms(samples),h


def calibrate(work):
    if digest(HERE/'level-protocol.md')!=PROTOCOL_SHA:
        raise ValueError('unexpected calibration protocol')
    reports=[]
    for f,target in enumerate(A1_PINS):
        train=json.loads((work/'models'/f'fold-{f}.json').read_bytes())
        weights=work/'models'/f'fold-{f}-weights.npz'
        if digest(weights)!=train['weights_sha256'] or train['target']!=target:
            raise ValueError('mismatched correction fit')
        with np.load(weights,allow_pickle=False) as z:
            mean,sd=z['mean'],z['scale']
            model=Corrector(len(mean),0)
            model.weights=[z[f'intelligibility_{i}'] for i in range(4)]
        donors=[]
        for name in [s for s in A1_PINS if s!=target]+list(SEOUL_DONORS):
            base_path=work/'ridge'/f'fold-{f}'/(name+'.npy')
            if name not in train['donors'] or digest(base_path)!=train['donors'][name]['ridge_sha256']:
                raise ValueError('unverified calibration initial spectrum')
            base=np.load(base_path,allow_pickle=False)
            if name in A1_PINS:
                x=direct_input(name)
            else:
                with np.load(work/'external'/(name+'.npz'),allow_pickle=False) as z:
                    x=z['physical']
            x=np.clip((feature_matrix(base,x)-mean)/sd,-6,6)[:N]
            estimate=model.forward(x,base[:N])[0]
            wave=prior.synthesize(estimate,0)
            target_rms,stock_sha=stock_rms(name)
            value=rms(wave)
            if value<=0 or not np.isfinite(value) or len(wave)!=N*640:
                raise ValueError('invalid donor reconstruction')
            donors.append(dict(name=name,samples=len(wave),initial_ridge_sha256=digest(base_path),
                              stock_pcm_sha256=stock_sha,stock_rms=target_rms,rendered_rms=value,ratio=target_rms/value))
        gain=float(np.exp(np.median(np.log([r['ratio'] for r in donors]))))
        if len(donors)!=15 or not np.isfinite(gain):
            raise ValueError('incomplete calibration cohort')
        reports.append(dict(fold=f,target=target,weights_sha256=digest(weights),gain=gain,
                            gain_db=float(20*np.log10(gain)),donors=donors))
    return dict(protocol_sha256=PROTOCOL_SHA,script_sha256=digest(Path(__file__)),folds=reports)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    results=calibrate(a.work)
    with a.output.open('x') as out:
        json.dump(results,out,indent=2,allow_nan=False)
        out.write('\n')
