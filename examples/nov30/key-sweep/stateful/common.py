"""Shared helpers for the stateful family (MT continuous stream, 48-bit LCG, wide time seeds).

Paths: code in examples/nov30/key-sweep/stateful/, binaries and outputs in work/key-sweep/stateful/.
"""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'work/key-sweep/stateful'
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(HERE.parent))
import match  # noqa: E402

MARCH = 'march16-idle'
UTC = dt.timezone.utc
KST = dt.timezone(dt.timedelta(hours=9))

# Capture start times from the capture names (November, minute resolution, KST) and from the March dump file names
# (dumps/hl5ntr.ddns.net_2026-03-16T19_49_43Z..., second resolution, UTC). Only the names are read.
CAPTURE_START = {
    '2026-11-25': dt.datetime(2026, 11, 25, 4, 48, tzinfo=KST),
    '2026-11-25_1246KST_merged': dt.datetime(2026, 11, 25, 12, 46, tzinfo=KST),
    '2026-11-25_2242KST_3205_hl5ntr': dt.datetime(2026, 11, 25, 22, 42, tzinfo=KST),
    '2026-11-26_0500KST_3205_hl5ntr': dt.datetime(2026, 11, 26, 5, 0, tzinfo=KST),
    '2026-11-26_0642KST_merged': dt.datetime(2026, 11, 26, 6, 42, tzinfo=KST),
    '2026-11-26_1008KST_merged': dt.datetime(2026, 11, 26, 10, 8, tzinfo=KST),
    MARCH: dt.datetime(2026, 3, 16, 19, 49, 43, tzinfo=UTC),
}


def unix_ms(t):
    return int(round(t.timestamp() * 1000))


def counter_epoch():
    """Counter-zero instant from the November captures: every capture gives the lower bound start - 1.2 s * c_first
    (the first verified key comes after the capture start). The bounds agree to 33 s; the largest is
    2025-03-28T03:59:27.6Z and the start minutes are truncated, so the epoch lies in [03:59:27.6, ~04:00:27].
    The nominal value used here is 2025-03-28T04:00:00Z (13:00 KST); every scan window is far wider than this
    uncertainty (and than the 5.4 min by which the March capture-start bound differs)."""
    z = match.load()
    names = list(z['capture_names'])
    bounds = {}
    for i, n in enumerate(names):
        if n in CAPTURE_START:
            c0 = int(z['counter'][z['capture'] == i].min())
            bounds[n] = unix_ms(CAPTURE_START[n]) - 1200 * c0
    nominal = unix_ms(dt.datetime(2025, 3, 28, 4, 0, 0, tzinfo=UTC))
    return nominal, bounds


EPOCH_MS, EPOCH_BOUNDS = counter_epoch()
NTP_OFFSET_MS = 2208988800 * 1000        # 1900-01-01 -> 1970-01-01
GPS_OFFSET_MS = -315964800 * 1000 + 18000  # 1980-01-06 epoch, GPS - UTC = 18 s (since 2017)


def group_unix_ms(counter):
    """Estimated UTC instant (Unix ms) of a group: integer arithmetic, 1200 ms per counter step."""
    return EPOCH_MS + 1200 * np.asarray(counter, np.int64)


ENCODINGS_MS = {  # Unix ms -> seed value in the encoding's own epoch, in ms
    'unix': lambda t: t,
    'ntp': lambda t: t + NTP_OFFSET_MS,
    'gps': lambda t: t + GPS_OFFSET_MS,
    'counter': lambda t: t - EPOCH_MS,
}


def corpus():
    z = match.load()
    names = list(z['capture_names'])
    z['names'] = names
    z['march'] = np.flatnonzero(z['capture'] == names.index(MARCH))
    return z


def march_rows(z=None):
    z = z or corpus()
    idx = z['march']
    order = np.argsort(z['counter'][idx])
    idx = idx[order]
    return z['counter'][idx].astype(np.int64), z['ks'][idx].astype(np.uint8), idx


REV8 = np.array([int(f'{b:08b}'[::-1], 2) for b in range(256)], np.uint8)


def dump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)))
    return p


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, check=True, **kw).stdout


def derangement(n, rng):
    while True:
        p = rng.permutation(n)
        if not (p == np.arange(n)).any():
            return p
