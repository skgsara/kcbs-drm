#!/usr/bin/env python3
"""C4 (PLAN.md sections 5 and 6): the synthetic picks scored for LSF equivalence and audio identity. Development data
only (vb05 and am02, groups 0-249). PLAN.md calls this `tie_audio.py syn`; line D's tie_audio.py implements only its
`dev` mode, so this file is the `syn` mode, written for line C. Its decoder functions are copied from line D's
tie_audio.py (decode, same, snr), unchanged.

    python3 tie_audio_syn.py --out work/v4-k256-prep/role3-calib/ties/syn.json [--precheck-groups 3]
    (test options: --picks NPZ instead of calib/picks.npz; --gids G,G,... to decode only those groups)

Which picks: every wrong (exact-key) pick of every reported variant (v3_32, v3_64, B256, C256; calib/picks.npz from
C3) on the normal runs: role 1 (synr1, C1/C2) and roles 2 and 3 (the earlier K=256 runs, C256 fixups applied). There
are no synthetic candidate pickles, so the LSF equivalence is decided here by decoding. Each (record, context, key) is
decoded once even if several variants pick it.

Context: the one the search's chain re-score decodes a candidate in (lsf_joint_k.solve_role and main):
  role 1 (synr1)  the group's frames with only role 0 exact; role 1's unknown bytes copied from the role-0 word before;
                  roles 2/3 erased (good = roles 0 and 1).
  role 2 (syn)    role 1's late bytes (j5-j10) copied from the role-0 word before (main's `1 not in roles` step);
                  role 2's unknown bytes copied from the role-1 word before; role 3 erased.
  role 3 (syn)    as role 2's context after role 2 was solved with the VARIANT's own role-2 pick (ctx2_<v> in
                  picks.npz; role 3 is decoded on top of role 2), role 2 good; role 3's unknown bytes copied from the
                  role-0 word after.
Only the role's j0/j1 plaintext (cipher ^ key at its ACELP frames) differs between a key and the truth.

Per decoded key: lsf_equal_slots (every ACELP frame of the role; PLAN.md's LSF-equivalent), lsf_equal_all (all 60
frames), pcm_equal (int16 PCM bit-identical over all 60 frames), n_diff_frames, snr_db, max_abs_diff, XOR with the
truth, inactive_only (every ACELP frame of the role INACTIVE-coded). Self-check of the context: the chain score
recomputed from each decode (lsf_joint_k.chain_score) must equal the saved top_chain of that key in the list it came
from, up to a whole number (>= 0) of log(1e-3) BER terms (the order_valid term, which needs the sweep tables).
Pre-check (stops with exit 1 if it fails): on the first N groups of vb05, role 2, the truth key's PCM from the sweep
build equals the stock decoder's (work/evs_gcc_independent/EVS_dec).

Writes OUT (.json summary) and OUT.npz: per decoded key, and per picks.npz record and variant the three hit
conventions (hit_exact_<v>, hit_lsf_<v>, hit_audio_<v>). Null-run records (td3, td2) are not decoded: every pick there
is wrong by construction, and the truth-deleted runs removed every key LSF-equivalent to the truth (checked by
lsf_joint_k's own x_td_full_eq_slots = 0); their hit arrays are False.
"""
import json
import os
from pathlib import Path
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
from lsf_solve import KEYED, acelp, fit_scales, lap, load_groups, neighbour  # noqa: E402

SWEEP_BIN = ROOT/'work/dec03-lsf/EVS_dec_lsfsweep'
STOCK_BIN = ROOT/'work/evs_gcc_independent/EVS_dec'
PC = ROOT/'work/v4-k256-prep/role3-calib'
SETS = ('vb05', 'am02')
RUNS = ('n', 'td3', 'td2', 'r1')
VARS = ('v3_32', 'v3_64', 'B256', 'C256')
LOG_BER = np.log(1e-3)


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def decode(frames, good, binary=SWEEP_BIN, lsf=True):
    """(copied from ../dev-k256/tie_audio.py) (lsf (60, 16) float32 NaN where no record, pcm int16) of one decoder
    pass; lsf_sweep.sweep's statements plus the PCM it discards."""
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


def snr(pk, pt):
    e = np.sum((pk.astype(np.float64) - pt)**2)
    return float('inf') if e == 0 else float(10*np.log10(np.sum(pt.astype(np.float64)**2)/e))


class Args:
    skip, groups, min_acelp = 0, 250, 0.5


def groups(s, mode):
    return {G['gid']: G for G in load_groups(mode, str(ROOT/f'work/syn/{s}/syn.npz'), Args)}


def fill(G, fr, r):
    """solve_role's first statements: the role's unknown bytes copied from the neighbour word of `fr`."""
    rf = fr.copy()
    for s in range(r, 60, 4):
        nb = neighbour(r, s)
        for jj in range(11):
            if not G['known'][s, jj]:
                rf[s, 1 + KEYED[jj]] = fr[nb, 1 + KEYED[jj]]
    return rf


def slots_of(fr, r):
    return [s for s in range(r, 60, 4) if acelp(fr[s, 0])]


def set_key(rf, G, slots, key):
    t = rf.copy()
    c0 = G['frames'][slots, 1].astype(int)
    c1 = G['frames'][slots, 4].astype(int)
    t[slots, 1] = (c0 ^ (key >> 8)).astype(np.uint8)
    t[slots, 4] = (c1 ^ (key & 255)).astype(np.uint8)
    return t


def context(G, r, ctx2):
    """(rf, g2, slots) of role r: the frames the chain re-score sets the role's j0/j1 into, its good mask, the slots."""
    fr = G['frames'].copy()
    good = np.zeros(60, bool)
    good[0::4] = True
    good[1::4] = True
    if r != 1:                                   # syn mode, roles 2,3: main()'s `1 not in roles` step
        for s in range(1, 60, 4):
            for jj in range(11):
                if not G['known'][s, jj]:
                    fr[s, 1 + KEYED[jj]] = fr[s - 1, 1 + KEYED[jj]]
    if r == 3 and ctx2 >= 0:                     # role 2 solved first with this variant's pick
        rf2 = fill(G, fr, 2)
        s2 = slots_of(fr, 2)
        fr = set_key(rf2, G, s2, int(ctx2))
        good[2::4] = True
    rf = fill(G, fr, r)
    g2 = good.copy()
    g2[r::4] = True
    return rf, g2, slots_of(fr, r)


def chain_lap(lsf, good, scales):
    """lsf_joint_k.chain_score without its zero-weighted table term: the decoded-chain log density."""
    real = {f: lsf[f] for f in range(60) if not np.isnan(lsf[f]).all()}
    fr = sorted(f for f in real if good[f])
    sc = 0.0
    for u, w in zip(fr[:-1], fr[1:]):
        if w - u <= 3:
            sc += lap(real[w].astype(np.float64) - real[u], scales[w - u]).sum()
    return sc


def chain_ok(saved, recomputed, nslots):
    if not np.isfinite(saved):
        return None                              # key not listed in the saved list (cannot check)
    q = (saved - recomputed)/LOG_BER
    return bool(abs(q - round(q)) < 1e-6 and -1e-6 <= q <= nslots + 1e-6)


def main():
    out = Path(arg('--out'))
    out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    P = np.load(arg('--picks', str(PC/'calib/picks.npz')))
    only = {int(x) for x in arg('--gids').split(',')} if arg('--gids') else None
    scales = fit_scales(str(ROOT/'work/devsets/devvals.npz'), [])
    res = dict(picks=arg('--picks', str((PC/'calib/picks.npz').relative_to(ROOT))), gids_only=sorted(only) if only else None,
               sweep_bin=str(SWEEP_BIN.relative_to(ROOT)),
               stock_bin=str(STOCK_BIN.relative_to(ROOT)))
    Gs = {(s, m): groups(s, m) for s in SETS for m in ('syn', 'synr1')}
    # pre-check: sweep build PCM == stock decoder PCM (truth key, role 2, first N vb05 groups)
    rows = []
    for g in sorted(Gs[('vb05', 'syn')])[:int(arg('--precheck-groups', 3))]:
        G = Gs[('vb05', 'syn')][g]
        rf, g2, sl = context(G, 2, -1)
        t = set_key(rf, G, sl, (int(G['ks'][22]) << 8) | int(G['ks'][23]))
        _, ps = decode(t, g2)
        _, pk = decode(t, g2, STOCK_BIN, lsf=False)
        rows.append(dict(gid=int(g), n_sweep=int(len(ps)), n_stock=int(len(pk)),
                         equal=bool(len(ps) == len(pk) and np.array_equal(ps, pk))))
    res['precheck'] = dict(groups=rows, pass_=all(r['equal'] for r in rows))
    print('precheck', res['precheck'], flush=True)
    if not res['precheck']['pass_']:
        out.write_text(json.dumps(res, indent=1))
        print('PRE-CHECK FAILED: stop')
        sys.exit(1)
    n = len(P['gid'])
    hit = {(cv, v): np.zeros(n, bool) for cv in ('exact', 'lsf', 'audio') for v in VARS}
    cache, truth_cache = {}, {}
    rec = {k: [] for k in ('set', 'run', 'gid', 'role', 'ctx2', 'key', 'truth', 'xor', 'lsf_equal_slots', 'lsf_equal_all',
                           'pcm_equal', 'n_diff_frames', 'snr_db', 'max_abs_diff', 'inactive_only', 'chain_ok_key',
                           'chain_ok_truth', 'variants')}
    for i in range(n):
        s, run, g, r, t = SETS[P['set'][i]], RUNS[P['run'][i]], int(P['gid'][i]), int(P['role'][i]), int(P['truth'][i])
        for v in VARS:
            p = int(P[f'pick_{v}'][i])
            hit[('exact', v)][i] = p == t
            if run in ('td3', 'td2') or p == t or (only is not None and g not in only):
                hit[('lsf', v)][i] = hit[('audio', v)][i] = p == t
                continue
            ctx2 = int(P[f'ctx2_{v}'][i])
            ck = (s, run, g, r, ctx2, p)
            if ck not in cache:
                G = Gs[(s, 'synr1' if run == 'r1' else 'syn')][g]
                rf, g2, sl = context(G, r, ctx2)
                tk = (s, run, g, r, ctx2)
                if tk not in truth_cache:
                    truth_cache[tk] = decode(set_key(rf, G, sl, t), g2)
                lt, pt = truth_cache[tk]
                lk, pk = decode(set_key(rf, G, sl, p), g2)
                fams = [family(G['frames'][q, 0]) for q in sl]
                fd = (pk.reshape(-1, 320) != pt.reshape(-1, 320)).any(1) if len(pk) == len(pt) and len(pk) % 320 == 0 else None
                d = dict(lsf_equal_slots=same(lk[sl], lt[sl]), lsf_equal_all=same(lk, lt),
                         pcm_equal=bool(len(pk) == len(pt) and np.array_equal(pk, pt)),
                         n_diff_frames=int(fd.sum()) if fd is not None else -1,
                         snr_db=snr(pk, pt) if len(pk) == len(pt) else float('nan'),
                         max_abs_diff=int(np.abs(pk.astype(int) - pt).max()) if len(pk) == len(pt) else -1,
                         inactive_only=bool(sl) and all(f == 'I' for f in fams),
                         chain_ok_key=chain_ok(float(P[f'pchain_{v}'][i]), chain_lap(lk, g2, scales), len(sl)),
                         chain_ok_truth=chain_ok(float(P[f'tchain_{v}'][i]), chain_lap(lt, g2, scales), len(sl)),
                         variants=[])
                cache[ck] = d
            d = cache[ck]
            d['variants'].append(v)
            hit[('lsf', v)][i] = d['lsf_equal_slots']
            hit[('audio', v)][i] = d['lsf_equal_slots'] and d['pcm_equal']
        if (i + 1) % 500 == 0:
            print(i + 1, 'records', len(cache), 'keys decoded', f'{time.time() - t0:.0f}s', flush=True)
    for (s, run, g, r, ctx2, p), d in cache.items():
        t = int(P['truth'][np.flatnonzero((P['set'] == SETS.index(s)) & (P['run'] == RUNS.index(run)) & (P['gid'] == g)
                                          & (P['role'] == r))[0]])
        for k, val in (('set', SETS.index(s)), ('run', RUNS.index(run)), ('gid', g), ('role', r), ('ctx2', ctx2),
                       ('key', p), ('truth', t), ('xor', p ^ t)):
            rec[k].append(val)
        for k in ('lsf_equal_slots', 'lsf_equal_all', 'pcm_equal', 'n_diff_frames', 'snr_db', 'max_abs_diff', 'inactive_only'):
            rec[k].append(d[k])
        rec['chain_ok_key'].append(-1 if d['chain_ok_key'] is None else int(d['chain_ok_key']))
        rec['chain_ok_truth'].append(-1 if d['chain_ok_truth'] is None else int(d['chain_ok_truth']))
        rec['variants'].append(','.join(d['variants']))
    A = {k: np.array(v) for k, v in rec.items()}
    H = {f'hit_{cv}_{v}': hit[(cv, v)] for (cv, v) in hit}
    np.savez_compressed(out.with_suffix('.npz'), **A, **H)
    ck_key = A['chain_ok_key'][A['chain_ok_key'] >= 0] if len(A['key']) else np.array([])
    ck_tr = A['chain_ok_truth'][A['chain_ok_truth'] >= 0] if len(A['key']) else np.array([])
    eqv = np.flatnonzero(A['lsf_equal_slots']) if len(A['key']) else []
    res.update(
        n_records=n, n_keys_decoded=len(cache), n_truth_decodes=len(truth_cache), wall_s=round(time.time() - t0, 1),
        self_check=dict(chain_key_checked=int(len(ck_key)), chain_key_ok=int(ck_key.sum()),
                        chain_truth_checked=int(len(ck_tr)), chain_truth_ok=int(ck_tr.sum())),
        per_run_role={f'{s}-{run}-r{r}': dict(
            wrong_keys_decoded=int(((A['set'] == si) & (A['run'] == ri) & (A['role'] == r)).sum()),
            lsf_equivalent=int(((A['set'] == si) & (A['run'] == ri) & (A['role'] == r) & A['lsf_equal_slots']).sum()),
            pcm_identical=int(((A['set'] == si) & (A['run'] == ri) & (A['role'] == r) & A['lsf_equal_slots']
                               & A['pcm_equal']).sum()))
            for si, s in enumerate(SETS) for ri, run in enumerate(RUNS) if run in ('n', 'r1')
            for r in ((1,) if run == 'r1' else (2, 3))},
        lsf_equivalent_keys=[dict(set=SETS[int(A['set'][j])], run=RUNS[int(A['run'][j])], gid=int(A['gid'][j]),
                                  role=int(A['role'][j]), key=int(A['key'][j]), truth=int(A['truth'][j]),
                                  xor=int(A['xor'][j]), pcm_equal=bool(A['pcm_equal'][j]), snr_db=float(A['snr_db'][j]),
                                  n_diff_frames=int(A['n_diff_frames'][j]), max_abs_diff=int(A['max_abs_diff'][j]),
                                  inactive_only=bool(A['inactive_only'][j]), lsf_equal_all=bool(A['lsf_equal_all'][j]),
                                  variants=str(A['variants'][j]))
                             for j in eqv],
        wrong_picks_by_variant={f'{s}-{run}-r{r}': {v: dict(
            wrong=int((~hit[('exact', v)] & m).sum()), lsf_equivalent=int((hit[('lsf', v)] & ~hit[('exact', v)] & m).sum()),
            audio_identical=int((hit[('audio', v)] & ~hit[('exact', v)] & m).sum())) for v in VARS}
            for si, s in enumerate(SETS) for ri, run in enumerate(RUNS) if run in ('n', 'r1')
            for r in ((1,) if run == 'r1' else (2, 3))
            for m in [(P['set'] == si) & (P['run'] == ri) & (P['role'] == r)]})
    sc = res['self_check']
    sc['pass_'] = bool(sc['chain_key_ok'] == sc['chain_key_checked'] and sc['chain_truth_ok'] == sc['chain_truth_checked'])
    out.write_text(json.dumps(res, indent=1, default=lambda x: x.item() if hasattr(x, 'item') else str(x)))
    print(json.dumps({k: v for k, v in res.items() if k != 'lsf_equivalent_keys'}, indent=1, default=str))
    sys.exit(0 if sc['pass_'] else 1)


if __name__ == '__main__':
    main()
