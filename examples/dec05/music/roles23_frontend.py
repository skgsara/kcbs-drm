"""Experiment 2 — roles 2-3 front end on real geometry (PLAN.md Experiment 2 / design.md 6.2).

Hide role-1 j0..j4 on the DEV captures (truth = text keys ks[11..15]) and measure whether the
structured front end puts the true j0..j4 into a handed-on set of K.  Role 1 is the only hidden
role with real truth on broadcast, and its geometry (reference = the same-cycle role-0 TCX20
frame) is the closest real analogue of the role-3/role-2 geometry.

Per role, each factor's truth rank is measured, then the EMPIRICAL JOINT truth-in-set is reported
at the design's box allocations (no independence assumption):

  j0 header (b0,b1)   : predicted from the previous slot's (same-cycle role-0) mode byte -> exact.
  j2 LTP (lag,gain)   : enumerate the 256 j2 values, decode, read ltp_lag_idx/ltp_gain_idx; rank the
                        distinct 5-bit lag masks by continuity |lag-lag0| and the 2-bit gain masks by
                        |gain-gain0| over ltp-on cycles.  j2 in set iff lag mask top-2 AND gain top-2.
                        (ctx-HM b7 is enumerated x2 in the box, so it never excludes the truth.)
  j3 IGF (q3)         : enumerate 256 j3, oracle j0/j1/j2 = truth, j4 masked; rank by det-level-3
                        continuity vs role 0 (the lines j3 newly determines are the IGF lines).
  j4 spectrum         : enumerate 256 j4, oracle j0..j3 = truth; rank by det-level-4 continuity.

Controls: shuffled reference (role 0 of a group >=50 away) -> continuity must fall to prior level;
the 11 wrong-key groups are excluded.  Data: work/devsets/{dev0448,dev1246}.npz only.

    PYTHONDONTWRITEBYTECODE=1 python3 examples/dec05/music/roles23_frontend.py OUT.json [--min-cycles 5]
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
from evs_candidates import group_frames_from_du                        # noqa: E402
from tcxprobe import TcxPool, is_tcx20, determined, smooth3, cosine    # noqa: E402

KEYED = np.arange(0, 32, 3)
NC = 320
VI = dict(last_core_bs=1, ltp_on=5, ltp_lag_idx=6, ltp_gain_idx=7, ctx_hm_flag=9)
DEV = {'dev0448': ('work/devsets/dev0448.npz', '3205'),
       'dev1246': ('work/devsets/dev1246.npz', '6140')}


def det_score(rc, ref, j, role3=False):
    """Mean over cycles of cos(smooth3(|x|*D), smooth3(|ref|*D)), D = lines determined by bytes <= j.
    A decode forced onto the BER path by bytes <= j scores -2.  rc:(n,S) compact; ref:(S,NC)."""
    lvl = j + 1
    x = np.abs(rc['x'].astype(np.float64))
    D = determined(rc, lvl, role3=role3)
    known = (1 << lvl) - 1
    forced = (rc['kind'] != 1) & (((rc['ber_prm'] != 0) & (rc['ac_ber_code'] == 0)) |
                                  ((rc['ac_ber_code'] > 0) &
                                   ((rc['ac_ber_dep'].astype(int) & ~known & 0x7FF) == 0)))
    valid = ~forced.any(1)
    s = cosine(smooth3(x * D), smooth3(ref[None] * D)).mean(1)
    return np.where(valid, s, -2.0)


def enum_byte(tp, F, j, ref, level, role3=False):
    """Enumerate the 256 values of masked byte j on the role's frames F (n,33) with the rest held;
    return per-candidate det score (truth = index 0 after the identity map)."""
    S = len(F)
    X = np.repeat(F[None], 256, 0).copy()
    X[:, :, 1 + 3 * j] ^= np.arange(256, dtype=np.uint8)[:, None]
    rc = tp.light(X.reshape(-1, 33), compact=NC).reshape(256, S)
    return det_score(rc, ref, level, role3)


def rank_of_truth(score, truth_idx=0):
    """1-based rank of the truth (ties count against it)."""
    s = score
    return int((s > s[truth_idx]).sum() + (s == s[truth_idx]).sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--min-cycles', type=int, default=5)
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(23)
    # wrong-key groups to exclude (keys are capture COUNTERS, not array indices)
    import hashlib
    bad = set()
    prov = {}
    for p in ['work/a3h/tcx20/results/wrong_key_check.json']:
        q = ROOT / p
        if q.exists():
            bad |= set(int(g) for g in json.loads(q.read_text()).get('groups', []))
            prov[p] = hashlib.sha256(q.read_bytes()).hexdigest()
    probe = ROOT / 'work/a3h/tcx20/probe/tcx_probe'
    if probe.exists():
        prov['tcx_probe'] = hashlib.sha256(probe.read_bytes()).hexdigest()
    out = dict(experiment='roles 2-3 front end on role-1 real geometry (PLAN.md Exp 2)',
               excluded_wrong_key_counters=sorted(bad), min_cycles=a.min_cycles,
               truth_gate='accepted (devset key-acceptance flag)', provenance=prov, captures={})
    allrows = []
    with TcxPool(2) as tp:
        for cap, (path, band) in DEV.items():
            z = np.load(ROOT / path, allow_pickle=True)
            du, ks, modes = z['du'], z['ks'], z['modes']
            counters, accepted = z['counters'].astype(np.int64), z['accepted'].astype(bool)
            prov[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
            # build cases: exclude wrong-key counters, require the group's key accepted (valid truth)
            cases = []
            for gi in range(len(du)):
                if int(counters[gi]) in bad or not accepted[gi]:
                    continue
                f = group_frames_from_du(du[gi]).copy()
                f[0::4, 1 + KEYED] ^= ks[gi][:11]
                f[1::4, 1 + KEYED[:5]] ^= ks[gi][11:16]
                r0, r1 = f[0::4], f[1::4]
                ok0 = is_tcx20(r0) & (r0[:, 1] >> 7 == 1)
                ok1 = is_tcx20(r1) & (r1[:, 1] >> 7 == 1)
                cyc = np.where(ok0 & ok1)[0]
                if len(cyc) >= a.min_cycles:
                    cases.append((gi, cyc, r1[cyc].copy(), r0[cyc].copy(), modes[gi]))
            print(cap, 'cases', len(cases), flush=True)
            # role-0 references (|x|), decoded once
            ref0 = [np.abs(tp.light(c[3], compact=NC)['x'].astype(np.float64)) for c in cases]
            gis = np.array([c[0] for c in cases])
            for ci, (gi, cyc, F, R0, md) in enumerate(cases):
                ref = ref0[ci]
                if ref.shape[0] != len(F):
                    continue
                S = len(F)
                # true role-1 vals (truth prefix already de-masked in F)
                vt = tp.light(F, compact=1)['vals']
                v0 = tp.light(R0, compact=1)['vals']
                ltp_on = vt[:, VI['ltp_on']] != 0
                lag1, gain1 = vt[:, VI['ltp_lag_idx']], vt[:, VI['ltp_gain_idx']]
                lag0, gain0 = v0[:, VI['ltp_lag_idx']], v0[:, VI['ltp_gain_idx']]

                # --- j0 header rule (bits 8,9): last_core_bs from the same-cycle role-0 core ---
                r0mode = md[cyc * 4]                       # same-cycle role-0 mode byte (clear)
                prev_mdct = (r0mode >= 0xF8)               # role 0 TCX20/HQ -> last_core_bs = 1
                b8_true = (F[:, 1] >> 7) & 1               # role-1 j0 b0 = last_core_bs
                b8_hit = bool(np.all(b8_true == prev_mdct.astype(np.uint8)))
                # b9 is shared across the role; predict by majority (ALDO vote stand-in) -> exact if constant
                b9_true = (F[:, 1] >> 6) & 1
                b9_hit = bool(len(np.unique(b9_true)) == 1)
                j0_hit = b8_hit and b9_hit

                # --- j2 LTP: enumerate 256, read decoded lag/gain, rank masks by continuity ---
                Xj2 = np.repeat(F[None], 256, 0).copy()
                Xj2[:, :, 1 + 3 * 2] ^= np.arange(256, dtype=np.uint8)[:, None]
                vj2 = tp.light(Xj2.reshape(-1, 33), compact=1)['vals'].reshape(256, S, -1)
                # lag/gain index per candidate per cycle; continuity over ltp-on cycles
                on = ltp_on
                lagc = vj2[:, :, VI['ltp_lag_idx']].astype(np.int64)      # (256,S)
                gainc = vj2[:, :, VI['ltp_gain_idx']].astype(np.int64)
                if on.sum() == 0:
                    j2_lag_rank = j2_gain_rank = 1          # LTP off: lag/gain invisible, truth trivially in
                else:
                    dlag = np.minimum(np.abs(lagc[:, on] - lag0[on][None]), 32).sum(1)   # (256,)
                    dgain = np.abs(gainc[:, on] - gain0[on][None]).sum(1)
                    # distinct lag/gain masks from the j2-byte XOR delta.  j2 is read MSB-first as
                    # lag-low-5 (byte bits b7..b3), gain (b2,b1), ctx-HM (b0): per the README layout,
                    # design.md and dec_prm.c.  So lag delta = (V>>3)&0x1F, gain = (V>>1)&3, ctxhm = V&1.
                    lagmask = (np.arange(256) >> 3) & 0x1F
                    gainmask = (np.arange(256) >> 1) & 0x3
                    # best (min) continuity per distinct mask value
                    lag_by = {m: dlag[lagmask == m].min() for m in range(32)}
                    gain_by = {m: dgain[gainmask == m].min() for m in range(4)}
                    lag_order = sorted(range(32), key=lambda m: lag_by[m])
                    gain_order = sorted(range(4), key=lambda m: gain_by[m])
                    j2_lag_rank = lag_order.index(0) + 1       # truth mask = 0 (delta 0)
                    j2_gain_rank = gain_order.index(0) + 1

                # --- j3 IGF: oracle j0/j1/j2 = truth, j4 masked; det level 3 ---
                s3 = enum_byte(tp, F, 3, ref, 3)
                r3 = rank_of_truth(s3)
                # --- j4 spectrum: oracle j0..j3 = truth; det level 4 ---
                s4 = enum_byte(tp, F, 4, ref, 4)
                r4 = rank_of_truth(s4)
                # shuffled-reference control for j4 (prior-only level)
                far = np.where(np.abs(gis - gi) >= 50)[0]
                oi = int(far[rng.integers(len(far))]) if len(far) else ci
                refo = ref0[oi]
                refs = refo[rng.integers(0, len(refo), S)]
                s4s = enum_byte(tp, F, 4, refs, 4)
                r4_shuf = rank_of_truth(s4s)

                allrows.append(dict(cap=cap, band=band, gi=int(gi), S=S, ltp_on=int(on.sum()),
                                    j0_hit=j0_hit, b8_hit=b8_hit, b9_hit=b9_hit,
                                    j2_lag_rank=int(j2_lag_rank), j2_gain_rank=int(j2_gain_rank),
                                    j3_rank=int(r3), j4_rank=int(r4), j4_rank_shuf=int(r4_shuf)))
            print(cap, 'rows', sum(r['cap'] == cap for r in allrows), round(time.time() - t0), flush=True)

    # ----- summarise -----
    def summarise(rows):
        n = len(rows)
        if not n:
            return None
        arr = lambda k: np.array([r[k] for r in rows])          # noqa: E731
        frac = lambda b: round(float(np.mean(b)), 3)            # noqa: E731
        j0 = arr('j0_hit'); lagr = arr('j2_lag_rank'); gainr = arr('j2_gain_rank')
        j3 = arr('j3_rank'); j4 = arr('j4_rank'); j4s = arr('j4_rank_shuf')
        j2_in = (lagr <= 2) & (gainr <= 2)      # lag top-2 AND gain top-2
        res = dict(roles=n,
                   j0_exact=frac(j0), b8_exact=frac(arr('b8_hit')), b9_const=frac(arr('b9_hit')),
                   j2_lag_top2=frac(lagr <= 2), j2_gain_top2=frac(gainr <= 2), j2_in_set=frac(j2_in),
                   j3_top1=frac(j3 <= 1), j3_top2=frac(j3 <= 2),
                   j4_top1=frac(j4 <= 1), j4_top2=frac(j4 <= 2), j4_top4=frac(j4 <= 4),
                   j4_top8=frac(j4 <= 8), j4_top16=frac(j4 <= 16), j4_top32=frac(j4 <= 32),
                   j4_top4_shuf=frac(j4s <= 4), j4_median_rank=float(np.median(j4)))
        # empirical JOINT truth-in-set at design box allocations
        # K = j0(1) x j2(4: lag2 x gain2) x ctxhm(2, free) x j3(2) x j4(k4)
        for K, k4 in [(32, 2), (64, 4), (128, 8), (256, 16)]:
            joint = j0 & j2_in & (j3 <= 2) & (j4 <= k4)
            res['joint_K%d' % K] = frac(joint)
        # oracle-j3 bound: a PERFECT j3 prior (j3 factor always right), its box slot given to j4
        for K, k4 in [(64, 8), (256, 32)]:
            res['joint_K%d_oracle_j3' % K] = frac(j0 & j2_in & (j4 <= k4))
        # product of marginals at K=64 for comparison
        res['product_marginals_K64'] = round(res['j0_exact'] * res['j2_in_set']
                                              * res['j3_top2'] * res['j4_top4'], 3)
        return res

    out['captures'] = {cap: summarise([r for r in allrows if r['cap'] == cap]) for cap in DEV}
    out['all'] = summarise(allrows)
    # kill rule
    k64 = {cap: out['captures'][cap]['joint_K64'] for cap in DEV if out['captures'][cap]}
    k64all = out['all']['joint_K64']
    k256all = out['all']['joint_K256']
    out['kill'] = dict(joint_K64_by_capture=k64, joint_K64_all=k64all, joint_K256_all=k256all,
                       joint_K64_oracle_j3_all=out['all']['joint_K64_oracle_j3'],
                       joint_K256_oracle_j3_all=out['all']['joint_K256_oracle_j3'],
                       verdict=('STOP roles 2-3 (K64 < 40%)' if k64all < 0.40 else
                                'BUILD checkpointed probe, run role 3 (K64 >= 70%)' if k64all >= 0.70 else
                                'BORDERLINE: one iteration at K=256 if cost < 30 CPU-min/role'))
    out['seconds'] = round(time.time() - t0, 1)
    out['rows'] = allrows
    Path(a.out).write_text(json.dumps(out, indent=2, default=lambda o: o.item() if hasattr(o, 'item') else str(o)))
    print(json.dumps({'kill': out['kill'], 'all': {k: out['all'][k] for k in
          ('roles', 'j0_exact', 'j2_in_set', 'j3_top2', 'j4_top4', 'j4_top16',
           'joint_K64', 'joint_K256', 'product_marginals_K64', 'j4_top4_shuf')}}, indent=2))
    print('wrote', a.out, out['seconds'], 's')


if __name__ == '__main__':
    main()
