#!/bin/bash
# v4-k64 measurement on one synthetic set (development data only).
# One K=64 search per group (roles 2,3, v3 re-ranker), which also writes the exact K=32 result (--emulate-k 32);
# pitch and gain keys once (they do not depend on the LSF keys); then the v3 listener scored with each joint file.
#   bash examples/dec03/v4-k64/run_k64.sh SYN.npz OUTDIR [GROUPS_PER_HALF]
# Environment: MODEL (default the v3 model), K (64), KE (32), LISTEN (1: run syn_listen.py for both K).
# CPU rules: everything under nice 19, at most 2 heavy processes, and only 1 while run_capture_eval2 is running
# (checked before every heavy step).
set -euo pipefail
SYN=$1; OUT=$2; HALF=${3:-250}
MODEL=${MODEL:-work/dec03-rerank/model-v3-signed-nostatic.pkl}
K=${K:-64}; KE=${KE:-32}; LISTEN=${LISTEN:-1}
THR=0.7
cd "$(dirname "$0")/../../.."
mkdir -p "$OUT"
export PYTHONDONTWRITEBYTECODE=1
busy() { pgrep -f run_capture_eval2 > /dev/null; }
lsf() {   # lsf HALF_NAME SKIP
  nice -n 19 python3 examples/dec03/v4-k64/lsf_joint_k.py syn "$SYN" "$OUT/joint$K-$1.npz" --roles 2,3 --skip "$2" \
    --groups "$HALF" --rerank "$MODEL" --chain-k "$K" --emulate-k "$KE" --emulate-out "$OUT/joint$KE-$1.npz" \
    --save-cands "$OUT/cands$K-$1.pkl" > "$OUT/joint-$1.log" 2>&1
}
date -u +"start %FT%TZ" > "$OUT/times.log"
if busy; then
  lsf a 0; lsf b "$HALF"
else
  lsf a 0 & pa=$!
  lsf b "$HALF" & pb=$!
  wait $pa; wait $pb
fi
date -u +"lsf done %FT%TZ" >> "$OUT/times.log"
[ -s "$OUT/pitch.npy" ] || nice -n 19 python3 examples/dec03/pitch-byte/pitch_solve.py "$SYN" "$OUT/pitch.npy" > "$OUT/pitch.log" 2>&1
[ -s "$OUT/gain.npy" ] || nice -n 19 python3 examples/dec03/gain-bytes/gain_solve.py syn "$SYN" "$OUT/gain.npy" --roles 1,2,3 > "$OUT/gain.log" 2>&1
date -u +"pitch/gain done %FT%TZ" >> "$OUT/times.log"
python3 - "$OUT" "$THR" "$K" "$KE" <<'PY' | tee "$OUT/summary.txt"
import sys, numpy as np
out, thr, K, KE = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
J = {}
for k in (K, KE):
    a, b = np.load(f'{out}/joint{k}-a.npz'), np.load(f'{out}/joint{k}-b.npz')
    J[k] = {f: np.concatenate([a[f], b[f]]) for f in a.files}
    np.savez_compressed(f'{out}/joint{k}.npz', **J[k])
for k in (KE, K):
    j = J[k]
    ok = (j['k0'] == j['t0']) & (j['k1'] == j['t1'])
    ok1 = (j['v1_k0'] == j['t0']) & (j['v1_k1'] == j['t1'])
    acc = j['conf'] >= thr
    for r in (2, 3):
        m = j['role'] == r
        print(f'K={k} LSF role {r}: n {m.sum()}  top-1 {ok[m].mean():.3f} (v1 pick {ok1[m].mean():.3f})  truth in top-{k} {j["truth_in_top"][m].mean():.3f}'
              f'  accepted {acc[m].mean():.3f}  correct among accepted {ok[m & acc].mean():.3f}'
              f'  among rejected {ok[m & ~acc].mean() if (m & ~acc).any() else float("nan"):.3f}')
A, E = J[K], J[KE]
assert (A['gid'] == E['gid']).all() and (A['role'] == E['role']).all()
okA = (A['k0'] == A['t0']) & (A['k1'] == A['t1'])
okE = (E['k0'] == E['t0']) & (E['k1'] == E['t1'])
for r in (2, 3):
    m = A['role'] == r
    tr = A['x_truth_rank'][m]
    print(f'role {r}: K={KE}->{K} fixed {int((okA & ~okE)[m].sum())} lost {int((~okA & okE)[m].sum())}'
          f'  truth table rank <{KE} {np.mean((tr >= 0) & (tr < KE)):.3f}  <{K} {np.mean((tr >= 0) & (tr < K)):.3f}'
          f'  roles whose K={KE} result came from a separate K\' search: {int((A["x_e_src"][m] == 1).sum())}')
for name in ('pitch', 'gain'):
    R = np.load(f'{out}/{name}.npy')
    for r in sorted(set(R[:, 1].astype(int))):
        x = R[R[:, 1] == r]
        k, t = x[:, 2].astype(int), x[:, 3].astype(int)
        nb = 8 if name == 'pitch' else 13
        print(f'{name} role {r}: n {len(x)}  all bits {np.mean(k == t):.3f}  per bit {np.mean([((k ^ t) >> b) & 1 == 0 for b in range(nb)]):.3f}')
PY
if [ "$LISTEN" = 1 ]; then
  for k in "$KE" "$K"; do
    nice -n 19 work/venv311/bin/python examples/dec03/syn/syn_listen.py "$SYN" "$OUT/listen$k" --joint "$OUT/joint$k.npz" \
      --pitch "$OUT/pitch.npy" --gain "$OUT/gain.npy" --conf-thr "$THR" \
      --policies base,base_g,solver_p_g,solver_all_p_g,shuffled_all_p_g,exact > "$OUT/listen$k.log" 2>&1 &
    pl=$!
    if busy; then wait $pl; fi
  done
  wait
  for k in "$KE" "$K"; do echo "== K=$k"; cat "$OUT/listen$k.log"; done | tee -a "$OUT/summary.txt"
fi
date -u +"end %FT%TZ" >> "$OUT/times.log"
