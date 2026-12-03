#!/bin/bash
# Synthetic evaluation of the hidden-role listener v3 (protocol.md): v2's runner with the v3 re-ranker model.
#   bash examples/dec03/live-v3/run_heldout_v3.sh SYN.npz OUTDIR
set -euo pipefail
cd "$(dirname "$0")/../../.."
MODEL=work/dec03-rerank/model-v3-signed-nostatic.pkl exec bash examples/dec03/live-v2/run_heldout_v2.sh "$@"
