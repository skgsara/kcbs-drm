"""Run the EF0201 receiver and apply a frozen acoustic classifier to fixed-duration trials."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from features import ARMS, HERE, direct_features, predict

sys.path.insert(0, str(HERE.parent / 'partial-speech-rf'))
from render import read_test_projection


def classify(native, model, output):
    _, words = read_test_projection(native)
    if words.shape != (19200,33):
        raise ValueError('expected 128 complete fixed-duration trials from this file-only control')
    with np.load(model, allow_pickle=False) as z:
        if json.loads(str(z['metadata']))['format'] != 'ravdess-sentence-ridge-v1':
            raise ValueError('unexpected donor model')
        weights = {arm:[z[arm+'_'+key] for key in ('mean','scale','coef','intercept')] for arm in ARMS}
    scores = {arm:[] for arm in ARMS}
    for trial in words.reshape(128,150,33):
        x = direct_features(trial)
        for arm in ARMS:
            scores[arm].append(float(predict(weights[arm], x[arm])))
    with output.open('x') as f:
        json.dump(scores,f,allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--iq', type=Path)
    group.add_argument('--received',type=Path, help='existing EF0201 receiver directory')
    p.add_argument('model',type=Path)
    p.add_argument('output',type=Path)
    a = p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    native = a.received
    if a.iq:
        native = a.output/'native'
        subprocess.run([sys.executable,'-B',HERE.parent/'vowel-rf/receive.py',a.iq,native],check=True)
    classify(native, a.model, a.output/'scores.json')
