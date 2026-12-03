#!/usr/bin/env python3
"""H3 pilot on real broadcast DEV words (development only; nothing registered, nothing held out).

    nice -n 15 work/venv311/bin/python examples/dec03/h3/pilot_dev.py [--jobs 2] [--boot 10000] [--reuse | --analyse-only]

Decoders: work/h3/EVS_dec_h3 (the H3 hook, examples/dec03/h3/build_h3.py; sha checked against build.json) and
work/evs_gcc_independent/EVS_dec (stock), both `nice -n 15 DEC -q 32 in.192 out.raw`, at most --jobs (<= 2)
at once. Data: work/devsets/dev0448.npz and dev1246.npz only, accepted groups only, over each capture's
counter range (missing and unaccepted groups erased), words rebuilt with scripts/keyed_listen.words() and
unmasked with ks: role 0 p[0::4, 1+KEYED] ^= ks[:11], role 1 p[1::4, 1+KEYED[:5]] ^= ks[11:16].

(A) Real role-1 condition, no truth. G.192: role 0 GOOD (exact), roles 1-3 LOST (= Stage-0 stream A).
    Side records on every role-1 slot of an accepted group: the real role-1 word (j0..j4 unmasked,
    j5..j10 left as ciphertext). Arms: keyed (stock), plc_gain (mode 2), h3 (mode 1), h3_noise (mode 3),
    h3_anchor (mode 1 with the exact role-0 word of the slot before, on the frames where h3 acted;
    H3_ROLE1_PTR_LIMIT=0 because that word is fully known). Reported: eligibility and reasons, role-1 HQ
    words that never reach the hook (the previous decoded core is not HQ), the 264 assert (T3), floored
    bands, plc_gain g, concealment branch, and LSD of each arm against keyed on role-0/1/2/3 slots.
    Control null_eps: mode 5 with H3_T5_CTRL=1 (t_audio_q *= 1 + FLT_EPSILON) on the frames where h3 acted,
    i.e. how far the decoder spreads ANY change of those frames; the role-0 damage test is arm - null_eps.
(B) Pseudo-hidden with truth. In each accepted group role-0 words of even cycles (slot 4c, c even) are GOOD;
    role-0 words of odd cycles are the TARGETS, LOST in G.192 with side bits = the exact word with word
    octets 16,19,...,31 (payload j5..j10) XORed by a random byte per (group, octet):
    numpy default_rng([2026120302, counter]).integers(0, 256, 6). Every other slot LOST.
    Reference = the same stream with the targets GOOD = stream A, stock decode.
    Arms on targets: keyed (target concealed), plc_gain, h3, h3_noise, h3_shuf (the masked target word of
    another group, >= 500 frames away, same class, drawn among targets where h3 acted, seed
    default_rng([2026120302, 1, capture])), h3_anchor (the previous exact even-cycle role-0 word, slot
    4c-4; limit 0). Informational: h3_unmasked (h3 with the exact word; must equal h3 if H3 reads only
    bits role 1 knows) and oracle (mode 4: the exact word's decoded spectrum through the lost-frame path).
    A target is the 4th frame of a 7-frame erasure (3 lost frames before it, prev_bfi = 1, phase ECU on
    a prototype 4 frames old, parse state 4 frames old): harder than real role 1, which follows an exact
    frame. null_eps as in (A).

Framing. Per-slot metrics use decoder-aligned frames: frame i = PCM samples 640 i - 74 .. 640 i + 565, which
is decoder frame i exactly (the decoder drops its first 74 output samples). The project's file-frame
convention (samples 640 i .. 640 i + 639) puts the first 74 samples of decoder frame i+1 into slot i; it is
reported beside (lsd_file) and is what lsd() sees when applied to whole files.
Metrics:
  lsd     A1 low-band LSD exactly as examples/dec02/keyed-music/score_music.py lsd() (Hann 640, 50 Hz to
          < 8 kHz, active = reference frame above -60 dBFS RMS), kept per frame;
  bark    RMS over 24 Bark-spaced bands (50 Hz - 8 kHz, Zwicker-Terhardt Bark: 13 atan(0.00076 f) + 3.5 atan((f/7500)^2)) of the dB difference of
          band energies, Hann 40 ms window (1280 samples) centred on the frame;
  tonal   for the 10 strongest local maxima of the reference spectrum (same 40 ms window, 50 Hz - 8 kHz),
          the share with an output local maximum within +-1 bin and within 6 dB; also position only (no 6 dB
          test) and a chance level (reference peaks against the reference spectrum of the shuffle donor frame);
  offsets per-Bark-band mean dB(out) - dB(ref).
Intervals: paired block bootstrap over groups (capture, counter), --boot resamples, 95 % percentile.

Writes examples/dec03/h3/pilot-dev.json and examples/dec03/h3/pilot-dev-frames.npz (per-frame metrics);
scratch (streams, side files, logs, PCM, per-frame band dB) in work/h3/pilot-dev/.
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
from keyed_listen import words  # noqa: E402

H3 = ROOT/'work/h3/EVS_dec_h3'
STOCK = ROOT/'work/evs_gcc_independent/EVS_dec'
WORK = ROOT/'work/h3/pilot-dev'
STAGE0 = ROOT/'work/hq-stage0/streams'
OUT_JSON = HERE/'pilot-dev.json'
OUT_NPZ = HERE/'pilot-dev-frames.npz'
CAPS = ('dev0448', 'dev1246')
CAPNUM = {'dev0448': 448, 'dev1246': 1246}
HOP, RATE = 640, 32000
MASK_SEED = 2026120302
MASK_OCTETS = 1 + KEYED[5:]          # word octets 16, 19, 22, 25, 28, 31 (payload j5..j10)
SHUF_MIN_DIST = 500
HQ_ALL = (0xF8, 0xF9, 0xFA, 0xFB)
HQ_OCT = (0xF8, 0xF9)
CLASS = {0: 'NORMAL', 1: 'TRANSIENT', 2: 'HARMONIC', 3: 'HVQ', -1: 'unparsed'}
SIDE_DT = np.dtype([('i', '<u4'), ('m', 'u1'), ('w', 'u1', (33,))])
assert SIDE_DT.itemsize == 38


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def word_class(w):
    """hqswb_clas of a 0xF8/0xF9 word: word bit 7 (mode octet LSB) and word bit 8 (payload bit 0)."""
    w = np.atleast_2d(w)
    return (w[:, 0] & 1).astype(int)*2 + (w[:, 1] >> 7).astype(int)


# ---------------------------------------------------------------------------------------------- data
def timeline(cap):
    z = np.load(ROOT/'work/devsets'/f'{cap}.npz')
    counters, du, ks, accepted = z['counters'].astype(np.int64), z['du'], z['ks'], z['accepted']
    first, last = int(counters[0]), int(counters[-1])
    n = (last - first + 1)*60
    fr = np.zeros((n, 33), np.uint8)           # role 0 exact, role 1 j0..j4 unmasked, others masked
    acc = np.zeros(n, bool)                    # slot belongs to an accepted group
    mask = np.zeros((n, 33), np.uint8)         # experiment B XOR mask (role-0 odd-cycle slots)
    for i in np.flatnonzero(accepted):
        c = int(counters[i])
        base = (c - first)*60
        modes, payload = words(du[i])
        p = np.concatenate([modes[:, None], payload], 1)
        p[0::4, 1 + KEYED] ^= ks[i][:11]
        p[1::4, 1 + KEYED[:5]] ^= ks[i][11:16]
        fr[base:base + 60] = p
        acc[base:base + 60] = True
        mb = np.random.default_rng([MASK_SEED, c]).integers(0, 256, 6).astype(np.uint8)
        mask[base + 4:base + 60:8, MASK_OCTETS] = mb
    slot = np.tile(np.arange(60), last - first + 1)
    return dict(first=first, n=n, frames=fr, acc=acc, mask=mask, slot=slot, role=slot % 4, cycle=slot//4,
                counter=np.repeat(np.arange(first, last + 1), 60), groups=len(counters), accepted=int(accepted.sum()))


def write_side(path, idx, mode, wrows):
    idx = np.asarray(idx, np.int64)
    rec = np.zeros(len(idx), SIDE_DT)
    rec['i'] = idx
    rec['m'] = mode
    rec['w'] = wrows
    Path(path).write_bytes(rec.tobytes())
    return path


# ---------------------------------------------------------------------------------------------- decoding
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


DEC_DELAY = 74     # samples the decoder drops at the start (2.3125 ms at 32 kHz)


def align_flat(xf):
    """Flat PCM in decoder time: sample j = decoder output sample j (74 leading zeros)."""
    return np.concatenate([np.zeros(DEC_DELAY, np.int16), xf.reshape(-1)])


def align(xf):
    """Decoder-aligned frames: row i = decoder frame i exactly (file samples 640i-74 .. 640i+565)."""
    n = xf.shape[0]
    return align_flat(xf)[:n*HOP].reshape(n, HOP)


def lsd_frames(x, ref):
    """Per-frame A1 low-band LSD; mean over `active` equals score_music.lsd(x, ref)."""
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


def spec40(flat, frames):
    """|FFT| of 40 ms Hann windows centred on file frames (zero padding at the ends)."""
    pad = np.concatenate([np.zeros(HOP//2, np.float64), flat.astype(np.float64), np.zeros(N40, np.float64)])
    seg = np.stack([pad[f*HOP:f*HOP + N40] for f in frames]) if len(frames) else np.zeros((0, N40))
    return np.abs(np.fft.rfft(seg*WIN40, axis=1))


def band_db(mag):
    p = mag**2
    e = np.stack([p[:, BAND_OF_BIN == b].sum(1) for b in range(24)], 1)
    return 10*np.log10(e + 1.0)


def tonal_share(mx, mr, npk=10, tol_db=6.0):
    """Share of the npk strongest reference local maxima (50 Hz - 8 kHz) matched by an output local maximum
    within +-1 bin and tol_db (tol_db None: position only)."""
    dr = 20*np.log10(mr + 1.0)
    dx = 20*np.log10(mx + 1.0)
    pk_r = np.zeros_like(dr, bool)
    pk_r[:, 1:-1] = (dr[:, 1:-1] > dr[:, :-2]) & (dr[:, 1:-1] >= dr[:, 2:])
    pk_r &= SEL40[None, :]
    pk_x = np.zeros_like(dx, bool)
    pk_x[:, 1:-1] = (dx[:, 1:-1] > dx[:, :-2]) & (dx[:, 1:-1] >= dx[:, 2:])
    out = np.full(len(dr), np.nan)
    for i in range(len(dr)):
        k = np.flatnonzero(pk_r[i])
        if len(k) < npk:
            continue
        k = k[np.argsort(dr[i, k])[::-1][:npk]]
        hit = 0
        for kk in k:
            ok = False
            for j in (kk - 1, kk, kk + 1):
                if pk_x[i, j] and (tol_db is None or abs(dx[i, j] - dr[i, kk]) <= tol_db):
                    ok = True
                    break
            hit += ok
        out[i] = hit/npk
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
    ok = np.isfinite(d)
    d, grp = d[ok], grp[ok]
    if not len(d):
        return dict(n=0)
    ug, inv = np.unique(grp, return_inverse=True)
    s = np.bincount(inv, weights=d)
    c = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    G = len(ug)
    bs = np.empty(nboot)
    for b0 in range(0, nboot, 1000):
        ix = rng.integers(0, G, (min(1000, nboot - b0), G))
        bs[b0:b0 + len(ix)] = s[ix].sum(1)/c[ix].sum(1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return dict(n_frames=int(len(d)), n_groups=int(G), mean=round(float(d.mean()), 4),
                ci95=[round(float(lo), 4), round(float(hi), 4)], excludes_0=bool(lo > 0 or hi < 0))


# ---------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--boot', type=int, default=10000)
    ap.add_argument('--analyse-only', action='store_true', help='reuse the PCM and logs in work/h3/pilot-dev')
    ap.add_argument('--reuse', action='store_true', help='decode only runs whose PCM is missing (same inputs)')
    a = ap.parse_args()
    assert 1 <= a.jobs <= 2, 'at most two decoder processes at once'
    for d in ('in', 'side', 'log', 'pcm'):
        (WORK/d).mkdir(parents=True, exist_ok=True)
    build = json.loads((HERE/'build.json').read_text())
    assert sha_file(H3) == build['binary_sha256'], 'H3 binary does not match build.json'
    res = dict(note='development only (DEV group sets); nothing registered, nothing held out',
               spec='HQ music consult memo (docs/consult/) at commit a7dbee1: H3 decoder-hook specification, '
                    'Stage (i) arms table; Stage 0 in examples/dec03/hq-stage0/README.md',
               h3_binary=build['binary'], h3_binary_sha256=build['binary_sha256'], patch_sha256=build['patch_sha256'],
               stock=str(STOCK.relative_to(ROOT)), stock_sha256=sha_file(STOCK),
               mask=dict(seed=MASK_SEED, rule='default_rng([seed, counter]).integers(0, 256, 6) XORed into word octets '
                                              '16,19,22,25,28,31 of every odd-cycle role-0 word of the group'),
               shuffle=dict(seed=[MASK_SEED, 1, 'capture number (448 / 1246)'], min_distance_frames=SHUF_MIN_DIST),
               file_frame_convention='file frame i = PCM samples 640i..640i+639 = decoder frame i delayed by 74 samples')

    P = lambda name: WORK/'pcm'/f'{name}.raw'
    L = lambda name: WORK/'log'/f'{name}.csv'
    S = lambda name: WORK/'side'/f'{name}.side'

    T = {}
    for cap in CAPS:
        tl = timeline(cap)
        T[cap] = tl
        n, fr, acc, role, cyc = tl['n'], tl['frames'], tl['acc'], tl['role'], tl['cycle']
        keepA = acc & (role == 0)
        keepB = keepA & (cyc % 2 == 0)
        tgt = np.flatnonzero(keepA & (cyc % 2 == 1))
        r1 = np.flatnonzero(acc & (role == 1))
        tl.update(keepA=keepA, keepB=keepB, tgt=tgt, r1=r1)
        sA, sB = WORK/'in'/f'{cap}_A.192', WORK/'in'/f'{cap}_Bk.192'
        write_g192(sA, fr, keepA)
        write_g192(sB, fr, keepB)
        tl.update(sA=sA, sB=sB)
        masked = fr ^ tl['mask']
        assert np.array_equal(masked[keepB], fr[keepB]) and not np.any(tl['mask'][~(keepA & (cyc % 2 == 1))])
        tl['masked'] = masked
        info = dict(frames=int(n), groups=tl['groups'], accepted_groups=tl['accepted'],
                    stream_A=str(sA.relative_to(ROOT)), stream_A_sha256=sha_file(sA),
                    stream_B_keyed=str(sB.relative_to(ROOT)), stream_B_keyed_sha256=sha_file(sB))
        s0 = STAGE0/f'{cap}_A.192'
        if s0.exists():
            info['stream_A_identical_to_stage0_A'] = sha_file(s0) == info['stream_A_sha256']
        s0b = STAGE0/f'{cap}_B.192'
        if s0b.exists():
            from_b = np.fromfile(s0b, '<u2')
            # role-1 words of Stage-0 stream B must be the side words of experiment A
            info['role1_side_words_identical_to_stage0_B'] = bool(np.array_equal(
                read_words(from_b, n)[r1], fr[r1]))
        res.setdefault('inputs', {})[cap] = info

    runs = []
    # ---------------------------------------------------------------- phase 1
    for cap in CAPS:
        tl = T[cap]
        fr, r1, tgt = tl['frames'], tl['r1'], tl['tgt']
        runs.append((f'{cap}_A_keyed', STOCK, tl['sA'], {}))
        for m, arm in ((1, 'h3'), (2, 'plc_gain'), (3, 'h3_noise')):
            runs.append((f'{cap}_A_{arm}', H3, tl['sA'],
                         dict(H3_SIDE=write_side(S(f'{cap}_A_{arm}'), r1, m, fr[r1]), H3_LOG=L(f'{cap}_A_{arm}'))))
        runs.append((f'{cap}_B_keyed', STOCK, tl['sB'], {}))
        for m, arm in ((1, 'h3'), (2, 'plc_gain'), (3, 'h3_noise')):
            runs.append((f'{cap}_B_{arm}', H3, tl['sB'],
                         dict(H3_SIDE=write_side(S(f'{cap}_B_{arm}'), tgt, m, tl['masked'][tgt]), H3_LOG=L(f'{cap}_B_{arm}'))))
        runs.append((f'{cap}_B_h3_unmasked', H3, tl['sB'],
                     dict(H3_SIDE=write_side(S(f'{cap}_B_h3_unmasked'), tgt, 1, fr[tgt]), H3_LOG=L(f'{cap}_B_h3_unmasked'))))
        runs.append((f'{cap}_B_oracle', H3, tl['sB'],
                     dict(H3_SIDE=write_side(S(f'{cap}_B_oracle'), tgt, 4, fr[tgt]), H3_LOG=L(f'{cap}_B_oracle'))))
    rinfo = {}
    old = json.loads((WORK/'runs.json').read_text()) if (WORK/'runs.json').exists() else {}

    def go(batch):
        if a.analyse_only:
            return
        if a.reuse:
            for name, *_ in batch:
                if P(name).exists() and name in old:
                    rinfo[name] = old[name]
            batch = [b for b in batch if b[0] not in rinfo]
        with ThreadPoolExecutor(a.jobs) as ex:
            futs = {name: ex.submit(run, b, s, P(name), env) for name, b, s, env in batch}
            for name, f in futs.items():
                r = f.result()
                rinfo[name] = r
                print(name, r['rc'], r['seconds'], flush=True)
                if r['rc']:
                    raise SystemExit(f'{name} failed rc={r["rc"]}: {r["stderr_tail"]}')
    go(runs)

    # ---------------------------------------------------------------- phase 2 (needs the h3 logs)
    runs2 = []
    shuf = {}
    for cap in CAPS:
        tl = T[cap]
        fr = tl['frames']
        la = read_log(L(f'{cap}_A_h3'))
        elA = np.array(sorted(i for i, r in la.items() if r['eligible']), np.int64)
        assert np.all(tl['role'][elA] == 1) and np.all(tl['keepA'][elA - 1])
        runs2.append((f'{cap}_A_h3_anchor', H3, tl['sA'],
                      dict(H3_SIDE=write_side(S(f'{cap}_A_h3_anchor'), elA, 1, fr[elA - 1]), H3_LOG=L(f'{cap}_A_h3_anchor'),
                           H3_ROLE1_PTR_LIMIT=0)))
        lb = read_log(L(f'{cap}_B_h3'))
        elB = np.array(sorted(i for i, r in lb.items() if r['eligible']), np.int64)
        assert np.all(tl['keepB'][elB - 4]) and np.all(tl['cycle'][elB] % 2 == 1)
        runs2.append((f'{cap}_B_h3_anchor', H3, tl['sB'],
                      dict(H3_SIDE=write_side(S(f'{cap}_B_h3_anchor'), elB, 1, fr[elB - 4]), H3_LOG=L(f'{cap}_B_h3_anchor'),
                           H3_ROLE1_PTR_LIMIT=0)))
        # shuffled: donor = masked target word of another group >= 500 frames away, same class, h3 acted there
        rng = np.random.default_rng([MASK_SEED, 1, CAPNUM[cap]])
        cls = word_class(tl['masked'][elB])
        donor = np.zeros(len(elB), np.int64)
        for j, (t, c) in enumerate(zip(elB, cls)):
            pool = elB[(cls == c) & (np.abs(elB - t) >= SHUF_MIN_DIST)]
            assert len(pool), (cap, t, c)
            donor[j] = pool[rng.integers(len(pool))]
        assert np.all(tl['counter'][donor] != tl['counter'][elB])
        shuf[cap] = dict(target=elB, donor=donor)
        runs2.append((f'{cap}_B_h3_shuf', H3, tl['sB'],
                      dict(H3_SIDE=write_side(S(f'{cap}_B_h3_shuf'), elB, 1, tl['masked'][donor]), H3_LOG=L(f'{cap}_B_h3_shuf'))))
        # null perturbation: t_audio_q *= 1 + FLT_EPSILON on the same frames (how far the decoder spreads any change)
        for x, s_, e_ in (('A', tl['sA'], elA), ('B', tl['sB'], elB)):
            runs2.append((f'{cap}_{x}_null_eps', H3, s_,
                          dict(H3_SIDE=write_side(S(f'{cap}_{x}_null_eps'), e_, 5, fr[e_]), H3_LOG=L(f'{cap}_{x}_null_eps'),
                               H3_T5_CTRL=1)))
    go(runs2)
    if rinfo:
        res['runs'] = {k: dict(rc=v['rc'], seconds=v['seconds']) for k, v in rinfo.items()}
        res['runs'].update({k: v for k, v in old.items() if k not in res['runs']})
        (WORK/'runs.json').write_text(json.dumps(res['runs'], indent=1))
    else:
        res['runs'] = json.loads((WORK/'runs.json').read_text())
    res['pcm_sha256'] = {name: sha_file(P(name)) for name, *_ in runs + runs2}

    # ================================================================= analysis
    per = {}          # per-frame arrays for the npz
    A_out, B_out = {}, {}
    armsA = ['keyed', 'plc_gain', 'h3', 'h3_noise', 'h3_anchor', 'null_eps']
    armsB = ['keyed', 'plc_gain', 'h3', 'h3_noise', 'h3_shuf', 'h3_anchor', 'h3_unmasked', 'oracle', 'null_eps']
    KB = ('lsd', 'lsd_file', 'bark', 'tonal', 'tonal_pos')
    pooled = {k: [] for k in ('grp', 'cap') + KB}
    pooled_even = {k: [] for k in ('grp', 'lsd_ref', 'lsd_keyed')}
    pooled_A0 = {k: [] for k in ('grp', 'lsd_keyed')}
    branch_name = lambda r: 'phase_ecu' if r['ph_ecu'] else ('pitch_last_fec' if r['last_fec'] else 'other')
    sys.path.insert(0, str(ROOT/'examples/dec02/keyed-music'))
    import score_music
    for cap in CAPS:
        tl = T[cap]
        n, fr, acc, role, cyc = tl['n'], tl['frames'], tl['acc'], tl['role'], tl['cycle']
        grp = CAPNUM[cap]*10**9 + tl['counter']

        # ------------------------------------------------------------- (A)
        Xf = {arm: pcm(P(f'{cap}_A_{arm}'), n) for arm in armsA}
        X = {arm: align(Xf[arm]) for arm in armsA}
        logs = {arm: read_log(L(f'{cap}_A_{arm}')) for arm in armsA[1:]}
        r1 = tl['r1']
        oct1 = fr[r1, 0]
        hq_all = r1[np.isin(oct1, HQ_ALL)]
        hq_f = r1[np.isin(oct1, HQ_OCT)]
        prev_oct = fr[hq_f - 1, 0]
        prev_hq = np.isin(prev_oct, HQ_ALL)
        lg = logs['h3']
        reached = np.array([i in lg for i in hq_f])
        reasons = {}
        for i in hq_f[reached]:
            reasons[lg[i]['reason']] = reasons.get(lg[i]['reason'], 0) + 1
        el = np.array(sorted(i for i, r in lg.items() if r['eligible']), np.int64)
        same_el = all({i for i, r in logs[arm].items() if r['eligible']} == set(el.tolist()) for arm in ('plc_gain', 'h3_noise'))
        ptr = np.array([lg[i]['ptr'] for i in el])
        flo = np.array([lg[i]['floored'] for i in el])
        g = np.array([lg[i]['g'] for i in el])
        gdb = 20*np.log10(g)
        brs = np.array([branch_name(lg[i]) for i in el])
        br = {k: int((brs == k).sum()) for k in np.unique(brs)}
        cls_el = {CLASS[int(c)]: int(v) for c, v in zip(*np.unique([lg[i]['clas'] for i in el], return_counts=True))}
        allrows = [r for arm in ('h3', 'plc_gain', 'h3_noise', 'h3_anchor') for r in logs[arm].values()]
        anc = logs['h3_anchor']
        anc_reasons = {}
        for i in el:
            rr = anc[i]['reason'] if i in anc else 'not_reached'
            anc_reasons[rr] = anc_reasons.get(rr, 0) + 1
        nul = logs['null_eps']
        ref = X['keyed']
        chg, lvl = {}, {}
        isel = np.zeros(n, bool)
        isel[el] = True
        for arm in armsA[1:]:
            v, act = lsd_frames(X[arm], ref)
            vf, actf = lsd_frames(Xf[arm], Xf['keyed'])
            if arm == 'h3':
                # the per-frame LSD reproduces the project's lsd() (score_music.py) exactly
                assert abs(score_music.lsd(Xf[arm], Xf['keyed'])[0] - float(vf[actf].mean())) < 1e-9
                assert score_music.lsd(Xf[arm], Xf['keyed'])[1] == int(actf.sum())
            d = {}
            for rl in range(4):
                m = acc & (role == rl)
                d[f'role{rl}_slots'] = dict(lsd_db=round(float(v[m & act].mean()), 4), frames=int((m & act).sum()),
                                            frames_changed=int((m & np.any(X[arm] != ref, axis=1)).sum()),
                                            lsd_file_frames_db=round(float(vf[m & actf].mean()), 4))
            d['all_slots'] = dict(lsd_db=round(float(v[acc & act].mean()), 4), frames=int((acc & act).sum()),
                                  lsd_file_frames_db=round(float(vf[acc & actf].mean()), 4))
            d['role1_slots_h3_acted'] = dict(lsd_db=round(float(v[isel & act].mean()), 4), frames=int((isel & act).sum()))
            chg[arm] = d
            e_arm = np.sum(X[arm][el].astype(float)**2, 1)
            e_ref = np.sum(ref[el].astype(float)**2, 1)
            ok = (e_ref > 0) & (e_arm > 0)
            lvl[arm] = stats(10*np.log10(e_arm[ok]/e_ref[ok]))
            per[f'A_{cap}_{arm}_lsd_vs_keyed'] = v.astype(np.float32)
            if arm in ('plc_gain', 'h3', 'h3_noise', 'h3_anchor'):
                lvl[arm + '_by_branch'] = {k: stats(10*np.log10(e_arm[ok & (brs == k)]/e_ref[ok & (brs == k)])) for k in br}
        per[f'A_{cap}_active_keyed'] = act
        per[f'A_{cap}_h3_frames'] = el
        per[f'A_{cap}_plc_gain_g'] = g.astype(np.float32)
        per[f'A_{cap}_n_bands_floored'] = flo.astype(np.int16)
        per[f'A_{cap}_branch_phase_ecu'] = (brs == 'phase_ecu')
        # downstream change by the branch the hooked role-1 frame took (role 2, role 3, next role 0 = s+1, s+2, s+3)
        after = {}
        for arm in armsA[1:]:
            v = per[f'A_{cap}_{arm}_lsd_vs_keyed']
            d = {}
            for nm, sel in (('after_pitch_last_fec', el[brs != 'phase_ecu']), ('after_phase_ecu', el[brs == 'phase_ecu'])):
                row = {}
                for off, rn in ((1, 'role2'), (2, 'role3'), (3, 'next_role0')):
                    s_ = sel + off
                    s_ = s_[(s_ < n)]
                    s_ = s_[act[s_]]
                    row[rn] = dict(frames=int(len(s_)), lsd_vs_keyed_db=round(float(v[s_].mean()), 4) if len(s_) else None)
                d[nm] = row
            after[arm] = d
        dn = np.abs(X['null_eps'].astype(np.int32) - ref).max(1)
        tail = np.arange(n) >= el[0]
        null_div = dict(first_hooked_frame=int(el[0]), first_changed_frame=int(np.flatnonzero(dn > 0)[0]),
                        frames_from_first_hooked=int(tail.sum()),
                        share_changed_from_first_hooked=round(float((dn[tail] > 0).mean()), 4),
                        max_abs_diff_lsb_from_first_hooked=dict(median=float(np.median(dn[tail])),
                                                                p90=float(np.percentile(dn[tail], 90)), max=int(dn.max())))
        m0 = acc & (role == 0) & act
        pooled_A0['grp'].append(grp[m0])
        pooled_A0['lsd_keyed'].append({arm: per[f'A_{cap}_{arm}_lsd_vs_keyed'][m0].astype(float) for arm in armsA[1:]})
        A_out[cap] = dict(
            role1_slots=int(len(r1)),
            role1_hq_words_F8_to_FB=int(len(hq_all)),
            role1_F8_F9=int(len(hq_f)), role1_FA=int((oct1 == 0xFA).sum()), role1_FB=int((oct1 == 0xFB).sum()),
            role1_F8_F9_previous_role0_not_HQ=int((~prev_hq).sum()),
            role1_F8_F9_not_reaching_hook=int((~reached).sum()),
            not_reaching_but_previous_HQ=int((~reached & prev_hq).sum()),
            reaching_but_previous_not_HQ=int((reached & ~prev_hq).sum()),
            previous_role0_family_when_not_reaching={str(f): int(c) for f, c in zip(*np.unique(
                [('ACELP' if o < 0xA0 else 'TCX' if o >= 0xFC else 'HQ' if o >= 0xF8 else 'other') for o in prev_oct[~reached]],
                return_counts=True))} if (~reached).any() else {},
            reached_hook=int(reached.sum()), reasons_among_reached=reasons, eligible=int(len(el)),
            eligible_share_of_F8_F9=round(len(el)/len(hq_f), 4), eligible_share_of_F8_to_FB=round(len(el)/len(hq_all), 4),
            eligible_classes=cls_el, same_eligible_set_h3_plc_gain_h3_noise=bool(same_el),
            assert264_rows=sum(1 for r in allrows if r['reason'] == 'assert264'),
            eligible_rows_not_ending_at_264=sum(1 for r in allrows if r['eligible'] and r['ptr_end'] != 264),
            ptr_after_flags=stats(ptr), n_bands_floored=stats(flo), frames_with_a_floored_band=int((flo > 0).sum()),
            plc_gain_g_db=stats(gdb),
            plc_gain_g_db_share={'below_-3': round(float(np.mean(gdb < -3)), 4),
                                 '-3_to_0': round(float(np.mean((gdb >= -3) & (gdb < 0))), 4),
                                 '0_to_3': round(float(np.mean((gdb >= 0) & (gdb < 3))), 4),
                                 '3_to_6': round(float(np.mean((gdb >= 3) & (gdb < 6))), 4),
                                 'above_6': round(float(np.mean(gdb >= 6)), 4)},
            concealment_branch=br,
            plc_gain_g_db_by_branch={k: stats(gdb[brs == k]) for k in br},
            h3_anchor=dict(side_records=int(len(el)), outcome=anc_reasons),
            null_eps_hooked=int(sum(1 for i in el if i in nul and nul[i]['eligible'])),
            output_level_change_on_h3_frames_db=lvl,
            change_vs_keyed=chg,
            change_downstream_by_branch=after,
            null_eps_divergence=null_div,
            rc_all_zero=all(res['runs'][f'{cap}_A_{arm}']['rc'] == 0 for arm in armsA))

        # ------------------------------------------------------------- (B)
        Yf = {arm: pcm(P(f'{cap}_B_{arm}'), n) for arm in armsB}
        Y = {arm: align(Yf[arm]) for arm in armsB}
        R, Rf = X['keyed'], Xf['keyed']          # reference: targets good = stream A
        lb = {arm: read_log(L(f'{cap}_B_{arm}')) for arm in armsB if arm != 'keyed'}
        tgt = tl['tgt']
        toct = fr[tgt, 0]
        t_hq = tgt[np.isin(toct, HQ_OCT)]
        prevB = fr[t_hq - 4, 0]
        lh = lb['h3']
        reachedB = np.array([i in lh for i in t_hq])
        reasonsB = {}
        for i in t_hq[reachedB]:
            reasonsB[lh[i]['reason']] = reasonsB.get(lh[i]['reason'], 0) + 1
        elB = np.array(sorted(i for i, r in lh.items() if r['eligible']), np.int64)
        brB = {}
        for i in elB:
            brB[branch_name(lh[i])] = brB.get(branch_name(lh[i]), 0) + 1
        gB = np.array([lh[i]['g'] for i in elB])
        floB = np.array([lh[i]['floored'] for i in elB])
        acted = {arm: np.array([i in lb[arm] and lb[arm][i]['eligible'] == 1 for i in elB]) for arm in lb}
        lsdv, lsdf = {}, {}
        for arm in armsB:
            lsdv[arm], actR = lsd_frames(Y[arm], R)
            lsdf[arm], actRf = lsd_frames(Yf[arm], Rf)
        mags_ref = spec40(align_flat(Rf), elB)
        bdb_ref = band_db(mags_ref)
        bark_d, tonal, tonal_p, bdb = {}, {}, {}, {}
        for arm in armsB:
            mg = spec40(align_flat(Yf[arm]), elB)
            bdb[arm] = band_db(mg)
            bark_d[arm] = np.sqrt(np.mean((bdb[arm] - bdb_ref)**2, axis=1))
            tonal[arm] = tonal_share(mg, mags_ref)
            tonal_p[arm] = tonal_share(mg, mags_ref, tol_db=None)
        sh = shuf[cap]
        pos = {int(f): j for j, f in enumerate(elB)}
        dj = np.array([pos[int(d)] for d in sh['donor']])
        chance = dict(tonal=tonal_share(mags_ref[dj], mags_ref), tonal_pos=tonal_share(mags_ref[dj], mags_ref, tol_db=None))
        np.savez_compressed(WORK/f'{cap}_B_band_db.npz', frames=elB, ref=bdb_ref.astype(np.float32),
                            **{arm: bdb[arm].astype(np.float32) for arm in armsB}, edges_hz=BARK_EDGES)
        actT = actR[elB]
        clsT = np.array([lh[i]['clas'] for i in elB])
        tab = {}
        for arm in armsB:
            off = (bdb[arm] - bdb_ref)[actT].mean(0)
            tab[arm] = dict(lsd_db=round(float(lsdv[arm][elB][actT].mean()), 4),
                            lsd_file_frames_db=round(float(lsdf[arm][elB][actRf[elB]].mean()), 4),
                            bark_db=round(float(bark_d[arm][actT].mean()), 4),
                            tonal_share=round(float(np.nanmean(tonal[arm][actT])), 4),
                            tonal_position_only=round(float(np.nanmean(tonal_p[arm][actT])), 4),
                            band_offset_db=[round(float(x), 3) for x in off],
                            mean_band_offset_db=round(float(off.mean()), 4),
                            mean_abs_band_offset_db=round(float(np.abs(off).mean()), 4),
                            acted_on_h3_frames=int(acted[arm].sum()) if arm in acted else 0)
        tab['chance_unrelated_reference_frame'] = dict(tonal_share=round(float(np.nanmean(chance['tonal'][actT])), 4),
                                                       tonal_position_only=round(float(np.nanmean(chance['tonal_pos'][actT])), 4))
        bycls = {}
        for c in np.unique(clsT):
            m = actT & (clsT == c)
            bycls[CLASS[int(c)]] = {arm: dict(frames=int(m.sum()), lsd_db=round(float(lsdv[arm][elB][m].mean()), 4),
                                              bark_db=round(float(bark_d[arm][m].mean()), 4)) for arm in armsB}
        whole = {}
        evenm = tl['keepB'] & actR
        tmask = np.zeros(n, bool)
        tmask[tgt] = True
        for arm in armsB:
            whole[arm] = dict(all_frames_lsd_db=round(float(lsdv[arm][acc & actR].mean()), 4),
                              all_frames_lsd_file_frames_db=round(float(lsdf[arm][acc & actRf].mean()), 4),
                              all_target_slots_lsd_db=round(float(lsdv[arm][tmask & actR].mean()), 4),
                              even_cycle_role0_lsd_vs_ref_db=round(float(lsdv[arm][evenm].mean()), 4))
        dmg = {}
        vk = {}
        for arm in armsB[1:]:
            v, actK = lsd_frames(Y[arm], Y['keyed'])
            vk[arm] = v
            m = tl['keepB'] & actK
            dmg[arm] = dict(lsd_vs_keyed_db=round(float(v[m].mean()), 4), frames=int(m.sum()),
                            frames_changed=int((tl['keepB'] & np.any(Y[arm] != Y['keyed'], axis=1)).sum()),
                            lsd_vs_ref_minus_keyed_vs_ref_db=round(float((lsdv[arm][evenm] - lsdv['keyed'][evenm]).mean()), 5))
            per[f'B_{cap}_{arm}_even_lsd_vs_keyed'] = v[tl['keepB']].astype(np.float32)
        per[f'B_{cap}_even_frames'] = np.flatnonzero(tl['keepB'])
        unm = dict(pcm_identical=bool(np.array_equal(Y['h3'], Y['h3_unmasked'])),
                   max_abs_diff=int(np.abs(Y['h3'].astype(int) - Y['h3_unmasked']).max()),
                   eligible_sets_equal=bool({i for i, r in lb['h3_unmasked'].items() if r['eligible']} == set(elB.tolist())))
        anc_out = {}
        for i in elB:
            rr = lb['h3_anchor'][i]['reason'] if i in lb['h3_anchor'] else 'not_reached'
            anc_out[rr] = anc_out.get(rr, 0) + 1
        B_out[cap] = dict(
            targets=int(len(tgt)), target_hq_words_F8_to_FB=int(np.isin(toct, HQ_ALL).sum()),
            target_F8_F9=int(len(t_hq)), target_previous_exact_not_HQ=int((~np.isin(prevB, HQ_ALL)).sum()),
            target_F8_F9_not_reaching_hook=int((~reachedB).sum()),
            reasons_among_reached=reasonsB, eligible=int(len(elB)), eligible_active=int(actT.sum()),
            eligible_classes={CLASS[int(c)]: int((clsT == c).sum()) for c in np.unique(clsT)},
            concealment_branch=brB, plc_gain_g_db=stats(20*np.log10(gB)), n_bands_floored=stats(floB),
            frames_with_a_floored_band=int((floB > 0).sum()),
            assert264_rows=sum(1 for arm in lb for r in lb[arm].values() if r['reason'] == 'assert264'),
            arms_on_h3_frames=tab, by_class=bycls, slot_classes=whole, damage_even_cycle_exact_slots=dmg,
            h3_unmasked_check=unm,
            h3_shuf=dict(distance_frames=stats(np.abs(sh['donor'] - sh['target'])), distinct_donors=int(len(np.unique(sh['donor'])))),
            h3_anchor_outcome=anc_out)
        for arm in armsB:
            per[f'B_{cap}_{arm}_lsd'] = lsdv[arm][elB].astype(np.float32)
            per[f'B_{cap}_{arm}_lsd_file'] = lsdf[arm][elB].astype(np.float32)
            per[f'B_{cap}_{arm}_bark'] = bark_d[arm].astype(np.float32)
            per[f'B_{cap}_{arm}_tonal'] = tonal[arm].astype(np.float32)
            per[f'B_{cap}_{arm}_tonal_pos'] = tonal_p[arm].astype(np.float32)
            per[f'B_{cap}_{arm}_even_lsd_vs_ref'] = lsdv[arm][tl['keepB']].astype(np.float32)
        per[f'B_{cap}_frames'] = elB
        per[f'B_{cap}_active'] = actT
        per[f'B_{cap}_active_file'] = actRf[elB]
        per[f'B_{cap}_class'] = clsT.astype(np.int8)
        per[f'B_{cap}_group'] = grp[elB]
        per[f'B_{cap}_plc_gain_g'] = gB.astype(np.float32)
        per[f'B_{cap}_shuf_donor'] = sh['donor']
        for arm in lb:
            per[f'B_{cap}_{arm}_acted'] = acted[arm]
        pooled['grp'].append(grp[elB][actT])
        pooled['cap'].append(np.full(int(actT.sum()), CAPNUM[cap]))
        pooled['lsd'].append({arm: lsdv[arm][elB][actT] for arm in armsB})
        pooled['lsd_file'].append({arm: lsdf[arm][elB][actT] for arm in armsB})
        pooled['bark'].append({arm: bark_d[arm][actT] for arm in armsB})
        pooled['tonal'].append({arm: tonal[arm][actT] for arm in armsB})
        pooled['tonal_pos'].append({arm: tonal_p[arm][actT] for arm in armsB})
        ev = np.flatnonzero(evenm)
        pooled_even['grp'].append(grp[ev])
        pooled_even['lsd_ref'].append({arm: lsdv[arm][ev] for arm in armsB})
        pooled_even['lsd_keyed'].append({arm: vk[arm][ev] for arm in armsB[1:]})

    # ------------------------------------------------------------- paired bootstrap (B)
    G = np.concatenate(pooled['grp'])
    capv = np.concatenate(pooled['cap'])
    M = {k: {arm: np.concatenate([d[arm] for d in pooled[k]]) for arm in armsB} for k in KB}
    comps = [('h3', 'keyed'), ('h3', 'plc_gain'), ('h3', 'h3_shuf'), ('h3', 'h3_anchor'), ('h3', 'h3_noise'),
             ('plc_gain', 'keyed'), ('h3_anchor', 'keyed'), ('oracle', 'h3')]
    boot = {}
    for scope, sel in (('pooled', np.ones(len(G), bool)),) + tuple((c, capv == CAPNUM[c]) for c in CAPS):
        boot[scope] = {f'{k}:{x}-{y}': block_boot(M[k][x][sel] - M[k][y][sel], G[sel], a.boot, [MASK_SEED, 99])
                       for k in KB for x, y in comps}
    means = {arm: {k: round(float(np.nanmean(M[k][arm])), 4) for k in KB} for arm in armsB}
    GE = np.concatenate(pooled_even['grp'])
    dmg_boot = {}
    for arm in ('plc_gain', 'h3', 'h3_noise', 'h3_shuf', 'h3_anchor', 'oracle'):
        dmg_boot[f'lsd_vs_ref:{arm}-keyed'] = block_boot(np.concatenate([d[arm] - d['keyed'] for d in pooled_even['lsd_ref']]),
                                                         GE, a.boot, [MASK_SEED, 98])
        dmg_boot[f'lsd_vs_keyed:{arm}-null_eps'] = block_boot(
            np.concatenate([d[arm] - d['null_eps'] for d in pooled_even['lsd_keyed']]), GE, a.boot, [MASK_SEED, 97])
    GA = np.concatenate(pooled_A0['grp'])
    dmgA = {}
    for arm in ('plc_gain', 'h3', 'h3_noise', 'h3_anchor'):
        dmgA[f'role0_lsd_vs_keyed:{arm}-null_eps'] = block_boot(
            np.concatenate([d[arm] - d['null_eps'] for d in pooled_A0['lsd_keyed']]), GA, a.boot, [MASK_SEED, 96])
    res['A_real_role1'] = dict(
        condition='role 0 GOOD exact; role 1 LOST with side bits = its real word (j0..j4 unmasked, j5..j10 ciphertext); '
                  'roles 2-3 LOST. No truth: arms are compared with keyed only (descriptive change and damage). '
                  'null_eps = t_audio_q *= 1 + FLT_EPSILON on the same frames (mode 5, H3_T5_CTRL=1): the floor of change '
                  'that any perturbation of these frames causes downstream.',
        framing='per-slot metrics on decoder-aligned frames (frame i = PCM samples 640i-74 .. 640i+565, i.e. decoder frame i '
                'exactly); lsd_file_frames_db uses the project convention (file samples 640i..640i+639, which put the first '
                '74 samples of decoder frame i+1 into slot i)',
        stage0_comparison='Stage 0 (pointer rule only, TRANSIENT counted eligible, decoder routing not considered): '
                          '8,564 of 8,635 role-1 HQ words (F8-FB) eligible',
        captures=A_out,
        pooled=dict(role1_hq_words_F8_to_FB=sum(v['role1_hq_words_F8_to_FB'] for v in A_out.values()),
                    role1_F8_F9=sum(v['role1_F8_F9'] for v in A_out.values()),
                    role1_FA=sum(v['role1_FA'] for v in A_out.values()),
                    not_reaching_hook=sum(v['role1_F8_F9_not_reaching_hook'] for v in A_out.values()),
                    transient=sum(v['reasons_among_reached'].get('transient', 0) for v in A_out.values()),
                    ptr_limit=sum(v['reasons_among_reached'].get('ptr_limit', 0) for v in A_out.values()),
                    config=sum(v['reasons_among_reached'].get('config', 0) for v in A_out.values()),
                    eligible=sum(v['eligible'] for v in A_out.values())),
        damage_role0_bootstrap=dmgA)
    res['B_pseudo_hidden'] = dict(
        condition='even-cycle role 0 GOOD; odd-cycle role 0 = targets, LOST with side bits = exact word with j5..j10 '
                  'XORed by a random byte per (group, octet); every other slot LOST. Reference = targets GOOD (stream A). '
                  'A target is the 4th frame of a 7-frame erasure (3 lost frames before it; prev_bfi = 1, phase ECU on a '
                  'prototype taken at the exact word 4 frames earlier, parse state left by that word): harder than real '
                  'role 1, which follows an exact frame. h3_anchor here uses a word 4 frames (80 ms) old, not 1 frame.',
        framing='decoder-aligned frames as in A; lsd_file = project file-frame convention; bark/tonal on 40 ms Hann windows '
                'centred on the decoder frame',
        bark_band_edges_hz=[round(float(x), 1) for x in BARK_EDGES],
        captures=B_out,
        pooled_means_on_h3_frames_active=means,
        paired_block_bootstrap=dict(note='difference x - y of the per-frame metric on target frames where h3 acted and the '
                                         'reference frame is active; LSD and Bark lower is better, tonal shares higher is '
                                         'better; blocks = groups (capture, counter)', results=boot),
        damage_even_cycle_bootstrap=dmg_boot)
    res['commands'] = ['python3 examples/dec03/h3/build_h3.py',
                       'nice -n 15 work/venv311/bin/python examples/dec03/h3/pilot_dev.py --jobs 2']
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n')
    np.savez_compressed(OUT_NPZ, **per, bark_edges_hz=BARK_EDGES)
    print(json.dumps(dict(means=means, boot=boot['pooled']), indent=1))


def read_words(g192_u2, n):
    """Words (n, 33) of a G.192 stream as uint16 array (lost frames zero)."""
    out = np.zeros((n, 33), np.uint8)
    k, i = 0, 0
    while k < len(g192_u2):
        sync, nb = int(g192_u2[k]), int(g192_u2[k + 1])
        if sync == 0x6B21:
            out[i] = np.packbits(g192_u2[k + 2:k + 2 + nb] == 0x81)
        k += 2 + nb
        i += 1
    assert i == n
    return out


if __name__ == '__main__':
    main()
