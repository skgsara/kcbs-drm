#!/usr/bin/env python3
"""Keyed listening plus hidden-role ACELP recovery, from a keyed_listen.py output (development).

    work/venv311/bin/python examples/dec03/live/hidden_listen.py KEYED_DIR OUT [--policies P,...]

KEYED_DIR is a scripts/keyed_listen.py output (report.json, keys.npz, the receiver transport). For every
accepted complete group the solvers run on what is known live: exact role-0 words, role-1 bytes j0-j4,
the clear bits of every word, and role 3's clear j10.
  lsf-pair/lsf_joint.py     joint (j0, j1) key search for roles 2 and 3 (exhaustive LSF sweep, chain
                            re-score; accept rule: best score above the random-mask null maximum and the
                            even/odd frame halves agreeing)
  pitch-byte/pitch_solve.py j2 key of roles 2 and 3 from pitch-contour continuity
  gain-bytes/gain_solve.py  13 gain-index key bits of j5/j7/j9 for roles 1-3
The solvers read the groups in the synthetic file format (live.npz): 'plain' holds the known plaintext
and the ciphertext where the plaintext is unknown, and ks[16:] is zero, so their truth columns are
meaningless here. Streams are built with syn/syn_listen.py's policies, spliced into the keyed_listen.py
timeline (whose stream hash is checked first), and decoded at 32 kHz:
  base             the keyed_listen.py stream (roles 2-3 concealed)
  base_g           + role-1 gain bits from gain_solve
  solver_p_g       + roles 2-3 ACELP words decoded where the LSF key passes the accept rule, with the
                     pitch j2 key and gains; other unknown bytes copied from the nearest exact word
  solver_all_p_g   the same for every solved role, without the accept rule
  shuffled_all_p_g control: solver_all_p_g with every role's solved keys (LSF pair, j2, gain bits) taken
                   from another live group of the same role (a fixed derangement, seed 20261203), so any
                   gain over base that does not come from correct keys shows up here
Role-1 transform words stay erased, as in keyed_listen.py.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
D3 = ROOT/'examples/dec03'
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(D3/'syn'))
from group_key_audit import write_g192  # noqa: E402
from keyed_listen import decode, is_acelp, keyed_timeline, load_transport, words, KEYED  # noqa: E402
from syn_listen import derange, stream  # noqa: E402

DECODER = ROOT/'work/evs_gcc_independent/EVS_dec'
POLICIES = ('base', 'base_g', 'solver_p_g', 'solver_all_p_g', 'shuffled_all_p_g')


def live_groups(counters, du, present, ks16, accepted):
    sel = np.flatnonzero(accepted & present.all(1))
    G = len(sel)
    plain = np.zeros((G, 60, 33), np.uint8)
    cipher = np.zeros((G, 60, 33), np.uint8)
    ks = np.zeros((G, 44), np.uint8)
    for i, g in enumerate(sel):
        modes, payload = words(du[g])
        cipher[i, :, 0] = modes
        cipher[i, :, 1:] = payload
        p = cipher[i].copy()
        p[0::4, 1 + KEYED] ^= ks16[g][:11]
        p[1::4, 1 + KEYED[:5]] ^= ks16[g][11:16]
        plain[i] = p
        ks[i, :16] = ks16[g]
    return sel, plain, cipher, ks


def run(cmd, log):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    with open(log, 'w') as fh:
        subprocess.run(cmd, check=True, stdout=fh, stderr=subprocess.STDOUT, env=env)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('keyed')
    ap.add_argument('out')
    ap.add_argument('--policies', default=','.join(POLICIES))
    ap.add_argument('--python', default='python3', help='interpreter for the solvers')
    a = ap.parse_args()
    src, out = Path(a.keyed), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep = json.loads((src/'report.json').read_text())
    transport = Path(rep['transport'])
    if not transport.is_absolute():
        transport = ROOT/transport
    counters, du, present = load_transport(transport)
    with np.load(src/'keys.npz') as z:
        ks16, accepted = z['ks'], z['accepted']
    first, frames0, keep0, kind = keyed_timeline(counters, du, present, ks16, accepted, 'fill')
    base_path = out/'base-check.192'
    write_g192(base_path, frames0, keep0)
    sha = hashlib.sha256(base_path.read_bytes()).hexdigest()
    base_path.unlink()
    if sha != rep['stream_sha256']:
        raise SystemExit('rebuilt keyed stream differs from keyed_listen.py output')
    sel, plain, cipher, ks = live_groups(counters, du, present, ks16, accepted)
    live = out/'live.npz'
    np.savez_compressed(live, plain=plain, cipher=cipher, ks=ks, counters=counters[sel], pcm=np.zeros(1, np.int16), seed=0)
    py = a.python
    if not (out/'joint.npz').exists():
        run([py, str(D3/'lsf-pair/lsf_joint.py'), 'syn', str(live), str(out/'joint.npz'), '--roles', '2,3'], out/'joint.log')
    if not (out/'pitch.npy').exists():
        run([py, str(D3/'pitch-byte/pitch_solve.py'), str(live), str(out/'pitch.npy')], out/'pitch.log')
    if not (out/'gain.npy').exists():
        run([py, str(D3/'gain-bytes/gain_solve.py'), 'syn', str(live), str(out/'gain.npy'), '--roles', '1,2,3'], out/'gain.log')
    J = np.load(out/'joint.npz')
    keys = {}
    for i in range(len(J['gid'])):
        acc = (J['smax'][i] > J['null_max'][i]) and all(J['ev'][i] == [J['k0'][i], J['k1'][i]]) \
            and all(J['od'][i] == [J['k0'][i], J['k1'][i]])
        keys[(int(J['gid'][i]), int(J['role'][i]))] = (int(J['k0'][i]), int(J['k1'][i]), bool(acc))
    pitch = {(int(r[0]), int(r[1])): int(r[2]) for r in np.load(out/'pitch.npy')}
    gain = {(int(r[0]), int(r[1])): int(r[2]) for r in np.load(out/'gain.npy')}
    report = dict(keyed=str(src), first_counter=first, live_groups=len(sel), keyed_stream_sha256=sha,
                  lsf_roles_solved={r: sum(1 for k in keys if k[1] == r) for r in (2, 3)},
                  lsf_roles_accepted={r: sum(1 for k, v in keys.items() if k[1] == r and v[2]) for r in (2, 3)},
                  pitch_roles=len(pitch), gain_roles=len(gain), policies={})
    for p in a.policies.split(','):
        if p.startswith('shuffled_'):
            f, good = stream(plain, p.replace('shuffled_', 'solver_'), derange(keys), cipher, derange(pitch), derange(gain))
        else:
            f, good = stream(plain, p, keys, cipher, pitch, gain)
        f, good = f.reshape(len(sel), 60, 33), good.reshape(len(sel), 60)
        frames, keep = frames0.copy(), keep0.copy()
        for i, g in enumerate(sel):
            base = (int(counters[g]) - first)*60
            gd = good[i].copy()
            role1 = np.arange(60) % 4 == 1
            gd[role1 & ~is_acelp(f[i, :, 0])] = False
            frames[base:base+60] = f[i]
            keep[base:base+60] = gd
        path = out/f'{p}.192'
        write_g192(path, frames, keep)
        pcm = decode(path, out/f'{p}.wav', 32, DECODER)
        report['policies'][p] = dict(kept_slots=int(keep.sum()), changed_vs_keyed=int(((frames != frames0).any(1) & (keep | keep0)).sum() + (keep != keep0).sum()),
                                     stream_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                     pcm_sha256=hashlib.sha256(pcm.tobytes()).hexdigest())
        print(p, report['policies'][p], flush=True)
    (out/'report.json').write_text(json.dumps(report, indent=1, default=int) + '\n')


if __name__ == '__main__':
    main()
