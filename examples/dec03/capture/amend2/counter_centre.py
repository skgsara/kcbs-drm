#!/usr/bin/env python3
"""Alignment centre for score_capture.py from the DRM group-counter clock (amendment 2, addenda.md).

    python examples/dec03/capture/amend2/counter_centre.py KEYED_DIR AM_TIMING_CSV

The keyed WAV's sample 0 is the start of group `first_counter` (KEYED_DIR/report.json), not the start of
the 6140 kHz recording: when reception begins late, the timeline starts late. So the station time of
sample 0 is taken from the counter clock, t(c) = T_REF + (c - C_REF) * 1.2 s, and the centre is
t(first_counter) minus the AM recording's station time of sample 0 (score_capture.station_t0).
T_REF was fitted before amendment 2 as the midpoint of the interval allowed by nine development
recordings (session M seg01/02/04/05/06, session 1's four JL1EDU segments): each bounds t(first_counter)
between its recording start - 1.2 s and its end + 1.2 s minus the timeline length. The intersection
is 0.87 s wide, so the clock error is far inside score_capture's +-30 s search.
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


def centre(keyed, am_timing):
    first = json.loads((Path(keyed)/'report.json').read_text())['first_counter']
    return round(T_REF + (first - C_REF)*GROUP_S - station_t0(am_timing), 3)


if __name__ == '__main__':
    print(centre(sys.argv[1], sys.argv[2]))
