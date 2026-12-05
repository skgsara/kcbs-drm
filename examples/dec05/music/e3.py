"""Experiment 3 — coverage floor with the real bursty gap patterns (PLAN.md Exp 3).

    work/venv311/bin/python examples/dec05/music/e3.py [--patterns zero,dev0448,...] [--out e3.json]

Four arms over the syn-dev music streams, with real keyed / received-unkeyed / missing group patterns taken from
the DEV and December 4 captures (gap_patterns.py) imposed on them, scored against the stock decode as truth:

  a  today's policy      role-0 words of keyed groups exact; everything else concealed (PLC)
  b  estimator alone     scripts music estimator on every received word (keyed or unkeyed); missing -> silence
  c  hybrid              arm a inside keyed groups, the estimator in received-unkeyed groups and in gaps
  d  role0 + estimator   inside keyed groups: role-0 words from arm a, the estimator in the hidden roles 1-3

Everything is word-aligned (tcx_ea, no delay compensation; the estimator emits exactly 640 samples/word) so the
EVS arms and the estimator share one sample grid, and the truth is the tcx_ea exact decode of the same stream.
Scored keyed-only, gap-only (received-unkeyed + missing groups) and end to end, as equivalent i.i.d. all-frame
erasure read off a per-source calibration sweep, ESR beside LSD. The zero-gap control reproduces arm a's A1 figure.
"""
import argparse
import json
import shutil
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'examples/dec05/music/ea'))
sys.path.insert(0, str(ROOT / 'scripts'))
from ea import EADecoder                                   # noqa: E402
from estimate_kcbs_speech import DIRECT                    # noqa: E402
import estimate_kcbs_music as MUS                          # noqa: E402

RATE, L = 32000, 640
WPG = 60                                                   # words per super-frame group
ERASURE = (0, 2, 5, 10, 25, 50, 75)
MUSIC = ('nov27-programme', 'wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin')
XFADE = 64                                                 # cross-fade samples straddling an arm-d word join


def pattern_states(name):
    """Per-group state (2 keyed, 1 received-unkeyed, 0 missing) from a real capture; 'zero' -> all keyed."""
    if name == 'zero':
        return None
    if name.startswith('dev'):
        d = np.load(ROOT / f'work/devsets/{name}.npz', allow_pickle=True)
        ctr = d['counters'].astype(np.int64)
        return _states(ctr, ctr[d['accepted'].astype(bool)])
    tp = ROOT / ('work/reflabel/merged-2200/transport/data_units.npz' if name == 'merged-2200'
                 else f'work/reflabel/keyed/{name}/rx/transport/data_units.npz')
    ctr = np.load(tp, allow_pickle=True)['counters'].astype(np.int64)
    kf = ROOT / ('work/reflabel/merged-2200/keyed/keys.npz' if name == 'merged-2200'
                 else f'work/reflabel/keyed/{name}/keys.npz')
    keyed = np.load(kf, allow_pickle=True)['counters'].astype(np.int64) if kf.exists() else None
    return _states(ctr, keyed)


def _states(ctr, keyed):
    ctr = np.unique(ctr.astype(np.int64))
    lo, hi = int(ctr[0]), int(ctr[-1])
    st = np.zeros(hi - lo + 1, np.int8)
    st[ctr - lo] = 1
    if keyed is not None and len(keyed):
        kc = np.unique(keyed.astype(np.int64))
        kc = kc[(kc >= lo) & (kc <= hi)]
        st[kc - lo] = 2
    return st


def estimator_pcm(frames, received, tmp):
    """Music estimate on the word grid: 640 samples per received word, zeros where not received."""
    from kcbs_music_waveform import iter_run, load_model
    n = len(frames) // 20 * 20
    nt = n // 20
    oct_ = frames[:n].reshape(nt, 20, 33).astype(np.uint8)
    mask = np.zeros((nt, 20, 33), bool)
    mask[:, :, DIRECT] = received[:n].reshape(nt, 20)[:, :, None]
    proj = Path(tmp) / 'proj.npz'
    np.savez(proj, ticks=np.arange(nt, dtype=np.int64), direct_octets=oct_, direct_octet_mask=mask)
    out = Path(tmp) / 'est'
    shutil.rmtree(out, ignore_errors=True)
    info = MUS.render(proj, out, load_model(MUS.MODEL), iter_run, MUS.digest(MUS.MODEL))
    pcm = np.zeros(len(frames) * L, np.int16)
    for f in info['files']:
        w = wave.open(str(out / f['file']))
        a = np.frombuffer(w.readframes(w.getnframes()), '<i2')
        off = (f['first_native_tick'] * 20 + f['first_slot']) * L
        pcm[off:off + min(len(a), len(pcm) - off)] = a[:len(pcm) - off]
    return pcm.astype(np.float32)


def arm_d(pa, pe, take_word):
    """Role-0 words from pa, roles 1-3 from pe, with a short cross-fade straddling each source change."""
    out = pa.copy()
    for i in np.flatnonzero(take_word):
        out[i * L:(i + 1) * L] = pe[i * L:(i + 1) * L]
    src = take_word.astype(np.int8)
    half = XFADE // 2
    ramp = (np.arange(XFADE) + 1) / (XFADE + 1)
    for i in np.flatnonzero(np.diff(src) != 0) + 1:        # boundary before word i
        c = i * L
        if c - half < 0 or c + half > len(out):
            continue
        left = pe if take_word[i - 1] else pa              # what feeds the samples just before the join
        right = pe if take_word[i] else pa
        out[c - half:c + half] = left[c - half:c + half] * (1 - ramp) + right[c - half:c + half] * ramp
    return out


def frame_metrics(x, ref):
    """Per-frame ESR numerator/denominator and LSD, plus an active mask, for later region aggregation."""
    nF = min(len(x), len(ref)) // L
    x, ref = x[:nF * L].astype(np.float32), ref[:nF * L].astype(np.float32)
    X, R = x.reshape(nF, L), ref.reshape(nF, L)
    fr = (R ** 2).sum(1)
    active = fr > L * (32768 * 10 ** (-60 / 20)) ** 2
    E = ((X - R) ** 2).sum(1)
    wnd = np.hanning(L).astype(np.float32)
    S = (20 * np.log10(np.abs(np.fft.rfft(X * wnd, axis=1)) + 1)
         - 20 * np.log10(np.abs(np.fft.rfft(R * wnd, axis=1)) + 1))
    fq = np.fft.rfftfreq(L, 1 / RATE)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    return dict(active=active, fr=fr, fe=E,
                lsd_lo=np.sqrt((S[:, lo] ** 2).mean(1)), lsd_hi=np.sqrt((S[:, hi] ** 2).mean(1)))


def region_metric(fm, sel):
    a = fm['active'] & sel[:len(fm['active'])]
    if not a.any():
        return None
    return dict(n=int(a.sum()),
                esr_db=float(10 * np.log10(fm['fe'][a].sum() + 1e-3) - 10 * np.log10(fm['fr'][a].sum() + 1e-3)),
                lsd_lo=float(fm['lsd_lo'][a].mean()), lsd_hi=float(fm['lsd_hi'][a].mean()))


def eq_erasure(value, curve_ps, curve_vals, worse_is_higher=True):
    y = np.array(curve_vals) if worse_is_higher else -np.array(curve_vals)
    v = value if worse_is_higher else -value
    yy = np.maximum.accumulate(y)
    return float(np.interp(v, yy, curve_ps)) if v <= yy[-1] else float('inf')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--streams', default=str(ROOT / 'work/phase1/streams'))
    ap.add_argument('--patterns', default='zero,dev0448,dev1246,'
                    'edo-6140-20261204T214752Z,jl1edu-6140-20261204T222105Z')
    ap.add_argument('--out', default=str(HERE / 'e3.json'))
    a = ap.parse_args()
    pats = a.patterns.split(',')
    rows = []
    with EADecoder(RATE) as d, tempfile.TemporaryDirectory(dir=ROOT / 'work') as tmp:
        for name in MUSIC:
            fr = np.load(Path(a.streams, 'eval', f'{name}.npz'))['frames']
            nG = len(fr) // WPG
            n = nG * WPG
            fr = fr[:n]
            role = np.arange(n) % 4
            allgood = np.ones(n, bool)
            truth = d.decode(fr)[:n * L]
            # per-source i.i.d. all-frame erasure calibration curve over active frames
            curve = {m: [] for m in ('esr_db', 'lsd_lo', 'lsd_hi')}
            for p in ERASURE:
                vals = {m: [] for m in curve}
                for draw in range(3):
                    rng = np.random.default_rng([20261205, 3, draw, sum(map(ord, name)), p])
                    g = allgood.copy()
                    g[rng.random(n) < p / 100] = False
                    rm = region_metric(frame_metrics(d.decode(fr, g)[:n * L], truth), allgood)
                    for m in curve:
                        vals[m].append(rm[m])
                for m in curve:
                    curve[m].append(float(np.mean(vals[m])))
            for pat in pats:
                st = pattern_states(pat)
                gstate = np.full(nG, 2, np.int8) if st is None else st[np.arange(nG) % len(st)]
                ws = np.repeat(gstate, WPG)
                keyed = ws == 2
                received = ws >= 1
                unkeyed = received & ~keyed            # received but no key: the estimator's opportunity
                missing = ~received                    # no bits at all: only PLC can fill
                gap = ~keyed
                pa = d.decode(fr, keyed & (role == 0))[:n * L]
                pe = estimator_pcm(fr, received, tmp)[:n * L]
                # hybrid: arm a in keyed and in MISSING groups (PLC), the estimator only in received-unkeyed groups
                pc = np.where(np.repeat(unkeyed, L), pe, pa)
                pd = arm_d(pa, pe, keyed & (role != 0))
                for arm, pcm in (('a', pa), ('b', pe), ('c', pc), ('d', pd)):
                    fm = frame_metrics(pcm, truth)
                    for region, sel in (('e2e', allgood), ('keyed', keyed), ('gap', gap),
                                        ('unkeyed', unkeyed), ('missing', missing)):
                        rm = region_metric(fm, sel)
                        if rm is None:
                            continue
                        for m, worse_hi in (('esr_db', True), ('lsd_lo', True), ('lsd_hi', True)):
                            rm[f'eq_{m}'] = eq_erasure(rm[m], ERASURE, curve[m], worse_hi)
                        rows.append(dict(source=name, pattern=pat, arm=arm, region=region,
                                         coverage=round(float(received.mean()), 4),
                                         keyed_frac=round(float(keyed.mean()), 4), **rm))
            print(name, 'done', flush=True)
    Path(a.out).write_text(json.dumps(dict(rows=rows), indent=1))
    # summary: eq-erasure (LSD lo) per arm x region x pattern, mean over sources
    import collections
    agg = collections.defaultdict(list)
    for r in rows:
        agg[(r['pattern'], r['region'], r['arm'])].append(r['eq_lsd_lo'])
    rawll = collections.defaultdict(list)
    for r in rows:
        rawll[(r['pattern'], r['region'], r['arm'])].append(r['lsd_lo'])
    print('\npattern                               region   a       b       c       d    (raw LSD 50-8000 Hz, mean)')
    for pat in pats:
        for region in ('e2e', 'keyed', 'unkeyed', 'missing'):
            cells = []
            for arm in 'abcd':
                v = rawll.get((pat, region, arm))
                cells.append(f'{np.nanmean(v):6.2f}' if v else '   -  ')
            print(f'  {pat:36s} {region:7s} ' + ' '.join(cells))
    print('wrote', a.out, len(rows), 'rows')


if __name__ == '__main__':
    main()
