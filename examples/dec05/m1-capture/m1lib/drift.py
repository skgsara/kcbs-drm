"""Gate drift log of ANALYSIS-SPEC section 5 (reported, not gating): 14-bin margin histograms, the strong-margin share, the
audit/margin/idle counts, the by-label-class and by-word-class tables, the pre-registered flag rule F1/F2/F3 of 5.4 and the
drift_<kHz>.json of 6.2.

Base rows are the 300 s analysis windows (an aggregate is an exact sum of integer counts). Flags are evaluated on the DRIFT
WINDOWS (UTC clock hours wholly inside the block span; a partial hour is an edge row: shown, never flagged) and on the whole
block (the sum of the non-edge windows, as the total row of 4.1), per frequency. A row with fewer than N_MIN = 100 complete_in
groups is "insufficient": printed, nothing evaluated.

Types and special values (5.1): the margins are the float32 values solve_and_audit stores; the 5.0 test, the 20 test and the bin
index are made on that float32 value converted exactly to float64 (a Python float handed in is first rounded to float32, which is
what the solver stores). An idle-provenance group has the margin +inf: bin 13, counted in share20; JSON and csv write null for it
plus an idle flag of 1 (margin_cells), and no infinity or NaN is ever written to a JSON file (drift_json_text refuses it).

The module builds numbers from classified groups (m1lib.taxonomy), the key facts and the word accounts (m1lib.coverage); it solves
and audits nothing and changes no status, no number and no window set. Importing it has no side effects (scipy is imported when a
test is evaluated)."""
import datetime as dt
import math
from dataclasses import dataclass, field

import numpy as np

from m1lib import contract
from m1lib import coverage as cv
from m1lib import keys as keymod
from m1lib import taxonomy as tx
from m1lib import words as wd
from m1lib.constants import W_MS

# ----------------------------------------------------------------------------------------------------------------
# constants of 5.2 to 5.4 (the DEV reference values of 5.3 are fixed here and never updated)
# ----------------------------------------------------------------------------------------------------------------
BIN_EDGES = (1, 2, 3, 4, 5, 7.5, 10, 15, 20, 30, 40, 50, 60)
N_BINS = 14
IDLE_BIN = 13
FIRST_ACCEPT_BIN = 5                    # 5.0 is the edge BIN_EDGES[4]: bins 0-4 are the rejected margins, bins 5-13 the accepted
SHARE_MARGIN = 20.0                     # share(margin_all8 >= 20)
N_MIN = 100
P_FLAG = 0.001
P_REF_ACCEPT = 0.90
P_REF_SHARE20 = 0.25
REF_HIST5 = (19, 8, 8, 2, 9, 24, 19, 88, 75, 69, 32, 137, 60, 2)       # the causal dry-run margin_bytes0_11 histogram of 5.3
Q_DENOM = 559                           # 552 + 7: q_i = (REF_HIST5_i + 0.5) / 559
POOL_MIN_EXPECTED = 5
HIST_ENTRIES = 7                        # choice_hist: first passing candidate 0..5, then none (-1) last
HOUR_MS = 3600000
WINDOWS_PER_HOUR = HOUR_MS // W_MS
RULES = ('F1', 'F2', 'F3')

assert sum(REF_HIST5) + 7 == Q_DENOM and len(REF_HIST5) == N_BINS
_EDGES = np.asarray(BIN_EDGES, dtype=np.float64)


class DriftError(AssertionError):
    """A drift count contradicts an account of 4.3 or a key fact (a bug upstream: the run stops)."""


# ----------------------------------------------------------------------------------------------------------------
# margins: float32 values, bins, the idle +inf
# ----------------------------------------------------------------------------------------------------------------
def _margin64(x):
    """The exact float64 widening of the float32 margin. None is the empty field of an idle group (+inf). NaN is refused."""
    if x is None:
        return math.inf
    v = np.float32(x)
    if np.isnan(v):
        raise ValueError('a margin is NaN')
    return float(v)


def bin_index(x):
    """Bin 0..13 of a margin: np.searchsorted(E, value, side='right') on the float32 value widened to float64 (a value exactly on
    an edge goes to the bin above it; bin 0 is everything below 1 including negative values; +inf, the idle margin, is bin 13)."""
    return int(np.searchsorted(_EDGES, _margin64(x), side='right'))


def bin_indices(values):
    """bin_index of an array of float32 margins (+inf allowed), vectorised."""
    a = np.asarray(values, dtype=np.float32)
    if np.isnan(a).any():
        raise ValueError('a margin is NaN')
    return np.searchsorted(_EDGES, a.astype(np.float64), side='right')


def at_least_20(x):
    """margin >= 20 on the float32 value (an idle +inf counts as at or above 20)."""
    return _margin64(x) >= SHARE_MARGIN


def margin_cells(margin5, margin8, prov):
    """The JSON/csv spelling of the margins of one group (5.1): {'margin5', 'margin8', 'idle'} where an idle group (prov
    idle) gives None (JSON null, an empty csv field) for both margins and idle = 1, and any other group the float values and idle
    = 0. A non-idle group with a non-finite margin is refused. Floats are the exact float64 widening of the float32 value."""
    if prov not in tx.PROVENANCES:
        raise ValueError('provenance %r is not text or idle' % (prov,))
    if prov == 'idle':
        return {'margin5': None, 'margin8': None, 'idle': 1}
    out = {'idle': 0}
    for name, m in (('margin5', margin5), ('margin8', margin8)):
        v = _margin64(m)
        if not math.isfinite(v):
            raise ValueError('%s of a group with text provenance is not finite' % name)
        out[name] = v
    return out


def margin_csv_fields(margin5, margin8, prov):
    """The csv fields (margin5, margin8, idle) of one group: an idle group writes empty margin fields and idle 1 (the spelling of
    groups_<kHz>.csv, contract.margin_text); a text group writes repr(float(x)) of the float32 widening and idle 0."""
    cells = margin_cells(margin5, margin8, prov)
    return (contract.margin_text(margin5) if cells['idle'] == 0 else '',
            contract.margin_text(margin8) if cells['idle'] == 0 else '', str(cells['idle']))


# ----------------------------------------------------------------------------------------------------------------
# a row: exact integer counts, summable
# ----------------------------------------------------------------------------------------------------------------
def _z(n):
    return np.zeros(n, dtype=np.int64)


@dataclass
class DriftRow:
    """The integer counts of a set of complete_in groups (a window, an hour, a label class, the block). n = complete_in (S1 + S2),
    accepted = S1, hist5 / hist8 = the 14-bin histograms of margin_bytes0_11 / margin_all8 (idle in bin 13), share20 =
    #(margin_all8 >= 20), audit_fail = choice -1 (the top candidate failed), alt_pass = of those an alternative passes the isolated
    audit, rescue = alt passes with margin5 >= 5.0, margin_fail = choice 0 and not accepted, idle = idle provenance (its own count),
    prev_used = groups with prev context, S1_m8hi / S1_idle (4.2), choice_hist = the offline first passing candidate 0..5 then none.
    Wrx / Wkeyed / Waf / Wmf: the words of 4.3 by class [ACELP, HQ, TCX20, other]. windows = how many 300 s windows are summed."""
    windows: int = 0
    n: int = 0
    accepted: int = 0
    hist5: np.ndarray = field(default_factory=lambda: _z(N_BINS))
    hist8: np.ndarray = field(default_factory=lambda: _z(N_BINS))
    share20: int = 0
    audit_fail: int = 0
    alt_pass: int = 0
    rescue: int = 0
    margin_fail: int = 0
    idle: int = 0
    prev_used: int = 0
    mixed_receiver: int = 0
    S1_m8hi: int = 0
    S1_idle: int = 0
    choice_hist: np.ndarray = field(default_factory=lambda: _z(HIST_ENTRIES))
    Wrx: np.ndarray = field(default_factory=lambda: _z(wd.N_CLASSES))
    Wkeyed: np.ndarray = field(default_factory=lambda: _z(wd.N_CLASSES))
    Waf: np.ndarray = field(default_factory=lambda: _z(wd.N_CLASSES))
    Wmf: np.ndarray = field(default_factory=lambda: _z(wd.N_CLASSES))

    @property
    def S1_m8(self):
        return self.S1_m8hi + self.S1_idle

    def add_group(self, cls, f):
        """Count one complete_in group: cls the taxonomy.GroupClass (S1 or S2), f its tx.KeyFacts."""
        if cls.status not in ('S1', 'S2'):
            raise DriftError('counter %d has status %s, only complete_in groups (S1, S2) enter the drift log' % (cls.counter, cls.status))
        if f is None or int(f.counter) != int(cls.counter):
            raise DriftError('counter %d has no key facts of its own' % cls.counter)
        if (cls.status == 'S1') != bool(f.accepted):
            raise DriftError('counter %d: status %s contradicts accepted=%r' % (cls.counter, cls.status, f.accepted))
        if f.prev_used is None:
            raise DriftError('counter %d: prev_used is unknown, the drift log does not guess it' % cls.counter)
        self.n += 1
        self.accepted += int(f.accepted)
        self.hist5[bin_index(f.margin5)] += 1
        self.hist8[bin_index(f.margin8)] += 1
        self.share20 += int(at_least_20(f.margin8))
        if f.choice == -1:
            self.audit_fail += 1
            self.alt_pass += int(f.alt_choice >= 1)
            self.rescue += int(f.rescue)
        elif not f.accepted:
            self.margin_fail += 1
        self.idle += int(f.prov == 'idle')
        self.prev_used += int(bool(f.prev_used))
        self.mixed_receiver += int(bool(cls.mixed_rx))
        if f.accepted:
            self.S1_idle += int(f.prov == 'idle')
            self.S1_m8hi += int(f.prov != 'idle' and keymod.margin_passes(f.margin8))
        self.choice_hist[f.alt_choice if f.choice == -1 and 1 <= f.alt_choice <= 5 else (0 if f.choice == 0 else HIST_ENTRIES - 1)] += 1

    def __add__(self, other):
        out = DriftRow()
        for name in ('windows', 'n', 'accepted', 'share20', 'audit_fail', 'alt_pass', 'rescue', 'margin_fail', 'idle', 'prev_used',
                     'mixed_receiver', 'S1_m8hi', 'S1_idle'):
            setattr(out, name, getattr(self, name) + getattr(other, name))
        for name in ('hist5', 'hist8', 'choice_hist', 'Wrx', 'Wkeyed', 'Waf', 'Wmf'):
            setattr(out, name, getattr(self, name) + getattr(other, name))
        return out

    def check(self):
        """The identities every row satisfies (a violation is a bug, not data)."""
        bad = []
        if int(self.hist5.sum()) != self.n:
            bad.append('hist5_sum')
        if int(self.hist8.sum()) != self.n:
            bad.append('hist8_sum')
        if int(self.choice_hist.sum()) != self.n:
            bad.append('choice_hist_sum')
        if self.audit_fail + self.margin_fail + self.accepted != self.n:
            bad.append('accepted_audit_margin_partition')
        if self.rescue > self.alt_pass or self.alt_pass > self.audit_fail:
            bad.append('rescue_le_alt_pass_le_audit_fail')
        if int(self.hist5[:FIRST_ACCEPT_BIN].sum()) < self.margin_fail or int(self.hist5[FIRST_ACCEPT_BIN:].sum()) < self.accepted:
            bad.append('hist5_split')                    # every margin failure lies below 5.0 (bins 0-4), every accepted group at or above
        if self.S1_m8hi + self.S1_idle > self.accepted or self.idle > self.n or self.prev_used > self.n or self.share20 > self.n:
            bad.append('sub_counts_exceed_n')
        if any(int(self.Wrx[k]) != int(self.Wkeyed[k]) + int(self.Waf[k]) + int(self.Wmf[k]) for k in range(wd.N_CLASSES)):
            bad.append('Wrx_eq_Wkeyed_Waf_Wmf')
        if bad:
            raise DriftError('identities of a drift row violated: %s' % bad)
        return True


def sum_rows(rows):
    """The DriftRow that is the exact sum of the given rows."""
    out = DriftRow()
    for r in rows:
        out = out + r
    return out


def row_from_window(classes, facts, account):
    """The DriftRow of one window: classes = the taxonomy.GroupClass list of the window (all 250), facts = {counter: KeyFacts}
    (at least those of the complete_in groups), account = its coverage.WindowAccount (the words and the cross-check)."""
    r = DriftRow(windows=1)
    for cls in classes:
        if cls.status in ('S1', 'S2'):
            r.add_group(cls, facts.get(cls.counter))
    t = account.tally
    r.Wrx, r.Wkeyed, r.Waf, r.Wmf = (np.array(v, dtype=np.int64) for v in (t.Wrx, t.Wkeyed, t.Waf, t.Wmf))
    if (r.n, r.accepted) != (account.S['S1'] + account.S['S2'], account.S['S1']):
        raise DriftError('drift counts n=%d accepted=%d differ from the statuses %s' % (r.n, r.accepted, account.S))
    if (r.audit_fail, r.margin_fail, r.rescue, r.mixed_receiver, r.S1_m8hi, r.S1_idle) != (
            account.S2_audit_fail, account.S2_margin_fail, account.rescue, account.mixed_receiver, account.S1_m8hi, account.S1_idle):
        raise DriftError('drift sub-counts differ from the window account of 4.3')
    r.check()
    return r


# ----------------------------------------------------------------------------------------------------------------
# 5.4: the flag rule
# ----------------------------------------------------------------------------------------------------------------
def q_reference():
    """q_i = (REF_HIST5_i + 0.5) / 559, i = 0..13 (they sum to 1)."""
    return [(h + 0.5) / Q_DENOM for h in REF_HIST5]


def _binom_p(x, n, p):
    """Two-sided exact binomial p-value (scipy.stats.binomtest; its only method is the exact one)."""
    from scipy.stats import binomtest
    return float(binomtest(int(x), int(n), p).pvalue)


def _direction(num, den):
    """'low' when num < den, 'high' when num > den, None when equal."""
    return 'low' if num < den else 'high' if num > den else None


def eval_f1(x, n):
    """F1 accept rate: x ~ Bin(n, 0.90), flag iff p < 0.001 AND 2 * abs(10 x - 9 n) >= n (the integer form of
    |x/n - 0.90| >= 0.05). Returns {rule, flag, p, statistic = x / n, direction, floor_met}."""
    x, n = int(x), int(n)
    p = _binom_p(x, n, P_REF_ACCEPT)
    floor_met = 2 * abs(10 * x - 9 * n) >= n
    return {'rule': 'F1', 'flag': bool(p < P_FLAG and floor_met), 'p': p, 'statistic': x / n, 'direction': _direction(10 * x, 9 * n),
            'floor_met': bool(floor_met)}


def eval_f2(x, n):
    """F2 strong-margin share: x = #(margin_all8 >= 20) ~ Bin(n, 0.25), flag iff p < 0.001 AND 5 * abs(4 x - n) >= n (the
    integer form of |x/n - 0.25| >= 0.05)."""
    x, n = int(x), int(n)
    p = _binom_p(x, n, P_REF_SHARE20)
    floor_met = 5 * abs(4 * x - n) >= n
    return {'rule': 'F2', 'flag': bool(p < P_FLAG and floor_met), 'p': p, 'statistic': x / n, 'direction': _direction(4 * x, n),
            'floor_met': bool(floor_met)}


def pool_hist(hist5, n=None):
    """The fixed pooling of F3 on the expected counts e_i = n q_i: for i = 13 down to 1, if e_i < 5, bin i is merged into bin i - 1
    (expected and observed counts added, bin i becomes empty); afterwards, if more than one non-empty bin remains and e_0 < 5, bin
    0 is merged into the lowest non-empty bin above it. Returns (observed, expected, alive) lists of 14 (a merged bin has
    alive False and zero counts)."""
    obs = [int(v) for v in hist5]
    if len(obs) != N_BINS:
        raise ValueError('a margin histogram has %d bins' % N_BINS)
    n = sum(obs) if n is None else int(n)
    exp = [n * q for q in q_reference()]
    alive = [True] * N_BINS
    for i in range(N_BINS - 1, 0, -1):
        if exp[i] < POOL_MIN_EXPECTED:
            exp[i - 1] += exp[i]
            obs[i - 1] += obs[i]
            exp[i], obs[i], alive[i] = 0.0, 0, False
    if sum(alive) > 1 and exp[0] < POOL_MIN_EXPECTED:
        j = next(i for i in range(1, N_BINS) if alive[i])
        exp[j] += exp[0]
        obs[j] += obs[0]
        exp[0], obs[0], alive[0] = 0.0, 0, False
    return obs, exp, alive


def eval_f3(hist5):
    """F3 margin shape: Pearson chi-square of the 14-bin margin_bytes0_11 histogram against n q after the fixed pooling; df = non-empty
    bins - 1; df = 0 gives no test (flag False, p and statistic None); flag iff scipy.stats.chi2.sf(statistic, df) < 0.001."""
    n = int(sum(int(v) for v in hist5))
    obs, exp, alive = pool_hist(hist5, n)
    df = sum(alive) - 1
    if df == 0:
        return {'rule': 'F3', 'flag': False, 'p': None, 'statistic': None, 'df': 0, 'direction': None, 'tested': False}
    stat = 0.0
    for o, e, a in zip(obs, exp, alive):
        if a:
            stat += (o - e) * (o - e) / e
    from scipy.stats import chi2
    p = float(chi2.sf(stat, df))
    return {'rule': 'F3', 'flag': bool(p < P_FLAG), 'p': p, 'statistic': stat, 'df': df, 'direction': None, 'tested': True}


def evaluate_counts(n, accepted, share20, hist5):
    """The evaluation of a row (5.4): {'n', 'insufficient': True} when n < N_MIN (nothing is evaluated), else {'n', 'insufficient':
    False, 'F1', 'F2', 'F3'} with the test records of eval_f1, eval_f2, eval_f3."""
    n = int(n)
    if n < N_MIN:
        return {'n': n, 'insufficient': True}
    return {'n': n, 'insufficient': False, 'F1': eval_f1(accepted, n), 'F2': eval_f2(share20, n), 'F3': eval_f3(hist5)}


def evaluate_row(row):
    return evaluate_counts(row.n, row.accepted, row.share20, row.hist5)


def flag_lines(window, evaluation, frequency_khz=None):
    """The flag lines of one evaluated row: [{window, rule, statistic, p, direction, n}] (plus df for F3 and, when frequency_khz is
    given, frequency = the kHz of the frequency, 5.4: "window, frequency, statistic, p, direction") for every rule with flag True, in
    the order F1, F2, F3. window = start_utc of the drift window or 'block'. statistic = x / n for F1 and F2, the Pearson chi-square
    for F3; direction low / high for F1 and F2, None for F3. Without frequency_khz the lines carry no frequency (the frequency is then
    the one of the file the lines are written to, drift_<kHz>.json)."""
    if evaluation.get('insufficient'):
        return []
    out = []
    for rule in RULES:
        t = evaluation[rule]
        if t['flag']:
            line = {'window': window, 'rule': rule, 'statistic': t['statistic'], 'p': t['p'], 'direction': t['direction'],
                    'n': evaluation['n']}
            if 'df' in t:
                line['df'] = t['df']
            if frequency_khz is not None:
                line['frequency'] = int(frequency_khz)
            out.append(line)
    return out


# ----------------------------------------------------------------------------------------------------------------
# windows, hours, block, label classes
# ----------------------------------------------------------------------------------------------------------------
def utc_text(ms):
    """YYYY-MM-DDTHH:MM:SSZ of a whole-second millisecond time."""
    if ms % 1000:
        raise ValueError('not a whole second: %d ms' % ms)
    return dt.datetime.fromtimestamp(ms // 1000, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


@dataclass
class WindowDrift:
    window: object          # clock.Window
    label: str
    start_utc: str
    row: DriftRow


def window_drifts(block, facts, accounts, label_rows):
    """One WindowDrift per window of a taxonomy.ClassifiedBlock (edge windows included), ascending. label_rows: clock.label_rows (one per
    window, same order). facts: {counter: KeyFacts}; accounts: coverage.window_accounts(block)."""
    wins = list(block.windows)
    if len(label_rows) != len(wins):
        raise ValueError('%d label rows for %d windows' % (len(label_rows), len(wins)))
    out = []
    for w, lab in zip(wins, label_rows):
        if lab['start_epoch'] * 1000 != w.start_ms or bool(lab.get('edge')) != bool(w.edge):
            raise ValueError('label row %r does not belong to window %d' % (lab.get('start_utc'), w.index))
        out.append(WindowDrift(w, lab['label'], lab['start_utc'], row_from_window(block.by_window[w.index], facts, accounts[w.index])))
    return out


@dataclass
class HourDrift:
    start_ms: int
    start_utc: str
    edge: bool              # a partial hour: shown, never flagged
    labels: dict            # {label: number of windows}
    row: DriftRow


def hour_rows(wdrifts):
    """The drift windows: UTC clock hours [h * 3600 s, (h + 1) * 3600 s), each the exact sum of the window rows of the block that fall
    in it. An hour is whole (edge False) iff all of its 12 windows are windows of the block and none is an edge window, i.e. the hour
    lies wholly inside the block span; every other hour that holds at least one window is an edge row (its sum includes its edge
    windows' groups). Ascending."""
    by_hour = {}
    for wd_ in wdrifts:
        by_hour.setdefault(wd_.window.start_ms // HOUR_MS, []).append(wd_)
    out = []
    for h in sorted(by_hour):
        members = by_hour[h]
        whole = len(members) == WINDOWS_PER_HOUR and not any(m.window.edge for m in members)
        labels = {}
        for m in members:
            labels[m.label] = labels.get(m.label, 0) + 1
        out.append(HourDrift(h * HOUR_MS, utc_text(h * HOUR_MS), not whole, labels, sum_rows([m.row for m in members])))
    return out


def block_row(wdrifts):
    """The whole-block row: the sum of the NON-EDGE windows (edge windows are shown in the per-window table only, as in 4.1)."""
    return sum_rows([m.row for m in wdrifts if not m.window.edge])


def label_class_rows(wdrifts, labels=cv.LABEL_CLASSES):
    """{label: DriftRow} over the non-edge windows of each label class (every class of coverage.LABEL_CLASSES, including
    too-few-words, with an empty row when no window has it); a window's groups all take the window's label."""
    out = {lab: [] for lab in labels}
    for m in wdrifts:
        if m.window.edge:
            continue
        if m.label not in out:
            raise ValueError('unknown label class %r' % (m.label,))
        out[m.label].append(m.row)
    return {lab: sum_rows(rows) for lab, rows in out.items()}


# ----------------------------------------------------------------------------------------------------------------
# the rows as JSON
# ----------------------------------------------------------------------------------------------------------------
def _lst(a):
    return [int(v) for v in a]


def word_class_table(row):
    """The by-WORD-class table of a row (5.1): per class [ACELP, HQ, TCX20, other] the words Wrx, Wkeyed, Waf, Wmf and the shares
    accept = Wkeyed / Wrx, audit_fail_share = Waf / Wrx, margin_fail_share = Wmf / Wrx as {num, den, value} (value null when Wrx is
    0). A word class is a property of a word: one group contributes to several classes."""
    out = []
    for k in range(wd.N_CLASSES):
        den = int(row.Wrx[k])
        out.append({'class': wd.CLASS_NAMES[k], 'Wrx': den, 'Wkeyed': int(row.Wkeyed[k]), 'Waf': int(row.Waf[k]), 'Wmf': int(row.Wmf[k]),
                    'accept': cv.ratio(int(row.Wkeyed[k]), den), 'audit_fail_share': cv.ratio(int(row.Waf[k]), den),
                    'margin_fail_share': cv.ratio(int(row.Wmf[k]), den)})
    return out


def row_dict(row):
    """The JSON row of 6.2: {n, accepted, rate, hist5, hist8, share20, audit_fail, alt_pass, rescue, margin_fail, idle, prev_used,
    mixed_receiver, S1_m8hi, S1_idle, S1_m8, choice_hist} plus windows, prev_rate and the word vectors Wrx, Wkeyed, Waf, Wmf.
    rate and prev_rate are computed from the integer pair (null when n is 0)."""
    n = row.n
    return {
        'windows': row.windows, 'n': n, 'accepted': row.accepted, 'rate': None if n == 0 else row.accepted / n,
        'hist5': _lst(row.hist5), 'hist8': _lst(row.hist8), 'share20': row.share20, 'audit_fail': row.audit_fail,
        'alt_pass': row.alt_pass, 'rescue': row.rescue, 'margin_fail': row.margin_fail, 'idle': row.idle,
        'prev_used': row.prev_used, 'prev_rate': None if n == 0 else row.prev_used / n, 'mixed_receiver': row.mixed_receiver,
        'S1_m8hi': row.S1_m8hi, 'S1_idle': row.S1_idle, 'S1_m8': row.S1_m8, 'choice_hist': _lst(row.choice_hist),
        'Wrx': _lst(row.Wrx), 'Wkeyed': _lst(row.Wkeyed), 'Waf': _lst(row.Waf), 'Wmf': _lst(row.Wmf)}


def _tests_json(evaluation):
    """The evaluation of a row as JSON: insufficient, or the three test records without the rule name."""
    if evaluation.get('insufficient'):
        return {'insufficient': True}
    return {'insufficient': False, **{r: {k: v for k, v in evaluation[r].items() if k != 'rule'} for r in RULES}}


def reference_json():
    return {'P_REF_ACCEPT': P_REF_ACCEPT, 'P_REF_SHARE20': P_REF_SHARE20, 'REF_HIST5': list(REF_HIST5), 'q_denominator': Q_DENOM,
            'N_MIN': N_MIN, 'p_flag': P_FLAG, 'share20_margin': SHARE_MARGIN}


def drift_report(wdrifts, *, valid, reasons, frequency_khz=None):
    """drift_<kHz>.json as a dict (6.2): {valid, reasons, bins, ref, windows: [row], drift_windows: [row + tests + flags], block: row +
    tests + flags, label_classes: {label: row}, flags: [{window, rule, statistic, p, direction}]}. frequency_khz, when given, is
    written into every flag line as frequency (flag_lines); the top-level key set does not change.

    wdrifts: window_drifts(...). windows has every 300 s window (edge windows included) with start_utc, edge and label; drift_windows
    the UTC hours (an edge hour is marked edge and never evaluated); block is the sum of the non-edge windows; label_classes the
    non-edge windows by label with the word-class table and the insufficient mark ("rows with fewer than N_MIN groups are printed,
    never flagged"). valid and reasons are repeated from the frequency entry of report.json."""
    wdrifts = list(wdrifts)
    flags = []
    windows = []
    for m in wdrifts:
        d = row_dict(m.row)
        d.update(start_utc=m.start_utc, edge=bool(m.window.edge), label=m.label)
        windows.append(d)
    hours = []
    for h in hour_rows(wdrifts):
        d = row_dict(h.row)
        d.update(start_utc=h.start_utc, edge=h.edge, labels=dict(sorted(h.labels.items())))
        if h.edge:
            d.update(tests=None, flags=[])
        else:
            ev = evaluate_row(h.row)
            lines = flag_lines(h.start_utc, ev, frequency_khz)
            d.update(tests=_tests_json(ev), flags=lines)
            flags.extend(lines)
        hours.append(d)
    blk = block_row(wdrifts)
    ev = evaluate_row(blk)
    lines = flag_lines('block', ev, frequency_khz)
    block = row_dict(blk)
    block.update(tests=_tests_json(ev), flags=lines)
    flags.extend(lines)
    labels = {}
    for lab, r in label_class_rows(wdrifts).items():
        d = row_dict(r)
        d.update(insufficient=r.n < N_MIN, word_classes=word_class_table(r))
        labels[lab] = d
    block['word_classes'] = word_class_table(blk)
    return {'valid': bool(valid), 'reasons': list(reasons), 'bins': list(BIN_EDGES), 'ref': reference_json(), 'windows': windows,
            'drift_windows': hours, 'block': block, 'label_classes': labels, 'flags': flags}


def assert_finite(obj, path='$'):
    """No infinity and no NaN anywhere in a JSON-able structure (5.1: the +inf of an idle group is written as null plus an idle flag)."""
    if isinstance(obj, float) and not math.isfinite(obj):
        raise ValueError('a non-finite number at %s' % path)
    if isinstance(obj, dict):
        for k, v in obj.items():
            assert_finite(v, '%s.%s' % (path, k))
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            assert_finite(v, '%s[%d]' % (path, i))
    return True


def drift_json_text(report):
    """The one JSON spelling of 6.2 (keys sorted, indent 1, ASCII, final LF); a non-finite number is refused."""
    assert_finite(report)
    return contract.dumps_json(report)
