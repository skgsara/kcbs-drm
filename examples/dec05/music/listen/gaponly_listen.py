#!/usr/bin/env python3
"""Gap-only estimator-vs-conceal blind listen kit (Mythos point 3, 2026-12-05).

    work/venv311/bin/python -I examples/dec05/music/listen/gaponly_listen.py sources
    work/venv311/bin/python -I examples/dec05/music/listen/gaponly_listen.py select
    work/venv311/bin/python -I examples/dec05/music/listen/gaponly_listen.py render [--out work/listen-gaponly]
    work/venv311/bin/python -I examples/dec05/music/listen/gaponly_listen.py metrics [--out work/listen-gaponly]
    work/venv311/bin/python -I examples/dec05/music/listen/gaponly_listen.py score --spoiler MAP --ranking "E1: a > b ~ c > d > e" ...
    work/venv311/bin/python -I examples/dec05/music/listen/gaponly_listen.py selftest

The question and every rule are fixed in GAPONLY-PLAN.md, written before any arm was rendered:
estimator vs EVS concealment inside the real received-unkeyed stretches, on real programme music that the
estimator was NOT fitted on, everything outside the stretches bit-identical, blind, with a hidden reference,
a gap-local near anchor and a deliberately broken floor anchor.

  sources   rebuild the four held-out music streams (pinned SHA-256) into work/phase1/streams (no network needed
            for nov27-programme; archive.org for the others; pins are checked, a mismatch aborts)
  select    real gap patterns (DEV group sets + Dec-4 receivers) -> excerpt windows and stretches
            -> gaponly_selection.json (no audio)
  render    arms, splices, validity checks V1-V9, blinded WAVs, mapping_SPOILER.json, owner sheet
            -> work/listen-gaponly/{kit/,mapping_SPOILER.json,_internal/}  (audio never in the repository);
            every WAV is written with the sign of its samples inverted (WAV_POLARITY, below)
  metrics   LSD and MBLSD per arm, gap-only and whole clip -> work/listen-gaponly/_internal/gaponly_metrics.json
            (by ARM name, not clip name; kept OUT of the repository tree, away from the owner until the ranking is
            in; a render recreates _internal/, so run metrics after it)
  score     owner's rankings + spoiler map -> per-excerpt validity, estimator-vs-conceal outcome, decision rule
  sheet     rewrite the owner sheet from the existing spoiler map (names unchanged)
  selftest  the ranking parser and the decision rule on invented rankings

Development data; descriptive; decides nothing registered -- the owner's ear decides. Sealed contrib/ paths are
never read; listener v3 and models/ are only read (the estimator model is a runtime file).
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / 'work'
STREAMS = WORK / 'phase1/streams'
EVS_DEC = WORK / 'evs_gcc_independent/EVS_dec'
EVS_COD = WORK / 'evs_gcc_independent/EVS_cod'
SELECTION = HERE / 'gaponly_selection.json'
METRICS_DEFAULT = WORK / 'listen-gaponly/_internal/gaponly_metrics.json'   # untracked: per-arm numbers, not for the owner
VALIDITY = HERE / 'gaponly_validity.json'
SHEET = HERE / 'GAPONLY.md'

RATE, L, WPG = 32000, 640, 60          # 32 kHz, samples per word, words per group
W = 20                                 # excerpt = 20 groups = 24.0 s
XF = 64                                # edge ramp inside a stretch (2 ms), identical for every arm but REF
NEAR_P = 0.12                          # fine anchor: i.i.d. lost frames inside the stretches (as RELISTEN)
CONTEXT_GROUPS = 5                     # estimator context either side of the excerpt
SEED = 20261205
MAX_PER_CAPTURE = 2
ARMS = ('REF', 'CONCEAL', 'ESTIMATOR', 'NEAR', 'FLOOR')
FIXED_MTIME = int(dt.datetime(2026, 12, 5, 12, 0, 0, tzinfo=dt.timezone.utc).timestamp())
# Sign of every sample of every kit WAV (all 20 clips, uniformly), applied only where a WAV is written: the arm
# arrays in _internal/arms-E*.npz, the metrics and checks V1-V8 stay in the arms' own polarity. Why: the first commit
# of this kit (4fc06b78) pushed per-arm SHA-256 values of the arm arrays in gaponly_validity.json, and git history
# cannot be rewritten; a clip payload equal to one of them would be unblinded by hashing. With -x no payload equals
# any of those values. -x is exact because no arm has a rail sample (V8: no -32768), relative differences between
# clips and the bit-identity outside the stretches are unchanged, and absolute polarity does not matter for a
# ranking. It protects against accidental unblinding by hashing, not against someone who applies the step on
# purpose. The kit built before this constant existed was rewritten in place with the same step (same header, same
# mtime), so a new render with this constant reproduces that audio (with new random clip names).
WAV_POLARITY = -1
# Sources whose music the estimator was scored on / selected against (not held out). The excerpt from such a source
# counts as in-selection in the decision rule (GAPONLY-PLAN.md section 8): an estimator win there is discounted.
IN_SELECTION_SOURCES = ('nov27-programme',)

ENC = ['-q', '-max_band', 'SWB', '13200', '32']
TARGET_DBFS, PEAK_DBFS = -20.0, -1.0
ARCHIVE = 'https://archive.org/download/'
WJS = ARCHIVE + 'wangjaesangyongumaktan-che1chip/'

# Eligible = real programme-type music, NOT an estimator donor (donors: librosa brahms/fishin/vibeace), not syn-test.
# `pin` = SHA-256 of the stream npz (A3.S fill_lib.SOURCE_SHA256 and its prior-pool pins; wjs-07 from
# examples/nov30/a3h/tcx20/results/l2_test.json, full 64 hex digits).
SOURCES = {
    'nov27-programme': dict(pool='eval', kind='g192', path='examples/nov27/programme.192.gz',
                            pin='932ac6533cecbcafd72e8ee3246fed3a1fe3f5cd8b6227b9e74c816b18f53484',
                            what='real KCBS broadcast (Nov 27 programme, EVS re-encode)'),
    'wangjaesan-02-seashore': dict(
        pool='eval', kind='url', start=0, seconds=150,
        url=ARCHIVE + 'wangjaesangyongumaktan-che1chip/02.%20%EB%85%B8%EC%9D%84%EB%B9%84%EB%82%80%20'
                      '%EB%B0%94%EB%8B%A4%EA%B0%80%20%3D%20The%20Seashore%20In%20The%20Glow.mp3',
        sha256='a4428f06910046eebe0a008d75d48055d0db06753f896dce2255e3feb9781c36',
        pin='fb2e422cea76e439e5fea79f0954b8acb1cc3bc34d8c81d98830721719d4f12d',
        what='Wangjaesan Light Music Band recording'),
    'wjs-01-happy-country': dict(
        pool='prior', kind='url', start=0, seconds=120, sha256=None,
        url=WJS + '01.%20%ED%96%89%EB%B3%B5%ED%95%9C%20%EB%82%B4%20%EB%82%98%EB%9D%BC%20%3D%20My%20Happy%20Country.mp3',
        pin='1b16350767c42c486ac11162e40c7e71a56d83017c442daccee3b1191e4a2cbf',
        what='Wangjaesan Light Music Band recording'),
    'wjs-07-wellside': dict(
        pool='prior', kind='url', start=0, seconds=120, sha256=None,
        url=WJS + '07.%20%EC%83%98%EB%AC%BC%ED%84%B0%EC%97%90%EC%84%9C%20%20%3D%20By%20The%20Wellside.mp3',
        pin='7d63330224c0cf34d70d116821e90ad9009a53c54b450ff23d5dcc3a8c840256',
        what='Wangjaesan Light Music Band recording'),
}
EXCERPT_SOURCES = list(SOURCES)          # excerpts 1..4 in this order
DEV_PINS = {                             # data-dec03-handoff artifacts/MANIFEST.sha256
    'dev0448': '1ad50661478596c03d155dfbe2a4e739546c7e94d29d532569fd765e8e520253',
    'dev1246': 'fde67df9c4de9cd9ca629fbcdcf8bd86859c53faf519a238ebb1d04ee058376e',
}
KEYED_GLOB = WORK / 'reflabel/keyed'


# ----------------------------------------------------------------------------------------------- helpers

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def runs_of(mask):
    """Maximal runs of True as (start, length)."""
    out, c, s = [], 0, 0
    for i, b in enumerate(mask):
        if b:
            if c == 0:
                s = i
            c += 1
        elif c:
            out.append((s, c))
            c = 0
    if c:
        out.append((s, c))
    return out


def read_g192(path):
    words = np.fromfile(path, '<u2')
    frames, off = [], 0
    while off < len(words):
        sync, length = int(words[off]), int(words[off + 1])
        bits = words[off + 2:off + 2 + length]
        off += 2 + length
        if length != 264 or sync != 0x6b21:
            raise ValueError(f'{path}: unexpected G.192 frame ({length} bits, sync {sync:#x})')
        frames.append(np.packbits(bits == 0x81))
    return np.array(frames, np.uint8).reshape(-1, 33)


def write_g192(path, frames, good):
    """Good frame: 0x6B21 + 264 words (0x81/0x7F); lost frame: 0x6B20 + length 0 (stock EVS PLC)."""
    bits = np.unpackbits(np.asarray(frames, np.uint8), axis=1)
    out = []
    for b, g in zip(bits, good):
        if g:
            out.append(np.array([0x6b21, 264], '<u2'))
            out.append(np.where(b, 0x81, 0x7f).astype('<u2'))
        else:
            out.append(np.array([0x6b20, 0], '<u2'))
    Path(path).write_bytes(np.concatenate(out).tobytes())


def evs_decode(frames, good=None, delay_cmp=False):
    """Stock EVS_dec at 32 kHz. No delay compensation by default: frame k = samples [640k, 640k+640),
    the grid the estimator and E3 share. Lost frames (good False) go through the decoder's own PLC."""
    n = len(frames)
    good = np.ones(n, bool) if good is None else np.asarray(good, bool)
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        t = Path(t)
        write_g192(t / 'in.192', frames, good)
        cmd = [str(EVS_DEC), '-q'] + ([] if delay_cmp else ['-no_delay_cmp']) + ['32', str(t / 'in.192'), str(t / 'o.raw')]
        subprocess.run(cmd, check=True, capture_output=True)
        pcm = np.fromfile(t / 'o.raw', '<i2')
    if not delay_cmp and len(pcm) != n * L:
        raise RuntimeError(f'decoder returned {len(pcm)} samples for {n} frames')
    return pcm


# ----------------------------------------------------------------------------------------------- sources

def normalise(pcm):
    x = pcm.astype(np.float64)
    rms = np.sqrt(np.mean(x ** 2)) or 1.0
    gain = 32768 * 10 ** (TARGET_DBFS / 20) / rms
    peak = np.max(np.abs(x)) or 1.0
    gain = min(gain, 32767 * 10 ** (PEAK_DBFS / 20) / peak)
    return np.clip(np.round(x * gain), -32768, 32767).astype('<i2')


def build_source(name):
    """Same recipe as examples/nov30/common/prepare_streams.py (EVS_cod -q -max_band SWB 13200 32 at -20 dBFS RMS),
    without importing build_mask_benchmark. The result must equal the pinned SHA-256 or the build aborts."""
    s = SOURCES[name]
    target = STREAMS / s['pool'] / (name + '.npz')
    if not target.exists():
        (STREAMS / s['pool']).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=STREAMS) as tmp:
            tmp = Path(tmp)
            if s['kind'] == 'g192':
                stream, raw = tmp / 'in.192', tmp / 'in.raw'
                stream.write_bytes(gzip.decompress((ROOT / s['path']).read_bytes()))
                subprocess.run([str(EVS_DEC), '-q', '32', str(stream), str(raw)], check=True, capture_output=True)
                pcm = np.fromfile(raw, '<i2')
            else:
                d = STREAMS / 'downloads' / name
                existing = sorted(d.glob('*')) if d.exists() else []
                if existing:
                    path = existing[0]
                else:
                    d.mkdir(parents=True)
                    path = d / urllib.parse.unquote(s['url'].rsplit('/', 1)[1])
                    req = urllib.request.Request(s['url'], headers={'User-Agent': 'kcbs-benchmark-builder/1'})
                    with urllib.request.urlopen(req, timeout=300) as r, open(path, 'wb') as f:
                        shutil.copyfileobj(r, f)
                if s['sha256'] and sha256_file(path) != s['sha256']:
                    raise RuntimeError(f'{name}: download hash differs from the pin')
                cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-i', str(path), '-ss', str(s['start']), '-t', str(s['seconds']),
                       '-ac', '1', '-ar', '32000', '-f', 's16le', '-']
                pcm = np.frombuffer(subprocess.run(cmd, capture_output=True, timeout=600, check=True).stdout, '<i2').copy()
            pcm = normalise(pcm)
            raw, stream, rawo = tmp / 'e.32k.raw', tmp / 'e.192', tmp / 'clean.raw'
            pcm.astype('<i2').tofile(raw)
            subprocess.run([str(EVS_COD)] + ENC + [str(raw), str(stream)], check=True, capture_output=True, timeout=1800)
            frames = read_g192(stream)
            subprocess.run([str(EVS_DEC), '-q', '32', str(stream), str(rawo)], check=True, capture_output=True)
            np.savez_compressed(target, frames=frames, input_pcm=pcm, clean_pcm=np.fromfile(rawo, '<i2'))
    got = sha256_file(target)
    if not got.startswith(s['pin']):
        raise RuntimeError(f'{name}: stream npz {got} does not match pin {s["pin"]}')
    return target, got


def load_source(name):
    path, digest = build_source(name)
    z = np.load(path)
    return z['frames'], z['clean_pcm'], digest


def cmd_sources(_):
    for name in SOURCES:
        _, digest = build_source(name)
        print(f'{name:26s} {digest}  pinned OK')


# ----------------------------------------------------------------------------------------------- patterns

def dev_states(name):
    p = WORK / f'devsets/{name}.npz'
    digest = sha256_file(p)
    if digest != DEV_PINS[name]:
        raise RuntimeError(f'{p}: SHA-256 {digest} differs from the data-dec03-handoff manifest')
    z = np.load(p, allow_pickle=True)
    ctr = z['counters'].astype(np.int64)
    acc = z['accepted'].astype(bool)
    lo, hi = int(ctr.min()), int(ctr.max())
    st = np.zeros(hi - lo + 1, np.int8)              # 0 missing, 1 received-unkeyed, 2 keyed
    st[ctr - lo] = 1
    st[ctr[acc] - lo] = 2
    return lo, st, digest


def dec4_states(rec):
    """Complete (3-phase) groups are received; accepted ones are keyed; partial groups count as missing."""
    d = KEYED_GLOB / rec
    tp = np.load(d / 'rx/transport/data_units.npz', allow_pickle=True)
    kk = np.load(d / 'keys.npz', allow_pickle=True)
    ctr, ph = tp['counters'].astype(np.int64), tp['phases']
    uc = np.unique(ctr)
    lo, hi = int(uc[0]), int(uc[-1])
    st = np.zeros(hi - lo + 1, np.int8)
    for c in uc:
        if len(set(ph[ctr == c].tolist())) == 3:
            st[c - lo] = 1
    st[kk['counters'].astype(np.int64)[kk['accepted'].astype(bool)] - lo] = 2
    return lo, st, sha256_file(d / 'keys.npz')


def capture_pool():
    pool = [(n,) + dev_states(n) for n in ('dev0448', 'dev1246')]
    recs = sorted(p.name for p in KEYED_GLOB.iterdir() if p.is_dir()) if KEYED_GLOB.exists() else []
    pool += [(r,) + dec4_states(r) for r in recs]
    return pool


def candidate_windows(capture, lo, st):
    """Windows of W groups: no missing group, >= 2 maximal received-unkeyed runs, first 2 and last 2 groups keyed."""
    out = []
    for s in range(0, len(st) - W + 1):
        w = st[s:s + W]
        if (w == 0).any() or not (w[:2] == 2).all() or not (w[-2:] == 2).all():
            continue
        r = runs_of(w == 1)
        if len(r) < 2:
            continue
        out.append(dict(capture=capture, start=s, first_counter=lo + s, runs=[list(x) for x in r],
                        n_runs=len(r), score=int(sum(x[1] for x in r))))
    return out


def select_windows(pool, n_wanted):
    order = {name: i for i, (name, *_rest) in enumerate(pool)}
    cands = []
    for name, lo, st, _ in pool:
        cands += candidate_windows(name, lo, st)
    cands.sort(key=lambda c: (-c['score'], -c['n_runs'], order[c['capture']], c['start']))
    picked, per = [], {}
    for c in cands:
        if per.get(c['capture'], 0) >= MAX_PER_CAPTURE:
            continue
        if any(p['capture'] == c['capture'] and abs(p['start'] - c['start']) < W for p in picked):
            continue
        picked.append(c)
        per[c['capture']] = per.get(c['capture'], 0) + 1
        if len(picked) == n_wanted:
            break
    return picked, cands


MUSIC_MIN, ACTIVE_MIN = 0.95, 0.90
ACTIVE_ENERGY = L * (32768 * 10 ** (-60 / 20)) ** 2


def content_window(frames, ref_pcm):
    """Centred window of W groups; shift by +5 groups until music-share and activity fit, else -5."""
    n = len(frames) // WPG
    s0 = (n - W) // 2
    tried = list(range(s0, n - W + 1, 5)) + list(range(s0 - 5, -1, -5))
    for g in tried:
        f = frames[g * WPG:(g + W) * WPG]
        music = float((f[:, 0] >= 0xF8).mean())
        x = ref_pcm[g * WPG * L:(g + W) * WPG * L].astype(np.float64).reshape(-1, L)
        active = float(((x ** 2).sum(1) > ACTIVE_ENERGY).mean())
        if music >= MUSIC_MIN and active >= ACTIVE_MIN:
            return dict(start_group=g, shifted_groups=g - s0, music_share=round(music, 4), active_share=round(active, 4))
    raise RuntimeError('no eligible content window')


def cmd_select(_):
    pool = capture_pool()
    picked, cands = select_windows(pool, len(EXCERPT_SOURCES))
    if len(picked) < len(EXCERPT_SOURCES):
        raise RuntimeError(f'only {len(picked)} pattern windows qualify')
    stats = []
    for name, lo, st, digest in pool:
        stats.append(dict(capture=name, input_sha256=digest, span=len(st), keyed=int((st == 2).sum()),
                          received_unkeyed=int((st == 1).sum()), missing=int((st == 0).sum()),
                          longest_unkeyed_run=max([r[1] for r in runs_of(st == 1)] or [0]),
                          candidate_windows=sum(1 for c in cands if c['capture'] == name),
                          best_candidate_score=max([c['score'] for c in cands if c['capture'] == name] or [0])))
    excerpts = []
    for i, (src, pw) in enumerate(zip(EXCERPT_SOURCES, picked), 1):
        frames, clean, digest = load_source(src)
        ref = evs_decode(frames)
        cw = content_window(frames, ref)
        stretches = [dict(offset_group=o, groups=n, start_s=round(o * WPG * L / RATE, 3),
                          end_s=round((o + n) * WPG * L / RATE, 3)) for o, n in pw['runs']]
        excerpts.append(dict(excerpt=f'E{i}', source=src, what=SOURCES[src]['what'], stream_sha256=digest,
                             stream_groups=len(frames) // WPG, content=cw,
                             window_s=[round(cw['start_group'] * WPG * L / RATE, 3),
                                       round((cw['start_group'] + W) * WPG * L / RATE, 3)],
                             pattern=dict(capture=pw['capture'], start_index=pw['start'],
                                          first_counter=pw['first_counter'], score=pw['score'], n_runs=pw['n_runs']),
                             stretches=stretches,
                             gap_seconds=round(sum(s['groups'] for s in stretches) * WPG * L / RATE, 3)))
    out = dict(rule='GAPONLY-PLAN.md section 4', window_groups=W, window_s=W * WPG * L / RATE, pool=stats,
               excerpts=excerpts)
    SELECTION.write_text(json.dumps(out, indent=1) + '\n')
    for e in excerpts:
        print(e['excerpt'], e['source'], 'window', e['window_s'], 'pattern', e['pattern']['capture'],
              '@', e['pattern']['first_counter'], 'stretches', [(s['start_s'], s['end_s']) for s in e['stretches']],
              'gap', e['gap_seconds'], 's')
    print('wrote', SELECTION)


# ----------------------------------------------------------------------------------------------- arms

def estimator_pcm(frames, f0, f1):
    """Music estimator (default coarse model, E3's code path) on words [f0, f1), every word received, with the
    absolute native word coordinate; returns (f1-f0)*640 samples. f0, f1 are multiples of 20 (a native tick)."""
    sys.path.insert(0, str(ROOT / 'scripts'))
    from estimate_kcbs_speech import DIRECT
    import estimate_kcbs_music as MUS
    from kcbs_music_waveform import iter_run, load_model
    from threadpoolctl import threadpool_limits
    assert f0 % 20 == 0 and f1 % 20 == 0
    nt = (f1 - f0) // 20
    octets = np.ascontiguousarray(frames[f0:f1]).reshape(nt, 20, 33).astype(np.uint8)
    mask = np.zeros((nt, 20, 33), bool)
    mask[:, :, DIRECT] = True
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        t = Path(t)
        np.savez(t / 'proj.npz', ticks=np.arange(f0 // 20, f1 // 20, dtype=np.int64), direct_octets=octets,
                 direct_octet_mask=mask)
        with threadpool_limits(limits=1):
            info = MUS.render(t / 'proj.npz', t / 'est', load_model(MUS.MODEL), iter_run, MUS.digest(MUS.MODEL))
        pcm = np.zeros((f1 - f0) * L, np.int16)
        for f in info['files']:
            w = wave.open(str(t / 'est' / f['file']))
            arr = np.frombuffer(w.readframes(w.getnframes()), '<i2')
            off = (f['first_native_tick'] * 20 + f['first_slot']) * L - f0 * L
            pcm[off:off + len(arr)] = arr
    return pcm


def ramp_weight(n):
    w = np.ones(n)
    r = (np.arange(XF) + 1) / (XF + 1)
    w[:XF] = r
    w[-XF:] = r[::-1]
    return w


def splice(ref, arm, stretches):
    """ref outside the stretches; inside, ref*(1-w) + arm*w with a 64-sample ramp at each edge."""
    out = ref.copy()
    for a, b in stretches:
        w = ramp_weight(b - a)
        out[a:b] = np.clip(np.rint(ref[a:b].astype(np.float64) * (1 - w) + arm[a:b].astype(np.float64) * w),
                           -32768, 32767).astype(np.int16)
    return out


def stretch_samples(ex):
    return [(s['offset_group'] * WPG * L, (s['offset_group'] + s['groups']) * WPG * L) for s in ex['stretches']]


def build_arms(ex, frames, ref_full, est_full=None):
    """All five arm clips (int16, W*60*640 samples) of one excerpt, deterministic."""
    g0 = ex['content']['start_group']
    a0, a1 = g0 * WPG * L, (g0 + W) * WPG * L
    ref = ref_full[a0:a1].astype(np.int16)
    st = stretch_samples(ex)
    bad_frames = np.concatenate([np.arange((g0 + s['offset_group']) * WPG, (g0 + s['offset_group'] + s['groups']) * WPG)
                                 for s in ex['stretches']])
    ei = int(ex['excerpt'][1:])
    good = np.ones(len(frames), bool)
    good[bad_frames] = False
    conceal = evs_decode(frames, good)[a0:a1]
    rng = np.random.default_rng([SEED, 7, ei])
    good = np.ones(len(frames), bool)
    good[bad_frames[rng.random(len(bad_frames)) < NEAR_P]] = False
    near = evs_decode(frames, good)[a0:a1]
    if est_full is None:
        seg0 = max(0, g0 - CONTEXT_GROUPS)
        seg1 = min(len(frames) // WPG, g0 + W + CONTEXT_GROUPS)
        seg = estimator_pcm(frames, seg0 * WPG, seg1 * WPG)
        est = seg[(g0 - seg0) * WPG * L:(g0 - seg0 + W) * WPG * L]
    else:
        est = est_full[a0:a1]
    rng = np.random.default_rng([SEED, 9, ei])
    floor = np.zeros(len(ref), np.float64)
    for a, b in st:
        x = np.clip(rng.standard_normal(b - a), -3.5, 3.5)      # truncated Gaussian: no rail samples (V8)
        rms = np.sqrt(np.mean(ref[a:b].astype(np.float64) ** 2))
        floor[a:b] = x * rms
    floor = np.clip(np.rint(floor), -32768, 32767).astype(np.int16)
    return dict(REF=ref, CONCEAL=splice(ref, conceal, st), ESTIMATOR=splice(ref, est.astype(np.int16), st),
                NEAR=splice(ref, near, st), FLOOR=splice(ref, floor, st))


# ----------------------------------------------------------------------------------------------- metrics

def mel_fb(nbands=24, fmin=50, fmax=16000):
    bins = np.fft.rfftfreq(L, 1 / RATE)
    m = lambda f: 2595 * np.log10(1 + f / 700)
    mi = lambda x: 700 * (10 ** (x / 2595) - 1)
    edges = mi(np.linspace(m(fmin), m(fmax), nbands + 2))
    fb = np.zeros((nbands, len(bins)), np.float32)
    for k in range(nbands):
        lo, ce, hi = edges[k], edges[k + 1], edges[k + 2]
        fb[k] = np.clip(np.minimum((bins - lo) / (ce - lo), (hi - bins) / (hi - ce)), 0, None)
    return fb


def frame_metrics(x, ref):
    """Per-frame LSD (50-8000 Hz) and MBLSD (24 mel bands, dB), exactly as blind_relisten.py / listen_render.py,
    plus the active-frame mask of the reference."""
    nF = min(len(x), len(ref)) // L
    X = x[:nF * L].astype(np.float32).reshape(nF, L)
    R = ref[:nF * L].astype(np.float32).reshape(nF, L)
    active = (R ** 2).sum(1) > ACTIVE_ENERGY
    w = np.hanning(L).astype(np.float32)
    PX, PR = np.abs(np.fft.rfft(X * w, axis=1)), np.abs(np.fft.rfft(R * w, axis=1))
    lo = (np.fft.rfftfreq(L, 1 / RATE) >= 50) & (np.fft.rfftfreq(L, 1 / RATE) < 8000)
    S = 20 * np.log10(PX + 1) - 20 * np.log10(PR + 1)
    lsd = np.sqrt((S[:, lo] ** 2).mean(1))
    fb = mel_fb()
    bx = 10 * np.log10((PX ** 2) @ fb.T + 1e-1)
    br = 10 * np.log10((PR ** 2) @ fb.T + 1e-1)
    mbl = np.sqrt(((bx - br) ** 2).mean(1))
    return lsd, mbl, active


def region_scores(x, ref, frame_sel=None):
    lsd, mbl, active = frame_metrics(x, ref)
    sel = active if frame_sel is None else (active & frame_sel[:len(active)])
    if not sel.any():
        return None
    return dict(lsd=round(float(lsd[sel].mean()), 3), mblsd=round(float(mbl[sel].mean()), 3), frames=int(sel.sum()))


def stretch_frame_mask(ex):
    m = np.zeros(W * WPG, bool)
    for s in ex['stretches']:
        m[s['offset_group'] * WPG:(s['offset_group'] + s['groups']) * WPG] = True
    return m


# ----------------------------------------------------------------------------------------------- wav, names

def delivered(pcm):
    """The int16 samples that go into a kit WAV: the arm audio with WAV_POLARITY applied (see the constant)."""
    a = np.asarray(pcm, np.int16)
    if WAV_POLARITY == -1:
        if (a == -32768).any():
            raise ValueError('a rail sample (-32768) cannot be sign-inverted exactly')
        return (-a.astype(np.int32)).astype('<i2')
    if WAV_POLARITY != 1:
        raise ValueError('WAV_POLARITY must be 1 or -1')
    return a.astype('<i2')


def wav_payload(path):
    """Bytes after the canonical 44-byte header of a kit WAV."""
    b = Path(path).read_bytes()
    return b[44:]


def write_wav(path, pcm):
    a = delivered(pcm)
    w = wave.open(str(path), 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes(a.tobytes())
    w.close()
    os.utime(path, (FIXED_MTIME, FIXED_MTIME))


ALPHABET = 'abcdefghjkmnpqrstuvwxyz23456789'


def opaque_names(salt, ex_id, n):
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(f'{salt}|{ex_id}'.encode()).digest()[:8], 'little'))
    names = []
    while len(names) < n:
        t = ''.join(rng.choice(list(ALPHABET), 3))
        if t not in names:
            names.append(f'{ex_id}-{t}')
    return names


# ----------------------------------------------------------------------------------------------- render

def cmd_render(a):
    out = Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    sel = json.loads(SELECTION.read_text())
    kit, internal = out / 'kit', out / '_internal'
    for d in (kit, internal):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
    salt = os.urandom(16).hex()
    spoiler = dict(salt=salt, built_utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
                   note='DO NOT OPEN before the five rankings are written down.', excerpts={})
    checks = {}
    hashes = {}
    for ex in sel['excerpts']:
        src, eid = ex['source'], ex['excerpt']
        frames, clean, digest = load_source(src)
        v = dict(V5_source_sha256_equals_pin=digest.startswith(SOURCES[src]['pin']) and digest == ex['stream_sha256'])
        ref_full = evs_decode(frames)
        v['V6_stock_decode_with_delay_cmp_equals_stored_clean_pcm'] = bool(
            np.array_equal(evs_decode(frames, delay_cmp=True), clean))
        arms = build_arms(ex, frames, ref_full)
        again = build_arms(ex, frames, ref_full)
        v['V4_rebuilt_arms_bit_identical'] = all(np.array_equal(arms[k], again[k]) for k in ARMS)
        # V7: estimator partition invariance, the whole stream vs the 20-group window +-5
        g0 = ex['content']['start_group']
        est_whole = estimator_pcm(frames, 0, len(frames) // 20 * 20)
        st = stretch_samples(ex)
        whole = build_arms(ex, frames, ref_full, est_full=np.concatenate(
            [est_whole, np.zeros(max(0, len(ref_full) - len(est_whole)), np.int16)]))
        v['V7_estimator_partition_invariant'] = bool(np.array_equal(whole['ESTIMATOR'], arms['ESTIMATOR']))
        outside = np.ones(len(arms['REF']), bool)
        for a_, b_ in st:
            outside[a_:b_] = False
        ref = arms['REF']
        v['V1_outside_stretches_bit_identical_to_REF'] = all(np.array_equal(arms[k][outside], ref[outside]) for k in ARMS)
        inside = ~outside
        v['V2_non_REF_arms_differ_inside'] = all(not np.array_equal(arms[k][inside], ref[inside]) for k in ARMS[1:])
        pair_ok = all(not np.array_equal(arms[x][inside], arms[y][inside])
                      for i, x in enumerate(ARMS[1:]) for y in ARMS[1 + i + 1:])
        v['V2_non_REF_arms_pairwise_distinct'] = pair_ok
        rails = {k: int(((arms[k] == 32767) | (arms[k] == -32768)).sum()) for k in ARMS}
        v['V8_no_rail_samples'] = all(r == 0 for r in rails.values())
        v['V8_rail_samples_by_arm'] = rails
        np.savez(internal / f'arms-{eid}.npz', **{k: arms[k] for k in ARMS})
        names = opaque_names(salt, eid, len(ARMS))
        shuf = np.random.default_rng(int.from_bytes(hashlib.sha256(f'{salt}|{eid}|order'.encode()).digest()[:8], 'little'))
        order = list(ARMS)
        shuf.shuffle(order)
        clip_map = {}
        for name, arm in zip(names, order):
            p = kit / f'{name}.wav'
            write_wav(p, arms[arm])
            clip_map[name] = dict(arm=arm, sha256=sha256_file(p), bytes=p.stat().st_size)
        v['V9_wav_payload_is_the_arm_audio_with_WAV_POLARITY_applied'] = all(
            wav_payload(kit / f'{n}.wav') == delivered(arms[c['arm']]).tobytes() for n, c in clip_map.items())
        spoiler['excerpts'][eid] = dict(source=src, what=ex['what'], window_s=ex['window_s'],
                                        pattern=ex['pattern'], stretches=ex['stretches'], clips=clip_map)
        hashes[eid] = {k: sha256_bytes(delivered(arms[k]).tobytes()) for k in ARMS}   # = payload hash of the delivered WAV
        checks[eid] = v
        print(eid, src, {k: x for k, x in v.items() if not k.startswith('V8_rail')}, flush=True)
    spoiler['wav_polarity'] = WAV_POLARITY
    spoiler['arm_audio_sha256_int16'] = hashes       # of the delivered int16 samples (polarity applied)
    (out / 'mapping_SPOILER.json').write_text(json.dumps(spoiler, indent=1) + '\n')
    write_sheet(sel, spoiler, kit)
    # V3: files
    wavs = sorted(kit.glob('*.wav'))
    sizes = {w.stat().st_size for w in wavs}
    mt = {int(w.stat().st_mtime) for w in wavs}
    heads = {w.read_bytes()[:4] + w.read_bytes()[8:36] for w in wavs}          # RIFF tag + 'WAVE' + fmt chunk, length-free
    fmt = set()
    for w in wavs:
        r = wave.open(str(w))
        fmt.add((r.getnchannels(), r.getsampwidth(), r.getframerate(), r.getnframes(), r.getcomptype()))
    digests = [sha256_file(w) for w in wavs]
    checks['V3_files'] = dict(count=len(wavs), one_size=len(sizes) == 1, size_bytes=sorted(sizes), one_mtime=len(mt) == 1,
                              one_format=len(fmt) == 1, format=sorted(map(list, fmt)), one_header=len(heads) == 1,
                              no_two_clips_identical=len(set(digests)) == len(digests),
                              kit_is_only_the_wavs_and_the_sheet=sorted(p.name for p in kit.iterdir() if p.suffix != '.wav') == ['GAPONLY.md'])
    allok = all(all(x for k, x in v.items() if isinstance(x, bool)) for e, v in checks.items() if e.startswith('E'))
    allok = allok and all(x for k, x in checks['V3_files'].items() if isinstance(x, bool))
    VALIDITY.write_text(json.dumps(dict(
        note='build-time validity checks of the gap-only kit (no metrics, no clip names). The per-arm audio SHA-256 '
             'are kept in work/listen-gaponly/mapping_SPOILER.json, because an arm hash would unblind a clip.',
        all_ok=allok, checks=checks), indent=1) + '\n')
    print('\nall build-time checks ok:', allok)
    print('kit (send to the owner):', kit)
    print('spoiler (do not send until scored):', out / 'mapping_SPOILER.json')
    if not allok:
        sys.exit(1)


def write_sheet(sel, spoiler, kit):
    sheet = owner_sheet(sel, spoiler)
    SHEET.write_text(sheet)
    (kit / 'GAPONLY.md').write_text(sheet)
    os.utime(kit / 'GAPONLY.md', (FIXED_MTIME, FIXED_MTIME))


def cmd_sheet(a):
    out = Path(a.out) if Path(a.out).is_absolute() else ROOT / a.out
    write_sheet(json.loads(SELECTION.read_text()), json.loads((out / 'mapping_SPOILER.json').read_text()), out / 'kit')
    print('sheet rewritten from the existing spoiler map; clip names unchanged')


def fmt_times(ex):
    return ', '.join(f'{s["start_s"]:.1f} to {s["end_s"]:.1f} s' for s in ex['stretches'])


def owner_sheet(sel, spoiler):
    rows = []
    for ex in sel['excerpts']:
        eid = ex['excerpt']
        names = sorted(spoiler['excerpts'][eid]['clips'])
        rows.append(f'| **Excerpt {eid[1:]}** | {", ".join("`" + n + "`" for n in names)} | {fmt_times(ex)} '
                    f'({ex["gap_seconds"]:.1f} s of 24.0 s) |')
    table = '\n'.join(rows)
    template = '\n'.join(f'E{i}: ...  >  ...  ≈  ...  >  ...  >  ...\n    first clearly bad step: ...' for i in range(1, len(sel['excerpts']) + 1))
    return f"""# Gap-only blind listen: scoring sheet for the owner (2026-12-05)

The last two listens did not ask the question that decides whether the music estimator is retired (Mythos, point 3 of
`docs/consult/mythos-keying-reply-2026-12-05.md`). This listen asks it and nothing else: **on real programme
music, with the real receiver pattern of "clear bits received, no key", and with everything outside the stretches
identical, which stand-in do you prefer for the stretch?** The estimator is off by default whatever you hear.
About 12 minutes.

**The situation being imitated.** The receiver has the clear bits of a stretch of music but not the key for it, so
it cannot decode that stretch. It has to play *something* for the 1.2 to 2.4 s (one or two groups) until the music
is keyed again. The real receiver patterns for where this happens, taken from the DEV captures (none of the
December 4 captures offered a window as dense as the DEV ones), have been laid over real programme music (real music with a known true decode, not
synthetic noise). The estimator was fitted on other music, but not all of this is held out from it: Excerpt 1 is not
(see the limits at the end). Everything outside those stretches is the exact decode.

## What you have

**Four excerpts, five clips each, 24.0 s each**, opaque names, all the same length and format. Within an excerpt
the five clips are the same music and are **identical, sample for sample, everywhere except inside the listed
stretches**. So listen **at the listed times** (start a couple of seconds early, for the way in and out); there is
nothing to hear anywhere else.

| | clips | the five clips differ only here (seconds from the start of the clip) |
|---|---|---|
{table}

In each excerpt the five clips are: **the true music** (exact, hidden), **a lightly damaged copy of it**, **two
candidate stand-ins** for the stretch (what a receiver could play when it cannot decode it; I am not saying which
is which), and **one deliberately broken** clip. Names carry no information. I am not telling you the order.

## Your task

For **each excerpt separately** (compare only within the same excerpt):

1. **Rank all five, best to worst**, for how you would rather hear it, e.g. `E1-xxx > E1-yyy > E1-zzz > ...`
   (write the real names).
2. **Mark any pair you genuinely cannot tell apart with `≈`** (e.g. `E1-xxx ≈ E1-yyy`). A tie is a result, not a
   failure. Say so whenever it is true.
3. One line on **where the first clearly bad step is**: the first clip that sounds obviously wrong, not just subtly.
4. If you want, one line in your own words on **what you hear in the stretch** of the clips you rank lowest of the
   non-broken ones. It helps to read the ranking.

Same headphones and same volume for all twenty clips; do not normalise. Do not compare outside the listed times.

**Volume.** One clip per excerpt contains a loud, harsh broadband noise burst inside its stretch (I am not saying
which). Start with the volume low, set it on the first two seconds of any clip (they are the same exact music in all
of them and come before any stretch), and do not raise it afterwards.

What to send back:

```
{template}
```

Then open `mapping_SPOILER.json` **after** the rankings are written down, or send the rankings and have them opened
and interpreted.

## What it checks (so you know why, not which)

- **Floor sanity.** One clip per excerpt is deliberately broken. It must land last. If it does not, that excerpt
  was too coarse to trust.
- **Reference sanity.** At most one clip may be ranked strictly above the exact clip (clips you tie with it are not
  above it; a tie for first counts as first). If two or more clips sit above it, the listen cannot separate the true
  music from a damaged stand-in on that excerpt.
- **Fine end.** The lightly damaged clip is close to the true one. If you cannot separate them, the listen is
  coarse at the top end (as in the last one). That is information, not an error.
- **The decision.** The two stand-ins are the real question. If you prefer one clearly, say so; if you cannot
  separate them, say so. By the M1 rule, a tie means the shipped policy is not worse.

No numbers are shown on purpose; they would bias you. Rank by ear alone.

## After you open the spoiler: the validity check

Apply it to each excerpt, or run `gaponly_listen.py score` on your rankings and it does it for you:

- the deliberately broken clip must be ranked **last, strictly** (not tied with anything), **and**
- the exact reference must have **at most one clip ranked strictly above it** (clips tied with it are not above it;
  a tie for first counts as first). For example `CONCEAL ≈ NEAR > REF` fails: two clips sit above the reference.

If either fails, **you may discard that excerpt** (`score` leaves it out of the decision). If fewer than three of
the four excerpts pass, **you may discard the whole listen** and treat the question as not yet answered.

## Limits, stated before you listen

One listener, four excerpts. The stretches are short (1.2 or 2.4 s) because that is what real received-but-unkeyed
runs are, and these four windows are the densest ones the real patterns offer (25 to 35 % of the clip), so this is a
stress test of the stand-in, not a typical night. The context around the stretches is the exact decode, which is the
most revealing background for a stand-in, not the most typical one. The loud blip that a real decoder makes right
after a concealed stretch has been removed from every clip so that only the stand-in itself differs. The exact
context and the removed transient both favour concealment.

**Not all of it is held out from the estimator.** It was fitted on other music, but it was scored and its model was
selected on one fixed 12 s passage of the Nov 27 programme, and **Excerpt 1 contains that passage** (6.4 s of
Excerpt 1's 8.4 s of stretches lie inside it). Excerpt 3 is the same song as that passage, from a CD recording
(other seconds); Excerpts 2 and 4 do not overlap it. The decision rule treats Excerpt 1 accordingly (see
`GAPONLY-PLAN.md`, section 8).

**What a negative result covers.** Only Excerpt 1 is broadcast material (and it is the one that is not held out);
Excerpts 2 to 4 are CD recordings re-encoded with the same codec. With the exact context and the cut recovery
transient, a result of "retire the estimator" means retired under these conditions, not under the deployed
role-0-only context; the transient-inclusive role-0-only follow-up stays required before any restore (see
`GAPONLY-PLAN.md`, section 8).

**Familiarity.** Excerpt 1 is from the Nov 27 programme you heard in the last listen (different clips; its last
6.4 s cover seconds you also heard there). Excerpt 2 was heard in earlier listens (different seconds). Nothing here
tests keying or coverage.
"""


# ----------------------------------------------------------------------------------------------- metrics

def cmd_metrics(a):
    out = Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    target = out / '_internal' / 'gaponly_metrics.json'
    sel = json.loads(SELECTION.read_text())
    res = dict(
        note='LSD (50-8000 Hz, mean over active frames) and MBLSD (24 mel bands, dB), both vs the REF clip, by ARM '
             'name. Computed after the plan GAPONLY-PLAN.md and after render. Keep away from the owner until the '
             'ranking is in; compare with the ear afterwards.', excerpts={})
    for ex in sel['excerpts']:
        z = np.load(out / '_internal' / f'arms-{ex["excerpt"]}.npz')
        ref = z['REF']
        gm = stretch_frame_mask(ex)
        res['excerpts'][ex['excerpt']] = dict(
            source=ex['source'],
            arms={k: dict(gap_only=region_scores(z[k], ref, gm), whole_clip=region_scores(z[k], ref)) for k in ARMS})
    # across-excerpt means of the gap-only scores
    res['mean_over_excerpts_gap_only'] = {
        k: dict(lsd=round(float(np.mean([e['arms'][k]['gap_only']['lsd'] for e in res['excerpts'].values()])), 3),
                mblsd=round(float(np.mean([e['arms'][k]['gap_only']['mblsd'] for e in res['excerpts'].values()])), 3))
        for k in ARMS}
    target.write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res['mean_over_excerpts_gap_only'], indent=1))
    print('wrote', target, '(untracked; not for the owner before the ranking is in)')


# ----------------------------------------------------------------------------------------------- scoring

def parse_ranking(text):
    """'E1: a > b ~ c > d > e' -> (excerpt id or None, [[names tied at level 0], [level 1], ...]).
    '>' separates levels; '≈', '~', '=' tie names inside a level."""
    t = text.strip()
    ex = None
    m = re.match(r'^(E\d+)\s*[:=]\s*(.*)$', t)
    if m:
        ex, t = m.group(1), m.group(2)
    levels = []
    for part in t.split('>'):
        names = [x.strip() for x in re.split(r'[≈~=]+', part) if x.strip()]
        if names:
            levels.append(names)
    return ex, levels


def judge_excerpt(levels, clip_map):
    """Validity and the conceal/estimator verdict. Valid = FLOOR strictly last and alone, and REF has AT MOST ONE
    clip ranked strictly above it (clips tied with REF, or tied with each other, are not above it; a tie for first
    counts as first). So CONCEAL and NEAR tied above REF is NOT valid: two clips sit above it."""
    arm_of = {n: v['arm'] for n, v in clip_map.items()}
    seen = [n for lv in levels for n in lv]
    if sorted(seen) != sorted(arm_of) or len(set(seen)) != len(seen):
        return dict(error=f'ranking must name each of {sorted(arm_of)} exactly once, got {seen}')
    level = {arm_of[n]: i for i, lv in enumerate(levels) for n in lv}
    floor_last = level['FLOOR'] == len(levels) - 1 and len(levels[-1]) == 1
    above_ref = sum(1 for arm, lv in level.items() if lv < level['REF'])
    ref_top = above_ref <= 1
    c, e = level['CONCEAL'], level['ESTIMATOR']
    verdict = 'conceal_better' if c < e else ('tie' if c == e else 'estimator_better')
    return dict(floor_strictly_last=floor_last, clips_above_ref=above_ref, ref_at_most_one_clip_above=ref_top,
                valid=bool(floor_last and ref_top),
                near_vs_ref='near_above_ref' if level['NEAR'] < level['REF'] else (
                    'tie' if level['NEAR'] == level['REF'] else 'ref_above_near'),
                conceal_vs_estimator=verdict, levels_by_arm={k: v for k, v in sorted(level.items(), key=lambda kv: kv[1])})


def decide(verdicts, in_selection=None):
    """GAPONLY-PLAN.md section 8 over the valid excerpts. `in_selection` (optional, parallel to `verdicts`) marks the
    excerpts that are in-selection for the estimator: an estimator win there is discounted, i.e. it is not counted
    as a win towards RESTORE_CANDIDATE (it stays in the count n of valid excerpts, and it still blocks RETIRE, the
    cautious side); a conceal win there counts as usual."""
    n = len(verdicts)
    ins = list(in_selection) if in_selection is not None else [False] * n
    assert len(ins) == n
    if n < 3:
        return 'DISCARD', f'only {n} valid excerpt(s); fewer than 3 of 4'
    est = sum(v == 'estimator_better' for v in verdicts)
    est_counted = sum(v == 'estimator_better' and not i for v, i in zip(verdicts, ins))
    con = sum(v == 'conceal_better' for v in verdicts)
    if est == 0 and con >= -(-n // 2):
        return 'RETIRE', f'estimator never above conceal; conceal strictly above in {con} of {n}'
    if est_counted > n / 2 and con == 0:
        return 'RESTORE_CANDIDATE', f'estimator strictly above conceal in {est_counted} of {n} (not counting the in-selection excerpt), conceal never above (needs a second listener and the transient-inclusive context)'
    disc = f' ({est - est_counted} of them on the in-selection excerpt, discounted)' if est != est_counted else ''
    return 'INCONCLUSIVE', f'estimator above conceal in {est}{disc}, conceal above in {con}, ties {n - est - con} of {n} valid; the estimator stays off, not retired'


def cmd_score(a):
    spoiler = json.loads(Path(a.spoiler).read_text())
    per, verdicts, ins = {}, [], []
    for text in a.ranking:
        eid, levels = parse_ranking(text)
        eid = eid or levels[0][0].split('-')[0]
        r = judge_excerpt(levels, spoiler['excerpts'][eid]['clips'])
        r['in_selection_for_estimator'] = spoiler['excerpts'][eid]['source'] in IN_SELECTION_SOURCES
        per[eid] = r
        if 'error' not in r and r['valid']:
            verdicts.append(r['conceal_vs_estimator'])
            ins.append(r['in_selection_for_estimator'])
    outcome, why = decide(verdicts, ins)
    res = dict(per_excerpt=per, valid_excerpts=len(verdicts), outcome=outcome, why=why)
    if a.metrics and Path(a.metrics).exists():
        m = json.loads(Path(a.metrics).read_text())['excerpts']
        agree = {}
        for eid, r in per.items():
            if 'error' in r or not r['valid'] or eid not in m:
                continue
            g = m[eid]['arms']
            ear = r['conceal_vs_estimator']
            row = {}
            for name in ('lsd', 'mblsd'):
                c, e = g['CONCEAL']['gap_only'][name], g['ESTIMATOR']['gap_only'][name]
                row[name] = 'conceal_better' if c < e else ('estimator_better' if e < c else 'tie')
                row[f'{name}_agrees_with_ear'] = row[name] == ear
            agree[eid] = row
        res['metric_vs_ear_gap_only'] = agree
    print(json.dumps(res, indent=1, ensure_ascii=False))
    if a.out_json:
        Path(a.out_json).write_text(json.dumps(res, indent=1, ensure_ascii=False) + '\n')


def cmd_selftest(_):
    clips = {'E1-aaa': dict(arm='REF'), 'E1-bbb': dict(arm='NEAR'), 'E1-ccc': dict(arm='CONCEAL'),
             'E1-ddd': dict(arm='ESTIMATOR'), 'E1-eee': dict(arm='FLOOR')}
    ex, lv = parse_ranking('E1: E1-aaa ≈ E1-bbb > E1-ccc > E1-ddd > E1-eee')
    assert ex == 'E1' and lv == [['E1-aaa', 'E1-bbb'], ['E1-ccc'], ['E1-ddd'], ['E1-eee']], lv
    r = judge_excerpt(lv, clips)
    assert r['valid'] and r['conceal_vs_estimator'] == 'conceal_better' and r['near_vs_ref'] == 'tie', r
    r = judge_excerpt(parse_ranking('E1-bbb > E1-aaa > E1-ddd ~ E1-ccc > E1-eee')[1], clips)
    assert r['valid'] and r['conceal_vs_estimator'] == 'tie' and r['near_vs_ref'] == 'near_above_ref', r
    assert not judge_excerpt(parse_ranking('E1-aaa > E1-bbb > E1-ccc > E1-eee ≈ E1-ddd')[1], clips)['valid']   # floor tied
    assert not judge_excerpt(parse_ranking('E1-aaa > E1-bbb > E1-eee > E1-ccc > E1-ddd')[1], clips)['valid']   # floor not last
    assert not judge_excerpt(parse_ranking('E1-ccc > E1-ddd > E1-aaa > E1-bbb > E1-eee')[1], clips)['valid']   # ref third
    assert judge_excerpt(parse_ranking('E1-ccc ≈ E1-aaa > E1-bbb > E1-ddd > E1-eee')[1], clips)['valid']       # tie for first
    # REF acceptable only if AT MOST ONE clip is strictly above it (plan section 7): the level index is not the test
    r = judge_excerpt(parse_ranking('E1-ccc ≈ E1-bbb > E1-aaa > E1-ddd > E1-eee')[1], clips)   # CONCEAL ~ NEAR > REF
    assert r['clips_above_ref'] == 2 and not r['ref_at_most_one_clip_above'] and not r['valid'], r   # old rule: valid
    r = judge_excerpt(parse_ranking('E1-ccc > E1-aaa > E1-bbb > E1-ddd > E1-eee')[1], clips)       # one clip above: ok
    assert r['clips_above_ref'] == 1 and r['valid'], r
    r = judge_excerpt(parse_ranking('E1-ccc > E1-aaa ≈ E1-bbb > E1-ddd > E1-eee')[1], clips)       # tied with REF, one above
    assert r['clips_above_ref'] == 1 and r['valid'], r
    r = judge_excerpt(parse_ranking('E1-aaa ≈ E1-bbb ≈ E1-ccc > E1-ddd > E1-eee')[1], clips)       # three-way tie for first
    assert r['clips_above_ref'] == 0 and r['valid'], r
    r = judge_excerpt(parse_ranking('E1-ccc ≈ E1-ddd > E1-aaa > E1-bbb > E1-eee')[1], clips)       # two stand-ins above REF
    assert r['clips_above_ref'] == 2 and not r['valid'], r
    assert 'error' in judge_excerpt(parse_ranking('E1-aaa > E1-bbb > E1-ccc > E1-ddd')[1], clips)
    assert decide(['conceal_better'] * 3 + ['tie'])[0] == 'RETIRE'
    assert decide(['conceal_better', 'conceal_better', 'tie', 'tie'])[0] == 'RETIRE'
    assert decide(['conceal_better', 'tie', 'tie', 'tie'])[0] == 'INCONCLUSIVE'
    assert decide(['conceal_better', 'estimator_better', 'tie', 'tie'])[0] == 'INCONCLUSIVE'
    assert decide(['estimator_better'] * 3 + ['tie'])[0] == 'RESTORE_CANDIDATE'
    assert decide(['estimator_better', 'estimator_better', 'conceal_better'])[0] == 'INCONCLUSIVE'
    assert decide(['conceal_better', 'conceal_better'])[0] == 'DISCARD'
    # in-selection excerpt (E1): an estimator win there is discounted for RESTORE, a conceal win there still counts
    assert decide(['estimator_better'] * 3 + ['tie'])[0] == 'RESTORE_CANDIDATE'                               # no discount: 3 of 4
    assert decide(['estimator_better'] * 3 + ['tie'], [True, False, False, False])[0] == 'INCONCLUSIVE'       # E1 win discounted: 2 of 4
    assert decide(['estimator_better'] * 2 + ['tie'] * 2, [True, False, False, False])[0] == 'INCONCLUSIVE'      # 1 counted
    assert decide(['estimator_better', 'estimator_better', 'estimator_better'], [True, False, False])[0] == 'RESTORE_CANDIDATE'
    assert decide(['estimator_better', 'estimator_better', 'tie'], [True, False, False])[0] == 'INCONCLUSIVE'    # 1 counted of 3
    assert decide(['estimator_better', 'estimator_better', 'estimator_better', 'estimator_better'], [True, False, False, False])[0] == 'RESTORE_CANDIDATE'
    assert decide(['estimator_better', 'tie', 'tie', 'tie'], [False, False, False, False])[0] == 'INCONCLUSIVE'
    assert decide(['conceal_better'] * 3 + ['estimator_better'], [False, False, False, True])[0] == 'INCONCLUSIVE'   # E1 win blocks RETIRE
    assert decide(['conceal_better'] + ['estimator_better'] * 3, [True, False, False, False])[0] == 'INCONCLUSIVE'   # conceal win on E1 blocks RESTORE
    assert decide(['conceal_better'] * 4, [True, False, False, False])[0] == 'RETIRE'
    # splice: identity outside, ramp inside, REF untouched
    ref = (np.arange(4 * 38400) % 200 - 100).astype(np.int16)
    arm = np.zeros_like(ref)
    out = splice(ref, arm, [(38400, 76800)])
    assert np.array_equal(out[:38400], ref[:38400]) and np.array_equal(out[76800:], ref[76800:])
    assert out[38400 + XF + 5] == 0 and abs(int(out[38400])) <= abs(int(ref[38400]))
    assert np.array_equal(splice(ref, ref, [(38400, 76800)]), ref)
    print('selftest ok')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('sources').set_defaults(fn=cmd_sources)
    sub.add_parser('select').set_defaults(fn=cmd_select)
    for name, fn in (('render', cmd_render), ('metrics', cmd_metrics), ('sheet', cmd_sheet)):
        p = sub.add_parser(name)
        p.add_argument('--out', default='work/listen-gaponly')
        p.set_defaults(fn=fn)
    p = sub.add_parser('score')
    p.add_argument('--spoiler', required=True)
    p.add_argument('--ranking', action='append', required=True, help='"E1: name > name ~ name > ..." one per excerpt')
    p.add_argument('--metrics', default=str(METRICS_DEFAULT))
    p.add_argument('--out-json')
    p.set_defaults(fn=cmd_score)
    sub.add_parser('selftest').set_defaults(fn=cmd_selftest)
    a = ap.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
