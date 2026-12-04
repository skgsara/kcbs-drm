#!/bin/bash
# Cost per group, K=64 against K=256: lsf_joint_k.py searches (roles 2,3, v3 re-ranker, no emulation, no candidate
# pickles) alternating K=64, K=256 on the analyse phase's two 15-group am02 timing blocks (skip 200 and 215), one
# process at a time, start-up included. Started by wider_run.py (so under nice 19). Writes times.txt: part K seconds.
set -euo pipefail
cd "$(dirname "$0")/../../.."
export PYTHONDONTWRITEBYTECODE=1
T=work/v4-k64/wider/timing
mkdir -p $T
: > $T/times.txt
for spec in "a 200" "b 215"; do
  set -- $spec; part=$1; skip=$2
  for k in 64 256; do
    t0=$(date +%s.%N)
    python3 examples/dec03/v4-k64/lsf_joint_k.py syn work/syn/am02/syn.npz $T/am02-k$k-$part.npz --roles 2,3 \
      --skip $skip --groups 15 --rerank work/dec03-rerank/model-v3-signed-nostatic.pkl --chain-k $k > $T/am02-k$k-$part.log 2>&1
    t1=$(date +%s.%N)
    echo "$part $k $(echo "$t1 - $t0" | bc)" >> $T/times.txt
  done
done
cat $T/times.txt
