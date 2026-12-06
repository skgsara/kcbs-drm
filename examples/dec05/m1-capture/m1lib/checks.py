"""Checks C1 to C13 of ANALYSIS-SPEC section 7 and 7.1: each check is a function from the products of the analysis to a JSON-able
result {'id', 'status', ...}, written into report.json as checks.C<n>.

Scope (7, 7.1): only check C1 can set valid=false for a frequency-block (the spread clause, with the voiding rule) or flag and
exclude a cell; check C5 changes tiers (a cell whose E is void falls back to tier A3, a failed prefix spot check does so for every
cell of the block); every other check is report-only (INFO) and changes no number. check C9 runs on the first block of each
frequency only (c9_block_for_frequency). Statuses: PASS / FAIL for the checks that have a threshold with a stated consequence (C1,
C5, C11), INFO for the rest, NOT_APPLICABLE where the spec itself says "not applicable" (a cell with fewer than KD_MIN_UNITS units,
a pair without a cell that has a valid E, check C9 outside the first block). validity() refuses a result of any check other than C1
that tries to void a frequency.

Determinism: nothing here reads the wall clock or a random source; the wall-clock parts of check C10 are computed by c10_wall from
numbers the driver measured and belong in runtime.json (6.3), never in report.json. Integer-ns arithmetic and exact comparisons
(Fractions or integer forms) are used wherever a threshold is tested. Importing this module has no side effects."""
from dataclasses import replace
from fractions import Fraction

import numpy as np

from m1lib import arrival as ar
from m1lib import clock as clk
from m1lib import coverage as cv
from m1lib import drift as dr
from m1lib import merge as mg
from m1lib import words as wd
from m1lib.constants import (
    D_MS, GROUP_MS, KD_BAND_S, KD_MIN_UNITS, KD_PRIOR_NS, KD_PRIOR_S, LAMBDA_SENS_MS, READ_QUANTUM_PAIRS, RX_ORDER, S1_NS,
    SPREAD_MAX_S)

CHECK_IDS = tuple('C%d' % i for i in range(1, 14))
PASS, FAIL, INFO, NOT_APPLICABLE = 'PASS', 'FAIL', 'INFO', 'NOT_APPLICABLE'
STATUS_VALUES = (PASS, FAIL, INFO, NOT_APPLICABLE)

# 7.1: what each check may do. 'void' = may set valid=false; 'exclude_cell' = may flag and exclude a cell; 'tiers' = may change
# the arrival tier of units; every other check changes no number.
SCOPE = {
    'C1': {'kind': 'structural', 'statuses': (PASS, FAIL, NOT_APPLICABLE), 'void': True, 'exclude_cell': True, 'tiers': False,
           'every_block': True},
    'C2': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
    'C3': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
    'C4': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
    'C5': {'kind': 'integrity', 'statuses': (PASS, FAIL, NOT_APPLICABLE), 'void': False, 'exclude_cell': False, 'tiers': True,
           'every_block': True},
    'C6': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
    'C7': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
    'C8': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
    'C9': {'kind': 'report', 'statuses': (INFO, NOT_APPLICABLE), 'void': False, 'exclude_cell': False, 'tiers': False,
           'every_block': False},
    'C10': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
    'C11': {'kind': 'report', 'statuses': (PASS, FAIL, NOT_APPLICABLE), 'void': False, 'exclude_cell': False, 'tiers': False,
            'every_block': True},
    'C12': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
    'C13': {'kind': 'report', 'statuses': (INFO,), 'void': False, 'exclude_cell': False, 'tiers': False, 'every_block': True},
}
VOID_CHECKS = tuple(c for c in CHECK_IDS if SCOPE[c]['void'])
TIER_CHECKS = tuple(c for c in CHECK_IDS if SCOPE[c]['tiers'])

KD_BAND_NS = 400000000
OVERLAP_MAX_NS = 500000000            # C3: abs(median lag) <= 0.5 s
OVERLAP_FLAG_NS = 1500000000          # C3: above 1.5 s is flagged because D can then bind
C6_LIMIT_NS = 1000000                 # C6: max abs(t_a(K1) - t_a(K2)) <= 1 ms
LATE_SHARE_MAX = (1, 100)             # C2: (S3 + S4) / (S1 + S2 + S3 + S4) <= 0.01
ACCEPT_DIFF_MAX = (1, 100)            # C9: accept-set differences <= 1.0 percent of complete groups
KS_DIFF_MAX = (5, 1000)               # C9: ks[0..10] differences <= 0.5 percent of both-accepted
OUTLIER_MAX = (5, 1000)               # C4: arrival outliers <= 0.5 percent of units
SOLVER_P99_MAX_S = 0.5                # C10
TOTAL_WALL_MAX_S = 90 * 60            # C10: total <= 90 min with --jobs 2, excluding check C9
D_SENS_S = (3, 4, 5)                  # C2: D in {3, 4, 5} s
CI_LEVEL_C7 = 0.999
assert KD_BAND_NS == round(KD_BAND_S * 1e9) and int(round(KD_PRIOR_S * 1e9)) == KD_PRIOR_NS


class CheckScopeError(ValueError):
    """A result that would let a check other than C1 void a frequency (7: only a structural check can set valid=false)."""


# ================================================================================================================ C1

def _spread_exceeds(lm_ns):
    """spread = 1.4826 x lm / 1e9 > SPREAD_MAX_S, decided exactly: Fraction(14826, 10000) * lm > Fraction(0.10) * 1e9."""
    return Fraction(14826, 10000) * int(lm_ns) > Fraction(repr(SPREAD_MAX_S)) * 10 ** 9


def c1_cell(stem, k_ns):
    """Check C1 for one cell from K_ns(u) over its E-based units (the unit set of the Kd of 2.4, no outlier filter): fewer than
    KD_MIN_UNITS = 20 units is "not applicable". Kd_cell = lower median of K_ns; spread = 1.4826 x the lower median (index
    (n-1)//2) of abs(K_ns - Kd_cell), from the integers; spread_ok iff spread <= SPREAD_MAX_S (decided exactly); band_info: abs(Kd_cell
    - KD_PRIOR_S) > KD_BAND_S (INFO, never a failure)."""
    k = np.asarray(k_ns, dtype=np.int64)
    n = int(len(k))
    if n < KD_MIN_UNITS:
        return {'stem': stem, 'applicable': False, 'n_units': n}
    kd = ar.lower_median(k)
    lm = ar.lower_median(np.abs(k - kd))
    return {'stem': stem, 'applicable': True, 'n_units': n, 'kd_ns': int(kd), 'kd_s': kd / 1e9, 'dev_lower_median_ns': int(lm),
            'spread_s': ar.spread_s(k, kd), 'spread_ok': not _spread_exceeds(lm), 'kd_band_info': abs(int(kd) - KD_PRIOR_NS) > KD_BAND_NS}


def c1_frequency(cells):
    """Check C1 for a frequency of one block. cells: iterable of (stem, K_ns array) of the cells that take part. k = the cells that
    fail the spread clause, n_eval = the applicable cells. If k >= 2 or 5 k > n_eval the FREQUENCY of this block is void (valid
    False, reasons c1_spread:<stem> for each failing cell); otherwise (k = 1 and 5 k <= n_eval) the failing cell is flagged
    (flagged_cells) and EXCLUDED like a V1/V2 failure and the frequency stays valid. Cells are reported in stem order."""
    per = {}
    for stem, k in cells:
        if stem in per:
            raise ValueError('cell %s given twice' % stem)
        per[stem] = c1_cell(stem, k)
    stems = sorted(per)
    applicable = [s for s in stems if per[s]['applicable']]
    failing = [s for s in applicable if not per[s]['spread_ok']]
    k, n_eval = len(failing), len(applicable)
    void = k >= 2 or 5 * k > n_eval
    status = NOT_APPLICABLE if n_eval == 0 else (PASS if k == 0 else FAIL)
    return {
        'id': 'C1', 'status': status, 'n_eval': n_eval, 'k': k, 'void': bool(void), 'valid': not void,
        'reasons': ['c1_spread:' + s for s in failing] if void else [],
        'failing_cells': failing, 'flagged_cells': [] if void else list(failing), 'excluded_cells': [] if void else list(failing),
        'not_applicable_cells': [s for s in stems if not per[s]['applicable']],
        'kd_band_info': [s for s in applicable if per[s]['kd_band_info']],
        'spread_max_s': SPREAD_MAX_S, 'cells': {s: per[s] for s in stems}}


def validity(checks):
    """(valid, reasons) of a frequency-block from its checks dict: only check C1 sets valid=false (7). A result of any other check
    that carries a 'valid' or 'void' member is refused (CheckScopeError): no other check may void a frequency."""
    for cid, res in checks.items():
        if cid not in VOID_CHECKS and isinstance(res, dict) and ('valid' in res or 'void' in res):
            raise CheckScopeError('check %s may not void a frequency (only %s can)' % (cid, ', '.join(VOID_CHECKS)))
    c1 = checks.get('C1')
    if c1 is None:
        raise ValueError('no result of check C1')
    return bool(c1['valid']), list(c1['reasons'])


def excluded_cells(checks):
    """The stems excluded by a flagged check-C1 cell (empty when the frequency is void: the whole frequency is not measured)."""
    return list(checks['C1']['excluded_cells'])


# ================================================================================================================ C2

def c2_table(sources, s1_counters=None, d_values_s=D_SENS_S, lambda_ms=LAMBDA_SENS_MS):
    """Check C2: the D x LAMBDA table from nine runs of the admission step (cutoff = t_ref + D - LAMBDA, no solver), the late share
    (S3 + S4) / (S1 + S2 + S3 + S4) = late / (complete_in + late) of the literal run and, from that single literal run (LAMBDA 0,
    D = D_MS), the S1 groups whose t_complete lies within LAMBDA of their cutoff (cutoff - t_complete < LAMBDA: such a solver budget
    would remove them; an upper bound). The S1/S2 split is not recomputed for the other rows. s1_counters: the counters of the S1
    groups (None: the field is null)."""
    sources = list(sources)
    rows = []
    literal = None
    for d_s in d_values_s:
        for lam in lambda_ms:
            res = mg.merge_frequency(sources, d_ms=int(d_s) * 1000, lambda_ms=int(lam))
            s = mg.summarize(res)
            rows.append({'D_s': int(d_s), 'lambda_ms': int(lam), 'groups': s['groups_with_events'], 'complete_any': s['complete_any'],
                         'complete_in': s['complete_in'], 'late': s['late'], 'first_rx': dict(s['first_rx']),
                         'conflict': s['conflicts_in']})
            if int(d_s) * 1000 == D_MS and int(lam) == 0:
                literal = res
    if literal is None:
        literal = mg.merge_frequency(sources)
    s = mg.summarize(literal)
    # S1 + S2 = complete_in and S3 + S4 = late (complete_any and not complete_in): the denominator of 7 is complete_in + late, which
    # equals complete_any except where a late conflict drops a unit of a complete_in group (complete_in, not complete_any)
    late = s['late']
    den = s['complete_in'] + late
    out = {'id': 'C2', 'status': INFO, 'rows': rows, 'late_share': cv.ratio(late, den),
           'late_share_within_0p01': bool(100 * late <= den)}
    if s1_counters is None:
        out['s1_within_lambda'] = None
    else:
        s1 = set(int(c) for c in s1_counters)
        out['s1_within_lambda'] = {str(int(lam)): within_lambda_count(literal, s1, int(lam) * 1000000) for lam in lambda_ms}
    return out


def within_lambda_count(result, s1_counters, lambda_ns):
    """The S1 groups of a literal run with cutoff - t_complete < lambda_ns (a group at exactly cutoff - LAMBDA is still admitted
    when the budget is taken from the cutoff, so only the strict inequality removes it)."""
    n = 0
    for c in sorted(s1_counters):
        g = result.groups.get(c)
        if g is None or not g.complete_in:
            raise ValueError('S1 counter %d is not a complete_in group of the run' % c)
        n += int(g.cutoff - g.t_complete < lambda_ns)
    return n


# ================================================================================================================ C3

def _first_copies(src):
    """{key = 3 c + phase: t_a} of the first row of every (counter, phase) of a source (the GroupStore rule)."""
    key = np.asarray(src.counters, dtype=np.int64) * 3 + np.asarray(src.phases, dtype=np.int64)
    uniq, first = np.unique(key, return_index=True)
    return uniq, np.asarray(src.t_a, dtype=np.int64)[first]


def c3_pairs(sources):
    """Check C3: per pair of overlapping cells (same band, the two sites) the lower median over the shared units of t_a(jl1edu) -
    t_a(edo); abs(median) <= 0.5 s, above 1.5 s is flagged (D can then bind). INFO. sources: the cells of ONE frequency."""
    sources = list(sources)
    if len({s.khz for s in sources}) > 1:
        raise ValueError('check C3 compares cells of one band')
    jl = sorted((s for s in sources if s.site == 'jl1edu'), key=lambda s: s.stem)
    edo = sorted((s for s in sources if s.site == 'edo'), key=lambda s: s.stem)
    pairs = []
    for a in jl:
        ka, ta = _first_copies(a)
        for b in edo:
            kb, tb = _first_copies(b)
            common, ia, ib = np.intersect1d(ka, kb, assume_unique=True, return_indices=True)
            n = int(len(common))
            rec = {'jl1edu': a.stem, 'edo': b.stem, 'n_shared': n}
            if n:
                med = ar.lower_median(ta[ia] - tb[ib])
                rec.update(median_ns=int(med), median_s=med / 1e9, within_0p5s=abs(med) <= OVERLAP_MAX_NS,
                           flagged_over_1p5s=abs(med) > OVERLAP_FLAG_NS)
            pairs.append(rec)
    return {'id': 'C3', 'status': INFO, 'pairs': pairs, 'flagged': [p['jl1edu'] + '+' + p['edo'] for p in pairs
                                                                   if p.get('flagged_over_1p5s')]}


# ================================================================================================================ C4

def c4_cell(stem, n_multi_record, offsets, n_outlier, n_units):
    """Check C4 for one cell: units with more than one record, the distinct tick-minus-record offsets with their unit counts,
    the arrival outliers; thresholds 0 / 1 offset / outliers <= 0.5 percent of the E-based units (integer tests; None where the
    quantity does not exist). offsets: {offset: units}."""
    offs = {int(k): int(v) for k, v in sorted(offsets.items())}
    return {'stem': stem, 'multi_record_units': int(n_multi_record), 'offsets': {str(k): v for k, v in offs.items()},
            'n_offsets': len(offs), 'n_outlier': int(n_outlier), 'n_units': int(n_units),
            'multi_record_ok': int(n_multi_record) == 0,
            'one_offset_ok': None if not offs else len(offs) == 1,
            'outliers_ok': None if n_units == 0 else int(n_outlier) * OUTLIER_MAX[1] <= int(n_units) * OUTLIER_MAX[0]}


def c4_cell_from_cell(prep, arrival):
    """c4_cell from a PreparedCell and its CellArrival (units with an E-based arrival are the denominator of the outliers)."""
    cell = prep.cell
    off = ar.tick_minus_record_offsets(cell.counters[prep.rows], cell.phases[prep.rows], prep.records.rec)
    return c4_cell(cell.stem, arrival.n_multi_record, off, arrival.n_outlier, arrival.n_e_units)


def c4_rec_min_flips(preps, kd_choices, base_result, d_ms=D_MS):
    """The sensitivity report of 2.1 and check C4: the units whose in-time status (a copy at or before the cutoff of its group) and the
    groups whose complete_in status would change if rec(u) were replaced by the non-causal rec_min(u). preps: the PreparedCell list of
    the frequency, kd_choices: {stem: KdChoice} (the same Kd as the base run), base_result: the MergeResult of the base run."""
    sources = []
    for prep in preps:
        cell = prep.cell
        counters, phases = cell.counters[prep.rows], cell.phases[prep.rows]
        mask, t_e, k = ar.e_based_arrivals(counters=counters, phases=phases, rec=prep.records.rec_min, E=cell.E, clock=cell.clock,
                                           e_valid=prep.e_valid)
        sources.append(ar.finish_cell(replace(prep, e_mask=mask, t_e=t_e, k_ns=k), kd_choices[cell.stem]))
    alt = mg.merge_frequency(sources, d_ms=d_ms)
    unit_flips, group_flips = [], []
    for c in sorted(set(base_result.groups) | set(alt.groups)):
        b, a = base_result.groups.get(c), alt.groups.get(c)
        bi, ai = (0 if b is None else b.in_time), (0 if a is None else a.in_time)
        for p in mg.PHASES:
            if (bi >> p & 1) != (ai >> p & 1):
                unit_flips.append([c, p])
        if (b is not None and b.complete_in) != (a is not None and a.complete_in):
            group_flips.append(c)
    return {'unit_in_time_flips': len(unit_flips), 'group_complete_in_flips': len(group_flips), 'units': unit_flips,
            'groups': group_flips}


def c4_frequency(cell_results, rec_min=None):
    """Check C4 of a frequency: the cell rows in stem order; INFO. rec_min: the result of c4_rec_min_flips, printed when any cell
    has a multi-record unit (it is None otherwise)."""
    cells = sorted(cell_results, key=lambda r: r['stem'])
    return {'id': 'C4', 'status': INFO, 'cells': cells, 'multi_record_units': sum(r['multi_record_units'] for r in cells),
            'rec_min': rec_min if any(r['multi_record_units'] for r in cells) else None,
            'all_within_thresholds': all(r['multi_record_ok'] and r['one_offset_ok'] is not False and r['outliers_ok'] is not False
                                         for r in cells)}


# ================================================================================================================ C5

def c5_cell(stem, identity, E, sample_pairs, msc_bytes=None):
    """Check C5 for one cell: sha256 equality of the two dumps (identity 'pass' / 'fail' / 'not_applicable': an absent file is never a
    failure), E non-decreasing, len(E) = size(msc.bin) / 732, more than one distinct value, E[0] below 10 percent of sample_pairs
    (ar.check_E). A cell without a timing pass (E None) is not applicable. A hash mismatch or a failed sanity condition voids E for
    the cell (tier A3)."""
    if identity not in ('pass', 'fail', 'not_applicable'):
        raise ValueError('identity %r' % (identity,))
    if E is None:
        return {'stem': stem, 'status': NOT_APPLICABLE, 'identity': identity, 'failed': [], 'void_E': False}
    fails = []
    if identity == 'fail':
        fails.append('msc_identity_fail')
    records = None
    if msc_bytes is not None:
        if int(msc_bytes) % 732:
            fails.append('msc_size_not_multiple_of_732')
        else:
            records = int(msc_bytes) // 732
    fails.extend(ar.check_E(E, sample_pairs, records))
    return {'stem': stem, 'status': FAIL if fails else PASS, 'identity': identity, 'failed': fails, 'void_E': bool(fails),
            'n_records': int(len(E))}


def c5_spot_check(E, run_dream):
    """The prefix spot check of check C5 on one E: records r = min(100, n - 1) and r = n // 2 with n = len(E); Dream on the first E[r] -
    640 pairs of the wav must give exactly r records and on the first E[r] pairs exactly r + 1. run_dream(n_pairs) -> the number of
    records Dream writes on that prefix (the driver wires the real Dream; a test passes a stub). Needs n >= 2."""
    E = np.asarray(E, dtype=np.int64)
    n = int(len(E))
    if n < 2:
        raise ValueError('the spot check needs at least 2 records')
    checks = []
    for r in sorted({min(100, n - 1), n // 2}):
        e_r = int(E[r])
        short = e_r - READ_QUANTUM_PAIRS
        if short <= 0:
            checks.append({'r': r, 'E_r': e_r, 'prefix_short_pairs': short, 'records_short': None, 'records_at_E': None, 'ok': False,
                           'reason': 'prefix_not_positive'})
            continue
        got_short, got_at = int(run_dream(short)), int(run_dream(e_r))
        checks.append({'r': r, 'E_r': e_r, 'prefix_short_pairs': short, 'records_short': got_short, 'records_at_E': got_at,
                       'ok': got_short == r and got_at == r + 1})
    return {'checks': checks, 'ok': all(c['ok'] for c in checks)}


def c5_pairs(cells, run_dream_for):
    """The spot check per (site, frequency) pair: the first cell in stem order that has a valid E with at least 2 records (none: not
    applicable for that pair). cells: objects with stem, site, khz, E, e_valid; run_dream_for(stem) -> run_dream callable."""
    groups = {}
    for c in sorted(cells, key=lambda c: c.stem):
        groups.setdefault((c.site, c.khz), []).append(c)
    out = []
    for (site, khz) in sorted(groups, key=lambda sk: (RX_ORDER[sk[0]], sk[1])):
        pick = next((c for c in groups[(site, khz)] if c.e_valid and c.E is not None and len(c.E) >= 2), None)
        if pick is None:
            out.append({'site': site, 'khz': khz, 'stem': None, 'status': NOT_APPLICABLE})
            continue
        sc = c5_spot_check(pick.E, run_dream_for(pick.stem))
        out.append({'site': site, 'khz': khz, 'stem': pick.stem, 'status': PASS if sc['ok'] else FAIL, 'checks': sc['checks']})
    return out


def c5_block(cell_results, pair_results):
    """Check C5 of the block: FAIL when any cell failed or any spot check failed, PASS when something was checked and all passed,
    NOT_APPLICABLE otherwise. void_E_cells: the cells whose E is void (tier A3); void_E_block: a failed spot check voids E for EVERY
    cell of the block (tier A3 block-wide) and is reported."""
    cells = sorted(cell_results, key=lambda r: r['stem'])
    failed_cells = [r['stem'] for r in cells if r['status'] == FAIL]
    failed_pairs = ['%s-%d' % (p['site'], p['khz']) for p in pair_results if p['status'] == FAIL]
    checked = any(r['status'] != NOT_APPLICABLE for r in cells) or any(p['status'] != NOT_APPLICABLE for p in pair_results)
    status = FAIL if (failed_cells or failed_pairs) else (PASS if checked else NOT_APPLICABLE)
    return {'id': 'C5', 'status': status, 'cells': cells, 'pairs': list(pair_results), 'void_E_cells': failed_cells,
            'void_E_block': bool(failed_pairs), 'failed_pairs': failed_pairs}


def c5_void_inputs(cell_inputs, result):
    """The CellInput list with the consequence of check C5 applied: a cell in void_E_cells gets the void reason c5_<first failed
    condition> and every cell gets c5_spot_check_failed when void_E_block (prepare_cell then finds E invalid: tier A3). The
    inputs are not modified (a new CellInput is returned for a changed cell)."""
    by_stem = {r['stem']: r for r in result['cells']}
    out = []
    for ci in cell_inputs:
        reasons = list(ci.void_reasons)
        if ci.stem in result['void_E_cells']:
            reasons.extend('c5_' + f for f in by_stem[ci.stem]['failed'])
        if result['void_E_block']:
            reasons.append('c5_spot_check_failed')
        out.append(ci if reasons == list(ci.void_reasons) else replace(ci, void_reasons=reasons))
    return out


# ================================================================================================================ C6

def c6_cell(stem, k1, k2, samples, tier_counts=None, limit_ns=C6_LIMIT_NS):
    """Check C6 for a cell with a valid csv: the max over its units (the sample positions E[rec(u)]) of abs(t_a(K1) - t_a(K2)), the
    number of K1 breaks and the arrival tier counts; <= 1 ms. k1: a MapK1, k2: a MapK2 or None (the receipt max jump is not below the
    break threshold: no K2, the cell is listed and uses K1). INFO."""
    s = np.asarray(samples, dtype=np.int64)
    rec = {'stem': stem, 'breaks': len(k1.breaks), 'tiers': dict(tier_counts or {}), 'n_units': int(len(s))}
    if k2 is None:
        rec.update(max_abs_diff_ns=None, within_limit=None, k2='unavailable')
    else:
        diff = np.abs(k1.map_many(s) - k2.map_many(s)) if len(s) else np.zeros(0, dtype=np.int64)
        m = int(diff.max()) if len(diff) else 0
        rec.update(max_abs_diff_ns=m, within_limit=m <= int(limit_ns), k2='available')
    rec['listed_breaks'] = bool(rec['breaks'])
    return rec


def c6_frequency(cell_results):
    cells = sorted(cell_results, key=lambda r: r['stem'])
    return {'id': 'C6', 'status': INFO, 'cells': cells, 'limit_ns': C6_LIMIT_NS,
            'cells_with_breaks': [r['stem'] for r in cells if r['breaks']]}


# ================================================================================================================ C7

def c7(drift):
    """Check C7: the F1-F3 flags of the drift report (listed, nothing is excluded) and the pooled accept rate of the whole block with
    a 99.9 percent Clopper-Pearson interval against 0.90. INFO. drift: a drift.drift_report dict."""
    blk = drift['block']
    n, x = int(blk['n']), int(blk['accepted'])
    ci = cv.clopper_pearson(x, n, level=CI_LEVEL_C7)
    ref = dr.P_REF_ACCEPT
    return {'id': 'C7', 'status': INFO, 'flags': list(drift['flags']), 'n_flags': len(drift['flags']),
            'pooled': {'n': n, 'accepted': x, 'rate': None if n == 0 else x / n, 'ci999': ci, 'ref': ref,
                       'ref_inside': None if ci is None else bool(ci[0] <= ref <= ci[1])}}


# ================================================================================================================ C8

def c8(result, arrivals):
    """Check C8: the conflicting units dropped (conflicts among admitted copies), the late conflicts, the implausible counters and the
    multi_row_keys of each cell, listed by counter. INFO; all zero is the expectation."""
    arrivals = sorted(arrivals, key=lambda a: a.stem)
    implausible = {a.stem: sorted([int(c), int(p)] for c, p in a.implausible) for a in arrivals}
    multi = {a.stem: [[int(c), int(p), int(n)] for c, p, n in a.multi_row_keys] for a in arrivals}
    conflicts = sorted([int(c), int(p)] for c, p in result.conflicts_in)
    late = sorted([int(c), int(p)] for c, p in result.late_conflicts)
    n_imp, n_multi = sum(len(v) for v in implausible.values()), sum(len(v) for v in multi.values())
    return {'id': 'C8', 'status': INFO, 'conflicts': conflicts, 'late_conflicts': late, 'implausible': implausible,
            'multi_row_keys': multi,
            'counts': {'conflicts': len(conflicts), 'late_conflicts': len(late), 'implausible': n_imp, 'multi_row_keys': n_multi},
            'all_zero': not (conflicts or late or n_imp or n_multi)}


# ================================================================================================================ C9

def merged_transport(result):
    """(counters (N,), du (N, 3, 716) uint8, present (N, 3) bool): the GroupStore-merged transport of a MergeResult in the shape of
    keyed_listen.load_transport: every counter with at least one held unit (merged_any, a conflict-dropped unit is absent), ascending."""
    counters = [c for c in sorted(result.groups) if result.groups[c].held]
    du = np.zeros((len(counters), 3, 716), np.uint8)
    present = np.zeros((len(counters), 3), bool)
    for i, c in enumerate(counters):
        for p, data in result.groups[c].du_any.items():
            du[i, p] = np.frombuffer(data, dtype=np.uint8)
            present[i, p] = True
    return np.array(counters, np.int64), du, present


def _ks_bytes(x):
    b = bytes(x)
    if len(b) != 16:
        raise ValueError('a key has 16 bytes')
    return b


def float64_accept_changes(replay):
    """The number of accepts of the replay that change if the solver's float64 minimum margin is compared with 5.0 instead of the stored
    float32 value (3.6, check C9): replay is a sequence of keys.GroupKey (they keep margin5_f64)."""
    n = 0
    for g in replay:
        acc64 = bool(g.choice == 0 and (g.prov == 'idle' or float(g.margin5_f64) >= 5.0))
        n += int(acc64 != bool(g.accepted))
    return n


def c9_compare(batch_counters, batch_ks, batch_accepted, batch_present, replay):
    """Compare the accept sets and keys of a batch run with the replay (3.10). batch_*: the arrays of the batch run on the merged
    transport (counters, ks (N, 16), accepted (N,), present (N, 3)); replay: a sequence of keys.GroupKey (complete_in groups only).
    Complete groups = the batch rows with all three phases. Accept-set differences = counters accepted by exactly one side, over the
    complete groups; keys among both-accepted: ks[0..10] and all 16 bytes. Thresholds (integer tests): accept-set differences <= 1.0
    percent of complete groups, ks[0..10] differences <= 0.5 percent of both-accepted, float32/float64 differences 0. INFO."""
    counters = np.asarray(batch_counters, dtype=np.int64)
    present = np.asarray(batch_present, dtype=bool)
    complete = present.all(axis=1)
    b_acc = np.asarray(batch_accepted, dtype=bool) & complete
    b_idx = {int(c): i for i, c in enumerate(counters.tolist())}
    r_acc = {int(g.counter): g for g in replay if g.accepted}
    batch_set = {int(c) for c in counters[b_acc].tolist()}
    only_batch = sorted(batch_set - set(r_acc))
    only_replay = sorted(set(r_acc) - batch_set)
    both = sorted(batch_set & set(r_acc))
    late_only_batch = []
    ks0 = ks16 = 0
    key_diffs = []
    for c in both:
        kb, kr = _ks_bytes(batch_ks[b_idx[c]]), _ks_bytes(r_acc[c].ks)
        diff = [i for i in range(16) if kb[i] != kr[i]]
        ks16 += int(not diff)
        ks0 += int(not any(i <= 10 for i in diff))
        if diff:
            key_diffs.append([c, diff])
    n_complete, n_both = int(complete.sum()), len(both)
    acc_diff = len(only_batch) + len(only_replay)
    ks_diff = n_both - ks0
    replay_complete = len(list(replay))
    f64 = float64_accept_changes(replay)
    return {
        'id': 'C9', 'status': INFO, 'applies': True,
        'batch_complete': n_complete, 'batch_groups': int(len(counters)), 'batch_accepted': len(batch_set),
        'replay_complete_in': replay_complete, 'replay_accepted': len(r_acc), 'both_accepted': n_both,
        'accept_set_only_batch': only_batch, 'accept_set_only_replay': only_replay, 'accept_set_differences': acc_diff,
        'accept_diff': cv.ratio(acc_diff, n_complete), 'ks0_10_identical': ks0, 'ks16_identical': ks16,
        'ks0_10_differences': ks_diff, 'ks_diff': cv.ratio(ks_diff, n_both), 'key_differences': key_diffs,
        'float64_vs_float32_accept_differences': f64,
        'within': {'accept_set': bool(acc_diff * ACCEPT_DIFF_MAX[1] <= n_complete * ACCEPT_DIFF_MAX[0]),
                   'ks0_10': bool(ks_diff * KS_DIFF_MAX[1] <= n_both * KS_DIFF_MAX[0]), 'float64': f64 == 0},
        'late_note': 'accept-set differences include groups complete_any but not complete_in (time admission), see 3.10'}


def c9(result, replay, solver):
    """Check C9 on the first block of a frequency: run the batch solver (the unmodified solve_and_audit of the keyed_listen path,
    injected as solver) on the GroupStore-merged transport of the frequency and compare it with the replay. solver(counters, du,
    present) -> a mapping with the arrays counters, ks (N, 16), accepted (N,) in row order (a test passes a stub; the driver
    wires solve_and_audit and reads its keys npz). Not applicable outside the first block of the frequency: do not call it."""
    counters, du, present = merged_transport(result)
    out = solver(counters, du, present)
    if not np.array_equal(np.asarray(out['counters'], dtype=np.int64), counters):
        raise ValueError('the batch solver returned rows for other counters than the merged transport')
    return c9_compare(counters, out['ks'], out['accepted'], present, replay)


def c9_not_applicable(reason='not_first_block_of_frequency'):
    return {'id': 'C9', 'status': NOT_APPLICABLE, 'applies': False, 'reason': reason}


def c9_block_for_frequency(blocks, khz):
    """The block id whose check C9 runs for a frequency: the first by (UTC date of B0, B0) among the blocks that list the frequency
    (7.1). blocks: [{'block_id', 'b0_ms', 'frequencies_khz'}] (session-manifest.json); None when no block lists it."""
    cands = [b for b in blocks if int(khz) in [int(f) for f in b['frequencies_khz']]]
    if not cands:
        return None
    best = min(cands, key=lambda b: (dr.utc_text(int(b['b0_ms']))[:10], int(b['b0_ms'])))
    return best['block_id']


# ================================================================================================================ C10

def percentile_nearest_rank(values, pct):
    """Nearest-rank percentile: the element of rank ceil(pct / 100 * n) of the ascending list (always one of the values; p50 of an
    even count is the lower median). Integer arithmetic for integer pct; None for no values."""
    vals = sorted(values)
    if not vals:
        return None
    rank = max(1, -(-int(pct) * len(vals) // 100))
    return vals[rank - 1]


def c10_deterministic(result, s1_counters):
    """The deterministic part of check C10 (report.json): the distribution (p50, p99, max) of t_complete - t_ref over the complete_in
    groups (the completion lag, ns and ms) and the number of S1 groups with t_complete inside the last 0.5 s and the last 1.0 s of
    their cutoff window (what a margin would remove). No latency or wall time enters here (6.3)."""
    lags = [g.t_complete - g.t_ref for _c, g in sorted(result.groups.items()) if g.complete_in]
    out = {'id': 'C10', 'status': INFO, 'complete_in': len(lags)}
    for name, pct in (('p50', 50), ('p99', 99)):
        v = percentile_nearest_rank(lags, pct)
        out['lag_%s_ns' % name], out['lag_%s_ms' % name] = v, None if v is None else v / 1e6
    out['lag_max_ns'] = max(lags) if lags else None
    out['lag_max_ms'] = None if not lags else max(lags) / 1e6
    s1 = set(int(c) for c in s1_counters)
    out['s1_last_0p5s'] = within_lambda_count(result, s1, 500000000)
    out['s1_last_1p0s'] = within_lambda_count(result, s1, 1000000000)
    out['wall'] = 'runtime.json'
    return out


def c10_wall(latencies_s, total_wall_s):
    """The wall-clock part of check C10 (runtime.json only: the one non-deterministic output): p50, p99 and max over the groups of the
    wall seconds of pass-2 plus the isolated audit of the top candidate, the total wall seconds, and the thresholds (solver p99 <= 0.5 s,
    total <= 90 min with --jobs 2, excluding check C9)."""
    lat = [float(v) for v in latencies_s]
    p99 = percentile_nearest_rank(lat, 99)
    return {'solver_p50_s': percentile_nearest_rank(lat, 50), 'solver_p99_s': p99, 'solver_max_s': max(lat) if lat else None,
            'n_groups': len(lat), 'total_wall_s': float(total_wall_s),
            'solver_p99_ok': None if p99 is None else p99 <= SOLVER_P99_MAX_S, 'total_ok': float(total_wall_s) <= TOTAL_WALL_MAX_S}


# ================================================================================================================ C11

def class_bias(wrx, wpart):
    """b_k = s_k(Wrx) - s_k(Wpart) as Fractions from the integer word vectors (None per class when either mix does not exist)."""
    a, b = sum(int(v) for v in wrx), sum(int(v) for v in wpart)
    if a == 0 or b == 0:
        return [None] * wd.N_CLASSES
    return [Fraction(int(wrx[k]), a) - Fraction(int(wpart[k]), b) for k in range(wd.N_CLASSES)]


def c11(rows):
    """Check C11: b_k of 4.6 for every class of every row (tested where Wrx >= BIAS_MIN_WORDS = 500; a class below it is flagged
    few_words), abs(b_k) <= 0.05. rows: {name: coverage row} (each with words and N1_hat); b_k is recomputed here from the row's word
    vectors with Fractions and must agree with the row's N1_hat entry (a disagreement raises ValueError). A tested class that fails is
    FAIL (its N1_hat_k is marked unreliable, reason bias, nothing else); a class below 500 words is flagged few_words, which is not a
    failure of the test."""
    out_rows, failing, few = {}, [], []
    any_tested = False
    for name in rows:
        row = rows[name]
        w = row['words']
        b = class_bias(w['Wrx'], w['Wpart'])
        entries = []
        for k in range(wd.N_CLASSES):
            wrx = int(w['Wrx'][k])
            tested = wrx >= wd.BIAS_MIN_WORDS
            if not tested:
                status, reason = 'FEW_WORDS', 'few_words'
            elif b[k] is None:
                status, reason = 'UNTESTABLE', 'bias_untestable'
            elif abs(b[k]) <= wd.BIAS_MAX:
                status, reason = PASS, None
            else:
                status, reason = FAIL, 'bias'
            hat = row['N1_hat'][k]
            if (hat['bias'] is None) != (b[k] is None) or (b[k] is not None and hat['bias'] != float(b[k])) or hat['reason'] != reason \
                    or hat['reliable'] is not (reason is None):
                raise ValueError('row %s class %s: N1_hat entry %r disagrees with b_k %r' % (name, wd.CLASS_NAMES[k], hat, b[k]))
            any_tested = any_tested or tested
            entries.append({'class': wd.CLASS_NAMES[k], 'Wrx': wrx, 'bias': None if b[k] is None else float(b[k]), 'tested': tested,
                            'status': status, 'reason': reason, 'reliable': hat['reliable']})
            if status == FAIL:
                failing.append('%s:%s' % (name, wd.CLASS_NAMES[k]))
            if status == 'FEW_WORDS':
                few.append('%s:%s' % (name, wd.CLASS_NAMES[k]))
        out_rows[name] = entries
    status = NOT_APPLICABLE if not any_tested else (FAIL if failing else PASS)
    return {'id': 'C11', 'status': status, 'rows': out_rows, 'failing': failing, 'few_words': few, 'threshold': 0.05,
            'bias_min_words': wd.BIAS_MIN_WORDS}


# ================================================================================================================ C12

def c12(coverage, label_rows, windows, block):
    """Check C12: windows by label, programmes found per label, recorded minutes; per label class the window count and N1 (every class
    including too-few-words) and for the music rows the numbers N of M music windows qualified (4.4); the plan section 3 requirements
    a block can meet (programme count >= 3, a TCX-heavy and an HQ-heavy programme, the HQ share of transform words per programme
    and for the frequency; the number of nights is only known to aggregate_blocks and is not evaluated here). INFO.

    coverage: coverage.coverage_report dict; label_rows / windows: clock.label_rows and the clock.Window list; block: the
    taxonomy.ClassifiedBlock (the covered flag of every counter gives the recorded minutes)."""
    non_edge = [(w, r) for w, r in zip(windows, label_rows) if not w.edge]
    by_label = {lab: 0 for lab in cv.LABEL_CLASSES}
    for _w, r in non_edge:
        by_label[r['label']] = by_label.get(r['label'], 0) + 1
    progs = coverage['programmes']
    per_label = {}
    minutes_label = {}
    for p in progs:
        per_label[p['label']] = per_label.get(p['label'], 0) + 1
        minutes_label[p['label']] = minutes_label.get(p['label'], 0) + int(p['minutes'])
    covered = sum(int(g.covered) for w in windows if not w.edge for g in block.by_window[w.index])
    airtime = sum(len(block.by_window[w.index]) for w in windows if not w.edge)
    hq = sum(int(r['hq']) for _w, r in non_edge)
    tcx = sum(int(r['tcx20']) for _w, r in non_edge)
    classes = {}
    for lab in cv.LABEL_CLASSES:
        row = coverage['label_classes'][lab]
        entry = {'windows': row['windows'], 'N1': {k: row['N1'][k] for k in ('num', 'den', 'value')}}
        if lab in cv.MUSIC_LABELS:
            entry['music_qualified'] = dict(row['music_qualified'])
        classes[lab] = entry
    tcx_n, hq_n = per_label.get('music-TCX-heavy', 0), per_label.get('music-HQ-heavy', 0)
    return {
        'id': 'C12', 'status': INFO, 'windows_by_label': by_label, 'edge_windows': sum(1 for w in windows if w.edge),
        'programmes_by_label': dict(sorted(per_label.items())), 'programme_minutes_by_label': dict(sorted(minutes_label.items())),
        'recorded': {'covered_groups': covered, 'airtime_groups': airtime, 'minutes': covered * GROUP_MS / 60000.0},
        'label_classes': classes,
        'music': {'N1': {k: coverage['music']['N1'][k] for k in ('num', 'den', 'value')},
                  'music_qualified': dict(coverage['music']['music_qualified'])},
        'plan_section_3': {
            'programmes': len(progs), 'min_programmes': 3, 'meets_min_programmes': len(progs) >= 3,
            'tcx_heavy_programmes': tcx_n, 'hq_heavy_programmes': hq_n, 'has_tcx_heavy': tcx_n >= 1, 'has_hq_heavy': hq_n >= 1,
            'hq_share_per_programme': [{'start_utc': p['start_utc'], 'label': p['label'], 'hq_share_of_transform':
                                        p['hq_share_of_transform']} for p in progs],
            'hq_share_frequency': cv.ratio(hq, hq + tcx), 'sessions_and_nights': 'aggregate_blocks only'}}


# ================================================================================================================ C13

def a3_whatif_sources(sources, kd='own'):
    """The what-if sources of check C13 and T14: every unit's arrival replaced by its counter-clock model value t_m = (T(c) + 400 p)
    10^6 + Kd (tier A3). kd='own' uses the cell's resolved Kd (CellArrival.kd_ns), kd='prior' KD_PRIOR_S for every cell. The inputs are
    not modified."""
    if kd not in ('own', 'prior'):
        raise ValueError("kd must be 'own' or 'prior'")
    out = []
    for s in sources:
        kd_ns = int(s.kd_ns) if kd == 'own' else KD_PRIOR_NS
        t_m = ar.air_ns(s.counters, s.phases) + kd_ns
        out.append(replace(s, t_a=t_m, tier=np.full(len(t_m), 3, dtype=np.uint8)))
    return out


def membership_flips(base, other):
    """The counters whose complete_in or complete_any membership differs between two MergeResults (a counter missing from one run counts
    as absent). Returns (flips, flips_in, flips_any)."""
    flips, f_in, f_any = [], [], []
    for c in sorted(set(base.groups) | set(other.groups)):
        b, o = base.groups.get(c), other.groups.get(c)
        bi, oi = (b is not None and b.complete_in), (o is not None and o.complete_in)
        ba, oa = (b is not None and b.complete_any), (o is not None and o.complete_any)
        if bi != oi:
            f_in.append(c)
        if ba != oa:
            f_any.append(c)
        if bi != oi or ba != oa:
            flips.append(c)
    return flips, f_in, f_any


def max_t_complete_shift_ns(base, other):
    """The largest abs(t_complete difference) over the groups complete_in in both runs (ns); None when there is none."""
    best = None
    for c, b in base.groups.items():
        o = other.groups.get(c)
        if b.complete_in and o is not None and o.complete_in:
            d = abs(int(b.t_complete) - int(o.t_complete))
            best = d if best is None or d > best else best
    return best


def prev_context_used(result, s1_ns=S1_NS):
    """{counter: bool} of rule R_complete (3.5) for the complete_in groups: c-1 complete_in and t_complete(c-1) + S1_MS <= t_complete(c)
    (the hint exists). It depends on the merge alone, so equal maps mean equal solver inputs."""
    out = {}
    for c, g in result.groups.items():
        if g.complete_in:
            p = result.groups.get(c - 1)
            out[c] = bool(p is not None and p.complete_in and p.t_complete + s1_ns <= g.t_complete)
    return out


def solver_input_differences(base, other, s1_ns=S1_NS):
    """The solver input of a complete_in group is its three merged_in units and its R_complete context flag (3.5), both fixed by the
    merge alone. Over the groups complete_in in BOTH runs: {'bytes': counters whose merged_in bytes differ, 'context': counters whose
    context flag differs}. A group complete_in in one run only is a membership flip (membership_flips), not listed here."""
    pb, po = prev_context_used(base, s1_ns), prev_context_used(other, s1_ns)
    out = {'bytes': [], 'context': []}
    for c in sorted(pb.keys() & po.keys()):
        if base.groups[c].du3_in().tobytes() != other.groups[c].du3_in().tobytes():
            out['bytes'].append(c)
        if pb[c] != po[c]:
            out['context'].append(c)
    return out


def c13(sources, base_result=None):
    """Check C13: the share of units placed by tier A3 and a3_flips = the number of groups whose complete_in or complete_any
    membership differs when every unit's arrival is replaced by its counter-clock model value (tier A3 with the cell's own Kd) and the
    admission and merge step is re-run (no solver). Reported with the KD_PRIOR_S variant beside it. INFO; the choice of tier is
    thereby never an unreported step."""
    sources = list(sources)
    base = base_result if base_result is not None else mg.merge_frequency(sources)
    tiers = ar.tier_counts(np.concatenate([np.asarray(s.tier) for s in sources])) if sources else {'A1': 0, 'A2': 0, 'A3': 0}
    total = sum(tiers.values())
    out = {'id': 'C13', 'status': INFO, 'units': total, 'tier_counts': tiers, 'a3_share': cv.ratio(tiers['A3'], total)}
    for name, kd in (('own_kd', 'own'), ('prior_kd', 'prior')):
        alt = mg.merge_frequency(a3_whatif_sources(sources, kd))
        flips, f_in, f_any = membership_flips(base, alt)
        shift = max_t_complete_shift_ns(base, alt)
        diff = solver_input_differences(base, alt)
        out[name] = {'flips': len(flips), 'flips_complete_in': len(f_in), 'flips_complete_any': len(f_any), 'counters': flips,
                     'max_t_complete_shift_ns': shift, 'max_t_complete_shift_ms': None if shift is None else shift / 1e6,
                     'solver_input_differences': diff, 'prev_context_equal': not diff['context'], 'held_bytes_equal': not diff['bytes'],
                     'solver_inputs_identical': not (f_in or diff['bytes'] or diff['context'])}
    out['a3_flips'] = out['own_kd']['flips']
    return out


# ================================================================================================================ assembly

def assemble(results):
    """The checks entry of report.json: {C1..C13: result}. Exactly the thirteen ids, each a dict whose id matches and whose status is
    allowed for that check (SCOPE); the result of a check that is not applicable carries NOT_APPLICABLE."""
    missing = [c for c in CHECK_IDS if c not in results]
    extra = sorted(set(results) - set(CHECK_IDS))
    if missing or extra:
        raise ValueError('checks missing %s, unknown %s' % (missing, extra))
    for cid in CHECK_IDS:
        r = results[cid]
        if r.get('id') != cid:
            raise ValueError('result of %s carries id %r' % (cid, r.get('id')))
        if r.get('status') not in SCOPE[cid]['statuses']:
            raise ValueError('status %r is not allowed for check %s (%s)' % (r.get('status'), cid, SCOPE[cid]['statuses']))
    validity(results)
    dr.assert_finite(results)
    return {cid: results[cid] for cid in CHECK_IDS}


def changes_numbers(checks):
    """Which checks of an assembled entry change anything the report computes (7.1): check C1 when it voids the frequency or excludes a
    cell, check C5 when it voids E for a cell or for the block (tier fall-back). Every other check changes nothing."""
    out = []
    c1 = checks['C1']
    if c1.get('void') or c1.get('excluded_cells'):
        out.append('C1')
    c5 = checks['C5']
    if c5.get('void_E_cells') or c5.get('void_E_block'):
        out.append('C5')
    return out

