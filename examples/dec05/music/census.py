"""Experiment 1 — eligibility-ceiling census (examples/dec05/music/PLAN.md).

What share of hidden music words (roles 1-3, mode 0xF8..0xFF) lies in role-groups a
gate-accepted solver could in principle commit?  Counts, weighted by transform words and
per capture and role, the share in gate/LR eligibility classes, and evaluates the kill rule
T6 u H9 >= 70% on both DEV captures.

    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec05/music/census.py OUT.json

Data: work/devsets/{dev0448,dev1246}.npz (clear per-frame modes + text/CRC keys ks).  The
sealed contrib/ tree is not touched.  Gate frames (TCX20 without ctx-HM): read exactly for
roles 0-1 with the TCX20 probe after de-masking j0..j10 (role 0) / j0..j4 (role 1); for
roles 2-3 the ctx-HM flag is not readable, so two columns are given -- CEIL (ctx-HM = 0, every
TCX20 frame a gate frame) and EST (the group's roles 0-1 ctx-HM rate applied).  HQ LR frames
use the clear 0xF8 count as a proxy until the HQ probe is rebuilt; it UNDER-counts true LR frames
by ~2% (some LR frames are 0xF9/0xFA non-transient), so the H-columns slightly under-count and the
CEIL column is not a strict upper bound on the HQ axis.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'work/a3h/tcx20/probe'))
from evs_candidates import group_frames_from_du          # noqa: E402
from tcxprobe import TcxPool, is_tcx20                    # noqa: E402

KEYED = np.arange(0, 32, 3)        # masked payload offsets j0..j10
DEV = {'dev0448': ('work/devsets/dev0448.npz', '3205'),
       'dev1246': ('work/devsets/dev1246.npz', '6140')}
TCX = lambda m: (m >= 0xFC) & (m <= 0xFF)       # noqa: E731
HQ = lambda m: (m >= 0xF8) & (m <= 0xFB)        # noqa: E731
MUS = lambda m: (m >= 0xF8) & (m <= 0xFF)       # noqa: E731


def ctxhm_flags(tp, frames):
    """ctx-HM flag per frame (read from the probe's compact vals[:, 9], as in dev_broadcast.py)."""
    return tp.light(frames, compact=1)['vals'][:, 9] != 0


def census_capture(tp, path):
    z = np.load(path, allow_pickle=True)
    du, ks, modes, acc = z['du'], z['ks'], z['modes'], z['accepted']
    G = len(du)
    role = np.arange(60) % 4

    # per (group, role): transform words, TCX20, HQ, 0xF8 (LR proxy), and gate-frame counts.
    nmus = np.zeros((G, 4), int)
    ntcx = np.zeros((G, 4), int)
    nhq = np.zeros((G, 4), int)
    nf8 = np.zeros((G, 4), int)
    ngate = np.full((G, 4), -1, int)     # exact for roles 0-1; -1 (unknown) for roles 2-3
    nhm01 = np.zeros(G, int)             # ctx-HM TCX20 frames in roles 0-1
    ntcx01 = np.zeros(G, int)            # TCX20 frames in roles 0-1

    for g in range(G):
        f = group_frames_from_du(du[g]).copy()
        m = modes[g]
        for r in range(4):
            sel = role == r
            nmus[g, r] = int(MUS(m[sel]).sum())
            ntcx[g, r] = int(TCX(m[sel]).sum())
            nhq[g, r] = int(HQ(m[sel]).sum())
            nf8[g, r] = int((m[sel] == 0xF8).sum())
        # de-mask role 0 (j0..j10) and role 1 (j0..j4), read ctx-HM exactly there
        f[0::4, 1 + KEYED] ^= ks[g][:11]
        f[1::4, 1 + KEYED[:5]] ^= ks[g][11:16]
        for r in (0, 1):
            fr = f[r::4]
            tcx = is_tcx20(fr)
            hm = ctxhm_flags(tp, fr)
            ngate[g, r] = int((tcx & ~hm).sum())
            nhm01[g] += int((tcx & hm).sum())
            ntcx01[g] += int(tcx.sum())
    # ctx-HM rate per group from roles 0-1 (fallback to pooled rate when the group has no TCX20 there)
    pooled_rate = nhm01.sum() / max(1, ntcx01.sum())
    rate = np.where(ntcx01 > 0, nhm01 / np.maximum(1, ntcx01), pooled_rate)
    # roles 2-3 estimate: EST applies the group rate; CEIL assumes no ctx-HM
    ngate_est = ngate.astype(float).copy()
    for r in (2, 3):
        ngate_est[:, r] = ntcx[:, r] * (1.0 - rate)
    ngate_ceil = ngate.astype(float).copy()
    for r in (2, 3):
        ngate_ceil[:, r] = ntcx[:, r]

    return dict(G=G, acc=acc, nmus=nmus, ntcx=ntcx, nhq=nhq, nf8=nf8,
                ngate=ngate, ngate_est=ngate_est, ngate_ceil=ngate_ceil,
                ctxhm_rate=float(pooled_rate))


def shares(c, roles, gate_col, mask=None):
    """Shares of hidden music WORDS in each eligibility class, over the given roles.

    A TCX20 gate (T6/T8, >=6/>=8 gate frames) only validates the role's TCX20 mask, so it makes
    the role's TCX20 words committable, NOT its HQ words.  An HQ gate (H9/H13, >=9/>=13 LR frames)
    makes the role's HQ words committable.  So T-classes are weighted by TCX20 words, H-classes by
    HQ words, and the union counts (TCX words in a T-pass) + (HQ words in an H-pass) -- disjoint by
    family -- over all hidden music words.  The joint class (both gates) credits all music words of
    roles that clear both.  gate_col: (G,4) float TCX20 gate-frame counts.  mask: group selector."""
    G = c['G']
    gsel = np.ones(G, bool) if mask is None else mask
    wmus = c['nmus'][:, roles][gsel]            # all transform words (denominator)
    wtcx = c['ntcx'][:, roles][gsel]            # TCX20 words
    whq = c['nhq'][:, roles][gsel]              # HQ words
    g = gate_col[:, roles][gsel]
    t6, t8, g4 = g >= 6, g >= 8, g >= 4
    lr = c['nf8'][:, roles][gsel]
    lr9, lr13, lr5 = lr >= 9, lr >= 13, lr >= 5
    tot = wmus.sum()
    fm = lambda w, cond: float((w * cond).sum() / tot) if tot else 0.0   # noqa: E731
    return dict(words=int(tot), tcx_words=int(wtcx.sum()), hq_words=int(whq.sum()),
                T6=fm(wtcx, t6), T8=fm(wtcx, t8),           # TCX20 words in a passing role
                H9=fm(whq, lr9), H13=fm(whq, lr13),         # HQ words in a passing role
                union_T6_H9=fm(wtcx, t6) + fm(whq, lr9),
                union_T8_H13=fm(wtcx, t8) + fm(whq, lr13),
                joint_g4_lr5=fm(wmus, g4 & lr5))


def census_transport(tdir, ctxhm_rate):
    """Mode-byte-only ceiling for a Dec-4 keyed transport (clear modes; no key needed).
    ctx-HM is not read here, so T-classes use ngate_est = ntcx*(1-rate) and ngate_ceil = ntcx."""
    sys.path.insert(0, str(ROOT / 'examples/dec05/music'))
    sys.path.insert(0, str(ROOT / 'contrib/kcbsdrm/scripts'))
    from group_key_audit import MODE_POSITIONS, PACKET_STARTS      # noqa: E402
    d = np.load(Path(tdir) / 'data_units.npz')
    # build per-(counter) 60-mode arrays
    gmodes = {}
    for c, ph, du in zip(d['counters'], d['phases'], d['du']):
        arr = gmodes.setdefault(int(c), np.zeros(60, np.uint8))
        for j, mode in enumerate(MODE_POSITIONS):
            arr[int(ph) * 20 + j] = du[mode]
    cs = sorted(gmodes)
    M = np.stack([gmodes[c] for c in cs])          # (G, 60), only slots seen are nonzero
    G = len(cs)
    role = np.arange(60) % 4
    nmus = np.zeros((G, 4), int); ntcx = np.zeros((G, 4), int)
    nhq = np.zeros((G, 4), int); nf8 = np.zeros((G, 4), int)
    for g in range(G):
        for r in range(4):
            m = M[g][role == r]
            nmus[g, r] = int(MUS(m).sum()); ntcx[g, r] = int(TCX(m).sum())
            nhq[g, r] = int(HQ(m).sum()); nf8[g, r] = int((m == 0xF8).sum())
    ge = ntcx.astype(float) * (1.0 - ctxhm_rate)
    gc = ntcx.astype(float)
    c = dict(G=G, acc=np.ones(G, bool), nmus=nmus, ntcx=ntcx, nhq=nhq, nf8=nf8)
    hidden = [1, 2, 3]
    return dict(ctxhm_rate_applied=round(float(ctxhm_rate), 4), groups=G,
                est=dict(all=shares(c, hidden, ge), by_role={str(r): shares(c, [r], ge) for r in hidden}),
                ceil=dict(all=shares(c, hidden, gc)),
                control_role0_share=round(float(nmus[:, 0].sum() / max(1, nmus.sum())), 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--dec4', nargs='*', default=['work/reflabel/merged-2200/transport'],
                    help='Dec-4 keyed transport dirs (mode-byte ceiling)')
    a = ap.parse_args()
    t0 = time.time()
    import hashlib
    prov = {}
    for _, (path, _b) in DEV.items():
        p = ROOT / path
        if p.exists():
            prov[path] = hashlib.sha256(p.read_bytes()).hexdigest()
    probe = ROOT / 'work/a3h/tcx20/probe/tcx_probe'
    if probe.exists():
        prov['tcx_probe'] = hashlib.sha256(probe.read_bytes()).hexdigest()
    out = dict(experiment='eligibility-ceiling census (PLAN.md Experiment 1)',
               plan='examples/dec05/music/PLAN.md', provenance=prov, captures={})
    with TcxPool(2) as tp:
        for cap, (path, band) in DEV.items():
            c = census_capture(tp, str(ROOT / path))
            hidden = [1, 2, 3]
            # headline shares over all hidden music words, keyed (accepted) and all received
            res = dict(band=band, ctxhm_rate_roles01=c['ctxhm_rate'])
            for col_name, col in (('est', c['ngate_est']), ('ceil', c['ngate_ceil'])):
                res[col_name] = dict(
                    accepted=shares(c, hidden, col, mask=c['acc']),
                    all=shares(c, hidden, col),
                    by_role={str(r): shares(c, [r], col, mask=c['acc']) for r in hidden})
            # role-0 control (exact gate column)
            res['control_role0_words'] = int(c['nmus'][:, 0].sum())
            res['control_all_music_words'] = int(c['nmus'].sum())
            res['control_role0_share'] = round(float(c['nmus'][:, 0].sum() / c['nmus'].sum()), 4)
            # LR-proxy control: groups with >=9 0xF8 frames, per hidden role (all groups AND accepted),
            # to reproduce the MAP's 513/518/512 of 1,805 (pooled, all groups).
            res['control_groups_ge9_f8_all'] = {str(r): int((c['nf8'][:, r] >= 9).sum()) for r in hidden}
            res['control_groups_ge9_f8_accepted'] = {str(r): int(((c['nf8'][:, r] >= 9) & c['acc']).sum()) for r in hidden}
            res['control_total_groups'] = int(c['G'])
            res['control_accepted_groups'] = int(c['acc'].sum())
            # TCX20 role-0 eligibility at >=6 gate frames, as a ROLE-FRACTION over ALL accepted groups
            # (the MAP's denominator) -- reproduces 49.3%/25.3%.  Also the TCX-bearing-only fraction.
            r0g = c['ngate'][:, 0]
            e6 = (r0g >= 6) & c['acc']
            res['control_role0_ge6gate_frac_allaccepted'] = round(float(e6.sum() / max(1, c['acc'].sum())), 4)
            tcxbear = c['acc'] & (c['ntcx'][:, 0] > 0)
            res['control_role0_ge6gate_frac_tcxbearing'] = round(float(((r0g >= 6) & tcxbear).sum()
                                                                       / max(1, tcxbear.sum())), 4)
            # word-share version (the census weighting), for reference
            e6w = (r0g[c['acc']] >= 6)
            res['control_role0_tcx_ge6gate_wordshare'] = round(float((c['ntcx'][:, 0][c['acc']] * e6w).sum()
                                                                      / max(1, c['ntcx'][:, 0][c['acc']].sum())), 4)
            out['captures'][cap] = res
        # Dec-4 keyed transports: mode-byte ceiling, applying the dev1246 (6140) ctx-HM rate
        rate6140 = out['captures'].get('dev1246', {}).get('ctxhm_rate_roles01', 0.20)
        dec4 = {}
        for tdir in a.dec4:
            p = ROOT / tdir
            if (p / 'data_units.npz').exists():
                dec4[tdir] = census_transport(str(p), rate6140)
        if dec4:
            out['dec4'] = dec4
    # kill evaluation
    kill = {}
    for cap, r in out['captures'].items():
        kill[cap] = dict(union_T6_H9_est=r['est']['accepted']['union_T6_H9'],
                         union_T6_H9_ceil=r['ceil']['accepted']['union_T6_H9'])
    both_est_ge70 = all(k['union_T6_H9_est'] >= 0.70 for k in kill.values())
    one_est_ge70 = any(k['union_T6_H9_est'] >= 0.70 for k in kill.values())
    out['kill'] = dict(by_capture=kill,
                       verdict=('M2 reachable for >=1 class' if one_est_ge70 else
                                'M2 out of reach IQ-only (T6uH9 < 70% on both)'),
                       both_ge70=both_est_ge70, one_ge70=one_est_ge70)
    out['seconds'] = round(time.time() - t0, 1)
    Path(a.out).write_text(json.dumps(out, indent=2))
    print(json.dumps(out['kill'], indent=2))
    for cap, r in out['captures'].items():
        acc = r['est']['accepted']
        print(cap, r['band'], 'role0 share %.3f' % r['control_role0_share'],
              '| hidden words', acc['words'],
              '| T6 %.3f H9 %.3f T6uH9(est) %.3f (ceil) %.3f joint %.3f'
              % (acc['T6'], acc['H9'], acc['union_T6_H9'],
                 r['ceil']['accepted']['union_T6_H9'], acc['joint_g4_lr5']))
    print('wrote', a.out, out['seconds'], 's')


if __name__ == '__main__':
    main()
