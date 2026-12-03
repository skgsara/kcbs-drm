#!/bin/bash
# Write examples/dec03/live-v3/MANIFEST.sha256 for the hidden-role listener v3 freeze (explicit paths only).
set -euo pipefail
cd "$(dirname "$0")/../../.."
sha256sum \
  examples/dec03/live-v3/run_heldout_v3.sh examples/dec03/live-v3/protocol.md examples/dec03/live-v3/make_manifest.sh \
  examples/dec03/live-v3/make_vb05.sh \
  examples/dec03/live-v2/hidden_listen_v2.py examples/dec03/live-v2/run_heldout_v2.sh \
  examples/dec03/live/hidden_listen.py examples/dec03/live/run_heldout.sh \
  examples/dec03/syn/syn_listen.py examples/dec03/syn/make_syn.py examples/dec03/syn/make_multispk.py \
  examples/dec03/lsf-pair/lsf_joint.py examples/dec03/lsf-pair/lsf_solve.py examples/dec03/lsf-pair/lsf_sweep.py \
  examples/dec03/lsf-pair/rerank.py \
  examples/dec03/pitch-byte/pitch_solve.py examples/dec03/pitch-byte/pitch_dev2.py \
  examples/dec03/gain-bytes/gain_solve.py examples/dec03/fcb/fcb_fill.py examples/dec03/fcb/fcb_dump.py \
  scripts/keyed_listen.py scripts/group_key_audit.py scripts/mask_method_params.py \
  examples/dec02/keyed-speech/score_am.py \
  work/devsets/devvals.npz work/devsets/dev1246.npz work/devsets/dev0448.npz \
  work/dec03-rerank/model-v3-signed-nostatic.pkl \
  work/dec03-rerank/joint-dev1246-r1.npz work/dec03-rerank/joint-dev0448-r1.npz \
  work/dec03-rerank/cands-dev1246-r1.pkl work/dec03-rerank/cands-dev0448-r1.pkl \
  work/evs_gcc_independent/EVS_dec work/evs_gcc_independent/EVS_cod work/dec03-lsf/EVS_dec_lsfsweep \
  work/dec03-rerank/rerank-cv-v3.json \
  work/syn/dl-voa/feed8419.xml work/syn/dl-voa/ep0.mp3 work/syn/dl-voa/ep1.mp3 work/syn/dl-voa/ep2.mp3 \
  work/syn/dl-voa/ep3.mp3 work/syn/dl-voa/ep4.mp3 work/syn/vb05/src.wav work/syn/vb05/syn.npz \
  > examples/dec03/live-v3/MANIFEST.sha256
cat examples/dec03/live-v3/MANIFEST.sha256
