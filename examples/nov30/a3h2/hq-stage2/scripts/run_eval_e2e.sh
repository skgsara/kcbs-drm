#!/bin/bash
# Evaluation split, frozen protocol (protocol.md + addendum A).
cd /home/user/kcbs-drm
export PYTHONDONTWRITEBYTECODE=1
S=work/a3h2/hq-stage2/scripts
R=work/a3h2/hq-stage2/results
F=$(python3 -c "import json; print(json.load(open('$R/floor.json'))['floor'])")
echo "floor=$F" > $R/e2e_evaluation.log
python3 $S/e2e.py --split evaluation --stage2 d2 --P 16 --N 16 --floor $F --ids 83,106,80,22,63,103,109,74,15,57,97,75,12,59 >> $R/e2e_evaluation.log 2>&1
python3 $S/e2e.py --split evaluation --stage2 d2 --P 16 --N 16 --floor $F --null --ids 83,106,80,22,63,103,109 > $R/e2e_evaluation_null.log 2>&1
python3 $S/summarize_e2e.py summary > $R/e2e_summary.log 2>&1
python3 $S/rule_variants.py evaluation > $R/rule_variants_evaluation.log 2>&1
echo EVALDONE >> $R/e2e_summary.log
