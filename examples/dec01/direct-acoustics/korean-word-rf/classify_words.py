"""Blindly classify fixed six-frame Seoul word trials from one EF0201 IQ recording."""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np

from lexical import ARMS, HERE, features, predict

sys.path.insert(0,str(HERE.parent/'partial-speech-rf'))
from render import read_test_projection


def classify(iq,model,out):
    out.mkdir(parents=True,exist_ok=False)
    native=out/'native'
    subprocess.run([sys.executable,'-B',HERE.parent/'vowel-rf/receive.py',iq,native],check=True)
    _,words=read_test_projection(native)
    if not len(words) or len(words)%60:
        raise ValueError('incomplete test groups')
    with np.load(model,allow_pickle=False) as z:
        weights={k:[z[f'{k}_{j}'] for j in range(4)] for k in ARMS}
    scores={k:[] for k in ARMS}
    for trial in words.reshape(-1,6,33):
        row=features(trial)
        for key in ARMS:
            scores[key].append(predict(weights[key],row[key]))
    with (out/'scores.npz').open('xb') as target:
        np.savez_compressed(target,**scores)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('model',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    classify(a.iq,a.model,a.output)
