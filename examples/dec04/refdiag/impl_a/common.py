"""Shared helpers for the reference-check diagnosis (implementation A).

Descriptive development analysis of sessions 2-4 (and session 1 AM) after the capture test ended.
Reads only eval outputs (am-*.wav/json, keyed-*/keyed.wav, keyed-*/report.json, selection via the
registered select()), and the 6100 kHz JSON receipts for timing. Never opens raw I/Q recordings.

Time base: "station time" = the receivers' packet timestamps (unix seconds). For an AM file, sample 0 is
at t0 = first_timestamp_unix_ns/1e9 - first_timestamp_sample/48000 from its receipt (the same quantity
score_capture.station_t0 reads from the .timing.csv). For a keyed render, sample 0 is at the counter
clock t(first_counter) = T_REF + (first_counter - C_REF)*1.2 s (amend2/counter_centre.py). Envelope
frame k (10 ms) of a file starting at t0 is placed at t0 + k*0.01 s, exactly as score_capture's
coarse_offset pairs keyed index i with AM index i + shift.
"""
from concurrent.futures import ProcessPoolExecutor
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys

import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT/'examples'/'dec03'/'capture'))
sys.path.insert(0, str(ROOT/'examples'/'dec03'/'capture'/'amend2'))
from score_capture import log_envelope, select  # noqa: E402
from counter_centre import C_REF, T_REF, GROUP_S  # noqa: E402

CAP = ROOT/'work'/'cap-dec03'
S1 = ROOT/'work'/'amend2-dryrun-s1e'
OUT = ROOT/'work'/'refdiag'/'a'
ENV = OUT/'env'
WIN = 1920            # 19.2 s windows in 10 ms frames (score_capture's 16-group passage)
FR = 100              # frames per second

EVAL_DIRS = {
    ('s2', 'jl1edu'): 'eval-s2', ('s2', 'edo'): 'eval-s2-edo',
    ('s3', 'jl1edu'): 'eval-s3', ('s3', 'edo'): 'eval-s3-edo',
    ('s4', 'jl1edu'): 'eval-s4', ('s4', 'edo'): 'eval-s4-edo',
}
KEYED = {
    's2_jl1edu_220232Z': dict(session='s2', rx='jl1edu', dir='eval-s2', stamp='20261203T220232Z'),
    's2_edo_220040Z': dict(session='s2', rx='edo', dir='eval-s2-edo', stamp='20261203T220040Z'),
    's2_edo_222046Z': dict(session='s2', rx='edo', dir='eval-s2-edo', stamp='20261203T222046Z'),
    's4_jl1edu_102501Z': dict(session='s4', rx='jl1edu', dir='eval-s4', stamp='20261204T102501Z'),
    's4_edo_102501Z': dict(session='s4', rx='edo', dir='eval-s4-edo', stamp='20261204T102501Z'),
}
# the three registered runs that failed the reference check
FAILED = {
    's2_edo_222046Z': 'eval-s2-edo', 's4_jl1edu_102501Z': 'eval-s4', 's4_edo_102501Z': 'eval-s4-edo',
}


def stamp_unix(stamp):
    return dt.datetime.strptime(stamp, '%Y%m%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc).timestamp()


def utc(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-4] + 'Z'


def am_files():
    """Every AM output of sessions 1-4 with its timing and carrier screen figures."""
    rows = []
    for (session, rx), d in EVAL_DIRS.items():
        for f in sorted((CAP/d).glob('am-*.json')):
            rows.append(_am_row(session, rx, f, receipt=True))
    for f in sorted(S1.glob('am-*.json')):
        rows.append(_am_row('s1', 'jl1edu', f, receipt=False))
    return rows


def _am_row(session, rx, f, receipt):
    j = json.loads(f.read_text())
    src = j['source']
    row = dict(session=session, rx=rx, json=str(f.relative_to(ROOT)), wav=str(f.with_suffix('.wav').relative_to(ROOT)),
               source=os.path.basename(src), seconds=j['seconds'], kcbs_line_hz=j['kcbs_line_hz'],
               kcbs_min_block_over_median_db=j['kcbs_min_block_over_median_db'],
               kcbs_min_block_re_other_db=j['kcbs_min_block_re_other_db'],
               blocks=[(b['first_s'], b['seconds'], b['over_median'], b['re_other']) for b in j['blocks']])
    if receipt:
        r = json.loads((ROOT/(src + '.json')).read_text())
        s, ns = r['first_timestamp_sample_and_unix_ns']
        row['t0'] = ns/1e9 - s/48000
        row['t0_source'] = 'receipt first_timestamp_sample_and_unix_ns'
        row['started_utc'] = r['started_utc']
    else:
        # session 1: receipts are not among the allowed inputs; use the file-name stamp (about +-2 s)
        m = re.search(r'(\d{8}T\d{6}Z)', os.path.basename(src))
        row['t0'] = stamp_unix(m.group(1))
        row['t0_source'] = 'file-name stamp (approximate, +-2 s)'
    row['name'] = f'{session}_{rx}_' + re.search(r'am-(\d{8}T\d{6}Z)', f.name).group(1)
    return row


def keyed_info(key):
    k = KEYED[key]
    kd = CAP/k['dir']/f'keyed-{k["stamp"]}'
    rep = json.loads((kd/'report.json').read_text())
    t_first = T_REF + (rep['first_counter'] - C_REF)*GROUP_S
    return dict(k, key=key, keyed_dir=str(kd.relative_to(ROOT)), path=kd, first_counter=rep['first_counter'],
                t_first=t_first, report=rep)


def _env_job(args):
    path, rate, out = args
    if Path(out).exists():
        return out
    x, r = sf.read(path)
    assert r == rate, (path, r)
    if x.ndim > 1:
        x = x[:, 0]
    e = log_envelope(x, rate)
    np.save(out, e.astype(np.float64))
    return out


def build_envelopes(workers=2):
    ENV.mkdir(parents=True, exist_ok=True)
    jobs = []
    for row in am_files():
        jobs.append((str(ROOT/row['wav']), 12000, str(ENV/f'{row["name"]}.npy')))
    for key in KEYED:
        info = keyed_info(key)
        jobs.append((str(info['path']/'keyed.wav'), 32000, str(ENV/f'keyed_{key}.npy')))
    with ProcessPoolExecutor(workers) as pool:
        list(pool.map(_env_job, jobs))


def am_env(row):
    return np.load(ENV/f'{row["name"]}.npy')


def keyed_env(key):
    return np.load(ENV/f'keyed_{key}.npy')


def session_grid(rows, session, rx):
    """Concatenate one receiver's AM envelopes of one session on a 10 ms station-time grid.
    Returns grid start time, envelope (0 where no data) and validity mask, plus per-frame carrier
    block figures (over_median, re_other) and the file index."""
    sel = [r for r in rows if r['session'] == session and r['rx'] == rx]
    t_start = min(r['t0'] for r in sel)
    t_end = max(r['t0'] + r['seconds'] for r in sel)
    n = int(np.ceil((t_end - t_start)*FR)) + 2
    env = np.zeros(n)
    valid = np.zeros(n, bool)
    om = np.full(n, np.nan)
    ro = np.full(n, np.nan)
    fidx = np.full(n, -1, int)
    for i, r in enumerate(sorted(sel, key=lambda r: r['t0'])):
        e = am_env(r)
        p = int(round((r['t0'] - t_start)*FR))
        seg = slice(p, p + len(e))
        free = ~valid[seg]          # earlier file wins where files overlap
        env[seg][free] = e[free]
        valid[seg] |= True
        for first, secs, over, reo in r['blocks']:
            a, b = p + first*FR, min(p + len(e), p + (first + secs)*FR)
            om[a:b] = np.where(free[a - p:b - p], over, om[a:b])
            ro[a:b] = np.where(free[a - p:b - p], reo, ro[a:b])
        fidx[seg][free] = rows.index(r)
    return dict(t_start=t_start, env=env, valid=valid, over_median=om, re_other=ro, file_index=fidx,
                files=[r['name'] for r in sel])


def unit(w):
    w = w - w.mean()
    return w/(np.linalg.norm(w) + 1e-12)


def ncc_all(w, x, valid=None):
    """Normalised correlation of unit window w (zero mean, unit norm) with every full-length segment of x,
    as score_capture: (w . seg)/||seg - mean(seg)||. NaN where the segment touches invalid frames."""
    m = len(w)
    x = np.asarray(x, float)
    if valid is None:
        valid = np.ones(len(x), bool)
    if len(x) < m:
        return np.zeros(0)
    mu = x[valid].mean() if valid.any() else 0.0
    xc = np.where(valid, x - mu, 0.0)
    num = fftconvolve(xc, w[::-1], mode='valid')
    c1 = np.concatenate([[0.0], np.cumsum(xc)])
    c2 = np.concatenate([[0.0], np.cumsum(xc*xc)])
    cv = np.concatenate([[0], np.cumsum(~valid)])
    s1 = c1[m:] - c1[:-m]
    s2 = c2[m:] - c2[:-m]
    bad = (cv[m:] - cv[:-m]) > 0
    var = np.maximum(s2 - s1*s1/m, 0.0)
    out = num/(np.sqrt(var) + 1e-12)
    # a (numerically) constant segment: score_capture gives w.(seg - mean) = 0 there; the FFT numerator only
    # holds round-off, so set 0 (digital silence in a keyed render lasts up to 32 s)
    out[var < 1e-6*m] = 0.0
    out[bad] = np.nan
    return out


def common_shift_stat(ew, starts, x, valid, s_lo, s_hi, min_frac=0.5):
    """Registered statistic generalised to masked grids: for each shift s in [s_lo, s_hi] (frames), the
    mean over windows (keyed frames starts[i]..+WIN) of the window correlation with x[starts[i]+s ...].
    Windows that land on invalid frames at a shift are excluded at that shift; shifts where fewer than
    min_frac of the windows are usable are NaN. Returns shifts, mean, count, per-window matrix."""
    shifts = np.arange(s_lo, s_hi + 1)
    mat = np.full((len(starts), len(shifts)), np.nan)
    for i, p in enumerate(starts):
        w = unit(ew[p:p + WIN])
        c = ncc_all(w, x, valid)
        pos = p + shifts
        ok = (pos >= 0) & (pos < len(c))
        mat[i, ok] = c[pos[ok]]
    cnt = np.sum(~np.isnan(mat), axis=0)
    mean = np.full(len(shifts), np.nan)
    ok = cnt >= 1
    mean[ok] = np.nanmean(mat[:, ok], axis=0)
    mean[cnt < max(1, int(np.ceil(min_frac*len(starts))))] = np.nan
    return shifts, mean, cnt, mat


def peak_summary(shifts, stat, ref_shift=0, exclude=50):
    """Best value, its shift relative to ref_shift (s), and the best value more than `exclude` frames away."""
    ok = ~np.isnan(stat)
    if not ok.any():
        return None
    i = int(np.nanargmax(stat))
    far = ok & (np.abs(shifts - shifts[i]) > exclude)
    j = int(np.nanargmax(np.where(far, stat, -np.inf))) if far.any() else None
    return dict(peak=float(stat[i]), lag_s=float((shifts[i] - ref_shift)/FR),
                runner_up=None if j is None else float(stat[j]),
                runner_up_lag_s=None if j is None else float((shifts[j] - ref_shift)/FR),
                n_shifts=int(ok.sum()))


def q(a, qs=(0, 25, 50, 75, 100)):
    a = np.asarray(a, float)
    a = a[~np.isnan(a)]
    if not len(a):
        return None
    return {f'p{k}': round(float(v), 4) for k, v in zip(qs, np.percentile(a, qs))}


def r4(v):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), 4)


def save(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/name).write_text(json.dumps(obj, indent=1) + '\n')


def selection(key):
    """score_capture.select() for a keyed render (the registered passage tiling), cached as JSON."""
    path = OUT/f'select_{key}.json'
    if path.exists():
        return json.loads(path.read_text())
    sel = select(str(keyed_info(key)['path']))
    OUT.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sel, indent=1) + '\n')
    return json.loads(path.read_text())


def parabolic(shifts, stat, i):
    """Sub-frame refinement of a peak at index i (score_capture's parabola), in frames."""
    if 0 < i < len(stat) - 1 and not np.isnan(stat[i - 1:i + 2]).any():
        y0, y1, y2 = stat[i - 1:i + 2]
        if y0 - 2*y1 + y2 < 0:
            return float(shifts[i] + np.clip(0.5*(y0 - y2)/(y0 - 2*y1 + y2), -0.5, 0.5))
    return float(shifts[i])
