#!/bin/bash
# sequential (never more than 2 probe workers at once)
cd /home/user/kcbs-drm
export PYTHONDONTWRITEBYTECODE=1
while pgrep -f "stage2.py --split tuning" >/dev/null; do sleep 2; done
python3 work/a3h2/hq-stage2/scripts/analyze_stage2.py --split tuning > work/a3h2/hq-stage2/results/analyze_stage2_tuning.log 2>&1
python3 work/a3h2/hq-stage2/scripts/check_stage4_equiv.py > work/a3h2/hq-stage2/results/stage4_equiv.log 2>&1
python3 work/a3h2/hq-stage2/scripts/stage2_depth.py > work/a3h2/hq-stage2/results/stage2_depth.log 2>&1
echo ALLDONE >> work/a3h2/hq-stage2/results/stage2_depth.log
