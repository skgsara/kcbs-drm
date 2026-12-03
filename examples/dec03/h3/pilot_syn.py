#!/usr/bin/env python3
"""H3 pilot on synthetic development music in the KCBS erasure pattern (development only; nothing registered).

    nice -n 15 work/venv311/bin/python examples/dec03/h3/pilot_syn.py [--jobs 2] [--boot 2000] [--reuse | --analyse-only]

Decoders: work/h3/EVS_dec_h3 (the H3 hook, examples/dec03/h3/build_h3.py; sha checked against build.json) and
work/evs_gcc_independent/EVS_dec (stock), both `nice -n 15 DEC -q 32 in.192 out.raw`, at most --jobs (<= 2) at once.

Data: the nine development music streams of examples/dec03/h3/prepare_music.py (work/h3/syn/<name>.npz, sha checked
against work/h3/syn/receipt.json): the four syn-dev music sources and the five prior-pool Wangjaesan tracks.
No other data is read.

Erasure pattern (per stream, frame i, group g = i // 60, role r = i % 4; a partial last group is kept):
  role 0 GOOD (exact word); roles 2 and 3 LOST, no side bits;
  role 1 LOST in G.192, side bits = its true word with word octets 16,19,22,25,28,31 (payload j5..j10) XORed by a
  random byte per (group, octet), the same byte for all 15 role-1 words of the group:
  numpy default_rng([2026120301, stream index]).integers(0, 256, (groups, 6)) (stream index = order in STREAMS).
Arms (same G.192 stream unless noted; side records only on role-1 slots):
  keyed       mode 0 on every role-1 slot (H3 binary; checked byte-identical to the stock decode, keyed_stock)
  plc_gain    mode 2, masked word, every role-1 slot
  h3          mode 1, masked word, every role-1 slot      -> S1 = the frames where the hook acted (primary set)
  h3_noise    mode 3, masked word, every role-1 slot
  h3_shuf     mode 1 on S1 with the masked role-1 word of another S1 frame of the same stream, >= 500 frames away,
              same class: a derangement within (stream, class) drawn with default_rng([20261203, stream index]);
              where no such derangement exists, a draw with replacement within the stream, else another stream
  h3_anchor   mode 1 on S1 with the exact role-0 word of slot i-1 (H3_ROLE1_PTR_LIMIT=0: that word is fully known)
  exact1      separate G.192 stream: roles 0 and 1 GOOD, roles 2-3 LOST (stock decoder): the ceiling
  exact1_S1   informational: role 1 GOOD only on the S1 frames (stock decoder): the ceiling of the frames H3 touches
  informational: h3_unmasked (mode 1 with the true word: the cost of the masked bits), null_eps (mode 5 with
  H3_T5_CTRL=1 on S1: t_audio_q *= 1 + FLT_EPSILON, how far the decoder spreads ANY change of the S1 frames)
All H3 runs set H3_ASSERT_SOFT=1 (a failed 264 assert is logged and counted instead of aborting).

Reference: clean_pcm = stock decode of the all-good stream (re-decoded here and checked byte-identical). Also scored
against input_pcm, shifted by the lag of the best cross-correlation with clean_pcm (checks.*.input_lag_samples).

Framing. Every metric uses the project's file frames (PCM samples 640i..640i+639), exactly score_music.lsd(). The
stock decoder output is delay-compensated, and file frame i is decoder frame i: checked here on isolated S1 frames,
where the first sample that h3 changes by >= 8 LSB against keyed is 640i + 0..6 and the change before 640i is at
the 1-LSB level of the null perturbation (checks.*.where_an_S1_frame_lands). The 74-sample shift used by the DEV
pilot (pilot_dev.py: frame i = samples 640i-74 .. 640i+565) is reported beside, as lsd_S1_shift74, for comparison.
Metrics:
  lsd     A1 low-band LSD as examples/dec02/keyed-music/score_music.py lsd() (Hann 640, 50 Hz to < 8 kHz,
          active = reference frame above -60 dBFS RMS), per frame;
  curve   random extra erasure of the all-good stream, frame-wise Bernoulli(p) with the same three uniform vectors
          for every p (default_rng([20261212, stream index, draw])), p = 0,2,5,10,25,50,75 % (and 90 %, beyond the
          specified list, so that arms above 75 % can be placed), stock decoder, whole-stream lsd, mean of 3 draws;
  bark    RMS over 24 Bark-spaced bands (50 Hz - 8 kHz, Traunmueller-Zwicker Bark) of the dB difference of band
          energies, Hann 40 ms window (1280 samples) centred on the decoder frame;
  tonal   for the 10 strongest local maxima of the reference spectrum (same window, 50 Hz - 8 kHz) the share with an
          output local maximum within +-1 bin and 6 dB (tonal_pos: position only); chance level = reference peaks
          against the reference spectrum of the h3_shuf donor frame;
  offset  per-Bark-band mean dB(out) - dB(ref) on S1 (and on all role-1 slots).
Intervals: paired block bootstrap over groups (stream, group), --boot resamples, 95 % percentile.

Writes examples/dec03/h3/pilot-syn.json; per-frame data work/h3/pilot-syn/frames_<stream>.npz; scratch (streams,
side files, logs, PCM) in work/h3/pilot-syn/.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import KEYED, write_g192  # noqa: E402

H3 = ROOT/'work/h3/EVS_dec_h3'
STOCK = ROOT/'work/evs_gcc_independent/EVS_dec'
SYN = ROOT/'work/h3/syn'
WORK = ROOT/'work/h3/pilot-syn'
OUT_JSON = HERE/'pilot-syn.json'
STREAMS = ('wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin', 'wjs-01-happy-country',
           'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage', 'wjs-13-cuckoos')
SHORT = {'wangjaesan-02-seashore': 'seashore', 'librosa-vibeace': 'vibeace', 'librosa-brahms': 'brahms',
         'librosa-fishin': 'fishin', 'wjs-01-happy-country': 'wjs01', 'wjs-04-merry-laughter': 'wjs04',
         'wjs-07-wellside': 'wjs07', 'wjs-10-return-voyage': 'wjs10', 'wjs-13-cuckoos': 'wjs13'}
HOP, RATE = 640, 32000
MASK_SEED = 2026120301
SHUF_SEED = 20261203
CURVE_SEED = 20261212
BOOT_SEED = 2026120399
PERCENT = (0, 2, 5, 10, 25, 50, 75)
EXTRA_PERCENT = (90,)
DRAWS = 3
MASK_OCTETS = 1 + KEYED[5:]          # word octets 16, 19, 22, 25, 28, 31 (payload j5..j10)
assert list(MASK_OCTETS) == [16, 19, 22, 25, 28, 31]
SHUF_MIN_DIST = 500
HQ_ALL = (0xF8, 0xF9, 0xFA, 0xFB)
HQ_OCT = (0xF8, 0xF9)
CLASS = {0: 'NORMAL', 1: 'TRANSIENT', 2: 'HARMONIC', 3: 'HVQ', -1: 'unparsed'}
SIDE_DT = np.dtype([('i', '<u4'), ('m', 'u1'), ('w', 'u1', (33,))])
assert SIDE_DT.itemsize == 38
ARMS = ('keyed', 'plc_gain', 'h3', 'h3_noise', 'h3_shuf', 'h3_anchor', 'exact1', 'exact1_S1', 'h3_unmasked', 'null_eps')
SHIFT_DEV = 74      # pilot_dev.py framing, reported for comparison only


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def word_class(w):
    """hqswb_clas of a 0xF8/0xF9 word: word bit 7 (mode octet LSB) and word bit 8 (payload bit 0)."""
    w = np.atleast_2d(w)
    return (w[:, 0] & 1).astype(int)*2 + (w[:, 1] >> 7).astype(int)


def write_side(path, idx, mode, wrows):
    idx = np.asarray(idx, np.int64)
    rec = np.zeros(len(idx), SIDE_DT)
    rec['i'] = idx
    rec['m'] = mode
    rec['w'] = wrows
    Path(path).write_bytes(rec.tobytes())
    return path


def run(binary, stream, out, env=None):
    e = {k: v for k, v in os.environ.items() if not k.startswith('H3_')}
    e.update({k: str(v) for k, v in (env or {}).items()})
    t = time.time()
    r = subprocess.run(['nice', '-n', '15', str(binary), '-q', '32', str(stream), str(out)], env=e,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=7200)
    return dict(rc=r.returncode, seconds=round(time.time() - t, 1), stderr_tail=r.stderr.decode(errors='replace')[-400:])


def read_log(p):
    with open(p) as f:
        rows = list(csv.DictReader(f))
    out = {}
    for r in rows:
        out[int(r['frame_index'])] = dict(eligible=int(r['eligible']), reason=r['reason'], clas=int(r['class']),
                                          ptr=int(r['ptr_after_flags']), floored=int(r['n_bands_floored']),
                                          g=float(r['plc_gain_g']), ph_ecu=int(r['ph_ecu_active']),
                                          last_fec=int(r['last_fec']), ptr_end=int(r['ptr_end']))
    return out


def pcm(p, n):
    x = np.fromfile(p, '<i2')
    assert len(x) == n*HOP, (p, len(x), n*HOP)
    return x.reshape(n, HOP)


# ---------------------------------------------------------------------------------------------- metrics
WIN20 = np.hanning(HOP).astype(np.float32)
F20 = np.fft.rfftfreq(HOP, 1/RATE)
SEL20 = (F20 >= 50) & (F20 < 8000)
ACTIVE_THR = HOP*(32768*10**(-60/20))**2


def shift74(xf):
    """pilot_dev.py framing (comparison only): row i = file samples 640i-74 .. 640i+565."""
    n = xf.shape[0]
    return np.concatenate([np.zeros(SHIFT_DEV, np.int16), np.asarray(xf).reshape(-1)])[:n*HOP].reshape(n, HOP)


def lsd_frames(x, ref):
    """Per-frame A1 low-band LSD; its mean over `active` equals score_music.lsd(x, ref)."""
    x, ref = x.astype(np.float32), ref.astype(np.float32)
    active = np.sum(ref**2, axis=1) > ACTIVE_THR
    db = lambda f: 20*np.log10(np.abs(np.fft.rfft(f*WIN20, axis=1)) + 1)
    err = db(x) - db(ref)
    return np.sqrt(np.mean(err[:, SEL20]**2, axis=1)), active


N40 = 2*HOP
WIN40 = np.hanning(N40)
F40 = np.fft.rfftfreq(N40, 1/RATE)


def bark(f):
    return 13*np.arctan(0.00076*f) + 3.5*np.arctan((f/7500.0)**2)


_fg = np.linspace(0, 16000, 160001)
BARK_EDGES = np.interp(np.linspace(bark(50.0), bark(8000.0), 25), bark(_fg), _fg)
BAND_OF_BIN = np.searchsorted(BARK_EDGES, F40, side='right') - 1
BAND_OF_BIN[(F40 < 50) | (F40 >= 8000)] = -1
assert all((BAND_OF_BIN == b).sum() >= 2 for b in range(24))
SEL40 = (F40 >= 50) & (F40 < 8000)
BAND_MAT = np.stack([(BAND_OF_BIN == b).astype(np.float64) for b in range(24)], 1)


def pad40(flat):
    """File PCM padded so that window f (file samples 640f-320 .. 640f+959, centred on frame f) starts at 640f."""
    return np.concatenate([np.zeros(HOP//2), flat.astype(np.float64), np.zeros(N40 + HOP)])


def spec40(pad, f0, f1):
    """|FFT| of 40 ms Hann windows centred on frames f0..f1-1 (pad = pad40(file PCM))."""
    v = np.lib.stride_tricks.sliding_window_view(pad, N40)[::HOP]
    return np.abs(np.fft.rfft(v[f0:f1]*WIN40, axis=1))


def band_db(mag):
    return 10*np.log10((mag**2) @ BAND_MAT + 1.0)


def tonal_share(mx, mr, npk=10, tol_db=6.0):
    """Share of the npk strongest reference local maxima (50 Hz - 8 kHz) matched by an output local maximum within
    +-1 bin and tol_db (tol_db None: position only). NaN when the reference has fewer than npk maxima."""
    dr = 20*np.log10(mr + 1.0)
    dx = 20*np.log10(mx + 1.0)
    pk_r = np.zeros_like(dr, bool)
    pk_r[:, 1:-1] = (dr[:, 1:-1] > dr[:, :-2]) & (dr[:, 1:-1] >= dr[:, 2:])
    pk_r &= SEL40[None, :]
    pk_x = np.zeros_like(dx, bool)
    pk_x[:, 1:-1] = (dx[:, 1:-1] > dx[:, :-2]) & (dx[:, 1:-1] >= dx[:, 2:])
    score = np.where(pk_r, dr, -np.inf)
    top = np.argsort(-score, axis=1, kind='stable')[:, :npk]
    drk = np.take_along_axis(dr, top, 1)
    hit = np.zeros(top.shape, bool)
    for off in (-1, 0, 1):
        j = np.clip(top + off, 0, dr.shape[1] - 1)
        ok = np.take_along_axis(pk_x, j, 1)
        if tol_db is not None:
            ok &= np.abs(np.take_along_axis(dx, j, 1) - drk) <= tol_db
        hit |= ok
    out = hit.mean(1)
    out[pk_r.sum(1) < npk] = np.nan
    return out


def stats(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if not len(v):
        return dict(n=0)
    return dict(n=int(len(v)), mean=round(float(v.mean()), 4), median=round(float(np.median(v)), 4),
                p5=round(float(np.percentile(v, 5)), 4), p25=round(float(np.percentile(v, 25)), 4),
                p75=round(float(np.percentile(v, 75)), 4), p95=round(float(np.percentile(v, 95)), 4),
                min=round(float(v.min()), 4), max=round(float(v.max()), 4))


def block_boot(d, grp, nboot, seed):
    """Mean of d (frame-weighted) and its 95 % paired block-bootstrap interval over groups."""
    d = np.asarray(d, float)
    ok = np.isfinite(d)
    d, grp = d[ok], grp[ok]
    if not len(d):
        return dict(n_frames=0)
    ug, inv = np.unique(grp, return_inverse=True)
    s = np.bincount(inv, weights=d)
    c = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    G = len(ug)
    bs = np.empty(nboot)
    for b0 in range(0, nboot, 500):
        ix = rng.integers(0, G, (min(500, nboot - b0), G))
        bs[b0:b0 + len(ix)] = s[ix].sum(1)/c[ix].sum(1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return dict(n_frames=int(len(d)), n_groups=int(G), mean=round(float(d.mean()), 4),
                ci95=[round(float(lo), 4), round(float(hi), 4)], excludes_0=bool(lo > 0 or hi < 0))


def derange(frames, rng, min_dist, restarts=200, iters=20000):
    """A permutation p of range(m) with |frames[j] - frames[p[j]]| >= min_dist for every j, or None."""
    m = len(frames)
    if m < 2:
        return None
    f = np.asarray(frames, np.int64)
    for _ in range(restarts):
        p = rng.permutation(m)
        for _ in range(iters):
            bad = np.flatnonzero(np.abs(f - f[p]) < min_dist)
            if not len(bad):
                return p
            j = int(bad[rng.integers(len(bad))])
            k = int(rng.integers(m))
            if abs(f[j] - f[p[k]]) >= min_dist and abs(f[k] - f[p[j]]) >= min_dist:
                p[j], p[k] = p[k], p[j]
    return None


def place(x, curve, percents):
    curve = np.asarray(curve, float)
    if x <= curve[0]:
        return 0.0
    if x > curve[-1]:
        return f'>{percents[-1]}'
    return round(float(np.interp(x, curve, percents)), 2)


# ---------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--boot', type=int, default=2000)
    ap.add_argument('--analyse-only', action='store_true', help='reuse the PCM and logs in work/h3/pilot-syn')
    ap.add_argument('--reuse', action='store_true', help='decode only runs whose PCM is missing or whose inputs changed')
    a = ap.parse_args()
    assert 1 <= a.jobs <= 2, 'at most two decoder processes at once'
    for d in ('in', 'side', 'log', 'pcm'):
        (WORK/d).mkdir(parents=True, exist_ok=True)
    build = json.loads((HERE/'build.json').read_text())
    assert sha_file(H3) == build['binary_sha256'], 'H3 binary does not match build.json'
    receipt = json.loads((SYN/'receipt.json').read_text())
    rec_by = {s['name']: s for s in receipt['streams']}
    res = dict(
        note='DEVELOPMENT ONLY: synthetic development music (syn-dev and prior pools); nothing registered, nothing '
             'held out, thresholds not frozen',
        spec='HQ music consult memo (docs/consult/) at commit a7dbee1: H3 decoder-hook specification and the Stage (i) '
             'arms table and success rule (section C)',
        h3_binary=build['binary'], h3_binary_sha256=build['binary_sha256'], patch_sha256=build['patch_sha256'],
        stock=str(STOCK.relative_to(ROOT)), stock_sha256=sha_file(STOCK),
        script=dict(path=str(Path(__file__).resolve().relative_to(ROOT)), sha256=sha_file(__file__)),
        receipt_sha256=sha_file(SYN/'receipt.json'),
        erasure_pattern='role 0 GOOD; role 1 LOST with side bits (masked true word); roles 2-3 LOST; groups of 60, '
                        'role = frame % 4',
        mask=dict(seed=MASK_SEED, octets=[int(x) for x in MASK_OCTETS],
                  rule='default_rng([seed, stream index]).integers(0, 256, (groups, 6)); byte [g, k] XORed into word '
                       'octet MASK_OCTETS[k] of every role-1 word of group g'),
        shuffle=dict(seed=[SHUF_SEED, 'stream index'], min_distance_frames=SHUF_MIN_DIST,
                     rule='derangement of S1 within (stream, class) with |i - donor| >= 500; fallback per (stream, '
                          'class): draw with replacement within the stream, else from another stream'),
        curve=dict(seed=[CURVE_SEED, 'stream index', 'draw'], percent=list(PERCENT), extra_percent=list(EXTRA_PERCENT),
                   draws=DRAWS, rule='frame erased if u < p/100 (same u for every p), stock decoder, whole-stream lsd()'),
        framing='every metric on file frames (samples 640i..640i+639) = decoder frame i (delay-compensated output; '
                'see checks.*.where_an_S1_frame_lands); bark/tonal on 40 ms Hann windows centred on the frame; '
                'lsd_S1_shift74 = the DEV pilot framing (samples 640i-74 .. 640i+565), comparison only',
        streams={})

    P = lambda s, arm: WORK/'pcm'/f'{SHORT[s]}__{arm}.raw'
    L = lambda s, arm: WORK/'log'/f'{SHORT[s]}__{arm}.csv'
    S = lambda s, arm: WORK/'side'/f'{SHORT[s]}__{arm}.side'
    I = lambda s, tag: WORK/'in'/f'{SHORT[s]}__{tag}.192'

    T = {}
    for si, s in enumerate(STREAMS):
        npz = SYN/f'{s}.npz'
        assert sha_file(npz) == rec_by[s]['npz']['sha256'], f'{s}: npz does not match the receipt'
        with np.load(npz, allow_pickle=False) as z:
            fr, inp, clean = z['frames'].copy(), z['input_pcm'].copy(), z['clean_pcm'].copy()
        n = len(fr)
        idx = np.arange(n)
        role, grp = idx % 4, idx//60
        G = int(grp[-1]) + 1
        mb = np.random.default_rng([MASK_SEED, si]).integers(0, 256, (G, 6)).astype(np.uint8)
        masked = fr.copy()
        r1 = idx[role == 1]
        masked[np.ix_(r1, MASK_OCTETS)] ^= mb[grp[r1]]
        dif = masked != fr
        assert not dif[role != 1].any() and not dif[:, np.setdiff1d(np.arange(33), MASK_OCTETS)].any()
        streams = {'K': role == 0, 'E1': role <= 1, 'ALL': np.ones(n, bool)}
        u = [np.random.default_rng([CURVE_SEED, si, d]).random(n) for d in range(DRAWS)]
        for p in PERCENT[1:] + EXTRA_PERCENT:
            for d in range(DRAWS):
                streams[f'C{p:02d}_{d}'] = ~(u[d] < p/100)
        for tag, keep in streams.items():
            write_g192(I(s, tag), fr, keep)
        T[s] = dict(si=si, n=n, fr=fr, masked=masked, inp=inp, clean=clean, role=role, grp=grp, G=G, r1=r1,
                    keep=streams)
        res['streams'][s] = dict(pool=rec_by[s]['pool'], frames=n, groups=G, complete_groups=n//60,
                                 npz_sha256=rec_by[s]['npz']['sha256'],
                                 stream_K_sha256=sha_file(I(s, 'K')), stream_E1_sha256=sha_file(I(s, 'E1')),
                                 curve_erased_share={f'{p}': [round(float(1 - streams[f"C{p:02d}_{d}"].mean()), 4)
                                                              for d in range(DRAWS)] for p in PERCENT[1:] + EXTRA_PERCENT})

    old = json.loads((WORK/'runs.json').read_text()) if (WORK/'runs.json').exists() else {}
    rinfo = {}

    def key(s, arm):
        return f'{SHORT[s]}__{arm}'

    def go(batch):
        """batch: (s, arm, binary, stream_tag, env). Inputs are hashed; --reuse skips runs with the same inputs."""
        todo = []
        for s, arm, binary, tag, env in batch:
            k = key(s, arm)
            sig = dict(binary=sha_file(binary), stream=sha_file(I(s, tag)),
                       side=sha_file(env['H3_SIDE']) if 'H3_SIDE' in env else None,
                       env={kk: str(v) for kk, v in env.items() if kk not in ('H3_SIDE', 'H3_LOG')})
            if (a.analyse_only or a.reuse) and k in old and P(s, arm).exists() and old[k].get('sig') == sig:
                rinfo[k] = old[k]
                continue
            if a.analyse_only:
                raise SystemExit(f'{k}: no reusable PCM for --analyse-only')
            todo.append((k, s, arm, binary, tag, env, sig))
        with ThreadPoolExecutor(a.jobs) as ex:
            futs = {k: (ex.submit(run, binary, I(s, tag), P(s, arm), env), sig)
                    for k, s, arm, binary, tag, env, sig in todo}
            for k, (f, sig) in futs.items():
                r = f.result()
                r['sig'] = sig
                rinfo[k] = r
                print(k, r['rc'], r['seconds'], flush=True)
                if r['rc']:
                    raise SystemExit(f'{k} failed rc={r["rc"]}: {r["stderr_tail"]}')
        allr = dict(old)
        allr.update(rinfo)
        (WORK/'runs.json').write_text(json.dumps(allr, indent=1))

    soft = dict(H3_ASSERT_SOFT=1)
    batch = []
    for s in STREAMS:
        t = T[s]
        r1, fr, masked = t['r1'], t['fr'], t['masked']
        batch.append((s, 'keyed_stock', STOCK, 'K', {}))
        for arm, m, w in (('keyed', 0, masked), ('plc_gain', 2, masked), ('h3', 1, masked), ('h3_noise', 3, masked),
                          ('h3_unmasked', 1, fr)):
            batch.append((s, arm, H3, 'K', dict(H3_SIDE=write_side(S(s, arm), r1, m, w[r1]), H3_LOG=L(s, arm), **soft)))
        batch.append((s, 'exact1', STOCK, 'E1', {}))
        batch.append((s, 'allgood', STOCK, 'ALL', {}))
        for p in PERCENT[1:] + EXTRA_PERCENT:
            for d in range(DRAWS):
                batch.append((s, f'curve_p{p:02d}_d{d}', STOCK, f'C{p:02d}_{d}', {}))
    go(batch)

    # ---------------------------------------------------------------- phase 2: S1-dependent arms
    batch = []
    shuf = {}
    for s in STREAMS:
        t = T[s]
        fr, masked, role = t['fr'], t['masked'], t['role']
        lg = read_log(L(s, 'h3'))
        S1 = np.array(sorted(i for i, r in lg.items() if r['eligible']), np.int64)
        assert np.all(role[S1] == 1) and np.all(t['keep']['K'][S1 - 1])
        t['S1'] = S1
        t['S1_class'] = np.array([lg[i]['clas'] for i in S1], int)
        assert np.array_equal(t['S1_class'], word_class(masked[S1]))
    # shuffle donors: derangement within (stream, class), fallbacks recorded
    for s in STREAMS:
        t = T[s]
        S1, cls = t['S1'], t['S1_class']
        rng = np.random.default_rng([SHUF_SEED, t['si']])
        donor_stream = np.array([s]*len(S1), object)
        donor = np.full(len(S1), -1, np.int64)
        method = np.array(['']*len(S1), object)
        for c in np.unique(cls):
            jj = np.flatnonzero(cls == c)
            perm = derange(S1[jj], rng, SHUF_MIN_DIST)
            if perm is not None:
                donor[jj] = S1[jj][perm]
                method[jj] = 'derangement'
                continue
            for j in jj:
                pool = S1[jj][np.abs(S1[jj] - S1[j]) >= SHUF_MIN_DIST]
                if len(pool):
                    donor[j] = pool[rng.integers(len(pool))]
                    method[j] = 'with_replacement'
                else:
                    others = [(s2, f) for s2 in STREAMS if s2 != s for f, c2 in zip(T[s2]['S1'], T[s2]['S1_class']) if c2 == c]
                    assert others, (s, c)
                    s2, f = others[rng.integers(len(others))]
                    donor_stream[j], donor[j], method[j] = s2, f, 'other_stream'
        dw = np.stack([T[ds]['masked'][d] for ds, d in zip(donor_stream, donor)]) if len(S1) else np.zeros((0, 33), np.uint8)
        same = donor_stream == s
        assert np.all(np.abs(donor[same] - S1[same]) >= SHUF_MIN_DIST)
        assert np.array_equal(word_class(dw), cls)
        shuf[s] = dict(donor=donor, donor_stream=donor_stream, method=method, words=dw)
        batch.append((s, 'h3_shuf', H3, 'K', dict(H3_SIDE=write_side(S(s, 'h3_shuf'), S1, 1, dw), H3_LOG=L(s, 'h3_shuf'), **soft)))
        batch.append((s, 'h3_anchor', H3, 'K', dict(H3_SIDE=write_side(S(s, 'h3_anchor'), S1, 1, t['fr'][S1 - 1]),
                                                     H3_LOG=L(s, 'h3_anchor'), H3_ROLE1_PTR_LIMIT=0, **soft)))
        batch.append((s, 'null_eps', H3, 'K', dict(H3_SIDE=write_side(S(s, 'null_eps'), S1, 5, t['fr'][S1]),
                                                    H3_LOG=L(s, 'null_eps'), H3_T5_CTRL=1, **soft)))
        keep = t['keep']['K'].copy()
        keep[S1] = True
        write_g192(I(s, 'E1S'), t['fr'], keep)
        res['streams'][s]['stream_E1S_sha256'] = sha_file(I(s, 'E1S'))
        batch.append((s, 'exact1_S1', STOCK, 'E1S', {}))
    go(batch)
    res['runs'] = {k: dict(rc=v['rc'], seconds=v['seconds']) for k, v in sorted(rinfo.items())}

    # ================================================================= analysis
    sys.path.insert(0, str(ROOT/'examples/dec02/keyed-music'))
    import score_music
    curveP = PERCENT[1:] + EXTRA_PERCENT
    branch_name = lambda r: 'phase_ecu' if r['ph_ecu'] else ('pitch_last_fec' if r['last_fec'] else 'other')
    POOL = {k: [] for k in ('gkey', 'stream', 'role', 'act_f', 'act_s', 'act_if', 'S1')}
    PM = {}            # metric name -> arm -> list of per-frame arrays (all frames)
    PCURVE = {p: [[] for _ in range(DRAWS)] for p in curveP}
    S1POOL = {k: [] for k in ('gkey', 'stream', 'branch', 'clas', 'act', 'chance_tonal', 'chance_tonal_pos')}
    S1BAND = {arm: [] for arm in ARMS}
    R1BAND = {arm: [] for arm in ARMS}
    LEVEL = {arm: [] for arm in ARMS}
    checks = {}
    cover = {}
    for s in STREAMS:
        t = T[s]
        si, n, fr, role, grp, S1, r1 = t['si'], t['n'], t['fr'], t['role'], t['grp'], t['S1'], t['r1']
        ref_f = t['clean'].reshape(n, HOP)
        Xf = {arm: pcm(P(s, arm), n) for arm in ARMS + ('keyed_stock', 'allgood')}
        ck = dict(allgood_equals_clean_pcm=bool(np.array_equal(Xf['allgood'], ref_f)),
                  keyed_h3_mode0_equals_stock=bool(np.array_equal(Xf['keyed'], Xf['keyed_stock'])))
        assert ck['allgood_equals_clean_pcm'] and ck['keyed_h3_mode0_equals_stock'], (s, ck)
        # input alignment (lag by cross-correlation over the middle of the stream)
        inp = t['inp'].astype(np.float64)
        cl = t['clean'].astype(np.float64)
        m0, m1 = len(cl)//4, len(cl)//4 + min(len(cl)//2, 30*RATE)
        lags = np.arange(-800, 801)
        cc = np.array([np.dot(cl[m0:m1], inp[m0 + l:m1 + l]) for l in lags])
        lag = int(lags[np.argmax(cc)])
        inp_al = np.zeros(n*HOP, np.int16)
        src = t['inp'][max(lag, 0):]
        dst0 = max(-lag, 0)
        k = min(len(src), n*HOP - dst0)
        inp_al[dst0:dst0 + k] = src[:k]
        inp_f = inp_al.reshape(n, HOP)
        ck['input_lag_samples'] = lag
        ck['input_length_minus_frames_x640'] = int(len(t['inp']) - n*HOP)
        # where an S1 frame lands in the file: isolated S1 frames (no other S1 frame within 12 frames)
        flat_k, flat_h, flat_n = (Xf[arm].reshape(-1).astype(np.int32) for arm in ('keyed', 'h3', 'null_eps'))
        iso = [int(i) for i in S1 if 8 < i < n - 8 and (len(S1) < 2 or np.min(np.abs(S1[S1 != i] - i)) > 12)]
        offs, acc_h, acc_n = [], np.zeros(2*HOP), np.zeros(2*HOP)
        for i in iso:
            seg = (flat_h[HOP*i - HOP:HOP*i + HOP] - flat_k[HOP*i - HOP:HOP*i + HOP]).astype(float)
            acc_h += seg**2
            acc_n += (flat_n[HOP*i - HOP:HOP*i + HOP] - flat_k[HOP*i - HOP:HOP*i + HOP]).astype(float)**2
            nz = np.flatnonzero(np.abs(seg) >= 8)
            if len(nz):
                offs.append(int(nz[0]) - HOP)
        win = {}
        for lo_, hi_ in ((-640, -74), (-74, 0), (0, 100), (100, 640)):
            win[f'[{lo_},{hi_})'] = dict(rms_diff_h3_minus_keyed_lsb=round(float(np.sqrt(acc_h[lo_ + HOP:hi_ + HOP].mean()/max(len(iso), 1))), 3),
                                         rms_diff_null_eps_minus_keyed_lsb=round(float(np.sqrt(acc_n[lo_ + HOP:hi_ + HOP].mean()/max(len(iso), 1))), 3))
        ck['where_an_S1_frame_lands'] = dict(isolated_S1_frames=len(iso),
                                             first_sample_changed_by_8_lsb_minus_640i=stats(offs),
                                             rms_diff_by_window_relative_to_640i=win)
        checks[s] = ck

        ref_s = shift74(ref_f)
        lf, ls, lif = {}, {}, {}
        for arm in ARMS:
            lf[arm], act_f = lsd_frames(Xf[arm], ref_f)
            ls[arm], act_s = lsd_frames(shift74(Xf[arm]), ref_s)
            lif[arm], act_if = lsd_frames(Xf[arm], inp_f)
        lif['clean'], _ = lsd_frames(ref_f, inp_f)
        x0 = score_music.lsd(Xf['h3'], ref_f)
        assert abs(x0[0] - float(lf['h3'][act_f].mean())) < 1e-6 and x0[1] == int(act_f.sum())
        # curve
        curve_s = {}
        lc = {}
        for p in curveP:
            vals = []
            for d in range(DRAWS):
                v, _ = lsd_frames(pcm(P(s, f'curve_p{p:02d}_d{d}'), n), ref_f)
                lc[f'p{p:02d}_d{d}'] = v.astype(np.float32)
                vals.append(float(v[act_f].mean()))
                PCURVE[p][d].append(v[act_f])
            curve_s[str(p)] = round(float(np.mean(vals)), 4)
        # spectra: bark, tonal, band dB (all frames, 40 ms windows centred on the frame)
        flat_r, flat_i = pad40(ref_f.reshape(-1)), pad40(inp_f.reshape(-1))
        flats = {arm: pad40(Xf[arm].reshape(-1)) for arm in ARMS}
        bdb = {arm: np.zeros((n, 24), np.float32) for arm in ARMS + ('ref', 'input')}
        ton, tonp, toni = ({arm: np.full(n, np.nan, np.float32) for arm in ARMS} for _ in range(3))
        sh = shuf[s]
        pos = {int(f): j for j, f in enumerate(S1)}
        chance_t = np.full(len(S1), np.nan)
        chance_p = np.full(len(S1), np.nan)
        for f0 in range(0, n, 1500):
            f1 = min(n, f0 + 1500)
            Mr = spec40(flat_r, f0, f1)
            Mi = spec40(flat_i, f0, f1)
            bdb['ref'][f0:f1] = band_db(Mr)
            bdb['input'][f0:f1] = band_db(Mi)
            for arm in ARMS:
                Mx = spec40(flats[arm], f0, f1)
                bdb[arm][f0:f1] = band_db(Mx)
                ton[arm][f0:f1] = tonal_share(Mx, Mr)
                tonp[arm][f0:f1] = tonal_share(Mx, Mr, tol_db=None)
                toni[arm][f0:f1] = tonal_share(Mx, Mi)
            # chance: reference peaks of S1 frames against the reference spectrum of the shuffle donor frame
            for j, i in enumerate(S1):
                if f0 <= i < f1:
                    ds, d = sh['donor_stream'][j], int(sh['donor'][j])
                    fl = flat_r if ds == s else pad40(T[ds]['clean'])
                    Md = spec40(fl, d, d + 1)
                    chance_t[j] = tonal_share(Md, Mr[i - f0:i - f0 + 1])[0]
                    chance_p[j] = tonal_share(Md, Mr[i - f0:i - f0 + 1], tol_db=None)[0]
        bark_r = {arm: np.sqrt(np.mean((bdb[arm] - bdb['ref'])**2, 1)) for arm in ARMS}
        bark_i = {arm: np.sqrt(np.mean((bdb[arm] - bdb['input'])**2, 1)) for arm in ARMS}
        # logs and coverage
        logs = {arm: read_log(L(s, arm)) for arm in ('keyed', 'plc_gain', 'h3', 'h3_noise', 'h3_unmasked', 'h3_shuf',
                                                      'h3_anchor', 'null_eps')}
        lg = logs['h3']
        oct1 = fr[r1, 0]
        hq_f = r1[np.isin(oct1, HQ_OCT)]
        reached = np.array([i in lg for i in hq_f], bool)
        prev_hq = np.isin(fr[hq_f - 1, 0], HQ_ALL)
        reasons = {}
        for i in hq_f[reached]:
            reasons[lg[i]['reason']] = reasons.get(lg[i]['reason'], 0) + 1
        acted = {arm: {i for i, r in logs[arm].items() if r['eligible']} for arm in logs}
        S1set = set(S1.tolist())
        cov = dict(role1_slots=int(len(r1)), role1_F8_F9=int(len(hq_f)), role1_FA_FB=int(np.isin(oct1, (0xFA, 0xFB)).sum()),
                   role1_F8_F9_reaching_hook=int(reached.sum()), role1_F8_F9_not_reaching_hook=int((~reached).sum()),
                   not_reaching_and_previous_role0_not_HQ=int((~reached & ~prev_hq).sum()),
                   reasons_among_reached=reasons,
                   rows_reached_hook_any_octet={arm: len(logs[arm]) for arm in logs},
                   S1=int(len(S1)), S1_active=int(act_f[S1].sum()),
                   S1_share_of_role1_slots=round(len(S1)/len(r1), 4),
                   S1_share_of_all_frames=round(len(S1)/n, 4),
                   S1_classes={CLASS[int(c)]: int((t['S1_class'] == c).sum()) for c in np.unique(t['S1_class'])},
                   acted={arm: len(acted[arm]) for arm in acted},
                   acted_on_S1={arm: len(acted[arm] & S1set) for arm in acted},
                   acted_outside_S1={arm: len(acted[arm] - S1set) for arm in acted},
                   same_eligible_set_h3_plc_gain_h3_noise=bool(acted['plc_gain'] == S1set and acted['h3_noise'] == S1set),
                   h3_unmasked_eligible_set_equal=bool(acted['h3_unmasked'] == S1set),
                   assert264_rows=sum(1 for arm in logs for r in logs[arm].values() if r['reason'] == 'assert264'),
                   eligible_rows_not_ending_at_264=sum(1 for arm in ('plc_gain', 'h3', 'h3_noise', 'h3_unmasked', 'h3_shuf',
                                                                     'h3_anchor')
                                                       for r in logs[arm].values() if r['eligible'] and r['ptr_end'] != 264),
                   anchor_outcome_on_S1={}, shuf_outcome_on_S1={},
                   shuf_donor_method={m: int((sh['method'] == m).sum()) for m in np.unique(sh['method'])} if len(S1) else {},
                   shuf_distance_frames=stats(np.abs(sh['donor'] - S1)[sh['donor_stream'] == s]),
                   ptr_after_flags=stats([lg[i]['ptr'] for i in S1]),
                   n_bands_floored=stats([lg[i]['floored'] for i in S1]),
                   plc_gain_g_db=stats(20*np.log10([lg[i]['g'] for i in S1])),
                   concealment_branch={}, rc_all_zero=all(rinfo[key(s, arm)]['rc'] == 0 for arm in ARMS))
        for arm, nm in (('h3_anchor', 'anchor_outcome_on_S1'), ('h3_shuf', 'shuf_outcome_on_S1')):
            for i in S1:
                rr = logs[arm][i]['reason'] if i in logs[arm] else 'not_reached'
                cov[nm][rr] = cov[nm].get(rr, 0) + 1
        brs = np.array([branch_name(lg[i]) for i in S1], object)
        for b in np.unique(brs):
            cov['concealment_branch'][b] = int((brs == b).sum())
        # changed frames vs keyed, by role, and divergence
        Xa_k = Xf['keyed']
        chg = {}
        for arm in ARMS[1:]:
            ch = np.any(Xf[arm] != Xa_k, axis=1)
            chg_max = np.abs(Xf[arm].astype(np.int32) - Xa_k).max(1)
            chg[arm] = {f'role{r}': int((ch & (role == r)).sum()) for r in range(4)}
            if len(S1):
                tail = np.arange(n) >= S1[0]
                chg[arm]['share_changed_from_first_S1_frame'] = round(float(ch[tail].mean()), 4)
                far = np.ones(n, bool)
                for off in range(-1, 7):
                    far[np.clip(S1 + off, 0, n - 1)] = False
                far &= tail
                chg[arm]['frames_far_from_S1'] = dict(
                    note='frames after the first S1 frame and outside S1-1 .. S1+6', frames=int(far.sum()),
                    share_changed=round(float(ch[far].mean()), 4), max_abs_diff_lsb=stats(chg_max[far]))
        cov['frames_changed_vs_keyed'] = chg
        cover[s] = cov
        # level on S1 (frame energy, dB out - ref)
        for arm in ARMS:
            e1 = np.sum(Xf[arm][S1].astype(float)**2, 1)
            e0 = np.sum(ref_f[S1].astype(float)**2, 1)
            ok = (e1 > 0) & (e0 > 0) & act_f[S1]
            LEVEL[arm].append(10*np.log10(e1[ok]/e0[ok]))
            S1BAND[arm].append((bdb[arm] - bdb['ref'])[S1][act_f[S1]])
            R1BAND[arm].append((bdb[arm] - bdb['ref'])[r1][act_f[r1]])
        # pooled per-frame arrays
        gkey = si*100000 + grp
        isS1 = np.zeros(n, bool)
        isS1[S1] = True
        for k_, v_ in (('gkey', gkey), ('stream', np.full(n, si)), ('role', role), ('act_f', act_f), ('act_s', act_s),
                       ('act_if', act_if), ('S1', isS1)):
            POOL[k_].append(v_)
        for mname, dct in (('lsd_f', lf), ('lsd_s74', ls), ('lsd_inp_f', lif), ('bark', bark_r),
                           ('bark_inp', bark_i), ('tonal', ton), ('tonal_pos', tonp), ('tonal_inp', toni)):
            for arm, v in dct.items():
                PM.setdefault(mname, {}).setdefault(arm, []).append(np.asarray(v, float))
        S1POOL['gkey'].append(gkey[S1])
        S1POOL['stream'].append(np.full(len(S1), si))
        S1POOL['branch'].append(brs)
        S1POOL['clas'].append(t['S1_class'])
        S1POOL['act'].append(act_f[S1])
        S1POOL['chance_tonal'].append(chance_t)
        S1POOL['chance_tonal_pos'].append(chance_p)
        res['streams'][s]['erasure_curve_lsd_db'] = curve_s
        # per-frame file
        np.savez_compressed(
            WORK/f'frames_{SHORT[s]}.npz', stream=s, frames=n, role=role, group=grp, act_file=act_f, act_shift74=act_s,
            act_input_file=act_if, S1=S1, S1_class=t['S1_class'], S1_branch=brs.astype(str),
            S1_plc_gain_g=np.array([lg[i]['g'] for i in S1], np.float32),
            S1_n_bands_floored=np.array([lg[i]['floored'] for i in S1], np.int16),
            S1_ptr_after_flags=np.array([lg[i]['ptr'] for i in S1], np.int16),
            S1_ph_ecu_active=np.array([lg[i]['ph_ecu'] for i in S1], np.int8),
            S1_last_fec=np.array([lg[i]['last_fec'] for i in S1], np.int8),
            shuf_donor=sh['donor'], shuf_donor_stream=sh['donor_stream'].astype(str), shuf_method=sh['method'].astype(str),
            chance_tonal_S1=chance_t.astype(np.float32), chance_tonal_pos_S1=chance_p.astype(np.float32),
            mask_bytes=np.random.default_rng([MASK_SEED, si]).integers(0, 256, (t['G'], 6)).astype(np.uint8),
            bark_edges_hz=BARK_EDGES, input_lag=lag,
            **{f'acted_{arm}': np.array(sorted(acted[arm]), np.int64) for arm in acted},
            **{f'lsd_file_{arm}': lf[arm].astype(np.float32) for arm in ARMS},
            **{f'lsd_shift74_{arm}': ls[arm].astype(np.float32) for arm in ARMS},
            **{f'lsd_input_file_{arm}': lif[arm].astype(np.float32) for arm in lif},
            **{f'bark_{arm}': bark_r[arm].astype(np.float32) for arm in ARMS},
            **{f'bark_input_{arm}': bark_i[arm].astype(np.float32) for arm in ARMS},
            **{f'tonal_{arm}': ton[arm] for arm in ARMS},
            **{f'tonal_pos_{arm}': tonp[arm] for arm in ARMS},
            **{f'tonal_input_{arm}': toni[arm] for arm in ARMS},
            **{f'band_db_{arm}': bdb[arm] for arm in bdb},
            **{f'curve_lsd_file_{k_}': v_ for k_, v_ in lc.items()})
        print(s, 'analysed', flush=True)

    # ---------------------------------------------------------------- pooled tables
    cat = {k: np.concatenate(v) for k, v in POOL.items()}
    M = {m: {arm: np.concatenate(v) for arm, v in d.items()} for m, d in PM.items()}
    gk, stv, role_all = cat['gkey'], cat['stream'], cat['role']
    sel = dict(all=cat['act_f'], S1=cat['S1'] & cat['act_f'], role0=(role_all == 0) & cat['act_f'],
               role1_all=(role_all == 1) & cat['act_f'], role23=(role_all >= 2) & cat['act_f'],
               S1_shift74=cat['S1'] & cat['act_s'], all_input=cat['act_if'], S1_input=cat['S1'] & cat['act_if'],
               role0_input=(role_all == 0) & cat['act_if'])
    # metric definitions: name -> (per-frame metric, selection)
    MET = dict(lsd_all=('lsd_f', 'all'), lsd_S1=('lsd_f', 'S1'), lsd_S1_shift74=('lsd_s74', 'S1_shift74'),
               lsd_role0=('lsd_f', 'role0'), lsd_role1_all_slots=('lsd_f', 'role1_all'), lsd_role23=('lsd_f', 'role23'),
               bark_S1=('bark', 'S1'), tonal_S1=('tonal', 'S1'), tonal_pos_S1=('tonal_pos', 'S1'),
               bark_all=('bark', 'all'), tonal_all=('tonal', 'all'),
               lsd_all_vs_input=('lsd_inp_f', 'all_input'), lsd_S1_vs_input=('lsd_inp_f', 'S1_input'),
               lsd_role0_vs_input=('lsd_inp_f', 'role0_input'), bark_S1_vs_input=('bark_inp', 'S1_input'),
               tonal_S1_vs_input=('tonal_inp', 'S1_input'))

    def table(mask_extra=None):
        out = {}
        for mn, (m, sname) in MET.items():
            sl = sel[sname] if mask_extra is None else sel[sname] & mask_extra
            row = {}
            for arm in M[m]:
                v = M[m][arm][sl]
                row[arm] = round(float(np.nanmean(v)), 4) if len(v) else None
            row['n_frames'] = int(sl.sum())
            out[mn] = row
        return out

    res['pooled_means'] = table()
    res['per_stream_means'] = {s: table(stv == si) for si, s in enumerate(STREAMS)}
    res['pool_split_means'] = {pool: table(np.isin(stv, [si for si, s in enumerate(STREAMS) if res['streams'][s]['pool'] == pool]))
                               for pool in ('syn-dev', 'prior')}
    # erasure curve (pooled over streams, frame-weighted, mean of draws) and placements
    pc = {str(p): round(float(np.mean([np.concatenate(PCURVE[p][d]).mean() for d in range(DRAWS)])), 4) for p in curveP}
    pc_list = [0.0] + [pc[str(p)] for p in PERCENT[1:]]
    pc_ext = pc_list + [pc[str(p)] for p in EXTRA_PERCENT]
    curve_out = dict(pooled_lsd_db={'0': 0.0, **pc}, monotonic=bool(np.all(np.diff(pc_ext) > 0)),
                     per_stream={s: {'0': 0.0, **res['streams'][s]['erasure_curve_lsd_db']} for s in STREAMS})
    plc = {}
    for arm in ARMS:
        x = res['pooled_means']['lsd_all'][arm]
        plc[arm] = dict(lsd_all=x, placement_percent=place(x, pc_list, PERCENT),
                        placement_with_90=place(x, pc_ext, PERCENT + EXTRA_PERCENT))
    curve_out['pooled_placement'] = plc
    ps = {}
    for si, s in enumerate(STREAMS):
        cs = res['streams'][s]['erasure_curve_lsd_db']
        cl = [0.0] + [cs[str(p)] for p in PERCENT[1:]]
        ce = cl + [cs[str(p)] for p in EXTRA_PERCENT]
        ps[s] = {arm: dict(lsd_all=res['per_stream_means'][s]['lsd_all'][arm],
                           placement_percent=place(res['per_stream_means'][s]['lsd_all'][arm], cl, PERCENT),
                           placement_with_90=place(res['per_stream_means'][s]['lsd_all'][arm], ce, PERCENT + EXTRA_PERCENT))
                 for arm in ('keyed', 'plc_gain', 'h3', 'h3_noise', 'h3_shuf', 'h3_anchor', 'exact1')}
    curve_out['per_stream_placement'] = ps
    res['erasure_curve'] = curve_out
    # S1 extras: per-band offsets, level, branch and class splits, chance level
    s1 = {k: np.concatenate(v) for k, v in S1POOL.items()}
    s1act = s1['act'].astype(bool)
    res['S1_per_band_offset_db'] = dict(
        bark_band_edges_hz=[round(float(x), 1) for x in BARK_EDGES], n_frames=int(s1act.sum()),
        S1={arm: [round(float(x), 3) for x in np.concatenate(S1BAND[arm]).mean(0)] for arm in ARMS},
        S1_mean_over_bands={arm: round(float(np.concatenate(S1BAND[arm]).mean()), 4) for arm in ARMS},
        S1_mean_abs_over_bands={arm: round(float(np.abs(np.concatenate(S1BAND[arm]).mean(0)).mean()), 4) for arm in ARMS},
        role1_all_slots={arm: [round(float(x), 3) for x in np.concatenate(R1BAND[arm]).mean(0)] for arm in ARMS},
        role1_all_mean_over_bands={arm: round(float(np.concatenate(R1BAND[arm]).mean()), 4) for arm in ARMS})
    res['S1_level_db_out_minus_ref'] = {arm: stats(np.concatenate(LEVEL[arm])) for arm in ARMS}
    res['S1_chance_tonal'] = dict(tonal_share=round(float(np.nanmean(s1['chance_tonal'][s1act])), 4),
                                  tonal_position_only=round(float(np.nanmean(s1['chance_tonal_pos'][s1act])), 4),
                                  note='reference peaks of the S1 frame against the reference spectrum of the h3_shuf donor frame')
    s1idx = np.flatnonzero(cat['S1'])         # pooled frame positions of S1 frames, in the same order as S1POOL
    assert len(s1idx) == len(s1act)
    split = {}
    for nm, lab in (('branch', s1['branch']), ('class', np.array([CLASS[int(c)] for c in s1['clas']], object))):
        d = {}
        for b in np.unique(lab):
            m = (lab == b) & s1act
            fi = s1idx[m]
            d[str(b)] = dict(frames=int(m.sum()),
                             lsd_S1={arm: round(float(M['lsd_f'][arm][fi].mean()), 4) for arm in ARMS},
                             bark_S1={arm: round(float(M['bark'][arm][fi].mean()), 4) for arm in ARMS},
                             tonal_S1={arm: round(float(np.nanmean(M['tonal'][arm][fi])), 4) for arm in ARMS},
                             boot={f'lsd_S1:{x}-{y}': block_boot(M['lsd_f'][x][fi] - M['lsd_f'][y][fi], gk[fi], a.boot,
                                                                 [BOOT_SEED, 7])
                                   for x, y in (('h3', 'keyed'), ('h3', 'plc_gain'), ('h3', 'h3_noise'), ('plc_gain', 'keyed'))})
        split[nm] = d
    res['S1_split'] = split

    # ---------------------------------------------------------------- paired bootstrap
    comps = [('h3', 'keyed'), ('h3', 'plc_gain'), ('h3', 'h3_shuf'), ('h3', 'h3_anchor'), ('h3', 'h3_noise'),
             ('plc_gain', 'keyed'), ('h3_noise', 'keyed'), ('h3_anchor', 'keyed'), ('h3_shuf', 'keyed'),
             ('exact1', 'h3'), ('exact1_S1', 'h3'), ('h3_unmasked', 'h3'), ('null_eps', 'keyed'), ('h3', 'null_eps')]
    key_metrics = ('lsd_all', 'lsd_S1', 'lsd_role0', 'bark_S1', 'tonal_S1')

    def boot_set(mask, metrics, cps):
        out = {}
        for mn in metrics:
            m, sname = MET[mn]
            sl = sel[sname] & mask
            for x, y in cps:
                out[f'{mn}:{x}-{y}'] = block_boot(M[m][x][sl] - M[m][y][sl], gk[sl], a.boot, [BOOT_SEED, 1])
        return out

    allm = np.ones(len(gk), bool)
    boot = dict(pooled=boot_set(allm, list(MET), comps))
    for si, s in enumerate(STREAMS):
        boot[s] = boot_set(stv == si, key_metrics, comps)
    for pool in ('syn-dev', 'prior'):
        boot['pool_' + pool] = boot_set(np.isin(stv, [si for si, s in enumerate(STREAMS) if res['streams'][s]['pool'] == pool]),
                                        key_metrics, comps)
    # subsets where the control arm acted
    sub = {}
    for arm in ('h3_shuf', 'h3_anchor'):
        actm = np.zeros(len(gk), bool)
        for si, s in enumerate(STREAMS):
            base = int(np.flatnonzero(stv == si)[0])
            ac = np.array(sorted(i for i, r in read_log(L(s, arm)).items() if r['eligible']), np.int64)
            actm[base + ac] = True
        for mn in ('lsd_S1', 'bark_S1', 'tonal_S1'):
            m, sname = MET[mn]
            sl = sel[sname] & actm
            sub[f'{mn}:h3-{arm} (S1 frames where {arm} acted)'] = block_boot(M[m]['h3'][sl] - M[m][arm][sl], gk[sl], a.boot,
                                                                                [BOOT_SEED, 2])
    boot['control_acted_subsets'] = sub
    res['paired_block_bootstrap'] = dict(
        note='difference x - y of the per-frame metric; frame-weighted mean; 95 % percentile interval of a paired block '
             'bootstrap over groups (stream, group) with --boot resamples; LSD and Bark lower is better, tonal shares '
             'higher is better', resamples=a.boot, results=boot)

    # ---------------------------------------------------------------- development readings of the stage-(i) rule
    def rd(scope, mn, x, y):
        return boot[scope][f'{mn}:{x}-{y}']

    def rule(scope, mn):
        b1, b2 = rd(scope, mn, 'h3', 'keyed'), rd(scope, mn, 'h3', 'plc_gain')
        b3s, b3a = rd(scope, mn, 'h3', 'h3_shuf'), rd(scope, mn, 'h3', 'h3_anchor')
        b4 = rd(scope, 'lsd_role0', 'h3', 'keyed')
        return {
            '1_h3_below_keyed_by_1.0dB_ci_excl_0': dict(diff=b1['mean'], ci95=b1['ci95'],
                                                        met=bool(b1['mean'] <= -1.0 and b1['ci95'][1] < 0)),
            '2_h3_below_plc_gain_by_0.3dB_ci_excl_0': dict(diff=b2['mean'], ci95=b2['ci95'],
                                                           met=bool(b2['mean'] <= -0.3 and b2['ci95'][1] < 0)),
            '3a_h3_below_h3_shuf_ci_excl_0': dict(diff=b3s['mean'], ci95=b3s['ci95'], met=bool(b3s['ci95'][1] < 0)),
            '3b_h3_below_h3_anchor_ci_excl_0': dict(diff=b3a['mean'], ci95=b3a['ci95'], met=bool(b3a['ci95'][1] < 0)),
            '4_role0_slots_not_worse_than_keyed_by_0.2dB': dict(diff=b4['mean'], ci95=b4['ci95'],
                                                                met=bool(b4['mean'] <= 0.2),
                                                                met_by_upper_ci=bool(b4['ci95'][1] <= 0.2)),
            '5_reported_h3_minus_h3_noise': dict(diff=rd(scope, mn, 'h3', 'h3_noise')['mean'],
                                                 ci95=rd(scope, mn, 'h3', 'h3_noise')['ci95'])}

    res['development_rule_readings'] = dict(
        note='DEVELOPMENT readings of the memo\'s proposed stage-(i) rule (thresholds 1.0 / 0.3 / 0.2 dB are proposals to '
             'be re-derived; NOT a registered test). "passage" = every active frame of the stream (lsd_all, the '
             'primary); the S1-scope reading restricts items 1-3 to the role-1 slots where h3 acted (item 4 is always '
             'role-0 slots).',
        pooled_passage=rule('pooled', 'lsd_all'), pooled_S1_scope=rule('pooled', 'lsd_S1'),
        per_stream_passage={s: rule(s, 'lsd_all') for s in STREAMS},
        per_stream_S1_scope={s: rule(s, 'lsd_S1') for s in STREAMS})
    res['checks'] = checks
    res['coverage'] = cover
    tot = lambda k: sum(cover[s][k] for s in STREAMS)
    res['coverage_pooled'] = dict(
        frames=sum(T[s]['n'] for s in STREAMS), role1_slots=tot('role1_slots'), role1_F8_F9=tot('role1_F8_F9'),
        role1_FA_FB=tot('role1_FA_FB'), role1_F8_F9_not_reaching_hook=tot('role1_F8_F9_not_reaching_hook'),
        S1=tot('S1'), S1_active=tot('S1_active'),
        reasons_among_reached={r: sum(cover[s]['reasons_among_reached'].get(r, 0) for s in STREAMS)
                               for r in sorted({r for s in STREAMS for r in cover[s]['reasons_among_reached']})},
        acted={arm: sum(cover[s]['acted'][arm] for s in STREAMS) for arm in cover[STREAMS[0]]['acted']},
        acted_on_S1={arm: sum(cover[s]['acted_on_S1'][arm] for s in STREAMS) for arm in cover[STREAMS[0]]['acted']},
        acted_outside_S1={arm: sum(cover[s]['acted_outside_S1'][arm] for s in STREAMS) for arm in cover[STREAMS[0]]['acted']},
        concealment_branch={b: sum(cover[s]['concealment_branch'].get(b, 0) for s in STREAMS)
                            for b in sorted({b for s in STREAMS for b in cover[s]['concealment_branch']})},
        assert264_rows=tot('assert264_rows'), eligible_rows_not_ending_at_264=tot('eligible_rows_not_ending_at_264'),
        plc_gain_g_db=stats(20*np.log10(np.concatenate([np.load(WORK/f'frames_{SHORT[s]}.npz')['S1_plc_gain_g']
                                                        for s in STREAMS]))))
    res['per_frame_files'] = dict(
        files=[str((WORK/f'frames_{SHORT[s]}.npz').relative_to(ROOT)) for s in STREAMS],
        members='per frame (length = frames): role, group, act_file / act_shift74 / act_input_file (active masks vs '
                'clean, vs clean in the 74-shifted framing, vs input), lsd_file_<arm>, lsd_shift74_<arm>, '
                'lsd_input_file_<arm> (also <arm>=clean), bark_<arm>, bark_input_<arm>, tonal_<arm>, tonal_pos_<arm>, tonal_input_<arm>, '
                'band_db_<arm|ref|input> (frames x 24 Bark bands), curve_lsd_file_pXX_dD; per S1 frame: S1, S1_class, '
                'S1_branch, S1_plc_gain_g, S1_n_bands_floored, S1_ptr_after_flags, S1_ph_ecu_active, S1_last_fec, '
                'shuf_donor(_stream, _method), chance_tonal(_pos)_S1; acted_<arm> (frames where the hook acted); '
                'mask_bytes (groups x 6); input_lag',
        logs='work/h3/pilot-syn/log/<stream>__<arm>.csv (H3_LOG)', pcm='work/h3/pilot-syn/pcm/<stream>__<arm>.raw')
    res['commands'] = ['nice -n 15 work/venv311/bin/python examples/dec03/h3/pilot_syn.py --jobs 2']
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n')
    pm = res['pooled_means']
    print(json.dumps({mn: pm[mn] for mn in key_metrics}, indent=1))
    print(json.dumps(res['development_rule_readings']['pooled_passage'], indent=1))


if __name__ == '__main__':
    main()
