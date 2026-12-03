#!/bin/bash
# Synthetic evaluation of the hidden-role listener v2 (protocol.md). The held-out run happens once, after the freeze.
#   bash examples/dec03/live-v2/run_heldout_v2.sh SYN.npz OUTDIR
set -euo pipefail
SYN=$1; OUT=$2
MODEL=${MODEL:-work/dec03-rerank/model-dev-both.pkl}
THR=0.7
cd "$(dirname "$0")/../../.."
mkdir -p "$OUT"
export PYTHONDONTWRITEBYTECODE=1
python3 examples/dec03/lsf-pair/lsf_joint.py syn "$SYN" "$OUT/joint-a.npz" --roles 2,3 --skip 0 --groups 250 --rerank "$MODEL" > "$OUT/joint-a.log" 2>&1 &
python3 examples/dec03/lsf-pair/lsf_joint.py syn "$SYN" "$OUT/joint-b.npz" --roles 2,3 --skip 250 --groups 250 --rerank "$MODEL" > "$OUT/joint-b.log" 2>&1 &
python3 examples/dec03/pitch-byte/pitch_solve.py "$SYN" "$OUT/pitch.npy" > "$OUT/pitch.log" 2>&1
python3 examples/dec03/gain-bytes/gain_solve.py syn "$SYN" "$OUT/gain.npy" --roles 1,2,3 > "$OUT/gain.log" 2>&1
wait
python3 - "$OUT" "$THR" <<'PY'
import sys, numpy as np
out, thr = sys.argv[1], float(sys.argv[2])
a, b = np.load(f'{out}/joint-a.npz'), np.load(f'{out}/joint-b.npz')
J = {k: np.concatenate([a[k], b[k]]) for k in a.files}
np.savez_compressed(f'{out}/joint.npz', **J)
ok = (J['k0'] == J['t0']) & (J['k1'] == J['t1'])
ok1 = (J['v1_k0'] == J['t0']) & (J['v1_k1'] == J['t1'])
acc = J['conf'] >= thr
for r in (2, 3):
    m = J['role'] == r
    print(f'LSF role {r}: n {m.sum()}  top-1 {ok[m].mean():.3f} (v1 pick {ok1[m].mean():.3f})  accepted {acc[m].mean():.3f}'
          f'  correct among accepted {ok[m & acc].mean():.3f}  among rejected {ok[m & ~acc].mean() if (m & ~acc).any() else float("nan"):.3f}')
for name in ('pitch', 'gain'):
    R = np.load(f'{out}/{name}.npy')
    for r in sorted(set(R[:, 1].astype(int))):
        x = R[R[:, 1] == r]
        k, t = x[:, 2].astype(int), x[:, 3].astype(int)
        nb = 8 if name == 'pitch' else 13
        print(f'{name} role {r}: n {len(x)}  all bits {np.mean(k == t):.3f}  per bit {np.mean([((k ^ t) >> b) & 1 == 0 for b in range(nb)]):.3f}')
PY
work/venv311/bin/python examples/dec03/syn/syn_listen.py "$SYN" "$OUT/listen" --joint "$OUT/joint.npz" --pitch "$OUT/pitch.npy" \
    --gain "$OUT/gain.npy" --conf-thr "$THR" --policies base,base_g,solver_p_g,solver_all_p_g,shuffled_all_p_g,exact > "$OUT/listen.log" 2>&1
cat "$OUT/listen.log"
