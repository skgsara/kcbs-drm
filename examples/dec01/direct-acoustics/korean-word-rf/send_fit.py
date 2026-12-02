"""Fit on separate Seoul speakers and create independently permuted test IQs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from prepare_words import FOLDS, HERE, PROTOCOL_HASH, digest
from lexical import DIRECT, learned

sys.path.insert(0,str(HERE.parent/'partial-speech-rf'))
from transmit import MODULATOR, pack


def train(tokens,fold,out):
    donors=[]
    subjects=FOLDS[1-fold]
    for person in subjects:
        with np.load(tokens/(person+'.npz'),allow_pickle=False) as z:
            donors.append({k:z[k] for k in ('words','y')})
    model=learned(donors)
    metadata=dict(protocol_sha256=PROTOCOL_HASH,donors={p:digest(tokens/(p+'.npz')) for p in subjects})
    fields={f'{arm}_{i}':value for arm,weights in model.items() for i,value in enumerate(weights)}
    with out.open('xb') as target:
        np.savez_compressed(target,metadata=json.dumps(metadata),**fields)


def transmit(tokens,fold,variant,out):
    out.mkdir(parents=True,exist_ok=False)
    words=[]
    ids=[]
    for person in FOLDS[fold]:
        with np.load(tokens/(person+'.npz'),allow_pickle=False) as z:
            local=z['words']
        words.extend(local)
        ids.extend(f'{person}-{i}' for i in range(len(local)))
    # Ten six-word slots fit each 60-word transport group.
    while len(words)%10:
        words.append(np.zeros((6,33),np.uint8))
        ids.append('padding')
    order=np.random.default_rng([8192,variant,fold]).permutation(len(words))
    direct=np.stack(words)[order].reshape(-1,33)[:,DIRECT]
    emitted,_=pack(direct,np.random.SeedSequence([21893,variant,fold]))
    packets=out/'rows.bin'
    packets.write_bytes(emitted)
    iq=out/'challenge.wav'
    with (out/'modulate.log').open('w') as log:
        subprocess.run([MODULATOR,packets,iq],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    out.joinpath('sender.json').write_text(json.dumps(dict(ids=[ids[i] for i in order],iq_sha256=digest(iq),
            packets_sha256=digest(packets),modulator_sha256=digest(MODULATOR)),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tokens',type=Path)
    p.add_argument('fold',type=int,choices=range(2))
    p.add_argument('output',type=Path)
    p.add_argument('--transmit',type=int,choices=range(2))
    a=p.parse_args()
    if a.transmit is None:
        train(a.tokens,a.fold,a.output)
    else:
        transmit(a.tokens,a.fold,a.transmit,a.output.resolve())
