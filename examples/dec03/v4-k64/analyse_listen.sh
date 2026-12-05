#!/bin/bash
# Frozen syn_listen.py (read-only use) on the assembled joint files, one at a time; then per-segment eSTOI (venv311).
set -u
cd "$(dirname "$0")/../../.."
A=examples/dec03/v4-k64/analyse.py
L=work/v4-k64/analyse/listen
POL=base,solver_p_g,solver_all_p_g,shuffled_all_p_g,exact
for spec in "vb05 k32-v3 0.7" "vb05 k64-v3 0.7" "vb05 k64-refit 0.7" "am02 k32-v3 0.7" "am02 k64-v3 0.7" "am02 k64-refit 0.7"; do
  set -- $spec; s=$1; tag=$2; thr=$3
  [ -s $L/$s-$tag/scores.json ] && continue
  python3 $A run listen-$s-$tag --out $L/$s-$tag/scores.json -- work/venv311/bin/python examples/dec03/syn/syn_listen.py \
    work/syn/$s/syn.npz $L/$s-$tag --joint $L/$s-$tag.npz --pitch work/v4-k64/$s/pitch.npy --gain work/v4-k64/$s/gain.npy \
    --conf-thr $thr --policies $POL > $L/$s-$tag.log 2>&1
  python3 $A run segstoi-$s-$tag --out $L/$s-$tag/segments.npz -- env OPENBLAS_NUM_THREADS=1 work/venv311/bin/python $A segstoi $L/$s-$tag work/syn/$s/syn.npz $L/$s-$tag.npz > $L/$s-$tag-seg.log 2>&1
done
