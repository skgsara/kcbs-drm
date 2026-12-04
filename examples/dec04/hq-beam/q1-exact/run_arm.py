#!/usr/bin/env python3
"""Q1 measurement stage: run one arm of ../beam.py unchanged, with its outputs under work/hq-beam/q1-exact/runs/.

    H=examples/dec04/hq-beam; PY=work/venv311/bin/python
    python3 $H/heavy.py --label q1-syn-main -- $PY $H/q1-exact/run_arm.py --set syn --arm main --check

All arguments go to beam.main() as they are. The only change is beam.WORK, the directory beam.main() reads
data-{set}.pkl and build-gate.json from and writes runs/ under. It is set to work/hq-beam/q1-exact, which holds
symlinks to ../data-dev.pkl, ../data-syn.pkl and ../build-gate.json (the build's validated files). The parser
library, the gate binary, the gate's priming stream and its hash check are reached through eb.py and gate.py, whose
paths are not changed.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import beam  # noqa: E402

Q1 = beam.ROOT/'work/hq-beam/q1-exact'
for name in ('data-dev.pkl', 'data-syn.pkl', 'build-gate.json'):
    p = Q1/name
    assert p.resolve() == (beam.ROOT/'work/hq-beam'/name).resolve(), f'{p} must link to work/hq-beam/{name}'
beam.WORK = Q1

if __name__ == '__main__':
    beam.main()
