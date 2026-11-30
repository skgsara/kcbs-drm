#!/bin/bash
cd /home/user/kcbs-drm
export PYTHONDONTWRITEBYTECODE=1
S=work/a3h2/hq-stage2/scripts
python3 $S/e2e.py --split tuning --stage2 d2 --P 16 --N 16 --ids 267,312,124,235,147,127,188,222,286,112,141,245,302,309 > work/a3h2/hq-stage2/results/e2e_tuning.log 2>&1
python3 $S/e2e.py --split tuning --stage2 d2 --P 16 --N 16 --null --ids 267,312,124,235,147 > work/a3h2/hq-stage2/results/e2e_tuning_null.log 2>&1
python3 $S/summarize_e2e.py calibrate > work/a3h2/hq-stage2/results/floor.log 2>&1
echo TUNINGDONE >> work/a3h2/hq-stage2/results/floor.log
