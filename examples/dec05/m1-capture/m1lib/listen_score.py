"""Phase score of the LISTEN generator & pilot scorer: CSV validation, validity gates G1/G2/G3,
per-programme and per-alternative verdicts, Appendix F split pairs, P_noise_fail calibration,
session line, deterministic listen-result.json, key/selection custody release or withholding,
and score --pilot
(LISTEN-SESSION-SPEC.md sections 9.6-9.7, 10, 11.1-11.8, 12, 13.1-13.3, Appendices B, C, D, F).

Importing this module has no side effects and reads/writes no files until a function is called.
Deterministic: no random numbers; scipy is used only for Clopper-Pearson upper limits.
"""
import csv
from datetime import datetime, timedelta
import io
import json
import math
from pathlib import Path
import re

from . import contract
from . import listen_constants as K
from . import listen_inputs as LI
from . import listen_kit as LK
from . import listen_panel as LPN
from . import listen_pins as LP
from . import listen_select as LS
from .contract import Refusal

_S112 = dict(LP.SECTION_11_2)
G1_MAX_MISS = int(_S112['G1_MAX_MISS'])
G1_MIN_PER_KIND = int(_S112['G1_MIN_PER_KIND'])
G2_REF_MIN = int(_S112['G2_REF_MIN'])
G2_SDEV_MAX = int(_S112['G2_SDEV_MAX'])
G3_MAX = int(_S112['G3_MAX'])
VOID_MAX = int(_S112['VOID_MAX'])
TOL = int(_S112['TOL'])

N_EX = int(K.N_EX)
N_C_MIN = int(K.N_C_MIN)
MIN_PER = int(K.MIN_PER)

LISTENER_STATEMENT = 'single listener, aware of the policy, the arms and the hypotheses; not a blind test'
ROLE1_ABSENT_TEXT = 'ROLE1 read-out: file not present'
MUSIC_CAVEAT_TEMPLATE = (
    'Music figures cover well-received music only: windows with at least 2,000 received words, in programmes with '
    'at least two such windows. Music heard through weaker reception is not in this row; {n} of {m} music '
    'windows qualified.'
)

ANSWERS_HEADER = ['trial', 'sitting', 'answer', 'saved_utc', 'note']
LEGAL_ANSWERS = ('first', 'second', 'tie', 'void')

RESULT_FILENAME_ATT1 = 'listen-result.json'
RESULT_FILENAME_ATT2 = 'listen-result-attempt2.json'
PILOT_RESULT_FILENAME = 'pilot-result.json'

_ISO_UTC_RE = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]00:00)$')


# ----------------------------------------------------------------------------------------------------------------
# Exact calibration math (11.5, UT13)
# ----------------------------------------------------------------------------------------------------------------
def clopper_pearson_upper95(k, n):
    """Exact one-sided 95 % Clopper-Pearson upper confidence bound for k of n (beta.ppf(0.95, k + 1, n - k)).
    Returns 1.0 when k == n (> 0) and None when n == 0.
    """
    if isinstance(k, bool) or isinstance(n, bool):
        raise ValueError('k and n must be integers, not bool')
    k_i, n_i = int(k), int(n)
    if k_i != k or n_i != n:
        raise ValueError('k and n must be exact integers')
    if n_i < 0 or not (0 <= k_i <= n_i):
        raise ValueError('invalid binomial counts: k=%d n=%d' % (k_i, n_i))
    if n_i == 0:
        return None
    if k_i == n_i:
        return 1.0
    from scipy.stats import beta
    return float(beta.ppf(0.95, k_i + 1, n_i - k_i))


def p_fail_multinomial(n, pa, ps, tol=TOL):
    """Exact multinomial probability P(alt - ship >= tol) over n independent trials with P(alt)=pa, P(ship)=ps."""
    if isinstance(n, bool) or isinstance(tol, bool):
        raise ValueError('n and tol must be integers, not bool')
    n_i = int(n)
    tol_i = int(tol)
    if n_i < 0:
        raise ValueError('n must be non-negative')
    pa_f = float(pa)
    ps_f = float(ps)
    if pa_f < 0.0 or ps_f < 0.0 or (pa_f + ps_f) > 1.0 + 1e-12:
        raise ValueError('invalid multinomial probabilities: pa=%r ps=%r' % (pa, ps))
    pt_f = max(0.0, 1.0 - pa_f - ps_f)
    if n_i == 0:
        return 1.0 if 0 >= tol_i else 0.0
    terms = []
    for a in range(n_i + 1):
        for s in range(n_i + 1 - a):
            if a - s >= tol_i:
                terms.append(
                    math.comb(n_i, a)
                    * math.comb(n_i - a, s)
                    * (pa_f ** a)
                    * (ps_f ** s)
                    * (pt_f ** (n_i - a - s))
                )
    return float(math.fsum(terms))


def p_noise_fail(n, r_hat, tol=TOL):
    """Section 11.5 P_noise_fail: P(n_alt - n_ship >= tol) under P(alt)=P(ship)=r_hat/2, P(tie)=1-r_hat.
    Returns None when n <= 0 or r_hat is None.
    """
    if n is None or r_hat is None:
        return None
    if isinstance(n, bool) or isinstance(r_hat, bool):
        raise ValueError('n and r_hat cannot be booleans')
    n_i = int(n)
    if n_i <= 0:
        return None
    r_f = float(r_hat)
    if not (0.0 <= r_f <= 1.0):
        raise ValueError('r_hat must lie in [0, 1], got %r' % (r_hat,))
    tol_i = int(tol)
    pa_f = r_f / 2.0
    pt_f = max(0.0, 1.0 - r_f)
    terms = []
    for a in range(n_i + 1):
        for s in range(n_i + 1 - a):
            if a - s >= tol_i:
                terms.append(
                    math.comb(n_i, a)
                    * math.comb(n_i - a, s)
                    * (pa_f ** a)
                    * (pa_f ** s)
                    * (pt_f ** (n_i - a - s))
                )
    return float(math.fsum(terms))


# ----------------------------------------------------------------------------------------------------------------
# Answers CSV validation (10, 11.1, UT11)
# ----------------------------------------------------------------------------------------------------------------
def _is_valid_iso8601_utc(s):
    if not isinstance(s, str) or not _ISO_UTC_RE.match(s):
        return False
    norm = s[:-1] + '+00:00' if s.endswith('Z') else s
    try:
        dt = datetime.fromisoformat(norm)
    except ValueError:
        return False
    return dt.utcoffset() == timedelta(0)


def parse_answers_csv(raw_bytes, trials, *, valid_sittings=(1, 2)):
    """Validate and parse answers-<session>.csv strictly per section 10 and 11.1.

    Returns (ok: bool, parsed_by_trial: dict, errors: list[dict]).
    """
    raw = raw_bytes.encode('utf-8') if isinstance(raw_bytes, str) else bytes(raw_bytes)
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        return False, {}, [{'code': 'answers_invalid_utf8', 'detail': str(exc)}]
    if '\x00' in text:
        return False, {}, [{'code': 'answers_null_byte', 'detail': 'NUL byte in answers CSV'}]
    if '\r' in text:
        return False, {}, [{'code': 'answers_not_lf', 'detail': 'answers CSV must use LF line endings, not CR/CRLF'}]
    if not text:
        return False, {}, [{'code': 'answers_bad_header', 'detail': 'empty CSV file'}]

    rows = list(csv.reader(io.StringIO(text, newline='')))
    if not rows or rows[0] != ANSWERS_HEADER:
        return False, {}, [{
            'code': 'answers_bad_header',
            'expected': ANSWERS_HEADER,
            'got': rows[0] if rows else None,
        }]

    key_by_trial = {str(tr['trial']): tr for tr in trials}
    valid_sit_set = {int(s) for s in valid_sittings}
    parsed = {}
    errors = []
    seen = set()

    for line_no, row in enumerate(rows[1:], start=2):
        if len(row) != 5:
            errors.append({'code': 'answers_bad_row_width', 'line': line_no, 'columns': len(row)})
            continue
        trial, sitting_s, answer, saved_utc, note = row
        if trial in seen:
            errors.append({'code': 'duplicate_trial', 'line': line_no, 'trial': trial})
            continue
        seen.add(trial)
        if trial not in key_by_trial:
            errors.append({'code': 'extra_trial', 'line': line_no, 'trial': trial})
            continue

        tr_meta = key_by_trial[trial]
        row_ok = True

        if not sitting_s.isascii() or not sitting_s.isdigit() or sitting_s != str(int(sitting_s)):
            errors.append({'code': 'sitting_mismatch', 'line': line_no, 'trial': trial, 'got': sitting_s})
            row_ok = False
        else:
            sit_val = int(sitting_s)
            if sit_val not in valid_sit_set or sit_val != int(tr_meta['sitting']):
                errors.append({
                    'code': 'sitting_mismatch',
                    'line': line_no,
                    'trial': trial,
                    'expected': int(tr_meta['sitting']),
                    'got': sit_val,
                })
                row_ok = False

        if answer not in LEGAL_ANSWERS:
            errors.append({'code': 'invalid_answer', 'line': line_no, 'trial': trial, 'answer': answer})
            row_ok = False

        if saved_utc != '' and not _is_valid_iso8601_utc(saved_utc):
            errors.append({'code': 'invalid_saved_utc', 'line': line_no, 'trial': trial, 'saved_utc': saved_utc})
            row_ok = False

        if answer == 'void' and note.strip() == '':
            errors.append({'code': 'void_missing_note', 'line': line_no, 'trial': trial})
            row_ok = False

        if row_ok:
            parsed[trial] = {
                'trial': trial,
                'sitting': int(tr_meta['sitting']),
                'answer': answer,
                'saved_utc': saved_utc,
                'note': note,
            }

    missing = sorted(set(key_by_trial) - seen)
    if missing:
        missing_sits = sorted({int(key_by_trial[t]['sitting']) for t in missing})
        errors.append({
            'code': 'missing_trials',
            'count': len(missing),
            'sittings': missing_sits,
            'trials': missing[:20],
        })

    return len(errors) == 0, parsed, errors


# ----------------------------------------------------------------------------------------------------------------
# Preference mapping, voids & validity gates (11.2, UT11)
# ----------------------------------------------------------------------------------------------------------------
def preferred(trial, answer):
    """Map answer + ref_first to 'a' (shipped/REF), 'b' (alternative), 'tie', or 'void' (11.2)."""
    if answer not in LEGAL_ANSWERS:
        raise ValueError('illegal answer %r' % (answer,))
    if answer in ('tie', 'void'):
        return answer
    return 'a' if ((answer == 'first') == bool(trial['ref_first'])) else 'b'


def count_voids(trials, prefs, *, default_kinds=LK.ALL_KINDS):
    """Total voids and voids per kind sorted as ASCII strings (9.4, 11.1)."""
    kinds = sorted(set(default_kinds) | {str(tr['kind']) for tr in trials})
    by_kind = {k: 0 for k in kinds}
    total = 0
    for tr in trials:
        if prefs.get(tr['trial']) == 'void':
            by_kind[str(tr['kind'])] += 1
            total += 1
    return {'total': total, 'by_kind': by_kind}


def count_by_kind_safe(trials, prefs=None, *, default_kinds=LK.ALL_KINDS):
    """Per-kind trial counts safe for DISCARD/INCOMPLETE outputs (no test-arm preference leakage)."""
    kinds = sorted(set(default_kinds) | {str(tr['kind']) for tr in trials})
    out = {k: {'total': 0, 'non_void': 0, 'void': 0} for k in kinds}
    prefs = prefs or {}
    for tr in trials:
        k = str(tr['kind'])
        out[k]['total'] += 1
        tid = tr['trial']
        if tid in prefs:
            if prefs[tid] == 'void':
                out[k]['void'] += 1
            else:
                out[k]['non_void'] += 1
    return out


def evaluate_validity_gates(trials, prefs):
    """Evaluate G1, G2, G3 (VI only) and descriptive null T-C pairs (11.2)."""
    def nn(kind):
        return sum(1 for tr in trials if tr['kind'] == kind and prefs[tr['trial']] != 'void')

    def cnt(kind, pref_val):
        return sum(1 for tr in trials if tr['kind'] == kind and prefs[tr['trial']] == pref_val)

    n_vfs = nn('VF-S')
    n_vfr = nn('VF-R')
    a_vfs = cnt('VF-S', 'a')
    a_vfr = cnt('VF-R', 'a')
    n1 = n_vfs + n_vfr
    c1 = a_vfs + a_vfr
    g1_pass = (
        n1 > 0
        and c1 >= n1 - G1_MAX_MISS
        and a_vfs >= min(G1_MIN_PER_KIND, n_vfs)
        and a_vfr >= min(G1_MIN_PER_KIND, n_vfr)
    )

    n_vr = nn('VR')
    vr_ref = cnt('VR', 'a')
    vr_sdev = cnt('VR', 'b')
    vr_tie = cnt('VR', 'tie')
    g2_pass = (vr_ref >= G2_REF_MIN) and (vr_sdev <= G2_SDEV_MAX)

    n_id = nn('VI')
    vi_pref = cnt('VI', 'a') + cnt('VI', 'b')
    g3_pass = vi_pref <= G3_MAX

    null_tc = [tr for tr in trials if tr['kind'] == 'T-C' and bool(tr.get('null'))]
    n_null = sum(1 for tr in null_tc if prefs[tr['trial']] != 'void')
    pref_null = sum(1 for tr in null_tc if prefs[tr['trial']] in ('a', 'b'))

    failed = []
    if not g1_pass:
        failed.append('G1')
    if not g2_pass:
        failed.append('G2')
    if not g3_pass:
        failed.append('G3')

    return {
        'G1': {
            'n1': n1,
            'c1': c1,
            'vfs': a_vfs,
            'vfr': a_vfr,
            'vfs_n': n_vfs,
            'vfr_n': n_vfr,
            'pass': bool(g1_pass),
        },
        'G2': {
            'ref': vr_ref,
            'sdev': vr_sdev,
            'tie': vr_tie,
            'n': n_vr,
            'pass': bool(g2_pass),
        },
        'G3': {
            'n_id': n_id,
            'pref': vi_pref,
            'g3_max': G3_MAX,
            'pass': bool(g3_pass),
        },
        'null_pairs': {
            'n': n_null,
            'pref': pref_null,
        },
        'all_pass': len(failed) == 0,
        'failed_gates': failed,
    }


# ----------------------------------------------------------------------------------------------------------------
# Per-programme / alternative scoring, Appendix F split pairs & 'b' listing (11.3, 11.4, F.4)
# ----------------------------------------------------------------------------------------------------------------
def _aggregate_excerpt_trials(trials_of_alt, prefs):
    """Aggregate trials by excerpt (handles single-trial rule RE and two-trial Appendix F split pairs)."""
    by_ex = {}
    for tr in sorted(trials_of_alt, key=lambda r: (str(r['excerpt_or_panel_id']), int(r['sitting']), int(r['position']))):
        eid = str(tr['excerpt_or_panel_id'])
        p = prefs[tr['trial']]
        if p == 'void':
            continue
        by_ex.setdefault(eid, []).append((tr, p))

    n_ship = 0
    n_alt = 0
    n_tie = 0
    split_pairs = []
    for eid in sorted(by_ex):
        items = by_ex[eid]
        p_vals = [p for _tr, p in items]
        if len(p_vals) == 1:
            outcome = p_vals[0]
        else:
            if all(p == 'a' for p in p_vals):
                outcome = 'a'
            elif all(p == 'b' for p in p_vals):
                outcome = 'b'
            else:
                outcome = 'tie'
            if len(set(p_vals)) > 1:
                split_pairs.append({
                    'excerpt': eid,
                    'trials': [tr['trial'] for tr, _p in items],
                    'preferences': p_vals,
                })
        if outcome == 'a':
            n_ship += 1
        elif outcome == 'b':
            n_alt += 1
        else:
            n_tie += 1
    return n_ship, n_alt, n_tie, split_pairs


def _by_role_int(d):
    src = d or {}
    return {'2': int(src.get('2', src.get(2, 0))), '3': int(src.get('3', src.get(3, 0)))}


def _programme_metadata_list(key_doc, selection_doc):
    excerpts = key_doc.get('excerpts', [])
    ex_by_prog = {}
    for ex in excerpts:
        pidx = int(ex.get('programme_index', ex.get('programme')))
        ex_by_prog.setdefault(pidx, []).append(ex)

    if selection_doc is not None and selection_doc.get('programmes'):
        rows = []
        for p in sorted(selection_doc['programmes'], key=lambda r: int(r['index'])):
            pidx = int(p['index'])
            exs = ex_by_prog.get(pidx, [])
            ct = bool(p['c_tested'])
            if exs and 'c_tested' in exs[0]:
                ct = bool(exs[0]['c_tested'])
            rows.append({
                'programme_index': pidx,
                'block_id': str(p['block_id']),
                'frequency_khz': int(p['frequency_khz']),
                'programme_start_utc': str(p['start_utc']),
                'label': str(p.get('label', 'music-unknown')),
                'minutes': p.get('minutes'),
                'a_p': int(p.get('a_p', len(exs))),
                'n_final': int(p.get('n_final', len(exs))),
                'thin': bool(p.get('thin', len(exs) < MIN_PER)),
                'c_tested': ct,
            })
        return rows

    # Fallback when selection_doc is omitted (unit tests constructing key_doc directly)
    rows = []
    for pidx in sorted(ex_by_prog):
        exs = ex_by_prog[pidx]
        first = exs[0]
        n_ex = len(exs)
        rows.append({
            'programme_index': pidx,
            'block_id': str(first.get('block_id', 'block0')),
            'frequency_khz': int(first.get('frequency_khz', 6140)),
            'programme_start_utc': str(first.get('programme_start_utc', first.get('start_utc', ''))),
            'label': str(first.get('label', 'music-unknown')),
            'minutes': first.get('minutes'),
            'a_p': n_ex,
            'n_final': n_ex,
            'thin': n_ex < MIN_PER,
            'c_tested': bool(first.get('c_tested', False)),
        })
    return rows


def _score_programmes(prog_metas, excerpts_by_id, excerpts_by_prog, trials, prefs, r_hat_val):
    out = []
    for pm in prog_metas:
        pidx = pm['programme_index']
        exs = excerpts_by_prog.get(pidx, [])
        all_tc = [tr for tr in trials if int(tr['programme']) == pidx and tr['kind'] == 'T-C']
        all_te = [tr for tr in trials if int(tr['programme']) == pidx and tr['kind'] in ('T-E', 'T-E2')]

        if not all_tc:
            c_res = {
                'verdict': 'C_NOT_TESTED',
                'n': 0,
                'shipped': 0,
                'alt': 0,
                'tie': 0,
                'null_trials': 0,
                'p_noise_fail': None,
            }
        else:
            null_tc_cnt = sum(1 for tr in all_tc if bool(tr.get('null')))
            non_null_tc = [tr for tr in all_tc if not bool(tr.get('null'))]
            if not non_null_tc:
                c_res = {
                    'verdict': 'NOT_TESTABLE_IDENTICAL',
                    'n': 0,
                    'shipped': 0,
                    'alt': 0,
                    'tie': 0,
                    'null_trials': null_tc_cnt,
                    'p_noise_fail': None,
                }
            else:
                cs, ca, ctie, _ = _aggregate_excerpt_trials(non_null_tc, prefs)
                cn = cs + ca + ctie
                if cn == 0:
                    cv = 'NOT_MEASURED'
                    cp = None
                else:
                    cv = 'FAIL' if (ca - cs) >= TOL else 'PASS'
                    cp = p_noise_fail(cn, r_hat_val, tol=TOL)
                c_res = {
                    'verdict': cv,
                    'n': cn,
                    'shipped': cs,
                    'alt': ca,
                    'tie': ctie,
                    'null_trials': null_tc_cnt,
                    'p_noise_fail': cp,
                }

        if not all_te:
            e_res = {
                'verdict': 'NOT_MEASURED',
                'n': 0,
                'shipped': 0,
                'alt': 0,
                'tie': 0,
                'trials_te': 0,
                'split_pairs': [],
                'p_noise_fail': None,
            }
        else:
            es, ea, etie, split_pairs = _aggregate_excerpt_trials(all_te, prefs)
            en = es + ea + etie
            if en == 0:
                ev = 'NOT_MEASURED'
                ep = None
            else:
                ev = 'FAIL' if (ea - es) >= TOL else 'PASS'
                ep = p_noise_fail(en, r_hat_val, tol=TOL)
            e_res = {
                'verdict': ev,
                'n': en,
                'shipped': es,
                'alt': ea,
                'tie': etie,
                'trials_te': len(all_te),
                'split_pairs': split_pairs,
                'p_noise_fail': ep,
            }

        c_has = c_res['verdict'] in ('PASS', 'FAIL')
        e_has = e_res['verdict'] in ('PASS', 'FAIL')
        if c_res['verdict'] == 'FAIL' or e_res['verdict'] == 'FAIL':
            p_verd = 'FAIL'
        elif c_res['verdict'] == 'PASS' or e_res['verdict'] == 'PASS':
            p_verd = 'PASS'
        else:
            p_verd = 'NOT_MEASURED'

        if c_has and e_has:
            halves = 'BOTH'
        elif e_has and not c_has:
            halves = 'E_ONLY'
        elif c_has and not e_has:
            halves = 'C_ONLY'
        else:
            halves = 'NEITHER'

        # Null by construction: excerpts of C_TESTED programme with null_c == True, or non-C_TESTED?
        # Spec 4.3 / 6.7 / 11.6: "An excerpt in which S and C are identical is printed as null by construction"
        # In key.json, ex['null_c'] is True for C_TESTED identical excerpts (None if C_NOT_TESTED unless known).
        n_null_by_constr = sum(1 for ex in exs if ex.get('null_c') is True)
        if any(bool(tr.get('null')) for tr in all_tc):
            n_null_by_constr = max(n_null_by_constr, sum(1 for tr in all_tc if bool(tr.get('null'))))

        solved_2 = sum(int(ex.get('solved_slots', {}).get('2', 0)) for ex in exs)
        solved_3 = sum(int(ex.get('solved_slots', {}).get('3', 0)) for ex in exs)
        elig_2 = sum(int(ex.get('eligible_slots', {}).get('2', 0)) for ex in exs)
        elig_3 = sum(int(ex.get('eligible_slots', {}).get('3', 0)) for ex in exs)
        rm_s2 = sum(int(ex.get('m8lo_removed_solved', {}).get('2', 0)) for ex in exs)
        rm_s3 = sum(int(ex.get('m8lo_removed_solved', {}).get('3', 0)) for ex in exs)

        out.append({
            'programme_index': pidx,
            'block_id': pm['block_id'],
            'frequency_khz': pm['frequency_khz'],
            'programme_start_utc': pm['programme_start_utc'],
            'label': pm['label'],
            'minutes': pm['minutes'],
            'a_p': pm['a_p'],
            'thin': pm['thin'],
            'c_tested': pm['c_tested'],
            'n_excerpts': len(exs),
            'C': c_res,
            'E': e_res,
            'halves': halves,
            'programme_verdict': p_verd,
            'fill_slots': sum(int(ex.get('fill_slots', 0)) for ex in exs),
            'fill_m8lo': sum(int(ex.get('fill_m8lo', 0)) for ex in exs),
            'solved_slots': {'2': solved_2, '3': solved_3},
            'eligible_slots': {'2': elig_2, '3': elig_3},
            'm8lo_removed_fill': sum(int(ex.get('m8lo_removed_fill', 0)) for ex in exs),
            'm8lo_removed_solved': {'2': rm_s2, '3': rm_s3},
            'padded_groups': sum(int(ex.get('padded_groups', 0)) for ex in exs),
            'mixed_receiver': sum(int(ex.get('mixed_receiver', 0)) for ex in exs),
            'other_e8_f7': sum(int(ex.get('other_e8_f7', 0)) for ex in exs),
            'null_by_construction': n_null_by_constr,
        })
    return out


def _alt_preferences_list(trials, prefs, excerpts_by_id, prog_meta_by_idx):
    """Section 11.4: list EVERY answer 'b' on a non-null T-C, T-E, or T-E2 trial in (sitting, position) order."""
    out = []
    for tr in sorted(trials, key=lambda r: (int(r['sitting']), int(r['position']))):
        kind = tr['kind']
        if kind not in ('T-C', 'T-E', 'T-E2') or bool(tr.get('null')):
            continue
        if prefs[tr['trial']] != 'b':
            continue
        eid = tr['excerpt_or_panel_id']
        ex = excerpts_by_id.get(eid, {})
        pm = prog_meta_by_idx.get(int(tr['programme']), {})
        alt = 'C' if kind == 'T-C' else 'E'
        c0 = ex.get('c0')
        c0_i = int(c0) if c0 is not None else None
        out.append({
            'trial': tr['trial'],
            'sitting': int(tr['sitting']),
            'position': int(tr['position']),
            'excerpt': eid,
            'block_id': ex.get('block_id', pm.get('block_id')),
            'frequency_khz': int(ex['frequency_khz']) if 'frequency_khz' in ex else pm.get('frequency_khz'),
            'programme_start_utc': ex.get('programme_start_utc', ex.get('start_utc', pm.get('programme_start_utc'))),
            'alternative': alt,
            'c0': c0_i,
            'counters': list(range(c0_i, c0_i + K.WG)) if c0_i is not None else None,
            'statuses': list(ex.get('statuses', [])),
            'gap_words': int(ex.get('gap_words', 0)),
            'fill_slots': int(ex.get('fill_slots', 0)),
            'solved_slots': _by_role_int(ex.get('solved_slots')),
            'fill_m8lo': int(ex.get('fill_m8lo', 0)),
            'm8lo_removed_fill': int(ex.get('m8lo_removed_fill', 0)),
            'm8lo_removed_solved': _by_role_int(ex.get('m8lo_removed_solved')),
            'padded_groups': int(ex.get('padded_groups', 0)),
            'mixed_receiver': int(ex.get('mixed_receiver', 0)),
            'e_gain': ex.get('e_gain') if alt == 'E' else None,
            'l_s_db': ex.get('l_s_db') if alt == 'E' else None,
            'l_e_db': ex.get('l_e_db') if alt == 'E' else None,
        })
    return out


# ----------------------------------------------------------------------------------------------------------------
# Session line, external readouts & condition2 (11.6, Appendix C)
# ----------------------------------------------------------------------------------------------------------------
def compute_condition2(status, total_excerpts, programmes, n_info):
    """Exact CONDITION2_LISTEN decision tree of 11.6 and FC11."""
    if status != 'VALID':
        return 'NOT_MEASURED', 'NOT_MEASURED (status %s)' % status
    if int(total_excerpts) < N_EX:
        return 'NOT_MEASURED', 'NOT_MEASURED (supplementary: %d excerpts of %d)' % (int(total_excerpts), N_EX)
    if not programmes or all(p['programme_verdict'] == 'NOT_MEASURED' for p in programmes):
        return 'NOT_MEASURED', 'NOT_MEASURED (no verdict)'
    if int(n_info) < N_C_MIN:
        return 'NOT_MEASURED', 'NOT_MEASURED (conceal-only half under-sampled: %d informative of %d)' % (int(n_info), N_C_MIN)
    if any(p['programme_verdict'] == 'FAIL' for p in programmes):
        return 'FAIL', 'FAIL'
    return 'PASS', 'PASS'


def _verify_report_for_readout(out_root, bid, expected_report_sha):
    bdir = Path(out_root) / str(bid)
    rpath = bdir / 'report.json'
    if not rpath.is_file():
        raise Refusal(['manifest_mismatch'], {'what': 'replay report.json missing for score readout', 'block_id': bid}, run_level=True)
    rraw = rpath.read_bytes()
    if expected_report_sha is not None:
        got = contract.sha256_bytes(rraw)
        if got != expected_report_sha:
            raise Refusal(['manifest_mismatch'], {
                'what': 'replay report.json sha256 differs from recorded replay_sha256',
                'block_id': bid,
                'expected': expected_report_sha,
                'got': got,
            }, run_level=True)
    try:
        return bdir, json.loads(rraw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise Refusal(['manifest_mismatch'], {'what': 'malformed report.json: %s' % exc, 'block_id': bid}, run_level=True)


def load_music_qualified(selection_doc, out_root=None, music_qualified_by_freq=None):
    """Read music_qualified {n, m} per frequency, verifying hashes when reading OUTROOT."""
    if selection_doc is None:
        return {}
    freqs = selection_doc.get('frequencies', {})
    rhashes = selection_doc.get('replay_sha256', {})
    override = music_qualified_by_freq or {}
    out = {}
    for k_str in sorted(freqs, key=lambda x: int(x)):
        khz = int(k_str)
        fentry = freqs[k_str]
        if khz in override:
            v = override[khz]
            out[khz] = {'n': int(v['n']), 'm': int(v['m'])}
            continue
        if k_str in override:
            v = override[k_str]
            out[khz] = {'n': int(v['n']), 'm': int(v['m'])}
            continue
        if isinstance(fentry.get('music_qualified'), dict):
            v = fentry['music_qualified']
            out[khz] = {'n': int(v['n']), 'm': int(v['m'])}
            continue
        if out_root is None:
            out[khz] = None
            continue

        measured_bids = fentry.get('measured', [])
        if not measured_bids:
            out[khz] = {'n': 0, 'm': 0}
            continue

        n_sum = 0
        m_sum = 0
        found_all = True
        for bid in measured_bids:
            exp_rsha = (rhashes.get(bid) or {}).get('report.json')
            bdir, rep = _verify_report_for_readout(out_root, bid, exp_rsha)
            rf_entry = (rep.get('frequencies') or {}).get(k_str) or {}
            c12_mq = ((rf_entry.get('checks') or {}).get('C12') or {}).get('music', {}).get('music_qualified')
            if isinstance(c12_mq, dict) and 'n' in c12_mq and 'm' in c12_mq:
                n_sum += int(c12_mq['n'])
                m_sum += int(c12_mq['m'])
                continue
            cov_name = 'coverage_%d.json' % khz
            cov_path = bdir / cov_name
            cov_listed = (rf_entry.get('outputs') or {}).get(cov_name)
            if cov_listed is not None:
                if not cov_path.is_file():
                    raise Refusal(['manifest_mismatch'], {
                        'what': 'coverage json listed in report.json outputs is missing',
                        'block_id': bid,
                        'file': cov_name,
                    }, run_level=True)
                craw = cov_path.read_bytes()
                if contract.sha256_bytes(craw) != cov_listed:
                    raise Refusal(['manifest_mismatch'], {
                        'what': 'coverage json sha256 differs from report.json outputs',
                        'block_id': bid,
                        'file': cov_name,
                    }, run_level=True)
                cov_doc = json.loads(craw.decode('utf-8'))
                mq = (cov_doc.get('music') or {}).get('music_qualified')
                if isinstance(mq, dict) and 'n' in mq and 'm' in mq:
                    n_sum += int(mq['n'])
                    m_sum += int(mq['m'])
                    continue
            found_all = False
            break
        out[khz] = {'n': n_sum, 'm': m_sum} if found_all else None
    return out


def load_role1_readout(freq_list, role1_dir=None):
    """Section 4.2 item 5 and 11.6: read rr_result and rr_sentence from role1_truth_<kHz>.json if present."""
    out = {}
    for khz in sorted({int(f) for f in freq_list}):
        if role1_dir is not None:
            rpath = Path(role1_dir) / ('role1_truth_%d.json' % khz)
            if rpath.is_file():
                try:
                    doc = json.loads(rpath.read_text(encoding='utf-8'))
                except (OSError, ValueError, UnicodeDecodeError) as exc:
                    raise Refusal(['role1_truth_malformed'], {'path': str(rpath), 'error': str(exc)}, run_level=True)
                if not isinstance(doc, dict) or not isinstance(doc.get('rr_result'), str) or not isinstance(doc.get('rr_sentence'), str):
                    raise Refusal(['role1_truth_malformed'], {'path': str(rpath), 'what': 'missing rr_result or rr_sentence'}, run_level=True)
                out[khz] = {'rr_result': doc['rr_result'], 'rr_sentence': doc['rr_sentence']}
                continue
        out[khz] = {'rr_result': None, 'rr_sentence': ROLE1_ABSENT_TEXT}
    return out


def _strata_counts_from_selection(key_doc, selection_doc):
    src = selection_doc['excerpts'] if (selection_doc and selection_doc.get('excerpts')) else key_doc.get('excerpts', [])
    if src and all('S1_m8hi' in ex for ex in src):
        return {
            's1_m8hi': sum(int(ex['S1_m8hi']) for ex in src),
            's1_idle': sum(int(ex['S1_idle']) for ex in src),
            's1_m8lo': sum(int(ex['S1_m8lo']) for ex in src),
        }
    if selection_doc and selection_doc.get('programmes'):
        progs = selection_doc['programmes']
        if progs and all('S1_m8hi' in p for p in progs):
            return {
                's1_m8hi': sum(int(p['S1_m8hi']) for p in progs),
                's1_idle': sum(int(p['S1_idle']) for p in progs),
                's1_m8lo': sum(int(p['S1_m8lo']) for p in progs),
            }
    return {'s1_m8hi': 0, 's1_idle': 0, 's1_m8lo': 0}


def _excerpt_totals(key_doc, selection_doc):
    src = selection_doc['excerpts'] if (selection_doc and selection_doc.get('excerpts')) else key_doc.get('excerpts', [])
    return {
        'fill_m8lo': sum(int(ex.get('fill_m8lo', 0)) for ex in src),
        'm8lo_removed_fill': sum(int(ex.get('m8lo_removed_fill', 0)) for ex in src),
        'm8lo_removed_solved': {
            '2': sum(int((ex.get('m8lo_removed_solved') or {}).get('2', 0)) for ex in src),
            '3': sum(int((ex.get('m8lo_removed_solved') or {}).get('3', 0)) for ex in src),
        },
        'padded_groups': sum(int(ex.get('padded_groups', 0)) for ex in src),
        'mixed_receiver': sum(int(ex.get('mixed_receiver', 0)) for ex in src),
        'other_e8_f7': sum(int(ex.get('other_e8_f7', 0)) for ex in src),
    }


def _n3_sample(key_doc, selection_doc):
    if selection_doc is not None and isinstance(selection_doc.get('n3_solved_sample'), dict):
        ns = selection_doc['n3_solved_sample']
        return {'solved': int(ns['solved']), 'eligible': int(ns['eligible'])}
    src = key_doc.get('excerpts', [])
    solved = sum(int(sum(_by_role_int(ex.get('solved_slots')).values())) for ex in src)
    elig = sum(int(sum(_by_role_int(ex.get('eligible_slots')).values())) for ex in src)
    return {'solved': solved, 'eligible': elig}


def _build_frequencies_summary(selection_doc, prog_metas, music_q_map, role1_map):
    if selection_doc is not None and selection_doc.get('frequencies'):
        freqs_doc = selection_doc['frequencies']
        mr_all = selection_doc.get('mixed_receiver_all', [])
        freq_ints = sorted(int(k) for k in freqs_doc)
    else:
        freq_ints = sorted({int(pm['frequency_khz']) for pm in prog_metas})
        freqs_doc = {}
        mr_all = []

    out = []
    for khz in freq_ints:
        fe = freqs_doc.get(str(khz), {})
        mq = music_q_map.get(khz)
        mcaveat = MUSIC_CAVEAT_TEMPLATE.format(n=mq['n'], m=mq['m']) if mq is not None else None
        r1 = role1_map.get(khz, {'rr_result': None, 'rr_sentence': ROLE1_ABSENT_TEXT})
        mr_freq = [
            {
                'block_id': str(item['block_id']),
                'mixed_receiver': int(item['mixed_receiver']),
                'complete_in': int(item['complete_in']),
            }
            for item in mr_all
            if int(item['frequency_khz']) == khz
        ]
        out.append({
            'frequency_khz': khz,
            'blocks_measured': {
                'n': int(fe.get('blocks_measured', 0)),
                'm': int(fe.get('blocks_total', 0)),
            },
            'music_qualified': mq,
            'music_caveat': mcaveat,
            'mixed_receiver_all': mr_freq,
            'rr_result': r1['rr_result'],
            'rr_sentence': r1['rr_sentence'],
        })
    return out


def _families_summary(programmes, unused, status):
    all_present = sorted({str(p['label']) for p in programmes} | {str(u['label']) for u in unused if u.get('label')})
    if status != 'VALID':
        return {'present': all_present, 'listened': [], 'present_not_listened': all_present}
    listened = sorted({str(p['label']) for p in programmes if p['programme_verdict'] != 'NOT_MEASURED'})
    not_listened = sorted(set(all_present) - set(listened))
    return {'present': all_present, 'listened': listened, 'present_not_listened': not_listened}


def _format_session_line(res):
    """Build the single multi-clause session line group containing every section 11.6 item."""
    lines = []
    lines.append('CONDITION2_LISTEN = %s | %s' % (res['condition2_detail'], res['listener_statement']))

    if res['status'] == 'VALID' and res['condition2_listen'] == 'NOT_MEASURED' and res['programmes']:
        # L1: when under-sampled or supplementary, print E-half verdicts first, then C-half verdicts (FAIL included)
        e_parts = ['p%d:%s(%d/%d/%d)' % (p['programme_index'], p['E']['verdict'], p['E']['shipped'], p['E']['alt'], p['E']['tie'])
                   for p in res['programmes']]
        c_parts = ['p%d:%s(%d/%d/%d)' % (p['programme_index'], p['C']['verdict'], p['C']['shipped'], p['C']['alt'], p['C']['tie'])
                   for p in res['programmes']]
        lines.append('halves_beside_not_measured: E_halves=[%s] C_halves=[%s]' % (', '.join(e_parts), ', '.join(c_parts)))

    pl = res['programmes_listened']
    hc = res['halves_count']
    c_only_txt = (' C_ONLY=%d' % hc['c_only']) if hc.get('c_only') else ''
    lines.append(
        'programmes_listened: %d of K=%d | halves: BOTH=%d E_ONLY=%d NEITHER=%d%s | C_TESTED=%d | '
        'n_info=%d of N_C_MIN=%d | total_excerpts=%d of %d%s | null_by_construction=%d' % (
            pl['k'], pl['K'], hc['both'], hc['e_only'], hc['neither'], c_only_txt, res['c_tested_programmes'],
            res['n_info'], res['n_c_min'], res['total_excerpts'], N_EX,
            ' (SUPPLEMENTARY)' if res['supplementary'] else '',
            res['null_by_construction_total'],
        )
    )

    if res['programmes']:
        prog_bits = []
        for p in res['programmes']:
            prog_bits.append(
                'p%d(%s:%s C=%s[n=%d,null=%d] E=%s[n=%d] verdict=%s)' % (
                    p['programme_index'], p['label'], p['halves'],
                    p['C']['verdict'], p['C']['n'], p['null_by_construction'],
                    p['E']['verdict'], p['E']['n'], p['programme_verdict'],
                )
            )
        lines.append('per_programme_counts: ' + '; '.join(prog_bits))

    fam = res['families']
    lines.append(
        'families: listened=[%s] present_not_listened=[%s]' % (
            ', '.join(fam['listened']) or 'none',
            ', '.join(fam['present_not_listened']) or 'none',
        )
    )

    lines.append(
        'qualifiers: unused=%d refused=%d thin_programmes=%d' % (
            len(res['unused']), len(res['refused']), len(res['thin_programmes']),
        )
    )
    if res['unused']:
        lines.append('unused: ' + '; '.join(
            '%s %d kHz %s (%s)' % (u.get('block_id', '?'), int(u.get('frequency_khz', 0)), u.get('start_utc', ''), u.get('reason', ''))
            for u in res['unused']
        ))
    if res['refused']:
        lines.append('refused: ' + '; '.join(
            '%s %d kHz (%s)' % (r.get('block_id', '?'), int(r.get('frequency_khz', 0)), ','.join(r.get('reasons', [])))
            for r in res['refused']
        ))

    vk_str = ' '.join('%s=%d' % (k, v) for k, v in sorted(res['voids']['by_kind'].items()))
    lines.append('voids: total=%d (%s)' % (res['voids']['total'], vk_str))

    if res['r_hat'] is not None:
        rh = res['r_hat']
        lines.append(
            'r_hat: %.4f (upper95=%.4f, n_id=%d, pref=%d) | null_r_hat=%s (n_null=%d, pref_null=%d)' % (
                0.0 if rh['value'] is None else rh['value'],
                0.0 if rh['upper95'] is None else rh['upper95'],
                res['validity']['G3']['n_id'], res['validity']['G3']['pref'],
                'None' if rh['null_value'] is None else ('%.4f' % rh['null_value']),
                res['validity']['null_pairs']['n'], res['validity']['null_pairs']['pref'],
            )
        )

    et = res['excerpt_totals']
    st = res['strata']
    lines.append(
        'excerpt_totals: fill_m8lo=%d m8lo_removed_fill=%d m8lo_removed_solved=(%d,%d) '
        'padded_groups=%d mixed_receiver=%d other_e8_f7=%d | strata: S1_m8hi=%d S1_idle=%d S1_m8lo=%d' % (
            et['fill_m8lo'], et['m8lo_removed_fill'],
            et['m8lo_removed_solved']['2'], et['m8lo_removed_solved']['3'],
            et['padded_groups'], et['mixed_receiver'], et['other_e8_f7'],
            st['s1_m8hi'], st['s1_idle'], st['s1_m8lo'],
        )
    )

    for fr in res['frequencies']:
        bm = fr['blocks_measured']
        mq_txt = fr['music_caveat'] if fr['music_caveat'] is not None else 'music_qualified: not present'
        mr_txt = ', '.join(
            '%s:%d/%d' % (m['block_id'], m['mixed_receiver'], m['complete_in'])
            for m in fr['mixed_receiver_all']
        ) or 'none'
        rr_txt = ('%s %s' % (fr['rr_result'], fr['rr_sentence'])) if fr['rr_result'] is not None else fr['rr_sentence']
        lines.append(
            'frequency %d kHz: %d of %d blocks measured | %s | mixed_receiver_all=[%s] | %s' % (
                fr['frequency_khz'], bm['n'], bm['m'], mq_txt, mr_txt, rr_txt,
            )
        )

    n3s = res['n3_solved_sample']
    lines.append(
        'listen.n3_solved_sample: %d solved of %d eligible slots (sample over excerpt windows; outside every coverage sum)' % (
            n3s['solved'], n3s['eligible'],
        )
    )

    pan = res['panel']
    if int(res['attempt']) == 2 or pan.get('label'):
        lines.append('panel: list=%s panel_fresh=%d %s' % (pan['list'], pan['panel_fresh'], pan.get('label') or ''))

    return '\n'.join(lines)


# ----------------------------------------------------------------------------------------------------------------
# Core scoring function & deterministic report formatter (11.1-11.8, Appendix C)
# ----------------------------------------------------------------------------------------------------------------
def score_answers(key_doc, answers_raw, *, selection_doc=None, key_sha256=None, selection_sha256=None,
                  answers_sha256=None, out_root=None, role1_dir=None, music_qualified_by_freq=None):
    """Score answers CSV against key_doc (+ optional selection_doc) -> Appendix C listen-result.json dict."""
    if not isinstance(key_doc, dict) or key_doc.get('pilot') is True:
        raise Refusal(['pilot_key_in_registered_score'], {
            'what': 'registered score requires a non-pilot key.json',
        }, run_level=True)
    trials = key_doc.get('trials')
    if not isinstance(trials, list) or not trials:
        raise LS.BuildCheckFailed('B17', {'what': 'key.json lacks trials list'})

    if 'order_sha256' in key_doc and key_doc['order_sha256']:
        order_sha = LK.verify_trial_order(key_doc, key_doc['order_sha256'])
    else:
        order_sha = LK.trial_order_sha256(trials)

    raw_ans = answers_raw.encode('utf-8') if isinstance(answers_raw, str) else bytes(answers_raw)
    ans_sha = answers_sha256 or contract.sha256_bytes(raw_ans)
    key_sha = key_sha256 or contract.sha256_bytes(contract.dumps_json(key_doc).encode('ascii'))
    if selection_sha256 is not None:
        sel_sha = selection_sha256
    elif selection_doc is not None:
        sel_sha = contract.sha256_bytes(LS.selection_bytes(selection_doc))
    else:
        sel_sha = key_doc.get('selection_sha256')

    attempt = int(key_doc.get('attempt', 1))
    panel_list = key_doc.get('panel_list', '5.3' if attempt == 2 else '5.1')
    panel_fresh = int(key_doc.get('panel_fresh', LPN.ATTEMPT2_PANEL_FRESH if attempt == 2 else 10))
    panel_label = LPN.ATTEMPT2_LABEL if attempt == 2 else None

    prog_metas = _programme_metadata_list(key_doc, selection_doc)
    prog_meta_by_idx = {pm['programme_index']: pm for pm in prog_metas}
    excerpts_list = key_doc.get('excerpts', [])
    excerpts_by_id = {str(ex['id']): ex for ex in excerpts_list}
    excerpts_by_prog = {}
    for ex in excerpts_list:
        excerpts_by_prog.setdefault(int(ex.get('programme_index', ex.get('programme'))), []).append(ex)
    total_excerpts = int(selection_doc['total']) if (selection_doc is not None and 'total' in selection_doc) else len(excerpts_list)
    supplementary = bool(total_excerpts < N_EX)
    k_total = int(selection_doc['K']) if (selection_doc is not None and 'K' in selection_doc) else len(prog_metas)

    unused = list(selection_doc.get('unused', [])) if selection_doc is not None else []
    refused = list(selection_doc.get('refused', [])) if selection_doc is not None else []
    music_q_map = load_music_qualified(selection_doc, out_root=out_root, music_qualified_by_freq=music_qualified_by_freq)
    freq_ints = sorted({int(k) for k in music_q_map} | {pm['frequency_khz'] for pm in prog_metas})
    role1_map = load_role1_readout(freq_ints, role1_dir=role1_dir)
    frequencies = _build_frequencies_summary(selection_doc, prog_metas, music_q_map, role1_map)

    n3_sample = _n3_sample(key_doc, selection_doc)
    ex_totals = _excerpt_totals(key_doc, selection_doc)
    strata = _strata_counts_from_selection(key_doc, selection_doc)

    ok, parsed, errors = parse_answers_csv(raw_ans, trials, valid_sittings=(1, 2))
    if not ok:
        status = 'INCOMPLETE'
        reason = ', '.join(sorted({e['code'] for e in errors}))
        voids = count_voids(trials, {})
        counts_safe = count_by_kind_safe(trials, {})
        c2, c2_detail = compute_condition2(status, total_excerpts, [], 0)
        fam = _families_summary(prog_metas, unused, status)
        result = {
            'status': status,
            'reason': reason,
            'key_sha256': key_sha,
            'order_sha256': order_sha,
            'selection_sha256': sel_sha,
            'answers_sha256': ans_sha,
            'attempt': attempt,
            'voids': voids,
            'counts_by_kind': counts_safe,
            'validity': None,
            'r_hat': None,
            'programmes': [],
            'alt_preferences': [],
            'condition2_listen': c2,
            'condition2_detail': c2_detail,
            'n_info': 0,
            'n_c_min': N_C_MIN,
            'n3_solved_sample': n3_sample,
            'panel': {'list': panel_list, 'panel_fresh': panel_fresh, 'label': panel_label},
            'session_line': '',
            'listener_statement': LISTENER_STATEMENT,
            'supplementary': supplementary,
            'programmes_listened': {'k': 0, 'K': k_total},
            'halves_count': {'both': 0, 'e_only': 0, 'neither': len(prog_metas), 'c_only': 0},
            'c_tested_programmes': sum(1 for pm in prog_metas if pm['c_tested']),
            'null_by_construction_total': 0,
            'families': fam,
            'unused': unused,
            'refused': refused,
            'thin_programmes': [],
            'qualifiers': [],
            'total_excerpts': total_excerpts,
            'excerpt_totals': ex_totals,
            'frequencies': frequencies,
            'strata': strata,
            'position_bias': None,
            'custody_action': 'withhold_key_and_selection',
            'structure_errors': errors,
            'disposition_note': 'INCOMPLETE: key.json and selection.json remain withheld under _internal/ (9.7 item 2).',
        }
        result['session_line'] = _format_session_line(result)
        return _to_jsonable(result)

    prefs = {tr['trial']: preferred(tr, parsed[tr['trial']]['answer']) for tr in trials}
    voids = count_voids(trials, prefs)
    counts_safe = count_by_kind_safe(trials, prefs)

    discard_reason = None
    discard_disp = ''
    validity = None
    if voids['total'] > VOID_MAX:
        discard_reason = 'too many unjudged trials'
        if attempt == 2:
            discard_disp = 'Attempt 2 DISCARD: condition 2 reads NOT_MEASURED; owner decides by a numbered amendment (11.8 item 3).'
        else:
            discard_disp = 'DISCARD (void limit exceeded): key and selection withheld; one follow-up allowed with follow_up_reason committed first (9.7, 11.8).'
    else:
        validity = evaluate_validity_gates(trials, prefs)
        if not validity['all_pass']:
            discard_reason = 'too coarse (%s)' % ', '.join(validity['failed_gates'])
            if attempt == 2:
                discard_disp = 'Attempt 2 DISCARD: condition 2 reads NOT_MEASURED; owner decides by a numbered amendment (11.8 item 3).'
            else:
                discard_disp = 'DISCARD (failed validity gate %s): key and selection withheld; follow-up requires explicit owner decision (9.7, 11.8).' % ','.join(validity['failed_gates'])

    if discard_reason is not None:
        status = 'DISCARD'
        reason = discard_reason
        c2, c2_detail = compute_condition2(status, total_excerpts, [], 0)
        fam = _families_summary(prog_metas, unused, status)
        disp = discard_disp
        result = {
            'status': status,
            'reason': reason,
            'key_sha256': key_sha,
            'order_sha256': order_sha,
            'selection_sha256': sel_sha,
            'answers_sha256': ans_sha,
            'attempt': attempt,
            'voids': voids,
            'counts_by_kind': counts_safe,
            'validity': validity,
            'r_hat': None,
            'programmes': [],
            'alt_preferences': [],
            'condition2_listen': c2,
            'condition2_detail': c2_detail,
            'n_info': 0,
            'n_c_min': N_C_MIN,
            'n3_solved_sample': n3_sample,
            'panel': {'list': panel_list, 'panel_fresh': panel_fresh, 'label': panel_label},
            'session_line': '',
            'listener_statement': LISTENER_STATEMENT,
            'supplementary': supplementary,
            'programmes_listened': {'k': 0, 'K': k_total},
            'halves_count': {'both': 0, 'e_only': 0, 'neither': len(prog_metas), 'c_only': 0},
            'c_tested_programmes': sum(1 for pm in prog_metas if pm['c_tested']),
            'null_by_construction_total': 0,
            'families': fam,
            'unused': unused,
            'refused': refused,
            'thin_programmes': [],
            'qualifiers': [],
            'total_excerpts': total_excerpts,
            'excerpt_totals': ex_totals,
            'frequencies': frequencies,
            'strata': strata,
            'position_bias': None,
            'custody_action': 'withhold_key_and_selection',
            'structure_errors': [],
            'disposition_note': disp,
        }
        result['session_line'] = _format_session_line(result)
        return _to_jsonable(result)

    # VALID session (11.3 - 11.8)
    n_id = validity['G3']['n_id']
    pref_id = validity['G3']['pref']
    r_hat_val = (pref_id / n_id) if n_id > 0 else None
    upper95 = clopper_pearson_upper95(pref_id, n_id)
    n_null = validity['null_pairs']['n']
    pref_null = validity['null_pairs']['pref']
    null_val = (pref_null / n_null) if n_null > 0 else None
    null_upper95 = clopper_pearson_upper95(pref_null, n_null)
    r_hat_doc = {
        'value': r_hat_val,
        'upper95': upper95,
        'null_value': null_val,
        'null_upper95': null_upper95,
    }

    programmes = _score_programmes(prog_metas, excerpts_by_id, excerpts_by_prog, trials, prefs, r_hat_val)
    alt_prefs = _alt_preferences_list(trials, prefs, excerpts_by_id, prog_meta_by_idx)

    n_info = sum(p['C']['n'] for p in programmes if p['c_tested'])
    c2, c2_detail = compute_condition2('VALID', total_excerpts, programmes, n_info)

    k_listened = sum(1 for p in programmes if p['programme_verdict'] != 'NOT_MEASURED')
    halves_count = {
        'both': sum(1 for p in programmes if p['halves'] == 'BOTH'),
        'e_only': sum(1 for p in programmes if p['halves'] == 'E_ONLY'),
        'neither': sum(1 for p in programmes if p['halves'] == 'NEITHER'),
        'c_only': sum(1 for p in programmes if p['halves'] == 'C_ONLY'),
    }
    thin_progs = [
        {
            'programme_index': p['programme_index'],
            'block_id': p['block_id'],
            'frequency_khz': p['frequency_khz'],
            'programme_start_utc': p['programme_start_utc'],
            'n_excerpts': p['n_excerpts'],
            'a_p': p['a_p'],
        }
        for p in programmes
        if p['thin']
    ]
    qualifiers = (
        [{'kind': 'unused', **dict(u)} for u in unused]
        + [{'kind': 'refused', **dict(r)} for r in refused]
        + [{'kind': 'thin', **dict(tp)} for tp in thin_progs]
    )
    if supplementary:
        qualifiers.append({'kind': 'supplementary', 'total_excerpts': total_excerpts, 'n_ex': N_EX})

    non_tie_ans = [parsed[tr['trial']]['answer'] for tr in trials if parsed[tr['trial']]['answer'] in ('first', 'second')]
    n_first = sum(1 for a in non_tie_ans if a == 'first')
    pos_bias = {
        'first': n_first,
        'second': len(non_tie_ans) - n_first,
        'total_non_tie': len(non_tie_ans),
        'first_share_among_non_tie': (n_first / len(non_tie_ans)) if non_tie_ans else None,
    }

    if supplementary:
        disp = 'SUPPLEMENTARY (< 20 excerpts): never reported as condition 2 (11.8 item 4).'
    elif c2 == 'FAIL':
        disp = 'FAIL stands for this session; at most one follow-up on new excerpts (attempt 2) allowed (11.8).'
    elif c2 == 'PASS':
        disp = 'VALID PASS: key.json and selection.json published (9.7 item 1, 12).'
    else:
        disp = 'VALID (%s): key.json and selection.json published (9.7 item 1).' % c2_detail

    result = {
        'status': 'VALID',
        'reason': 'ok',
        'key_sha256': key_sha,
        'order_sha256': order_sha,
        'selection_sha256': sel_sha,
        'answers_sha256': ans_sha,
        'attempt': attempt,
        'voids': voids,
        'counts_by_kind': counts_safe,
        'validity': validity,
        'r_hat': r_hat_doc,
        'programmes': programmes,
        'alt_preferences': alt_prefs,
        'condition2_listen': c2,
        'condition2_detail': c2_detail,
        'n_info': n_info,
        'n_c_min': N_C_MIN,
        'n3_solved_sample': n3_sample,
        'panel': {'list': panel_list, 'panel_fresh': panel_fresh, 'label': panel_label},
        'session_line': '',
        'listener_statement': LISTENER_STATEMENT,
        'supplementary': supplementary,
        'programmes_listened': {'k': k_listened, 'K': k_total},
        'halves_count': halves_count,
        'c_tested_programmes': sum(1 for p in programmes if p['c_tested']),
        'null_by_construction_total': sum(p['null_by_construction'] for p in programmes),
        'families': _families_summary(programmes, unused, 'VALID'),
        'unused': unused,
        'refused': refused,
        'thin_programmes': thin_progs,
        'qualifiers': qualifiers,
        'total_excerpts': total_excerpts,
        'excerpt_totals': ex_totals,
        'frequencies': frequencies,
        'strata': strata,
        'position_bias': pos_bias,
        'custody_action': 'publish_key_and_selection',
        'structure_errors': [],
        'disposition_note': disp,
    }
    result['session_line'] = _format_session_line(result)
    return _to_jsonable(result)


def _to_jsonable(x):
    if isinstance(x, dict):
        return {str(k): _to_jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_to_jsonable(v) for v in x]
    return x


def result_bytes(result_doc):
    """Canonical deterministic listen-result.json bytes: sorted keys, indent 1, ASCII, LF."""
    return contract.dumps_json(result_doc).encode('ascii')


def format_score_report(result_doc):
    """Deterministic printed summary table of listen-result.json (11.7)."""
    lines = [
        'status: %s (%s)' % (result_doc['status'], result_doc['reason']),
        'attempt: %d  key_sha256: %s  order_sha256: %s' % (
            result_doc['attempt'], result_doc['key_sha256'], result_doc['order_sha256'],
        ),
        'voids: total=%d (%s)' % (
            result_doc['voids']['total'],
            ' '.join('%s=%d' % (k, v) for k, v in sorted(result_doc['voids']['by_kind'].items())),
        ),
    ]
    val = result_doc.get('validity')
    if val is not None:
        g1, g2, g3, npd = val['G1'], val['G2'], val['G3'], val['null_pairs']
        lines.append(
            'validity: G1=%s(c1=%d/%d,vfs=%d,vfr=%d) G2=%s(ref=%d,sdev=%d,tie=%d) '
            'G3=%s(pref=%d/%d) null_pairs=(pref=%d/%d)' % (
                g1['pass'], g1['c1'], g1['n1'], g1['vfs'], g1['vfr'],
                g2['pass'], g2['ref'], g2['sdev'], g2['tie'],
                g3['pass'], g3['pref'], g3['n_id'],
                npd['pref'], npd['n'],
            )
        )
    if result_doc['status'] != 'VALID':
        cbk = result_doc.get('counts_by_kind') or {}
        lines.append('counts_by_kind (sealed arms withheld): ' + ' '.join(
            '%s=%d(void=%d)' % (k, v['total'], v['void']) for k, v in sorted(cbk.items())
        ))
    else:
        for p in result_doc['programmes']:
            c, e = p['C'], p['E']
            c_pn = 'None' if c['p_noise_fail'] is None else ('%.6f' % c['p_noise_fail'])
            e_pn = 'None' if e['p_noise_fail'] is None else ('%.6f' % e['p_noise_fail'])
            lines.append(
                'prog %d (%s %d kHz %s %s%s): C=%s(n=%d s=%d a=%d t=%d null=%d pnf=%s) '
                'E=%s(n=%d s=%d a=%d t=%d te_trials=%d split=%d pnf=%s) halves=%s verdict=%s' % (
                    p['programme_index'], p['block_id'], p['frequency_khz'], p['programme_start_utc'],
                    p['label'], ' THIN' if p['thin'] else '',
                    c['verdict'], c['n'], c['shipped'], c['alt'], c['tie'], c['null_trials'], c_pn,
                    e['verdict'], e['n'], e['shipped'], e['alt'], e['tie'], e['trials_te'], len(e['split_pairs']), e_pn,
                    p['halves'], p['programme_verdict'],
                )
            )
        lines.append('alt_preferences (%d):' % len(result_doc['alt_preferences']))
        for row in result_doc['alt_preferences']:
            lines.append(
                '  %s sit=%d pos=%d %s %s %d kHz %s alt=%s c0=%s statuses=%s gap=%d fill=%d solved=%s '
                'fill_m8lo=%d rm_fill=%d rm_solved=%s pad=%d mixed=%d gain=%s ls=%s le=%s' % (
                    row['trial'], row['sitting'], row['position'], row['excerpt'], row['block_id'],
                    row['frequency_khz'], row['programme_start_utc'], row['alternative'], row['c0'],
                    ','.join(row['statuses']), row['gap_words'], row['fill_slots'], row['solved_slots'],
                    row['fill_m8lo'], row['m8lo_removed_fill'], row['m8lo_removed_solved'],
                    row['padded_groups'], row['mixed_receiver'], row['e_gain'], row['l_s_db'], row['l_e_db'],
                )
            )
    lines.append(result_doc['session_line'])
    lines.append('custody_action: %s | %s' % (result_doc['custody_action'], result_doc['disposition_note']))
    return '\n'.join(lines) + '\n'


# ----------------------------------------------------------------------------------------------------------------
# Score custody verification & publication / withholding (9.6 steps 7-8, 9.7, 11.1, B17, UT17, UT24)
# ----------------------------------------------------------------------------------------------------------------
def _load_json_strict(path, reason_code, what):
    p = Path(path)
    if not p.is_file():
        raise Refusal(['missing_file'], {'what': what + ' is missing', 'path': str(p)}, run_level=True)
    raw = p.read_bytes()
    try:
        doc = json.loads(raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise Refusal([reason_code], {'what': '%s is invalid JSON: %s' % (what, exc), 'path': str(p)}, run_level=True)
    if not isinstance(doc, dict):
        raise Refusal([reason_code], {'what': '%s must be a JSON object' % what, 'path': str(p)}, run_level=True)
    return raw, contract.sha256_bytes(raw), doc


def verify_score_custody(key_path, selection_path, custody_path, answers_path, *, repo_root=None,
                         trial_order_path=None, check_git=True, allow_published=False):
    """Verify key/selection/order/custody hashes and git commit order before releasing key to scorer."""
    key_raw, key_sha, key_doc = _load_json_strict(key_path, 'key_malformed', 'key.json')
    if key_doc.get('pilot') is True:
        raise Refusal(['pilot_key_in_registered_score'], {'what': 'use score --pilot for pilot keys'}, run_level=True)
    sel_raw, sel_sha, sel_doc = _load_json_strict(selection_path, 'selection_malformed', 'selection.json')
    _cust_raw, _cust_sha, custody_doc = _load_json_strict(custody_path, 'custody_malformed', 'custody.json')

    ans_p = Path(answers_path)
    if not ans_p.is_file():
        raise Refusal(['missing_file'], {'what': 'answers CSV is missing', 'path': str(ans_p)}, run_level=True)
    ans_raw = ans_p.read_bytes()
    ans_sha = contract.sha256_bytes(ans_raw)

    LK._check_custody_no_forbidden_hashes(custody_doc, str(custody_path))

    if custody_doc.get('key_sha256') != key_sha:
        raise Refusal(['key_hash_mismatch'], {
            'what': 'sha256(key.json) disagrees with custody.json',
            'custody': custody_doc.get('key_sha256'),
            'key': key_sha,
        }, run_level=True)

    cust_order = custody_doc.get('order_sha256')
    if key_doc.get('order_sha256') != cust_order:
        raise Refusal(['order_sha256_mismatch'], {
            'what': 'key.json order_sha256 disagrees with custody.json',
            'custody': cust_order,
            'key': key_doc.get('order_sha256'),
        }, run_level=True)

    to_check_path = trial_order_path
    if to_check_path is None and repo_root is not None:
        if key_doc.get('dry_run'):
            cand = Path(key_path).parent / 'trial-order.json'
            if cand.is_file():
                to_check_path = cand
        else:
            cand = Path(repo_root) / LK.DEFAULT_TRIAL_ORDER_REL
            if check_git or cand.is_file():
                to_check_path = cand

    try:
        LK.verify_trial_order(key_doc, cust_order, trial_order_path=to_check_path)
    except LS.BuildCheckFailed as exc:
        raise Refusal(['order_sha256_mismatch'], {'what': str(exc), 'detail': exc.detail}, run_level=True)

    if custody_doc.get('selection_sha256') != sel_sha or key_doc.get('selection_sha256') != sel_sha:
        raise Refusal(['selection_hash_mismatch'], {
            'what': 'sha256(selection.json) disagrees with custody.json or key.json',
            'custody': custody_doc.get('selection_sha256'),
            'key': key_doc.get('selection_sha256'),
            'selection': sel_sha,
        }, run_level=True)

    if not (
        isinstance(custody_doc.get('spec_sha256'), str)
        and custody_doc.get('spec_sha256')
        and custody_doc.get('spec_sha256') == key_doc.get('spec_sha256') == sel_doc.get('spec_sha256')
    ):
        raise Refusal(['spec_hash_mismatch'], {
            'what': 'spec_sha256 disagrees across custody.json, key.json and selection.json',
            'custody': custody_doc.get('spec_sha256'),
            'key': key_doc.get('spec_sha256'),
            'selection': sel_doc.get('spec_sha256'),
        }, run_level=True)

    cust_att = int(custody_doc.get('attempt', 1))
    key_att = int(key_doc.get('attempt', 1))
    if cust_att != key_att:
        raise Refusal(['attempt_mismatch'], {
            'what': 'attempt disagrees between custody.json and key.json',
            'custody': cust_att,
            'key': key_att,
        }, run_level=True)

    if check_git and repo_root is not None:
        root = Path(repo_root).resolve()
        gv = LI.GitView(root)
        try:
            Path(custody_path).resolve().relative_to(root)
        except ValueError:
            raise Refusal(['custody_outside_repo'], {
                'what': 'custody.json must reside inside repo_root when git custody is checked',
                'path': str(custody_path),
            }, run_level=True)
        LI.require_committed(gv, root, custody_path, 'results/listen/custody.json')

        if to_check_path is not None and not key_doc.get('dry_run'):
            try:
                Path(to_check_path).resolve().relative_to(root)
            except ValueError:
                raise Refusal(['trial_order_outside_repo'], {
                    'what': 'trial-order.json must reside inside repo_root when git custody is checked',
                    'path': str(to_check_path),
                }, run_level=True)
            LI.require_committed(gv, root, to_check_path, 'results/listen/trial-order.json')

        try:
            ans_p.resolve().relative_to(root)
        except ValueError:
            raise Refusal(['answers_not_committed'], {
                'what': 'answers CSV must reside inside repository and be committed before opening the key (9.6 step 7)',
                'path': str(ans_p),
            }, run_level=True)
        try:
            LI.require_committed(gv, root, ans_p, 'answers CSV')
        except Refusal as exc:
            raise Refusal(['answers_not_committed'], dict(exc.detail), run_level=True)

        if not allow_published:
            prior_status = str(custody_doc.get('prior_status', '')).upper()
            try:
                LK.check_no_unsealed_artifacts_in_head(root, allow_published_attempt1=(key_att == 2 and prior_status == 'VALID'))
            except LS.BuildCheckFailed as exc:
                raise Refusal(['unsealed_artifact_in_head'], dict(exc.detail), run_level=True)

    return {
        'key_doc': key_doc,
        'key_raw': key_raw,
        'key_sha256': key_sha,
        'selection_doc': sel_doc,
        'selection_raw': sel_raw,
        'selection_sha256': sel_sha,
        'custody_doc': custody_doc,
        'answers_raw': ans_raw,
        'answers_sha256': ans_sha,
    }


def publish_or_withhold(result_doc, out_dir, *, key_bytes, selection_bytes, publish_dir=None,
                        custody_path=None, custody_doc=None, update_custody=False):
    """Write deterministic listen-result.json and release key/selection ONLY on VALID (9.6 step 8, 9.7)."""
    att = int(result_doc['attempt'])
    res_name = RESULT_FILENAME_ATT2 if att == 2 else RESULT_FILENAME_ATT1
    key_name = 'key-attempt2.json' if att == 2 else 'key.json'
    sel_name = 'selection-attempt2.json' if att == 2 else 'selection.json'

    out_p = Path(out_dir)
    if publish_dir is not None and result_doc['status'] != 'VALID':
        pdir_pre = Path(publish_dir)
        existing = [str(p) for p in (pdir_pre / key_name, pdir_pre / sel_name) if p.exists()]
        if existing:
            raise Refusal(['unsealed_artifact_present'], {
                'what': 'withheld key.json/selection.json must not exist in publish_dir after DISCARD or INCOMPLETE',
                'paths': existing,
            }, run_level=True)

    out_p.mkdir(parents=True, exist_ok=True)
    res_raw = result_bytes(result_doc)
    res_sha = contract.sha256_bytes(res_raw)
    res_path = out_p / res_name
    res_path.write_bytes(res_raw)

    published_paths = []
    if publish_dir is not None:
        pdir = Path(publish_dir)
        pdir.mkdir(parents=True, exist_ok=True)
        pub_res = pdir / res_name
        if pub_res.resolve() != res_path.resolve():
            pub_res.write_bytes(res_raw)
        pub_key = pdir / key_name
        pub_sel = pdir / sel_name
        if result_doc['status'] == 'VALID':
            pub_key.write_bytes(bytes(key_bytes))
            pub_sel.write_bytes(bytes(selection_bytes))
            if contract.sha256_file(pub_key) != result_doc['key_sha256'] or contract.sha256_file(pub_sel) != result_doc['selection_sha256']:
                raise Refusal(['publication_hash_mismatch'], {'what': 'published key or selection hash mismatch'}, run_level=True)
            published_paths = [str(pub_res), str(pub_key), str(pub_sel)]
        else:
            published_paths = [str(pub_res)]

    if update_custody and custody_path is not None and custody_doc is not None:
        new_cust = dict(custody_doc)
        status = result_doc['status']
        val = result_doc.get('validity')
        gate_failed = bool(status == 'DISCARD' and val is not None and not val.get('all_pass', True))
        failed_gates = list(val.get('failed_gates', [])) if val is not None else []
        attempts_dict = dict(new_cust.get('attempts') or {})
        attempts_dict[str(att)] = {
            'status': status,
            'reason': result_doc['reason'],
            'condition2_listen': result_doc['condition2_listen'],
            'selection_sha256': result_doc['selection_sha256'],
            'key_sha256': result_doc['key_sha256'],
            'order_sha256': result_doc['order_sha256'],
            'answers_sha256': result_doc['answers_sha256'],
            'result_sha256': res_sha,
            'keys_published': (status == 'VALID'),
            'failed_validity_gate': gate_failed,
            'failed_gates': failed_gates,
        }
        new_cust.update({
            'answers_sha256': result_doc['answers_sha256'],
            'result_sha256': res_sha,
            'status': status,
            'condition2_listen': result_doc['condition2_listen'],
            'keys_published': (status == 'VALID'),
            'prior_status': status,
            'failed_validity_gate': gate_failed,
            'discard_reason': result_doc['reason'] if status == 'DISCARD' else '',
            'attempts': attempts_dict,
        })
        if att == 1:
            new_cust['prior_selection_sha256'] = result_doc['selection_sha256']
        LK._check_custody_no_forbidden_hashes(new_cust, str(custody_path))
        Path(custody_path).write_bytes(contract.dumps_json(new_cust).encode('ascii'))

    return {
        'result_path': str(res_path),
        'result_sha256': res_sha,
        'published_paths': published_paths,
        'keys_published': (result_doc['status'] == 'VALID'),
    }


def score_session(key_path, answers_path, out_dir, *, selection_path=None, custody_path=None, repo_root=None,
                  trial_order_path=None, out_root=None, role1_dir=None, publish_dir=None,
                  check_git=True, allow_published=False, update_custody=False,
                  music_qualified_by_freq=None):
    """End-to-end session scorer: verify custody -> score -> publish/withhold -> format report."""
    kp = Path(key_path)
    sel_p = Path(selection_path) if selection_path is not None else kp.parent / 'selection.json'
    cust_p = Path(custody_path) if custody_path is not None else (
        Path(repo_root) / K.CUSTODY_REL if repo_root is not None else kp.parent / 'custody.json'
    )
    bundle = verify_score_custody(
        kp, sel_p, cust_p, answers_path, repo_root=repo_root,
        trial_order_path=trial_order_path, check_git=check_git, allow_published=allow_published,
    )
    result_doc = score_answers(
        bundle['key_doc'], bundle['answers_raw'],
        selection_doc=bundle['selection_doc'],
        key_sha256=bundle['key_sha256'],
        selection_sha256=bundle['selection_sha256'],
        answers_sha256=bundle['answers_sha256'],
        out_root=out_root,
        role1_dir=role1_dir,
        music_qualified_by_freq=music_qualified_by_freq,
    )
    pub = publish_or_withhold(
        result_doc, out_dir,
        key_bytes=bundle['key_raw'],
        selection_bytes=bundle['selection_raw'],
        publish_dir=publish_dir,
        custody_path=cust_p,
        custody_doc=bundle['custody_doc'],
        update_custody=update_custody,
    )
    return {
        'result': result_doc,
        'report_text': format_score_report(result_doc),
        **pub,
    }


# ----------------------------------------------------------------------------------------------------------------
# Pilot scorer (13.3: counts per kind and per window, no verdict, zero registered data)
# ----------------------------------------------------------------------------------------------------------------
def score_pilot_answers(key_doc, answers_raw, *, key_sha256=None, answers_sha256=None):
    """Section 13.3 pilot scorer: counts per kind (a, tie, b, void) and per-window answers, no verdict."""
    if not isinstance(key_doc, dict) or key_doc.get('pilot') is not True:
        raise Refusal(['registered_key_in_pilot_score'], {
            'what': 'score --pilot requires a pilot-key.json produced by kit --pilot',
        }, run_level=True)
    trials = key_doc.get('trials')
    if not isinstance(trials, list) or not trials:
        raise LS.BuildCheckFailed('B17', {'what': 'pilot-key.json lacks trials list'})
    order_sha = LK.verify_trial_order(key_doc, key_doc.get('order_sha256'))

    raw_ans = answers_raw.encode('utf-8') if isinstance(answers_raw, str) else bytes(answers_raw)
    ans_sha = answers_sha256 or contract.sha256_bytes(raw_ans)
    key_sha = key_sha256 or contract.sha256_bytes(contract.dumps_json(key_doc).encode('ascii'))

    panel_by_id = {str(p['id']): p for p in key_doc.get('panel', [])}
    kinds = sorted(LK.PILOT_KINDS)

    ok, parsed, errors = parse_answers_csv(raw_ans, trials, valid_sittings=(1,))
    if not ok:
        return _to_jsonable({
            'pilot': True,
            'status': 'INCOMPLETE',
            'verdict': None,
            'reason': ', '.join(sorted({e['code'] for e in errors})),
            'key_sha256': key_sha,
            'order_sha256': order_sha,
            'answers_sha256': ans_sha,
            'counts_by_kind': {k: {'a': 0, 'tie': 0, 'b': 0, 'void': 0, 'total': 0} for k in kinds},
            'per_window': [],
            'voids': count_voids(trials, {}, default_kinds=LK.PILOT_KINDS),
            'structure_errors': errors,
            'note': 'pilot answers are development data; no verdict computed; enters no registered number',
        })

    prefs = {tr['trial']: preferred(tr, parsed[tr['trial']]['answer']) for tr in trials}
    counts = {k: {'a': 0, 'tie': 0, 'b': 0, 'void': 0, 'total': 0} for k in kinds}
    per_window = []
    for tr in sorted(trials, key=lambda r: (str(r['kind']), int(r.get('panel_index', 0)), str(r['trial']))):
        k = str(tr['kind'])
        p = prefs[tr['trial']]
        counts.setdefault(k, {'a': 0, 'tie': 0, 'b': 0, 'void': 0, 'total': 0})
        counts[k][p] += 1
        counts[k]['total'] += 1
        pid = str(tr['excerpt_or_panel_id'])
        pmeta = panel_by_id.get(pid, {})
        per_window.append({
            'trial': tr['trial'],
            'kind': k,
            'panel_id': pid,
            'panel_index': int(tr.get('panel_index', pmeta.get('panel_index', -1))),
            'source': pmeta.get('source'),
            'start_group': pmeta.get('start_group'),
            'ref_first': bool(tr['ref_first']),
            'answer': parsed[tr['trial']]['answer'],
            'preferred': p,
            'note': parsed[tr['trial']]['note'],
        })

    return _to_jsonable({
        'pilot': True,
        'status': 'COMPLETE',
        'verdict': None,
        'reason': 'ok',
        'key_sha256': key_sha,
        'order_sha256': order_sha,
        'answers_sha256': ans_sha,
        'counts_by_kind': {k: counts[k] for k in sorted(counts)},
        'per_window': per_window,
        'voids': count_voids(trials, prefs, default_kinds=LK.PILOT_KINDS),
        'structure_errors': [],
        'note': 'pilot answers are development data; no verdict computed; enters no registered number',
    })


def format_pilot_report(pilot_doc):
    lines = [
        'pilot status: %s (verdict: none)' % pilot_doc['status'],
        'note: %s' % pilot_doc['note'],
    ]
    for kind, c in sorted(pilot_doc['counts_by_kind'].items()):
        lines.append('  %-4s: a=%d tie=%d b=%d void=%d total=%d' % (kind, c['a'], c['tie'], c['b'], c['void'], c['total']))
    for w in pilot_doc['per_window']:
        lines.append(
            '  %s %-4s %s (%s g=%s ref_first=%s) ans=%s pref=%s' % (
                w['trial'], w['kind'], w['panel_id'], w['source'], w['start_group'],
                w['ref_first'], w['answer'], w['preferred'],
            )
        )
    return '\n'.join(lines) + '\n'


def score_pilot(key_path, answers_path, *, out_dir=None, trial_order_path=None):
    """Score a section 13.3 pilot sitting from pilot-key.json and answers-pilot.csv."""
    key_raw, key_sha, key_doc = _load_json_strict(key_path, 'key_malformed', 'pilot-key.json')
    if key_doc.get('pilot') is not True:
        raise Refusal(['registered_key_in_pilot_score'], {
            'what': 'score --pilot requires a pilot-key.json produced by kit --pilot',
        }, run_level=True)
    if trial_order_path is not None:
        LK.verify_trial_order(key_doc, key_doc.get('order_sha256'), trial_order_path=trial_order_path)
    ans_p = Path(answers_path)
    if not ans_p.is_file():
        raise Refusal(['missing_file'], {'what': 'pilot answers CSV is missing', 'path': str(ans_p)}, run_level=True)
    ans_raw = ans_p.read_bytes()
    doc = score_pilot_answers(key_doc, ans_raw, key_sha256=key_sha, answers_sha256=contract.sha256_bytes(ans_raw))
    res_path = None
    res_sha = None
    if out_dir is not None:
        out_p = Path(out_dir)
        out_p.mkdir(parents=True, exist_ok=True)
        raw_out = result_bytes(doc)
        res_sha = contract.sha256_bytes(raw_out)
        res_path = out_p / PILOT_RESULT_FILENAME
        res_path.write_bytes(raw_out)
    return {
        'result': doc,
        'report_text': format_pilot_report(doc),
        'result_path': str(res_path) if res_path is not None else None,
        'result_sha256': res_sha,
    }
