"""Step 1: frame classes, eligibility, exact-gate classes of j9/j10 and every per-draw wrong value.

    python3 work/a3h2/tcx20-value/scripts/plan.py --split tuning|eval

Per source (clean syn-dev stream, every other byte TRUE = oracle base):
  * TCX20 = mode FC-FF, HQ = F8-FB, F8 count (all blind); probe kind and strict exact gate on the clean TCX20 frames
    (controls); escape-LSB region reaching j10 (lsb_next + 1 <= 255);
  * TCX eligibility (>= 5 cycles with role r and r-1 both TCX20) and HQ eligibility (>= 5 F8 frames);
  * gate classes: for every (group, role) with TCX20 frames and for j9 (roles 0-3) and j10 (roles 0-2), the set of
    the 255 nonzero XORs under which every TCX20 frame of (group, role) passes the strict gate (frames whose truth
    fails are skipped);
  * per draw d < D and (group, role): j10 random, j10 gate, j9 random, j9 gate, and a joint (j9, j10) gate pair;
  * whether each drawn j10 gate value changes the decoded |x| of each TCX20 frame (roles 0-2).
Writes cache/plan_<source>.npz and results/plan_<split>.json.
"""
import argparse
import time

from common import *  # noqa: F401,F403
from common import CACHE, RESULTS, D, TUNING, EVAL, B27, B30, TcxPool, canonical, load_stream, mode_classes, \
    eligibility, rng_for, jdump, sha256, STREAMS, POOL, ROOT
import numpy as np

CHUNK = 192


def light_ok(pool, F):
    rec = pool.light(F, compact=1)
    return canonical(rec, F)['ok'], rec


def gate_pass(pool, F, byte):
    """(255, m) bool: frame passes the strict gate with byte XOR v (v = 1..255), all else true."""
    m = len(F)
    out = np.zeros((255, m), bool)
    vals = np.arange(1, 256, dtype=np.uint8)
    for a in range(0, m, CHUNK):
        T = F[a:a + CHUNK]
        X = np.repeat(T[None], 255, 0)
        X[:, :, byte] ^= vals[:, None]
        X = X.reshape(-1, 33)
        ok, _ = light_ok(pool, X)
        out[:, a:a + len(T)] = ok.reshape(255, len(T))
    return out


def plan_stream(pool, frames, name, roles9, roles10, draws=D, xroles=(0, 1, 2)):
    n = len(frames) // 60 * 60
    frames = frames[:n]
    G = n // 60
    idx = np.arange(n)
    role, grp = idx % 4, idx // 60
    mc = mode_classes(frames)
    tcx, hq, f8 = mc['tcx'], mc['hq'], mc['f8']
    te, he = eligibility(tcx, f8, G)
    ok_clean, rec = light_ok(pool, frames)
    kind_spec = rec['kind'] == 1
    lsb_reach = (rec['lsb_next'].astype(int) + 1 <= 255) & tcx
    out = dict(n=n, G=G, tcx=tcx, hq=hq, f8=f8, tcx_elig=te, hq_elig=he, lsb_reach=lsb_reach,
               truth_gate_ok=ok_clean & tcx, kind_spec=kind_spec)
    info = dict(frames=n, groups=G,
                control_tcx_mode_equals_probe_kind_spec=bool(np.array_equal(tcx, kind_spec)),
                tcx_frames=int(tcx.sum()), tcx_frames_failing_truth_gate=int((tcx & ~ok_clean).sum()))
    classes, perframe_pass = {}, {}
    for bname, byte, roles in (('j9', B27, roles9), ('j10', B30, roles10)):
        sel = idx[tcx & np.isin(role, roles)]
        cls = np.zeros((G, 4, 256), bool)
        cls[:, :, 0] = True
        has = np.zeros((G, 4), bool)
        if len(sel):
            P = gate_pass(pool, frames[sel], byte)
            perframe_pass[bname] = float(P[:, ok_clean[sel]].mean())
            P[:, ~ok_clean[sel]] = True
            gr = grp[sel] * 4 + role[sel]
            order = np.argsort(gr, kind='stable')
            gs = gr[order]
            starts = np.r_[0, np.flatnonzero(np.diff(gs)) + 1]
            allok = np.logical_and.reduceat(P[:, order], starts, axis=1)   # (255, n_gr)
            ug = gs[starts]
            cls[ug // 4, ug % 4, 1:] = allok.T
            has[ug // 4, ug % 4] = True
        classes[bname] = cls
        out[f'cls_{bname}'] = np.packbits(cls, axis=-1)
        out[f'has_{bname}'] = has
    # draws
    shp = (draws, G, 4)
    arr = {k: np.zeros(shp, np.uint8) for k in ('j10rand', 'j10gate', 'j9rand', 'j9gate', 'jj9', 'jj10')}
    pinned = {k: 0 for k in ('j10gate', 'j9gate', 'jj9')}
    joint_redraws = []
    for d in range(draws):
        rng = rng_for(name, d)
        r10 = rng.integers(1, 256, (G, 4)).astype(np.uint8)
        r9 = rng.integers(1, 256, (G, 4)).astype(np.uint8)
        m10 = np.zeros((G, 4), bool); m10[:, roles10] = True
        m9 = np.zeros((G, 4), bool); m9[:, roles9] = True
        arr['j10rand'][d] = np.where(m10, r10, 0)
        arr['j9rand'][d] = np.where(m9, r9, 0)

        def pick(cls, has):
            v = np.zeros((G, 4), np.uint8)
            pin = 0
            for g, r in zip(*np.nonzero(has)):
                c = np.flatnonzero(cls[g, r, 1:]) + 1
                if len(c):
                    v[g, r] = c[rng.integers(len(c))]
                else:
                    pin += 1
            return v, pin
        v10, p10 = pick(classes['j10'], out['has_j10'] & m10)
        v9, p9 = pick(classes['j9'], out['has_j9'] & m9)
        arr['j10gate'][d], arr['j9gate'][d] = v10, v9
        if d == 0:
            pinned['j10gate'], pinned['j9gate'] = p10, p9
        # joint (j9, j10) gate pair on roles 1-3 (role 0 too, for completeness)
        jj9, jj10 = v9.copy(), v10.copy()
        todo = out['has_j9'] & m9 & (jj9 > 0)
        tries = 0
        sel = idx[tcx & np.isin(role, roles9)]
        while todo.any() and tries < 64:
            # check current pairs on all TCX20 frames of the todo (g, r)
            s = sel[todo[grp[sel], role[sel]]]
            F = frames[s].copy()
            F[:, B27] ^= jj9[grp[s], role[s]]
            F[:, B30] ^= jj10[grp[s], role[s]]
            okp, _ = light_ok(pool, F)
            okp |= ~ok_clean[s]
            bad = np.zeros((G, 4), bool)
            bad[grp[s][~okp], role[s][~okp]] = True
            todo &= bad
            tries += 1
            if not todo.any():
                break
            for g, r in zip(*np.nonzero(todo)):
                c9 = np.flatnonzero(classes['j9'][g, r, 1:]) + 1
                c10 = np.flatnonzero(classes['j10'][g, r, 1:]) + 1
                jj9[g, r] = c9[rng.integers(len(c9))]
                if r in roles10 and len(c10):
                    jj10[g, r] = c10[rng.integers(len(c10))]
        jp = int(todo.sum())
        jj9[todo] = 0                     # no passing wrong pair found: j9 pinned to the truth
        arr['jj9'][d], arr['jj10'][d] = jj9, jj10
        joint_redraws.append(dict(rounds=tries, fell_back_to_true_j9=jp))
        if d == 0:
            pinned['jj9'] = int((out['has_j9'] & m9 & (jj9 == 0)).sum())
    out.update(arr)
    # |x| change of the drawn j10 gate values on TCX20 frames of roles 0-2
    sel = idx[tcx & np.isin(role, xroles)]
    xchg = np.zeros((draws, n), bool)
    for a in range(0, len(sel), 2048):
        s = sel[a:a + 2048]
        rt = pool.light(frames[s], compact=640)
        ax0 = np.abs(rt['x'].astype(np.int32))
        for d in range(draws):
            F = frames[s].copy()
            F[:, B30] ^= arr['j10gate'][d][grp[s], role[s]]
            rd = pool.light(F, compact=640)
            xchg[d, s] = (np.abs(rd['x'].astype(np.int32)) != ax0).any(-1)
    out['xchg_j10gate'] = xchg
    # receipt summary
    hid = role > 0
    cls_sizes = {}
    for bname, roles in (('j9', roles9), ('j10', roles10)):
        has = out[f'has_{bname}']
        sizes = classes[bname][:, :, 1:].sum(-1)
        for r in roles:
            h = has[:, r]
            if h.any():
                cls_sizes[f'{bname}_role{r}'] = dict(role_groups=int(h.sum()), median_wrong_passing=float(np.median(sizes[h, r])),
                                                    min=int(sizes[h, r].min()), pinned=int((sizes[h, r] == 0).sum()),
                                                    random_value_passes_all_frames=float(
                                                        classes[bname][h, r][np.arange(h.sum()),
                                                                             arr[f'{bname}rand'][0][h, r]].mean()))
    tcx_by_role = [int((tcx & (role == r)).sum()) for r in range(4)]
    info.update(
        hidden_frames=int(hid.sum()), hidden_tcx=int((tcx & hid).sum()),
        hidden_tcx_share=float((tcx & hid).sum() / hid.sum()), hidden_hq=int((hq & hid).sum()),
        hidden_hq_share=float((hq & hid).sum() / hid.sum()), tcx_frames_by_role=tcx_by_role,
        tcx_eligible_role_groups={r: int(te[:, r].sum()) for r in (1, 2, 3)},
        hq_eligible_role_groups={r: int(he[:, r].sum()) for r in (1, 2, 3)},
        tcx_or_hq_eligible_role_groups=int((te | he)[:, 1:].sum()), hidden_role_groups=3 * G,
        tcx_frames_in_tcx_eligible_roles=int((tcx & hid & te[grp, role]).sum()),
        hidden_frames_in_tcx_eligible_roles=int((hid & te[grp, role]).sum()),
        lsb_reaches_j10_share_all_roles=float(lsb_reach.sum() / max(1, tcx.sum())),
        lsb_reaches_j10_share_role0=float((lsb_reach & (role == 0)).sum() / max(1, (tcx & (role == 0)).sum())),
        j10gate_changes_absx_share_roles012=[float(xchg[d][tcx & (role <= 2)].mean()) for d in range(draws)],
        j10gate_changes_absx_share_role0=[float(xchg[d][tcx & (role == 0)].mean()) for d in range(draws)],
        gate_class=cls_sizes, gate_pinned_d0=pinned, perframe_pass_wrong_value=perframe_pass,
        joint_pair_search=joint_redraws)
    return out, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', choices=['tuning', 'eval'], required=True)
    a = ap.parse_args()
    t0 = time.time()
    CACHE.mkdir(exist_ok=True)
    srcs = TUNING if a.split == 'tuning' else EVAL
    receipt = dict(study='a3h2-tcx20-value plan', split=a.split, draws=D, oracle='every other byte TRUE (oracle base)',
                   probe_sha256=sha256(ROOT / 'work/a3h/tcx20/probe/tcx_probe'), sources={})
    with TcxPool(2) as pool:
        for pool_name, name in srcs:
            frames, _ = load_stream(name)
            out, info = plan_stream(pool, frames, name, roles9=[0, 1, 2, 3], roles10=[0, 1, 2])
            info['npz_sha256'] = sha256(STREAMS / pool_name / f'{name}.npz')
            np.savez_compressed(CACHE / f'plan_{name}.npz', **out)
            receipt['sources'][name] = info
            print(name, round(time.time() - t0, 1), 's', {k: info[k] for k in ('hidden_tcx_share', 'hidden_hq_share',
                  'lsb_reaches_j10_share_all_roles', 'tcx_frames_failing_truth_gate', 'gate_pinned_d0')}, flush=True)
    receipt['seconds'] = round(time.time() - t0, 1)
    jdump(receipt, RESULTS / f'plan_{a.split}.json')


if __name__ == '__main__':
    main()
