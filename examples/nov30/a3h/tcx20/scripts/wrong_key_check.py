"""Receipt for the broadcast positive-control failures and the ctx-HM overflow exemption.

    python3 work/a3h/tcx20/scripts/wrong_key_check.py

For every DEV group with ks[0..10] CRC-supported: TCX20 role-0 frames through canonical()
(strict and near-exact), and HQ (LR-MDCT) role-0 frames through the INDEPENDENT HQ
canonical-termination gate of work/handoff-check/synthetic/common.py (imported read-only).
Also counts genuine ctx-HM + overflow frames (syn-dev and broadcast frames that pass strict).
Writes results/wrong_key_check.json.
"""
import importlib.util
import numpy as np
from common import *  # noqa

spec = importlib.util.spec_from_file_location('hqcommon', str(ROOT/'work/handoff-check/synthetic/common.py'))
hq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hq)


def main():
    G, inputs = dev_groups()
    out = dict(inputs_sha256=inputs, hq_term_binary_sha256=sha256(hq.TERM_BINARY), groups={}, captures={})
    hmovf = dict(broadcast_kept=0, broadcast_kept_near_exact_fail=0)
    with TcxProbe() as tp, hq.term_probe() as hp:
        for cap, rows in G.items():
            n_groups = n_tcx_fail_groups = n_hq_fail_groups = 0
            for c, g, ks, crc in rows:
                if not np.all(crc[:11]):
                    continue
                n_groups += 1
                f = g[0::4].copy()
                f[:, 1 + KEYED] ^= np.asarray(ks[:11], np.uint8)
                m = is_tcx20(f)
                tf = 0
                if m.any():
                    r = tp.light(f[m], compact=1)
                    cs, cn = canonical(r, f[m]), canonical(r, f[m], strict=False)
                    tf = int((~cs['ok']).sum())
                    k = cs['ok'] & cs['hm'] & cs['ovf']
                    hmovf['broadcast_kept'] += int(k.sum())
                    hmovf['broadcast_kept_near_exact_fail'] += int((k & ~cn['ok']).sum())
                hrec = hp.light(f)
                lr = hrec['kind'] == 1
                hf = int((~hq.canonical_termination(hrec[lr], f[lr])['ok']).sum()) if lr.any() else 0
                n_tcx_fail_groups += tf > 0
                n_hq_fail_groups += hf > 0
                if tf or hf:
                    out['groups'][str(c)] = dict(capture=cap, tcx20_frames=int(m.sum()), tcx20_failing=tf,
                                                 hq_lr_frames=int(lr.sum()), hq_failing=hf)
            out['captures'][cap] = dict(groups=n_groups, groups_failing_tcx20_gate=int(n_tcx_fail_groups),
                                        groups_failing_hq_gate=int(n_hq_fail_groups))
    # genuine syn-dev ctx-HM overflow frames
    syn = dict(frames=0, hm_overflow=0, hm_overflow_near_exact_fail=0)
    with TcxPool(2) as tp:
        for pool, name in sources('all'):
            fr, _ = load_source(pool, name)
            fr = fr[is_tcx20(fr)]
            if not len(fr):
                continue
            r = tp.light(fr, compact=1)
            cs, cn = canonical(r, fr), canonical(r, fr, strict=False)
            k = cs['hm'] & cs['ovf']
            syn['frames'] += len(fr)
            syn['hm_overflow'] += int(k.sum())
            syn['hm_overflow_near_exact_fail'] += int((k & ~cn['ok']).sum())
    tg = [g for g, v in out['groups'].items() if v['tcx20_failing']]
    out['summary'] = dict(groups_failing_tcx20=len(tg),
                          of_which_with_hq_frames=sum(out['groups'][g]['hq_lr_frames'] > 0 for g in tg),
                          of_which_also_failing_hq_gate=sum(out['groups'][g]['hq_failing'] > 0 for g in tg),
                          groups_failing_hq_gate_only=sum(1 for v in out['groups'].values()
                                                          if v['hq_failing'] and not v['tcx20_failing']),
                          ctx_hm_overflow_genuine=dict(syn_dev=syn, broadcast=hmovf))
    jdump(out, RESULTS/'wrong_key_check.json')
    print(out['captures'], out['summary'])


if __name__ == '__main__':
    main()
