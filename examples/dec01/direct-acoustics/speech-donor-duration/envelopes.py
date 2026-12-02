"""Describe the frozen duration experiment directly on held-out log-mel envelopes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'speech-bound-features'))
from labels import load_mel


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def score(work, output):
    files={}
    for fold in range(4):
        receipt=json.loads((work/'out'/f'fold-{fold}.json').read_bytes())
        if receipt['protocol_sha256']!=digest(HERE/'protocol.md') or receipt['fold']!=fold:
            raise ValueError('unexpected frozen fit')
        for name,pin in receipt['predictions'].items():
            path=work/'out'/(name+'.npz')
            if name in files or digest(path)!=pin['sha256']:
                raise ValueError('duplicate or changed test prediction')
            files[name]=(path,pin['frames'])
    if len(files)!=8:
        raise ValueError('expected eight separate sources')
    rows={}
    for name,(path,n) in files.items():
        y=load_mel(name,n,evaluation=True)
        raw,shape={},{}
        with np.load(path,allow_pickle=False) as z:
            for arm in ('prior','matched','candidate','shuffled'):
                e=z[arm].astype(np.float64)-y
                raw[arm]=float(np.mean(e**2))
                shape[arm]=float(np.var(e,axis=1).mean())
        rows[name]=dict(frames=n, log_mel_mse=raw, centered_shape_mse=shape,
                        target_sha256=sha256(np.ascontiguousarray(y).tobytes()).hexdigest(), predictions_sha256=digest(path))
    result=dict(scorer_sha256=digest(Path(__file__)), protocol_sha256=digest(HERE/'protocol.md'),
                status='Descriptive addition after the registered waveform decision; all predictions already frozen.',sources=rows)
    with output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    score(args.work,args.output)
