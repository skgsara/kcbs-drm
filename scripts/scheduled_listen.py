#!/usr/bin/env python3
"""Decode KCBS-2 audio with a per-frame treatment schedule (development; integration, not an evaluation).

    work/venv311/bin/python scripts/scheduled_listen.py OUT --keyed KEYED_DIR [--gate v3|v1|none|all]
    work/venv311/bin/python scripts/scheduled_listen.py recording.wav OUT [--sample-rate N] [--gate ...]
    work/venv311/bin/python scripts/scheduled_listen.py OUT --transport RX/transport [--gate ...]
    work/venv311/bin/python scripts/scheduled_listen.py OUT --transport RXA/transport --transport RXB/transport [--gate ...]

One receiver path from one IQ (or a keyed_listen.py output) to one G.192 stream and WAV. With --transport given
two or more times, keyed_listen.py merges the receivers' data units first (OUT/keyed/merged-transport). Every 20 ms
slot gets one treatment, decided from its role, its clear mode byte and the evidence:
  exact    role 0 of a keyed group
  fill     role 1 ACELP of a keyed group: j0-j4 exact, j5-j10 from the role-0 word before (+ gain bits)
  solved   role 2/3 ACELP of a keyed complete group whose LSF key passes the gate (v3 listener words)
  conceal  everything else: TCX20/HQ words of roles 1-3, unkeyed or missing groups, rejected roles
--gate none reproduces keyed_listen.py's stream bit for bit; --gate v3 (the default) reproduces the
frozen v3 listener's primary policy (hidden_listen_v2.py --model model-v3-signed-nostatic.pkl,
solver_p_g) bit for bit. --gate v1 uses the v1 accept rule on the v1 pick; --gate all accepts every
solved role (exploratory). The solvers run with --python (default python3; see the runbook), unless
--hidden names an existing hidden_listen_v2.py output on the same keyed stream.

Writes OUT/scheduled.192, OUT/scheduled.wav (32 kHz by default), OUT/decisions.csv (one row per slot:
evidence, treatment, reason) and OUT/report.json (treatment counts by role and mode class, hashes).
The policy and its measured reasons: examples/dec04/scheduler/DESIGN.md.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'examples/dec04/scheduler'))
from scheduler import main  # noqa: E402

if __name__ == '__main__':
    main()
