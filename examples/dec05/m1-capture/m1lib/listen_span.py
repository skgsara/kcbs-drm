"""The span of a programme and the origin rule of LISTEN-SESSION-SPEC 4.1 and 7.1 step 2 (arithmetic only: no decoder, no audio).

A span is (block, frequency, programme): c_start = max(c_lo - 25, first counter of the block), c_stop = min(c_hi + 5, last counter of
the block, 5 + the largest c0 + 7 over the chosen and pool windows of the programme). c_origin = the first counter at or after
c_start that has an ADMITTED unit (a row of units_<kHz>.npz with held true): the stream of every arm, every index of the span and
the cut offset start there (origin rule, normative; FC16). The counters c_start .. c_origin - 1 are NOT written and NOT padded back.
All slot indices are counted from c_origin: slot 0 = word 0 of phase 0 of counter c_origin; a window is cut at
(c0 - c_origin) * 38400 samples; the E tick of unit (c, p) is 3 * (c - c_origin) + p; the FLOOR(S) draw of the window with index
flo_index is default_rng([SEED, 41, flo_index]).random(n), n = the number of slots of the decoded span counted from c_origin
up to the window end (c0 + 7).

These functions decide nothing about audio; the render phase uses them, and test UT21 compares them with an implementation that pads
back to c_start (which the spec rejects). Importing this module has no side effects.
"""
from dataclasses import dataclass

import numpy as np

from . import listen_constants as K


@dataclass(frozen=True)
class Span:
    """c_start, c_stop: the counter bounds of 7.1 step 2; c_origin: the first counter at or after c_start with an admitted unit;
    c_last: the last counter at or before c_stop with an admitted unit (the end of the transport; the timeline writes lost frames
    for counters in between); span_groups = c_last - c_origin + 1 (the groups of the decoded stream)."""
    c_start: int
    c_stop: int
    c_origin: int
    c_last: int

    @property
    def span_groups(self):
        return self.c_last - self.c_origin + 1

    @property
    def leading_groups_without_unit(self):
        """c_origin - c_start: the counters at the start of the span that have no admitted unit (not written, not padded)."""
        return self.c_origin - self.c_start


def span_bounds(c_lo, c_hi, window_c0s, first_counter, last_counter):
    """(c_start, c_stop) of 7.1 step 2. window_c0s: the c0 of the chosen and the pool windows of the programme (non-empty);
    first_counter and last_counter: the first and the last counter of the block of groups_<kHz>.csv."""
    c0s = list(window_c0s)
    if not c0s:
        raise ValueError('a span needs at least one chosen or pool window')
    c_start = max(int(c_lo) - K.SPAN_LEAD, int(first_counter))
    c_stop = min(int(c_hi) + K.SPAN_TAIL, int(last_counter), K.SPAN_TAIL + max(int(c) for c in c0s) + K.WG - 1)
    return c_start, c_stop


def make_span(c_lo, c_hi, window_c0s, first_counter, last_counter, admitted_counters):
    """The Span of a programme. admitted_counters: the counters that have at least one admitted unit (any order); the origin rule
    reads exactly these. Returns None when no counter in [c_start, c_stop] has an admitted unit."""
    c_start, c_stop = span_bounds(c_lo, c_hi, window_c0s, first_counter, last_counter)
    ac = np.unique(np.asarray(admitted_counters, np.int64))
    inside = ac[(ac >= c_start) & (ac <= c_stop)]
    if inside.size == 0:
        return None
    return Span(c_start, c_stop, int(inside[0]), int(inside[-1]))


def cut_start_sample(span, c0):
    """First sample of the window c0 in the decoded span array of every arm: (c0 - c_origin) * 38,400."""
    if c0 < span.c_origin:
        raise ValueError('window start %d before the origin %d (c_origin <= c0 for every window)' % (c0, span.c_origin))
    return (int(c0) - span.c_origin) * K.SAMPLES_PER_GROUP


def cut_range(span, c0):
    """[start, stop) samples of the excerpt (8 groups, 307,200 samples) in the span arrays."""
    a = cut_start_sample(span, c0)
    return a, a + K.SAMPLES_PER_EXCERPT


def slot_index(span, counter, word):
    """Slot index of word `word` (0..59) of group `counter`, counted from c_origin."""
    return (int(counter) - span.c_origin) * K.SLOTS_PER_GROUP + int(word)


def e_tick(span, counter, phase):
    """The tick of the unit (counter, phase) for the E call: 3 * (c - c_origin) + p (4.2, arm E)."""
    return 3 * (int(counter) - span.c_origin) + int(phase)


def floor_n_slots(span, c0):
    """n of the FLOOR(S) draw: the slots of the span decoded from c_origin to the window end (c0 + 7)."""
    return (int(c0) + K.WG - span.c_origin) * K.SLOTS_PER_GROUP


def floor_draw(flo_index, n):
    """default_rng([SEED, 41, flo_index]).random(n): slot i of the draw is slot i of the stream (prefix property: random(n)[:m]
    equals random(m)); a kept slot is kept iff its draw is >= Q_S = 0.80."""
    return np.random.default_rng([K.SEED, K.FLOOR_S_TAG, int(flo_index)]).random(int(n))


def floor_keep(flo_index, keep_s):
    """keep_F = keep_S & (draw >= Q_S) over the slots of keep_S (a bool array counted from c_origin up to the window end)."""
    keep_s = np.asarray(keep_s, bool)
    return keep_s & (floor_draw(flo_index, keep_s.shape[0]) >= K.Q_S)
