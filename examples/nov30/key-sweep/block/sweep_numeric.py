"""Exhaustive numeric ASCII keys (1..MAXLEN digits, zero-padded to 16 bytes) for AES-128 and SM4.

    python sweep_numeric.py aes|sm4 MINLEN MAXLEN THREADS [OUT.json]

One numsweep run per cipher carries three kinds of targets, all for the first March counter c0:
  real       E_K(P) = ks(c0) and D_K(P) = ks(c0) for P in {u32be(c0)@12, u32be(c0)@0} of a zero block
             (AES also u32le@0 and u32le@12)
  deranged   the same with ks of another March row (counter-derangement negative control; must not match)
  planted    the same plaintext forms with the output of a planted numeric key (positive control; must match)
Every MATCH is re-checked on all March rows with the KAT-verified library cipher.
"""
import json
import subprocess
import sys
import time

import numpy as np

import common as C
import prims

NUMSWEEP = C.OUT / 'numsweep'
PLANTED = {'aes': ('73019284', 'u32be@0', 'e'), 'sm4': ('4417', 'u32be@12', 'd')}


def pt_forms(c, algo):
    f = {'u32be@12': bytes(12) + int(c).to_bytes(4, 'big'), 'u32be@0': int(c).to_bytes(4, 'big') + bytes(12)}
    if algo == 'aes':
        f['u32le@0'] = int(c).to_bytes(4, 'little') + bytes(12)
        f['u32le@12'] = bytes(12) + int(c).to_bytes(4, 'little')
    return f


def main(algo, minlen, maxlen, threads, out=None, planted_key=None):
    """planted_key overrides the planted numeric key (use one inside MINLEN..MAXLEN for a control run)."""
    minlen, maxlen, threads = int(minlen), int(maxlen), int(threads)
    d = C.load()
    counters, ks = d['counter'], d['ks']
    lib = prims.ciphers()['AES-128' if algo == 'aes' else 'SM4']
    c0 = int(counters[0])
    der = C.derangement(len(counters))
    targets, meta = [], []
    for name, pt in pt_forms(c0, algo).items():
        for mode in ('e', 'd'):
            targets.append(f'{mode}:{pt.hex()}:{ks[0].tobytes().hex()}')
            meta.append(dict(kind='real', pt=name, mode=mode))
            targets.append(f'{mode}:{pt.hex()}:{ks[der[0]].tobytes().hex()}')
            meta.append(dict(kind='deranged', pt=name, mode=mode))
    pk, pform, pmode = PLANTED[algo]
    pk = planted_key or pk
    pkey = pk.encode() + bytes(16 - len(pk))
    ppt = pt_forms(c0, algo)[pform]
    pout = lib.ecb(pkey, ppt, dec=pmode == 'd')
    targets.append(f'{pmode}:{ppt.hex()}:{pout.hex()}')
    meta.append(dict(kind='planted', pt=pform, mode=pmode, key=pk))
    t0 = time.time()
    cmd = [str(NUMSWEEP), 'run', algo, str(minlen), str(maxlen), str(threads)] + targets
    r = subprocess.run(['nice', '-n', '5'] + cmd, capture_output=True, text=True)
    lines = r.stdout.splitlines()
    matches = []
    for ln in lines:
        if ln.startswith('MATCH'):
            key = ln.split('key=')[1].split()[0]
            t = int(ln.split('target=')[1])
            m = dict(meta[t], key=key)
            # confirm on every March row with the library cipher (planted: against the planted construction)
            K = key.encode() + bytes(16 - len(key))
            P = np.array([np.frombuffer(pt_forms(c, algo)[m['pt']], np.uint8) for c in counters])
            pred = np.frombuffer(lib.ecb(K, P.tobytes(), dec=m['mode'] == 'd'), np.uint8).reshape(-1, 16)
            if m['kind'] == 'planted':
                ref = np.frombuffer(lib.ecb(pkey, P.tobytes(), dec=pmode == 'd'), np.uint8).reshape(-1, 16)
                m['rows_reproduced'] = int((pred == ref).all(1).sum())
            else:
                truth = ks if m['kind'] == 'real' else ks[der]
                m['march_exact16'] = int((pred == truth).all(1).sum())
            matches.append(m)
    total = [ln for ln in lines if ln.startswith('TOTAL')]
    keys_tested = int(total[0].split('keys=')[1].split()[0]) if total else None
    real_targets = sum(1 for m in meta if m['kind'] == 'real')
    res = dict(algo=algo, minlen=minlen, maxlen=maxlen, keys_tested=keys_tested, targets=meta,
               real_tuples=None if keys_tested is None else keys_tested * real_targets,
               matches=matches, seconds=time.time() - t0, returncode=r.returncode, stderr=r.stderr[-2000:],
               planted_found=any(m['kind'] == 'planted' and m['key'] == pk for m in matches),
               real_hits=[m for m in matches if m['kind'] == 'real'],
               deranged_hits=[m for m in matches if m['kind'] == 'deranged'],
               expected_false_matches=(keys_tested or 0) * len(targets) * 2.0 ** -128)
    res['planted_key'] = pk
    C.dump(res, out or C.OUT / f'numeric_{algo}_{minlen}_{maxlen}.json')
    print(json.dumps({k: v for k, v in res.items() if k not in ('targets', 'stderr')}, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:])
