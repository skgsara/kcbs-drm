"""The three numbers, the coverage rows and the programme parity of ANALYSIS-SPEC 4.1 to 4.8 (outputs of 6.2: coverage_<kHz>.json,
the status columns of groups_<kHz>.csv, the status table and word tables of the Dec-4 dry run, 4.8).

Rows of a frequency (4.1, 4.5): every non-edge analysis window, every label class INCLUDING too-few-words, "music" (the three music
labels together), every programme (mode_mix.programmes() on the window rows AFTER the edge windows were removed from the list,
clock.programmes_non_edge), and the total of all non-edge windows; edge windows appear only in the per-window table. A row is the
sum of the integer counts of its windows: every ratio is computed from the integer pair (written as num, den and value) and a ratio
with denominator 0 is null (never 0).

  N1      (S1 + S2) / (250 n_w) airtime, Clopper-Pearson 95 percent interval (informational; independent groups assumed, which fades
          violate)
  N1_rec  (S1 + S2) / (250 n_w - S7);  N1_unit  held units / (750 n_w);  N1_late  (S3 + S4) / (250 n_w);
  N1_site groups complete in time at that site alone / (250 n_w), per site (3.3), beside mixed_receiver
  N2      S1 / (S1 + S2) with interval; N2_m8 = S1_m8 / (S1 + S2) (S1_m8 / S1 is the pair S1_m8, S.S1); word level Wkeyed[k] / Wrx[k]
  N3      the committer ships OFF: 0 / S1, 0 / S1_m8 (groups) and 0 / E3, 0 / E3_8 (words); N3_solved is not measured
  N1_hat  imputed per word class (words.n1_hat), flagged by the one rule of 4.6

Music rows carry label_caveat (the fixed wording of 4.4 with N and M substituted) and music_qualified {n, m}: m = the non-edge
windows whose held words satisfy 2 (hq + tcx20) >= words with words >= 1 (the unrounded form of mode_mix.label's share test, whatever the word
count or programme membership), n = those among them inside a music programme. Other rows carry label_caveat = '' (the spec gives
a non-music row no caption).

The module builds numbers from classified groups (m1lib.taxonomy) and the label rows (m1lib.clock.label_rows); it solves and audits
nothing. Importing this module has no side effects (scipy is imported when an interval is computed)."""
import csv
import io
from dataclasses import dataclass, field

from m1lib import clock as clk
from m1lib import contract
from m1lib import taxonomy as tx
from m1lib import words as wd
from m1lib.constants import COUNTERS_PER_WINDOW, W_MS

SITES = tx.SITES
LABEL_CLASSES = ('speech', 'music-TCX-heavy', 'music-HQ-heavy', 'music-mixed', 'too-few-words')
MUSIC_LABELS = ('music-TCX-heavy', 'music-HQ-heavy', 'music-mixed')
CAVEAT_TEMPLATE = ('Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with '
                   'at least two such windows. Music heard through weaker reception is not in this row; {n} of {m} music '
                   'windows qualified.')
CI_LEVEL = 0.95

TABLE_COLUMNS = (
    'window_utc', 'label', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S1_m8', 'S1_m8hi', 'S1_idle', 'S2_audit_fail',
    'S2_margin_fail', 'rescue', 'complete_jl1edu_alone', 'complete_edo_alone', 'mixed_receiver', 'N1_num', 'N1_den',
    'N2_num', 'N2_den', 'N3_committer_num', 'N3_committer_den')


class AccountingError(AssertionError):
    """An identity of 4.3 does not hold (a bug: the run stops)."""


# ----------------------------------------------------------------------------------------------------------------
# ratios and intervals
# ----------------------------------------------------------------------------------------------------------------
def ratio(num, den):
    """{num, den, value}: the integer pair and the decimal; the value is null when den is 0 (never 0)."""
    num, den = int(num), int(den)
    return {'num': num, 'den': den, 'value': None if den == 0 else num / den}


def clopper_pearson(x, n, level=CI_LEVEL):
    """Exact two-sided Clopper-Pearson interval [lo, hi] of x successes in n trials (scipy.stats.beta). x = 0 gives the lower
    bound 0 and x = n the upper bound 1, so no call has a zero shape parameter. None when n = 0."""
    x, n = int(x), int(n)
    if not 0 <= x <= n:
        raise ValueError('x = %d outside 0..%d' % (x, n))
    if n == 0:
        return None
    from scipy.stats import beta
    a = (1.0 - level) / 2.0
    lo = 0.0 if x == 0 else float(beta.ppf(a, x, n - x + 1))
    hi = 1.0 if x == n else float(beta.ppf(1.0 - a, x + 1, n - x))
    return [lo, hi]


def ratio_ci(num, den):
    r = ratio(num, den)
    r['ci95'] = clopper_pearson(num, den)
    return r


# ----------------------------------------------------------------------------------------------------------------
# a window account
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class WindowAccount:
    """The integer counts of one window (or of any set of counters on air): statuses, sub-counts, single-site counts, units and the
    word tally. counters: the number of counters on air (250 for a real window)."""
    index: object
    start_ms: object
    edge: bool
    counters: int
    S: dict
    S1_m8hi: int = 0
    S1_idle: int = 0
    S1_m8lo: int = 0
    S2_audit_fail: int = 0
    S2_margin_fail: int = 0
    rescue: int = 0
    mixed_receiver: int = 0
    site_alone: dict = field(default_factory=dict)
    units_held: int = 0
    units_in_time: int = 0
    groups_with_data: int = 0
    held_units_s5: int = 0
    tally: wd.WordTally = field(default_factory=wd.WordTally)

    @property
    def S1_m8(self):
        return self.S1_m8hi + self.S1_idle


def account_classes(classes, counters_per_window=COUNTERS_PER_WINDOW, index=None, start_ms=None, edge=False):
    """The WindowAccount of the classified groups of one window. The statuses must partition the counters on air: exactly
    counters_per_window groups, each counted once (tx.check_partition)."""
    classes = list(classes)
    tx.check_partition(classes, counters_per_window)
    acc = WindowAccount(index=index, start_ms=start_ms, edge=bool(edge), counters=counters_per_window,
                        S=tx.status_counts(classes), site_alone={s: 0 for s in SITES})
    for g in classes:
        if g.status == 'S1':
            if g.stratum == 'm8hi':
                acc.S1_m8hi += 1
            elif g.stratum == 'idle':
                acc.S1_idle += 1
            else:
                acc.S1_m8lo += 1
        elif g.status == 'S2':
            if g.s2_kind == 'audit_fail':
                acc.S2_audit_fail += 1
            else:
                acc.S2_margin_fail += 1
            acc.rescue += int(g.rescue)
        acc.mixed_receiver += int(g.mixed_rx)
        for s in SITES:
            acc.site_alone[s] += int(bool(g.site_complete.get(s)))
        acc.units_held += g.held_units
        acc.units_in_time += g.in_time_units
        acc.groups_with_data += int(g.held_units > 0)
        if g.status == 'S5':
            acc.held_units_s5 += g.held_units
        acc.tally.add(g.status, g.stratum, g.s2_kind, g.rescue, g.matrix, g.e8f7)
    if sum(acc.S.values()) != counters_per_window:
        raise tx.PartitionError('statuses sum to %d, not %d' % (sum(acc.S.values()), counters_per_window))
    _check_identities(acc)
    return acc


def window_accounts(block):
    """{window index: WindowAccount} for every window of a taxonomy.ClassifiedBlock (edge windows included)."""
    out = {}
    for w in block.windows:
        out[w.index] = account_classes(block.by_window[w.index], len(clk.window_counters(w.index)), index=w.index,
                                       start_ms=w.start_ms, edge=w.edge)
    return out


def _check_identities(acc):
    counts = dict(acc.S)
    counts['S1_m8'] = acc.S1_m8
    bad = wd.identity_violations(acc.tally, counts, acc.held_units_s5)
    if acc.S1_m8hi + acc.S1_idle + acc.S1_m8lo != acc.S['S1']:
        bad.append('S1_strata_sum')
    if acc.S2_audit_fail + acc.S2_margin_fail != acc.S['S2']:
        bad.append('S2_split_sum')
    if acc.rescue > acc.S2_audit_fail:
        bad.append('rescue_le_audit_fail')
    if bad:
        raise AccountingError('identities of 4.3 violated: %s' % bad)


def sum_accounts(accounts):
    """The WindowAccount of a set of windows (index, start_ms and edge are None / False)."""
    accounts = list(accounts)
    out = WindowAccount(index=None, start_ms=None, edge=False, counters=sum(a.counters for a in accounts),
                        S={s: sum(a.S[s] for a in accounts) for s in tx.STATUS_IDS}, site_alone={s: 0 for s in SITES})
    for a in accounts:
        out.S1_m8hi += a.S1_m8hi
        out.S1_idle += a.S1_idle
        out.S1_m8lo += a.S1_m8lo
        out.S2_audit_fail += a.S2_audit_fail
        out.S2_margin_fail += a.S2_margin_fail
        out.rescue += a.rescue
        out.mixed_receiver += a.mixed_receiver
        for s in SITES:
            out.site_alone[s] += a.site_alone[s]
        out.units_held += a.units_held
        out.units_in_time += a.units_in_time
        out.groups_with_data += a.groups_with_data
        out.held_units_s5 += a.held_units_s5
        out.tally = out.tally + a.tally
    return out


# ----------------------------------------------------------------------------------------------------------------
# a row
# ----------------------------------------------------------------------------------------------------------------
def make_row(accounts, counters_per_window=COUNTERS_PER_WINDOW):
    """The row of 6.2 of a set of windows (a list of WindowAccount): the integer counts, the three numbers with their
    pairs, the word tables and N1_hat. label_caveat is '' and music_qualified is absent here (coverage_report sets them on the
    music rows)."""
    accounts = list(accounts)
    n_w = len(accounts)
    tot = sum_accounts(accounts)
    S = tot.S
    airtime = counters_per_window * n_w
    if tot.counters != airtime:
        raise tx.PartitionError('%d counters on air in %d windows of %d' % (tot.counters, n_w, counters_per_window))
    s12 = S['S1'] + S['S2']
    t = tot.tally
    words = t.as_lists()
    row = {
        'windows': n_w,
        'airtime_groups': airtime,
        'S': dict(S),
        'N1': ratio_ci(s12, airtime),
        'N1_rec': ratio(s12, airtime - S['S7']),
        'N1_unit': ratio(tot.units_held, 3 * counters_per_window * n_w),
        'N1_late': ratio(S['S3'] + S['S4'], airtime),
        'N1_site': {s: ratio(tot.site_alone[s], airtime) for s in SITES},
        'N2': ratio_ci(S['S1'], s12),
        'N3_committer': {
            'group': ratio(0, S['S1']), 'word': ratio(0, t.E3),
            'm8_group': ratio(0, tot.S1_m8), 'm8_word': ratio(0, t.E3_8), 'committer': 'off'},
        'N3_solved': 'not_measured',
        'S1_m8': tot.S1_m8, 'S1_m8hi': tot.S1_m8hi, 'S1_idle': tot.S1_idle, 'S1_m8lo': tot.S1_m8lo,
        'S2_audit_fail': tot.S2_audit_fail, 'S2_margin_fail': tot.S2_margin_fail, 'rescue': tot.rescue,
        'mixed_receiver': tot.mixed_receiver,
        'N2_m8': ratio(tot.S1_m8, s12),
        'words': words,
        'label_caveat': '',
        'N2_words': [dict({'class': wd.CLASS_NAMES[k]}, **ratio(int(t.Wkeyed[k]), int(t.Wrx[k]))) for k in range(wd.N_CLASSES)],
        'N1_hat': wd.n1_hat([a.tally for a in accounts], counters_per_window),
    }
    return row


# ----------------------------------------------------------------------------------------------------------------
# labels, programmes, the music counts
# ----------------------------------------------------------------------------------------------------------------
def _check_label_rows(windows, label_rows):
    if len(label_rows) != len(windows):
        raise ValueError('%d label rows for %d windows' % (len(label_rows), len(windows)))
    for w, r in zip(windows, label_rows):
        if r['start_epoch'] * 1000 != w.start_ms or bool(r.get('edge')) != bool(w.edge):
            raise ValueError('label row %r does not belong to window %d' % (r.get('start_utc'), w.index))


def is_music_window(label_row):
    """The unrounded music test of 4.4: words >= 1 and 2 (hq + tcx20) >= words (mode_mix.label tests transform / words >= 0.50
    after its word-count test; the rounded transform_share of the row is for display only)."""
    words = int(label_row['words'])
    return words >= 1 and 2 * (int(label_row['hq']) + int(label_row['tcx20'])) >= words


def music_counts(windows, label_rows, programmes):
    """(n, m) of music_qualified over the non-edge windows: m = windows with is_music_window; n = those among them inside a
    programme (the programmes are those of clock.programmes_non_edge)."""
    in_prog = set()
    for p in programmes:
        start = clk.utc_to_ms(p['start_utc']) // W_MS
        in_prog.update(range(start, start + int(p['windows'])))
    m = n = 0
    for w, r in zip(windows, label_rows):
        if w.edge or not is_music_window(r):
            continue
        m += 1
        n += int(w.index in in_prog)
    return n, m


def caveat(n, m):
    return CAVEAT_TEMPLATE.format(n=int(n), m=int(m))


def coverage_report(windows, accounts, label_rows, *, frequency_khz, valid, reasons, span, spec_sha256,
                    counters_per_window=COUNTERS_PER_WINDOW, programmes=None):
    """coverage_<kHz>.json as a dict (6.2): {frequency_khz, valid, reasons, span, windows: [row], label_classes: {label: row},
    music: row, programmes: [row + {start_utc, minutes, label, hq_share_of_transform}], total: row, spec_sha256}.

    windows: clock.block_windows; accounts: {window index: WindowAccount} (window_accounts); label_rows: clock.label_rows (one
    per window, ascending, edge flag set). programmes: the programmes of mode_mix.programmes() on the non-edge rows
    (clock.programmes_non_edge) or None to compute them here. Edge windows appear in the per-window table only."""
    windows = list(windows)
    _check_label_rows(windows, label_rows)
    if programmes is None:
        programmes = clk.programmes_non_edge(label_rows)
    n_q, m_q = music_counts(windows, label_rows, programmes)
    pairs = [(w, r, accounts[w.index]) for w, r in zip(windows, label_rows)]
    window_rows = []
    for w, r, a in pairs:
        row = make_row([a], counters_per_window)
        row['label'] = r['label']
        row['edge'] = bool(w.edge)
        row['start_utc'] = r['start_utc']
        row['in_time'] = {'complete_in': a.S['S1'] + a.S['S2'], 'units': a.units_in_time}
        window_rows.append(row)
    non_edge = [(w, r, a) for w, r, a in pairs if not w.edge]

    def caption(row):
        row['label_caveat'] = caveat(n_q, m_q)
        row['music_qualified'] = {'n': n_q, 'm': m_q}
        return row

    label_classes = {}
    for lab in LABEL_CLASSES:
        row = make_row([a for _w, r, a in non_edge if r['label'] == lab], counters_per_window)
        label_classes[lab] = caption(row) if lab in MUSIC_LABELS else row
    music = caption(make_row([a for _w, r, a in non_edge if r['label'] in MUSIC_LABELS], counters_per_window))
    prog_rows = []
    for p in programmes:
        start = clk.utc_to_ms(p['start_utc']) // W_MS
        members = [(w, r, a) for w, r, a in non_edge if start <= w.index < start + int(p['windows'])]
        if len(members) != int(p['windows']) or any(r['label'] != p['label'] for _w, r, _a in members):
            raise ValueError('programme %s does not match the non-edge windows of the block' % p['start_utc'])
        row = caption(make_row([a for _w, _r, a in members], counters_per_window))
        row['start_utc'] = p['start_utc']
        row['minutes'] = p['minutes']
        row['label'] = p['label']
        row['hq_share_of_transform'] = p['hq_share_of_transform']
        prog_rows.append(row)
    total = make_row([a for _w, _r, a in non_edge], counters_per_window)
    return {'frequency_khz': int(frequency_khz), 'valid': bool(valid), 'reasons': list(reasons), 'span': span,
            'windows': window_rows, 'label_classes': label_classes, 'music': music, 'programmes': prog_rows, 'total': total,
            'spec_sha256': spec_sha256}


def coverage_json_text(report):
    """The one JSON spelling of 6.2 (keys sorted, indent 1, ASCII, final LF)."""
    return contract.dumps_json(report)


# ----------------------------------------------------------------------------------------------------------------
# the status table of 4.8 (fixture dryrun_table_4_8.csv) and the word tables
# ----------------------------------------------------------------------------------------------------------------
def _table_cells(name, label, row):
    S = row['S']
    return [name, label, S['S1'], S['S2'], S['S3'], S['S4'], S['S5'], S['S6'], S['S7'], row['S1_m8'], row['S1_m8hi'],
            row['S1_idle'], row['S2_audit_fail'], row['S2_margin_fail'], row['rescue'], row['N1_site']['jl1edu']['num'],
            row['N1_site']['edo']['num'], row['mixed_receiver'], row['N1']['num'], row['N1']['den'], row['N2']['num'],
            row['N2']['den'], row['N3_committer']['group']['num'], row['N3_committer']['group']['den']]


def status_table_csv(window_rows, total_row):
    """The status table of 4.8 as csv text (the format of fixture dryrun_table_4_8.csv): one line per window row (edge windows
    included, label per window), then the total of the non-edge windows as 'total,all'. LF line ends, integers exact."""
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(TABLE_COLUMNS)
    for row in window_rows:
        w.writerow(_table_cells(row['start_utc'], row['label'], row))
    w.writerow(_table_cells('total', 'all', total_row))
    return buf.getvalue()


def _vec(v):
    return [int(x) for x in v]


def words_tables(windows, accounts, label_rows):
    """The word tables of 4.8 in the shape of fixture dryrun_words.json: {classes, identities, total, windows: {start_utc:
    {...}}} over the NON-EDGE windows (the total) and every window (the per-window entries)."""
    pairs = [(w, r, accounts[w.index]) for w, r in zip(windows, label_rows)]
    non_edge = [a for w, _r, a in pairs if not w.edge]
    tot = sum_accounts(non_edge)
    t = tot.tally
    per_window = {}
    for _w, r, a in pairs:
        wt = a.tally
        per_window[r['start_utc']] = {
            'E3': wt.E3, 'E3_8': wt.E3_8, 'R0': _vec(wt.R0), 'R1': _vec(wt.R1), 'R1_8': _vec(wt.R1_8), 'R23': _vec(wt.R23),
            'R23_8': _vec(wt.R23_8), 'Waf': _vec(wt.Waf), 'Wkeyed': _vec(wt.Wkeyed), 'Wlate': _vec(wt.Wlate),
            'Wmf': _vec(wt.Wmf), 'Wpart': _vec(wt.Wpart), 'Wresc': _vec(wt.Wresc), 'Wrx': _vec(wt.Wrx),
            'label': r['label'],
            'label_row': {k: v for k, v in r.items() if k not in ('start_utc', 'edge')},
            'other_e8_f7': int(wt.other_e8_f7), 'units_held': a.units_held}
    return {
        'classes': list(wd.CLASS_NAMES),
        'identities': {
            'R0_sum': int(t.R0.sum()), 'R1_8_sum': int(t.R1_8.sum()), 'R1_sum': int(t.R1.sum()), 'R23_8_sum': int(t.R23_8.sum()),
            'R23_sum': int(t.R23.sum()), 'Wkeyed_sum': int(t.Wkeyed.sum()),
            'Wrx_eq_Wkeyed_Waf_Wmf': [bool(t.Wrx[k] == t.Wkeyed[k] + t.Waf[k] + t.Wmf[k]) for k in range(wd.N_CLASSES)],
            'Wrx_sum': int(t.Wrx.sum())},
        'total': {
            'E3': t.E3, 'E3_8': t.E3_8, 'N1_unit': {'den': 3 * COUNTERS_PER_WINDOW * len(non_edge), 'num': tot.units_held},
            'R0': _vec(t.R0), 'R1': _vec(t.R1), 'R1_8': _vec(t.R1_8), 'R23': _vec(t.R23), 'R23_8': _vec(t.R23_8),
            'Waf': _vec(t.Waf), 'Wkeyed': _vec(t.Wkeyed), 'Wlate': _vec(t.Wlate), 'Wmf': _vec(t.Wmf), 'Wpart': _vec(t.Wpart),
            'Wresc': _vec(t.Wresc), 'Wrx': _vec(t.Wrx), 'committed': 0, 'groups_with_data': tot.groups_with_data,
            'other_e8_f7': int(t.other_e8_f7), 'units_held': tot.units_held},
        'windows': per_window}


# ----------------------------------------------------------------------------------------------------------------
# groups_<kHz>.csv: the rows of every counter on air
# ----------------------------------------------------------------------------------------------------------------
def group_rows(block, merge_groups, facts, late_accepted):
    """The rows of groups_<kHz>.csv (6.2), ascending counter, one per counter on air (all 250 per window, edge windows
    included), dicts for groups.groups_csv_text.

    status, covered, late_accepted and window_ms and edge are the columns this layer owns; held, admitted, copies, t_ref_ns,
    t_complete_ns, first_rx, tiers and mixed_rx come from the merge, prev_used, prov, margin5, margin8, choice, accepted,
    alt_choice and rescue from the key facts. A group that is not complete_in has no t_complete_ns, prov, margins, choice,
    alt_choice or prev_used (empty fields), accepted 0 (in-time only) and rescue 0; late_accepted is 1 or 0 for a late group
    (S3, S4) and empty otherwise. tiers is the three phase tiers written one after the other (A1, A2, A3 or '-')."""
    rows = []
    for w in block.windows:
        for g in block.by_window[w.index]:
            grp = merge_groups.get(g.counter)
            f = facts.get(g.counter)
            row = {
                'counter': g.counter, 'window_ms': w.start_ms, 'edge': int(w.edge), 'status': g.status,
                'held': 0 if grp is None else grp.held, 'admitted': 0 if grp is None else grp.admitted,
                'copies': '0:0:0' if grp is None else ':'.join(str(n) for n in grp.copies),
                't_ref_ns': None if grp is None else grp.t_ref,
                't_complete_ns': None if grp is None or not grp.complete_in else grp.t_complete,
                'first_rx': None if grp is None else grp.first_rx,
                'prev_used': None if f is None or f.prev_used is None else int(f.prev_used),
                'prov': None if f is None else f.prov,
                'margin5': None if f is None else f.margin5, 'margin8': None if f is None else f.margin8,
                'choice': None if f is None else f.choice, 'accepted': int(g.status == 'S1'),
                'late_accepted': None if g.late_accepted is None else int(g.late_accepted),
                'covered': int(g.covered),
                'tiers': '---' if grp is None else ''.join(grp.tier_first),
                'alt_choice': None if f is None else f.alt_choice, 'rescue': 0 if f is None else int(f.rescue),
                'mixed_rx': int(g.mixed_rx)}
            rows.append(row)
    rows.sort(key=lambda r: r['counter'])
    return rows
