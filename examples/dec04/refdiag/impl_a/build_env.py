#!/usr/bin/env python3
"""Cache score_capture.log_envelope of every AM output (sessions 1-4) and every keyed render in work/refdiag/a/env/
(2 worker processes)."""
from common import build_envelopes

if __name__ == '__main__':
    build_envelopes(workers=2)
