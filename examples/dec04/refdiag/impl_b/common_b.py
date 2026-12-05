#!/usr/bin/env python3
"""Shared code for implementation B of the reference-check diagnosis (descriptive, development data only).

Everything here is written independently of score_capture.log_envelope:
  - F1: linear-phase FIR band-pass 300-3400 Hz (firwin, 20 ms long, applied centred), RMS over
    non-overlapping 10 ms frames starting at sample 0, 20*log10, floored 70 dB below the file's 99.5th
    percentile frame RMS. Frame rate 100 Hz.
  - F2: a coarser spectral-envelope feature. Hann-windowed 100 ms STFT frames at a 50 ms hop, frame k
    centred on sample (k + 0.5) * hop (same frame-centre convention as F1), power summed in four bands
    (300-800, 800-1500, 1500-2500, 2500-3400 Hz), 10*log10 per band, floored 70 dB below each band's
    99.5th percentile. Frame rate 20 Hz. Window correlation = cosine of the per-band mean-removed
    4 x N matrices (one normalised dot product over all bands).
Time axis: station (receiver) time. An AM file's sample 0 is at the first timestamped packet of its
receipt minus that packet's sample offset / 48000 (the same quantity as score_capture.station_t0, read
from the receipt's first_timestamp_sample_and_unix_ns rather than the timing CSV). A keyed WAV's sample 0
is at the counter clock T_REF + (first_counter - C_REF) * 1.2 s (constants copied from
amend2/counter_centre.py). Session-1 AM files (whose receipts are not on the allowed list) are placed by
their filename stamp (whole seconds), which is only used for the repeat search and nulls.
Lag convention throughout: lag L (s) = station time of the matching AM frame minus station time of the
keyed (or JL1EDU) frame. L = 0 is the wall-clock expectation; the registered shift is D = centre + L.
"""
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
from scipy import fft as sfft
from scipy.signal import firwin, oaconvolve

ROOT = Path(__file__).resolve().parents[4]
CAP = ROOT/'work/cap-dec03'
OUT = ROOT/'work/refdiag/b'
CACHE = OUT/'cache'

C_REF = 44_000_000
T_REF = 1795934381.232
GROUP_S = 1.2
WIN_GROUPS = 16
EDGE_GROUPS = 25

R1, R2 = 100, 20          # frame rates of F1 and F2
BANDS2 = [(300, 800), (800, 1500), (1500, 2500), (2500, 3400)]
FLOOR_DB = 70.0
MIN_VAR = 0.01            # dB^2 per frame (summed over bands): minimum variance of a correlated segment

AM_DIRS = {
    ('s1', 'J'): ROOT/'work/amend2-dryrun-s1e',
    ('s2', 'J'): CAP/'eval-s2', ('s2', 'E'): CAP/'eval-s2-edo',
    ('s3', 'J'): CAP/'eval-s3', ('s3', 'E'): CAP/'eval-s3-edo',
    ('s4', 'J'): CAP/'eval-s4', ('s4', 'E'): CAP/'eval-s4-edo',
}
KEYED = {
    'K1_s2_J_220232Z': dict(session='s2', rx='J', dir=CAP/'eval-s2/keyed-20261203T220232Z'),
    'K2_s2_E_220040Z': dict(session='s2', rx='E', dir=CAP/'eval-s2-edo/keyed-20261203T220040Z'),
    'K3_s2_E_222046Z': dict(session='s2', rx='E', dir=CAP/'eval-s2-edo/keyed-20261203T222046Z',
                            evaldir=CAP/'eval-s2-edo'),
    'K4_s4_J_102501Z': dict(session='s4', rx='J', dir=CAP/'eval-s4/keyed-20261204T102501Z', evaldir=CAP/'eval-s4'),
    'K5_s4_E_102501Z': dict(session='s4', rx='E', dir=CAP/'eval-s4-edo/keyed-20261204T102501Z',
                            evaldir=CAP/'eval-s4-edo'),
}


# ---------------------------------------------------------------- file tables

def stamp_time(stamp):
    return datetime.strptime(stamp, '%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc).timestamp()


def am_files(session, rx):
    """List of dicts for every am-<stamp>.wav of a (session, receiver), in time order."""
    rows = []
    for js in sorted(AM_DIRS[(session, rx)].glob('am-*.json')):
        stamp = js.stem[3:]
        meta = json.loads(js.read_text())
        wav = js.with_suffix('.wav')
        row = dict(session=session, rx=rx, stamp=stamp, wav=str(wav.relative_to(ROOT)), seconds=meta['seconds'],
                   kcbs_line_hz=meta.get('kcbs_line_hz'),
                   kcbs_min_block_over_median_db=meta.get('kcbs_min_block_over_median_db'),
                   kcbs_min_block_re_other_db=meta.get('kcbs_min_block_re_other_db'),
                   blocks=meta.get('blocks', []))
        if session == 's1':
            row['t0'] = stamp_time(stamp)
            row['t0_source'] = 'filename stamp (s)'
        else:
            receipt = json.loads((ROOT/(meta['source'] + '.json')).read_text())
            smp, ns = receipt['first_timestamp_sample_and_unix_ns']
            row['t0'] = ns/1e9 - smp/48000
            row['t0_source'] = 'receipt first timestamp'
            row['started_utc'] = receipt['started_utc']
            row['sample_seconds'] = receipt['sample_seconds']
        rows.append(row)
    return rows


def keyed_info(name):
    k = KEYED[name]
    rep = json.loads((k['dir']/'report.json').read_text())
    n = int(round(rep['timeline_seconds']/GROUP_S))
    info = dict(name=name, session=k['session'], rx=k['rx'], dir=str(k['dir'].relative_to(ROOT)),
                first_counter=rep['first_counter'], timeline_groups=n, timeline_seconds=rep['timeline_seconds'],
                t0=T_REF + (rep['first_counter'] - C_REF)*GROUP_S, report=rep)
    nt = k['dir']/'rx'/'native-text.json'
    if nt.exists():
        pres = np.zeros(n, bool)
        for run in json.loads(nt.read_text())['native_runs']:
            a, b = run['first_counter'] - rep['first_counter'], run['last_counter'] - rep['first_counter']
            pres[max(a, 0):max(min(b + 1, n), 0)] = True
        info['presence'] = pres
        info['presence_source'] = 'rx/native-text.json native_runs'
    if 'evaldir' in k:
        info['selection'] = json.loads((k['evaldir']/'selection.json').read_text())
        info['ref_check'] = json.loads((k['evaldir']/'ref_check.json').read_text())
        info['centre'] = float((k['evaldir']/'centre.txt').read_text())
    return info


def keyed_windows(info):
    """16-group windows tiled from relative group 25 in steps of 16, ending >= 25 groups before the end
    (the passage rule's tiling). Returns list of dicts with start_s, end_s, g0."""
    n = info['timeline_groups']
    return [dict(g0=g0, start_s=round(g0*GROUP_S, 1), end_s=round((g0 + WIN_GROUPS)*GROUP_S, 1))
            for g0 in range(EDGE_GROUPS, n - EDGE_GROUPS - WIN_GROUPS + 1, WIN_GROUPS)]


# ---------------------------------------------------------------- features

def read_audio(path):
    import soundfile as sf
    x, rate = sf.read(str(path), dtype='float64')
    if x.ndim > 1:
        x = x[:, 0]
    return x, rate


def f1_envelope(x, rate):
    taps = firwin(int(0.02*rate) | 1, [300, 3400], pass_zero=False, fs=rate)
    y = oaconvolve(x, taps, mode='same')
    hop = rate//R1
    n = len(y)//hop
    rms = np.sqrt(np.mean(y[:n*hop].reshape(n, hop)**2, axis=1))
    ref = np.percentile(rms, 99.5) if n else 1.0
    return 20*np.log10(np.maximum(rms, max(ref, 1e-12)*10**(-FLOOR_DB/20)))


def f2_envelope(x, rate):
    hop = rate//R2
    frame = 2*hop
    n = len(x)//hop
    xp = np.concatenate([np.zeros(hop//2), x, np.zeros(2*hop)])
    win = np.hanning(frame)
    freqs = np.fft.rfftfreq(frame, 1/rate)
    out = np.empty((len(BANDS2), n))
    step = 20000
    sel = [(freqs >= lo) & (freqs < hi) for lo, hi in BANDS2]
    for s in range(0, n, step):
        idx = np.arange(s, min(n, s + step))
        fr = np.lib.stride_tricks.sliding_window_view(xp, frame)[idx*hop]
        p = np.abs(np.fft.rfft(fr*win, axis=1))**2
        for b, m in enumerate(sel):
            out[b, idx] = p[:, m].sum(axis=1)
    for b in range(len(BANDS2)):
        ref = np.percentile(out[b], 99.5) if n else 1.0
        out[b] = 10*np.log10(np.maximum(out[b], max(ref, 1e-20)*10**(-FLOOR_DB/10)))
    return out


def cached_features(path):
    """F1 (1 x N1) and F2 (4 x N2) for a WAV, cached under work/refdiag/b/cache."""
    path = Path(path)
    key = str(path.relative_to(ROOT)).replace('/', '__') + '.npz'
    c = CACHE/key
    if c.exists():
        z = np.load(c)
        return z['f1'][None, :], z['f2']
    x, rate = read_audio(path)
    f1, f2 = f1_envelope(x, rate), f2_envelope(x, rate)
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez(c, f1=f1.astype(np.float32), f2=f2.astype(np.float32), rate=rate, samples=len(x))
    return f1[None, :].astype(np.float32), f2.astype(np.float32)


# ---------------------------------------------------------------- grids

class Grid:
    """Feature array on a station-time grid: frame p is at station time T0 + p / rate. a: B x L, v: L."""

    def __init__(self, T0, length, rate, bands):
        self.T0, self.rate = T0, rate
        self.a = np.zeros((bands, length))
        self.v = np.zeros(length, bool)
        self.pieces = []

    def place(self, feat, t0, label):
        p0 = int(round((t0 - self.T0)*self.rate))
        n = feat.shape[1]
        lo, hi = max(p0, 0), min(p0 + n, self.a.shape[1])
        if hi > lo:
            self.a[:, lo:hi] = feat[:, lo - p0:hi - p0]
            self.v[lo:hi] = True
        self.pieces.append(dict(label=label, p0=p0, n=n, t0=t0))
        return p0

    def pos(self, t):
        return (t - self.T0)*self.rate

    def time(self, p):
        return self.T0 + p/self.rate

    def reversed(self):
        g = Grid(self.T0, self.a.shape[1], self.rate, self.a.shape[0])
        g.a, g.v = self.a[:, ::-1].copy(), self.v[::-1].copy()
        g.pieces = [dict(label='reversed')]
        return g


def session_span(session):
    rows = [r for rx in 'JE' if (session, rx) in AM_DIRS for r in am_files(session, rx)]
    t0 = min(r['t0'] for r in rows)
    t1 = max(r['t0'] + r['seconds'] for r in rows)
    return np.floor(t0) - 120.0, np.ceil(t1) + 120.0


def am_grid(session, rx, feature):
    T0, T1 = session_span(session)
    rate = R1 if feature == 'F1' else R2
    rows = am_files(session, rx)
    bands = 1 if feature == 'F1' else len(BANDS2)
    g = Grid(T0, int((T1 - T0)*rate), rate, bands)
    for r in rows:
        f1, f2 = cached_features(ROOT/r['wav'])
        g.place(f1 if feature == 'F1' else f2, r['t0'], r['stamp'])
    return g, rows


def keyed_feature(name, feature):
    info = keyed_info(name)
    f1, f2 = cached_features(ROOT/info['dir']/'keyed.wav')
    return info, (f1 if feature == 'F1' else f2)


# ---------------------------------------------------------------- normalised correlation engine

class Prepared:
    """FFT and running sums of a grid, for normalised cross-correlation of short windows against it."""

    def __init__(self, grid, nwin):
        self.grid = grid
        a = np.where(grid.v[None, :], grid.a, 0.0)
        a = a - (a.sum(axis=1, keepdims=True)/max(grid.v.sum(), 1))*grid.v[None, :]
        self.a = a
        self.L = a.shape[1]
        self.N = nwin
        self.nfft = sfft.next_fast_len(self.L + nwin, real=True)
        self.A = sfft.rfft(a, self.nfft, axis=1)
        z = np.zeros((a.shape[0], 1))
        self.c1 = np.concatenate([z, np.cumsum(a, axis=1)], axis=1)
        self.c2 = np.concatenate([z, np.cumsum(a*a, axis=1)], axis=1)
        self.cv = np.concatenate([[0], np.cumsum(grid.v.astype(np.int64))])
        N = nwin
        s1 = self.c1[:, N:] - self.c1[:, :-N]
        s2 = self.c2[:, N:] - self.c2[:, :-N]
        var = (s2 - s1*s1/N).sum(axis=0)
        self.den = np.sqrt(np.maximum(var, 0))
        self.full = (self.cv[N:] - self.cv[:-N]) == N
        # a segment must vary: summed per-frame variance > MIN_VAR (dB^2); a constant (floored) segment has
        # zero variance and only round-off in var, which would give spurious |corr| > 1
        self.ok = self.full & (var > MIN_VAR*N)

    def ncc(self, w):
        """w: B x N window. Returns corr[p] for p = 0..L-N (NaN where the AM is not fully covered)."""
        w = w - w.mean(axis=1, keepdims=True)
        w = w/(np.linalg.norm(w) + 1e-12)
        W = sfft.rfft(w[:, ::-1], self.nfft, axis=1)
        num = sfft.irfft((self.A*W).sum(axis=0), self.nfft)[self.N - 1:self.L]
        out = np.full(self.L - self.N + 1, np.nan)
        out[self.ok] = num[self.ok]/self.den[self.ok]
        return out


def local_ncc(w, a, va, wm=None):
    """Direct normalised correlation of window w (B x N, optional frame mask wm) against every position of
    a (B x M, validity va): returns corr[p], p = 0..M-N, NaN where an unmasked window frame meets invalid AM."""
    B, N = w.shape
    m = np.ones(N, bool) if wm is None else wm.astype(bool)
    M = m.sum()
    wc = np.where(m[None, :], w - (w*m).sum(axis=1, keepdims=True)/M, 0.0)
    wc = wc/(np.linalg.norm(wc) + 1e-12)
    a0 = np.where(va[None, :], a, 0.0)
    a0 = a0 - a0[:, va].mean(axis=1, keepdims=True) if va.any() else a0
    a0 = np.where(va[None, :], a0, 0.0)
    nfft = sfft.next_fast_len(a.shape[1] + N, real=True)
    A = sfft.rfft(a0, nfft, axis=1)
    A2 = sfft.rfft(a0*a0, nfft, axis=1)
    rev = lambda x: sfft.rfft(x[..., ::-1], nfft, axis=-1)
    Mf = rev(m.astype(float))
    L = a.shape[1]
    cut = lambda X: sfft.irfft(X, nfft, axis=-1)[..., N - 1:L]
    num = cut((A*rev(wc)).sum(axis=0))
    s1 = cut(A*Mf[None, :])
    s2 = cut(A2*Mf[None, :])
    cnt = np.rint(cut(rev(m.astype(float))*sfft.rfft(va.astype(float), nfft)))
    var = (s2 - s1*s1/M).sum(axis=0)
    den = np.sqrt(np.maximum(var, 0))
    out = np.full(L - N + 1, np.nan)
    ok = (cnt >= M - 0.5) & (var > MIN_VAR*M)
    out[ok] = num[ok]/den[ok]
    return out


def window_corr(w, seg, wm=None):
    """Plain normalised correlation of two B x N arrays (optional mask)."""
    m = np.ones(w.shape[1], bool) if wm is None else wm.astype(bool)
    x = w[:, m] - w[:, m].mean(axis=1, keepdims=True)
    y = seg[:, m] - seg[:, m].mean(axis=1, keepdims=True)
    if (y*y).sum() <= MIN_VAR*m.sum() or (x*x).sum() <= MIN_VAR*m.sum():
        return float('nan')
    return float((x*y).sum()/(np.linalg.norm(x)*np.linalg.norm(y)))


def peaks(c, k, sep):
    """Top-k local maxima of c (NaN-safe), separated by at least sep samples. Returns list of (index, value)."""
    c = np.where(np.isnan(c), -np.inf, c)
    order = np.argsort(c)[::-1]
    out = []
    for i in order:
        if not np.isfinite(c[i]):
            break
        if all(abs(i - j) >= sep for j, _ in out):
            out.append((int(i), float(c[i])))
            if len(out) == k:
                break
    return out


def iso(t):
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')[:-4] + 'Z'
