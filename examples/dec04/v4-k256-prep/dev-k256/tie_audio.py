#!/usr/bin/env python3
"""D5 (PLAN.md section 5, prerequisite 2): do the DEV keys that decode to the truth's LSF vectors also decode to the
truth's audio? Development data only (the two DEV captures, role 1 pseudo-hidden).

    python3 tie_audio.py dev --out work/v4-k256-prep/dev-k256/ties/dev.json [--dev DIR] [--precheck-groups 3] [--caps C,...]

(The plan's `syn` mode, C4, belongs to the calibration line and is not implemented here.)

Selection, as the critique's equiv_check (examples/dec03/v4-k64/analyse.py) but on the role's ACELP frames, which is
PLAN.md's LSF-equivalent definition: in every saved K=256 DEV list (DIR/cands-<cap>-r1.pkl, D1 and D2), every listed
key whose saved whole-group decoded LSF chain equals the truth's on every ACELP frame of the role (float32, NaN == NaN).
The truth's chain is the saved one when the truth is listed; otherwise the truth is decoded here (natural misses), so
a listed key equivalent to an unlisted truth is found too.

Decoding context: the one the search's chain re-score decodes a candidate in (lsf_joint_k.decode_real): the group's
frames with the pseudo-hidden role's unknown bytes copied from the neighbour word (solve_role's statements), the
role's j0/j1 at its ACELP frames set to cipher ^ key, roles 2/3 erased (the saved `good` mask). Only the role's j0/j1
plaintext differs between a key and the truth. Each decode runs the LSF-sweep build of the stock decoder
(work/dec03-lsf/EVS_dec_lsfsweep, no sweep frames, as decode_real) and keeps both its LSF records and its 16 kHz int16
PCM (-no_delay_cmp, 60 x 320 samples).

Per decoded key (and the truth): lsf_equal_slots / lsf_equal_all (every ACELP frame of the role / every frame of the
group), pcm_equal (all 60 frames, int16 bit-identical), n_diff_frames (320-sample frames with any difference), snr_db
(10 log10 sum truth^2 / sum (key - truth)^2; inf when identical), max_abs_diff, the XOR of key and truth, and whether
every ACELP frame of the role is INACTIVE-coded (mode family 'I', 0x70-0x77, lsf_joint_k.family). Self-check: the
LSF decode of every key here must equal its saved chain in the candidate pickle (the context is reproduced exactly).

Pre-check (stops with exit 1 if it fails): on the first N groups of dev1246, the truth key's PCM from the sweep build
equals the stock decoder's (work/evs_gcc_independent/EVS_dec) on the same G.192 stream.
"""
import json
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT/'examples/dec03/lsf-pair'))
sys.path.insert(0, str(ROOT/'examples/dec03/v4-k64'))
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import write_g192  # noqa: E402
from lsf_joint_k import family  # noqa: E402
from lsf_solve import KEYED, load_groups, neighbour  # noqa: E402

SWEEP_BIN = ROOT/'work/dec03-lsf/EVS_dec_lsfsweep'
STOCK_BIN = ROOT/'work/evs_gcc_independent/EVS_dec'
CAPS = ('dev1246', 'dev0448')


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def decode(frames, good, binary=SWEEP_BIN, lsf=True):
    """(lsf (60, 16) float32 NaN where no record, pcm int16) of one decoder pass; lsf_sweep.sweep's statements plus the
    PCM it discards."""
    with tempfile.TemporaryDirectory() as tmp:
        stream, raw, rec = os.path.join(tmp, 's.192'), os.path.join(tmp, 's.raw'), os.path.join(tmp, 'sweep.bin')
        write_g192(stream, frames, good)
        env = dict(os.environ)
        if lsf:
            env.update(EVS_LSF_SWEEP_OUT=rec, EVS_LSF_SWEEP_FRAMES='')
        subprocess.run([str(binary), '-q', '-no_delay_cmp', '16', stream, raw], check=True, capture_output=True, env=env)
        pcm = np.fromfile(raw, '<i2')
        out = np.full((60, 16), np.nan, np.float32)
        if lsf:
            data = np.fromfile(rec, np.uint8)
            k = 0
            while k < len(data):
                fr, n = np.frombuffer(data[k:k+8], '<i4')
                k += 8
                arr = np.frombuffer(data[k:k + 76*n], '<f4').reshape(n, 19)
                k += 76*n
                if n == 1 and 0 <= fr < 60:
                    out[int(fr)] = arr[0, :16]
    return out, pcm


def same(a, b):
    return bool(np.all((a == b) | (np.isnan(a) & np.isnan(b))))


def context(G, r):
    """solve_role's rf before the chain re-score (the role's unknown bytes copied from the neighbour word)."""
    fr = G['frames'].copy()
    rf = fr.copy()
    for s in range(r, 60, 4):
        nb = neighbour(r, s)
        for jj in range(11):
            if not G['known'][s, jj]:
                rf[s, 1 + KEYED[jj]] = fr[nb, 1 + KEYED[jj]]
    return rf


def trial(rf, G, slots, key):
    t = rf.copy()
    c0 = G['frames'][slots, 1].astype(int)
    c1 = G['frames'][slots, 4].astype(int)
    t[slots, 1] = (c0 ^ (key >> 8)).astype(np.uint8)
    t[slots, 4] = (c1 ^ (key & 255)).astype(np.uint8)
    return t


def snr(pk, pt):
    e = np.sum((pk.astype(np.float64) - pt)**2)
    return float('inf') if e == 0 else float(10*np.log10(np.sum(pt.astype(np.float64)**2)/e))


def groups(cap):
    class A:
        skip, groups, min_acelp = 0, 10**9, 0.5
    return {G['gid']: G for G in load_groups('dev', str(ROOT/f'work/devsets/{cap}.npz'), A)}


def precheck(cands, Gs, n):
    rows = []
    for C in cands[:n]:
        G = Gs[int(C['gid'])]
        slots = list(C['slots'])
        t = trial(context(G, int(C['role'])), G, slots, int(C['truth']))
        _, p_sweep = decode(t, C['good'])
        _, p_stock = decode(t, C['good'], STOCK_BIN, lsf=False)
        rows.append(dict(gid=int(C['gid']), n_sweep=int(len(p_sweep)), n_stock=int(len(p_stock)),
                         equal=bool(len(p_sweep) == len(p_stock) and np.array_equal(p_sweep, p_stock))))
    return dict(groups=rows, pass_=all(r['equal'] for r in rows))


def main():
    assert sys.argv[1] == 'dev', 'only the dev mode is implemented here'
    out = Path(arg('--out'))
    out.parent.mkdir(parents=True, exist_ok=True)
    ddir = Path(arg('--dev', str(ROOT/'work/v4-k256-prep/dev-k256/dev256')))
    t0 = time.time()
    res = dict(source=str(ddir), sweep_bin=str(SWEEP_BIN.relative_to(ROOT)), stock_bin=str(STOCK_BIN.relative_to(ROOT)))
    data = {}
    global CAPS
    CAPS = tuple(arg('--caps', ','.join(CAPS)).split(','))
    for cap in CAPS:
        with open(ddir/f'cands-{cap}-r1.pkl', 'rb') as fh:
            data[cap] = (pickle.load(fh), groups(cap))
    res['precheck'] = precheck(*data['dev1246'], int(arg('--precheck-groups', 3)))
    print('precheck', res['precheck'], flush=True)
    if not res['precheck']['pass_']:
        out.write_text(json.dumps(res, indent=1))
        print('PRE-CHECK FAILED: stop')
        sys.exit(1)
    rec = {k: [] for k in ('cap', 'gid', 'role', 'key', 'truth', 'rank', 'truth_rank', 'lsf_equal_slots', 'lsf_equal_all',
                           'pcm_equal', 'n_diff_frames', 'snr_db', 'max_abs_diff', 'xor', 'inactive_only',
                           'saved_chain_matches')}
    roles = []
    n_dec = 0
    for ci, cap in enumerate(CAPS):
        cands, Gs = data[cap]
        for C in cands:
            G = Gs[int(C['gid'])]
            r, slots, top, truth = int(C['role']), list(C['slots']), np.asarray(C['top']), int(C['truth'])
            rf = context(G, r)
            ti = np.flatnonzero(top == truth)
            fams = [family(C['modes'][s]) for s in slots]
            inactive = bool(slots) and all(f == 'I' for f in fams)
            lt, pt = decode(trial(rf, G, slots, truth), C['good'])
            n_dec += 1
            truth_chain_ok = same(lt, C['real'][ti[0]]) if len(ti) else None
            rt = C['real'][ti[0]] if len(ti) else lt
            eqs = [j for j in range(len(top)) if (not len(ti) or j != ti[0]) and same(C['real'][j][slots], rt[slots])]
            roles.append(dict(cap=cap, gid=int(C['gid']), role=r, n_listed=int(len(top)), truth_rank=int(ti[0]) if len(ti) else -1,
                              n_lsf_equiv_slots=len(eqs), inactive_only=inactive, families=''.join(fams),
                              truth_decode_matches_saved_chain=truth_chain_ok))
            for j in eqs:
                key = int(top[j])
                lk, pk = decode(trial(rf, G, slots, key), C['good'])
                n_dec += 1
                fd = (pk.reshape(-1, 320) != pt.reshape(-1, 320)).any(1) if len(pk) == len(pt) and len(pk) % 320 == 0 else None
                rec['cap'].append(ci)
                rec['gid'].append(int(C['gid']))
                rec['role'].append(r)
                rec['key'].append(key)
                rec['truth'].append(truth)
                rec['rank'].append(j)
                rec['truth_rank'].append(int(ti[0]) if len(ti) else -1)
                rec['lsf_equal_slots'].append(same(lk[slots], lt[slots]))
                rec['lsf_equal_all'].append(same(lk, lt))
                rec['pcm_equal'].append(bool(len(pk) == len(pt) and np.array_equal(pk, pt)))
                rec['n_diff_frames'].append(int(fd.sum()) if fd is not None else -1)
                rec['snr_db'].append(snr(pk, pt) if len(pk) == len(pt) else float('nan'))
                rec['max_abs_diff'].append(int(np.abs(pk.astype(int) - pt).max()) if len(pk) == len(pt) else -1)
                rec['xor'].append(key ^ truth)
                rec['inactive_only'].append(inactive)
                rec['saved_chain_matches'].append(same(lk, C['real'][j]))
        print(cap, 'roles', len(cands), 'decodes so far', n_dec, f'{time.time() - t0:.0f}s', flush=True)
    A = {k: np.array(v) for k, v in rec.items()}
    np.savez_compressed(out.with_suffix('.npz'), **A, caps=np.array(CAPS))
    tie_roles = [x for x in roles if x['n_lsf_equiv_slots']]
    keys_per_role = {}
    for i in range(len(A['key'])):
        keys_per_role.setdefault((int(A['cap'][i]), int(A['gid'][i])), []).append(i)
    res.update(
        n_roles=len(roles), n_decodes=n_dec, wall_s=round(time.time() - t0, 1),
        self_check=dict(truth_decode_matches_saved_chain=all(x['truth_decode_matches_saved_chain'] for x in roles
                                                              if x['truth_decode_matches_saved_chain'] is not None),
                        key_decodes_match_saved_chain=bool(A['saved_chain_matches'].all()) if len(A['key']) else True),
        n_roles_with_lsf_equivalent_key_listed=len(tie_roles),
        n_roles_with_lsf_equivalent_key_listed_per_cap={c: sum(x['cap'] == c for x in tie_roles) for c in CAPS},
        n_lsf_equivalent_keys=int(len(A['key'])),
        n_pcm_identical_keys=int(A['pcm_equal'].sum()) if len(A['key']) else 0,
        n_lsf_equal_all_frames=int(A['lsf_equal_all'].sum()) if len(A['key']) else 0,
        roles_all_ties_pcm_identical=sum(all(A['pcm_equal'][i] for i in ix) for ix in keys_per_role.values()),
        roles_no_tie_pcm_identical=sum(not any(A['pcm_equal'][i] for i in ix) for ix in keys_per_role.values()),
        tie_roles_inactive_only=sum(x['inactive_only'] for x in tie_roles),
        tie_sizes=sorted({x['n_lsf_equiv_slots'] for x in tie_roles}),
        xor_values=sorted({int(v) for v in A['xor']}) if len(A['key']) else [],
        non_identical=[dict(cap=CAPS[int(A['cap'][i])], gid=int(A['gid'][i]), key=int(A['key'][i]), xor=int(A['xor'][i]),
                            snr_db=float(A['snr_db'][i]), n_diff_frames=int(A['n_diff_frames'][i]),
                            max_abs_diff=int(A['max_abs_diff'][i]), inactive_only=bool(A['inactive_only'][i]),
                            lsf_equal_all=bool(A['lsf_equal_all'][i]))
                       for i in range(len(A['key'])) if not A['pcm_equal'][i]],
        natural_misses=[x for x in roles if x['truth_rank'] < 0],
        tie_roles=tie_roles)
    res['self_check']['pass_'] = bool(res['self_check']['truth_decode_matches_saved_chain'] and res['self_check']['key_decodes_match_saved_chain'])
    out.write_text(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, 'item') else str(x)))
    print(json.dumps({k: v for k, v in res.items() if k not in ('tie_roles', 'non_identical', 'natural_misses')}, default=str))
    sys.exit(0 if res['self_check']['pass_'] else 1)


if __name__ == '__main__':
    main()
