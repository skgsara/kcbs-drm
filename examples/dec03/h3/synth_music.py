"""Synthetic music-like test signal (no recordings), numpy only: 480 s, 32 kHz mono int16 raw.

Verbatim copy of docs/consult/hq-music-trace/synth_music.py at commit a7dbee1 (the HQ music consult
memo's trace signal), kept here so the H3 plumbing tests are reproducible from this directory.
Usage: python synth_music.py OUT.raw"""
import sys
import numpy as np
FS = 32000
def note(f, dur, rng, kind):
    t = np.arange(int(dur*FS))/FS
    if kind == 'organ':
        x = sum(a*np.sin(2*np.pi*f*h*t + rng.uniform(0, 6.28)) for h, a in ((1, 1), (2, .5), (3, .35), (4, .2), (6, .1), (8, .05)) if f*h < 15000)
        env = np.minimum(1, t/0.02)*np.minimum(1, (dur-t)/0.05)
    elif kind == 'pluck':
        x = sum((1/h)*np.exp(-t*(2+0.8*h))*np.sin(2*np.pi*f*h*(1+0.0003*h*h)*t) for h in range(1, 20) if f*h < 15000)
        env = np.minimum(1, t/0.003)
    elif kind == 'brass':
        vib = 1 + 0.004*np.sin(2*np.pi*5.5*t)
        ph = 2*np.pi*f*np.cumsum(vib)/FS
        x = sum((1/h**0.8)*np.sin(h*ph) for h in range(1, 25) if f*h < 15000)
        env = np.minimum(1, t/0.06)*np.minimum(1, (dur-t)/0.08)
    else:  # fm bell
        x = np.sin(2*np.pi*f*t + 3*np.exp(-3*t)*np.sin(2*np.pi*f*2.76*t))
        env = np.exp(-2.5*t)*np.minimum(1, t/0.002)
    return x*env
def drums(n, bpm, rng):
    y = np.zeros(n); beat = int(FS*60/bpm/2)
    for k in range(0, n-beat, beat):
        i = k//beat
        if i % 4 == 0:
            t = np.arange(int(0.15*FS))/FS
            y[k:k+len(t)] += 1.5*np.sin(2*np.pi*(50+80*np.exp(-30*t))*t)*np.exp(-18*t)
        if i % 4 == 2:
            m = int(0.12*FS); y[k:k+m] += 0.8*rng.standard_normal(m)*np.exp(-np.arange(m)/FS*30)
        m = int(0.03*FS); h = rng.standard_normal(m)*np.exp(-np.arange(m)/FS*120)
        y[k:k+m] += 0.3*np.diff(h, prepend=0)
    return y
def piece(seed, dur, kinds, with_drums):
    rng = np.random.default_rng(seed); n = int(dur*FS); y = np.zeros(n + FS*3)
    bpm = rng.integers(70, 150); beat = 60/bpm
    scale = np.array([0, 2, 4, 5, 7, 9, 11]); root = rng.integers(40, 52)
    t = 0.0
    while t < dur:
        deg = rng.integers(0, 7)
        chord = [root + scale[(deg+d) % 7] + 12*((deg+d)//7) for d in (0, 2, 4)]
        L = beat*rng.choice([1, 2, 4])
        for kind in kinds:
            if kind in ('organ', 'brass'):
                for p in chord:
                    x = note(440*2**((p+12-69)/12), L, rng, kind); k = int(t*FS); y[k:k+len(x)] += 0.25*x
            else:
                tt = t
                while tt < t+L:
                    p = rng.choice(chord) + 12*rng.integers(1, 3); d = beat*rng.choice([0.25, 0.5, 1])
                    x = note(440*2**((p-69)/12), max(d, 0.4), rng, kind); k = int(tt*FS); y[k:k+len(x)] += 0.3*x
                    tt += d
        t += L
    y = y[:n]
    if with_drums:
        y += 0.5*drums(n, bpm, rng)
    y += 0.003*rng.standard_normal(n)
    return y/np.max(np.abs(y))*0.5
def main():
    out = sys.argv[1]
    cfg = [(1, ['organ'], False), (2, ['organ', 'pluck'], False), (3, ['brass', 'pluck'], True), (4, ['bell', 'organ'], False),
           (5, ['pluck'], True), (6, ['brass'], False), (7, ['organ', 'bell', 'pluck'], True), (8, ['brass', 'organ'], True),
           (9, ['pluck', 'bell'], False), (10, ['organ', 'brass', 'pluck'], False), (11, ['bell'], True), (12, ['brass', 'pluck', 'bell'], True)]
    y = np.concatenate([piece(1000+s, 40.0, k, d) for s, k, d in cfg])
    (y*32767).astype('<i2').tofile(out)
    print(len(y)/FS, 's')
main()
