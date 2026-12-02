"""CPU inference of held-out bass amplitudes and residuals on contiguous native words."""
from pathlib import Path
from tempfile import TemporaryFile
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT / 'scripts'))
from kcbs_music_repeat_rate import design

RATE, HOP, BATCH = 32000, 640, 256
WINDOW = np.hanning(2560)
PAD = (len(WINDOW) - HOP)//2
BINS = np.arange(37)*RATE/len(WINDOW)
TAPER = np.clip(BINS/50, 0, 1)*np.clip((450-BINS)/125, 0, 1)


def load(path):
    with np.load(path, allow_pickle=False) as z:
        model = {k:z[k] for k in z}
    if model['roots'].shape!=(96,) or model['values'].shape[1]!=44:
        raise ValueError('Unexpected bass model')
    return model


def predict(words, model):
    """Take five native neighbours at each batch edge for the released feature extractor."""
    out = np.zeros((len(words),44))
    for start in range(0,len(words),BATCH):
        stop = min(start+BATCH,len(words))
        lo, hi = max(0,start-5), min(len(words),stop+5)
        x = design(words[lo:hi])[0][start-lo:stop-lo]
        dst = out[start:stop]
        for root in model['roots']:
            at = np.full(len(x),root,np.int32)
            left, right = model['left'],model['right']
            moving = np.flatnonzero(left[at]>=0)
            while len(moving):
                node = at[moving]
                take = x[moving,model['feature'][node]]<=model['threshold'][node]
                at[moving] = np.where(take,left[node],right[node])
                moving = moving[left[at[moving]]>=0]
            dst += model['values'][-1-left[at]]
    return out/len(model['roots'])*model['scale'] + model['mean']


def write_carrier(dst, frequency, targets):
    centers = 320 + HOP*np.arange(len(frequency))
    last = 0.
    for i in range(0,len(frequency),BATCH):
        j = min(i+BATCH,len(frequency))
        time = np.arange(i*HOP,j*HOP)
        near = slice(max(0,i-1),min(len(frequency),j+1))
        f = np.interp(time,centers[near],frequency[near])
        phase = np.cumsum(np.r_[last,2*np.pi*f/RATE])[1:]
        last = phase[-1]
        wave = np.zeros(len(time))
        for h in range(1,8):
            a = np.maximum(0.,64*np.expm1(targets[near,h-1]))
            wave += (h*f<450)*np.interp(time,centers[near],a)*np.cos(h*phase)
        dst[i*HOP:j*HOP] = wave


def windowed(values, start):
    """Zero extension of the first and last short-time windows."""
    a, b = max(start,0), min(start+len(WINDOW),len(values))
    out = np.zeros(len(WINDOW))
    out[a-start:b-start] = values[a:b]
    return out*WINDOW


def chunks(coarse, frequency, targets):
    """Normalize overlap-add in bounded blocks, resetting state at each caller-supplied run."""
    n = len(frequency)
    if not n or len(coarse)!=n*HOP or targets.shape!=(n,44):
        raise ValueError('Expected aligned 20 ms words')
    with TemporaryFile() as temp:
        carrier = np.memmap(temp,mode='w+',dtype='f8',shape=(n*HOP,))
        write_carrier(carrier,frequency,targets)
        for i in range(0,n,BATCH):
            j = min(i+BATCH,n)
            y = np.zeros((j-i)*HOP)
            norm = np.zeros_like(y)
            for row in range(max(i-2,0),min(n,j+2)):
                off = HOP*row-PAD
                lo,hi = max(i*HOP,off),min(j*HOP,off+len(WINDOW))
                if lo>=hi:
                    continue
                base = np.fft.rfft(windowed(coarse,off))
                harmonic = np.fft.rfft(windowed(carrier,off))[:len(BINS)]
                spectrum = base[:len(BINS)]
                unit = np.divide(spectrum,abs(spectrum),out=np.ones_like(spectrum),where=abs(spectrum)>0)
                residual = np.maximum(0.,np.expm1(targets[row,7:]))
                base[:len(BINS)] = spectrum*(1-TAPER)+TAPER*(harmonic+residual*unit)
                owned = slice(lo-i*HOP, hi-i*HOP)
                chunk = slice(lo-off,hi-off)
                y[owned] += (np.fft.irfft(base)*WINDOW)[chunk]
                norm[owned] += (WINDOW**2)[chunk]
            signed = np.rint(y/norm)
            if not np.all(np.isfinite(signed)):
                raise ValueError('Nonfinite bass output')
            clipped = int(np.count_nonzero((signed<-32768)|(signed>32767)))
            yield i,np.clip(signed,-32768,32767).astype('<i2').reshape(-1,HOP),clipped
        del carrier
