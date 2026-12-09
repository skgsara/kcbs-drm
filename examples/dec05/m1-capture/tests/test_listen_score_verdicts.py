"""Step 8d, phase score, part 2: per-programme & alternative verdicts, Appendix F split pairs,
'b' listing, N_C_MIN rule, session line fields, external music_qualified / ROLE1 readouts,
FC11 8-structure x 6-listener parity, determinism, and UT19 constants
(LISTEN-SESSION-SPEC.md sections 11.3-11.7, 13.2 UT12/UT19, Appendices C and F).

No registered data, no network, no audio files.
"""
import csv
import io
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S8  # noqa: E402
import listen_session as LSN  # noqa: E402

from m1lib import contract  # noqa: E402
from m1lib import listen_kit as LK  # noqa: E402
from m1lib import listen_panel as LPN  # noqa: E402
from m1lib import listen_pins as LP  # noqa: E402
from m1lib import listen_score as LSC  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

FIX_LISTEN = S8.FIX_LISTEN
SPEC = S8.SPEC


def _mk_excerpts(allocs, *, label_map=None):
    """allocs: [(n_ex, c_tested, n_null), ...]"""
    ex = []
    label_map = label_map or {}
    for p, (n_ex, ct, n_null) in enumerate(allocs):
        for r in range(n_ex):
            eid = 'e%02d' % (len(ex) + 1)
            c0 = 1000 * p + 30 * r
            ex.append({
                'id': eid,
                'block_id': 'b1',
                'frequency_khz': 6140,
                'programme': p,
                'programme_index': p,
                'programme_start_utc': '2026-12-06T%02d:00:00Z' % (18 + p),
                'label': label_map.get(p, 'music-TCX-heavy' if p % 2 == 0 else 'music-HQ-heavy'),
                'minutes': 30.0,
                'c0': c0,
                'c_origin': c0,
                'statuses': ['S1', 'S1', 'S2', 'S1', 'S1', 'S1', 'S2', 'S1'],
                'gap_words': 120,
                'fill_slots': 16 if ct else 0,
                'fill_m8lo': 2,
                'solved_slots': {'2': 2, '3': 3},
                'eligible_slots': {'2': 5, '3': 7},
                'm8lo_removed_fill': 1,
                'm8lo_removed_solved': {'2': 1, '3': 0},
                'padded_groups': 0,
                'mixed_receiver': 1 if r == 0 else 0,
                'other_e8_f7': 1,
                'S1_m8hi': 4,
                'S1_idle': 1,
                'S1_m8lo': 1,
                'rank': r,
                'flo_index': len(ex),
                'replaced_for': None,
                'c_tested': bool(ct),
                'null_c': (r < n_null) if ct else None,
                'e_gain': 2.75,
                'l_s_db': -23.5,
                'l_e_db': -32.3,
            })
    return ex


def _make_key_doc(excerpts, salt='testsalt', attempt=1):
    trials, _ = LK.build_trial_list(salt, excerpts)
    return {
        'session': 'm1',
        'salt': salt,
        'seed': 20261205,
        'attempt': attempt,
        'panel_list': '5.3' if attempt == 2 else '5.1',
        'panel_fresh': 9 if attempt == 2 else 10,
        'spec_sha256': 'a' * 64,
        'selection_sha256': 'b' * 64,
        'order_sha256': LK.trial_order_sha256(trials),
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


def _ideal_answers(trials):
    return {
        tr['trial']: ('tie' if (tr['kind'] == 'VI' or (tr['kind'] == 'T-C' and tr.get('null')))
                      else _ans_for_pref(tr, 'a'))
        for tr in trials
    }


def _to_csv(trials, ans_dict, *, reverse=False):
    rows = list(reversed(trials)) if reverse else list(trials)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(LSC.ANSWERS_HEADER)
    for tr in rows:
        ans = ans_dict[tr['trial']]
        note = 'voided' if ans == 'void' else ''
        w.writerow([tr['trial'], tr['sitting'], ans, '2026-12-08T11:00:00Z', note])
    return buf.getvalue().encode('utf-8')


def _sim_listener_fc11(trials, kind, rng):
    out = {}
    for tr in trials:
        k = tr['kind']
        if kind == 'ideal':
            p = 'a' if k in ('VF-S', 'VF-R', 'VR', 'T-E') else 'tie'
            out[tr['trial']] = _ans_for_pref(tr, p)
        elif kind == 'alt_better_E':
            p = 'a' if k in ('VF-S', 'VF-R', 'VR') else ('b' if k == 'T-E' else 'tie')
            out[tr['trial']] = _ans_for_pref(tr, p)
        elif kind == 'alt_better_C':
            p = 'a' if k in ('VF-S', 'VF-R', 'VR') else ('b' if (k == 'T-C' and not tr['null']) else 'tie')
            out[tr['trial']] = _ans_for_pref(tr, p)
        elif kind == 'tie-always':
            out[tr['trial']] = 'tie'
        elif kind == 'random':
            out[tr['trial']] = ('first', 'second', 'tie')[int(rng.integers(0, 3))]
        elif kind == 'always-first':
            out[tr['trial']] = 'first'
        else:
            raise ValueError(kind)
    return out


# ----------------------------------------------------------------------------------------------------------------
# UT12: verdicts, all-tie, null C, C_NOT_TESTED, NOT_MEASURED, thin programmes, 'b' listing
# ----------------------------------------------------------------------------------------------------------------
def test_UT12_verdicts_ties_null_c_not_tested_not_measured_and_thin():
    # 5 programmes:
    # p0 (4, C_TESTED, 0 null): C all-tie -> PASS; E ship=2 alt=2 -> PASS (n_alt == n_ship)
    # p1 (4, C_TESTED, 0 null): C ship=1 alt=2 tie=1 -> FAIL (n_alt - n_ship = 1 >= TOL); E ship=2 -> PASS -> prog FAIL
    # p2 (4, C_NOT_TESTED): C -> C_NOT_TESTED; E ship=1 alt=2 -> FAIL
    # p3 (3, C_TESTED, 3 null): all T-C null -> NOT_TESTABLE_IDENTICAL; E all-voided -> NOT_MEASURED -> prog NOT_MEASURED
    # p4 (2, C_NOT_TESTED, thin): alt=1 ship=0 -> FAIL (thin never exempted!)
    ex = _mk_excerpts([
        (4, True, 0),
        (4, True, 0),
        (4, False, 0),
        (3, True, 3),
        (2, False, 0),
    ])
    # Mark p4 selection_doc as thin=True, total=17 (supplementary) -> condition2=NOT_MEASURED, verdicts STILL computed
    # Here use total=20 by making p0=7? Keep p4 size 2 and p0 size 7 so total=20, p4 still thin!
    ex = _mk_excerpts([
        (7, True, 0),
        (4, True, 0),
        (4, False, 0),
        (3, True, 3),
        (2, False, 0),
    ])
    key_doc = _make_key_doc(ex)
    trials = key_doc['trials']
    ans = _ideal_answers(trials)

    # p0: C all-tie; E: 1 a, 1 b, remaining ties (so n_alt == n_ship == 1 -> PASS)
    p0_tc = [tr for tr in trials if tr['programme'] == 0 and tr['kind'] == 'T-C']
    for tr in p0_tc:
        ans[tr['trial']] = 'tie'
    p0_te = [tr for tr in trials if tr['programme'] == 0 and tr['kind'] == 'T-E']
    ans[p0_te[0]['trial']] = _ans_for_pref(p0_te[0], 'b')
    ans[p0_te[1]['trial']] = _ans_for_pref(p0_te[1], 'a')
    for tr in p0_te[2:]:
        ans[tr['trial']] = 'tie'

    # p1: C: 1 a, 2 b, 1 tie -> alt-ship = 1 -> FAIL
    p1_tc = [tr for tr in trials if tr['programme'] == 1 and tr['kind'] == 'T-C']
    ans[p1_tc[0]['trial']] = _ans_for_pref(p1_tc[0], 'a')
    ans[p1_tc[1]['trial']] = _ans_for_pref(p1_tc[1], 'b')
    ans[p1_tc[2]['trial']] = _ans_for_pref(p1_tc[2], 'b')
    ans[p1_tc[3]['trial']] = 'tie'

    # p2 (C_NOT_TESTED): E: 1 a, 2 b, 1 tie -> FAIL
    p2_te = [tr for tr in trials if tr['programme'] == 2 and tr['kind'] == 'T-E']
    ans[p2_te[0]['trial']] = _ans_for_pref(p2_te[0], 'a')
    ans[p2_te[1]['trial']] = _ans_for_pref(p2_te[1], 'b')
    ans[p2_te[2]['trial']] = _ans_for_pref(p2_te[2], 'b')
    ans[p2_te[3]['trial']] = 'tie'

    # p3: all T-C are null -> NOT_TESTABLE_IDENTICAL; void its E trials (<=3 total voids!) -> E NOT_MEASURED
    p3_te = [tr for tr in trials if tr['programme'] == 3 and tr['kind'] == 'T-E']
    assert len(p3_te) == 2
    for tr in p3_te:
        ans[tr['trial']] = 'void'

    # p4 (thin, 2 excerpts): E: 1 b, 1 tie -> alt-ship=1 -> FAIL
    p4_te = [tr for tr in trials if tr['programme'] == 4 and tr['kind'] == 'T-E']
    ans[p4_te[0]['trial']] = _ans_for_pref(p4_te[0], 'b')
    ans[p4_te[1]['trial']] = 'tie'

    # Also 1 preferred VI trial so r_hat = 1/6 > 0 and p_noise_fail is finite
    vi0 = [tr for tr in trials if tr['kind'] == 'VI'][0]
    ans[vi0['trial']] = _ans_for_pref(vi0, 'a')

    res = LSC.score_answers(key_doc, _to_csv(trials, ans))
    assert res['status'] == 'VALID'
    progs = {p['programme_index']: p for p in res['programmes']}

    assert progs[0]['C']['verdict'] == 'PASS' and progs[0]['C']['tie'] == 7
    assert progs[0]['E']['verdict'] == 'PASS' and progs[0]['E']['shipped'] == 1 and progs[0]['E']['alt'] == 1
    assert progs[0]['halves'] == 'BOTH' and progs[0]['programme_verdict'] == 'PASS'

    assert progs[1]['C']['verdict'] == 'FAIL' and progs[1]['programme_verdict'] == 'FAIL'
    assert progs[1]['C']['p_noise_fail'] == pytest.approx(LSC.p_noise_fail(4, 1.0 / 6.0), abs=1e-12)

    assert progs[2]['C']['verdict'] == 'C_NOT_TESTED'
    assert progs[2]['E']['verdict'] == 'FAIL'
    assert progs[2]['halves'] == 'E_ONLY' and progs[2]['programme_verdict'] == 'FAIL'

    assert progs[3]['C']['verdict'] == 'NOT_TESTABLE_IDENTICAL'
    assert progs[3]['E']['verdict'] == 'NOT_MEASURED'
    assert progs[3]['halves'] == 'NEITHER' and progs[3]['programme_verdict'] == 'NOT_MEASURED'
    assert progs[3]['null_by_construction'] == 3

    assert progs[4]['thin'] is True
    assert progs[4]['E']['verdict'] == 'FAIL' and progs[4]['programme_verdict'] == 'FAIL'
    assert [tp['programme_index'] for tp in res['thin_programmes']] == [4]

    # alt_preferences lists ALL 6 non-null 'b' answers (even p0's, whose E half PASSED!), in (sitting, position) order
    alts = res['alt_preferences']
    assert len(alts) == 6
    assert [(a['sitting'], a['position']) for a in alts] == sorted((a['sitting'], a['position']) for a in alts)
    e_alts = [a for a in alts if a['alternative'] == 'E']
    c_alts = [a for a in alts if a['alternative'] == 'C']
    assert len(e_alts) == 4 and len(c_alts) == 2
    assert e_alts[0]['e_gain'] == 2.75 and e_alts[0]['l_s_db'] == -23.5 and e_alts[0]['l_e_db'] == -32.3
    assert c_alts[0]['e_gain'] is None and c_alts[0]['l_s_db'] is None and c_alts[0]['l_e_db'] is None
    assert len(c_alts[0]['counters']) == 8 and c_alts[0]['counters'][0] == c_alts[0]['c0']


def test_UT12_appendix_f_split_pair_counting_per_excerpt():
    """Appendix F literal structure: two E trials (T-E and T-E2) per excerpt counted once per excerpt."""
    ex = _mk_excerpts([(8, False, 0), (12, False, 0)])
    # Construct validity trials (VF-S 4, VF-R 4, VR 6, VI 6) + 2 E trials (T-E, T-E2) for p0's 8 excerpts
    trials = []
    pos = 1
    for i in range(8):
        eid = ex[i]['id']
        trials.append({
            'trial': 's1_%02d' % pos, 'sitting': 1, 'position': pos, 'kind': 'T-E',
            'excerpt_or_panel_id': eid, 'programme': 0, 'clip1_arm': 'S', 'clip2_arm': 'E',
            'ref_first': True, 'null': False, 'clip_serials': [2 * pos - 2, 2 * pos - 1], 'dither_redraws': [0, 0],
        })
        pos += 1
        trials.append({
            'trial': 's2_%02d' % (i + 1), 'sitting': 2, 'position': i + 1, 'kind': 'T-E2',
            'excerpt_or_panel_id': eid, 'programme': 0, 'clip1_arm': 'E', 'clip2_arm': 'S',
            'ref_first': False, 'null': False, 'clip_serials': [40 + 2 * i, 41 + 2 * i], 'dither_redraws': [0, 0],
        })
    # Add validity trials cleanly balanced across sitting 1 & 2
    s1_pos = pos
    s2_pos = 9
    for j in range(4):
        sit = 1 if j < 2 else 2
        pnum = s1_pos if sit == 1 else s2_pos
        if sit == 1:
            s1_pos += 1
        else:
            s2_pos += 1
        trials.append({
            'trial': 's%d_%02d' % (sit, pnum), 'sitting': sit, 'position': pnum, 'kind': 'VF-S',
            'excerpt_or_panel_id': ex[j]['id'], 'programme': 0, 'clip1_arm': 'S', 'clip2_arm': 'FLOOR(S)',
            'ref_first': True, 'null': False, 'clip_serials': [80 + j, 81 + j], 'dither_redraws': [0, 0],
        })
    for j in range(4):
        sit = 1 if j < 2 else 2
        pnum = s1_pos if sit == 1 else s2_pos
        if sit == 1:
            s1_pos += 1
        else:
            s2_pos += 1
        trials.append({
            'trial': 's%d_%02d' % (sit, pnum), 'sitting': sit, 'position': pnum, 'kind': 'VF-R',
            'excerpt_or_panel_id': 'pw%02d' % j, 'programme': -1, 'clip1_arm': 'REF', 'clip2_arm': 'FLOOR(R)',
            'ref_first': True, 'null': False, 'clip_serials': [90 + j, 91 + j], 'dither_redraws': [0, 0],
        })
    for j in range(6):
        sit = 1 if j < 3 else 2
        pnum = s1_pos if sit == 1 else s2_pos
        if sit == 1:
            s1_pos += 1
        else:
            s2_pos += 1
        trials.append({
            'trial': 's%d_%02d' % (sit, pnum), 'sitting': sit, 'position': pnum, 'kind': 'VR',
            'excerpt_or_panel_id': 'pw%02d' % (j + 4), 'programme': -1, 'clip1_arm': 'REF', 'clip2_arm': 'S_dev',
            'ref_first': True, 'null': False, 'clip_serials': [100 + j, 101 + j], 'dither_redraws': [0, 0],
        })
    for j in range(6):
        sit = 1 if j < 3 else 2
        pnum = s1_pos if sit == 1 else s2_pos
        if sit == 1:
            s1_pos += 1
        else:
            s2_pos += 1
        trials.append({
            'trial': 's%d_%02d' % (sit, pnum), 'sitting': sit, 'position': pnum, 'kind': 'VI',
            'excerpt_or_panel_id': ex[4 + j]['id'], 'programme': 0, 'clip1_arm': 'S', 'clip2_arm': 'S',
            'ref_first': True, 'null': False, 'clip_serials': [112 + j, 113 + j], 'dither_redraws': [0, 0],
        })

    key_doc = {
        'session': 'm1', 'salt': 'literal', 'seed': 20261205, 'attempt': 1,
        'spec_sha256': 'a' * 64, 'selection_sha256': 'b' * 64,
        'order_sha256': LK.trial_order_sha256(trials),
        'excerpts': ex, 'trials': trials,
    }
    ans = _ideal_answers(trials)
    by_ex_pair = {
        'e01': ('a', 'a'),       # -> a (shipped)
        'e02': ('b', 'b'),       # -> b (alt)
        'e03': ('a', 'b'),       # -> tie (SPLIT!)
        'e04': ('b', 'a'),       # -> tie (SPLIT!)
        'e05': ('a', 'tie'),     # -> tie (SPLIT!)
        'e06': ('b', 'tie'),     # -> tie (SPLIT!)
        'e07': ('tie', 'tie'),   # -> tie (NOT split)
        'e08': ('b', 'void'),    # -> b (alt; 1 non-void trial, NOT split)
    }
    for tr in trials:
        if tr['kind'] in ('T-E', 'T-E2'):
            eid = tr['excerpt_or_panel_id']
            p_want = by_ex_pair[eid][0 if tr['kind'] == 'T-E' else 1]
            ans[tr['trial']] = _ans_for_pref(tr, p_want)

    res = LSC.score_answers(key_doc, _to_csv(trials, ans))
    assert res['status'] == 'VALID'
    e0 = res['programmes'][0]['E']
    assert e0['n'] == 8                   # 8 excerpts counted once each, NEVER 15 trials!
    assert e0['shipped'] == 1             # e01
    assert e0['alt'] == 2                 # e02, e08
    assert e0['tie'] == 5                 # e03, e04, e05, e06, e07
    assert e0['verdict'] == 'FAIL'        # alt=2 - shipped=1 == 1 >= TOL
    assert e0['trials_te'] == 16
    assert [sp['excerpt'] for sp in e0['split_pairs']] == ['e03', 'e04', 'e05', 'e06']
    # All 5 individual 'b' trials across e02 (x2), e03, e04, e06, e08 -> 6 'b' trials!
    assert len(res['alt_preferences']) == 6


def test_UT12_n_c_min_rule_session_line_external_readouts_and_determinism(tmp_path):
    # Case 1: 20 C_TESTED excerpts, 1 null pair -> 19 informative of 20 -> NOT_MEASURED even if E fails!
    ex19 = _mk_excerpts([(7, True, 0), (7, True, 1), (6, True, 0)],
                        label_map={0: 'music-TCX-heavy', 1: 'music-HQ-heavy', 2: 'music-mixed'})
    key19 = _make_key_doc(ex19, attempt=2)
    ans19 = _ideal_answers(key19['trials'])
    # Make p0 E half FAIL -> session line STILL NOT_MEASURED (19 of 20) with E FAIL printed beside it!
    p0_te = [tr for tr in key19['trials'] if tr['programme'] == 0 and tr['kind'] == 'T-E']
    for tr in p0_te:
        ans19[tr['trial']] = _ans_for_pref(tr, 'b')

    # Prepare selection_doc + OUTROOT (with C12 music_qualified AND coverage_3205.json) + role1_dir
    out_root = tmp_path / 'out_root'
    role1_dir = tmp_path / 'role1_out'
    role1_dir.mkdir()
    (out_root / 'b1').mkdir(parents=True)
    cov_3205 = {'music': {'music_qualified': {'n': 1, 'm': 4}}}
    cov_3205_bytes = contract.dumps_json(cov_3205).encode('ascii')
    (out_root / 'b1' / 'coverage_3205.json').write_bytes(cov_3205_bytes)
    rep_b1 = {
        'frequencies': {
            '6140': {'checks': {'C12': {'music': {'music_qualified': {'n': 18, 'm': 24}}}}, 'outputs': {}},
            '3205': {'checks': {}, 'outputs': {'coverage_3205.json': contract.sha256_bytes(cov_3205_bytes)}},
        }
    }
    rep_b1_bytes = contract.dumps_json(rep_b1).encode('ascii')
    (out_root / 'b1' / 'report.json').write_bytes(rep_b1_bytes)
    sel_doc = {
        'version': 1,
        'total': 20,
        'supplementary': False,
        'K': 4,
        'excerpts': ex19,
        'programmes': [
            {'index': 0, 'block_id': 'b1', 'frequency_khz': 6140, 'start_utc': '2026-12-06T18:00:00Z',
             'label': 'music-TCX-heavy', 'minutes': 35.0, 'a_p': 7, 'n_final': 7, 'thin': False, 'c_tested': True},
            {'index': 1, 'block_id': 'b1', 'frequency_khz': 6140, 'start_utc': '2026-12-06T19:00:00Z',
             'label': 'music-HQ-heavy', 'minutes': 35.0, 'a_p': 7, 'n_final': 7, 'thin': False, 'c_tested': True},
            {'index': 2, 'block_id': 'b1', 'frequency_khz': 6140, 'start_utc': '2026-12-06T20:00:00Z',
             'label': 'music-mixed', 'minutes': 30.0, 'a_p': 6, 'n_final': 6, 'thin': False, 'c_tested': True},
        ],
        'unused': [{'block_id': 'b2', 'frequency_khz': 3205, 'start_utc': '2026-12-07T18:00:00Z',
                    'label': 'music-HQ-heavy', 'minutes': 15.0, 'reason': 'frequency_invalid'}],
        'refused': [{'block_id': 'b2', 'frequency_khz': 3205, 'reasons': ['valid_false']}],
        'frequencies': {
            '3205': {'blocks_measured': 1, 'blocks_total': 2, 'measured': ['b1'], 'not_measured': [{'block_id': 'b2', 'reasons': ['valid_false']}]},
            '6140': {'blocks_measured': 1, 'blocks_total': 1, 'measured': ['b1'], 'not_measured': []},
        },
        'mixed_receiver_all': [{'block_id': 'b1', 'frequency_khz': 6140, 'mixed_receiver': 3, 'complete_in': 552}],
        'n3_solved_sample': {'solved': 140, 'eligible': 240},
        'replay_sha256': {'b1': {'report.json': contract.sha256_bytes(rep_b1_bytes)}},
    }
    rr_text = 'The audit does not contradict default-on role-1 fill from M8HI groups at 6140 kHz: F = 0, H_g = 1.07 % over 299 groups (tier bounded). This is not a bound-based pass.'
    (role1_dir / 'role1_truth_6140.json').write_text(
        json.dumps({'rr_result': 'RR2', 'rr_sentence': rr_text}), encoding='ascii',
    )

    csv_raw = _to_csv(key19['trials'], ans19)
    res19 = LSC.score_answers(key19, csv_raw, selection_doc=sel_doc, out_root=out_root, role1_dir=role1_dir)
    assert res19['status'] == 'VALID'
    assert res19['n_info'] == 19
    assert res19['condition2_listen'] == 'NOT_MEASURED'
    assert res19['condition2_detail'] == 'NOT_MEASURED (conceal-only half under-sampled: 19 informative of 20)'
    assert res19['null_by_construction_total'] == 1
    assert res19['n3_solved_sample'] == {'solved': 140, 'eligible': 240}
    assert res19['programmes_listened'] == {'k': 3, 'K': 4}

    sl = res19['session_line']
    assert 'single listener, aware of the policy, the arms and the hypotheses; not a blind test' in sl
    assert 'halves_beside_not_measured: E_halves=[p0:FAIL(0/4/0), p1:PASS(3/0/0), p2:PASS(3/0/0)] C_halves=[p0:PASS(7/0/0), p1:PASS(6/0/0), p2:PASS(6/0/0)]' in sl
    assert '18 of 24 music windows qualified' in sl
    assert '1 of 4 music windows qualified' in sl
    assert 'frequency 3205 kHz: 1 of 2 blocks measured' in sl
    assert 'frequency 6140 kHz: 1 of 1 blocks measured' in sl
    assert 'b1:3/552' in sl
    assert 'RR2 ' + rr_text in sl
    assert 'ROLE1 read-out: file not present' in sl   # 3205 had no role1_truth_3205.json
    assert 'listen.n3_solved_sample: 140 solved of 240 eligible slots (sample over excerpt windows; outside every coverage sum)' in sl
    assert 'panel_fresh=9 ' + LPN.ATTEMPT2_LABEL in sl

    # Verify same inputs -> byte-identical output bytes; reversed CSV row order -> identical verdicts/session_line
    res19_b = LSC.score_answers(key19, csv_raw, selection_doc=sel_doc, out_root=out_root, role1_dir=role1_dir)
    assert LSC.result_bytes(res19) == LSC.result_bytes(res19_b)
    res19_rev = LSC.score_answers(key19, _to_csv(key19['trials'], ans19, reverse=True),
                                selection_doc=sel_doc, out_root=out_root, role1_dir=role1_dir)
    for k in ('status', 'validity', 'r_hat', 'programmes', 'alt_preferences', 'session_line', 'condition2_listen', 'position_bias'):
        assert res19_rev[k] == res19[k]

    n_first_19 = sum(1 for a in ans19.values() if a == 'first')
    n_second_19 = sum(1 for a in ans19.values() if a == 'second')
    assert res19['position_bias'] == {
        'first': n_first_19,
        'second': n_second_19,
        'total_non_tie': n_first_19 + n_second_19,
        'first_share_among_non_tie': n_first_19 / (n_first_19 + n_second_19),
    }
    ans_asym = dict(ans19)
    for tr in key19['trials']:
        if tr['kind'] == 'T-E' and ans_asym[tr['trial']] == 'second':
            ans_asym[tr['trial']] = 'tie'
    res_asym = LSC.score_answers(key19, _to_csv(key19['trials'], ans_asym))
    assert res_asym['status'] == 'VALID'
    want_f = sum(1 for a in ans_asym.values() if a == 'first')
    want_s = sum(1 for a in ans_asym.values() if a == 'second')
    assert want_f > want_s
    pb = res_asym['position_bias']
    assert pb['first'] == want_f and pb['second'] == want_s
    assert pb['total_non_tie'] == want_f + want_s
    assert abs(pb['first_share_among_non_tie'] - (want_f / (want_f + want_s))) < 1e-12

    # Voiding 1 non-null T-C trial in a 20/20 set turns 20 -> 19 informative -> NOT_MEASURED; 20 -> PASS
    ex20 = _mk_excerpts([(7, True, 0), (7, True, 0), (6, True, 0)])
    key20 = _make_key_doc(ex20)
    ans20 = _ideal_answers(key20['trials'])
    res20 = LSC.score_answers(key20, _to_csv(key20['trials'], ans20))
    assert res20['n_info'] == 20 and res20['condition2_listen'] == 'PASS'
    tc0 = [tr for tr in key20['trials'] if tr['kind'] == 'T-C'][0]
    ans20_void = dict(ans20)
    ans20_void[tc0['trial']] = 'void'
    res20_v = LSC.score_answers(key20, _to_csv(key20['trials'], ans20_void))
    assert res20_v['n_info'] == 19
    assert res20_v['condition2_detail'] == 'NOT_MEASURED (conceal-only half under-sampled: 19 informative of 20)'

    # Tampered coverage_3205.json -> manifest_mismatch refusal!
    (out_root / 'b1' / 'coverage_3205.json').write_bytes(b'{"tampered": true}')
    with pytest.raises(Refusal) as exc_cov:
        LSC.score_answers(key19, csv_raw, selection_doc=sel_doc, out_root=out_root, role1_dir=role1_dir)
    assert 'manifest_mismatch' in exc_cov.value.reasons


def test_UT12_c_not_measured_e_not_measured_c_only_and_tampered_report(tmp_path):
    # Case 1: Voiding the only non-null T-C trial on prog 0 -> C=NOT_MEASURED, E=PASS, halves=E_ONLY
    ex_cnm = _mk_excerpts([(7, True, 6), (7, True, 0), (6, True, 0)])
    key_cnm = _make_key_doc(ex_cnm)
    ans_cnm = _ideal_answers(key_cnm['trials'])
    tc_p0 = [tr for tr in key_cnm['trials'] if tr['kind'] == 'T-C' and tr['programme'] == 0 and not tr['null']]
    assert len(tc_p0) == 1
    ans_cnm[tc_p0[0]['trial']] = 'void'
    res_cnm = LSC.score_answers(key_cnm, _to_csv(key_cnm['trials'], ans_cnm))
    assert res_cnm['status'] == 'VALID'
    p0 = res_cnm['programmes'][0]
    assert p0['C']['verdict'] == 'NOT_MEASURED' and p0['C']['n'] == 0 and p0['C']['null_trials'] == 6
    assert p0['E']['verdict'] == 'PASS' and p0['halves'] == 'E_ONLY'
    assert res_cnm['condition2_listen'] == 'NOT_MEASURED'

    # Case 2: Voiding all T-E trials (2) on a 2-excerpt prog -> E=NOT_MEASURED, C=PASS, halves=C_ONLY
    ex_conly = _mk_excerpts([(9, True, 0), (9, True, 0), (2, True, 0)])
    key_conly = _make_key_doc(ex_conly)
    ans_conly = _ideal_answers(key_conly['trials'])
    te_p2 = [tr for tr in key_conly['trials'] if tr['kind'] == 'T-E' and tr['programme'] == 2]
    assert len(te_p2) == 2
    for tr in te_p2:
        ans_conly[tr['trial']] = 'void'
    res_conly = LSC.score_answers(key_conly, _to_csv(key_conly['trials'], ans_conly))
    assert res_conly['status'] == 'VALID'
    p2 = res_conly['programmes'][2]
    assert p2['C']['verdict'] == 'PASS' and p2['C']['n'] == 2
    assert p2['E']['verdict'] == 'NOT_MEASURED' and p2['E']['n'] == 0
    assert p2['halves'] == 'C_ONLY' and p2['programme_verdict'] == 'PASS'
    assert res_conly['halves_count'] == {'both': 2, 'e_only': 0, 'neither': 0, 'c_only': 1}
    assert 'C_ONLY=1' in res_conly['session_line']
    assert res_conly['n_info'] == 20 and res_conly['condition2_listen'] == 'PASS'

    # Case 3: Tampered report.json in out_root -> manifest_mismatch refusal
    out_root = tmp_path / 'out_root'
    (out_root / 'b1').mkdir(parents=True)
    rep_bytes = contract.dumps_json({
        'frequencies': {'6140': {'checks': {'C12': {'music': {'music_qualified': {'n': 10, 'm': 12}}}}, 'outputs': {}}}
    }).encode('ascii')
    (out_root / 'b1' / 'report.json').write_bytes(rep_bytes)
    sel_doc = {
        'frequencies': {'6140': {'blocks_measured': 1, 'blocks_total': 1, 'measured': ['b1'], 'not_measured': []}},
        'replay_sha256': {'b1': {'report.json': contract.sha256_bytes(rep_bytes)}},
    }
    res_ok = LSC.score_answers(key_conly, _to_csv(key_conly['trials'], ans_conly), selection_doc=sel_doc, out_root=out_root)
    assert res_ok['frequencies'][0]['music_qualified'] == {'n': 10, 'm': 12}
    (out_root / 'b1' / 'report.json').write_bytes(b'{"tampered": true}')
    with pytest.raises(Refusal) as exc_rep:
        LSC.score_answers(key_conly, _to_csv(key_conly['trials'], ans_conly), selection_doc=sel_doc, out_root=out_root)
    assert 'manifest_mismatch' in exc_rep.value.reasons


def test_FC11_all_8_structures_and_6_simulated_listeners():
    fix = json.loads((FIX_LISTEN / 'fc11-builder-scorer.json').read_text(encoding='ascii'))
    allocs = {
        'A_3prog_all_C_tested_7_7_6': [(7, True, 0), (7, True, 1), (6, True, 0)],
        'B_3prog_one_C_not_tested_7_7_6': [(7, False, 0), (7, True, 1), (6, True, 0)],
        'C_3prog_two_C_not_tested_7_7_6': [(7, False, 0), (7, False, 0), (6, True, 0)],
        'D_3prog_all_C_not_tested_7_7_6': [(7, False, 0), (7, False, 0), (6, False, 0)],
        'E_6prog_all_C_tested_4_4_3_3_3_3': [(4, True, 0), (4, True, 0), (3, True, 0), (3, True, 0), (3, True, 0), (3, True, 0)],
        'F_N10_two_prog_5_5_C_tested': [(5, True, 0), (5, True, 0)],
        'G_N13_8_5_C_tested': [(8, True, 0), (5, True, 0)],
        'H_6prog_4_4_3_3_3_3_three_C_tested_(programmes_2_3_5)': [(4, False, 0), (4, False, 0), (3, True, 0), (3, True, 0), (3, False, 0), (3, True, 0)],
    }

    for name, alloc in allocs.items():
        want = fix[name]
        ex = _mk_excerpts(alloc)
        key_doc = _make_key_doc(ex, salt='testsalt')
        rng = np.random.default_rng(3)
        for lkind in ('ideal', 'alt_better_E', 'alt_better_C', 'tie-always', 'random', 'always-first'):
            ans = _sim_listener_fc11(key_doc['trials'], lkind, rng)
            res = LSC.score_answers(key_doc, _to_csv(key_doc['trials'], ans))
            if res['status'] != 'VALID':
                got_str = res['status']
            else:
                got_str = 'VALID ' + ','.join(
                    'p%d:%s/%s/%s' % (p['programme_index'], p['C']['verdict'], p['E']['verdict'], p['programme_verdict'])
                    for p in res['programmes']
                )
            assert got_str == want['simulated_listeners'][lkind], (name, lkind)
            assert res['condition2_detail'] == want['CONDITION2_LISTEN_by_listener_as_built'][lkind], (name, lkind)
            if lkind == 'ideal':
                assert res['n_info'] == want['informative_C_as_built'], name
                assert res['condition2_detail'] == want['CONDITION2_LISTEN_ideal_listener_as_built'], name

        # Best-case no-null check
        ex_best = _mk_excerpts([(n, ct, 0) for (n, ct, _nul) in alloc])
        key_best = _make_key_doc(ex_best, salt='testsalt')
        ans_best = _sim_listener_fc11(key_best['trials'], 'ideal', np.random.default_rng(3))
        res_best = LSC.score_answers(key_best, _to_csv(key_best['trials'], ans_best))
        assert res_best['n_info'] == want['informative_C_best_case_no_null'], name
        assert res_best['condition2_detail'] == want['CONDITION2_LISTEN_ideal_listener_best_case_no_null'], name


def test_UT19_score_constants_and_cli_parity(tmp_path):
    parsed = LP.parse_listen_spec_constants(SPEC)
    s112 = parsed['11.2']
    assert LSC.G1_MAX_MISS == s112['G1_MAX_MISS'] == 1
    assert LSC.G1_MIN_PER_KIND == s112['G1_MIN_PER_KIND'] == 3
    assert LSC.G2_REF_MIN == s112['G2_REF_MIN'] == 4
    assert LSC.G2_SDEV_MAX == s112['G2_SDEV_MAX'] == 1
    assert LSC.G3_MAX == s112['G3_MAX'] == 1
    assert LSC.VOID_MAX == s112['VOID_MAX'] == 3
    assert LSC.TOL == s112['TOL'] == 1
    assert LSC.N_C_MIN == parsed['6']['N_C_MIN'] == 20

    # Verify CLI prints full constants table even when score refuses on missing files
    lines = []
    rc = LSN.main([
        'score', '--key', str(tmp_path / 'missing_key.json'),
        '--answers', str(tmp_path / 'missing_ans.csv'),
        '--out', str(tmp_path / 'out'),
    ], out=lines.append)
    assert rc == 2
    assert 'constant [11.2] TOL = 1' in lines
    assert 'constant [6] N_C_MIN = 20' in lines
    assert 'constant [9.3] SEED = 20261205' in lines
