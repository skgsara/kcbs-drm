"""Shared helpers for the reference-assisted labelling tools (development)."""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
from keyed_listen import load_transport, keyed_timeline, words, is_acelp  # noqa: E402,F401
from group_key_audit import KEYED  # noqa: E402,F401

C_REF, T_REF = 44000000, 1795934381.232


def load_keyed(kd):
    kd = Path(kd)
    rep = json.loads((kd/'report.json').read_text())
    counters, du, present = load_transport(rep['transport'] if Path(rep['transport']).exists() else kd/'rx/transport')
    with np.load(kd/'keys.npz') as z:
        ks, acc = z['ks'].copy(), z['accepted'].copy()
    first = int(counters[0])
    assert first == rep['first_counter']
    return dict(counters=counters, du=du, present=present, ks=ks, accepted=acc, first=first,
                t0=T_REF + (first - C_REF)*1.2)


class Lags:
    """Piecewise-constant lag L(t) = PDT - DRM time from align.py windows (r >= rmin)."""
    def __init__(self, align_json, rmin=0.6):
        a = json.loads(Path(align_json).read_text())
        self.t0 = a['t0_drm']
        w = [x for x in a['windows'] if x['r'] >= rmin]
        self.s0 = np.array([x['slot0'] for x in w])
        self.L = np.array([x['L'] for x in w])
        self.r = np.array([x['r'] for x in w])
        self.win = 480

    def at(self, slot, tol=0.003):
        """L for a timeline slot, or nan: the best-r window covering it, if every covering
        window agrees within tol seconds."""
        cov = (self.s0 <= slot) & (slot < self.s0 + self.win)
        if not cov.any():
            return np.nan
        Ls = self.L[cov]
        if Ls.max() - Ls.min() > tol:
            return np.nan
        return float(Ls[np.argmax(self.r[cov])])


class RefTrack:
    def __init__(self, path):
        z = np.load(path)
        self.off = z['off']
        self.t0 = float(z['t0_ref'])
        self.rate = int(z['rate'])
        self.lsf, self.pitch, self.voicing, self.ener = z['lsf'], z['pitch'], z['voicing'], z['ener']
        self.step = int(self.off[1] - self.off[0])

    def index(self, q):
        """Offset row and frame for a frame starting at REF sample q (nearest 1 ms grid), or None."""
        rel = q - self.off[0]
        o = int(round(rel / self.step)) % len(self.off)
        n = int(round((rel - o*self.step) / 640))
        if n < 0 or n >= self.lsf.shape[1]:
            return None
        return o, n

    def get(self, q, key='lsf'):
        ix = self.index(q)
        return None if ix is None else getattr(self, key)[ix[0], ix[1]]


def safe_sweep(frames, good, sweep_frames):
    """lsf_sweep.sweep, returning empty results when no frame reaches lsf_dec (the hook then
    never opens its output file)."""
    from lsf_sweep import sweep
    if not any(good[s] and is_acelp(frames[s, 0]) for s in range(len(frames))):
        return {}, {}
    try:
        return sweep(frames, good, sweep_frames)
    except FileNotFoundError:
        return {}, {}
