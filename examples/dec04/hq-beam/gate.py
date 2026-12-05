"""Runtime of the pointer-at-264 gate (PLAN.md 4.6): priming stream, batch runs of work/hq-beam/EVS_dec_gate, and the
cross-check against the H3 binary.

Priming stream: the first frames of the synthetic development stream librosa-brahms (work/h3/syn, all words known), all
good up to the first slot k >= 12 whose four predecessors are 0xF8 HQ words; slot k is lost and carries a side record
of mode 6, so the gate parses every candidate word on a snapshot of the decoder state of a 13.2 kb/s SWB HQ lost frame
that follows HQ frames. The state dependence of the parse (prev_SWB_peak_pos, used only by band shortening) is that of
this priming state for every candidate.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import write_g192  # noqa: E402

WORK = ROOT/'work/hq-beam'
BIN = WORK/'EVS_dec_gate'
H3BIN = ROOT/'work/h3/EVS_dec_h3'
TMP = WORK/'gate-tmp'
PRIME_STREAM = 'librosa-brahms'
SIDE_DT = np.dtype([('i', '<u4'), ('m', 'u1'), ('w', 'u1', (33,))])
REC_DT = np.dtype([('reason', '<i4'), ('clas', '<i4'), ('ptr_after_env', '<i4'), ('ptr_after_flags', '<i4'),
                   ('budget_pre', '<i4'), ('budget_post', '<i4'), ('ptr_end', '<i4'), ('bands', '<i4'),
                   ('length', '<i4')])
REC_E_DT = np.dtype(REC_DT.descr + [('E', '<f4', (32,))])
REASONS = ("ok", "octet", "config", "transient", "hvq", "range", "budget_pre", "budget_post", "ber", "ptr_limit",
           "length", "assert264")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _check_binary():
    info = json.loads((WORK/'build-gate.json').read_text())
    assert sha(BIN) == info['binary_sha256'], 'EVS_dec_gate does not match build-gate.json'
    return info


_PRIME = {}
ALT_PRIMES = (('librosa-vibeace', 400), ('wjs-04-merry-laughter', 1200))   # state-sensitivity check only


def prime(stream=PRIME_STREAM, kmin=12):
    """(g192 path, side path, k, sha256 of the stream). The study's priming is prime(); the alternatives (ALT_PRIMES)
    are used only to list the words whose gate record depends on the decoder state."""
    key = (stream, kmin)
    if key in _PRIME:
        return _PRIME[key]
    TMP.mkdir(parents=True, exist_ok=True)
    fr = np.load(ROOT/'work/h3/syn'/f'{stream}.npz')['frames'].astype(np.uint8)
    k = next(i for i in range(kmin, len(fr)) if all(fr[i - d, 0] == 0xF8 for d in range(1, 5)) and fr[i, 0] == 0xF8)
    keep = np.ones(k + 1, bool)
    keep[k] = False
    tag = '' if key == (PRIME_STREAM, 12) else f'-{stream}-{kmin}'
    g = TMP/f'prime{tag}.192'
    write_g192(g, fr[:k + 1], keep)
    side = TMP/f'prime{tag}.side'
    rec = np.zeros(1, SIDE_DT)
    rec['i'] = k
    rec['m'] = 6
    rec['w'] = fr[k]
    side.write_bytes(rec.tobytes())
    _PRIME[key] = (g, side, k, sha(g))
    return _PRIME[key]


def run_gate(words, energies=False, tag='batch', chunk=400000, priming=None):
    """Gate records for each 33-octet word (structured array)."""
    _check_binary()
    g, side, k, _ = prime(*(priming or (PRIME_STREAM, 12)))
    W = np.ascontiguousarray(np.asarray(words, np.uint8).reshape(-1, 33))
    dt = REC_E_DT if energies else REC_DT
    out = np.zeros(len(W), dt)
    with tempfile.TemporaryDirectory(dir=TMP) as td:
        for a in range(0, len(W), chunk):
            b = min(len(W), a + chunk)
            bf, of, raw = Path(td)/'in.bin', Path(td)/'out.bin', Path(td)/'out.raw'
            bf.write_bytes(W[a:b].tobytes())
            env = {k_: v for k_, v in os.environ.items() if not k_.startswith('H3')}
            env.update(H3_SIDE=str(side), H3G_BATCH=str(bf), H3G_OUT=str(of), H3G_ENERGIES='1' if energies else '0')
            r = subprocess.run([str(BIN), '-q', '32', str(g), str(raw)], env=env, capture_output=True, timeout=36000)
            msg = r.stderr.decode(errors='replace')
            if r.returncode or f'H3G: {b - a} words' not in msg:
                raise RuntimeError(f'gate run failed ({tag}): rc {r.returncode}: {msg[-600:]}')
            out[a:b] = np.frombuffer(of.read_bytes(), dt)
    return out


def passes(rec):
    return (rec['reason'] == 0) & (rec['ptr_end'] == 264)


def h3_crosscheck(n_frames=3000):
    """The gate copy against the H3 binary (run read-only).
    (1) A DEV stream with no side file: PCM identical (gate vs H3 binary).
    (2) Role-1 words of dev1246 in the Stage-0 stream-A erasure pattern (role 0 good, other slots lost), every role-1
        slot with a mode-1 side record (its word with j0..j4 unmasked): the H3 log rows (reason, class,
        ptr_after_flags, budget_after_alloc, ptr_end) against the gate's records for the same words parsed on the
        priming snapshot. Rows may differ only where the state matters (band shortening) or where H3's pointer limit
        (128) applies; both are counted."""
    import csv
    sys.path.insert(0, str(HERE))
    from keyed_listen import words as group_words
    from group_key_audit import KEYED
    info = _check_binary()
    z = np.load(ROOT/'work/devsets/dev1246.npz')
    acc = np.flatnonzero(z['accepted'])
    fr, keep, r1 = [], [], []
    for i in acc:
        modes, payload = group_words(z['du'][i])
        w = np.concatenate([modes[:, None], payload], 1).astype(np.uint8)
        w[0::4, 1 + KEYED] ^= z['ks'][i][:11]
        w[1::4, 1 + KEYED[:5]] ^= z['ks'][i][11:16]
        for s in range(60):
            fr.append(w[s])
            keep.append(s % 4 == 0)
            if s % 4 == 1:
                r1.append(len(fr) - 1)
        if len(fr) >= n_frames:
            break
    fr = np.array(fr, np.uint8)
    keep = np.array(keep)
    r1 = np.array(r1)
    res = dict(gate_binary_sha256=info['binary_sha256'], h3_binary_sha256=sha(H3BIN), frames=len(fr))
    with tempfile.TemporaryDirectory(dir=TMP) as td:
        td = Path(td)
        st = td/'s.192'
        write_g192(st, fr, keep)
        env = {k_: v for k_, v in os.environ.items() if not k_.startswith('H3')}
        pcm = {}
        for name, b in (('gate', BIN), ('h3', H3BIN)):
            subprocess.run([str(b), '-q', '32', str(st), str(td/f'{name}.raw')], env=env, check=True,
                           capture_output=True, timeout=3600)
            pcm[name] = (td/f'{name}.raw').read_bytes()
        res['no_side_pcm_identical'] = pcm['gate'] == pcm['h3']
        rec = np.zeros(len(r1), SIDE_DT)
        rec['i'] = r1
        rec['m'] = 1
        rec['w'] = fr[r1]
        (td/'side').write_bytes(rec.tobytes())
        env2 = dict(env, H3_SIDE=str(td/'side'), H3_LOG=str(td/'h3.csv'), H3_ASSERT_SOFT='1')
        subprocess.run([str(H3BIN), '-q', '32', str(st), str(td/'h3m1.raw')], env=env2, check=True,
                       capture_output=True, timeout=3600)
        env3 = dict(env, H3_SIDE=str(td/'side'), H3_LOG=str(td/'gate.csv'), H3_ASSERT_SOFT='1')
        subprocess.run([str(BIN), '-q', '32', str(st), str(td/'gm1.raw')], env=env3, check=True,
                       capture_output=True, timeout=3600)
        res['mode1_pcm_identical_gate_vs_h3'] = (td/'h3m1.raw').read_bytes() == (td/'gm1.raw').read_bytes()
        rows = {int(r['frame_index']): r for r in csv.DictReader(open(td/'h3.csv'))}
    hooked_all = sorted(rows)
    hooked = [fi for fi in hooked_all if fr[fi, 0] in (0xF8, 0xF9)]
    res['hooked_rows'] = len(hooked_all)
    res['hooked_rows_not_F8_F9'] = len(hooked_all) - len(hooked)
    g = run_gate(fr[hooked], tag='h3check')
    agree = dict(rows=len(hooked), reason=0, clas=0, ptr_after_flags=0, budget_post=0, ptr_end=0, all=0,
                 h3_ptr_limit_rows=0, h3_ok_rows=0, h3_transient_rows=0, transient_rows_gate_ok_264=0)
    diffs = []
    for t, fi in enumerate(hooked):
        r = rows[fi]
        h3_reason = r['reason']
        gr = REASONS[int(g['reason'][t])]
        if h3_reason == 'ptr_limit':
            agree['h3_ptr_limit_rows'] += 1
        if h3_reason == 'ok':
            agree['h3_ok_rows'] += 1
        if h3_reason == 'transient':
            # expected difference: mode 6 parses TRANSIENT words through the same path (build_gate.py)
            agree['h3_transient_rows'] += 1
            agree['transient_rows_gate_ok_264'] += int(gr == 'ok' and int(g['ptr_end'][t]) == 264)
            continue
        same = dict(reason=(h3_reason == gr) or (h3_reason == 'ptr_limit' and gr == 'ok'),
                    clas=int(r['class']) == int(g['clas'][t]),
                    ptr_after_flags=int(r['ptr_after_flags']) == int(g['ptr_after_flags'][t]),
                    budget_post=(h3_reason != 'ok') or int(r['bit_budget_after_alloc']) == int(g['budget_post'][t]),
                    ptr_end=(h3_reason != 'ok') or int(r['ptr_end']) == int(g['ptr_end'][t]))
        for k_, v in same.items():
            agree[k_] += int(v)
        agree['all'] += int(all(same.values()))
        if not all(same.values()) and len(diffs) < 10:
            diffs.append(dict(frame=fi, h3=r, gate={n: int(g[n][t]) for n in REC_DT.names}))
    agree['compared'] = agree['rows'] - agree['h3_transient_rows']
    res['mode1_rows_vs_gate'] = agree
    res['differences'] = diffs
    return res
