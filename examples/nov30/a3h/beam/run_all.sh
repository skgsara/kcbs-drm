#!/bin/bash
# Sequential runs (each uses at most 2 probe processes). Logs in results/logs/.
set -u
cd "$(dirname "$0")"
mkdir -p results/logs
P=python3
$P pipeline.py --cond A --ids 262,308,79,108,134,93,5,234 --K 4 --truth-prefix > results/logs/A_role3.log 2>&1
$P pipeline.py --cond B --ids 18,312,66,75,106,267,124,235 --K 0 --tag _s2 > results/logs/B_s2.log 2>&1
$P pipeline.py --cond A --ids 120,69,230,313 --K 0 --tag _s2 > results/logs/A_role2_s2.log 2>&1
$P pipeline.py --cond A --ids 61,122,276,315,81,111,184,99,8,241,65,126,95,133,29,105,300,82,116,51,223,310,98,173 --stage1-only > results/logs/A_s1.log 2>&1
$P pipeline.py --cond A --ids 262,79,93,5 --K 4 --null > results/logs/A_null.log 2>&1
$P pipeline.py --cond B --ids 147,86 --K 1 --truth-prefix > results/logs/B_s4.log 2>&1
$P pipeline.py --cond B --ids 147 --K 1 --null > results/logs/B_null.log 2>&1
echo done > results/logs/ALL_DONE
