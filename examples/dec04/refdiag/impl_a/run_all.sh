#!/bin/sh
# Reproduce implementation A from the repository root: sh examples/dec04/refdiag/impl_a/run_all.sh
set -e
cd "$(dirname "$0")"
for s in build_env.py m0_regression.py m1_am_cross.py m2_drm_cross.py m3_am_drm_wide.py m3b_lag260.py \
         m3c_lag_probe.py m4_repeat.py m5_content.py collect.py; do
    echo "== $s"
    nice -n 19 python3 "$s" > /dev/null
done
