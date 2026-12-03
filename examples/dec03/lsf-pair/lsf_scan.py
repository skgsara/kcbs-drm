#!/usr/bin/env python3
"""Development scan: decoded end-frame LSF vectors for all 256 values of one masked byte, DEV groups.

    python examples/dec03/lsf-pair/lsf_scan.py --role 1 --j 0 --groups 200 OUT.npz work/devsets/dev1246.npz work/devsets/dev0448.npz

Stream per group, as in a real receiver after the text keys: role 0 exact; role 1 j0-j4 exact with
j5-j10 copied from the preceding role-0 word; roles 2-3 erased. The target (role, j) is pseudo-hidden:
at each target frame the params decoder evaluates the 256 plaintext values of that byte from the
current state (the true stream fed so far), and the end-frame LSF (vals[0:16]) and the pitch lags
(vals[20:24]) of each candidate are kept. The other masked bytes of the target frame stay at their
true values (optimistic for a joint (j0, j1) search). Groups are taken in order, the first N accepted
of each capture (--min-acelp selects speech groups from the clear mode bytes).
"""
import argparse
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
import mask_method_params as P  # noqa: E402
from group_key_audit import KEYED, group_words  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--role', type=int, required=True)
    ap.add_argument('--j', type=int, required=True)
    ap.add_argument('--groups', type=int, default=200)
    ap.add_argument('--others', choices=('truth', 'neighbour'), default='truth',
                    help="target role's other masked bytes: true values, or copied from neighbours (realistic)")
    ap.add_argument('--skip', type=int, default=0, help='skip the first N selected groups of each capture')
    ap.add_argument('--min-acelp', type=float, default=0.0,
                    help='select accepted groups whose clear mode bytes are at least this fraction ACELP')
    ap.add_argument('--truth-bytes', default='', help="with --others neighbour: bytes kept at true values, e.g. '0'")
    ap.add_argument('out')
    ap.add_argument('devsets', nargs='+')
    a = ap.parse_args()
    dec = P.open_decoder(jobs=1)
    col = 1 + KEYED[a.j]
    rec = dict(cap=[], gidx=[], lsf=[], lags=[], cand_lsf=[], cand_lags=[], truth=[], cipher=[], modes=[], diag_bad=[])
    t0 = time.time()
    for c, path in enumerate(a.devsets):
        z = np.load(path)
        sel = np.flatnonzero(z['accepted'] & (z['acelp'].mean(1) >= a.min_acelp))
        for g in sel[a.skip:a.skip+a.groups]:
            modes, payload = group_words(z['du'][g])
            ks = z['ks'][g]
            plain = payload.copy()
            plain[0::4][:, KEYED] ^= ks[:11]
            plain[1::4][:, KEYED[:5]] ^= ks[11:16]
            fr = np.concatenate([modes[:, None], plain], 1)
            good = np.zeros(60, bool)
            good[0::4] = True
            good[1::4] = True
            for s in range(1, 60, 4):
                fr[s, 1:][KEYED[5:]] = plain[s-1][KEYED[5:]]
            truth_fr = fr.copy()
            if a.others == 'neighbour':
                keep_true = [int(x) for x in a.truth_bytes.split(',') if x]
                other = np.array([k for k in range(11) if k != a.j and k not in keep_true])
                for s in range(a.role, 60, 4):
                    if a.role == 1:
                        fr[s, 1 + KEYED[other]] = plain[s-1][KEYED[other]]
                    else:
                        early, late = other[other < 5], other[other >= 5]
                        nb = s + 1
                        fr[s, 1 + KEYED[early]] = plain[nb][KEYED[early]]
                        src = s - 4 if s >= 4 else s + 4
                        fr[s, 1 + KEYED[late]] = plain[src][KEYED[late]]
            dec.reset(P.RATE)
            cl = np.zeros((15, 256, 16), np.float32)
            cg = np.zeros((15, 256, 4), np.float32)
            bad = np.zeros((15, 256), bool)
            vals = np.zeros((60, 64), np.float32)
            for s in range(60):
                if s % 4 == a.role:
                    cand = np.repeat(fr[s][None, None], 256, 0)
                    cand[:, 0, col] = np.arange(256, dtype=np.uint8)
                    res = dec.eval(cand, np.ones((256, 1), bool))
                    L = P.parse_logs(res.pcm.reshape(256, -1))
                    cl[s//4] = L['vals'][:, 0:16]
                    cg[s//4] = L['vals'][:, 20:24]
                    bad[s//4] = (res.diag['bfi_out'][:, 0] != 0) | (res.diag['ber_detect'][:, 0] != 0)
                pcm, diag = dec.feed(truth_fr[s:s+1] if a.others == 'truth' else fr[s:s+1], good[s:s+1])
                vals[s] = P.parse_logs(pcm)['vals'][0]
            rec['cap'].append(c); rec['gidx'].append(g)
            rec['lsf'].append(vals[:, 0:16]); rec['lags'].append(vals[:, 20:24])
            rec['cand_lsf'].append(cl); rec['cand_lags'].append(cg)
            rec['truth'].append(truth_fr[a.role::4, col]); rec['cipher'].append(payload[a.role::4, KEYED[a.j]])
            rec['modes'].append(modes); rec['diag_bad'].append(bad)
            if len(rec['cap']) % 20 == 0:
                print(len(rec['cap']), f'{time.time()-t0:.0f}s', flush=True)
    np.savez_compressed(a.out, **{k: np.array(v) for k, v in rec.items()}, role=a.role, j=a.j)


if __name__ == '__main__':
    main()
