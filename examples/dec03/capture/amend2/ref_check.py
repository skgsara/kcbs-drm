#!/usr/bin/env python3
"""Reference-quality pre-check (amendment 2). Runs after the capture choice and before any listener, on the
keyed listener's render (KEYED_DIR/keyed.wav) and the coherent AM reference only, never on a listener output.

    python examples/dec03/capture/amend2/ref_check.py KEYED_DIR AM_WAV CENTRE OUT_JSON

It computes score_capture.coarse_offset exactly as the scorer will (the passage rule's secondary windows,
the given centre, the +-30 s search). Then, at that grid offset, it computes the same normalised 10 ms
log-envelope correlation for each primary window. The check passes only if all of these hold:
  - the coarse peak is at least MIN_PEAK = 0.45, not the frozen 0.30. The calibration is November 28
    with white noise added to the AM, scored with the passage rule's own windows (amendment.md,
    section 5). The clean peak is 0.69. At peak 0.45, v3's margin over base is still 0.09 / 0.09,
    against the success rule's 0.05. At peak 0.34 it is 0.05 / 0.06, and the run would be
    uninformative;
  - the runner-up beyond 0.5 s is at most 0.7 x the peak (the frozen rule);
  - every primary window correlates at least MIN_WINDOW_RATIO = 0.5 x the peak. This catches a primary
    window that falls in a carrier outage or where 6100 kHz carries another feed. The frozen void rule
    looks at the secondary windows only.
Writes OUT_JSON and exits 0 on a pass, 8 on a fail (no evaluation).
"""
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from score_capture import MAX_RUNNER_UP_RATIO, coarse_offset, log_envelope, select  # noqa: E402

MIN_PEAK = 0.45
MIN_WINDOW_RATIO = 0.5


def window_correlation(ew, ea, a, b, shift):
    w = ew[int(round(a*100)):int(round(b*100))]
    w = (w - w.mean())/(np.linalg.norm(w - w.mean()) + 1e-12)
    lo = int(round(a*100)) + shift
    seg = ea[lo:lo + len(w)] if lo >= 0 else np.zeros(0)
    if len(seg) < len(w):
        return 0.0
    seg = seg - seg.mean()
    return float(w @ seg)/(np.linalg.norm(seg) + 1e-12)


def check(keyed, am_path, centre, primary=None, secondary=None):
    sel = select(keyed)
    primary = primary or [tuple(p) for p in sel['primary']]
    secondary = secondary or [tuple(p) for p in sel['secondary']]
    am, rate = sf.read(str(am_path))
    assert rate == 12000
    base, r = sf.read(str(Path(keyed)/'keyed.wav'))
    assert r == 32000
    coarse = coarse_offset(base, am, secondary, centre)
    shift = int(round(coarse['grid_offset_s']*100))
    ew, ea = log_envelope(base, 32000), log_envelope(am, 12000)
    windows = {f'{a:g}-{b:g}': window_correlation(ew, ea, a, b, shift) for a, b in primary}
    peak, runner = coarse['correlation'], coarse['runner_up_beyond_0p5s']
    reasons = []
    if peak < MIN_PEAK:
        reasons.append(f'coarse peak {peak:.3f} < {MIN_PEAK}')
    if runner is not None and runner > MAX_RUNNER_UP_RATIO*peak:
        reasons.append(f'runner-up {runner:.3f} > {MAX_RUNNER_UP_RATIO} x peak')
    for k, v in windows.items():
        if v < MIN_WINDOW_RATIO*peak:
            reasons.append(f'primary window {k} correlates {v:.3f} < {MIN_WINDOW_RATIO} x peak')
    return dict(keyed=str(keyed), am=str(am_path), centre_s=centre, primary=primary, secondary=secondary,
                coarse=coarse, primary_window_correlation=windows, min_peak=MIN_PEAK,
                min_window_ratio=MIN_WINDOW_RATIO, passed=not reasons, reasons=reasons)


if __name__ == '__main__':
    res = check(sys.argv[1], sys.argv[2], float(sys.argv[3]))
    Path(sys.argv[4]).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(dict(passed=res['passed'], peak=round(res['coarse']['correlation'], 3),
                          windows={k: round(v, 3) for k, v in res['primary_window_correlation'].items()},
                          reasons=res['reasons'])))
    sys.exit(0 if res['passed'] else 8)
