"""Create correction features from received octets and separate donor targets."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from objective import third_octaves
from correction_features import feature_matrix

HERE = Path(__file__).resolve().parent
ACOUSTICS = HERE.parent
ROOT = ACOUSTICS.parents[2]
sys.path.insert(0, str(ACOUSTICS/'speech-generalization'))
from physical_features import DIRECT, physical_features
from prepare_korean import direct_words, prior

A1 = ROOT/'work/dec01-iq/issue4-acelp/run1'
SEOUL = ROOT/'work/dec01-iq/seoul-speech/prepared'
SEOUL_CACHE = ROOT/'work/dec01-iq/seoul-temporal/features'
PROTOCOL_SHA = 'e03b783e0d3456c7b96bd860ff0bd2827bd93096b1afb1fcbc393f86ab696490'
WITHHELD = ('s02','s11','s27','s36')
A1_PINS = {r['source']:r['stock'] for r in json.loads((ACOUSTICS/'speech-alignment/receipt.json').read_bytes())['folds']}
SEOUL_PINS = {r['speaker']:r for r in json.loads((ACOUSTICS/'seoul-temporal/receipt.json').read_bytes())['training_sources']}
SEOUL_DONORS = tuple(s for s in SEOUL_PINS if s not in WITHHELD)


def digest(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def direct_input(name, length=None, receiver_root=None):
    if name in A1_PINS:
        stream=A1/name/'speech.192'
        if digest(stream) != A1_PINS[name]['encoded_sha256']:
            raise ValueError('unexpected A1 direct word source')
        words=direct_words(stream)
    elif name in WITHHELD:
        projection=receiver_root/name/'rx/native/direct-slots.npz'
        with np.load(projection,allow_pickle=False) as z:
            t=z['ticks']
            use=~np.isin((t//3)>>16,[0x0f80,0x0f81])
            if (not z['packet_ok'][use].all() or np.any(np.diff(t[use])!=1)
                    or not np.array_equal(z['direct_octet_mask'][use],np.broadcast_to(DIRECT,(600,20,33)))):
                raise ValueError('incomplete independent Seoul test reception')
            words=np.where(DIRECT,z['direct_octets'][use],np.uint8(0)).reshape(-1,33)
    else:
        path=SEOUL_CACHE/(name+'.npz')
        if digest(path)!=SEOUL_PINS[name]['sha256']:
            raise ValueError('unexpected Seoul donor feature cache')
        with np.load(path,allow_pickle=False) as z:
            return z['continuous'][:length]
    words=words[:length]
    return physical_features(words,np.broadcast_to(DIRECT,words.shape))


def donor_targets(name, length):
    if name in WITHHELD:
        raise ValueError('withheld Seoul voice requested as a training label')
    if name in A1_PINS:
        clean=A1/name/'clean.pcm'
        if digest(clean) != A1_PINS[name]['normal_sha256']:
            raise ValueError('A1 donor PCM differs from its pinned source')
        pcm=np.fromfile(clean,'<i2')
    else:
        row=SEOUL_PINS[name]
        stream=SEOUL/name/'speech.192'
        if digest(stream)!=row['stream_sha256']:
            raise ValueError('unexpected donor stream')
        with TemporaryDirectory() as tmp:
            output=Path(tmp)/'stock.pcm'
            subprocess.run([ROOT/'work/evs_gcc_independent/EVS_dec','-q','32',stream,output],
                           capture_output=True,check=True)
            if digest(output)!=row['stock_pcm_sha256']:
                raise ValueError('Seoul donor PCM differs from stock hash')
            # One more frame supplies the full final centered FFT window.
            pcm=np.fromfile(output,'<i2',count=640*(length+1))
    return prior.spectral_labels(pcm)[:length], third_octaves(pcm)[:length]
