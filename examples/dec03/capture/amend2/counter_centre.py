#!/usr/bin/env python3
"""Alignment centre for score_capture.py from the DRM group-counter clock (amendment 2, addenda.md).

    python examples/dec03/capture/amend2/counter_centre.py KEYED_DIR AM_TIMING_CSV IQ6140_WAV

The keyed WAV's sample 0 is the start of group `first_counter` (KEYED_DIR/report.json), not the start of
the 6140 kHz recording: when reception begins late, the timeline starts late. So the station time of
sample 0 is taken from the counter clock, t(c) = T_REF + (c - C_REF) * 1.2 s, and the centre is
t(first_counter) minus the AM recording's station time of sample 0 (score_capture.station_t0).
T_REF was fitted before amendment 2 as the midpoint of the interval allowed by nine development
recordings (session M seg01/02/04/05/06, session 1's four JL1EDU segments): each bounds t(first_counter)
between its recording start - 1.2 s and its end + 1.2 s minus the timeline length. The intersection
is 0.87 s wide. Complete edge groups show that the two receivers' timing differs by at least 1.25 s,
so the clock is good to a few seconds per receiver, far inside score_capture's +-30 s search.
The centre compares absolute receiver time with T_REF, so a receiver clock step or a reset of the
station's group counter would move it. Check: the same bound, computed for the chosen 6140 kHz
recording (IQ6140_WAV with its .timing.csv and .json receipt), must contain t(first_counter) to within
TOL_S = 3 s, which exceeds the inter-receiver offset. If it does not, the script prints the reason on
stderr and exits 5 (no evaluation).
Prints the centre in seconds.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from score_capture import station_t0  # noqa: E402

C_REF = 44_000_000
T_REF = 1795934381.232   # unix seconds at which group C_REF starts
GROUP_S = 1.2
TOL_S = 3.0


def centre(keyed, am_timing, iq6140):
    report = json.loads((Path(keyed)/'report.json').read_text())
    t_first = T_REF + (report['first_counter'] - C_REF)*GROUP_S
    t0 = station_t0(str(iq6140) + '.timing.csv')
    seconds = json.loads(Path(str(iq6140) + '.json').read_text())['sample_seconds']
    lo, hi = t0 - GROUP_S, t0 + seconds + GROUP_S - report['timeline_seconds']
    if not lo - TOL_S <= t_first <= hi + TOL_S:
        print(f'counter clock puts group {report["first_counter"]} at {t_first:.3f}, outside '
              f'[{lo:.3f}, {hi:.3f}] +- {TOL_S} s allowed by {iq6140}', file=sys.stderr)
        sys.exit(5)
    return round(t_first - station_t0(am_timing), 3)


if __name__ == '__main__':
    print(centre(sys.argv[1], sys.argv[2], sys.argv[3]))
