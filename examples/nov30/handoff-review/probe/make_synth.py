"""Synthetic EVS 13.2 kbps SWB streams with full ground truth (no sealed or downloaded data).

    python3 work/handoff-check/probe/make_synth.py

Generates four deterministic 32 kHz test signals (numpy, fixed seeds), encodes them with
the stock reference encoder work/evs_gcc_independent/EVS_cod (-q -max_band SWB 13200 32)
and stores synth/<name>.npz with frames (N, 33) uint8 and the G.192 SHA-256:
  tonal    sustained harmonic notes (40 partials up to 15 kHz, vibrato), note changes
  bright   notes plus steady/gliding high-band sinusoids 6-15 kHz and periodic clicks
  mixed    harmonic notes alternating with noise bursts and near-silence (core switching)
  hqspt    smoothed noise (slow AM) plus four gliding sinusoids at 7-13 kHz: many LR-MDCT
           HQ_NORMAL frames with spectral-peak band shortening (SPT), the history path
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
from evs_candidates import read_g192  # noqa: E402

EVS_COD = ROOT/'work/evs_gcc_independent/EVS_cod'
FS = 32000


def notes(rng, seconds, partials=40, fmax=15000.0, vib=0.004):
    n = int(seconds*FS)
    t = np.arange(n)/FS
    out = np.zeros(n)
    pos = 0
    while pos < n:
        dur = int(rng.uniform(0.4, 1.6)*FS)
        f0 = 110.0 * 2**(rng.integers(0, 36)/12)
        seg = np.arange(min(dur, n - pos))/FS
        phase_mod = vib*np.sin(2*np.pi*rng.uniform(4, 6)*seg)
        env = np.minimum(1, seg/0.02) * np.exp(-seg*rng.uniform(0.2, 1.5))
        x = np.zeros(len(seg))
        for k in range(1, partials + 1):
            fk = f0*k
            if fk >= fmax:
                break
            x += (1.0/k**rng.uniform(0.6, 1.2)) * np.sin(2*np.pi*fk*seg*(1 + phase_mod) + rng.uniform(0, 2*np.pi))
        out[pos:pos + len(seg)] += env*x
        pos += len(seg)
    return out, t


def level(x, rms_db=-20.0, peak_db=-1.0):
    x = x/np.sqrt(np.mean(x**2) + 1e-12) * 10**(rms_db/20)*32768
    peak = np.abs(x).max()
    lim = 10**(peak_db/20)*32767
    if peak > lim:
        x *= lim/peak
    return np.clip(np.round(x), -32768, 32767).astype('<i2')


def make(name, seconds=24.0):
    rng = np.random.default_rng({'tonal': 1, 'bright': 2, 'mixed': 3, 'hqspt': 4}[name])
    if name == 'hqspt':
        t = np.arange(int(seconds*FS))/FS
        k = np.exp(-np.arange(32)/11.0)
        x = np.convolve(rng.standard_normal(len(t)), k/k.sum(), 'same')*(0.5 + 0.5*np.sin(2*np.pi*0.3*t))
        for f0, glide in ((7100, 150), (9300, -250), (11100, 400), (12900, -100)):
            x += 0.25*np.sin(2*np.pi*(f0*t + 0.5*glide*t**2/seconds))
        return level(x)
    x, t = notes(rng, seconds)
    if name == 'bright':
        for f0, glide in ((6200, 0), (8800, 300), (11500, -200), (13900, 0)):
            x += 0.15*np.sin(2*np.pi*(f0*t + 0.5*glide*t**2/seconds))
        clicks = np.zeros_like(x)
        clicks[::int(0.37*FS)] = 6.0
        x += np.convolve(clicks, np.exp(-np.arange(64)/8.0)*rng.standard_normal(64), 'same')
    if name == 'mixed':
        gate = np.repeat(rng.integers(0, 3, int(seconds*4) + 1), FS//4)[:len(x)]
        noise = rng.standard_normal(len(x))*0.5
        x = np.where(gate == 0, x, np.where(gate == 1, noise, 0.003*noise))
    return level(x)


def main():
    out = HERE/'synth'
    out.mkdir(exist_ok=True)
    receipt = {}
    for name in ('tonal', 'bright', 'mixed', 'hqspt'):
        pcm = make(name)
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)/'in.32k'
            g192 = Path(tmp)/'out.192'
            pcm.tofile(raw)
            subprocess.run([str(EVS_COD), '-q', '-max_band', 'SWB', '13200', '32', str(raw), str(g192)],
                           check=True, capture_output=True)
            frames, good = read_g192(g192)
            sha = hashlib.sha256(g192.read_bytes()).hexdigest()
        np.savez_compressed(out/(name + '.npz'), frames=frames, good=good, pcm=pcm)
        receipt[name] = dict(frames=int(len(frames)), good=int(good.sum()), g192_sha256=sha,
                             pcm_sha256=hashlib.sha256(pcm.tobytes()).hexdigest(),
                             modes=dict(zip(*[a.tolist() for a in np.unique(frames[:, 0], return_counts=True)])))
        print(name, json.dumps(receipt[name]))
    (out/'receipt.json').write_text(json.dumps(receipt, indent=1))


if __name__ == '__main__':
    main()
