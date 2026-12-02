"""Adjust the 5 ms amplitude envelopes of six acoustic bands in a calibrated IQ estimate."""
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal.windows import hann

ROOT = Path(__file__).resolve().parents[3].parent
sys.path.insert(0, str(ROOT/'scripts'))
from evs_direct_gain_bounds import joint_gain_bounds
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from receiver_acelp_layout import core_field_words
from project_evs_group import DIRECT_COLUMNS as DIRECT

RATE, STEP, SIZE, NFFT = 32000, 160, 640, 1024
PAD = (SIZE - STEP) // 2
WINDOW = hann(SIZE, sym=False)
FREQ = np.fft.rfftfreq(NFFT, 1/RATE)
EDGES = np.array([80.,300.,550.,900.,1500.,2500.,4000.])
CENTERS = np.sqrt(EDGES[:-1] * EDGES[1:])
MASK = np.column_stack([(FREQ >= lo) & (FREQ < hi) for lo,hi in zip(EDGES[:-1],EDGES[1:])])
AVERAGE = MASK / MASK.sum(axis=0)
KNOTS = np.r_[0., CENTERS, 4400.]
GAIN_BASIS = np.array([np.interp(FREQ, KNOTS, np.eye(8)[j], right=0.) for j in range(1,7)])
CHUNK = 256


def framed(pcm):
    if pcm.ndim != 1 or len(pcm)%640:
        raise ValueError('expected complete native 20 ms words')
    return np.lib.stride_tricks.sliding_window_view(np.pad(pcm.astype(float),PAD), SIZE)[::STEP]


def spectrum(pcm):
    frames = framed(pcm)
    result = np.empty((len(frames),6))
    for start in range(0,len(frames),CHUNK):
        ix = slice(start,start+CHUNK)
        power = abs(np.fft.rfft(frames[ix]*WINDOW,n=NFFT))**2
        result[ix] = .5 * np.log(np.maximum(power @ AVERAGE,1.))
    return result


def deviation(envelopes):
    return envelopes-uniform_filter1d(envelopes,size=21,axis=0,mode='nearest')


def acoustic_features(words, bands):
    if words.shape != (len(bands)//4,33) or words.dtype != np.uint8 or words[:,~DIRECT].any():
        raise ValueError('expected one complete 22-column direct projection per 20 ms')
    known = np.broadcast_to(DIRECT,words.shape)
    mode = words[:,0]
    flags = np.isin(mode & 0xfc,[0x50,0x58,0x98])
    gains = joint_gain_bounds(words,known)
    pulse,seen = partial_fixed_codebook_pulses(core_field_words(words,known),known)
    received = np.where(seen,pulse,0).astype(float)
    word_fields = np.stack([gains.visible_bits,np.nan_to_num(gains.pitch_mean),
                            np.nan_to_num(gains.correction_mean),seen.sum(-1),
                            (received**2).sum(-1),received.sum(-1)],axis=-1)
    steps = np.arange(len(bands))
    sf = np.tile(np.arange(4),len(words))
    mode_values = np.r_[0x50:0x54,0x58:0x5c,0x98:0x9c]
    rowfields = np.column_stack((mode[:,None]==mode_values,word_fields.reshape(len(words),-1)))
    x = np.column_stack((bands, deviation(bands), bands[np.maximum(0,steps-1)], bands[np.minimum(len(bands)-1,steps+1)],
                         np.repeat(rowfields,4,axis=0), np.eye(4)[sf],word_fields.reshape(-1,6)))
    return x, np.repeat(flags,4)


def render(pcm, gains):
    frames = framed(pcm)
    if gains.shape != (len(frames),6) or not np.isfinite(gains).all():
        raise ValueError('wrong subframe corrections')
    n = len(pcm)
    added = np.zeros(n+2*PAD)
    norm = np.zeros_like(added)
    for start in range(0,len(frames),CHUNK):
        ix = slice(start,min(len(frames),start+CHUNK))
        spec = np.fft.rfft(frames[ix]*WINDOW,n=NFFT)
        # Restore only the complex difference. A zero log gain is the exact identity.
        change = spec * np.expm1(gains[ix] @ GAIN_BASIS)
        delta = np.fft.irfft(change,n=NFFT)[:,:SIZE] * WINDOW
        for j,row in enumerate(delta,start):
            dest = slice(j*STEP,j*STEP+SIZE)
            added[dest] += row
            norm[dest] += WINDOW**2
    raw = pcm.astype(float)+added[PAD:PAD+n]/norm[PAD:PAD+n]
    rounded = np.rint(raw)
    return np.clip(rounded,-32767,32767).astype('<i2'),int(np.count_nonzero(abs(rounded)>32767))
