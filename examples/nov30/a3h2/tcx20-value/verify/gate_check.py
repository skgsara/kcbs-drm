"""Verifier: independently re-enumerate the exact-gate classes of j9 and j10 with the TCX20 probe and compare
with the study's plan (cls_j9 / cls_j10 bits, pinned counts, random-pass rate), and check that the clear mode
byte (blind) selects exactly the probe's TCX20 spectrum frames.

    PYTHONDONTWRITEBYTECODE=1 python3 work/a3h2/tcx20-value/verify/gate_check.py

Sources: librosa-vibeace, nov27-programme, librosa-brahms (all hidden role-groups with TCX20 frames).
Reads syn-dev streams (work/phase1/streams) and the study's cache/plan_*.npz. Writes verify/results/gate_check.json.
"""
import json
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
import numpy as np

V = Path(__file__).resolve().parent
S = V.parent
ROOT = S.parents[2]
sys.path.insert(0, str(ROOT / 'work/a3h/tcx20/probe'))
from tcxprobe import TcxPool, canonical  # noqa: E402

SRC = {'librosa-vibeace': 'eval', 'nov27-programme': 'eval', 'librosa-brahms': 'eval'}
B = {'j9': 1 + 27, 'j10': 1 + 30}


def main():
    t0 = time.time()
    out = {}
    with TcxPool(2) as pool:
        for name, sub in SRC.items():
            z = np.load(ROOT / 'work/phase1/streams' / sub / f'{name}.npz')
            frames = z['frames'].astype(np.uint8)
            n = len(frames) // 60 * 60
            frames = frames[:n]
            G = n // 60
            idx = np.arange(n)
            role, grp = idx % 4, idx // 60
            P = np.load(S / 'cache' / f'plan_{name}.npz')
            tcx = (frames[:, 0] & 0xFC) == 0xFC
            rec = pool.light(frames, compact=1)
            ok0 = canonical(rec, frames)['ok']
            res = dict(tcx_equals_plan=bool(np.array_equal(tcx, P['tcx'])),
                       tcx_equals_probe_kind1=bool(np.array_equal(tcx, rec['kind'] == 1)),
                       truth_gate_fail=int((tcx & ~ok0).sum()), tcx_frames=int(tcx.sum()))
            for b, roles in (('j9', (1, 2, 3)), ('j10', (1, 2))):
                sel = idx[tcx & np.isin(role, roles)]
                X = np.repeat(frames[sel][None], 255, 0)
                X[:, :, B[b]] ^= np.arange(1, 256, dtype=np.uint8)[:, None]
                r = pool.light(X.reshape(-1, 33), compact=1)
                ok = canonical(r, X.reshape(-1, 33))['ok'].reshape(255, len(sel))
                cls = np.zeros((G, 4, 255), bool)
                has = np.zeros((G, 4), bool)
                for g, rr in sorted(set(zip(grp[sel], role[sel]))):
                    m = (grp[sel] == g) & (role[sel] == rr)
                    cls[g, rr] = ok[:, m].all(1)
                    has[g, rr] = True
                pc = np.unpackbits(P[f'cls_{b}'], axis=-1)[:, :, 1:].astype(bool)
                mism = int((cls[has] != pc[has]).any(-1).sum())
                pinned = int((~cls[has].any(-1)).sum())
                rng = np.random.default_rng(31337)
                rv = rng.integers(1, 256, int(has.sum()))
                rpass = float(cls[has][np.arange(int(has.sum())), rv - 1].mean())
                res[b] = dict(role_groups=int(has.sum()), role_groups_class_mismatch_vs_plan=mism, pinned=pinned,
                              random_value_passes_all_frames_newseed=rpass,
                              median_class_size=float(np.median(cls[has].sum(-1))),
                              perframe_wrong_pass=float(ok.mean()))
                # pinned role-groups by number of TCX20 frames (can-fail check)
                nt = np.array([((grp[sel] == g) & (role[sel] == rr)).sum() for g, rr in zip(*np.nonzero(has))])
                pin = ~cls[has].any(-1)
                res[b]['pinned_by_ntcx'] = {f'{lo}-{hi}': [int(pin[(nt >= lo) & (nt <= hi)].sum()), int(((nt >= lo) & (nt <= hi)).sum())]
                                            for lo, hi in ((1, 2), (3, 5), (6, 10), (11, 15))}
            # gate-draws drawn by the study lie inside the class and are nonzero
            for key, b in (('j10gate', 'j10'), ('j9gate', 'j9')):
                v = P[key]
                pc = np.unpackbits(P[f'cls_{b}'], axis=-1).astype(bool)
                gg, rr = np.nonzero(P[f'has_{b}'])
                inside = [bool(pc[g, r, v[d, g, r]]) for d in range(v.shape[0]) for g, r in zip(gg, rr) if v[d, g, r] != 0]
                res[f'{key}_draws_inside_class'] = [int(sum(inside)), len(inside)]
            out[name] = res
            print(name, json.dumps(res), round(time.time() - t0, 1), flush=True)
    out['seconds'] = round(time.time() - t0, 1)
    (V / 'results' / 'gate_check.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
