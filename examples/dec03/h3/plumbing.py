#!/usr/bin/env python3
"""Plumbing tests T0-T6 of the H3 decoder hook (consult memo a7dbee1, "H3 decoder-hook specification").

    python3 examples/dec03/h3/build_h3.py
    work/venv311/bin/python examples/dec03/h3/plumbing.py [--jobs 2] [--keep-pcm]

Decoders: work/h3/EVS_dec_h3 (the hook) and work/evs_gcc_independent/EVS_dec (stock), both run as
`nice -n 15 DEC -q 32 in.192 out.raw`, at most --jobs (<= 2) at once. Development data only:
  DEV   the Stage-0 streams in work/hq-stage0/streams/ (built from work/devsets DEV data only):
        dev*_A.192 = role 0 exact, every other slot erased; dev*_B.192 = A plus role 1 good with j0..j4
        unmasked and j5..j10 left as ciphertext. A role-1 frame is one that is good in B and lost in A;
        its B word is the real role-1 word (word bits >= 128 garbage), which is exactly what H3 gets.
  SYN   examples/dec03/h3/synth_music.py (480 s of numpy-generated music-like audio, no recording),
        encoded with EVS_cod -q -max_band SWB 13200 32. All words are known. "Role-1-like" = every frame
        with index % 4 == 1 is written LOST in G.192 and its true word is given as side bits.

Tests (pass criteria from the memo):
  T0  hook compiled in, mode 0 everywhere (no H3_SIDE; and a side file with mode 0 on every frame):
      PCM byte-identical to stock on DEV A (and B) and SYN.
  T1  the transform of steps 1 and 9 (h3_dct4: orthonormal DCT-IV, length 640, double precision) and
      stock edct(): each self-inverse at unit scale, and h3_dct4 equal to edct, on random vectors and
      on real lost frames; edct(wtda_audio) and h3_dct4(wtda_audio) against t_audio_q on good long-block
      HQ frames: relative error < 1e-5 everywhere.
  T2  oracle (mode 4) on a snapshot before the stock hq_lr_dec() on every good HQ 0xF8/0xF9 frame, side
      bits = the frame's own word, memcmp of yout: identical on every NORMAL/HARMONIC frame of DEV A and
      SYN, and PCM byte-identical to stock.
  T3  modes 1, 2, 3 on every role-1(-like) frame: the next_bit_pos == 264 assert never fires (the
      decoder aborts if it does) and every eligible frame ends at 264. Also with H3_ROLE1_PTR_LIMIT=0
      and, on SYN, with the lost phase moved to index % 4 = 0, 2, 3 (coverage).
  T4  planted positive: mode 1 with C replaced by the oracle's core spectrum (after noise filling;
      also before it, H3_T4_SRC=org), on good frames (log only) and on SYN role-1-like lost frames:
      g_k within +-0.5 dB in bands with pulses (the memo's rule, judged as pass_); offsets in
      noise-filled bands reported. Also judged, separately (plumbing_criterion_met): |g_k| <= 0.1 dB in
      pulse bands the decoder renders at exactly E[k] (no gain tweak, fine gain or noise filling).
  T5  mode 5 (steps 1 and 9, C below bin 568, X above) on every role-1(-like) frame of the stream at
      once: whole-stream PCM within 1 LSB of the stock concealment of the same stream. Reported beside
      it, not part of the criterion: the same runs with the stock float edct() round trip
      (H3_T5_EDCT=1) and with t_audio_q *= 1 + FLT_EPSILON (H3_T5_CTRL=1), which show how far the
      decoder spreads a perturbation of float size.
  T6  mode 2 with E := S (H3_T6=1): every eligible frame logs g = 1 exactly and the PCM is
      byte-identical to the stock concealment.
Informational (not a test, synthetic only): A1 low-band LSD (score_music.lsd) of the SYN role-1-like
arms against the all-good SYN decode.

Writes examples/dec03/h3/plumbing.json; per-run logs stay in work/h3/plumbing/.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
H3 = ROOT/'work/h3/EVS_dec_h3'
STOCK = ROOT/'work/evs_gcc_independent/EVS_dec'
COD = ROOT/'work/evs_gcc_independent/EVS_cod'
STREAMS = ROOT/'work/hq-stage0/streams'
WORK = ROOT/'work/h3/plumbing'
OUT_JSON = HERE/'plumbing.json'
HOP, RATE = 640, 32000
DEC_DELAY = 74      # NS2SA(32000, get_delay(DEC, 32000) + 0.5f) = 2.3125 ms: decoder frame f is file samples f*640-74 ..
HQ_OCTETS = (0xF8, 0xF9)
CLASS = {0: 'NORMAL', 1: 'TRANSIENT', 2: 'HARMONIC', 3: 'HVQ', -1: 'unparsed'}


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read_g192(path):
    d = np.fromfile(path, '<u2')
    good, words = [], []
    k, n = 0, len(d)
    while k < n:
        sync, nb = int(d[k]), int(d[k + 1])
        bits = d[k + 2:k + 2 + nb]
        if sync == 0x6B21 and nb == 264:
            good.append(True)
            words.append(np.packbits(bits == 0x81))
        else:
            assert sync == 0x6B20 and nb == 0, (path, k, sync, nb)
            good.append(False)
            words.append(np.zeros(33, np.uint8))
        k += 2 + nb
    return np.array(good), np.array(words, np.uint8)


def write_g192(path, words, keep):
    """Same format as scripts/group_key_audit.write_g192 (lost frames are 0x6B20 with length 0)."""
    bits = np.unpackbits(words, axis=1)
    with open(path, 'wb') as f:
        for b, k in zip(bits, keep):
            if k:
                f.write(np.array([0x6B21, 264], '<u2').tobytes())
                f.write(np.where(b, 0x81, 0x7F).astype('<u2').tobytes())
            else:
                f.write(np.array([0x6B20, 0], '<u2').tobytes())


def write_side(path, idx, mode, words):
    """Fixed records {uint32 LE frame_index, uint8 mode, uint8 word[33]}."""
    idx = np.asarray(idx, np.int64)
    mode = np.broadcast_to(np.asarray(mode, np.uint8), idx.shape)
    with open(path, 'wb') as f:
        for i, m in zip(idx, mode):
            f.write(struct.pack('<IB', int(i), int(m)) + words[i].tobytes())
    return path


def run(binary, stream, out, env=None, allow_fail=False):
    e = dict(os.environ)
    for k in list(e):
        if k.startswith('H3_'):
            del e[k]
    e.update({k: str(v) for k, v in (env or {}).items()})
    t = time.time()
    r = subprocess.run(['nice', '-n', '15', str(binary), '-q', '32', str(stream), str(out)], env=e,
                       capture_output=True, timeout=7200)
    if r.returncode and not allow_fail:
        raise RuntimeError(f'{binary.name} {stream.name} {env}: rc={r.returncode}\n' + r.stderr.decode(errors='replace')[-2000:])
    return dict(rc=r.returncode, seconds=round(time.time() - t, 1), stderr_tail=r.stderr.decode(errors='replace')[-600:])


def pcm(p):
    return np.fromfile(p, '<i2')


def read_log(p):
    with open(p) as f:
        return list(csv.DictReader(f))


def read_tlog(p):
    rows = {}
    with open(p) as f:
        for line in f:
            parts = line.rstrip('\n').split(',')
            rows.setdefault(parts[0], []).append(parts[1:])
    return rows


def lsd(x, ref):
    """A1 low-band LSD exactly as examples/dec02/keyed-music/score_music.py lsd() (frames of 640)."""
    x, ref = x.astype(np.float32), ref.astype(np.float32)
    active = np.sum(ref**2, axis=1) > HOP*(32768*10**(-60/20))**2
    win = np.hanning(HOP).astype(np.float32)
    db = lambda f: 20*np.log10(np.abs(np.fft.rfft(f[active]*win, axis=1)) + 1)
    err = db(x) - db(ref)
    f = np.fft.rfftfreq(HOP, 1/RATE)
    return float(np.sqrt(np.mean(err[:, (f >= 50) & (f < 8000)]**2, axis=1)).mean()), int(active.sum())


def stats(v):
    v = np.asarray(v, float)
    if not len(v):
        return dict(n=0)
    return dict(n=int(len(v)), mean=round(float(v.mean()), 4), median=round(float(np.median(v)), 4),
                p5=round(float(np.percentile(v, 5)), 4), p95=round(float(np.percentile(v, 95)), 4),
                min=round(float(v.min()), 4), max=round(float(v.max()), 4))


class Jobs:
    def __init__(self, n):
        self.ex = ThreadPoolExecutor(max_workers=n)
        self.f = {}

    def add(self, name, *a, **k):
        assert name not in self.f, name
        self.f[name] = self.ex.submit(run, *a, **k)

    def get(self, name):
        return self.f[name].result()

    def wait(self):
        return {k: v.result() for k, v in self.f.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--keep-pcm', action='store_true')
    a = ap.parse_args()
    assert 1 <= a.jobs <= 2, 'at most two decoder processes at once'
    for d in ('in', 'pcm', 'log', 'side'):
        (WORK/d).mkdir(parents=True, exist_ok=True)
    P = lambda name: WORK/'pcm'/(name + '.raw')
    L = lambda name: WORK/'log'/(name + '.csv')
    T = lambda name: WORK/'log'/(name + '.test')
    S = lambda name: WORK/'side'/(name + '.side')
    build = json.loads((HERE/'build.json').read_text())
    assert sha_file(H3) == build['binary_sha256'], 'binary does not match build.json; rerun build_h3.py'
    res = dict(binary=build['binary'], binary_sha256=build['binary_sha256'], patch_sha256=build['patch_sha256'],
               stock=str(STOCK.relative_to(ROOT)), stock_sha256=sha_file(STOCK), encoder_sha256=sha_file(COD),
               spec='HQ music consult memo (docs/consult/) at commit a7dbee1, "H3 decoder-hook specification"')

    # ------------------------------------------------------------------ inputs
    dev = {}
    stream_files = sorted(p.name for p in STREAMS.iterdir() if p.suffix == '.192')
    res['dev_streams_listed'] = stream_files
    for c in ('dev0448', 'dev1246'):
        A, B = STREAMS/f'{c}_A.192', STREAMS/f'{c}_B.192'
        ga, wa = read_g192(A)
        gb, wb = read_g192(B)
        assert len(ga) == len(gb) and np.array_equal(wa[ga], wb[ga]) and np.all(gb[ga])
        r1 = np.flatnonzero(gb & ~ga)
        dev[c] = dict(A=A, B=B, good=ga, words=wa, r1=r1, r1words=wb)
        res.setdefault('inputs', {})[c] = dict(
            A=str(A.relative_to(ROOT)), A_sha256=sha_file(A), B=str(B.relative_to(ROOT)), B_sha256=sha_file(B),
            frames=int(len(ga)), role0_good=int(ga.sum()), role1_words=int(len(r1)),
            role0_hq=int(np.isin(wa[ga, 0], HQ_OCTETS).sum()), role1_hq=int(np.isin(wb[r1, 0], HQ_OCTETS).sum()))

    syn_raw, syn_192 = WORK/'in/syn.raw', WORK/'in/syn.192'
    if not syn_192.exists():
        subprocess.run(['nice', '-n', '15', sys.executable, '-I', str(HERE/'synth_music.py'), str(syn_raw)], check=True,
                       capture_output=True)
        subprocess.run(['nice', '-n', '15', str(COD), '-q', '-max_band', 'SWB', '13200', '32', str(syn_raw), str(syn_192)],
                       check=True, capture_output=True)
    sg, sw = read_g192(syn_192)
    assert sg.all()
    N = len(sg)
    idx = np.arange(N)
    syn_r = {}
    for ph in (1, 0, 2, 3):
        p = WORK/f'in/syn_r{ph}.192'
        write_g192(p, sw, idx % 4 != ph)
        syn_r[ph] = p
    res['inputs']['syn'] = dict(generator='examples/dec03/h3/synth_music.py (= a7dbee1 docs/consult/hq-music-trace/synth_music.py)',
                                pcm_sha256=sha_file(syn_raw), g192=str(syn_192.relative_to(ROOT)), g192_sha256=sha_file(syn_192),
                                encoder_cmd='EVS_cod -q -max_band SWB 13200 32 syn.raw syn.192', frames=int(N),
                                octets={hex(o): int((sw[:, 0] == o).sum()) for o in np.unique(sw[:, 0])},
                                hq_classes={CLASS[c]: int(((sw[:, 0] >> 0 & 1)*2 + (sw[:, 1] >> 7) == c)[np.isin(sw[:, 0], HQ_OCTETS)].sum())
                                            for c in range(4)})

    J = Jobs(a.jobs)
    # ------------------------------------------------------------------ stock references
    for c in dev:
        J.add(f'stock_{c}_A', STOCK, dev[c]['A'], P(f'stock_{c}_A'))
        J.add(f'stock_{c}_B', STOCK, dev[c]['B'], P(f'stock_{c}_B'))
    J.add('stock_syn', STOCK, syn_192, P('stock_syn'))
    J.add('stock_syn_r1', STOCK, syn_r[1], P('stock_syn_r1'))

    # ------------------------------------------------------------------ T0
    every = lambda n: np.arange(n)
    for c in dev:
        J.add(f't0_{c}_A_noenv', H3, dev[c]['A'], P(f't0_{c}_A_noenv'))
        J.add(f't0_{c}_A_mode0', H3, dev[c]['A'], P(f't0_{c}_A_mode0'),
              env=dict(H3_SIDE=write_side(S(f'mode0_{c}'), every(len(dev[c]['good'])), 0, dev[c]['words']),
                       H3_LOG=L(f't0_{c}_A_mode0')))
        J.add(f't0_{c}_B_noenv', H3, dev[c]['B'], P(f't0_{c}_B_noenv'))
    J.add('t0_syn_noenv', H3, syn_192, P('t0_syn_noenv'))
    J.add('t0_syn_mode0', H3, syn_192, P('t0_syn_mode0'),
          env=dict(H3_SIDE=write_side(S('mode0_syn'), idx, 0, sw), H3_LOG=L('t0_syn_mode0')))
    J.add('t0_syn_r1_mode0', H3, syn_r[1], P('t0_syn_r1_mode0'),
          env=dict(H3_SIDE=write_side(S('mode0_syn_r1'), idx[idx % 4 == 1], 0, sw), H3_LOG=L('t0_syn_r1_mode0')))

    # ------------------------------------------------------------------ T1
    J.add('t1_syn_r1', H3, syn_r[1], P('t1_syn_r1'), env=dict(H3_T1_CHECK=1, H3_TESTLOG=T('t1_syn_r1')))
    J.add('t1_dev0448', H3, dev['dev0448']['A'], P('t1_dev0448'), env=dict(H3_T1_CHECK=1, H3_TESTLOG=T('t1_dev0448')))

    # ------------------------------------------------------------------ T2
    for c in dev:
        g = np.flatnonzero(dev[c]['good'])
        J.add(f't2_{c}', H3, dev[c]['A'], P(f't2_{c}'),
              env=dict(H3_ORACLE_CHECK=1, H3_SIDE=write_side(S(f'oracle_{c}'), g, 4, dev[c]['words']), H3_TESTLOG=T(f't2_{c}')))
    J.add('t2_syn', H3, syn_192, P('t2_syn'),
          env=dict(H3_ORACLE_CHECK=1, H3_SIDE=write_side(S('oracle_syn'), idx, 4, sw), H3_TESTLOG=T('t2_syn')))

    # ------------------------------------------------------------------ T3, T5, T6 (role-1 frames)
    r1side = {}
    for c in dev:
        for m in (1, 2, 3, 5):
            r1side[(c, m)] = write_side(S(f'r1_{c}_m{m}'), dev[c]['r1'], m, dev[c]['r1words'])
    for m in (1, 2, 3, 4, 5):
        r1side[('syn', m)] = write_side(S(f'r1_syn_m{m}'), idx[idx % 4 == 1], m, sw)
    t3runs = []
    for m in (1, 2, 3):
        for c in dev:
            n = f't3_{c}_m{m}'
            J.add(n, H3, dev[c]['A'], P(n), env=dict(H3_SIDE=r1side[(c, m)], H3_LOG=L(n)), allow_fail=True)
            t3runs.append((n, c, m, 128))
        n = f't3_syn_m{m}'
        J.add(n, H3, syn_r[1], P(n), env=dict(H3_SIDE=r1side[('syn', m)], H3_LOG=L(n)), allow_fail=True)
        t3runs.append((n, 'syn', m, 128))
    for c in list(dev) + ['syn']:
        n = f't3_{c}_m1_nolimit'
        J.add(n, H3, dev[c]['A'] if c in dev else syn_r[1], P(n),
              env=dict(H3_SIDE=r1side[(c, 1)], H3_LOG=L(n), H3_ROLE1_PTR_LIMIT=0), allow_fail=True)
        t3runs.append((n, c, 1, 0))
    for ph in (0, 2, 3):
        n = f't3_syn_phase{ph}_m1'
        J.add(n, H3, syn_r[ph], P(n), env=dict(H3_SIDE=write_side(S(f'phase{ph}_syn_m1'), idx[idx % 4 == ph], 1, sw),
                                                H3_LOG=L(n), H3_ROLE1_PTR_LIMIT=0), allow_fail=True)
        t3runs.append((n, f'syn_phase{ph}', 1, 0))
    J.add('oracle_syn_r1', H3, syn_r[1], P('oracle_syn_r1'), env=dict(H3_SIDE=r1side[('syn', 4)], H3_LOG=L('oracle_syn_r1')))

    for c in dev:
        J.add(f't5_{c}', H3, dev[c]['A'], P(f't5_{c}'), env=dict(H3_SIDE=r1side[(c, 5)], H3_LOG=L(f't5_{c}')))
        J.add(f't6_{c}', H3, dev[c]['A'], P(f't6_{c}'), env=dict(H3_SIDE=r1side[(c, 2)], H3_LOG=L(f't6_{c}'), H3_T6=1))
    J.add('t5_syn', H3, syn_r[1], P('t5_syn'), env=dict(H3_SIDE=r1side[('syn', 5)], H3_LOG=L('t5_syn')))
    for c in dev:
        J.add(f't5c_{c}', H3, dev[c]['A'], P(f't5c_{c}'), env=dict(H3_SIDE=r1side[(c, 5)], H3_T5_CTRL=1))
    J.add('t5c_syn', H3, syn_r[1], P('t5c_syn'), env=dict(H3_SIDE=r1side[('syn', 5)], H3_T5_CTRL=1))
    for c in dev:
        J.add(f't5e_{c}', H3, dev[c]['A'], P(f't5e_{c}'), env=dict(H3_SIDE=r1side[(c, 5)], H3_T5_EDCT=1))
    J.add('t5e_syn', H3, syn_r[1], P('t5e_syn'), env=dict(H3_SIDE=r1side[('syn', 5)], H3_T5_EDCT=1))
    J.add('t6_syn', H3, syn_r[1], P('t6_syn'), env=dict(H3_SIDE=r1side[('syn', 2)], H3_LOG=L('t6_syn'), H3_T6=1))

    # ------------------------------------------------------------------ T4
    for c in dev:
        g = np.flatnonzero(dev[c]['good'])
        J.add(f't4g_{c}', H3, dev[c]['A'], P(f't4g_{c}'),
              env=dict(H3_T4=1, H3_SIDE=write_side(S(f't4g_{c}'), g, 1, dev[c]['words']), H3_TESTLOG=T(f't4g_{c}')))
    side_t4g_syn = write_side(S('t4g_syn'), idx, 1, sw)
    J.add('t4g_syn', H3, syn_192, P('t4g_syn'), env=dict(H3_T4=1, H3_SIDE=side_t4g_syn, H3_TESTLOG=T('t4g_syn')))
    J.add('t4g_syn_org', H3, syn_192, P('t4g_syn_org'),
          env=dict(H3_T4=1, H3_T4_SRC='org', H3_SIDE=side_t4g_syn, H3_TESTLOG=T('t4g_syn_org')))
    J.add('t4l_syn', H3, syn_r[1], P('t4l_syn'),
          env=dict(H3_T4=1, H3_SIDE=r1side[('syn', 1)], H3_TESTLOG=T('t4l_syn'), H3_LOG=L('t4l_syn')))
    J.add('t4l_syn_org', H3, syn_r[1], P('t4l_syn_org'),
          env=dict(H3_T4=1, H3_T4_SRC='org', H3_SIDE=r1side[('syn', 1)], H3_TESTLOG=T('t4l_syn_org'), H3_LOG=L('t4l_syn_org')))

    runs = J.wait()
    res['runs'] = {k: dict(rc=v['rc'], seconds=v['seconds']) for k, v in runs.items()}
    hashes = {k: sha_file(P(k)) for k in runs}
    res['pcm_sha256'] = hashes
    same = lambda x, y: hashes[x] == hashes[y]

    # ------------------------------------------------------------------ T0 evaluation
    t0 = {}
    for c in dev:
        t0[f'{c}_A_noenv'] = same(f't0_{c}_A_noenv', f'stock_{c}_A')
        t0[f'{c}_A_mode0_side'] = same(f't0_{c}_A_mode0', f'stock_{c}_A') and len(read_log(L(f't0_{c}_A_mode0'))) == 0
        t0[f'{c}_B_noenv'] = same(f't0_{c}_B_noenv', f'stock_{c}_B')
    t0['syn_noenv'] = same('t0_syn_noenv', 'stock_syn')
    t0['syn_mode0_side'] = same('t0_syn_mode0', 'stock_syn')
    t0['syn_r1_mode0_side'] = same('t0_syn_r1_mode0', 'stock_syn_r1')
    res['T0'] = dict(byte_identical=t0, pass_=all(t0.values()))

    # ------------------------------------------------------------------ T1 evaluation
    t1 = {}
    for n in ('t1_syn_r1', 't1_dev0448'):
        tl = read_tlog(T(n))
        d = {}
        # T1R/T1L: id, edct round trip, norm (ratio | frame), h3_dct4 round trip, h3_dct4 vs edct, samples not returned exactly
        # T1G: frame, edct(wtda) vs t_audio_q, norm, h3_dct4(wtda) vs t_audio_q
        cols = {'T1R': {'edct_round_trip': 1, 'h3_round_trip': 3, 'h3_vs_edct': 4},
                'T1L': {'edct_round_trip': 1, 'h3_round_trip': 3, 'h3_vs_edct': 4},
                'T1G': {'edct_wtda_vs_t_audio_q': 1, 'h3_wtda_vs_t_audio_q': 3}}
        for tag, cc in cols.items():
            rows = tl.get(tag, [])
            d[tag] = dict(n=len(rows))
            for name, j in cc.items():
                e = np.array([float(r[j]) for r in rows]) if rows else np.zeros(0)
                d[tag][name] = dict(max_relerr=float(e.max()) if len(e) else None, median_relerr=float(np.median(e)) if len(e) else None)
            if tag in ('T1R', 'T1L') and rows:
                d[tag]['h3_round_trip_samples_not_exact_in_float'] = int(sum(int(r[5]) for r in rows))
            if tag == 'T1R' and rows:
                d[tag]['norm_ratio_edct'] = stats([float(r[2]) for r in rows])
        d['pcm_identical_to_stock'] = same(n, 'stock_syn_r1' if 'syn' in n else 'stock_dev0448_A')
        t1[n] = d
    t1pass = all(v[tag]['n'] > 0 and all(m['max_relerr'] < 1e-5 for k, m in v[tag].items() if isinstance(m, dict) and 'max_relerr' in m)
                 for v in t1.values() for tag in cols) and all(v['pcm_identical_to_stock'] for v in t1.values())
    res['T1'] = dict(runs=t1, criterion='relative L2 error < 1e-5 for every measure', pass_=bool(t1pass))

    # ------------------------------------------------------------------ T2 evaluation
    t2 = {}
    for c, words, good, ref in [(c, dev[c]['words'], dev[c]['good'], f'stock_{c}_A') for c in dev] + [('syn', sw, sg, 'stock_syn')]:
        tl = read_tlog(T(f't2_{c}'))
        rows = tl.get('T2', [])
        skips = tl.get('T2SKIP', [])
        expected = int((good & np.isin(words[:, 0], HQ_OCTETS)).sum())
        by = {}
        for r in rows:
            k = CLASS[int(r[1])]
            b = by.setdefault(k, dict(n=0, equal=0, bits_match=0, max_abs_diff=0.0))
            b['n'] += 1
            b['equal'] += int(r[3])
            b['bits_match'] += int(r[2])
            b['max_abs_diff'] = max(b['max_abs_diff'], float(r[4]))
        nh = [v for k, v in by.items() if k in ('NORMAL', 'HARMONIC')]
        ok = (all(v['equal'] == v['n'] and v['bits_match'] == v['n'] for v in nh) and len(rows) == expected
              and same(f't2_{c}', ref) and sum(v['n'] for v in nh) > 0)
        t2[c] = dict(expected_good_hq_f8_f9=expected, checked=len(rows), skipped=len(skips), by_class=by,
                     pcm_identical_to_stock=same(f't2_{c}', ref), pass_=bool(ok))
    res['T2'] = dict(streams=t2, pass_=all(v['pass_'] for v in t2.values()))

    # ------------------------------------------------------------------ T3 evaluation
    t3 = {}
    for n, c, m, lim in t3runs:
        rows = read_log(L(n))
        if c in dev:
            rec_idx, rec_words = dev[c]['r1'], dev[c]['r1words']
        else:
            ph = int(c[-1]) if 'phase' in c else 1
            rec_idx, rec_words = idx[idx % 4 == ph], sw
        hooked = {int(r['frame_index']) for r in rows}
        hq_rec = [i for i in rec_idx if rec_words[i, 0] in HQ_OCTETS]
        reasons = {}
        for r in rows:
            reasons[r['reason']] = reasons.get(r['reason'], 0) + 1
        el = [r for r in rows if r['eligible'] == '1']
        ptr_ok = all(int(r['ptr_end']) == 264 for r in el)
        cls = {}
        for r in el:
            cls[CLASS[int(r['class'])]] = cls.get(CLASS[int(r['class'])], 0) + 1
        ph_ecu = {}
        for r in el:
            key = f"ph_ecu_active={r['ph_ecu_active']},last_fec={r['last_fec']}"
            ph_ecu[key] = ph_ecu.get(key, 0) + 1
        d = dict(stream=c, mode=m, ptr_limit=lim, rc=runs[n]['rc'], side_records=int(len(rec_idx)),
                 side_records_hq_octet=len(hq_rec), hooked=len(rows),
                 hq_octet_not_reaching_hook=len([i for i in hq_rec if i not in hooked]),
                 eligible=len(el), reasons=reasons, eligible_classes=cls, concealment_branch=ph_ecu,
                 assert264_rows=reasons.get('assert264', 0), all_eligible_end_at_264=ptr_ok)
        if el:
            d['ptr_after_flags'] = stats([int(r['ptr_after_flags']) for r in el])
            d['n_bands_floored'] = stats([int(r['n_bands_floored']) for r in el])
            d['plc_gain_g_db'] = stats([20*np.log10(float(r['plc_gain_g'])) for r in el])
        d['pass_'] = bool(runs[n]['rc'] == 0 and ptr_ok and d['assert264_rows'] == 0 and len(el) > 0)
        t3[n] = d
    res['T3'] = dict(runs=t3, pass_=all(v['pass_'] for v in t3.values()))

    # ------------------------------------------------------------------ T4 evaluation
    def t4eval(name, where):
        tl = read_tlog(T(name))
        rows = [r for r in tl.get('T4', []) if r[0] == where]
        x = np.array([[float(v) for v in r[2:]] for r in rows]) if rows else np.zeros((0, 13))
        # columns: clas, k, a, b, npulses, E, S, g_db, S_pre, S_org, S_ni, E_pow = 2^band_energy, Ep (fixed point)
        clas, k, npl, E, S_, gdb, Spre, Sorg, Sni, Epow, Ep = (x[:, 0], x[:, 1], x[:, 4], x[:, 5], x[:, 6], x[:, 7], x[:, 8],
                                                                x[:, 9], x[:, 10], x[:, 11], x[:, 12])
        pulse = npl > 0
        with np.errstate(divide='ignore', invalid='ignore'):
            tweak = 10*np.log10(Epow/Spre)
            fg = 10*np.log10(Sorg/Spre)
            ni = 10*np.log10(Sni/Sorg)
            eperr = 10*np.log10(E/Epow)
            epfix = 10*np.log10(Ep/Epow)
        notweak = pulse & (np.abs(tweak) < 0.01)
        clean = notweak & (np.abs(fg) < 1e-3) & (ni < 1e-3)
        frames = len({(r[1]) for r in rows})
        snr = [float(r[3]) for r in tl.get('T4S', []) if r[0] == where]
        noise = ~pulse
        d = dict(frames=frames, bands=int(len(rows)), pulse_bands=int(pulse.sum()),
                 pulse_within_0p5dB=round(float(np.mean(np.abs(gdb[pulse]) <= 0.5)), 4) if pulse.any() else None,
                 pulse_g_db=stats(gdb[pulse]),
                 pulse_no_gain_tweak=dict(bands=int(notweak.sum()),
                                          within_0p5dB=round(float(np.mean(np.abs(gdb[notweak]) <= 0.5)), 4) if notweak.any() else None,
                                          g_db=stats(gdb[notweak])),
                 pulse_clean=dict(note='pulse bands without gain tweak, fine gain or noise filling in the band',
                                  bands=int(clean.sum()), g_db=stats(gdb[clean]),
                                  max_abs_g_db=round(float(np.abs(gdb[clean]).max()), 4) if clean.any() else None),
                 pulse_components_db=dict(gain_tweak=stats(tweak[pulse]), fine_gain=stats(fg[pulse]),
                                          noise_fill_in_pulse_band=stats(ni[pulse]), E_used_vs_pow2=stats(eperr[pulse])),
                 fixed_point_Ep=dict(note='Ep[] of hq_lr_dec() against 2^band_energy, all bands (why E is not Ep)',
                                     bands_Ep_zero=int((Ep == 0).sum()), off_by_more_than_0p1dB=int((np.abs(epfix[Ep > 0]) > 0.1).sum()),
                                     db_where_nonzero=stats(epfix[Ep > 0])),
                 noise_filled_bands=int(noise.sum()), noise_filled_g_db=stats(gdb[noise]),
                 noise_filled_g_db_by_band={int(b): stats(gdb[noise & (k == b)])['mean'] for b in np.unique(k[noise])},
                 h3_with_oracle_core_vs_oracle_yout_snr_db=stats(snr), t4x_rows=len(tl.get('T4X', [])),
                 by_class={CLASS[int(c)]: int((clas == c).sum()) for c in np.unique(clas)})
        return d
    t4 = {}
    for c in dev:
        t4[f'good_{c}'] = t4eval(f't4g_{c}', 'G')
        t4[f'good_{c}']['pcm_identical_to_stock'] = same(f't4g_{c}', f'stock_{c}_A')
    t4['good_syn'] = t4eval('t4g_syn', 'G')
    t4['good_syn']['pcm_identical_to_stock'] = same('t4g_syn', 'stock_syn')
    t4['good_syn_src_org'] = t4eval('t4g_syn_org', 'G')
    t4['lost_syn_r1'] = t4eval('t4l_syn', 'L')
    t4['lost_syn_r1_src_org'] = t4eval('t4l_syn_org', 'L')
    literal = all(v['pulse_within_0p5dB'] == 1.0 for k, v in t4.items() if 'org' not in k)
    plumb = all(v['pulse_clean']['bands'] > 0 and v['pulse_clean']['max_abs_g_db'] <= 0.1 for v in t4.values())
    res['T4'] = dict(sets=t4, literal_criterion='|g_k| <= 0.5 dB in every band with pulses (C = oracle core after noise filling)',
                     literal_criterion_met=bool(literal),
                     plumbing_criterion='|g_k| <= 0.1 dB in pulse bands where the stock decoder renders E[k] exactly '
                                        '(no pulse-density gain tweak, no fine gain, no noise filling in the band)',
                     plumbing_criterion_met=bool(plumb),
                     verdict='the literal criterion (the memo\'s pass rule) is not met and pass_ reports that. The shortfall is the '
                             'codec\'s own rendition of E[k] (pulse-density gain tweak in mdct_spectrum_denorm, fine gains of +-0.45 dB, '
                             'noise filling; see pulse_components_db), which depends on TCQ and fine-gain bits that role 1 does not '
                             'have, so the hook cannot reproduce it; memo point B.5 (choice of reference) decides what to do with it. '
                             'The plumbing criterion isolates the hook: where the decoder renders E[k] exactly, the rescale returns g = 0 dB.',
                     pass_=bool(literal))

    # ------------------------------------------------------------------ T5 evaluation
    t5 = {}
    refof = lambda c: 'stock_syn_r1' if c == 'syn' else f'stock_{c}_A'
    for c in list(dev) + ['syn']:
        y = pcm(P(refof(c))).astype(np.int32)
        for n, kind in ((f't5_{c}', 'mode5_h3_dct4'), (f't5e_{c}', 'mode5_stock_float_edct'), (f't5c_{c}', 'control_1_plus_FLT_EPSILON')):
            x = pcm(P(n)).astype(np.int32)
            dd = np.abs(x - y)
            fr = np.zeros(len(dd)//HOP + 1, int)
            np.maximum.at(fr, (np.arange(len(dd)) + DEC_DELAY)//HOP, dd)
            t5[n] = dict(kind=kind, samples=int(len(x)), max_abs_diff=int(dd.max()), byte_identical=same(n, refof(c)),
                         samples_differing=int((dd > 0).sum()), decoder_frames_differing=int((fr > 0).sum()),
                         decoder_frames_over_1lsb=int((fr > 1).sum()), decoder_frames_over_16lsb=int((fr > 16).sum()),
                         frame_of_max=int(fr.argmax()))
        hk = read_log(L(f't5_{c}'))
        t5[f't5_{c}']['hooked'] = len(hk)
        t5[f't5_{c}']['hooked_hq_octet'] = sum(1 for r in hk if (sw if c == 'syn' else dev[c]['r1words'])[int(r['frame_index']), 0] in HQ_OCTETS)
    passed = all(v['max_abs_diff'] <= 1 and v['hooked'] > 0 for v in t5.values() if v['kind'] == 'mode5_h3_dct4')
    res['T5'] = dict(streams=t5,
                     criterion='every role-1(-like) frame of the stream hooked with mode 5: whole-stream |PCM - stock concealment| <= 1 LSB '
                               '(runs t5_*); t5e_* (stock float edct round trip) and t5c_* (x (1 + FLT_EPSILON)) are reported, not judged. '
                               f'Decoder frame f is file samples f*640-{DEC_DELAY} .. (f+1)*640-{DEC_DELAY}.',
                     pass_=bool(passed))

    # ------------------------------------------------------------------ T6 evaluation
    t6 = {}
    for n, ref in [(f't6_{c}', f'stock_{c}_A') for c in dev] + [('t6_syn', 'stock_syn_r1')]:
        rows = read_log(L(n))
        el = [r for r in rows if r['eligible'] == '1']
        g = np.array([float(r['plc_gain_g']) for r in el])
        t6[n] = dict(hooked=len(rows), eligible=len(el), g_all_exactly_1=bool(len(g) > 0 and np.all(g == 1.0)),
                     pcm_identical_to_stock=same(n, ref))
        t6[n]['pass_'] = t6[n]['g_all_exactly_1'] and t6[n]['pcm_identical_to_stock']
    res['T6'] = dict(runs=t6, pass_=all(v['pass_'] for v in t6.values()))

    # ------------------------------------------------------------------ informational LSD (synthetic only)
    ref = pcm(P('stock_syn')).reshape(-1, HOP)
    r1 = np.arange(len(ref)) % 4 == 1
    info = {}
    for arm, n in [('stock_concealment', 'stock_syn_r1'), ('h3', 't3_syn_m1'), ('plc_gain', 't3_syn_m2'), ('h3_noise', 't3_syn_m3'),
                   ('oracle_mode4', 'oracle_syn_r1'), ('t4_oracle_core', 't4l_syn'), ('pass_through_mode5', 't5_syn')]:
        x = pcm(P(n)).reshape(-1, HOP)
        all_, nact = lsd(x, ref)
        slot, nslot = lsd(x[r1], ref[r1])
        info[arm] = dict(lsd_all_db=round(all_, 3), lsd_role1_slots_db=round(slot, 3), active_frames=nact, active_role1_slots=nslot)
    res['info_lsd_syn_vs_allgood'] = dict(note='synthetic toy music, development only; reference = stock decode with every word good',
                                          arms=info)

    res['all_pass'] = all(res[t]['pass_'] for t in ('T0', 'T1', 'T2', 'T3', 'T4', 'T5', 'T6'))
    res['all_pass_with_T4_plumbing_criterion'] = all(res[t]['pass_'] for t in ('T0', 'T1', 'T2', 'T3', 'T5', 'T6')) \
        and res['T4']['plumbing_criterion_met']
    res['commands'] = ['python3 examples/dec03/h3/build_h3.py',
                       'work/venv311/bin/python examples/dec03/h3/plumbing.py --jobs 2']
    OUT_JSON.write_text(json.dumps(res, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n')
    print(json.dumps(dict({t: res[t]['pass_'] for t in ('T0', 'T1', 'T2', 'T3', 'T4', 'T5', 'T6')},
                          T4_plumbing=res['T4']['plumbing_criterion_met'])))
    if not a.keep_pcm:
        keep = {'stock_syn', 'stock_syn_r1'}
        for k in runs:
            if k not in keep:
                P(k).unlink(missing_ok=True)


if __name__ == '__main__':
    main()
