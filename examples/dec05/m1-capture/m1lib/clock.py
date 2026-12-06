"""Counter clock, analysis windows (edge windows included) and the sample-to-unix-ns clock maps.

ANALYSIS-SPEC sections: 0.2 and 0.3 (constants, integer arithmetic), 1.4 (windows, edge windows, the last-window
S7 tail), 1.5 (clock maps K1 csv, K2 receipt-linear, K3 stamp), 4.2 (covered(c)).

Arithmetic. Every timestamp is a Python int count of nanoseconds. numpy int64 is NOT safe for the K2 product
(sample - first_sample) * (last_ns - first_ns) (6.9e19 for a 1200 s cell, limit 9.2e18); the scalar maps use Python ints
and the vectorised maps split the product (see MapK2.map_many) so that no intermediate leaves the int64 range.

Importing this module has no side effects (mode_mix is imported lazily, only by the label helpers)."""
import calendar
import csv
import datetime as dt
import importlib.util
import re
from bisect import bisect_right
from collections import namedtuple
from pathlib import Path

import numpy as np

from m1lib.constants import (
    ANCHOR_SAMPLES, BREAK_NS, C_REF, COUNTERS_PER_WINDOW, COVER_LEAD_NS, COVER_TAIL_NS, GROUP_MS, MEDIAN_HALF_SAMPLES,
    PHASE_MS, SAMPLE_RATE_HZ, T_REF_MS, W_MS)

NS_PER_S = 1000000000
_UTC_RE = re.compile(r'^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z$')
_STAMP_RE = re.compile(r'^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z$')


# ------------------------------------------------------------------------------------------------ counter clock

def counter_time_ms(c):
    """T(c) in integer ms: T_REF_MS + 1200 * (c - C_REF)."""
    return T_REF_MS + GROUP_MS * (int(c) - C_REF)


def counter_time_ns(c):
    """T(c) in integer ns."""
    return counter_time_ms(c) * 1000000


def unit_air_ns(c, p):
    """Frame start of the unit (c, p) on air: (T(c) + 400 p) ms, in ns."""
    return (counter_time_ms(c) + PHASE_MS * int(p)) * 1000000


def window_index(c):
    """Window of a group: floor(T(c) / W_MS) (Python floor division; no receiver timestamp, Kd or clock map enters)."""
    return counter_time_ms(c) // W_MS


def window_start_ms(w):
    return int(w) * W_MS


def _ceil_div(a, b):
    return -((-a) // b)


def window_counters(w):
    """The 250 counters of window index w: c = ceil((w*300000 - T_REF_MS)/1200) + C_REF + (0..249)."""
    first = _ceil_div(int(w) * W_MS - T_REF_MS, GROUP_MS) + C_REF
    return range(first, first + COUNTERS_PER_WINDOW)


def utc_to_ms(text):
    """'YYYY-MM-DDTHH:MM:SSZ' -> epoch ms (integer, no wall clock involved)."""
    m = _UTC_RE.match(text)
    if m is None:
        raise ValueError(f'not a UTC time of the form YYYY-MM-DDTHH:MM:SSZ: {text!r}')
    y, mo, d, h, mi, s = (int(g) for g in m.groups())
    return calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0)) * 1000


def stamp_to_ns(stamp):
    """File-name stamp 'YYYYMMDDTHHMMSSZ' -> epoch ns (resolution 1 s)."""
    m = _STAMP_RE.match(stamp)
    if m is None:
        raise ValueError(f'not a stamp of the form YYYYMMDDTHHMMSSZ: {stamp!r}')
    y, mo, d, h, mi, s = (int(g) for g in m.groups())
    return calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0)) * NS_PER_S


# ------------------------------------------------------------------------------------------------ windows

Window = namedtuple('Window', 'index start_ms end_ms edge')


def block_windows(b0_ms, b1_ms):
    """All 300 s windows that intersect the block span [B0, B1), ascending. A window wholly inside the span is a normal
    window; a window only partly inside is an EDGE window (edge=True): labelled and shown in the per-window table, excluded
    from every class, programme and total row (1.4, pending decision A12). B0 and B1 come from the committed manifest only."""
    b0_ms, b1_ms = int(b0_ms), int(b1_ms)
    if not b0_ms < b1_ms:
        raise ValueError('block span must satisfy B0 < B1')
    out = []
    for w in range(b0_ms // W_MS, (b1_ms - 1) // W_MS + 1):
        start, end = w * W_MS, (w + 1) * W_MS
        out.append(Window(w, start, end, start < b0_ms or end > b1_ms))
    return out


def non_edge(windows):
    return [w for w in windows if not w.edge]


def block_counters(windows):
    """Every counter on air of the given windows, ascending (all 250 per window, edge windows included: groups.csv rows)."""
    out = []
    for w in windows:
        out.extend(window_counters(w.index))
    return out


# ------------------------------------------------------------------------------------------------ clock maps

class ClockMapError(ValueError):
    """The clock map cannot be built from the given inputs (the cell then has no usable map)."""


def read_timing_csv(path):
    """Rows (sample_offset, sample_pairs, receiver_unix_ns or None) of a packet timing csv, in file order. An empty
    timestamp field gives None (such a row is not a timestamped packet)."""
    rows = []
    with open(path, newline='') as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if header is None or [h.strip() for h in header[:3]] != ['sample_offset', 'sample_pairs', 'receiver_unix_ns']:
            raise ClockMapError('timing csv header must be sample_offset,sample_pairs,receiver_unix_ns')
        for rec in reader:
            if not rec:
                continue
            ts = rec[2].strip() if len(rec) > 2 else ''
            rows.append((int(rec[0]), int(rec[1]), int(ts) if ts else None))
    return rows


def _nominal_ns(s):
    """s * 10^9 // 48000 (floor, Python ints)."""
    return (int(s) * NS_PER_S) // SAMPLE_RATE_HZ


def _levels(rows):
    """[(s_i, L_i)] of the timestamped packets in file order, L_i = t_i - (s_i * 10^9 // 48000)."""
    return [(s, t - _nominal_ns(s)) for s, _n, t in rows if t is not None]


def _split_segments(points):
    """Index ranges [lo, hi) of the SEGMENTS of consecutive timestamped packets: a BREAK lies between two consecutive
    timestamped packets when |L_i - L_{i-1}| > BREAK_NS (strictly greater)."""
    cuts = [0]
    for i in range(1, len(points)):
        if abs(points[i][1] - points[i - 1][1]) > BREAK_NS:
            cuts.append(i)
    cuts.append(len(points))
    return [(cuts[j], cuts[j + 1]) for j in range(len(cuts) - 1)]


def validate_timing_rows(rows, sample_pairs):
    """Check V4 of 1.2: rows contiguous (from sample 0), sum(sample_pairs) == the receipt's sample_pairs, at least 99 percent
    of rows timestamped, timestamps strictly increasing within a segment. Returns (ok, reasons)."""
    reasons = []
    if not rows:
        return False, ['no_rows']
    nxt = 0
    for s, n, _t in rows:
        if s != nxt:
            reasons.append('not_contiguous')
            break
        nxt = s + n
    if sum(n for _s, n, _t in rows) != int(sample_pairs):
        reasons.append('sum_sample_pairs_mismatch')
    stamped = sum(1 for _s, _n, t in rows if t is not None)
    if stamped * 100 < 99 * len(rows):
        reasons.append('timestamped_below_99_percent')
    pts = [(s, t) for s, _n, t in rows if t is not None]
    for lo, hi in _split_segments(_levels(rows)):
        if any(pts[i][1] <= pts[i - 1][1] for i in range(lo + 1, hi)):
            reasons.append('timestamps_not_increasing_in_segment')
            break
    return not reasons, reasons


class _Segment:
    __slots__ = ('a', 'b', 'xs', 'ls')

    def __init__(self, a, b, xs, ls):
        self.a, self.b, self.xs, self.ls = a, b, xs, ls

    def level(self, s):
        xs, ls = self.xs, self.ls
        if s <= xs[0]:
            return ls[0]
        if s >= xs[-1]:
            return ls[-1]
        k = bisect_right(xs, s) - 1
        return ls[k] + ((s - xs[k]) * (ls[k + 1] - ls[k])) // (xs[k + 1] - xs[k])


class MapK1:
    """Tier K1, csv map (1.5): edge-preserving level per segment, anchors every ANCHOR_SAMPLES, lower-median levels over a
    2 s window, linear interpolation between anchors, constant extrapolation outside them, segments tiling the wav."""
    tier = 'K1'
    usable_for_arrival = True

    def __init__(self, segments, sample_pairs, breaks):
        self.segments = segments
        self.sample_pairs = int(sample_pairs)
        self.breaks = breaks            # [(sample index of the first sample after the break, level step in ns)]
        self._starts = [seg.a for seg in segments]

    @classmethod
    def from_rows(cls, rows, sample_pairs):
        """rows: [(sample_offset, sample_pairs, ns or None)] in file order. No validation here (see validate_timing_rows);
        the segments tile [0, sample_pairs)."""
        pts = _levels(rows)
        if not pts:
            raise ClockMapError('no timestamped packet')
        sample_pairs = int(sample_pairs)
        ranges = _split_segments(pts)
        segments, breaks = [], []
        for j, (lo, hi) in enumerate(ranges):
            seg_pts = pts[lo:hi]
            s_arr = np.array([p[0] for p in seg_pts], dtype=np.int64)
            l_arr = np.array([p[1] for p in seg_pts], dtype=np.int64)
            f, e = seg_pts[0][0], seg_pts[-1][0]
            xs = [f]
            if e > f:
                k = f // ANCHOR_SAMPLES + 1
                while k * ANCHOR_SAMPLES < e:
                    xs.append(k * ANCHOR_SAMPLES)
                    k += 1
                xs.append(e)
            ls = [cls._anchor_level(s_arr, l_arr, x) for x in xs]
            a = 0 if j == 0 else seg_pts[0][0]
            b = sample_pairs if j == len(ranges) - 1 else pts[ranges[j + 1][0]][0]
            segments.append(_Segment(a, b, xs, ls))
            if j > 0:
                breaks.append((a, pts[lo][1] - pts[lo - 1][1]))
        return cls(segments, sample_pairs, breaks)

    @staticmethod
    def _anchor_level(s_arr, l_arr, x):
        lo = int(np.searchsorted(s_arr, x - MEDIAN_HALF_SAMPLES, side='left'))
        hi = int(np.searchsorted(s_arr, x + MEDIAN_HALF_SAMPLES, side='right'))
        if hi > lo:
            window = np.sort(l_arr[lo:hi])
            return int(window[(len(window) - 1) // 2])          # lower median
        j = int(np.searchsorted(s_arr, x, side='left'))         # the single nearest timestamped packet of the segment
        cands = [i for i in (j - 1, j) if 0 <= i < len(s_arr)]
        best = min(cands, key=lambda i: (abs(int(s_arr[i]) - x), int(s_arr[i])))
        return int(l_arr[best])

    def segment_index(self, s):
        s = int(s)
        if s < 0 or s > self.sample_pairs:
            raise ClockMapError(f'sample {s} outside the wav [0, {self.sample_pairs}]')
        return max(0, bisect_right(self._starts, s) - 1)

    def map(self, s):
        """Unix ns of sample index s (Python ints). s == sample_pairs belongs to the last segment."""
        seg = self.segments[self.segment_index(s)]
        return _nominal_ns(s) + seg.level(int(s))

    def map_many(self, samples):
        """Vectorised map of an int array (int64 safe: |level step between anchors| * 192000 stays far below 2**62, which is
        asserted; a larger step would fall back to Python ints)."""
        s = np.asarray(samples, dtype=np.int64)
        out = np.empty(len(s), dtype=np.int64)
        if len(s) == 0:
            return out
        if s.min() < 0 or s.max() > self.sample_pairs:
            raise ClockMapError('sample outside the wav')
        seg_idx = np.maximum(0, np.searchsorted(np.array(self._starts, dtype=np.int64), s, side='right') - 1)
        for j, seg in enumerate(self.segments):
            sel = np.flatnonzero(seg_idx == j)
            if len(sel) == 0:
                continue
            ss = s[sel]
            xs = np.array(seg.xs, dtype=np.int64)
            ls = np.array(seg.ls, dtype=np.int64)
            if len(xs) == 1:
                level = np.full(len(ss), ls[0], dtype=np.int64)
            else:
                dl = np.diff(ls)
                dx = np.diff(xs)
                if int(np.abs(dl).max(initial=0)) * max(int(dx.max()), self.sample_pairs) >= 2 ** 62:
                    out[sel] = [self.map(int(v)) for v in ss]
                    continue
                k = np.clip(np.searchsorted(xs, ss, side='right') - 1, 0, len(xs) - 2)
                level = ls[k] + ((ss - xs[k]) * dl[k]) // dx[k]
                level = np.where(ss <= xs[0], ls[0], np.where(ss >= xs[-1], ls[-1], level))
            out[sel] = (ss * NS_PER_S) // SAMPLE_RATE_HZ + level
        return out

    def spans(self):
        """[(M_j(a_j), M_j(b_j))] per segment; time between segments counts as unrecorded (covered(c) needs ONE segment)."""
        out = []
        for seg in self.segments:
            out.append((_nominal_ns(seg.a) + seg.level(seg.a), _nominal_ns(seg.b) + seg.level(seg.b)))
        return out

    def anchor_count(self):
        return sum(len(seg.xs) for seg in self.segments)


class MapK2:
    """Tier K2, receipt-linear map: M(s) = first_ns + ((s - first_s) * (last_ns - first_ns)) // (last_s - first_s)."""
    tier = 'K2'
    usable_for_arrival = True
    breaks = ()

    def __init__(self, first_s, first_ns, last_s, last_ns, sample_pairs):
        first_s, first_ns, last_s, last_ns = int(first_s), int(first_ns), int(last_s), int(last_ns)
        if last_s <= first_s:
            raise ClockMapError('receipt first and last timestamp samples must be increasing')
        self.first_s, self.first_ns, self.last_s, self.last_ns = first_s, first_ns, last_s, last_ns
        self.sample_pairs = int(sample_pairs)

    @classmethod
    def from_receipt(cls, receipt):
        """Valid only if receipt.max_abs_timestamp_jump_ns < BREAK_NS; otherwise the cell has no usable clock map (the
        caller flags clock_break_no_csv)."""
        jump = receipt.get('max_abs_timestamp_jump_ns')
        if jump is None or int(jump) >= BREAK_NS:
            raise ClockMapError('clock_break_no_csv')
        try:
            (fs, fns), (ls_, lns) = receipt['first_timestamp_sample_and_unix_ns'], receipt['last_timestamp_sample_and_unix_ns']
        except (KeyError, TypeError, ValueError) as exc:
            raise ClockMapError('receipt has no first/last timestamp pair') from exc
        return cls(fs, fns, ls_, lns, receipt['sample_pairs'])

    def map(self, s):
        return self.first_ns + ((int(s) - self.first_s) * (self.last_ns - self.first_ns)) // (self.last_s - self.first_s)

    def map_many(self, samples):
        """Exact and int64 safe: with D = last_ns - first_ns = q * S + r (S = last_s - first_s, 0 <= r < S) the floor of
        a * D / S equals a * q + (a * r) // S, and both products stay below 2**62 for cells of any realistic length."""
        a = np.asarray(samples, dtype=np.int64) - self.first_s
        big_d, big_s = self.last_ns - self.first_ns, self.last_s - self.first_s
        q, r = divmod(big_d, big_s)
        if int(np.abs(a).max(initial=0)) * max(abs(q), big_s) >= 2 ** 62:
            return np.array([self.map(int(v)) for v in np.asarray(samples)], dtype=np.int64)
        return self.first_ns + a * q + (a * r) // big_s

    def spans(self):
        return [(self.map(0), self.map(self.sample_pairs))]


class MapK3:
    """Tier K3 (no_receipt cell): span from the stamp in the file name (resolution 1 s) at the nominal rate and the wav
    length. Only arrival tier A3 is available (usable_for_arrival is False); the span still counts for covered(c)."""
    tier = 'K3'
    usable_for_arrival = False
    breaks = ()

    def __init__(self, start_ns, sample_pairs):
        self.start_ns = int(start_ns)
        self.sample_pairs = int(sample_pairs)

    def map(self, s):
        return self.start_ns + _nominal_ns(s)

    def map_many(self, samples):
        return self.start_ns + (np.asarray(samples, dtype=np.int64) * NS_PER_S) // SAMPLE_RATE_HZ

    def spans(self):
        return [(self.map(0), self.map(self.sample_pairs))]


ClockSelection = namedtuple('ClockSelection', 'clock flags v4')


def select_clock_map(*, receipt, rows, stamp, wav_sample_pairs):
    """The clock map of a cell in decreasing order of preference (1.5): K1 when the csv passes V4, else K2 when the receipt
    max jump is below BREAK_NS (a csv that fails V4 is flagged csv_unusable and the receipt-linear map is used), else no map
    (flag clock_break_no_csv: only arrival tier A3 applies); a cell without a usable receipt (V3) gets K3 from the stamp.
    rows is None when the csv is absent. Returns ClockSelection(clock or None, flags, v4 (ok, reasons) or None)."""
    flags = []
    if not receipt:
        flags.append('no_receipt')
        return ClockSelection(MapK3(stamp_to_ns(stamp), wav_sample_pairs), flags, None)
    v4 = None
    if rows is not None:
        v4 = validate_timing_rows(rows, receipt['sample_pairs'])
        if v4[0]:
            return ClockSelection(MapK1.from_rows(rows, receipt['sample_pairs']), flags, v4)
        flags.append('csv_unusable')
    try:
        return ClockSelection(MapK2.from_receipt(receipt), flags, v4)
    except ClockMapError as exc:
        flags.append('clock_break_no_csv' if str(exc) == 'clock_break_no_csv' else 'no_clock_points')
        return ClockSelection(None, flags, v4)


def clock_hull(clock):
    """(start_ns, end_ns): from the start of the first segment to the end of the last (2.5, implausible counters)."""
    spans = clock.spans()
    return spans[0][0], spans[-1][1]


# ------------------------------------------------------------------------------------------------ covered(c)

CoverageCell = namedtuple('CoverageCell', 'stem spans kd_ns')


def covered(c, cells):
    """covered(c) (4.2): there is a cell X whose clock-map span, ONE segment of it, satisfies
    M_X(0) <= T(c) + Kd_X - COVER_LEAD and T(c) + COVER_TAIL + Kd_X <= M_X(sample_pairs). Integer ns. cells: iterable of
    CoverageCell(stem, spans, kd_ns); a cell with no usable clock map has no span and covers nothing; a no_lock or
    cold_pass_failed cell is a recorded span and does count; an excluded cell (V1/V2 failure, truncated, check C1) is not
    passed at all."""
    t = counter_time_ns(c)
    for cell in cells:
        lo = t + cell.kd_ns - COVER_LEAD_NS
        hi = t + COVER_TAIL_NS + cell.kd_ns
        for a, b in cell.spans:
            if a <= lo and hi <= b:
                return True
    return False


def covered_mask(counters, cells):
    """covered() for an array of counters (bool array); exact integer comparisons."""
    t = (T_REF_MS + GROUP_MS * (np.asarray(counters, dtype=np.int64) - C_REF)) * 1000000
    out = np.zeros(len(t), dtype=bool)
    for cell in cells:
        for a, b in cell.spans:
            out |= (a <= t + (cell.kd_ns - COVER_LEAD_NS)) & (t + (COVER_TAIL_NS + cell.kd_ns) <= b)
    return out


# ------------------------------------------------------------------------------------------------ labels, programmes

_MODE_MIX = None


def _mode_mix():
    """mode_mix.py of this directory, imported unchanged (never re-implemented), loaded on first use."""
    global _MODE_MIX
    if _MODE_MIX is None:
        path = Path(__file__).resolve().parents[1] / 'mode_mix.py'
        spec = importlib.util.spec_from_file_location('m1_mode_mix', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MODE_MIX = mod
    return _MODE_MIX


def label_rows(units, windows):
    """One mode_mix row per window of the block (edge windows included), ascending, each with edge=True/False.

    units: {(counter, phase): du (716 uint8)}, the merged_any units (conflict-dropped units excluded) of the frequency.
    The rows come from mode_mix.windows() unchanged; a window with no units gets words 0 and the label too-few-words
    (4.5(a)). A window that is not a window of the block carries no row (its units are counted in the second return value,
    never labelled)."""
    mm = _mode_mix()
    by_epoch = {r['start_epoch']: r for r in mm.windows(units, W_MS // 1000)}
    rows = []
    for w in windows:
        epoch = w.start_ms // 1000
        row = by_epoch.get(epoch)
        if row is None:
            row = dict(start_epoch=epoch, start_utc=_utc_text(epoch), words=0, acelp=0, hq=0, tcx20=0, other=0,
                       transform_share=None, tcx_share_of_transform=None, hq_share_of_transform=None,
                       hidden_music_words=0, label=mm.label(0, 0, 0, 0))
        else:
            row = dict(row)
        row['edge'] = bool(w.edge)
        rows.append(row)
    block_epochs = {w.start_ms // 1000 for w in windows}
    outside = sum(1 for e in by_epoch if e not in block_epochs)
    return rows, outside


def _utc_text(epoch):
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def programmes_non_edge(rows):
    """mode_mix.programmes() on the rows AFTER the edge windows have been removed from the list (1.4, 4.5(a)): an edge
    window can neither start, extend nor end a programme. Returns the programmes of the unchanged mode_mix."""
    mm = _mode_mix()
    kept = [r for r in rows if not r.get('edge')]
    return mm.programmes(kept, W_MS // 1000)
