#!/bin/bash
# Write examples/dec03/live-v2/MANIFEST.sha256 for the hidden-role listener v2 freeze (explicit paths only).
set -euo pipefail
cd "$(dirname "$0")/../../.."
sha256sum \
  examples/dec03/live-v2/hidden_listen_v2.py examples/dec03/live-v2/run_heldout_v2.sh examples/dec03/live-v2/protocol.md \
  examples/dec03/live-v2/make_manifest.sh \
  examples/dec03/live/hidden_listen.py examples/dec03/live/run_heldout.sh \
  examples/dec03/syn/syn_listen.py examples/dec03/syn/make_syn.py \
  examples/dec03/lsf-pair/lsf_joint.py examples/dec03/lsf-pair/lsf_solve.py examples/dec03/lsf-pair/lsf_sweep.py \
  examples/dec03/lsf-pair/rerank.py \
  examples/dec03/pitch-byte/pitch_solve.py examples/dec03/pitch-byte/pitch_dev2.py \
  examples/dec03/gain-bytes/gain_solve.py examples/dec03/fcb/fcb_fill.py examples/dec03/fcb/fcb_dump.py \
  scripts/keyed_listen.py scripts/group_key_audit.py scripts/mask_method_params.py \
  examples/dec02/keyed-speech/score_am.py \
  work/devsets/devvals.npz work/devsets/dev1246.npz work/devsets/dev0448.npz \
  work/dec03-rerank/model-dev-both.pkl \
  work/dec03-rerank/joint-dev1246-r1.npz work/dec03-rerank/joint-dev0448-r1.npz \
  work/dec03-rerank/cands-dev1246-r1.pkl work/dec03-rerank/cands-dev0448-r1.pkl \
  work/evs_gcc_independent/EVS_dec work/evs_gcc_independent/EVS_cod work/dec03-lsf/EVS_dec_lsfsweep \
  work/syn/dl-am02/src.mp3 work/syn/am02/syn.npz \
  > examples/dec03/live-v2/MANIFEST.sha256
cat examples/dec03/live-v2/MANIFEST.sha256
