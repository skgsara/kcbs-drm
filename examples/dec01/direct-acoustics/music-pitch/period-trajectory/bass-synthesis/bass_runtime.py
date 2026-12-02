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


def _phase_span(first, last, frequency, prefix):
    """Reproduce the original ordered phase sum over a bounded sample interval."""
    block = first // (BATCH * HOP)
    origin = block * BATCH * HOP
    times = np.arange(origin, last)
    left = max(0, origin // HOP - 1)
    right = min(len(frequency), (last - 1) // HOP + 2)
    centers = HOP * np.arange(left, right) + HOP // 2
    hz = np.interp(times, centers, frequency[left:right])
    phase = np.cumsum(np.r_[prefix[block], (2 * np.pi / RATE) * hz])[1:]
    return hz[first - origin:], phase[first - origin:]


def write_stable_carrier(dst, coarse, frequency, targets):
    """Place the bass in quadrature with this IQ's local broadband harmonics.

    The phase prefix is one float per 256 words. Local Fourier measurements
    use a 120 ms Hann window and are interpolated on the native 20 ms grid.
    The oscillator origin cancels between demodulation and resynthesis.
    """
    words = len(frequency)
    length = words * HOP
    blocks = (words + BATCH - 1) // BATCH
    prefix = np.zeros(blocks)
    for block in range(1, blocks):
        first = (block - 1) * BATCH * HOP
        _, phase = _phase_span(first, block * BATCH * HOP, frequency, prefix)
        prefix[block] = phase[-1]

    half = 3 * HOP
    offsets = np.arange(-half, half + 1)
    hann = np.hanning(2 * half + 1)
    for first_word in range(0, words, BATCH):
        end_word = min(words, first_word + BATCH)
        first, last = first_word * HOP, end_word * HOP
        left, right = max(0, first_word - 1), min(words, end_word + 1)
        centers = HOP * np.arange(left, right) + HOP // 2
        start = min(first, max(0, centers[0] - half))
        end = max(last, min(length, centers[-1] + half + 1))
        hz, phase = _phase_span(start, end, frequency, prefix)
        directions = np.empty((len(centers), 7), complex)
        floor = np.empty(len(centers))
        for row in range(0, len(centers), 64):
            stop = min(len(centers), row + 64)
            ix = centers[row:stop, None] + offsets
            inside = (ix >= 0) & (ix < length)
            ix = np.clip(ix, 0, length - 1)
            window = hann * inside
            window /= window.sum(axis=1, keepdims=True)
            signal = coarse[ix].astype(float)
            floor[row:stop] = .05 * np.sqrt(np.sum(window * signal * signal, axis=1))
            weighted = window * signal
            fundamental = np.exp(-1j * phase[ix - start])
            factor = fundamental.copy()
            for harmonic in range(7):
                directions[row:stop, harmonic] = 2 * np.sum(weighted * factor, axis=1)
                factor *= fundamental

        times = np.arange(first, last)
        interval = slice(first - start, last - start)
        threshold = np.interp(times, centers, floor)
        wave = np.zeros(last - first)
        for harmonic in range(1, 8):
            direction = np.interp(times, centers, directions[:, harmonic - 1])
            norm = np.sqrt(abs(direction)**2 + threshold**2)
            unit = np.divide(direction, norm, out=np.zeros_like(direction), where=norm > 0)
            amplitude = np.maximum(0., 64 * np.expm1(targets[left:right, harmonic - 1]))
            gain = np.interp(times, centers, amplitude) * (harmonic * hz[interval] < 450)
            wave -= (gain * unit * np.exp(1j * harmonic * phase[interval])).imag
        dst[first:last] = wave


def windowed(values, start):
    """Zero extension of the first and last short-time windows."""
    a, b = max(start,0), min(start+len(WINDOW),len(values))
    out = np.zeros(len(WINDOW))
    out[a-start:b-start] = values[a:b]
    return out*WINDOW


def chunks(coarse, frequency, targets, *, stable_phase=False):
    """Normalize overlap-add in bounded blocks, resetting state at each caller-supplied run."""
    n = len(frequency)
    if not n or len(coarse)!=n*HOP or targets.shape!=(n,44):
        raise ValueError('Expected aligned 20 ms words')
    with TemporaryFile() as temp:
        carrier = np.memmap(temp,mode='w+',dtype='f8',shape=(n*HOP,))
        if stable_phase:
            write_stable_carrier(carrier, coarse, frequency, targets)
        else:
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
