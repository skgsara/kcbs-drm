"""Per-group facts of one frequency-block as the excerpt selection reads them, and the window statistics of LISTEN-SESSION-SPEC
6.2 (eligible window), 6.3 (gap_words, fill_slots, fill_m8lo) and the per-excerpt counts of 6.7 that need replay output only.

GroupTable holds one row per counter of groups_<kHz>.csv (ascending counter): the status, the edge flag, the margin stratum of an
S1 group, mixed_rx, and the word counts of the ADMITTED units of the group (the rows of units_<kHz>.npz with held true; a group
with no admitted unit has all counts 0). The word counts are taken from the clear mode byte of every word (ANALYSIS-SPEC 4.3:
word w = 20 p + j, role = j mod 4, mode byte at MODE_POSITIONS[j] of unit p), classified by mode_mix.classify (imported unchanged
through m1lib.clock). The 0x50-0x9F class of 6.3 (ACELP or INACTIVE of frame_policy.mode_class) is tested on the byte range, the
test that function makes for those two classes; a test compares the two over all 256 byte values.

Everything is integer arithmetic. Nothing here reads a file, a key or audio; importing this module has no side effects.
"""
from dataclasses import dataclass, field, replace

import numpy as np

from . import listen_constants as K

STATUS_IDS = ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')
STATUS_CODE = {s: i + 1 for i, s in enumerate(STATUS_IDS)}

# margin strata of an S1 group (ANALYSIS-SPEC 4.2): 0 = not an S1 group
STRATUM_NONE, STRATUM_HI, STRATUM_IDLE, STRATUM_LO = 0, 1, 2, 3
STRATUM_NAMES = {0: None, 1: 'M8HI', 2: 'idle', 3: 'M8LO'}

ELIGIBLE_STATUS = (1, 2, 5)          # S1, S2, S5 (6.2 clause 2)

ACELP_LO, ACELP_HI = 0x50, 0xA0      # 0x50-0x9F: frame_policy classes acelp and inactive (6.3), ACELP of 6.7 eligible_slots
E8_LO, E8_HI = 0xE8, 0xF7            # other_e8_f7 (6.2 clause 6, contract C-6)


def _mode_mix():
    from . import clock as clk
    return clk._mode_mix()


def stratum_of(prov, margin8, accept_margin=5.0):
    """The stratum of a keyed (S1) group: idle iff prov == 'idle' (accepted without a margin; its own row, never merged into M8HI
    or M8LO), else M8HI iff margin8 >= ACCEPT_MARGIN tested on the float32 value as stored (4.999999523162842, the float32
    neighbour below 5.0, is M8LO; 5.0 is M8HI), else M8LO (2.1, 2.4)."""
    if prov == 'idle':
        return STRATUM_IDLE
    m = np.float32(margin8)
    if np.isnan(m):
        raise ValueError('margin8 is NaN')
    return STRATUM_HI if bool(m >= np.float32(accept_margin)) else STRATUM_LO


def unit_features(du):
    """Per-unit word counts from the clear mode bytes. du: (N, 716) uint8 admitted units. Returns a dict of (N,) int64 arrays:
    words (20 each), transform (HQ or TCX20 words by mode_mix.classify), r1/r2/r3 (words of role 1, 2, 3 whose mode byte is in
    0x50-0x9F) and e8f7 (words of class other with a mode byte in 0xE8-0xF7)."""
    mm = _mode_mix()
    du = np.asarray(du, dtype=np.uint8).reshape(-1, 716)
    modes = du[:, mm.POS]                                   # (N, 20): j = 0..19 of every unit
    cls = mm.classify(modes)
    acelp = (modes >= ACELP_LO) & (modes < ACELP_HI)
    role = np.asarray(mm.ROLE)
    out = {
        'words': np.full(du.shape[0], K.WORDS_PER_UNIT, np.int64),
        'transform': ((cls == 1) | (cls == 2)).sum(axis=1).astype(np.int64),
        'e8f7': ((cls == 3) & (modes >= E8_LO) & (modes <= E8_HI)).sum(axis=1).astype(np.int64),
    }
    for r in (1, 2, 3):
        out['r%d' % r] = acelp[:, role == r].sum(axis=1).astype(np.int64)
    return out


@dataclass
class GroupTable:
    """One row per counter, ascending. status: int8 1..7 (S1..S7); edge: bool; stratum: int8 (0 for a group that is not S1);
    mixed_rx: bool; adm_units: admitted units (0..3); words, transform, r1, r2, r3, e8f7: word counts over the admitted units
    (see unit_features); contiguous: True iff the counters are consecutive."""
    counters: np.ndarray
    status: np.ndarray
    edge: np.ndarray
    stratum: np.ndarray
    mixed_rx: np.ndarray
    adm_units: np.ndarray
    words: np.ndarray
    transform: np.ndarray
    r1: np.ndarray
    r2: np.ndarray
    r3: np.ndarray
    e8f7: np.ndarray
    _cum: dict = field(default_factory=dict, repr=False)

    def __len__(self):
        return int(self.counters.shape[0])

    @classmethod
    def build(cls, counters, status, edge, stratum, mixed_rx, unit_counters=(), unit_du=None):
        """counters/status/edge/stratum/mixed_rx: arrays over the counters of groups_<kHz>.csv (ascending); status as codes 1..7;
        stratum the codes of STRATUM_* (only meaningful where status is S1; any other value is reset to 0); unit_counters and
        unit_du: the counter and the 716 bytes of every ADMITTED unit (rows of units_<kHz>.npz with held true), any order."""
        counters = np.asarray(counters, np.int64)
        n = counters.shape[0]
        if n and np.any(np.diff(counters) <= 0):
            raise ValueError('group counters must be strictly ascending')
        status = np.asarray(status, np.int8)
        if status.shape != (n,) or (n and (status.min() < 1 or status.max() > 7)):
            raise ValueError('status codes must be 1..7, one per counter')
        edge = np.asarray(edge, bool)
        stratum = np.asarray(stratum, np.int8).copy()
        mixed_rx = np.asarray(mixed_rx, bool)
        for name, a in (('edge', edge), ('stratum', stratum), ('mixed_rx', mixed_rx)):
            if a.shape != (n,):
                raise ValueError('%s must have one entry per counter' % name)
        stratum[status != 1] = STRATUM_NONE
        if np.any((status == 1) & (stratum == STRATUM_NONE)):
            raise ValueError('an S1 group has no margin stratum')
        feats = {k: np.zeros(n, np.int64) for k in ('adm_units', 'words', 'transform', 'r1', 'r2', 'r3', 'e8f7')}
        uc = np.asarray(unit_counters, np.int64).reshape(-1)
        if uc.size:
            pos = np.searchsorted(counters, uc)
            ok = (pos < n) & (counters[np.minimum(pos, max(n - 1, 0))] == uc) if n else np.zeros(uc.shape, bool)
            if not ok.all():
                raise ValueError('admitted units of counters that have no group row: %s' % uc[~ok][:10].tolist())
            uf = unit_features(unit_du)
            if uf['words'].shape[0] != uc.shape[0]:
                raise ValueError('one 716-byte unit per unit counter')
            np.add.at(feats['adm_units'], pos, 1)
            for k in ('words', 'transform', 'r1', 'r2', 'r3', 'e8f7'):
                np.add.at(feats[k], pos, uf[k])
        return cls(counters, status, edge, stratum, mixed_rx, feats['adm_units'].astype(np.int8), feats['words'],
                   feats['transform'], feats['r1'], feats['r2'], feats['r3'], feats['e8f7'])

    # ------------------------------------------------------------------------------------------------ derived per-group columns
    def derived(self):
        """Per-group columns the window sums use (cached)."""
        if not self._cum:
            s = self.status
            usable = (self.stratum == STRATUM_HI) | (self.stratum == STRATUM_IDLE)
            s1 = s == 1
            cols = {
                'is_s1': s1, 'is_s2': s == 2, 'is_s5': s == 5,
                'ok_status': np.isin(s, ELIGIBLE_STATUS),
                'edge': self.edge,
                'adm5': np.where(s == 5, self.adm_units, 0).astype(np.int64),
                'words': self.words, 'transform': self.transform,
                'fill': np.where(s1 & usable, self.r1, 0),
                'fill_m8lo': np.where(s1 & (self.stratum == STRATUM_LO), self.r1, 0),
                'elig2': np.where(s1 & usable, self.r2, 0), 'elig3': np.where(s1 & usable, self.r3, 0),
                'e8f7': np.where((s == 1) | (s == 2), self.e8f7, 0),
                'padded': (self.adm_units == 0),
                'mixed': self.mixed_rx,
                's1_hi': s1 & (self.stratum == STRATUM_HI), 's1_idle': s1 & (self.stratum == STRATUM_IDLE),
                's1_lo': s1 & (self.stratum == STRATUM_LO),
            }
            for k, v in cols.items():
                self._cum[k] = np.concatenate([[0], np.cumsum(v.astype(np.int64))])
            self._cum['status'] = s
        return self._cum


@dataclass(frozen=True)
class Window:
    """One eligible window and its replay-only quantities (6.2, 6.3, 6.7). statuses: the 8 status digits as a string ('11212212'
    = S1 S1 S2 S1 S2 S2 S1 S2). rank: 0-based place in the programme's selectable list L_p, -1 before ranking."""
    c0: int
    statuses: str
    gap_words: int
    fill_slots: int
    fill_m8lo: int
    eligible_slots: tuple       # (role 2, role 3): ACELP-class slots in the M8-usable S1 groups of the 8
    padded_groups: int
    mixed_receiver: int
    other_e8_f7: int
    s1_m8hi: int
    s1_idle: int
    s1_m8lo: int
    transform_words: int
    words: int
    rank: int = -1


def eligible_windows(gt, c_lo, c_hi, wg=K.WG):
    """The eligible windows (6.2) of the counter span c_lo .. c_hi (stride 1), ascending c0: c_lo <= c0 and c0 + wg - 1 <= c_hi,
    all wg counters present in the table, and for the wg groups
      1. no group lies in an edge window;
      2. every group has status S1, S2 or S5;
      3. at most one group is S5;
      4. the first group c0 is S1;
      5. at least MIN_S1 groups are S1;
      6. (HQ + TCX20 words) / (all words) over the admitted units of the groups >= TR_MIN (exact integer test; no word: not eligible).
    Each Window carries gap_words = 60 n_S2 + 20 (admitted units of the S5 groups), fill_slots, fill_m8lo and the other counts."""
    n = len(gt)
    if n == 0 or c_hi - c_lo + 1 < wg:
        return []
    c0s = np.arange(int(c_lo), int(c_hi) - wg + 2, dtype=np.int64)
    pos = np.searchsorted(gt.counters, c0s)
    inside = pos + wg - 1 < n
    pos_c = np.minimum(pos, n - 1)
    last = np.minimum(pos + wg - 1, n - 1)
    present = inside & (gt.counters[pos_c] == c0s) & (gt.counters[last] - gt.counters[pos_c] == wg - 1)
    c0s, pos = c0s[present], pos[present]
    if c0s.size == 0:
        return []
    cum = gt.derived()

    def wsum(name):
        a = cum[name]
        return a[pos + wg] - a[pos]

    n_s1, n_s2, n_s5 = wsum('is_s1'), wsum('is_s2'), wsum('is_s5')
    ok = (wsum('edge') == 0) & (wsum('ok_status') == wg) & (n_s5 <= 1) & (gt.status[pos] == 1) & (n_s1 >= K.MIN_S1)
    words, transform = wsum('words'), wsum('transform')
    tr = K.TR_MIN_FRACTION
    ok &= (words > 0) & (transform * tr.denominator >= words * tr.numerator)
    gap = 60 * n_s2 + K.WORDS_PER_UNIT * wsum('adm5')
    out = []
    for i in np.flatnonzero(ok):
        p = int(pos[i])
        st = ''.join(str(int(x)) for x in gt.status[p:p + wg])
        out.append(Window(
            c0=int(c0s[i]), statuses=st, gap_words=int(gap[i]), fill_slots=int(wsum('fill')[i]),
            fill_m8lo=int(wsum('fill_m8lo')[i]), eligible_slots=(int(wsum('elig2')[i]), int(wsum('elig3')[i])),
            padded_groups=int(wsum('padded')[i]), mixed_receiver=int(wsum('mixed')[i]), other_e8_f7=int(wsum('e8f7')[i]),
            s1_m8hi=int(wsum('s1_hi')[i]), s1_idle=int(wsum('s1_idle')[i]), s1_m8lo=int(wsum('s1_lo')[i]),
            transform_words=int(transform[i]), words=int(words[i])))
    return out


def rank_key(w):
    """The sort tuple of 6.4, ascending: (0 if gap_words >= GAP_MIN and fill_slots >= FILL_MIN else 1,
    0 if gap_words >= GAP_MIN else 1, -gap_words, -fill_slots, c0)."""
    both = w.gap_words >= K.GAP_MIN and w.fill_slots >= K.FILL_MIN
    return (0 if both else 1, 0 if w.gap_words >= K.GAP_MIN else 1, -w.gap_words, -w.fill_slots, w.c0)


def selectable(eligible, min_sep=K.MIN_SEP):
    """The selectable list L_p of 6.4: the eligible windows sorted by rank_key, walked in that order, a window taken iff its c0
    differs by at least min_sep from the c0 of every window already taken. Returned in rank order, each with rank = its
    0-based position."""
    taken = []
    for w in sorted(eligible, key=rank_key):
        if all(abs(w.c0 - t.c0) >= min_sep for t in taken):
            taken.append(replace(w, rank=len(taken)))
    return taken
