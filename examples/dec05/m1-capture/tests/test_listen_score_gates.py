"""Step 8d, phase score, part 1: CSV structure validation, validity gates G1/G2/G3,
gate-exact.json parity, Clopper-Pearson upper limits, and UT13 P_noise_fail / FC8 calibration
(LISTEN-SESSION-SPEC.md sections 10, 11.1, 11.2, 11.5, 13.2 UT11/UT13).

No registered data, no network, no audio files.
"""
import csv
import io
import itertools
import json
import math
from pathlib import Path
import sys

import pytest
from scipy.stats import binom

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S8  # noqa: E402

from m1lib import listen_kit as LK  # noqa: E402
from m1lib import listen_score as LSC  # noqa: E402

FIX_LISTEN = S8.FIX_LISTEN


def _synthetic_excerpts_a():
    """Scenario A shape (20 excerpts: 3 C_TESTED programmes 7/7/6, e08 null_c=True)."""
    ex = []
    counts = [(0, 7, 1), (1, 7, 0), (2, 6, 0)]
    for pidx, n_ex, n_null in counts:
        for r in range(n_ex):
            eid = 'e%02d' % (len(ex) + 1)
            c0 = 1000 * pidx + 30 * r
            ex.append({
                'id': eid,
                'block_id': 'b1',
                'frequency_khz': 6140,
                'programme': pidx,
                'programme_index': pidx,
                'label': ('music-TCX-heavy', 'music-HQ-heavy', 'music-mixed')[pidx],
                'programme_start_utc': '2026-12-06T%02d:00:00Z' % (18 + pidx),
                'c0': c0,
                'c_origin': max(0, c0 - 5),
                'statuses': ['S1', 'S1', 'S2', 'S1', 'S5', 'S1', 'S2', 'S1'],
                'gap_words': 140,
                'fill_slots': 16,
                'fill_m8lo': 2,
                'solved_slots': {'2': 3, '3': 4},
                'eligible_slots': {'2': 6, '3': 8},
                'm8lo_removed_fill': 1,
                'm8lo_removed_solved': {'2': 1, '3': 0},
                'padded_groups': 0,
                'mixed_receiver': 1 if r == 0 else 0,
                'other_e8_f7': 1,
                'S1_m8hi': 4,
                'S1_idle': 1,
                'S1_m8lo': 0,
                'rank': r,
                'flo_index': len(ex),
                'replaced_for': None,
                'c_tested': True,
                'null_c': (r < n_null),
                'e_gain': 2.5,
                'l_s_db': -24.0,
                'l_e_db': -32.0,
            })
    return ex


def _make_key_doc(excerpts, salt='testsalt', attempt=1):
    trials, _ = LK.build_trial_list(salt, excerpts)
    order_sha = LK.trial_order_sha256(trials)
    return {
        'session': 'm1',
        'salt': salt,
        'seed': 20261205,
        'attempt': attempt,
        'panel_list': '5.3' if attempt == 2 else '5.1',
        'panel_fresh': 9 if attempt == 2 else 10,
        'spec_sha256': 'a' * 64,
        'selection_sha256': 'b' * 64,
        'order_sha256': order_sha,
        'excerpts': excerpts,
        'trials': trials,
    }


def _ans_for_pref(tr, pref_target):
    if pref_target in ('tie', 'void'):
        return pref_target
    if pref_target == 'a':
        return 'first' if tr['ref_first'] else 'second'
    if pref_target == 'b':
        return 'second' if tr['ref_first'] else 'first'
    raise ValueError(pref_target)


def _ideal_answers_map(trials):
    out = {}
    for tr in trials:
        k = tr['kind']
        if k in ('VF-S', 'VF-R', 'VR'):
            ans = _ans_for_pref(tr, 'a')
        elif k in ('VI',):
            ans = 'tie'
        elif k == 'T-C':
            ans = 'tie' if tr.get('null') else _ans_for_pref(tr, 'a')
        else:
            ans = _ans_for_pref(tr, 'a')
        out[tr['trial']] = {
            'trial': tr['trial'],
            'sitting': int(tr['sitting']),
            'answer': ans,
            'saved_utc': '2026-12-08T10:00:00Z',
            'note': 'chain=HD650 fixed_vol=yes' if tr['position'] == 1 else '',
        }
    return out


def _serialize_answers(trials, ans_map):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(LSC.ANSWERS_HEADER)
    for tr in trials:
        r = ans_map[tr['trial']]
        w.writerow([r['trial'], r['sitting'], r['answer'], r['saved_utc'], r['note']])
    return buf.getvalue().encode('utf-8')


# ----------------------------------------------------------------------------------------------------------------
# UT11: preference mapping & CSV structure validation
# ----------------------------------------------------------------------------------------------------------------
def test_UT11_preferred_mapping_and_errors():
    tr_t = {'trial': 's1_01', 'ref_first': True}
    tr_f = {'trial': 's1_02', 'ref_first': False}
    assert LSC.preferred(tr_t, 'first') == 'a'
    assert LSC.preferred(tr_t, 'second') == 'b'
    assert LSC.preferred(tr_f, 'first') == 'b'
    assert LSC.preferred(tr_f, 'second') == 'a'
    for t in (tr_t, tr_f):
        assert LSC.preferred(t, 'tie') == 'tie'
        assert LSC.preferred(t, 'void') == 'void'
    with pytest.raises(ValueError):
        LSC.preferred(tr_t, 'third')


def test_UT11_answers_csv_structure_errors_and_precedence():
    key_doc = _make_key_doc(_synthetic_excerpts_a())
    trials = key_doc['trials']
    amap = _ideal_answers_map(trials)

    # Valid CSV with quoted note containing commas and various legal ISO 8601 UTC formats + empty saved_utc
    amap[trials[0]['trial']]['note'] = 'headphones, amp, fixed=yes'
    amap[trials[1]['trial']]['saved_utc'] = ''
    amap[trials[2]['trial']]['saved_utc'] = '2026-12-08T10:00:00.250Z'
    amap[trials[3]['trial']]['saved_utc'] = '2026-12-08T10:00:00+00:00'
    valid_raw = _serialize_answers(trials, amap)
    res_ok = LSC.score_answers(key_doc, valid_raw)
    assert res_ok['status'] == 'VALID'

    # Invalid UTF-8
    res_utf8 = LSC.score_answers(key_doc, b'\xff\xfe')
    assert res_utf8['status'] == 'INCOMPLETE'
    assert res_utf8['structure_errors'][0]['code'] == 'answers_invalid_utf8'

    # CRLF line endings rejected
    crlf_raw = valid_raw.replace(b'\n', b'\r\n')
    res_crlf = LSC.score_answers(key_doc, crlf_raw)
    assert res_crlf['status'] == 'INCOMPLETE'
    assert res_crlf['structure_errors'][0]['code'] == 'answers_not_lf'

    # Bad header rejected
    bad_hdr = b'trial,sitting,answer,saved_utc,notes\n' + valid_raw.split(b'\n', 1)[1]
    res_hdr = LSC.score_answers(key_doc, bad_hdr)
    assert res_hdr['status'] == 'INCOMPLETE'
    assert res_hdr['structure_errors'][0]['code'] == 'answers_bad_header'

    # Bad row width (trailing extra blank row / short row)
    bad_width = valid_raw + b'\n'
    res_w = LSC.score_answers(key_doc, bad_width)
    assert res_w['status'] == 'INCOMPLETE'
    assert any(e['code'] == 'answers_bad_row_width' for e in res_w['structure_errors'])

    # Missing whole sitting 2 (unplayed sitting -> INCOMPLETE)
    s1_only = _serialize_answers([tr for tr in trials if tr['sitting'] == 1], amap)
    res_sit2 = LSC.score_answers(key_doc, s1_only)
    assert res_sit2['status'] == 'INCOMPLETE'
    assert res_sit2['condition2_listen'] == 'NOT_MEASURED'
    assert res_sit2['condition2_detail'] == 'NOT_MEASURED (status INCOMPLETE)'
    miss_err = [e for e in res_sit2['structure_errors'] if e['code'] == 'missing_trials'][0]
    assert miss_err['sittings'] == [2]

    # Missing 1 trial + Extra trial + Duplicate trial + Sitting mismatch + Invalid answer + Bad saved_utc + Void missing note
    lines = valid_raw.decode('utf-8').splitlines()
    # Replace last row with unknown trial (keeps missing + adds extra)
    last_fields = lines[-1].split(',')
    bad_lines = list(lines[:-1])
    bad_lines.append('s9_99,1,tie,,extra')
    # Duplicate first row
    bad_lines.append(lines[1])
    # Sitting mismatch ('2' on sitting-1 trial only, no '3' in same CSV so sit_val != tr_meta['sitting'] is exercised)
    f2 = list(next(csv.reader([bad_lines[2]])))
    assert f2[1] == '1'
    f2[1] = '2'
    bad_lines[2] = ','.join(f2)
    # Invalid answer ('FIRST' uppercase)
    f3 = list(next(csv.reader([bad_lines[3]])))
    f3[2] = 'FIRST'
    bad_lines[3] = ','.join(f3)
    # Invalid saved_utc (non-UTC timezone)
    f4 = list(next(csv.reader([bad_lines[4]])))
    f4[3] = '2026-12-08T10:00:00+02:00'
    bad_lines[4] = ','.join(f4)
    # Void without note (whitespace only)
    for idx_v in range(5, 11):
        fv = list(next(csv.reader([bad_lines[idx_v]])))
        fv[2] = 'void'
        fv[4] = '   '
        bad_lines[idx_v] = ','.join(fv)
    bad_blob = ('\n'.join(bad_lines) + '\n').encode('utf-8')
    res_multi = LSC.score_answers(key_doc, bad_blob)
    # Precedence: even though 6 void rows > VOID_MAX=3, structure errors force INCOMPLETE, not DISCARD!
    assert res_multi['status'] == 'INCOMPLETE'
    codes = {e['code'] for e in res_multi['structure_errors']}
    assert {'missing_trials', 'extra_trial', 'duplicate_trial', 'sitting_mismatch',
            'invalid_answer', 'invalid_saved_utc', 'void_missing_note'} <= codes
    sit_errs = [e for e in res_multi['structure_errors'] if e['code'] == 'sitting_mismatch']
    assert any(e.get('expected') == 1 and e.get('got') == 2 for e in sit_errs)
    want_fams = ['music-HQ-heavy', 'music-TCX-heavy', 'music-mixed']
    assert res_multi['families'] == {
        'present': want_fams,
        'listened': [],
        'present_not_listened': want_fams,
    }
    assert res_multi['programmes'] == []
    assert res_multi['alt_preferences'] == []
    assert res_multi['custody_action'] == 'withhold_key_and_selection'

    # Isolated per-trial sitting mismatch ('2' on sitting-1 row only)
    s2_lines = list(lines)
    fs2 = list(next(csv.reader([s2_lines[2]])))
    assert fs2[1] == '1'
    fs2[1] = '2'
    s2_lines[2] = ','.join(fs2)
    res_s2 = LSC.score_answers(key_doc, ('\n'.join(s2_lines) + '\n').encode('utf-8'))
    assert res_s2['status'] == 'INCOMPLETE' and len(res_s2['structure_errors']) == 1
    assert res_s2['structure_errors'][0]['code'] == 'sitting_mismatch'
    assert res_s2['structure_errors'][0]['expected'] == 1 and res_s2['structure_errors'][0]['got'] == 2

    # Isolated out-of-range sitting ('3')
    s3_lines = list(lines)
    fs3 = list(next(csv.reader([s3_lines[2]])))
    fs3[1] = '3'
    s3_lines[2] = ','.join(fs3)
    res_s3 = LSC.score_answers(key_doc, ('\n'.join(s3_lines) + '\n').encode('utf-8'))
    assert res_s3['status'] == 'INCOMPLETE' and len(res_s3['structure_errors']) == 1
    assert res_s3['structure_errors'][0]['code'] == 'sitting_mismatch'
    assert res_s3['structure_errors'][0]['got'] == 3

    # valid_sittings=(1,) rejects sitting-2 rows even when sitting matches tr_meta['sitting']
    ok_v1, _p_v1, errs_v1 = LSC.parse_answers_csv(valid_raw, trials, valid_sittings=(1,))
    n_s2 = sum(1 for tr in trials if tr['sitting'] == 2)
    assert ok_v1 is False and n_s2 > 0 and len(errs_v1) == n_s2
    assert all(e['code'] == 'sitting_mismatch' and e['got'] == 2 for e in errs_v1)


# ----------------------------------------------------------------------------------------------------------------
# UT11: void limits & validity gate boundary conditions (G1, G2, G3, null exclusion)
# ----------------------------------------------------------------------------------------------------------------
def test_UT11_void_limit_three_vs_four_and_by_kind_counts():
    key_doc = _make_key_doc(_synthetic_excerpts_a())
    trials = key_doc['trials']

    # Pick 3 void trials (1 VF-S, 1 VI, 1 non-null T-C) -> NOT discarded for voids
    amap3 = _ideal_answers_map(trials)
    tc_non_null = [tr for tr in trials if tr['kind'] == 'T-C' and not tr['null']]
    vfs = [tr for tr in trials if tr['kind'] == 'VF-S']
    vi = [tr for tr in trials if tr['kind'] == 'VI']
    for tr in (vfs[0], vi[0], tc_non_null[0]):
        amap3[tr['trial']]['answer'] = 'void'
        amap3[tr['trial']]['note'] = 'hardware glitch'
    res3 = LSC.score_answers(key_doc, _serialize_answers(trials, amap3))
    assert res3['status'] == 'VALID'
    assert res3['voids']['total'] == 3
    assert res3['voids']['by_kind'] == {'T-C': 1, 'T-E': 0, 'VF-R': 0, 'VF-S': 1, 'VI': 1, 'VR': 0}

    # Add 4th void on T-E -> DISCARD (too many unjudged trials), no arm leaked, validity not evaluated
    amap4 = dict(amap3)
    te = [tr for tr in trials if tr['kind'] == 'T-E']
    amap4[te[0]['trial']] = dict(amap3[te[0]['trial']], answer='void', note='interruption')
    res4 = LSC.score_answers(key_doc, _serialize_answers(trials, amap4))
    assert res4['status'] == 'DISCARD'
    assert res4['reason'] == 'too many unjudged trials'
    assert res4['validity'] is None
    assert res4['voids']['total'] == 4
    assert res4['voids']['by_kind']['T-E'] == 1
    assert res4['programmes'] == []
    assert res4['alt_preferences'] == []
    assert res4['r_hat'] is None
    want_fams = ['music-HQ-heavy', 'music-TCX-heavy', 'music-mixed']
    assert res4['families'] == {
        'present': want_fams,
        'listened': [],
        'present_not_listened': want_fams,
    }
    assert res4['custody_action'] == 'withhold_key_and_selection'
    txt = LSC.format_score_report(res4)
    assert 'alt_preferences' not in txt
    assert 'sealed arms withheld' in txt

    # 4 voids inside VR (which would otherwise disturb G2) still triggers void-DISCARD FIRST with validity=None
    vr = [tr for tr in trials if tr['kind'] == 'VR']
    assert len(vr) >= 4
    amap_vr4 = _ideal_answers_map(trials)
    for tr in vr[:4]:
        amap_vr4[tr['trial']]['answer'] = 'void'
        amap_vr4[tr['trial']]['note'] = 'vr interruption'
    res_vr4 = LSC.score_answers(key_doc, _serialize_answers(trials, amap_vr4))
    assert res_vr4['status'] == 'DISCARD'
    assert res_vr4['reason'] == 'too many unjudged trials'
    assert res_vr4['validity'] is None
    assert res_vr4['voids']['total'] == 4 and res_vr4['voids']['by_kind']['VR'] == 4
    assert 'void limit exceeded' in res_vr4['disposition_note']
    assert 'failed validity gate' not in res_vr4['disposition_note']


def test_UT11_validity_gates_every_threshold_edge():
    key_doc = _make_key_doc(_synthetic_excerpts_a())
    trials = key_doc['trials']
    by_k = {k: [tr for tr in trials if tr['kind'] == k] for k in LK.ALL_KINDS}

    def run_with(mod_list):
        amap = _ideal_answers_map(trials)
        for tr, p_val in mod_list:
            amap[tr['trial']]['answer'] = _ans_for_pref(tr, p_val)
        return LSC.score_answers(key_doc, _serialize_answers(trials, amap))

    # G1 edges (without voids)
    assert run_with([(by_k['VF-R'][0], 'b')])['status'] == 'VALID'                  # 7/8, vfs=4, vfr=3
    assert run_with([(by_k['VF-S'][0], 'tie')])['status'] == 'VALID'                # tie is not rejection: c1=7 >= 7, vfs=3, vfr=4
    r_g1_fail = run_with([(by_k['VF-S'][0], 'tie'), (by_k['VF-R'][0], 'b')])         # c1=6 < 7
    assert r_g1_fail['status'] == 'DISCARD' and r_g1_fail['validity']['failed_gates'] == ['G1']

    # G1 per-kind min(3, non_void) check WITH void: 1 void in VF-S -> n1=7, n_vfs=3, n_vfr=4
    # If remaining miss is ALSO in VF-S: c1=6 >= n1-1=6, vfr=4 >= 3, BUT vfs=2 < min(3, 3)=3 -> FAIL G1!
    amap_g1v = _ideal_answers_map(trials)
    amap_g1v[by_k['VF-S'][0]['trial']]['answer'] = 'void'
    amap_g1v[by_k['VF-S'][0]['trial']]['note'] = 'void vfs0'
    amap_g1v[by_k['VF-S'][1]['trial']]['answer'] = 'tie'
    r_g1v_fail = LSC.score_answers(key_doc, _serialize_answers(trials, amap_g1v))
    assert r_g1v_fail['status'] == 'DISCARD'
    assert r_g1v_fail['validity']['G1'] == {'n1': 7, 'c1': 6, 'vfs': 2, 'vfr': 4, 'vfs_n': 3, 'vfr_n': 4, 'pass': False}
    # Whereas 1 void in VF-S + 1 miss in VF-R -> c1=6 >= 6, vfs=3 >= 3, vfr=3 >= 3 -> PASS G1!
    amap_g1v_ok = _ideal_answers_map(trials)
    amap_g1v_ok[by_k['VF-S'][0]['trial']]['answer'] = 'void'
    amap_g1v_ok[by_k['VF-S'][0]['trial']]['note'] = 'void vfs0'
    amap_g1v_ok[by_k['VF-R'][0]['trial']]['answer'] = 'tie'
    r_g1v_ok = LSC.score_answers(key_doc, _serialize_answers(trials, amap_g1v_ok))
    assert r_g1v_ok['status'] == 'VALID' and r_g1v_ok['validity']['G1']['pass'] is True

    # G2 (4, 1) edges
    assert run_with([(by_k['VR'][0], 'b'), (by_k['VR'][1], 'tie')])['status'] == 'VALID'   # ref=4, sdev=1, tie=1
    assert run_with([(by_k['VR'][0], 'tie'), (by_k['VR'][1], 'tie')])['status'] == 'VALID' # ref=4, sdev=0, tie=2
    r_g2_low_ref = run_with([(by_k['VR'][i], 'tie') for i in range(3)])                    # ref=3, sdev=0 -> FAIL
    assert r_g2_low_ref['status'] == 'DISCARD' and r_g2_low_ref['validity']['failed_gates'] == ['G2']
    r_g2_hi_sdev = run_with([(by_k['VR'][0], 'b'), (by_k['VR'][1], 'b')])                   # ref=4, sdev=2 -> FAIL
    assert r_g2_hi_sdev['status'] == 'DISCARD' and r_g2_hi_sdev['validity']['failed_gates'] == ['G2']
    # With 2 voids in VR + ref=4 -> PASS; 2 voids + ref=3, sdev=1 -> FAIL
    amap_vr_ok = _ideal_answers_map(trials)
    for j in (0, 1):
        amap_vr_ok[by_k['VR'][j]['trial']]['answer'] = 'void'
        amap_vr_ok[by_k['VR'][j]['trial']]['note'] = 'void vr'
    assert LSC.score_answers(key_doc, _serialize_answers(trials, amap_vr_ok))['status'] == 'VALID'
    amap_vr_ok[by_k['VR'][2]['trial']]['answer'] = _ans_for_pref(by_k['VR'][2], 'b')
    r_vr_void_fail = LSC.score_answers(key_doc, _serialize_answers(trials, amap_vr_ok))
    assert r_vr_void_fail['status'] == 'DISCARD' and r_vr_void_fail['validity']['failed_gates'] == ['G2']

    # G3 (VI only, max 1 preferred) and null T-C exclusion
    null_tc = [tr for tr in by_k['T-C'] if tr['null']]
    assert len(null_tc) == 1
    assert run_with([(by_k['VI'][0], 'a')])['status'] == 'VALID'
    assert run_with([(by_k['VI'][0], 'b')])['status'] == 'VALID'
    r_g3_fail = run_with([(by_k['VI'][0], 'a'), (by_k['VI'][1], 'b')])
    assert r_g3_fail['status'] == 'DISCARD' and r_g3_fail['validity']['failed_gates'] == ['G3']

    # Null T-C preferred does NOT count toward G3 (still passes with VI pref=1), reported separately
    r_null = run_with([(by_k['VI'][0], 'b'), (null_tc[0], 'a')])
    assert r_null['status'] == 'VALID'
    assert r_null['validity']['G3']['pref'] == 1
    assert r_null['validity']['G3']['pass'] is True
    assert r_null['validity']['null_pairs'] == {'n': 1, 'pref': 1}
    assert r_null['r_hat']['null_value'] == pytest.approx(1.0)
    assert r_null['r_hat']['value'] == pytest.approx(1.0 / 6.0)
    # Note: null T-C 'b' must NOT be listed in alt_preferences (11.4 non-null only)
    r_null_b = run_with([(null_tc[0], 'b')])
    assert r_null_b['alt_preferences'] == []


# ----------------------------------------------------------------------------------------------------------------
# Exact fixture parity: gate-exact.json
# ----------------------------------------------------------------------------------------------------------------
def test_gate_exact_fixture_parity():
    fix = json.loads((FIX_LISTEN / 'gate-exact.json').read_text(encoding='ascii'))
    models = fix['stage_1c']['variants']
    spec_probs = {
        'honest': ((0.97, 0.02, 0.01), (0.85, 0.10, 0.05), 0.08),
        'lazy-honest': ((0.90, 0.08, 0.02), (0.50, 0.45, 0.05), 0.05),
        'sloppy': ((0.85, 0.10, 0.05), (0.60, 0.30, 0.10), 0.25),
        'random': ((1 / 3, 1 / 3, 1 / 3), (1 / 3, 1 / 3, 1 / 3), 2 / 3),
        'always-first': ((0.5, 0.0, 0.5), (0.5, 0.0, 0.5), 1.0),
        'coin-flip-no-ties': ((0.5, 0.0, 0.5), (0.5, 0.0, 0.5), 0.5),
    }

    # Construct dummy balanced validity trials (VF-S 4, VF-R 4, VR 6, VI 6)
    v_trials = (
        [{'trial': 'vfs_%d' % i, 'kind': 'VF-S'} for i in range(4)]
        + [{'trial': 'vfr_%d' % i, 'kind': 'VF-R'} for i in range(4)]
        + [{'trial': 'vr_%d' % i, 'kind': 'VR'} for i in range(6)]
        + [{'trial': 'vi_%d' % i, 'kind': 'VI'} for i in range(6)]
    )

    def _trinomial_probs(counts_probs, n):
        # Returns dict of (a, t, b) -> exact probability using multinomial formula
        pa, pt, pb = counts_probs
        out = {}
        for a in range(n + 1):
            for t in range(n + 1 - a):
                b = n - a - t
                p = math.comb(n, a) * math.comb(n - a, t) * (pa ** a) * (pt ** t) * (pb ** b)
                out[(a, t, b)] = p
        return out

    # Evaluate LSC.evaluate_validity_gates over independent exact distributions of VF-S, VF-R, VR, VI
    def _eval_gate_tuple(vfs_ab, vfr_ab, vr_ab, vi_pref):
        prefs = {}
        for i in range(4):
            prefs['vfs_%d' % i] = 'a' if i < vfs_ab[0] else ('tie' if i < vfs_ab[0] + vfs_ab[1] else 'b')
            prefs['vfr_%d' % i] = 'a' if i < vfr_ab[0] else ('tie' if i < vfr_ab[0] + vfr_ab[1] else 'b')
        for i in range(6):
            prefs['vr_%d' % i] = 'a' if i < vr_ab[0] else ('tie' if i < vr_ab[0] + vr_ab[1] else 'b')
            prefs['vi_%d' % i] = 'a' if i < vi_pref else 'tie'
        return LSC.evaluate_validity_gates(v_trials, prefs)

    for mname, (fl_p, vr_p, id_p) in spec_probs.items():
        d_vfs = _trinomial_probs(fl_p, 4)
        d_vfr = _trinomial_probs(fl_p, 4)
        d_vr = _trinomial_probs(vr_p, 6)
        d_vi = {k: math.comb(6, k) * (id_p ** k) * ((1.0 - id_p) ** (6 - k)) for k in range(7)}

        p_g1 = sum(
            p1 * p2
            for k1, p1 in d_vfs.items()
            for k2, p2 in d_vfr.items()
            if _eval_gate_tuple(k1, k2, (6, 0, 0), 0)['G1']['pass']
        )
        p_g2 = sum(
            p3
            for k3, p3 in d_vr.items()
            if _eval_gate_tuple((4, 0, 0), (4, 0, 0), k3, 0)['G2']['pass']
        )
        p_g3 = sum(
            p4
            for k4, p4 in d_vi.items()
            if _eval_gate_tuple((4, 0, 0), (4, 0, 0), (6, 0, 0), k4)['G3']['pass']
        )
        p_all = p_g1 * p_g2 * p_g3

        want = models[mname]
        assert round(p_g1, 4) == pytest.approx(want['G1'], abs=1e-4)
        assert round(p_g2, 4) == pytest.approx(want['G2_a4_b1'], abs=1e-4)
        assert round(p_g3, 4) == pytest.approx(want['G3_max1'], abs=1e-4)
        assert round(p_all, 5) == pytest.approx(want['all_a4_5dp'], abs=1e-5)

    # always-tie listener has all 0 for G1, G2 and 1.0 for G3
    prefs_tie = {t['trial']: 'tie' for t in v_trials}
    vg_tie = LSC.evaluate_validity_gates(v_trials, prefs_tie)
    assert vg_tie['G1']['pass'] is False and vg_tie['G2']['pass'] is False and vg_tie['G3']['pass'] is True


# ----------------------------------------------------------------------------------------------------------------
# UT13: P_noise_fail brute-force enumeration (< 1e-12), FC8 CSV parity, Clopper-Pearson upper95
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('n', [1, 2, 3, 4, 5, 7])
@pytest.mark.parametrize('r_hat', [0.0, 0.10, 1.0 / 6.0, 1.0 / 3.0, 0.5, 1.0])
@pytest.mark.parametrize('tol', [1, 2, 3])
def test_UT13_p_noise_fail_matches_brute_force_to_1e_minus_12(n, r_hat, tol):
    pa = r_hat / 2.0
    ps = r_hat / 2.0
    pt = 1.0 - r_hat
    weights = {'a': pa, 'b': ps, 't': pt}
    bf_terms = []
    for seq in itertools.product(('a', 'b', 't'), repeat=n):
        n_alt = seq.count('b')
        n_ship = seq.count('a')
        if n_alt - n_ship >= tol:
            pr = 1.0
            for ch in seq:
                pr *= weights[ch]
            bf_terms.append(pr)
    bf = math.fsum(bf_terms)
    got = LSC.p_noise_fail(n, r_hat, tol=tol)
    assert abs(got - bf) < 1e-12


def test_UT13_p_noise_fail_edge_cases_and_fc8_exact_table():
    assert LSC.p_noise_fail(0, 0.1) is None
    assert LSC.p_noise_fail(4, None) is None
    with pytest.raises(ValueError):
        LSC.p_noise_fail(4, -0.01)
    with pytest.raises(ValueError):
        LSC.p_noise_fail(4, 1.01)

    case_probs = {
        'noise 0.10 (pa=ps=0.05)': (0.05, 0.05),
        'noise 1/3 (pa=ps=1/6)': (1.0 / 6.0, 1.0 / 6.0),
        'random 3-way': (1.0 / 3.0, 1.0 / 3.0),
        'shipped truly better (pa 0.05, ps 0.5)': (0.05, 0.5),
        'alternative truly better strong (pa 0.5, ps 0.05)': (0.5, 0.05),
        'alternative truly better weak (pa 0.3, ps 0.1)': (0.3, 0.1),
    }
    rows_checked = 0
    with (FIX_LISTEN / 'fc8-aggregation-rule.csv').open(encoding='ascii') as f:
        for row in csv.DictReader(f):
            if row['kind'] != 'per_alternative':
                continue
            tol = int(row['tol'])
            n = int(row['n'])
            pa, ps = case_probs[row['case']]
            want = float(row['p_fail'])
            got = LSC.p_fail_multinomial(n, pa, ps, tol=tol)
            assert round(got, 4) == pytest.approx(want, abs=1e-4)
            rows_checked += 1
    assert rows_checked == 126


def test_UT13_clopper_pearson_upper95_against_binomial_tail():
    assert LSC.clopper_pearson_upper95(0, 0) is None
    assert LSC.clopper_pearson_upper95(6, 6) == 1.0
    for n in (1, 6, 10, 20):
        for k in range(n):
            u = LSC.clopper_pearson_upper95(k, n)
            assert 0.0 < u < 1.0
            # One-sided 95% upper bound satisfies P(Binomial(n, u) <= k) == 0.05
            cdf_val = float(binom.cdf(k, n, u))
            assert abs(cdf_val - 0.05) < 1e-12
    with pytest.raises(ValueError):
        LSC.clopper_pearson_upper95(7, 6)
    with pytest.raises(ValueError):
        LSC.clopper_pearson_upper95(True, 6)
