#!/usr/bin/env python3
"""Hidden-role listener v2: v1 (../live/hidden_listen.py) with the learned LSF re-ranker (development).

    work/venv311/bin/python examples/dec03/live-v2/hidden_listen_v2.py KEYED_DIR OUT [--policies P,...]

Identical to v1 except for the LSF key of roles 2 and 3:
  - lsf-pair/lsf_joint.py runs with --rerank MODEL (default work/dec03-rerank/model-dev-both.pkl, fitted
    by lsf-pair/rerank.py fit on both DEV captures): the key is picked from the chain's top 32 by the
    learned model, inside the search, so role 3 is searched with role 2's re-ranked key decoded;
  - accept rule: the re-ranker's softmax confidence is at least THRESHOLD (0.7, protocol.md).
Pitch (j2) and gain keys, stream assembly, splicing into the keyed_listen.py timeline (whose stream hash is
checked first), decoding and the policy names are v1's:
  base, base_g, solver_p_g (LSF keys where the accept rule passes), solver_all_p_g (every solved role),
  shuffled_all_p_g (control: every role's solved keys from another live group of the same role).
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
D3 = ROOT/'examples/dec03'
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(D3/'syn'))
sys.path.insert(0, str(D3/'live'))
from group_key_audit import write_g192  # noqa: E402
from keyed_listen import decode, is_acelp, keyed_timeline, load_transport  # noqa: E402
from syn_listen import derange, stream  # noqa: E402
from hidden_listen import DECODER, POLICIES, live_groups, run  # noqa: E402

THRESHOLD = 0.7
MODEL = ROOT/'work/dec03-rerank/model-dev-both.pkl'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('keyed')
    ap.add_argument('out')
    ap.add_argument('--policies', default=','.join(POLICIES))
    ap.add_argument('--python', default='python3', help='interpreter for the solvers')
    ap.add_argument('--model', default=str(MODEL))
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
        run([py, str(D3/'lsf-pair/lsf_joint.py'), 'syn', str(live), str(out/'joint.npz'), '--roles', '2,3',
             '--rerank', a.model], out/'joint.log')
    if not (out/'pitch.npy').exists():
        run([py, str(D3/'pitch-byte/pitch_solve.py'), str(live), str(out/'pitch.npy')], out/'pitch.log')
    if not (out/'gain.npy').exists():
        run([py, str(D3/'gain-bytes/gain_solve.py'), 'syn', str(live), str(out/'gain.npy'), '--roles', '1,2,3'], out/'gain.log')
    J = np.load(out/'joint.npz')
    keys = {}
    v1acc = {}
    for i in range(len(J['gid'])):
        acc = bool(J['conf'][i] >= THRESHOLD)
        k = (int(J['gid'][i]), int(J['role'][i]))
        keys[k] = (int(J['k0'][i]), int(J['k1'][i]), acc)
        v1acc[k] = bool((J['smax'][i] > J['null_max'][i]) and all(J['ev'][i] == [J['k0'][i], J['k1'][i]])
                        and all(J['od'][i] == [J['k0'][i], J['k1'][i]]))
    pitch = {(int(r[0]), int(r[1])): int(r[2]) for r in np.load(out/'pitch.npy')}
    gain = {(int(r[0]), int(r[1])): int(r[2]) for r in np.load(out/'gain.npy')}
    report = dict(keyed=str(src), first_counter=first, live_groups=len(sel), keyed_stream_sha256=sha,
                  model=str(a.model), model_sha256=hashlib.sha256(Path(a.model).read_bytes()).hexdigest(),
                  threshold=THRESHOLD,
                  lsf_roles_solved={r: sum(1 for k in keys if k[1] == r) for r in (2, 3)},
                  lsf_roles_accepted={r: sum(1 for k, v in keys.items() if k[1] == r and v[2]) for r in (2, 3)},
                  lsf_roles_v1_rule={r: sum(1 for k, v in v1acc.items() if k[1] == r and v) for r in (2, 3)},
                  lsf_changed_from_v1_pick={r: int(sum(1 for i in range(len(J['gid'])) if J['role'][i] == r and
                                                       (J['k0'][i], J['k1'][i]) != (J['v1_k0'][i], J['v1_k1'][i])))
                                            for r in (2, 3)},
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
