#!/usr/bin/env python3
"""Reference-check diagnosis, reconciled canonical script (descriptive; decides nothing).

    nice -n 19 python3 examples/dec04/refdiag/refdiag.py

Reproduces every number in examples/dec04/refdiag/results.json. Outputs (envelope cache, per-measurement
JSON, the ref_check re-runs, run.log with the runtime) go to work/refdiag/final/. At most two worker processes.
Sessions 2-4 are development data after the capture test ended; nothing here changes a registered result.

Inputs (read only): work/cap-dec03/eval-s{2,3,4}{,-edo}/ am-*.wav, am-*.json, ref_check.json, selection.json,
centre.txt, keyed-*/keyed.wav, keyed-*/report.json, keyed-*/rx/native-text.json, keyed-*/rx/report.json; the
JSON receipts named by each am-*.json 'source' and by each rx/report.json 'source' (+ '.json'; timing/status
fields only); work/amend2-dryrun-s1e/am-* (session 1 AM, filename stamp as time). M0 calls the registered
ref_check.check(), whose select() reads the keyed directory's transport and keys.npz itself; M0 also repeats
the coarse search with score_capture.coarse_offset on ref_check.json's windows, which needs no select(). The
passage tiling of the two session-2 renders that have no selection.json (220232Z, 220040Z) is the registered
select() output, shipped in examples/dec04/refdiag/select/; select() (which reads transport and keys.npz) is
called only if that copy is absent. No raw I/Q recording is opened.

Definitions (fixed here; see README.md):
  envelope   score_capture.log_envelope (300-3400 Hz band-pass, 10 ms RMS, log10), 100 frames/s. Post-hoc
             robustness variant 'hp1': the same envelope after a zero-phase 2nd-order Butterworth 1 Hz
             high-pass, applied to each AM file and each keyed render separately (added after critique);
  window     19.2 s (1920 frames) = one 16-group passage tile of select(); correlation = score_capture's
             normalised dot product of the mean-removed keyed window with the mean-removed AM segment
             (0 where the AM segment is constant, as score_capture), computed with FFTs;
  time       AM sample 0 = receipt first_timestamp_unix_ns/1e9 - first_timestamp_sample/48000;
             keyed sample 0 = counter clock T_REF + (first_counter - C_REF)*1.2 s;
  lag L      station time of the AM frame minus station time of the keyed frame at a match (s). L = 0 is
             the counter-clock expectation; the registered offset is D = centre + L. L < 0: the AM carried
             the content first. (M1: Edogawa minus JL1EDU; M2: other render minus reference render.)
  statistic  the registered one: mean over windows of the window correlation at one common shift. On a
             session grid with gaps a window touching a gap is left out at that shift; a shift counts if at
             least 75 % of the windows are usable there (the 50 % variant is also reported).
  chance     primary: the same windows against the time-reversed grid of the same AM (same length, same
             gaps), and the real curve away from the tested lags ('off-match'); for a maximum over the
             registered search's 6,001 shifts, both curves are cut into blocks of 6,000 usable shifts.
             Sensitivity: the 12 null grids (the 7 session grids of sessions 1-4 time-reversed, and the 5
             forward grids of the other sessions), each grid's maximum over all its usable shifts.
             Clusters of per-window best lags: a permutation null that keeps each window's best AM
             position and permutes which keyed time it belongs to.
"""
from collections import deque
from concurrent.futures import ProcessPoolExecutor
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import time

import numpy as np
import scipy
import soundfile as sf
from scipy import fft as sfft
from scipy.signal import butter, sosfiltfilt
from scipy.stats import spearmanr

sys.dont_write_bytecode = True        # no __pycache__ under examples/dec03 from the imports below
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'examples'/'dec03'/'capture'))
sys.path.insert(0, str(ROOT/'examples'/'dec03'/'capture'/'amend2'))
from score_capture import log_envelope  # noqa: E402
from counter_centre import C_REF, T_REF, GROUP_S  # noqa: E402

CAP = ROOT/'work'/'cap-dec03'
S1DIR = ROOT/'work'/'amend2-dryrun-s1e'
HERE = Path(__file__).resolve().parent
SELECT_COPY = HERE/'select'
OUT = ROOT/'work'/'refdiag'/'final'
ENV = OUT/'env'
RESULTS = HERE/'results.json'

FR = 100
WIN = 1920
MIN_FRAC = 0.75
SUB = 500
WORKERS = 2

AM_DIRS = [('s1', 'jl1edu', S1DIR, False),
           ('s2', 'jl1edu', CAP/'eval-s2', True), ('s2', 'edo', CAP/'eval-s2-edo', True),
           ('s3', 'jl1edu', CAP/'eval-s3', True), ('s3', 'edo', CAP/'eval-s3-edo', True),
           ('s4', 'jl1edu', CAP/'eval-s4', True), ('s4', 'edo', CAP/'eval-s4-edo', True)]
GRIDS = [(s, rx) for s, rx, _, _ in AM_DIRS]
SEGS = {
    'K1_s2_jl1edu_220232Z': dict(session='s2', rx='jl1edu', evaldir='eval-s2', stamp='20261203T220232Z',
                                 select_copy='select_K1_s2_jl1edu_220232Z.json'),
    'K2_s2_edo_220040Z': dict(session='s2', rx='edo', evaldir='eval-s2-edo', stamp='20261203T220040Z',
                              select_copy='select_K2_s2_edo_220040Z.json'),
    'K3_s2_edo_222046Z': dict(session='s2', rx='edo', evaldir='eval-s2-edo', stamp='20261203T222046Z', failed=True),
    'K4_s4_jl1edu_102501Z': dict(session='s4', rx='jl1edu', evaldir='eval-s4', stamp='20261204T102501Z', failed=True),
    'K5_s4_edo_102501Z': dict(session='s4', rx='edo', evaldir='eval-s4-edo', stamp='20261204T102501Z', failed=True),
}
EXPECTED_M0 = {'K3_s2_edo_222046Z': (0.093, 0.087), 'K4_s4_jl1edu_102501Z': (0.058, 0.056),
               'K5_s4_edo_102501Z': (0.098, 0.087)}
PROBES = {'lag_-262_to_-258': (-262.0, -258.0), 'lag_-7_to_-3': (-7.0, -3.0),
          'lag_711.5_to_715.5': (711.5, 715.5), 'lag_-3673.5_to_-3669.5': (-3673.5, -3669.5)}
FIXED_LAGS = (-260.39, -260.04, -3671.48, 713.55)
LAG260, LAG260_STEP, STEP_AT_S = -260.39, -260.04, 450.0
LAG713 = 713.55
SELF_REPEAT_LAG = -3411.09
VARIANTS = ('raw', 'hp1')
N_PERM = 2000


def r4(v):
    if v is None:
        return None
    v = float(v)
    return None if not np.isfinite(v) else round(v, 4)


def utc(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-4] + 'Z'


def stamp_unix(stamp):
    return dt.datetime.strptime(stamp, '%Y%m%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc).timestamp()


def save(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/name).write_text(json.dumps(obj, indent=1) + '\n')


def unit(w):
    w = np.asarray(w, float) - np.mean(w)
    n = np.linalg.norm(w)
    return None if n < 1e-9 else w/n


# ------------------------------------------------------------------ inputs

def am_rows():
    rows = []
    for session, rx, d, receipt in AM_DIRS:
        for js in sorted(d.glob('am-*.json')):
            j = json.loads(js.read_text())
            stamp = re.search(r'am-(\d{8}T\d{6}Z)', js.name).group(1)
            row = dict(name=f'{session}_{rx}_{stamp}', session=session, rx=rx, stamp=stamp,
                       wav=str(js.with_suffix('.wav').relative_to(ROOT)), seconds=float(j['seconds']),
                       kcbs_line_hz=j['kcbs_line_hz'], min_over_median_db=j['kcbs_min_block_over_median_db'],
                       min_re_other_db=j['kcbs_min_block_re_other_db'],
                       blocks=[(b['first_s'], b['seconds'], b['over_median'], b['re_other']) for b in j['blocks']])
            if receipt:
                r = json.loads((ROOT/(j['source'] + '.json')).read_text())
                smp, ns = r['first_timestamp_sample_and_unix_ns']
                smp1, ns1 = r['last_timestamp_sample_and_unix_ns']
                row.update(t0=ns/1e9 - smp/48000, t0_source='receipt', started_utc=r['started_utc'],
                           sample_seconds=r['sample_seconds'], max_abs_timestamp_jump_ns=r['max_abs_timestamp_jump_ns'],
                           # receipt clock minus sample clock between the first and last timestamped packets
                           net_drift_first_to_last_ms=round(((ns1 - ns)/1e9 - (smp1 - smp)/48000)*1e3, 3),
                           drift_span_s=round((smp1 - smp)/48000, 1))
            else:
                row.update(t0=stamp_unix(stamp), t0_source='filename stamp (receipt not an allowed input)')
            rows.append(row)
    return rows


def env_path(tag):
    return ENV/f'{tag}.npy'


def _env_job(a):
    """Registered envelope of one WAV, cached; the cache is rebuilt if the source's size or mtime changed."""
    path, rate, out = a
    st = os.stat(path)
    stamp = dict(source=str(Path(path).relative_to(ROOT)), bytes=st.st_size, mtime_ns=st.st_mtime_ns)
    side = Path(out).with_suffix('.json')
    if not (Path(out).exists() and side.exists() and json.loads(side.read_text()) == stamp):
        x, r = sf.read(path)
        assert r == rate, (path, r)
        if x.ndim > 1:
            x = x[:, 0]
        np.save(out, log_envelope(x, rate).astype(np.float64))
        side.write_text(json.dumps(stamp) + '\n')
    return out


def hp1(e):
    """Post-hoc robustness variant: zero-phase 2nd-order Butterworth 1 Hz high-pass of a log envelope."""
    return sosfiltfilt(butter(2, 1.0, fs=FR, btype='highpass', output='sos'), e)


def load_env(tag, variant='raw'):
    e = np.load(env_path(tag))
    return hp1(e) if variant == 'hp1' else e


def build_envelopes(rows):
    ENV.mkdir(parents=True, exist_ok=True)
    jobs = [(str(ROOT/r['wav']), 12000, str(env_path(r['name']))) for r in rows]
    jobs += [(str(keyed_dir(k)/'keyed.wav'), 32000, str(env_path(k))) for k in SEGS]
    with ProcessPoolExecutor(WORKERS) as pool:
        list(pool.map(_env_job, jobs))


def keyed_dir(k):
    s = SEGS[k]
    return CAP/s['evaldir']/f'keyed-{s["stamp"]}'


def selection(k):
    """The registered passage tiling (score_capture.select output) for a keyed render."""
    s = SEGS[k]
    sj = CAP/s['evaldir']/'selection.json'
    if sj.exists():
        sel = json.loads(sj.read_text())
        if sel['keyed'].endswith(f'keyed-{s["stamp"]}'):
            return sel, 'selection.json'
    copy = SELECT_COPY/s['select_copy']
    if copy.exists():
        return json.loads(copy.read_text()), f'registered select() output ({copy.relative_to(ROOT)})'
    from score_capture import select          # reads the keyed directory's transport and keys.npz
    sel = select(str(keyed_dir(k)))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/s['select_copy']).write_text(json.dumps(sel, indent=1) + '\n')
    return sel, 'registered select() output (computed)'


def seg_info(k):
    s = SEGS[k]
    kd = keyed_dir(k)
    rep = json.loads((kd/'report.json').read_text())
    sel, src = selection(k)
    assert sel['first_counter'] == rep['first_counter']
    info = dict(key=k, session=s['session'], rx=s['rx'], failed=s.get('failed', False), dir=str(kd.relative_to(ROOT)),
                first_counter=rep['first_counter'], t_first=T_REF + (rep['first_counter'] - C_REF)*GROUP_S,
                report=rep, selection_source=src, tiles=sel['windows'], timeline_groups=sel['timeline_groups'])
    nt = kd/'rx'/'native-text.json'
    if nt.exists():
        n = sel['timeline_groups']
        pres = np.zeros(n, bool)
        for run in json.loads(nt.read_text())['native_runs']:
            a, b = run['first_counter'] - rep['first_counter'], run['last_counter'] - rep['first_counter']
            pres[max(a, 0):max(min(b + 1, n), 0)] = True
        info['presence'] = pres
    if info['failed']:
        ed = CAP/s['evaldir']
        info['ref_check'] = json.loads((ed/'ref_check.json').read_text())
        info['centre'] = float((ed/'centre.txt').read_text())
    wins = [dict(w, f0=int(round(w['start_s']*FR))) for w in sel['windows'] if w['keyed_groups'] >= 4]
    sec = {tuple(x) for x in info['ref_check']['secondary']} if info['failed'] else set()
    pri = {tuple(x) for x in info['ref_check']['primary']} if info['failed'] else set()
    for w in wins:
        w['role'] = 'primary' if (w['start_s'], w['end_s']) in pri else 'secondary' if (w['start_s'], w['end_s']) in sec else None
    info['wins'] = wins
    sets = {'keyed12': [i for i, w in enumerate(wins) if w['keyed_groups'] >= 12],
            'eligible': [i for i, w in enumerate(wins) if w['eligible']],
            'keyed8': [i for i, w in enumerate(wins) if w['keyed_groups'] >= 8]}
    if info['failed']:
        sets['registered_secondary'] = [i for i, w in enumerate(wins) if w['role'] == 'secondary']
        assert len(sets['registered_secondary']) == len(sec)
    info['sets'] = {a: b for a, b in sets.items() if b}
    return info


def codec_label(w):
    if w['received_words'] < 480:
        return None
    return 'speech' if w['speech_types'] >= 0.9 else 'non-speech' if w['speech_types'] <= 0.1 else 'mixed'


# ------------------------------------------------------------------ grids and correlation engine

def build_grid(rows, session, rx, variant='raw'):
    sel = sorted([r for r in rows if r['session'] == session and r['rx'] == rx], key=lambda r: r['t0'])
    t_start = sel[0]['t0']
    n = int(np.ceil((max(r['t0'] + r['seconds'] for r in sel) - t_start)*FR)) + 2
    env, valid, files = np.zeros(n), np.zeros(n, bool), []
    for r in sel:
        e = load_env(r['name'], variant)
        p = int(round((r['t0'] - t_start)*FR))
        seg = slice(p, p + len(e))
        free = ~valid[seg]                    # the earlier file wins where two files overlap
        env[seg][free] = e[free]
        valid[seg] = True
        files.append((r['name'], p, len(e)))
    return dict(session=session, rx=rx, t_start=t_start, env=env, valid=valid, files=files)


class Engine:
    """FFT normalised correlation of unit windows (length WIN) with every position of one envelope array."""

    def __init__(self, env, valid):
        self.L = len(env)
        mu = env[valid].mean()
        x = np.where(valid, env - mu, 0.0)
        self.nfft = sfft.next_fast_len(self.L + WIN - 1, real=True)
        self.X = sfft.rfft(x, self.nfft)
        c1 = np.concatenate([[0.0], np.cumsum(x)])
        c2 = np.concatenate([[0.0], np.cumsum(x*x)])
        cv = np.concatenate([[0], np.cumsum(~valid)])
        s1 = c1[WIN:] - c1[:-WIN]
        var = np.maximum((c2[WIN:] - c2[:-WIN]) - s1*s1/WIN, 0.0)
        self.den = np.sqrt(var) + 1e-12
        self.const = var < 1e-6*WIN
        self.bad = (cv[WIN:] - cv[:-WIN]) > 0

    def ncc(self, u):
        num = sfft.irfft(self.X*sfft.rfft(u[::-1], self.nfft), self.nfft)[WIN - 1:self.L]
        out = num/self.den
        out[self.const] = 0.0
        out[self.bad] = np.nan
        return out


def ncc_local(u, x, valid=None):
    """Same correlation against a short array x (positions 0..len(x)-WIN); NaN where x is invalid."""
    if valid is None:
        valid = np.ones(len(x), bool)
    if len(x) < WIN:
        return np.zeros(0)
    return Engine(np.asarray(x, float), valid).ncc(u)


def parabolic(y, i):
    if 0 < i < len(y) - 1 and np.all(np.isfinite(y[i - 1:i + 2])):
        y0, y1, y2 = y[i - 1:i + 2]
        if y0 - 2*y1 + y2 < 0:
            return float(np.clip(0.5*(y0 - y2)/(y0 - 2*y1 + y2), -0.5, 0.5))
    return 0.0


def top_peaks(c, k, sep):
    c = np.where(np.isfinite(c), c, -np.inf).copy()
    out = []
    for _ in range(k):
        i = int(np.argmax(c))
        if not np.isfinite(c[i]):
            break
        out.append((i, float(c[i])))
        c[max(0, i - sep):i + sep + 1] = -np.inf
    return out


# ------------------------------------------------------------------ M0

def m0():
    """(a) the registered ref_check.check() (its select() reads transport and keys.npz); (b) the coarse search
    alone, score_capture.coarse_offset on ref_check.json's secondary windows and centre.txt (no select())."""
    import ref_check
    from score_capture import coarse_offset
    res, ok = {}, True
    for k, (pk, ru) in EXPECTED_M0.items():
        info = seg_info(k)
        ed = CAP/SEGS[k]['evaldir']
        reg = info['ref_check']
        r = ref_check.check(str(keyed_dir(k)), str(ed/'am.wav'), info['centre'])
        save(f'm0_ref_check_{k}.json', r)
        diff = max(abs(r['coarse'][f] - reg['coarse'][f]) for f in ('correlation', 'runner_up_beyond_0p5s', 'offset_s'))
        diff = max([diff] + [abs(r['primary_window_correlation'][w] - reg['primary_window_correlation'][w])
                             for w in reg['primary_window_correlation']])
        same_windows = ([list(x) for x in r['primary']] == reg['primary'] and
                        [list(x) for x in r['secondary']] == reg['secondary'])
        base, _ = sf.read(str(keyed_dir(k)/'keyed.wav'))
        am, _ = sf.read(str(ed/'am.wav'))
        c2 = coarse_offset(base, am, [tuple(x) for x in reg['secondary']], info['centre'])
        diff2 = max(abs(c2[f] - reg['coarse'][f]) for f in ('correlation', 'runner_up_beyond_0p5s', 'offset_s'))
        this_ok = (round(r['coarse']['correlation'], 3) == pk and round(r['coarse']['runner_up_beyond_0p5s'], 3) == ru
                   and diff < 1e-9 and diff2 < 1e-9 and same_windows and not r['passed'])
        ok &= this_ok
        res[k] = dict(peak=r['coarse']['correlation'], offset_s=r['coarse']['offset_s'],
                      runner_up=r['coarse']['runner_up_beyond_0p5s'], runner_up_offset_s=r['coarse']['runner_up_offset_s'],
                      primary_window_correlation=r['primary_window_correlation'],
                      n_secondary=len(r['secondary']), centre_s=info['centre'], passed=r['passed'], reasons=r['reasons'],
                      max_abs_difference_vs_registered=diff, same_windows_as_registered=same_windows,
                      coarse_offset_without_select=dict(peak=c2['correlation'], offset_s=c2['offset_s'],
                                                        runner_up=c2['runner_up_beyond_0p5s'],
                                                        max_abs_difference_vs_registered=diff2),
                      reproduces_expected=this_ok)
    res['all_reproduced'] = bool(ok)
    return res


def fft_check(infos):
    """Engine (FFT) against the direct formula of ref_check.window_correlation, K3's secondary windows on am.wav."""
    from ref_check import window_correlation
    k = 'K3_s2_edo_222046Z'
    ek = np.load(env_path(k))
    x, _ = sf.read(str(CAP/SEGS[k]['evaldir']/'am.wav'))
    ea = log_envelope(x, 12000)
    eng = Engine(ea, np.ones(len(ea), bool))
    rng = np.random.default_rng(1)
    diffs = []
    for a, b in infos[k]['ref_check']['secondary']:
        f0 = int(round(a*FR))
        c = eng.ncc(unit(ek[f0:f0 + WIN]))
        for p in rng.integers(0, len(c), 50):
            diffs.append(abs(c[p] - window_correlation(ek, ea, a, b, int(p) - f0)))
    return dict(n_comparisons=len(diffs), max_abs_difference=float(max(diffs)))


# ------------------------------------------------------------------ M1: AM vs AM across receivers

M1_LAG = 1500


def overlap_blocks(row, a, b):
    bs = [(o, r) for first, secs, o, r in row['blocks'] if first < b and first + secs > a]
    return dict(min_over_median_db=min(o for o, _ in bs), min_re_other_db=min(r for _, r in bs))


def slow_share(w):
    """Share of a window's mean-removed periodogram power below 1 Hz (DC excluded)."""
    sp = np.abs(np.fft.rfft(w - w.mean()))**2
    f = np.fft.rfftfreq(len(w), 1/FR)
    tot = sp[1:].sum()
    return float(sp[(f > 0) & (f < 1.0)].sum()/tot) if tot > 0 else np.nan


def pct(v, ps=(10, 25, 50, 75)):
    v = np.asarray([x for x in v if x is not None and np.isfinite(x)], float)
    return {('median' if q == 50 else f'p{q}'): r4(np.percentile(v, q)) for q in ps} if len(v) else None


def m1(rows):
    out = []
    lags = np.arange(-M1_LAG, M1_LAG + 1)
    near0 = slice(M1_LAG - 3, M1_LAG + 4)       # within 30 ms of the expected position (the receivers agree to a few ms)
    for session in ('s2', 's3', 's4'):
        jls = [r for r in rows if r['session'] == session and r['rx'] == 'jl1edu']
        eds = [r for r in rows if r['session'] == session and r['rx'] == 'edo']
        for jl in jls:
            for ed in eds:
                a = max(jl['t0'], ed['t0'])
                b = min(jl['t0'] + jl['seconds'], ed['t0'] + ed['seconds'])
                if b - a < 2*M1_LAG/FR + WIN/FR:
                    continue
                ej, ee = load_env(jl['name']), load_env(ed['name'])
                hj, he = hp1(ej), hp1(ee)
                d = (jl['t0'] - ed['t0'])*FR
                s0 = int(round(d))                     # Edogawa index = JL1EDU index + s0 (same station time)
                lo = max(0, -s0 + M1_LAG)
                hi = min(len(ej), len(ee) - s0 - M1_LAG) - WIN
                starts = list(range(lo, hi + 1, WIN))
                if not starts:
                    continue
                mat = np.full((len(starts), len(lags)), np.nan)
                nul = np.full((len(starts), len(lags)), np.nan)
                h0, hn, r0, rn, sj, se, clo, chi = ([] for _ in range(8))
                for i, p in enumerate(starts):
                    u = unit(ej[p:p + WIN])
                    if u is None:
                        continue
                    seg = ee[p + s0 - M1_LAG:p + s0 + M1_LAG + WIN]
                    mat[i] = ncc_local(u, seg)
                    nul[i] = ncc_local(u, seg[::-1].copy())
                    r0.append(np.max(mat[i][near0]))
                    rn.append(np.max(nul[i][near0]))
                    uh = unit(hj[p:p + WIN])
                    hseg = he[p + s0 - M1_LAG:p + s0 + M1_LAG + WIN]
                    if uh is not None:
                        h0.append(np.max(ncc_local(uh, hseg[M1_LAG - 3:M1_LAG + 3 + WIN])))
                        hn.append(np.max(ncc_local(uh, hseg[::-1].copy()[M1_LAG - 3:M1_LAG + 3 + WIN])))
                    xj, xe = ej[p:p + WIN], ee[p + s0:p + s0 + WIN]
                    sj.append(slow_share(xj))
                    se.append(slow_share(xe))
                    lj, le = unit(xj - hj[p:p + WIN]), unit(xe - he[p + s0:p + s0 + WIN])
                    clo.append(float(lj @ le) if lj is not None and le is not None else np.nan)
                    fj, fe = unit(hj[p:p + WIN]), unit(he[p + s0:p + s0 + WIN])
                    chi.append(float(fj @ fe) if fj is not None and fe is not None else np.nan)
                use = ~np.isnan(mat[:, 0])
                mat, nul = mat[use], nul[use]
                stat, nstat = mat.mean(axis=0), nul.mean(axis=0)
                k = int(np.argmax(stat))
                far = np.abs(lags - lags[k]) > 50
                j = int(np.argmax(np.where(far, stat, -np.inf)))
                # L = Edogawa station time minus JL1EDU station time of the same content
                lag_s = lambda idx, frac=0.0: (lags[idx] + frac + s0 - d)/FR
                best, bl = mat.max(axis=1), np.array([lag_s(i) for i in mat.argmax(axis=1)])
                k0 = int(np.argmin(np.abs([lag_s(i) for i in range(len(lags))])))
                hn95 = np.percentile(hn, 95) if hn else np.nan
                rn95 = np.percentile(rn, 95)
                out.append(dict(
                    session=session, jl1edu=jl['stamp'], edogawa=ed['stamp'], overlap_start_utc=utc(a),
                    overlap_s=round(b - a, 1), n_windows=int(len(mat)),
                    common_shift=dict(peak=r4(stat[k]), lag_s=round(lag_s(k, parabolic(stat, k)), 4),
                                      runner_up_beyond_0p5s=r4(stat[j]), runner_up_lag_s=round(lag_s(j), 2),
                                      at_lag0=r4(stat[k0])),
                    per_window_at_common_lag=pct(mat[:, k]),
                    per_window_best=dict(p25=r4(np.percentile(best, 25)), median=r4(np.median(best)),
                                         p75=r4(np.percentile(best, 75))),
                    frac_best_lag_within_0p5s_of_common_peak=r4(np.mean(np.abs(bl - lag_s(k)) <= 0.5)),
                    null_reversed=dict(common_shift_peak=r4(nstat.max()), per_window_best_median=r4(np.median(nul.max(axis=1)))),
                    # lag 0 = same station time (within 30 ms); null = the reversed Edogawa segment at the same positions
                    lag0_raw=dict(per_window_median=r4(np.median(r0)), null_median=r4(np.median(rn)),
                                  null_p95=r4(rn95), frac_above_null_p95=r4(np.mean(np.array(r0) > rn95))),
                    lag0_hp1=dict(n=len(h0), per_window_median=r4(np.median(h0)) if h0 else None,
                                  null_median=r4(np.median(hn)) if hn else None, null_p95=r4(hn95),
                                  frac_above_null_p95=r4(np.mean(np.array(h0) > hn95)) if h0 else None),
                    slow=dict(share_below_1hz_median_jl1edu=r4(np.nanmedian(sj)), share_below_1hz_median_edogawa=r4(np.nanmedian(se)),
                              per_window_corr_below_1hz_median=r4(np.nanmedian(clo)),
                              per_window_corr_above_1hz_median=r4(np.nanmedian(chi))),
                    carrier=dict(jl1edu=dict(file_min_over_median_db=jl['min_over_median_db'],
                                             file_min_re_other_db=jl['min_re_other_db'],
                                             **overlap_blocks(jl, a - jl['t0'], b - jl['t0'])),
                                 edogawa=dict(file_min_over_median_db=ed['min_over_median_db'],
                                              file_min_re_other_db=ed['min_re_other_db'],
                                              **overlap_blocks(ed, a - ed['t0'], b - ed['t0'])))))
    return out


# ------------------------------------------------------------------ M2: keyed vs keyed across receivers

M2_LAG = 12000
M2_PAIRS = [('K4_s4_jl1edu_102501Z', 'K5_s4_edo_102501Z'), ('K1_s2_jl1edu_220232Z', 'K2_s2_edo_220040Z'),
            ('K1_s2_jl1edu_220232Z', 'K3_s2_edo_222046Z')]


def masked_corr(w, x, mask):
    w, x = w[mask], x[mask]
    w, x = w - w.mean(), x - x.mean()
    n = np.linalg.norm(w)*np.linalg.norm(x)
    return float(w @ x/n) if n > 1e-12 else float('nan')


def m2(infos):
    res = []
    for ref, oth in M2_PAIRS:
        ir, io = infos[ref], infos[oth]
        er, eo = np.load(env_path(ref)), np.load(env_path(oth))
        dg = ir['first_counter'] - io['first_counter']          # other group index = ref group index + dg
        s0 = dg*120
        cand = []
        for w in ir['tiles']:
            g0 = int(round(w['start_s']/GROUP_S))
            go = g0 + dg
            if go < 0 or go + 16 > io['timeline_groups']:
                continue
            p = w_f0 = int(round(w['start_s']*FR))
            if p + s0 < 0 or p + s0 + WIN > len(eo):
                continue
            po = io['presence'][go:go + 16]
            pr = ir['presence'][g0:g0 + 16] if 'presence' in ir else None
            cand.append(dict(w=w, f0=w_f0, other_present=int(po.sum()), po=po, pr=pr))
        sets = {'joint12': [c for c in cand if c['w']['keyed_groups'] >= 12 and c['other_present'] >= 12],
                'joint8': [c for c in cand if c['w']['keyed_groups'] >= 8 and c['other_present'] >= 8],
                'ref_eligible': [c for c in cand if c['w']['eligible']],
                'ref_keyed8': [c for c in cand if c['w']['keyed_groups'] >= 8]}
        out = dict(reference=ref, other=oth, expected_shift_frames=s0,
                   other_presence_source='rx/native-text.json native_runs (complete groups = report.json complete_groups)',
                   reference_mask_source='rx/native-text.json native_runs' if 'presence' in ir else 'none (no native-text.json)')
        lags = np.arange(-M2_LAG, M2_LAG + 1)
        pad = np.concatenate([np.zeros(M2_LAG), eo, np.zeros(M2_LAG + WIN)])
        vpad = np.concatenate([np.zeros(M2_LAG, bool), np.ones(len(eo), bool), np.zeros(M2_LAG + WIN, bool)])
        rpad = np.concatenate([np.zeros(M2_LAG), eo[::-1], np.zeros(M2_LAG + WIN)])
        for name, cs in sets.items():
            if not cs:
                out[name] = dict(n_windows=0)
                continue
            mat = np.full((len(cs), len(lags)), np.nan)
            nul = np.full((len(cs), len(lags)), np.nan)
            per = []
            for i, c in enumerate(cs):
                u = unit(er[c['f0']:c['f0'] + WIN])
                if u is None:
                    continue
                q = c['f0'] + s0                       # other index at L = 0; padded index q + M2_LAG
                lo = q
                mat[i] = ncc_local(u, pad[lo:lo + 2*M2_LAG + WIN], vpad[lo:lo + 2*M2_LAG + WIN])
                nul[i] = ncc_local(u, rpad[lo:lo + 2*M2_LAG + WIN], vpad[lo:lo + 2*M2_LAG + WIN])
                x0 = eo[q:q + WIN]
                at0 = float(unit(x0) @ u) if unit(x0) is not None else float('nan')
                both = c['po'] if c['pr'] is None else (c['po'] & c['pr'])
                mask = np.repeat(both, 120)[:WIN]
                at0m = masked_corr(er[c['f0']:c['f0'] + WIN], x0, mask) if mask.sum() >= 240 else float('nan')
                per.append(dict(start_s=c['w']['start_s'], ref_keyed_groups=c['w']['keyed_groups'],
                                other_present_groups=c['other_present'], at_L0=r4(at0), at_L0_masked=r4(at0m)))
            cnt = np.sum(~np.isnan(mat), axis=0)
            stat = np.where(cnt >= np.ceil(MIN_FRAC*len(cs)), np.nansum(mat, axis=0)/np.maximum(cnt, 1), np.nan)
            ncnt = np.sum(~np.isnan(nul), axis=0)
            nstat = np.where(ncnt >= np.ceil(MIN_FRAC*len(cs)), np.nansum(nul, axis=0)/np.maximum(ncnt, 1), np.nan)
            k = int(np.nanargmax(stat))
            far = np.isfinite(stat) & (np.abs(lags - lags[k]) > 50)
            j = int(np.nanargmax(np.where(far, stat, -np.inf)))
            a0 = np.array([d['at_L0'] for d in per], float)
            am = np.array([d['at_L0_masked'] for d in per], float)
            bins = {}
            for lab, f in (('other_present_ge12', lambda d: d['other_present_groups'] >= 12),
                           ('other_present_4_to_11', lambda d: 4 <= d['other_present_groups'] < 12),
                           ('other_present_le3', lambda d: d['other_present_groups'] <= 3)):
                v = [d['at_L0'] for d in per if f(d) and d['at_L0'] is not None]
                bins[lab] = dict(n=len(v), median_at_L0=r4(np.median(v)) if v else None)
            out[name] = dict(n_windows=len(cs),
                             common_shift=dict(peak=r4(stat[k]), lag_s=round((lags[k] + parabolic(stat, k))/FR, 3),
                                               runner_up_beyond_0p5s=r4(stat[j]), runner_up_lag_s=round(lags[j]/FR, 2)),
                             null_reversed_peak=r4(np.nanmax(nstat)),
                             per_window_at_L0=dict(median=r4(np.nanmedian(a0)), min=r4(np.nanmin(a0)), max=r4(np.nanmax(a0))),
                             per_window_at_L0_masked=dict(median=r4(np.nanmedian(am)), min=r4(np.nanmin(am)),
                                                          max=r4(np.nanmax(am))) if np.isfinite(am).any() else None,
                             per_window_by_other_presence=bins, windows=per)
        res.append(out)
    return res


# ------------------------------------------------------------------ M3/M4 engine: one job per AM grid

def submax(stat, s_lo=None, s_exp=None):
    """Maxima of consecutive sub-blocks of SUB usable shifts (and, for a real curve, each sub-block's lag span)."""
    idx = np.flatnonzero(np.isfinite(stat))
    nsub = len(idx)//SUB
    if not nsub:
        return dict(max=[], lag_lo=[], lag_hi=[])
    ii = idx[:nsub*SUB].reshape(nsub, SUB)
    out = dict(max=stat[ii].max(axis=1))
    if s_lo is not None:
        out['lag_lo'] = (s_lo + ii[:, 0] - s_exp)/FR
        out['lag_hi'] = (s_lo + ii[:, -1] - s_exp)/FR
    return out


def real_summary(stat, s_lo, s_exp):
    ok = np.isfinite(stat)
    if not ok.any():
        return dict(n_shifts=0)
    lag = lambda j, f=0.0: (s_lo + j + f - s_exp)/FR
    i = int(np.nanargmax(stat))
    jj = np.arange(len(stat))
    far = ok & (np.abs(jj - i) > 50)
    j = int(np.nanargmax(np.where(far, stat, -np.inf))) if far.any() else None
    near = ok & (np.abs(lag(jj)) <= 30)
    out = dict(peak=r4(stat[i]), lag_s=round(lag(i, parabolic(stat, i)), 3),
               runner_up_beyond_0p5s=r4(stat[j]) if j is not None else None,
               runner_up_lag_s=round(lag(j), 2) if j is not None else None,
               n_shifts=int(ok.sum()), lag_range_s=[round(lag(jj[ok][0]), 2), round(lag(jj[ok][-1]), 2)],
               top5=[dict(value=r4(v), lag_s=round(lag(p), 2)) for p, v in top_peaks(stat, 5, 500)])
    if near.any():
        k = int(np.nanargmax(np.where(near, stat, -np.inf)))
        out['best_within_pm30s'] = dict(value=r4(stat[k]), lag_s=round(lag(k), 2))
    k0 = int(round(s_exp - s_lo))
    out['at_lag0'] = r4(stat[k0]) if 0 <= k0 < len(stat) else None
    out['at_fixed_lags'] = {}
    for L in FIXED_LAGS:
        k = int(round(L*FR + s_exp - s_lo))
        out['at_fixed_lags'][str(L)] = r4(stat[k]) if 0 <= k < len(stat) else None
    out['_sub'] = submax(stat, s_lo, s_exp)          # internal: off-match chance level (not written out)
    return out


def null_summary(stat):
    v = stat[np.isfinite(stat)]
    return dict(n_shifts=int(len(v)), max=r4(v.max()) if len(v) else None, _sub=submax(stat))


def grid_job(arg):
    session, rx, reverse, variant = arg
    rows = am_rows()
    g = build_grid(rows, session, rx, variant)
    env, valid = (g['env'][::-1].copy(), g['valid'][::-1].copy()) if reverse else (g['env'], g['valid'])
    eng = Engine(env, valid)
    P = eng.L - WIN + 1
    out = {}
    for k in SEGS:
        info = seg_info(k)
        ek = load_env(k, variant)
        wins = info['wins']
        real = (not reverse) and session == info['session']
        starts = [w['f0'] for w in wins]
        s_lo = -max(starts)
        NS = P - min(starts) - s_lo
        s_exp = (info['t_first'] - g['t_start'])*FR
        acc = {s: [np.zeros(NS), np.zeros(NS, np.int32)] for s in info['sets']}
        k12 = set(info['sets'].get('keyed12', []))
        ring = deque()
        blocks = []
        perwin = []
        for i, w in enumerate(wins):
            u = unit(ek[w['f0']:w['f0'] + WIN])
            e = dict(start_s=w['start_s'], keyed_groups=w['keyed_groups'])
            if u is None:
                e['skipped'] = 'constant keyed window'
                perwin.append(e)
                continue
            c = eng.ncc(u)
            ok = np.isfinite(c)
            j0 = -w['f0'] - s_lo
            cz = np.where(ok, c, 0.0)
            for s, idx in info['sets'].items():
                if i in idx:
                    acc[s][0][j0:j0 + P] += cz
                    acc[s][1][j0:j0 + P] += ok
            if ok.any():
                tops = top_peaks(c, 3, 500)
                e['best'] = r4(tops[0][1])
                e['top3'] = [(int(p), r4(v)) for p, v in tops]
                e['best_rel_s'] = round((tops[0][0] - w['f0'])/FR, 2)      # grid position minus keyed position
                if real:
                    lagp = (np.arange(P) - w['f0'] - s_exp)/FR
                    e['best_lag_s'] = round(float(lagp[tops[0][0]]), 2)
                    e['lag_range_s'] = [round(float(lagp[ok][0]), 2), round(float(lagp[ok][-1]), 2)]
                    near = ok & (np.abs(lagp) <= 30)
                    if near.any():
                        b = int(np.argmax(np.where(near, c, -np.inf)))
                        e['best_within_pm30s'] = r4(c[b])
                    vals = c[ok]
                    for name, (lo, hi) in PROBES.items():
                        m = ok & (lagp >= lo) & (lagp <= hi)
                        if m.any():
                            b = int(np.argmax(np.where(m, c, -np.inf)))
                            width = int(m.sum())
                            nb = len(vals)//width
                            bm = vals[:nb*width].reshape(nb, width).max(axis=1) if nb else np.zeros(0)
                            e[name] = dict(value=r4(c[b]), lag_s=round(float(lagp[b]) + parabolic(c, b)/FR, 3),
                                           p_emp=r4((np.sum(bm >= c[b]) + 1)/(len(bm) + 1)))
                    e['at_fixed_lags'] = {}
                    for L in FIXED_LAGS:
                        p = int(round(w['f0'] + s_exp + L*FR))
                        e['at_fixed_lags'][str(L)] = r4(c[p]) if 0 <= p < P else None
            perwin.append(e)
            if i in k12:
                ring.append((j0, cz, ok, w['start_s']))
                if len(ring) > 4:
                    ring.popleft()
                if len(ring) == 4:
                    lo_j = min(r[0] for r in ring)
                    hi_j = max(r[0] for r in ring) + P
                    bs = np.zeros(hi_j - lo_j)
                    bc = np.zeros(hi_j - lo_j, np.int8)
                    for jr, czr, okr, _ in ring:
                        bs[jr - lo_j:jr - lo_j + P] += czr
                        bc[jr - lo_j:jr - lo_j + P] += okr
                    st = np.where(bc >= 3, bs/np.maximum(bc, 1), -np.inf)
                    b = int(np.argmax(st))
                    blk = dict(first_start_s=ring[0][3], last_start_s=ring[-1][3], max=r4(st[b]),
                               n_shifts=int(np.sum(bc >= 3)))
                    if real:
                        blk['lag_s'] = round((lo_j + b + s_lo - s_exp)/FR, 2)
                    blocks.append(blk)
        sets_out = {}
        for s, (sm, cn) in acc.items():
            n = len(info['sets'][s])
            sets_out[s] = {}
            for rule, frac in (('rule75', MIN_FRAC), ('rule50', 0.5)):
                need = max(1, int(np.ceil(frac*n)))
                stat = np.where(cn >= need, sm/np.maximum(cn, 1), np.nan)
                sets_out[s][rule] = real_summary(stat, s_lo, s_exp) if real else null_summary(stat)
        out[k] = dict(real=real, sets=sets_out, perwin=perwin, blocks4=blocks)
    meta = dict(session=session, rx=rx, reversed=reverse, variant=variant, t_start=g['t_start'], frames=eng.L,
                usable_positions=int((~eng.bad).sum()),
                files=g['files'], valid_seconds=round(float(valid.sum())/FR, 1))
    return (session, rx, reverse, variant), out, meta


# ------------------------------------------------------------------ M3 / M4 assembly

EXCL_S = 60.0


def blocks12(m):
    """Maxima over consecutive runs of 12 sub-blocks, i.e. over 6,000 usable shifts (the registered search has 6,001)."""
    m = np.asarray(m, float)
    nb = len(m)//12
    return m[:nb*12].reshape(nb, 12).max(axis=1)


def emp_p(dist, v):
    return r4((np.sum(np.asarray(dist) >= v) + 1)/(len(dist) + 1)) if v is not None and len(dist) else None


def dist_summary(d, v):
    return dict(n_blocks=int(len(d)), median=r4(np.median(d)), p95=r4(np.percentile(d, 95)), p=emp_p(d, v)) if len(d) else None


def chance(nulls, same_key, summ):
    """Chance levels for one real curve (see the module docstring).
    same_am_reversed: the reversed grid of the same AM (one replicate of the whole curve; blocks of 6,000 shifts
    for the registered search). off_match: the real curve without sub-blocks within EXCL_S of its peak, of the
    tested lags (FIXED_LAGS) and of the registered +-30 s search. null_grids: each of the 12 null grids' maximum
    over all its usable shifts (sensitivity; grids differ in length and chance width)."""
    peak, b30 = summ.get('peak'), summ.get('best_within_pm30s', {}).get('value')
    if peak is None:
        return None
    per = {g: dict(n_shifts=ns['n_shifts'], max=ns['max']) for g, ns in nulls.items()}
    m = [v['max'] for v in per.values() if v['max'] is not None]
    out = dict(null_grids=dict(n=len(m), max_median=r4(np.median(m)), max_max=r4(max(m)),
                               n_at_or_above_real=int(sum(x >= peak for x in m)),
                               total_null_shifts=int(sum(v['n_shifts'] for v in per.values())), per_grid=per))
    sa = nulls[same_key]
    sb = blocks12(sa['_sub']['max'])
    out['same_am_reversed'] = dict(grid=same_key, n_shifts=sa['n_shifts'], max=sa['max'],
                                   pm30s_block_max=dist_summary(sb, b30))
    sub = summ['_sub']
    lo, hi, mx = np.asarray(sub['lag_lo']), np.asarray(sub['lag_hi']), np.asarray(sub['max'])
    excl = np.zeros(len(mx), bool)
    for x in (summ['lag_s'],) + FIXED_LAGS:
        excl |= (hi >= x - EXCL_S) & (lo <= x + EXCL_S)
    excl |= (hi >= -30.0) & (lo <= 30.0)
    keep = mx[~excl]
    ob = blocks12(keep)
    out['off_match_real'] = dict(n_sub_blocks=int(len(keep)), max=r4(keep.max()) if len(keep) else None,
                                 excluded_lags_s=[round(float(summ['lag_s']), 2), *FIXED_LAGS, '[-30, 30]'],
                                 pm30s_block_max=dist_summary(ob, b30))
    return out


def cluster(vals, span=2.0, bounds=False):
    """Largest number of values within one span (s), the median of those values and (optionally) the span."""
    v = np.sort(np.asarray([x for x in vals if x is not None], float))
    best, at, lo = 0, None, None
    for i in range(len(v)):
        n = int(np.searchsorted(v, v[i] + span, side='right') - i)
        if n > best:
            best, at, lo = n, float(np.median(v[i:i + n])), float(v[i])
    return (best, at, lo, None if lo is None else lo + span) if bounds else (best, at)


def largest_cluster(v, span=2.0):
    v = np.sort(v)
    return int((np.searchsorted(v, v + span, side='right') - np.arange(len(v))).max()) if len(v) else 0


def cluster_perm(lags, starts, obs, seed):
    """Permutation null of the largest best-lag cluster: keep each window's best AM position, permute which keyed
    time (tile start) it belongs to."""
    lags, starts = np.asarray(lags, float), np.asarray(starts, float)
    if len(lags) < 3:
        return None
    pos = lags + starts
    rng = np.random.default_rng(seed)
    sims = np.array([largest_cluster(pos - rng.permutation(starts)) for _ in range(N_PERM)])
    return dict(n_perm=N_PERM, median=r4(np.median(sims)), p95=r4(np.percentile(sims, 95)),
                p=r4((np.sum(sims >= obs) + 1)/(N_PERM + 1)))


def stable_runs(ws, key, tol=3.0):
    """Longest run of adjacent tiles (keyed8, 19.2 s apart) whose best lags differ by at most tol s, step to step."""
    ws = sorted(ws, key=lambda w: w['start_s'])
    best, cur = None, []
    for w in ws:
        if cur and abs(w['start_s'] - cur[-1]['start_s'] - 19.2) < 0.05 and abs(w[key] - cur[-1][key]) <= tol:
            cur.append(w)
        else:
            cur = [w]
        if best is None or len(cur) > len(best):
            best = list(cur)
    if not best:
        return dict(length=0)
    return dict(length=len(best), first_start_s=best[0]['start_s'], last_start_s=best[-1]['start_s'],
                lag_median=r4(np.median([w[key] for w in best])), values=[w['best'] for w in best])


def gname(key):
    s, rx, rev = key[:3]
    return f'{s}_{rx}' + ('_reversed' if rev else '')


def m3(infos, G, variant):
    res = {}
    for ki, (k, info) in enumerate(infos.items()):
        sess, rx = info['session'], info['rx']
        orx = 'edo' if rx == 'jl1edu' else 'jl1edu'
        null_keys = [key for key in G if key[3] == variant and (key[2] or key[0] != sess)]
        e = dict(t_first_utc=utc(info['t_first']), n_windows={s: len(v) for s, v in info['sets'].items()}, targets={})
        for ti, (tname, key, rkey) in enumerate((('own', (sess, rx, False, variant), (sess, rx, True, variant)),
                                                 ('other', (sess, orx, False, variant), (sess, orx, True, variant)))):
            r, meta = G[key]
            rr = r[k]
            t = dict(grid=gname(key), sets={})
            for s, rules in rr['sets'].items():
                t['sets'][s] = {}
                for rule, summ in rules.items():
                    nulls = {gname(nk): G[nk][0][k]['sets'][s][rule] for nk in null_keys}
                    ch = chance(nulls, gname(rkey), summ)
                    t['sets'][s][rule] = dict({a: b for a, b in summ.items() if a != '_sub'}, chance=ch)
            # per-window best lag over the whole grid: clusters (time-varying delay), with null clusters
            pw = [w for w in rr['perwin'] if 'best' in w and w['keyed_groups'] >= 8]
            n_cl, at, c_lo, c_hi = cluster([w['best_lag_s'] for w in pw], bounds=True)
            null_cl = [cluster([w['best_rel_s'] for w in G[nk][0][k]['perwin'] if 'best' in w and w['keyed_groups'] >= 8])[0]
                       for nk in null_keys]
            null_runs = [stable_runs([w for w in G[nk][0][k]['perwin'] if 'best' in w and w['keyed_groups'] >= 8],
                                     'best_rel_s')['length'] for nk in null_keys]
            t['per_window_keyed8'] = dict(
                n=len(pw), best_median=r4(np.median([w['best'] for w in pw])) if pw else None,
                largest_best_lag_cluster_2s=n_cl, cluster_lag_s=r4(at),
                cluster_windows=[(w['start_s'], w['best'], w['best_lag_s']) for w in pw
                                 if c_lo is not None and c_lo <= w['best_lag_s'] <= c_hi],
                cluster_permutation_null=cluster_perm([w['best_lag_s'] for w in pw], [w['start_s'] for w in pw], n_cl,
                                                      seed=1000 + 10*ki + ti),
                null_grids_largest_cluster_median=r4(np.median(null_cl)), null_grids_largest_cluster_max=int(max(null_cl)),
                longest_stable_run_3s=stable_runs(pw, 'best_lag_s'),
                null_grids_longest_stable_run_max=int(max(null_runs)),
                null_best_median=r4(np.median([w['best'] for nk in null_keys for w in G[nk][0][k]['perwin']
                                               if 'best' in w and w['keyed_groups'] >= 8])))
            probes = {}
            for name in PROBES:
                xs = [w for w in rr['perwin'] if name in w]
                if xs:
                    probes[name] = dict(n_windows=len(xs), n_p_below_0p01=int(sum(w[name]['p_emp'] < 0.01 for w in xs)),
                                        windows_p_below_0p01=[(w['start_s'], w[name]['value'], w[name]['lag_s'])
                                                              for w in xs if w[name]['p_emp'] < 0.01])
            t['probes'] = probes
            bl = rr['blocks4']
            if bl:
                b = max(bl, key=lambda x: x['max'])
                nb = [max(x['max'] for x in G[nk][0][k]['blocks4']) for nk in null_keys if G[nk][0][k]['blocks4']]
                t['blocks4_keyed12'] = dict(n_blocks=len(bl), best=b,
                                            top3=sorted(bl, key=lambda x: -x['max'])[:3],
                                            null_best_block_median=r4(np.median(nb)), null_best_block_max=r4(max(nb)),
                                            n_null_grids_at_or_above=int(sum(x >= b['max'] for x in nb)), n_null_grids=len(nb))
            if variant == 'raw':
                t['per_window'] = [{a: w[a] for a in ('start_s', 'keyed_groups', 'best', 'best_lag_s', 'best_within_pm30s',
                                                       'lag_range_s', 'at_fixed_lags', *PROBES) if a in w} for w in rr['perwin']]
            else:
                t['per_window_keyed8_start_best_lag_at713.55'] = [
                    (w['start_s'], w['best'], w['best_lag_s'], w.get('at_fixed_lags', {}).get('713.55'))
                    for w in rr['perwin'] if 'best' in w and w['keyed_groups'] >= 8]
            e['targets'][tname] = t
        res[k] = e
    return res


def hit_cluster_max(offsets_by_grid):
    """Largest number of hits on one grid within +-1 s of a hit (a window's top-3 hits on a grid are >= 5 s apart,
    so this counts windows)."""
    best = 0
    for o in offsets_by_grid:
        o = np.sort(o)
        if len(o):
            best = max(best, int((np.searchsorted(o, o + 1.0, side='right') - np.searchsorted(o, o - 1.0, side='left')).max()))
    return best


def m4(infos, G):
    res = {}
    all_real, all_null = [], []
    GR = {key: v for key, v in G.items() if key[3] == 'raw'}
    for ki, (k, info) in enumerate(infos.items()):
        hits, nhits, best_real, best_null = [], [], {}, {}
        for key, (r, meta) in GR.items():
            for w in r[k]['perwin']:
                if 'best' not in w or w['keyed_groups'] < 8:
                    continue
                if key[2]:
                    best_null[w['start_s']] = max(best_null.get(w['start_s'], -1), w['best'])
                    for p, v in w['top3']:
                        nhits.append((w['start_s'], v, gname(key), round(p/FR - w['start_s'], 2)))
                    continue
                best_real[w['start_s']] = max(best_real.get(w['start_s'], -1), w['best'])
                tw = info['t_first'] + w['start_s']
                for p, v in w['top3']:
                    tam = meta['t_start'] + p/FR
                    hits.append((w['start_s'], v, gname(key), round(tam - tw, 2), utc(tam), tam))

        def clusters(hs):
            out = []
            for h in hs:
                grp = [x for x in hs if x[2] == h[2] and abs(x[3] - h[3]) <= 1.0]
                out.append((len({x[0] for x in grp}), h[2], h[3], r4(np.mean([x[1] for x in grp]))))
            out = sorted(set(out), key=lambda c: (-c[0], -c[3], c[1], c[2]))
            uniq = []
            for c in out:
                if all(not (c[1] == u[1] and abs(c[2] - u[2]) <= 1.0) for u in uniq):
                    uniq.append(c)
            return [dict(n_windows=c[0], grid=c[1], offset_s=c[2], mean_corr=c[3]) for c in uniq[:5]]
        # permutation null of the largest hit cluster: keep each window's hits, permute the keyed times
        starts = np.array(sorted({h[0] for h in hits}))
        sidx = {v: i for i, v in enumerate(starts)}
        grids = sorted({h[2] for h in hits})
        by_grid = [(np.array([h[5] for h in hits if h[2] == g]), np.array([sidx[h[0]] for h in hits if h[2] == g]))
                   for g in grids]
        obs = hit_cluster_max([tam - (info['t_first'] + starts[ix]) for tam, ix in by_grid])
        rng = np.random.default_rng(3000 + ki)
        sims = []
        for _ in range(N_PERM):
            perm = starts[rng.permutation(len(starts))]
            sims.append(hit_cluster_max([tam - (info['t_first'] + perm[ix]) for tam, ix in by_grid]))
        sims = np.array(sims)
        br, bn = np.array(list(best_real.values())), np.array(list(best_null.values()))
        all_real.extend(br.tolist())
        all_null.extend(bn.tolist())
        top = sorted(hits, key=lambda h: -h[1])[:5]
        res[k] = dict(n_windows=len(best_real),
                      per_window_best=dict(median=r4(np.median(br)), p95=r4(np.percentile(br, 95)), max=r4(br.max())),
                      null_reversed_per_window_best=dict(median=r4(np.median(bn)), p95=r4(np.percentile(bn, 95)), max=r4(bn.max())),
                      n_windows_above_null_max=int(np.sum(br > bn.max())),
                      top_hits=[dict(window_start_s=h[0], corr=h[1], grid=h[2], offset_s=h[3], am_utc=h[4]) for h in top],
                      largest_clusters=clusters([h[:5] for h in hits]), largest_clusters_null_reversed=clusters(nhits)[:3],
                      largest_cluster_permutation_null=dict(observed=obs, n_perm=N_PERM, median=r4(np.median(sims)),
                                                            p95=r4(np.percentile(sims, 95)), max=int(sims.max()),
                                                            p=r4((np.sum(sims >= obs) + 1)/(N_PERM + 1)),
                                                            note='largest cluster over all real grids; keyed times permuted'))
    q = lambda a: {f'p{p}': r4(np.percentile(a, p)) for p in (50, 90, 95, 99, 100)}
    res['pooled'] = dict(real=q(all_real), null_reversed=q(all_null), n_windows=len(all_real),
                         n_am_positions_per_window=None)
    return res


# ------------------------------------------------------------------ K3 follow-up (post hoc) and AM self-repeat

def k3_followup(infos, G, rows):
    out = {}
    k = 'K3_s2_edo_222046Z'
    for tname, key in (('own_edo', ('s2', 'edo', False, 'raw')), ('other_jl1edu', ('s2', 'jl1edu', False, 'raw'))):
        pw = {w['start_s']: w for w in G[key][0][k]['perwin']}
        info = infos[k]
        sec = [w for w in info['wins'] if w['role'] == 'secondary']
        pri = [w for w in info['wins'] if w['role'] == 'primary']
        at = lambda w, L: pw[w['start_s']].get('at_fixed_lags', {}).get(str(L))
        v1 = [at(w, LAG260) for w in sec]
        v2 = [at(w, LAG260_STEP if w['start_s'] >= STEP_AT_S else LAG260) for w in sec]
        sig = [(w['start_s'], w['lag_-262_to_-258']['value'], w['lag_-262_to_-258']['lag_s']) for w in pw.values()
               if 'lag_-262_to_-258' in w and w['lag_-262_to_-258']['p_emp'] < 0.01]
        before = [x[2] for x in sig if x[0] < STEP_AT_S]
        after = [x[2] for x in sig if x[0] >= STEP_AT_S]
        out[tname] = {
            'registered_secondary_at_-260.39': dict(mean_over_usable=r4(np.mean([v for v in v1 if v is not None])),
                                                    n_usable=sum(v is not None for v in v1), n=len(v1)),
            'registered_secondary_with_step_-260.04_from_450s': dict(
                mean_over_usable=r4(np.mean([v for v in v2 if v is not None])), n_usable=sum(v is not None for v in v2)),
            'registered_primary_at_-260.39': {f'{w["start_s"]:g}': at(w, LAG260) for w in pri},
            'windows_p_below_0p01_in_-262_to_-258': dict(
                n=len(sig), of=sum('lag_-262_to_-258' in w for w in pw.values()), starts_s=[x[0] for x in sig],
                value_range=[r4(min(x[1] for x in sig)), r4(max(x[1] for x in sig))] if sig else None,
                value_median=r4(np.median([x[1] for x in sig])) if sig else None,
                lag_median_before_450s=r4(np.median(before)) if before else None,
                lag_median_from_450s=r4(np.median(after)) if after else None,
                drm_utc_first_last=[utc(info['t_first'] + sig[0][0]), utc(info['t_first'] + sig[-1][0] + 19.2)] if sig else None,
                drm_utc_first_last_window_start=[utc(info['t_first'] + sig[0][0]), utc(info['t_first'] + sig[-1][0])] if sig else None,
                windows=[dict(start_s=x[0], drm_utc=utc(info['t_first'] + x[0]), value=x[1], lag_s=x[2]) for x in sig])}
    # K1's last windows at the same DRM time
    k1 = G[('s2', 'jl1edu', False, 'raw')][0]['K1_s2_jl1edu_220232Z']['perwin']
    t1 = infos['K1_s2_jl1edu_220232Z']['t_first']
    out['K1_windows_from_1050s'] = [dict(start_s=w['start_s'], drm_utc=utc(t1 + w['start_s']),
                                         **{n: w.get(n) for n in ('lag_-262_to_-258',)})
                                    for w in k1 if w['start_s'] >= 1050 and 'best' in w]
    # the AM's own repeat: s2 Edogawa AM windows across the matched stretch, slid over the s2 AM of both receivers
    ge, gj = build_grid(rows, 's2', 'edo'), build_grid(rows, 's2', 'jl1edu')
    t_lo = infos[k]['t_first'] + 30.0 + LAG260
    t_hi = infos[k]['t_first'] + 586.8 + LAG260
    rep = {}
    for dst, g in (('edo', ge), ('jl1edu', gj)):
        eng = Engine(g['env'], g['valid'])
        bl, wl = [], []
        for t in np.arange(t_lo, t_hi - 19.2 + 1e-6, 19.2):
            p = int(round((t - ge['t_start'])*FR))
            if not ge['valid'][p:p + WIN].all():
                continue
            c = eng.ncc(unit(ge['env'][p:p + WIN]))
            lagp = (np.arange(len(c)) + (g['t_start'] - ge['t_start'])*FR - p)/FR
            if dst == 'edo':
                c[np.abs(lagp) <= 30] = np.nan
            i = int(np.nanargmax(c))
            bl.append((round(float(lagp[i]), 2), r4(c[i])))
            m = np.abs(lagp - SELF_REPEAT_LAG) <= 0.05
            at = r4(np.nanmax(c[m])) if np.isfinite(c[m]).any() else None
            wl.append(dict(am_utc=utc(t), best_lag_s=round(float(lagp[i]), 2), best=r4(c[i]), at_self_repeat_lag=at,
                           carrier_re_other_db_now_edogawa=(carrier_at(rows, 's2', 'edo', t, t + 19.2) or {}).get('min_re_other_db'),
                           carrier_re_other_db_earlier=(carrier_at(rows, 's2', dst, t + SELF_REPEAT_LAG,
                                                                   t + SELF_REPEAT_LAG + 19.2) or {}).get('min_re_other_db')))
        n, at = cluster([x[0] for x in bl])
        hit = [w for w in wl if at is not None and abs(w['best_lag_s'] - at) <= 1.0]
        rep[f'edo_to_{dst}'] = dict(n_windows=len(bl), largest_best_lag_cluster_2s=n, cluster_lag_s=r4(at),
                                    am_utc_span=[utc(t_lo), utc(t_hi)],
                                    first_last_window_in_cluster_am_utc=[hit[0]['am_utc'], hit[-1]['am_utc']] if hit else None,
                                    windows=wl)
    out['am_self_repeat'] = rep
    # render fidelity on K3's item (fixed lags with the step; tiles keyed8 from 30.0 s to 567.6 s), for a power estimate
    pe = {w['start_s']: w for w in G[('s2', 'edo', False, 'raw')][0][k]['perwin']}
    pj = {w['start_s']: w for w in G[('s2', 'jl1edu', False, 'raw')][0][k]['perwin']}
    de, dj, je, trip = [], [], [], []
    for w in infos[k]['wins']:
        if w['keyed_groups'] < 8 or not 30.0 <= w['start_s'] <= 567.6:
            continue
        L = LAG260 if w['start_s'] < STEP_AT_S else LAG260_STEP
        a = pe.get(w['start_s'], {}).get('at_fixed_lags', {}).get(str(L))
        b = pj.get(w['start_s'], {}).get('at_fixed_lags', {}).get(str(L))
        t = infos[k]['t_first'] + w['start_s'] + L
        qe, qj = int(round((t - ge['t_start'])*FR)), int(round((t - gj['t_start'])*FR))
        c = None
        if 0 <= qj and qj + WIN <= len(gj['env']) and gj['valid'][qj:qj + WIN].all() and ge['valid'][qe:qe + WIN].all():
            c = float(unit(gj['env'][qj:qj + WIN]) @ unit(ge['env'][qe:qe + WIN]))
        if a is not None:
            de.append(a)
        if b is not None:
            dj.append(b)
        if c is not None:
            je.append(c)
        if a is not None and b is not None and c is not None:
            trip.append((a, b, c))
    tr = np.array(trip)
    md = np.median(tr, axis=0) if len(tr) else None
    out['render_fidelity_on_item'] = dict(
        tiles='keyed8 tiles starting 30.0-567.6 s, L = -260.39 s before 450 s and -260.04 s after (post hoc)',
        drm_vs_edogawa_am=dict(n=len(de), median=r4(np.median(de))), drm_vs_jl1edu_am=dict(n=len(dj), median=r4(np.median(dj))),
        jl1edu_vs_edogawa_am=dict(n=len(je), median=r4(np.median(je))),
        tiles_with_all_three=dict(n=len(tr), medians=[r4(x) for x in md] if md is not None else None,
                                  render_vs_programme_estimate=r4(np.sqrt(md[0]*md[1]/md[2])) if md is not None and md[2] > 0 else None),
        model='if both AM receptions and the render each correlate with the clean programme envelope independently, '
              'r(render, programme) = sqrt(r(DRM, AM_E) * r(DRM, AM_J) / r(AM_J, AM_E))')
    return out


def carrier_at(rows, session, rx, t_a, t_b):
    for r in rows:
        if r['session'] == session and r['rx'] == rx and r['t0'] <= t_a and t_b <= r['t0'] + r['seconds']:
            return overlap_blocks(r, t_a - r['t0'], t_b - r['t0'])
    return None


def am_proxy(rows, infos, variant):
    """Power check at s4 quality: JL1EDU AM windows at K4's tile times stand in for a render that carries the AM
    programme, and go through the same whole-grid common-shift scan against the Edogawa s4 AM grid."""
    gj, ge = build_grid(rows, 's4', 'jl1edu', variant), build_grid(rows, 's4', 'edo', variant)
    eng = Engine(ge['env'], ge['valid'])
    P = eng.L - WIN + 1
    info = infos['K4_s4_jl1edu_102501Z']
    out = {}
    for sname in ('registered_secondary', 'keyed12'):
        us, offs = [], []
        for i in info['sets'][sname]:
            t = info['t_first'] + info['wins'][i]['start_s']
            q = int(round((t - gj['t_start'])*FR))
            if q < 0 or q + WIN > len(gj['env']) or not gj['valid'][q:q + WIN].all():
                continue
            u = unit(gj['env'][q:q + WIN])
            if u is not None:
                us.append(u)
                offs.append(int(round((t - ge['t_start'])*FR)))
        s_lo = -max(offs)
        NS = P - min(offs) - s_lo
        sm, cn = np.zeros(NS), np.zeros(NS, np.int32)
        for u, o in zip(us, offs):
            c = eng.ncc(u)
            ok = np.isfinite(c)
            sm[-o - s_lo:-o - s_lo + P] += np.where(ok, c, 0.0)
            cn[-o - s_lo:-o - s_lo + P] += ok
        stat = np.where(cn >= np.ceil(MIN_FRAC*len(us)), sm/np.maximum(cn, 1), np.nan)
        i = int(np.nanargmax(stat))
        far = np.isfinite(stat) & (np.abs(np.arange(NS) - i) > 500)
        j = int(np.nanargmax(np.where(far, stat, -np.inf)))
        out[sname] = dict(n_windows=len(us), peak=r4(stat[i]), lag_s=round((s_lo + i)/FR, 2),
                          best_beyond_5s=r4(stat[j]), best_beyond_5s_lag_s=round((s_lo + j)/FR, 2),
                          n_shifts=int(np.isfinite(stat).sum()))
    return out


# ------------------------------------------------------------------ M5: content descriptors

FQ = np.fft.rfftfreq(WIN, 1/FR)
HANN = np.hanning(WIN)


def descriptors(e):
    p95 = np.percentile(e, 95)
    s = np.abs(np.fft.rfft((e - e.mean())*HANN))**2
    tot = s[(FQ >= 0.5) & (FQ <= 20)].sum()
    return dict(pause_frac=r4(np.mean(e < p95 - 1.0)),            # 1.0 in log10 amplitude = 20 dB
                mod_share_2_8=r4(s[(FQ >= 2) & (FQ <= 8)].sum()/tot) if tot > 0 else None,
                range_p95_p10_db=r4(20*(p95 - np.percentile(e, 10))))


def rho(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 5 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return None
    return r4(spearmanr(a, b)[0])


def auc(pos, neg):
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if not len(pos) or not len(neg):
        return None
    return r4(((pos[:, None] > neg[None, :]).sum() + 0.5*(pos[:, None] == neg[None, :]).sum())/(len(pos)*len(neg)))


def circ_p(labs, vals):
    """Two-sided p of an AUC by circular shifts of the descriptor sequence against the label sequence."""
    lab = np.array([l == 'speech' for l in labs])
    val = np.asarray(vals, float)
    n = len(lab)
    if n < 4 or lab.all() or not lab.any():
        return None
    a = lambda v: abs(auc(v[lab], v[~lab]) - 0.5)
    obs = a(val)
    sims = np.array([a(np.roll(val, k)) for k in range(1, n)])
    return r4((np.sum(sims >= obs - 1e-9) + 1)/n)


def m5(infos, rows):
    grids = {(s, rx): build_grid(rows, s, rx) for s in ('s2', 's4') for rx in ('jl1edu', 'edo')}
    per = {}
    for k, info in infos.items():
        ek = np.load(env_path(k))
        orx = 'edo' if info['rx'] == 'jl1edu' else 'jl1edu'
        lst = []
        for w in info['tiles']:
            f0 = int(round(w['start_s']*FR))
            d = dict(start_s=w['start_s'], keyed_groups=w['keyed_groups'], speech_types=w['speech_types'],
                     codec=codec_label(w), keyed=descriptors(ek[f0:f0 + WIN]),
                     keyed_silent_frac=r4(np.mean(ek[f0:f0 + WIN] < -5.9)))
            lags = {'L0': 0.0}
            if info['session'] == 's2':
                lags['L-260.39'] = LAG260
            else:
                lags['L713.55'] = LAG713
            for tname, g in (('own', grids[(info['session'], info['rx'])]), ('other', grids[(info['session'], orx)])):
                for ln, L in lags.items():
                    p = int(round((info['t_first'] + w['start_s'] + L - g['t_start'])*FR))
                    if 0 <= p and p + WIN <= len(g['env']) and g['valid'][p:p + WIN].all():
                        d[f'am_{tname}_{ln}'] = descriptors(g['env'][p:p + WIN])
            lst.append(d)
        per[k] = lst
    lab = [d for v in per.values() for d in v if d['keyed_groups'] >= 12 and d['codec'] in ('speech', 'non-speech')]
    cal = {}
    for desc in ('mod_share_2_8', 'pause_frac'):
        sp = [d['keyed'][desc] for d in lab if d['codec'] == 'speech']
        ns = [d['keyed'][desc] for d in lab if d['codec'] == 'non-speech']
        cal[desc] = dict(n_speech=len(sp), n_non_speech=len(ns), keyed_median_speech=r4(np.median(sp)),
                         keyed_median_non_speech=r4(np.median(ns)), auc=auc(sp, ns),
                         midpoint=r4((np.median(sp) + np.median(ns))/2))
    T = cal['mod_share_2_8']['midpoint']
    cls = lambda x: None if x is None or x['mod_share_2_8'] is None else ('speech' if x['mod_share_2_8'] > T else 'non-speech')
    lab_ids = {id(d) for d in lab}
    comp = {k: dict(speech=sum(d['codec'] == 'speech' for d in per[k] if id(d) in lab_ids),
                    non_speech=sum(d['codec'] == 'non-speech' for d in per[k] if id(d) in lab_ids)) for k in per}
    lab2 = [d for k in per if infos[k]['session'] == 's2' for d in per[k] if id(d) in lab_ids]
    cal['composition_by_render'] = comp
    cal['auc_s2_only'] = {desc: auc([d['keyed'][desc] for d in lab2 if d['codec'] == 'speech'],
                                    [d['keyed'][desc] for d in lab2 if d['codec'] == 'non-speech'])
                          for desc in ('mod_share_2_8', 'pause_frac')}
    cal['note'] = ('the codec modes are sent in the clear and any decode honours them, so these AUCs show that the '
                   'audio follows the signalled modes, not that its content is the broadcast content')
    out = dict(rule=f'speech-like iff 2-8 Hz share of 0.5-20 Hz envelope modulation power > {T} (midpoint of the keyed '
                    'speech-coded and non-speech-coded medians, tiles with >= 12 keyed groups, all five renders)',
               calibration_on_keyed=cal, segments={})
    for k, lst in per.items():
        info = infos[k]
        rep = info['report']
        ts, sl = rep['timeline_slots'], rep['slots']
        keyed_slots = sl['exact_role0_words'] + sl['role1_partial_fill_words']
        received = keyed_slots + sl['received_unkeyed_or_hidden_role_words']
        ek = np.load(env_path(k))
        report = dict(timeline_s=rep['timeline_seconds'], groups_with_data_frac=r4(rep['groups_with_data']/info['timeline_groups']),
                      accepted_key_groups_frac=r4(rep['keys']['accepted']/info['timeline_groups']),
                      keyed_slots_frac=r4(keyed_slots/ts), exact_role0_frac=r4(sl['exact_role0_words']/ts),
                      role1_fill_frac=r4(sl['role1_partial_fill_words']/ts), received_slots_frac=r4(received/ts),
                      erased_or_concealed_frac=r4(rep['erased_slots']/ts),
                      keyed_plus_erased_equals_timeline=bool(keyed_slots + rep['erased_slots'] == ts),
                      audio_share_of_received_slots=r4(keyed_slots/received),
                      silent_frame_frac=r4(np.mean(ek < -5.9)))
        seg = dict(report=report, codec_counts={c: sum(d['codec'] == c for d in lst) for c in ('speech', 'mixed', 'non-speech', None)})
        g12 = [d for d in lst if d['keyed_groups'] >= 12 and d['codec'] in ('speech', 'non-speech')]
        seg['keyed_auc_vs_codec'] = {desc: auc([d['keyed'][desc] for d in g12 if d['codec'] == 'speech'],
                                               [d['keyed'][desc] for d in g12 if d['codec'] == 'non-speech'])
                                     for desc in ('mod_share_2_8', 'pause_frac')}
        for col in [c for c in ('am_own_L0', 'am_other_L0', 'am_own_L-260.39', 'am_other_L-260.39',
                                'am_own_L713.55', 'am_other_L713.55') if any(c in d for d in lst)]:
            x = [d for d in g12 if col in d]
            k8 = [d for d in lst if d['keyed_groups'] >= 8 and col in d]
            labs = [d['codec'] for d in x]
            n_sp = sum(l == 'speech' for l in labs)
            seg[col] = dict(
                n_labelled=len(x), n_speech_coded=n_sp, n_non_speech_coded=len(x) - n_sp,
                n_codec_runs=int(1 + sum(a != b for a, b in zip(labs, labs[1:]))) if labs else 0,
                am_speech_like=int(sum(cls(d[col]) == 'speech' for d in x)),
                constant_call_agreement=r4(max(n_sp, len(x) - n_sp)/len(x)) if x else None,
                am_auc_mod_circular_shift_p=circ_p(labs, [d[col]['mod_share_2_8'] for d in x]),
                agree_am_class_vs_codec=r4(np.mean([cls(d[col]) == d['codec'] for d in x])) if x else None,
                n_agree=int(sum(cls(d[col]) == d['codec'] for d in x)),
                am_auc_vs_codec={desc: auc([d[col][desc] for d in x if d['codec'] == 'speech'],
                                           [d[col][desc] for d in x if d['codec'] == 'non-speech'])
                                 for desc in ('mod_share_2_8', 'pause_frac')},
                am_median=dict(mod_share_2_8=r4(np.median([d[col]['mod_share_2_8'] for d in k8])) if k8 else None,
                               pause_frac=r4(np.median([d[col]['pause_frac'] for d in k8])) if k8 else None,
                               range_p95_p10_db=r4(np.median([d[col]['range_p95_p10_db'] for d in k8])) if k8 else None),
                spearman_am_vs_keyed_keyed8={desc: rho([d[col][desc] for d in k8], [d['keyed'][desc] for d in k8])
                                             for desc in ('mod_share_2_8', 'pause_frac')},
                n_keyed8=len(k8),
                class_sequence=''.join('.' if col not in d else {'speech': 'S', 'non-speech': 'M', None: '?'}[cls(d[col])] for d in lst))
        seg['codec_sequence'] = ''.join({'speech': 'S', 'non-speech': 'M', 'mixed': 'x', None: '.'}[d['codec']] for d in lst)
        seg['keyed_class_sequence'] = ''.join({'speech': 'S', 'non-speech': 'M', None: '?'}[cls(d['keyed'])]
                                              if d['keyed_groups'] >= 8 else '.' for d in lst)
        k8 = [d for d in lst if d['keyed_groups'] >= 8]
        seg['keyed_median_keyed8'] = dict(mod_share_2_8=r4(np.median([d['keyed']['mod_share_2_8'] for d in k8])),
                                          pause_frac=r4(np.median([d['keyed']['pause_frac'] for d in k8])),
                                          range_p95_p10_db=r4(np.median([d['keyed']['range_p95_p10_db'] for d in k8])))
        seg['windows'] = lst
        out['segments'][k] = seg
    return out


# ------------------------------------------------------------------ main

def clock_bounds(infos):
    """The bound of counter_centre.py on t(first_counter), from each render's 6140 kHz JSON receipt: the keyed
    timeline must fit inside the recording, t0 - 1.2 s <= t_first <= t0 + sample_seconds + 1.2 s - timeline."""
    out = {}
    for k, info in infos.items():
        src = json.loads((keyed_dir(k)/'rx'/'report.json').read_text())['source']
        rec = CAP/f'raw-{info["session"]}'/(Path(src).name + '.json')
        r = json.loads(rec.read_text())
        smp, ns = r['first_timestamp_sample_and_unix_ns']
        t0 = ns/1e9 - smp/48000
        lo = t0 - GROUP_S
        hi = t0 + r['sample_seconds'] + GROUP_S - info['report']['timeline_seconds']
        out[k] = dict(receipt=str(rec.relative_to(ROOT)), sample_seconds=r['sample_seconds'],
                      timeline_seconds=info['report']['timeline_seconds'], allowed_width_s=round(hi - lo, 2),
                      t_first_minus_lower_s=round(info['t_first'] - lo, 2), upper_minus_t_first_s=round(hi - info['t_first'], 2))
    return out


def power_estimate(res):
    """Model-based per-window match expected in s4 if the DRM carried the AM programme (see render_fidelity_on_item)."""
    f = res['K3_followup_post_hoc']['render_fidelity_on_item']['tiles_with_all_three']
    m1 = [r for r in res['M1'] if r['session'] == 's4' and r['jl1edu'] == '20261204T102501Z'][0]
    am_am = m1['per_window_at_common_lag']['median']
    rr = f['render_vs_programme_estimate']
    return dict(render_vs_programme=rr, s4_am_vs_am_per_window_median=am_am,
                expected_per_window_drm_vs_am=r4(rr*np.sqrt(am_am)) if rr and am_am > 0 else None,
                pessimistic_linear=r4(f['medians'][0]*am_am/f['medians'][2]) if f['medians'] else None,
                note='model-based: r(render, AM) = r(render, programme) * r(AM, programme), with '
                     'r(AM, programme) = sqrt(r(AM_J, AM_E)); pessimistic: K3 DRM-vs-AM median scaled by the ratio '
                     'of the s4 to the K3-time AM-vs-AM agreement')


def main():
    try:
        os.nice(19)
    except OSError:
        pass
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    log = []

    def note(*a):
        line = ' '.join(str(x) for x in a)
        log.append(line)
        print(line, flush=True)
    res = dict(description='Reference-check diagnosis, reconciled canonical numbers (descriptive; decides nothing). '
                           'See README.md and the docstring of refdiag.py.',
               versions=dict(python=sys.version.split()[0], numpy=np.__version__, scipy=scipy.__version__,
                             soundfile=sf.__version__))
    res['M0'] = m0()
    note('M0', json.dumps(res['M0']))
    if not res['M0']['all_reproduced']:
        save('results_partial.json', res)
        raise SystemExit('M0 does not reproduce the registered peaks: stop')
    rows = am_rows()
    build_envelopes(rows)
    infos = {k: seg_info(k) for k in SEGS}
    res['inputs'] = dict(
        am_files=[{a: r[a] for a in ('name', 'seconds', 't0_source', 'kcbs_line_hz', 'min_over_median_db', 'min_re_other_db',
                                     'max_abs_timestamp_jump_ns', 'net_drift_first_to_last_ms', 'drift_span_s') if a in r}
                  | dict(t0_utc=utc(r['t0'])) for r in rows],
        keyed={k: dict(dir=i['dir'], first_counter=i['first_counter'], t_first_utc=utc(i['t_first']),
                       selection_source=i['selection_source'], n_tiles=len(i['tiles']),
                       n_windows={s: len(v) for s, v in i['sets'].items()}, centre_s=i.get('centre'),
                       groups_with_data=i['report']['groups_with_data'], complete_groups=i['report']['complete_groups'],
                       accepted_key_groups=i['report']['keys']['accepted'],
                       presence_groups_native_runs=int(i['presence'].sum()) if 'presence' in i else None,
                       presence_source='rx/native-text.json native_runs (complete groups)' if 'presence' in i else None)
               for k, i in infos.items()},
        counter_clock_bounds=clock_bounds(infos))
    res['checks'] = dict(fft_vs_direct=fft_check(infos))
    note('inputs', round(time.time() - t0, 1))
    res['M1'] = m1(rows)
    slow = [(m['slow']['share_below_1hz_median_jl1edu'] + m['slow']['share_below_1hz_median_edogawa'])/2 for m in res['M1']]
    res['M1_summary'] = dict(
        n_pairs=len(res['M1']),
        spearman_slow_share_vs_lag0_raw=r4(spearmanr(slow, [m['lag0_raw']['per_window_median'] for m in res['M1']])[0]),
        spearman_slow_share_vs_lag0_hp1=r4(spearmanr(slow, [m['lag0_hp1']['per_window_median'] for m in res['M1']])[0]),
        n_pairs_hp1_all_windows_above_null_p95=int(sum(m['lag0_hp1']['frac_above_null_p95'] == 1.0 for m in res['M1'])),
        hp1_frac_above_null_p95_min=r4(min(m['lag0_hp1']['frac_above_null_p95'] for m in res['M1'])),
        common_shift_lag_ms_range_lag0_pairs=[r4(1e3*min(m['common_shift']['lag_s'] for m in res['M1'] if abs(m['common_shift']['lag_s']) < 0.5)),
                                              r4(1e3*max(m['common_shift']['lag_s'] for m in res['M1'] if abs(m['common_shift']['lag_s']) < 0.5))],
        n_pairs_peak_at_lag0=int(sum(abs(m['common_shift']['lag_s']) < 0.5 for m in res['M1'])))
    note('M1', round(time.time() - t0, 1))
    res['M2'] = m2(infos)
    note('M2', round(time.time() - t0, 1))
    jobs = [(s, rx, rev, v) for v in VARIANTS for (s, rx) in GRIDS for rev in (False, True)]
    G = {}
    with ProcessPoolExecutor(WORKERS) as pool:
        for key, r, meta in pool.map(grid_job, jobs):
            G[key] = (r, meta)
            note('grid', key, round(time.time() - t0, 1))
    res['grids'] = {gname(k): dict(t_start_utc=utc(m['t_start']), t_end_utc=utc(m['t_start'] + m['frames']/FR),
                                   frames=m['frames'], valid_seconds=m['valid_seconds'],
                                   files=[f[0] for f in m['files']]) for k, (_, m) in G.items() if not k[2] and k[3] == 'raw'}
    res['M3'] = m3(infos, G, 'raw')
    res['M3_hp1_post_hoc'] = m3(infos, G, 'hp1')
    res['M4'] = m4(infos, G)
    res['M4']['pooled']['n_am_positions_per_window'] = int(sum(m['usable_positions'] for k, (_, m) in G.items()
                                                              if not k[2] and k[3] == 'raw'))
    res['K3_followup_post_hoc'] = k3_followup(infos, G, rows)
    note('M3/M4', round(time.time() - t0, 1))
    res['power_s4'] = dict(am_proxy={v: am_proxy(rows, infos, v) for v in VARIANTS}, model=power_estimate(res))
    res['M5'] = m5(infos, rows)
    save('results.json', res)
    RESULTS.write_text(json.dumps(res, indent=1) + '\n')
    note('done', round(time.time() - t0, 1), 's wall')
    (OUT/'run.log').write_text('\n'.join(log) + '\n')


if __name__ == '__main__':
    main()
