"""Word accounting of ANALYSIS-SPEC 4.3 and the class-mix bias rule of 4.6.

A group has 60 words: word w = 20 p + j (phase p, j = 0..19 inside the unit), role(w) = w mod 4 = j mod 4, the clear mode
byte at MODE_POSITIONS[j] of unit p. The class of a word is mode_mix.classify (ACELP 0x50-0x9F, HQ 0xF8-0xFB, TCX20 0xFC-0xFF,
everything else other), imported unchanged through m1lib.clock (never re-implemented). Class order everywhere: [ACELP, HQ,
TCX20, other]. A unit that is held exists for all 20 of its words, whatever the status of its group.

Per window (summable across windows), class k (WordTally):
  Wrx[k]     words of class k in S1 and S2 groups
  Wkeyed[k]  ... in S1 groups
  R0[k]      role-0 words in S1 groups (15 per S1 group)         R1[k]  role-1 words in S1 groups
  R1_8[k]    role-1 words in S1_m8 (M8-usable) groups             R23[k] role-2 and role-3 words in S1 groups (30 per group)
  R23_8[k]   role-2 and role-3 words in S1_m8 groups
  E3 = R1[TCX20], E3_8 = R1_8[TCX20]
  Waf[k]     words in S2 groups whose top candidate failed the audit (choice = -1)
  Wmf[k]     words in S2 groups with choice = 0 and margin5 < 5.0
  Wresc[k]   words in rescue groups (a subset of Waf[k]; reported, never keyed)
  Wlate[k]   words in S3 and S4 groups;  Wpart[k]  words in held units of S5 groups
  Wany[k] = Wrx[k] + Wlate[k] + Wpart[k]
  other_e8_f7  words of class other with a mode byte in 0xE8-0xF7 in S1 and S2 groups (a diagnostic; mode_mix.classify puts
               them in other, frame_policy.mode_class in HQ/TCX20, contract C-6; the two definitions are not merged)

The imputed per-class airtime figure N1_hat_k (4.6) and its single reliability rule live here too: N1_hat_k = sum over windows
of Wrx[k] / sum over windows of 15000 s_k(w) with s_k(w) = Wany[k](w) / sum_j Wany[j](w); b_k = s_k(words of S1 and S2 groups)
- s_k(held words of S5 groups) over the row; reliable = true only if Wrx[k] >= BIAS_MIN_WORDS (500) and abs(b_k) <= 0.05.
The arithmetic is exact (fractions), so the result does not depend on the order of the windows.

Importing this module has no side effects (mode_mix is loaded on first use)."""
from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np

from m1lib import clock as clk

CLASS_NAMES = ('ACELP', 'HQ', 'TCX20', 'other')
N_CLASSES = 4
N_ROLES = 4
WORDS_PER_UNIT = 20
WORDS_PER_GROUP = 60
UNITS_PER_GROUP = 3
BIAS_MIN_WORDS = 500                 # 0.2: least Wrx of a class for which b_k is tested (below it: few_words)
BIAS_MAX = Fraction(5, 100)          # 4.6: |b_k| <= 0.05
E8_LO, E8_HI = 0xE8, 0xF7            # the other_e8_f7 mode range
OTHER = 3
TCX20 = 2

STATUSES = ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')


def _mm():
    return clk._mode_mix()


# ----------------------------------------------------------------------------------------------------------------
# the words of one unit
# ----------------------------------------------------------------------------------------------------------------
def _unit_array(du):
    """A 716-byte unit (bytes, bytearray or a uint8 array) as a uint8 array; any other length is a ValueError."""
    if isinstance(du, (bytes, bytearray, memoryview)):
        arr = np.frombuffer(bytes(du), dtype=np.uint8)
    else:
        arr = np.asarray(du, dtype=np.uint8)
    if arr.shape != (716,):
        raise ValueError('a data unit has 716 bytes, got shape %r' % (arr.shape,))
    return arr


def unit_matrix(du):
    """(4, 4) int64 [role][class] of the 20 words of one 716-byte unit: the class of the clear mode byte at
    MODE_POSITIONS[j], the role j mod 4."""
    mm = _mm()
    arr = _unit_array(du)
    cls = mm.classify(arr[mm.POS])
    out = np.zeros((N_ROLES, N_CLASSES), dtype=np.int64)
    for r in range(N_ROLES):
        out[r] = np.bincount(cls[mm.ROLE == r], minlength=N_CLASSES)
    return out


def unit_e8f7(du):
    """The words of one unit of class other whose mode byte lies in 0xE8-0xF7."""
    mm = _mm()
    arr = _unit_array(du)
    modes = arr[mm.POS]
    cls = mm.classify(modes)
    return int(((cls == OTHER) & (modes >= E8_LO) & (modes <= E8_HI)).sum())


def units_matrix(dus):
    """(4, 4) int64 [role][class] summed over the given units (one group: up to three)."""
    out = np.zeros((N_ROLES, N_CLASSES), dtype=np.int64)
    for du in dus:
        out += unit_matrix(du)
    return out


# ----------------------------------------------------------------------------------------------------------------
# the tally of a set of groups (a window, a row)
# ----------------------------------------------------------------------------------------------------------------
_VECTORS = ('Wrx', 'Wkeyed', 'R0', 'R1', 'R1_8', 'R23', 'R23_8', 'Waf', 'Wmf', 'Wresc', 'Wlate', 'Wpart')


def _zeros():
    return np.zeros(N_CLASSES, dtype=np.int64)


@dataclass
class WordTally:
    """The per-class word counts of 4.3 over a set of groups. Summable (__add__). E3 and E3_8 are R1[TCX20] and
    R1_8[TCX20]; Wany is Wrx + Wlate + Wpart."""
    Wrx: np.ndarray = field(default_factory=_zeros)
    Wkeyed: np.ndarray = field(default_factory=_zeros)
    R0: np.ndarray = field(default_factory=_zeros)
    R1: np.ndarray = field(default_factory=_zeros)
    R1_8: np.ndarray = field(default_factory=_zeros)
    R23: np.ndarray = field(default_factory=_zeros)
    R23_8: np.ndarray = field(default_factory=_zeros)
    Waf: np.ndarray = field(default_factory=_zeros)
    Wmf: np.ndarray = field(default_factory=_zeros)
    Wresc: np.ndarray = field(default_factory=_zeros)
    Wlate: np.ndarray = field(default_factory=_zeros)
    Wpart: np.ndarray = field(default_factory=_zeros)
    other_e8_f7: int = 0

    @property
    def E3(self):
        return int(self.R1[TCX20])

    @property
    def E3_8(self):
        return int(self.R1_8[TCX20])

    @property
    def Wany(self):
        return self.Wrx + self.Wlate + self.Wpart

    def add(self, status, stratum, s2_kind, rescue, matrix, e8f7=0):
        """Add one group: status S1..S7, stratum (S1: 'm8hi' | 'idle' | 'm8lo'), s2_kind (S2: 'audit_fail' |
        'margin_fail'), rescue (0/1), matrix (4, 4) [role][class] of the units the group contributes (the three merged units of an
        S1..S4 group, the held units of an S5 group, nothing for S6 and S7), e8f7 the other_e8_f7 words of those units."""
        m = np.asarray(matrix, dtype=np.int64)
        if m.shape != (N_ROLES, N_CLASSES):
            raise ValueError('word matrix must be 4 x 4, got %r' % (m.shape,))
        if status not in STATUSES:
            raise ValueError('unknown status %r' % (status,))
        total = m.sum(axis=0)
        if status in ('S1', 'S2'):
            self.Wrx += total
            self.other_e8_f7 += int(e8f7)
        if status == 'S1':
            if stratum not in ('m8hi', 'idle', 'm8lo'):
                raise ValueError('an S1 group needs a stratum, got %r' % (stratum,))
            self.Wkeyed += total
            self.R0 += m[0]
            self.R1 += m[1]
            self.R23 += m[2] + m[3]
            if stratum in ('m8hi', 'idle'):               # M8-usable: M8HI plus idle
                self.R1_8 += m[1]
                self.R23_8 += m[2] + m[3]
        elif status == 'S2':
            if s2_kind == 'audit_fail':
                self.Waf += total
                if rescue:
                    self.Wresc += total
            elif s2_kind == 'margin_fail':
                if rescue:
                    raise ValueError('a rescue group is an audit failure (choice -1), not a margin failure')
                self.Wmf += total
            else:
                raise ValueError('an S2 group needs s2_kind audit_fail or margin_fail, got %r' % (s2_kind,))
        elif status in ('S3', 'S4'):
            self.Wlate += total
        elif status == 'S5':
            self.Wpart += total

    def __add__(self, other):
        out = WordTally()
        for name in _VECTORS:
            setattr(out, name, getattr(self, name) + getattr(other, name))
        out.other_e8_f7 = self.other_e8_f7 + other.other_e8_f7
        return out

    def as_lists(self):
        """{name: [4 ints]} of the class vectors, plus E3, E3_8, other_e8_f7 as ints (the 'words' member of a coverage row)."""
        out = {name: [int(v) for v in getattr(self, name)] for name in _VECTORS + ('Wany',)}
        out['E3'] = self.E3
        out['E3_8'] = self.E3_8
        out['other_e8_f7'] = int(self.other_e8_f7)
        return out


def sum_tallies(tallies):
    out = WordTally()
    for t in tallies:
        out = out + t
    return out


# ----------------------------------------------------------------------------------------------------------------
# the identities of 4.3 (T9)
# ----------------------------------------------------------------------------------------------------------------
def identity_violations(t, counts, held_units_s5):
    """The identities of 4.3 for a tally t over a set of groups. counts: {'S1': n, 'S2': n, 'S3': n, 'S4': n, 'S1_m8': n}
    (the group counts of the same set), held_units_s5: the number of held units in its S5 groups. Returns a list of the
    names of the identities that do not hold (empty when all hold)."""
    s1, s2 = counts['S1'], counts['S2']
    s34 = counts['S3'] + counts['S4']
    s1m8 = counts['S1_m8']
    bad = []

    def chk(name, ok):
        if not bool(ok):
            bad.append(name)

    chk('sum_Wrx_60_S1_S2', t.Wrx.sum() == WORDS_PER_GROUP * (s1 + s2))
    chk('sum_Wkeyed_60_S1', t.Wkeyed.sum() == WORDS_PER_GROUP * s1)
    chk('Wrx_eq_Wkeyed_Waf_Wmf', np.array_equal(t.Wrx, t.Wkeyed + t.Waf + t.Wmf))
    chk('Wresc_le_Waf', np.all(t.Wresc <= t.Waf))
    chk('sum_R0_15_S1', t.R0.sum() == 15 * s1)
    chk('sum_R1_15_S1', t.R1.sum() == 15 * s1)
    chk('sum_R23_30_S1', t.R23.sum() == 30 * s1)
    chk('sum_R1_8_15_S1_m8', t.R1_8.sum() == 15 * s1m8)
    chk('sum_R23_8_30_S1_m8', t.R23_8.sum() == 30 * s1m8)
    chk('R1_8_le_R1', np.all(t.R1_8 <= t.R1))
    chk('R23_8_le_R23', np.all(t.R23_8 <= t.R23))
    chk('E3_8_le_E3', t.E3_8 <= t.E3)
    chk('Wkeyed_eq_R0_R1_R23', np.array_equal(t.Wkeyed, t.R0 + t.R1 + t.R23))
    chk('sum_Wlate_60_S3_S4', t.Wlate.sum() == WORDS_PER_GROUP * s34)
    chk('sum_Wpart_20_units_S5', t.Wpart.sum() == WORDS_PER_UNIT * held_units_s5)
    chk('R0_is_quarter_of_Wkeyed', 4 * t.R0.sum() == t.Wkeyed.sum())
    return bad


# ----------------------------------------------------------------------------------------------------------------
# N2 per word class, the imputed N1_hat and its reliability rule (4.4, 4.6)
# ----------------------------------------------------------------------------------------------------------------
def class_mix(vec):
    """s_k = vec[k] / sum(vec) as Fractions; None when the vector sums to zero."""
    tot = int(np.asarray(vec).sum())
    if tot == 0:
        return None
    return [Fraction(int(v), tot) for v in vec]


def bias(t):
    """b_k = s_k(words of S1 and S2 groups) - s_k(held words of S5 groups), for every class, as Fractions; None for every
    class when one of the two mixes does not exist (no received words, or no held words in an S5 group)."""
    rx, part = class_mix(t.Wrx), class_mix(t.Wpart)
    if rx is None or part is None:
        return [None] * N_CLASSES
    return [rx[k] - part[k] for k in range(N_CLASSES)]


def imputed_airtime_words(window_tallies, counters_per_window):
    """sum over windows of 60 * counters_per_window * s_k(w) per class, exact Fractions (a window in which nothing was
    delivered has no class mix and contributes nothing)."""
    airtime = WORDS_PER_GROUP * int(counters_per_window)
    out = [Fraction(0)] * N_CLASSES
    for t in window_tallies:
        mix = class_mix(t.Wany)
        if mix is None:
            continue
        out = [out[k] + airtime * mix[k] for k in range(N_CLASSES)]
    return out


def n1_hat(window_tallies, counters_per_window):
    """The N1_hat entries of a row (4.6), class order [ACELP, HQ, TCX20, other]: {class, value, imputed: True, bias,
    reliable, reason}. value = Wrx[k] / imputed airtime words (None when that is zero); bias printed whenever it exists;
    reliable and reason by the one rule: Wrx[k] < BIAS_MIN_WORDS -> unreliable, few_words; else abs(b_k) > 0.05 -> unreliable,
    bias; else reliable. A class with enough words whose bias cannot be computed (the row has no held word in an S5 group)
    is unreliable with the reason bias_untestable (the spec does not say what to do there: spec_issues of step 4a)."""
    tallies = list(window_tallies)
    total = sum_tallies(tallies)
    imputed = imputed_airtime_words(tallies, counters_per_window)
    b = bias(total)
    out = []
    for k in range(N_CLASSES):
        value = None if imputed[k] == 0 else float(Fraction(int(total.Wrx[k])) / imputed[k])
        bk = b[k]
        if int(total.Wrx[k]) < BIAS_MIN_WORDS:
            reliable, reason = False, 'few_words'
        elif bk is None:
            reliable, reason = False, 'bias_untestable'
        elif abs(bk) <= BIAS_MAX:
            reliable, reason = True, None
        else:
            reliable, reason = False, 'bias'
        out.append({'class': CLASS_NAMES[k], 'value': value, 'imputed': True,
                    'bias': None if bk is None else float(bk), 'reliable': reliable, 'reason': reason})
    return out
