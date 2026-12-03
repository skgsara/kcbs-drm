#!/bin/bash
# Held-out synthetic evaluation of the hidden-role listener v1 (protocol.md, evaluation 1). Run once, after the freeze.
#   bash examples/dec03/live/run_heldout.sh work/syn/na02/syn.npz work/dec03-live/na02
set -euo pipefail
SYN=$1; OUT=$2
cd "$(dirname "$0")/../../.."
mkdir -p "$OUT"
export PYTHONDONTWRITEBYTECODE=1
python3 examples/dec03/lsf-pair/lsf_joint.py syn "$SYN" "$OUT/joint-a.npz" --roles 2,3 --skip 0 --groups 250 > "$OUT/joint-a.log" 2>&1 &
python3 examples/dec03/lsf-pair/lsf_joint.py syn "$SYN" "$OUT/joint-b.npz" --roles 2,3 --skip 250 --groups 250 > "$OUT/joint-b.log" 2>&1 &
python3 examples/dec03/pitch-byte/pitch_solve.py "$SYN" "$OUT/pitch.npy" > "$OUT/pitch.log" 2>&1
python3 examples/dec03/gain-bytes/gain_solve.py syn "$SYN" "$OUT/gain.npy" --roles 1,2,3 > "$OUT/gain.log" 2>&1
wait
python3 - "$OUT" <<'PY'
import sys, numpy as np
out = sys.argv[1]
a, b = np.load(f'{out}/joint-a.npz'), np.load(f'{out}/joint-b.npz')
J = {k: np.concatenate([a[k], b[k]]) for k in a.files}
np.savez_compressed(f'{out}/joint.npz', **J)
ok = (J['k0'] == J['t0']) & (J['k1'] == J['t1'])
kk = np.stack([J['k0'], J['k1']], 1)
acc = (J['smax'] > J['null_max']) & (J['ev'] == kk).all(1) & (J['od'] == kk).all(1)
for r in (2, 3):
    m = J['role'] == r
    print(f'LSF role {r}: n {m.sum()}  top-1 {ok[m].mean():.3f}  accepted {acc[m].mean():.3f}  correct among accepted {ok[m & acc].mean():.3f}')
for name, cols in (('pitch', (2, 3)), ('gain', (2, 3))):
    R = np.load(f'{out}/{name}.npy')
    for r in sorted(set(R[:, 1].astype(int))):
        x = R[R[:, 1] == r]
        k, t = x[:, 2].astype(int), x[:, 3].astype(int)
        nb = 8 if name == 'pitch' else 13
        print(f'{name} role {r}: n {len(x)}  all bits {np.mean(k == t):.3f}  per bit {np.mean([((k ^ t) >> b) & 1 == 0 for b in range(nb)]):.3f}')
PY
work/venv311/bin/python examples/dec03/syn/syn_listen.py "$SYN" "$OUT/listen" --joint "$OUT/joint.npz" --pitch "$OUT/pitch.npy" \
    --gain "$OUT/gain.npy" --policies base,base_g,solver_p_g,solver_all_p_g,shuffled_all_p_g,exact > "$OUT/listen.log" 2>&1
cat "$OUT/listen.log"
