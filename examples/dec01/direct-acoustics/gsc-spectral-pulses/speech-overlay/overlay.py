"""Signed partial GSC innovation overlay, on the existing delay-compensated sample clock."""
from hashlib import file_digest
from pathlib import Path
import json
import sys

import numpy as np
from scipy.fft import dct, idct
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
STUDIES = HERE.parent.parent
WORK = ROOT / 'work/dec02-spectrum/gsc-spectral-pulses/speech-overlay'
sys.path.insert(0, str(ROOT/'scripts'))
from evs_direct_gsc_envelope import gsc_envelope
from evs_gsc_spectral_innovation import gsc_spectral_innovation
from evs_gsc_codebooks import MEAN_CODEBOOK, MEAN_OFFSET
from project_evs_group import DIRECT_COLUMNS

PROTOCOL = '173375255283755acaeefaa5012e612c236cac2d95e26d086fc961fd4ea49d9e'
ARMS = ('matched', 'flipped', 'displaced')


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')


def entry(path, pin=None):
    return {'path':str(path.relative_to(ROOT)),'sha256':pin or digest(path)}


def verified(row):
    path = ROOT/row['path']
    if digest(path) != row['sha256']:
        raise ValueError(f'Wrong file hash {path}')
    return path


def spectrum(wave):
    if wave.ndim != 1 or len(wave)%640:
        raise ValueError('Incomplete mono 32 kHz word')
    core = resample_poly(wave.astype(float), 2, 5).reshape(-1, 256)
    return dct(core, type=4, norm='ortho', axis=1)


def features(words, baseline):
    n = len(words)
    mask = np.broadcast_to(DIRECT_COLUMNS,words.shape)
    if words.shape != (n,33) or np.any(words[:,~DIRECT_COLUMNS]) or len(baseline)!=640*n:
        raise ValueError('Expected native visible-word and PCM range')
    result = gsc_spectral_innovation(words, mask)
    rows = result['row']
    u = np.zeros((n,32))
    u[rows,:16] = result['band0_common_unit']
    mag = np.linalg.norm(result['band1_magnitudes'],axis=1,keepdims=True)
    u[rows,16:] = result['band1_signed_pulses']/np.maximum(mag,1.)
    if not np.any(u):
        return u, []
    relative,_ = gsc_envelope(words[rows],mask[rows])
    # The last two index bits are directly carried at the top of word octet 20.
    mean = float(MEAN_OFFSET[0]) + MEAN_CODEBOOK.reshape(-1,4).mean(axis=0)[words[rows,20]>>6]
    index = np.repeat([0,1,2],[8,8,16])
    physical = np.zeros_like(u)
    physical[rows] = 10.0**(relative[:,index] + mean[:,None])
    spec = spectrum(baseline)
    rms = np.sqrt(np.mean(spec**2, axis=1))
    parts = []
    for k in range(2):
        band = slice(k*16,(k+1)*16)
        keep = u[:,band].any(axis=1)
        p = u[keep,band]
        norm2 = np.sum(p**2,axis=1)
        old = spec[keep,band]
        amplitude = np.sqrt(np.sum((p*physical[keep,band])**2,axis=1)/norm2)
        design = np.column_stack([np.ones(len(p)),amplitude,np.linalg.norm(old,axis=1),4*rms[keep]])
        parts.append((keep,p,design,old))
    return u,parts


def predict(baseline, words, model, arms=ARMS):
    p,parts = features(words,baseline)
    outputs = {}
    active = p.any(axis=1)
    window = np.ones(640)
    window[:16] = np.sin(np.pi/2*(np.arange(16)+.5)/16)**2
    window[-16:] = window[:16][::-1]
    for arm in arms:
        out = baseline.copy()
        clipped=0
        if parts:
            corr = np.zeros((len(words),256))
            for b,(keep,v,x,old) in enumerate(parts):
                if not len(v):
                    continue
                mode=model['bands'][b]
                gain = np.clip(x@mode['weights'],0,mode['maximum'])
                if arm=='flipped':
                    v = -v
                elif arm=='displaced':
                    v = np.roll(v,len(v)//2,axis=0)
                elif arm!='matched':
                    raise ValueError(arm)
                estimate=np.sum(v*old,axis=1)/np.sum(v**2,axis=1)
                corr[keep,b*16:(b+1)*16] = 0.5*(gain-estimate)[:,None]*v
            add = resample_poly(idct(corr,type=4,norm='ortho',axis=1).ravel(),5,2).reshape(-1,640)
            frames = out.reshape(-1,640)
            fresh = np.rint(frames[active].astype(float)+add[active]*window)
            clipped=int(np.count_nonzero(abs(fresh)>32767))
            frames[active]=np.clip(fresh,-32767,32767).astype('<i2')
        outputs[arm]=(out,clipped)
    return p,outputs
