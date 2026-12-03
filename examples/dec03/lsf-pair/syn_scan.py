#!/usr/bin/env python3
"""LSF candidate scan on synthetic speech with true hidden roles (development; same output as lsf_scan.py).

    python examples/dec03/lsf-pair/syn_scan.py --role 2 --j 0 [--truth-bytes 0] SYN.npz OUT.npz [--groups N]

Receiver condition as on air after the text keys: role 0 exact; role 1 j0-j4 exact with j5-j10 copied
from the preceding role-0 word; roles 2 and 3 hidden. The target role's frames are decoded with the
candidate byte; its other masked bytes are copied from the nearest exact neighbour (role 2: the role-1
word before it; role 3: the role-0 word after it), except --truth-bytes. The other hidden role is
erased. At each target frame the params decoder evaluates the 256 plaintext values from the current
state; the stream fed forward carries the true target byte (per-frame table approximation).
"""
import argparse
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
import mask_method_params as P  # noqa: E402

KEYED = np.arange(0, 32, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--role', type=int, required=True, choices=(0, 1, 2, 3))
    ap.add_argument('--j', type=int, required=True)
    ap.add_argument('--truth-bytes', default='')
    ap.add_argument('--groups', type=int, default=10**9)
    ap.add_argument('--skip', type=int, default=0)
    ap.add_argument('syn')
    ap.add_argument('out')
    a = ap.parse_args()
    z = np.load(a.syn)
    plain_all, cipher_all = z['plain'], z['cipher']
    keep_true = [int(x) for x in a.truth_bytes.split(',') if x]
    other = np.array([k for k in range(11) if k != a.j and k not in keep_true])
    col = 1 + KEYED[a.j]
    dec = P.open_decoder(jobs=1)
    rec = dict(cap=[], gidx=[], lsf=[], lags=[], cand_lsf=[], cand_lags=[], truth=[], cipher=[], modes=[], diag_bad=[])
    t0 = time.time()
    for g in range(a.skip, min(len(plain_all), a.skip + a.groups)):
        plain = plain_all[g]
        fr = plain.copy()
        good = np.zeros(60, bool)
        good[0::4] = True
        good[1::4] = True
        for s in range(1, 60, 4):
            fr[s, 1 + KEYED[5:]] = plain[s-1, 1 + KEYED[5:]]
        for s in range(a.role, 60, 4):
            if a.role in (2, 3):
                nb = s - 1 if a.role == 2 else min(s + 1, 59)
                fr[s, 1 + KEYED[other]] = fr[nb, 1 + KEYED[other]]
                good[s] = True
            elif a.role == 1:
                fr[s, 1 + KEYED[other]] = plain[s-1, 1 + KEYED[other]]
        cl = np.zeros((15, 256, 16), np.float32)
        cg = np.zeros((15, 256, 4), np.float32)
        bad = np.zeros((15, 256), bool)
        vals = np.zeros((60, 64), np.float32)
        dec.reset(P.RATE)
        for s in range(60):
            if s % 4 == a.role:
                cand = np.repeat(fr[s][None, None], 256, 0)
                cand[:, 0, col] = np.arange(256, dtype=np.uint8)
                res = dec.eval(cand, np.ones((256, 1), bool))
                L = P.parse_logs(res.pcm.reshape(256, -1))
                cl[s//4] = L['vals'][:, 0:16]
                cg[s//4] = L['vals'][:, 20:24]
                bad[s//4] = (res.diag['bfi_out'][:, 0] != 0) | (res.diag['ber_detect'][:, 0] != 0)
            pcm, diag = dec.feed(fr[s:s+1], good[s:s+1])
            vals[s] = P.parse_logs(pcm)['vals'][0]
        rec['cap'].append(0); rec['gidx'].append(g)
        rec['lsf'].append(vals[:, 0:16]); rec['lags'].append(vals[:, 20:24])
        rec['cand_lsf'].append(cl); rec['cand_lags'].append(cg)
        rec['truth'].append(plain[a.role::4, col]); rec['cipher'].append(cipher_all[g, a.role::4, col])
        rec['modes'].append(plain[:, 0]); rec['diag_bad'].append(bad)
        if len(rec['cap']) % 20 == 0:
            print(len(rec['cap']), f'{time.time()-t0:.0f}s', flush=True)
    np.savez_compressed(a.out, **{k: np.array(v) for k, v in rec.items()}, role=a.role, j=a.j)


if __name__ == '__main__':
    main()
