#!/bin/bash
# Cost per group: K=32 and K=64 searches (roles 2,3, v3 re-ranker, no emulation, no candidate pickles) alternating on
# the same 15-group blocks of am02, one process at a time.
set -u
cd "$(dirname "$0")/../../.."
A=examples/dec03/v4-k64/analyse.py
T=work/v4-k64/analyse/timing
for spec in "a 200" "b 215"; do
  set -- $spec; part=$1; skip=$2
  for k in 32 64; do
    python3 $A run timing-am02-k$k-$part --out $T/am02-k$k-$part.npz -- python3 examples/dec03/v4-k64/lsf_joint_k.py syn work/syn/am02/syn.npz \
      $T/am02-k$k-$part.npz --roles 2,3 --skip $skip --groups 15 --rerank work/dec03-rerank/model-v3-signed-nostatic.pkl --chain-k $k > $T/am02-k$k-$part.log 2>&1
  done
done
