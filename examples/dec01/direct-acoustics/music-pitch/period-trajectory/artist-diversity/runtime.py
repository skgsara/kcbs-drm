"""Bounded residual log-probability model for the physically supported repeat-rate tracker."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
PERIOD=HERE.parent
AC=PERIOD.parents[1]
ROOT=AC.parents[2]
BASE=ROOT/'work/dec02-spectrum'
WORK=BASE/'music-period-trajectory/artist-diversity'
ART=BASE/'music-artist-diversity'
PREV=AC/'music-donor-spectrum/artist-diversity'
sys.path.insert(0,str(ROOT/'scripts'))
import kcbs_music_repeat_rate as physical

PROTOCOL='297dee2fc8bba247acb285fa8b0b5cfa88a80e28ff096402f75b15c3c66308da'
MODEL='92ba15322c829cf83c17e739e40ea54016f1511789bd394cf907eead215f3053'
FIRST='0b60dc60009197e9dd9d34fda6c8e3250a5abdc310ac387b0725f3abcb4896e2'
FMA='ff63c838bfc2940f324f1173d30d18ff3d6a94ae422fa49d2d370925dcbbe9c8'
NEW='ec794ddf02e0abbfff78cc089fcdfa56be1e4a79613dca15df3c7a221018ed5a'

def digest(path):
    with path.open('rb') as fd:
        return file_digest(fd,'sha256').hexdigest()

def checked(path, pin):
    if digest(path)!=pin:
        raise ValueError(f'Unexpected asset: {path}')
    return path

def read(path, pin):
    return json.loads(checked(path,pin).read_bytes())

def write(path, data):
    with path.open('x') as out:
        json.dump(data,out,indent=2,allow_nan=False)
        out.write('\n')

def prior():
    return physical.load_model(checked(ROOT/'models/kcbs-music-repeat-rate-v1.npz',MODEL))

def prediction(x, prior_log, model):
    z=np.clip((x-model['mean'])/model['scale'],-6,6)
    h=np.tanh(z@model['hidden']+model['hidden_bias'])
    delta=np.tanh((h@model['out']+model['out_bias'])/2.5)
    return prior_log+2.5*delta

def viterbi(log_probabilities):
    last=log_probabilities[0].astype(float)
    back=np.empty(log_probabilities.shape,'u1')
    states=np.arange(len(last))
    for i,current in enumerate(log_probabilities[1:],1):
        table=last[:,None]-physical.PENALTY
        take=np.argmax(table,axis=0)
        last=current+table[take,states]
        back[i]=take
    out=np.empty(len(log_probabilities),'u1')
    out[-1]=np.argmax(last)
    for t in range(len(out)-1,0,-1):
        out[t-1]=back[t,out[t]]
    return out
