#!/bin/bash
# Write examples/dec03/live/MANIFEST.sha256 for the hidden-role listener v1 freeze (explicit paths only).
set -euo pipefail
cd "$(dirname "$0")/../../.."
sha256sum \
  examples/dec03/live/hidden_listen.py examples/dec03/live/run_heldout.sh examples/dec03/live/protocol.md \
  examples/dec03/syn/syn_listen.py examples/dec03/syn/make_syn.py \
  examples/dec03/lsf-pair/lsf_joint.py examples/dec03/lsf-pair/lsf_solve.py examples/dec03/lsf-pair/lsf_sweep.py \
  examples/dec03/pitch-byte/pitch_solve.py examples/dec03/pitch-byte/pitch_dev2.py \
  examples/dec03/gain-bytes/gain_solve.py examples/dec03/fcb/fcb_fill.py examples/dec03/fcb/fcb_dump.py \
  scripts/keyed_listen.py scripts/group_key_audit.py scripts/mask_method_params.py \
  examples/dec02/keyed-speech/score_am.py \
  work/devsets/devvals.npz work/devsets/dev1246.npz work/devsets/dev0448.npz \
  work/evs_gcc_independent/EVS_dec work/dec03-lsf/EVS_dec_lsfsweep \
  work/syn/dl-na02/src.mp3 work/syn/na02/syn.npz \
  > examples/dec03/live/MANIFEST.sha256
cat examples/dec03/live/MANIFEST.sha256
