"""Step 8c, phase kit, part 1: SALT/RNG streams, Rule RE, trial lists, FC11 exact parity (structures A-H),
B10/B18 trial checks, UT10 (no T-E2), blinded trial-order.json and B17 verification, and pilot trial order.

No registered data, no network, no tracked audio files.
"""
import collections
import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S8  # noqa: E402

from m1lib import contract  # noqa: E402
from m1lib import listen_constants as K  # noqa: E402
from m1lib import listen_kit as LK  # noqa: E402
from m1lib import listen_panel as LPN  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402

FIX = S8.FIX_LISTEN

SCENARIOS_A_TO_H = {
    'A_3prog_all_C_tested_7_7_6': [(7, True, 0), (7, True, 1), (6, True, 0)],
    'B_3prog_one_C_not_tested_7_7_6': [(7, False, 0), (7, True, 1), (6, True, 0)],
    'C_3prog_two_C_not_tested_7_7_6': [(7, False, 0), (7, False, 0), (6, True, 0)],
    'D_3prog_all_C_not_tested_7_7_6': [(7, False, 0), (7, False, 0), (6, False, 0)],
    'E_6prog_all_C_tested_4_4_3_3_3_3': [(4, True, 0), (4, True, 0), (3, True, 0), (3, True, 0), (3, True, 0), (3, True, 0)],
    'F_N10_two_prog_5_5_C_tested': [(5, True, 0), (5, True, 0)],
    'G_N13_8_5_C_tested': [(8, True, 0), (5, True, 0)],
    'H_6prog_4_4_3_3_3_3_three_C_tested_(programmes_2_3_5)': [
        (4, False, 0), (4, False, 0), (3, True, 0), (3, True, 0), (3, False, 0), (3, True, 0),
    ],
}


def _mk_excerpts(allocs, *, use_prog_map=False):
    ex = []
    prog_map = {}
    for p, (n, ct, nul) in enumerate(allocs):
        prog_map[p] = {'index': p, 'c_tested': ct}
        for k in range(n):
            row = {
                'id': 'e%02d' % (len(ex) + 1),
                'rank': k,
                'null_c': bool(ct and k < nul),
            }
            if use_prog_map:
                row['programme'] = p
            else:
                row['prog'] = p
                row['c_tested'] = ct
            ex.append(row)
    return ex, (prog_map if use_prog_map else None)


# ----------------------------------------------------------------------------------------------------------------
# Salts, RNG streams and B9 excerpt index selection (7.3 B9, 9.3, 9.7, 13.1, 13.3)
# ----------------------------------------------------------------------------------------------------------------
def test_salts_and_b9_rng_match_spec():
    spec_sha = 'a' * 64
    sel_sha = 'b' * 64
    want_a1 = hashlib.sha256(('M1-LISTEN-V1|%s|%s|1' % (spec_sha, sel_sha)).encode('ascii')).hexdigest()[:32]
    want_a2 = hashlib.sha256(('M1-LISTEN-V1|%s|%s|2' % (spec_sha, sel_sha)).encode('ascii')).hexdigest()[:32]
    want_dry = hashlib.sha256(('M1-LISTEN-DRY|%s|%s|1' % (spec_sha, sel_sha)).encode('ascii')).hexdigest()[:32]

    s1 = LK.compute_salt(spec_sha, sel_sha, attempt=1, dry_run=False)
    s2 = LK.compute_salt(spec_sha, sel_sha, attempt=2, dry_run=False)
    sd = LK.compute_salt(spec_sha, sel_sha, attempt=1, dry_run=True)
    assert s1 == want_a1 and s2 == want_a2 and sd == want_dry
    assert len({s1, s2, sd}) == 3 and len(s1) == 32

    b9_a = LK.select_b9_indices(s1, 20)
    b9_b = LK.select_b9_indices(s1, 20)
    b9_other = LK.select_b9_indices(s2, 20)
    assert b9_a == b9_b and len(b9_a) == 2 and len(set(b9_a)) == 2
    assert all(0 <= i < 20 for i in b9_a)
    assert b9_a == [int(x) for x in LK.rng_for(s1, 'b9').permutation(20)[:2]]
    assert b9_a != b9_other
    with pytest.raises(ValueError):
        LK.select_b9_indices(s1, 0)

    r_pil = LK.pilot_order_rng(spec_sha)
    want_seed = int.from_bytes(
        hashlib.sha256(('M1-LISTEN-PILOT|%s|order' % spec_sha).encode('ascii')).digest()[:8],
        'little',
    )
    assert list(r_pil.permutation(24)) == list(
        __import__('numpy').random.default_rng(want_seed).permutation(24)
    )


# ----------------------------------------------------------------------------------------------------------------
# FC11 exact parity across all 8 structures A..H (builder_1d.py / fc11-builder-scorer.json)
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('name,allocs', list(SCENARIOS_A_TO_H.items()))
def test_fc11_exact_parity_all_8_structures(name, allocs):
    fc11 = json.loads((FIX / 'fc11-builder-scorer.json').read_text(encoding='ascii'))
    exp = fc11[name]

    ex, _ = _mk_excerpts(allocs, use_prog_map=False)
    trials, att = LK.build_trial_list('testsalt', ex)
    assert LK.check_b10_trial_list(trials, ex) is True

    # Identical output when excerpts use schema `programme` + external prog_map
    ex_p, pmap = _mk_excerpts(allocs, use_prog_map=True)
    trials_p, att_p = LK.build_trial_list('testsalt', ex_p, prog_map=pmap)
    assert trials == trials_p and att == att_p

    # Exact FC11 metrics and RNG attempt counts
    assert len(ex) == exp['N']
    assert len(trials) == exp['trials']
    assert att == exp['order_attempts_salt_testsalt']
    assert sum(1 for r in trials if r['kind'] == 'T-C') == exp['T_C']
    assert sum(1 for r in trials if r['kind'] == 'T-E') == exp['T_E']
    assert sum(1 for r in trials if r['kind'] == 'T-E2') == 0

    tc_per_prog = {
        str(p): sum(1 for r in trials if r['kind'] == 'T-C' and r['programme'] == p)
        for p in sorted({r['programme'] for r in trials if r['kind'] == 'T-C'})
    }
    te_per_prog = {
        str(p): sum(1 for r in trials if r['kind'] == 'T-E' and r['programme'] == p)
        for p in sorted({r['programme'] for r in trials if r['kind'] == 'T-E'})
    }
    assert tc_per_prog == exp['T_C_per_programme']
    assert te_per_prog == exp['T_E_per_programme']

    per_sitting = {str(s): sum(1 for r in trials if r['sitting'] == s) for s in (1, 2)}
    assert per_sitting == exp['per_sitting']

    # ASCII kind sort inside kinds_per_sitting matches FC11
    kinds_per_sitting = {}
    for s in (1, 2):
        c = collections.Counter(r['kind'] for r in trials if r['sitting'] == s)
        sorted_keys = sorted(c.keys())
        assert sorted_keys == sorted(exp['kinds_per_sitting'][str(s)].keys())
        kinds_per_sitting[str(s)] = {k: c[k] for k in sorted_keys}
    assert kinds_per_sitting == exp['kinds_per_sitting']

    for k in LK.ALL_KINDS:
        got_first = [sum(1 for r in trials if r['kind'] == k and r['ref_first']),
                     sum(1 for r in trials if r['kind'] == k)]
        assert got_first == exp['first_share'][k]

    vfs_ex = {r['excerpt_or_panel_id'] for r in trials if r['kind'] == 'VF-S'}
    vi_ex = {r['excerpt_or_panel_id'] for r in trials if r['kind'] == 'VI'}
    vfr_ids = {r['excerpt_or_panel_id'] for r in trials if r['kind'] == 'VF-R'}
    vr_ids = {r['excerpt_or_panel_id'] for r in trials if r['kind'] == 'VR'}
    rv = LK.rng_for('testsalt', 'validity')
    perm = [int(x) for x in rv.permutation(len(ex))]
    pp = [int(x) for x in rv.permutation(10)]
    assert vfs_ex == {ex[i]['id'] for i in perm[:4]}
    assert vi_ex == {ex[i]['id'] for i in perm[4:10]}
    assert vfr_ids == {'pw%02d' % p for p in pp[:4]}
    assert vr_ids == {'pw%02d' % p for p in pp[4:10]}
    assert {r['excerpt_or_panel_id'] for r in trials if r['kind'] == 'VF-S' and r['sitting'] == 1} == {
        ex[i]['id'] for j, i in enumerate(perm[:4]) if j % 2 == 0
    }
    assert {r['excerpt_or_panel_id'] for r in trials if r['kind'] == 'VF-R' and r['sitting'] == 1} == {
        'pw%02d' % p for j, p in enumerate(pp[:4]) if j % 2 == 0
    }
    assert (not (vfs_ex & vi_ex)) is exp['VFS_VI_disjoint']
    assert exp['excerpts_with_both_test_trials_in_one_sitting'] == 0
    for eid in {r['excerpt_or_panel_id'] for r in trials if r['kind'] in LK.TEST_KINDS}:
        c_trials = [r for r in trials if r['excerpt_or_panel_id'] == eid and r['kind'] in LK.TEST_KINDS]
        if len(c_trials) == 2:
            assert {c_trials[0]['sitting'], c_trials[1]['sitting']} == {1, 2}

    # Determinism & salt sensitivity
    trials_2, att_2 = LK.build_trial_list('testsalt', ex)
    trials_other, _ = LK.build_trial_list('othersalt', ex)
    assert trials == trials_2 and att == att_2
    assert trials != trials_other


# ----------------------------------------------------------------------------------------------------------------
# Rule RE edge cases, UT10 (no T-E2), B10 & B18 negative checks
# ----------------------------------------------------------------------------------------------------------------
def test_UT10_rule_re_and_b10_b18_enforcement():
    # Too few excerpts -> B18
    ex_short, _ = _mk_excerpts([(5, True, 0), (4, True, 0)])
    with pytest.raises(LS.BuildCheckFailed) as ei:
        LK.build_trial_list('s', ex_short)
    assert ei.value.check == 'B18'

    with pytest.raises(LS.BuildCheckFailed) as ei2:
        LK.check_b10_trial_list([], ex_short)
    assert ei2.value.check == 'B18'

    # Wrong panel count -> B10
    ex_ok, _ = _mk_excerpts([(7, True, 0), (7, True, 0), (6, True, 0)])
    with pytest.raises(LS.BuildCheckFailed) as ei3:
        LK.build_trial_list('s', ex_ok, panel_ids=['pw00', 'pw01'])
    assert ei3.value.check == 'B10'

    # Max attempts too small -> B10
    with pytest.raises(LS.BuildCheckFailed) as ei4:
        LK.build_trial_list('testsalt', ex_ok, max_attempts=1)
    assert ei4.value.check == 'B10'

    # Negative B10 mutations against a valid trial list
    base_trials, _ = LK.build_trial_list('testsalt', ex_ok)

    # 1. UT10: T-E2 is forbidden
    bad = [dict(t) for t in base_trials]
    bad[0]['kind'] = 'T-E2'
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad, ex_ok)
    assert e.value.check == 'B10'

    # 2. Missing a trial / count mismatch
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(base_trials[:-1], ex_ok)
    assert e.value.check == 'B10'

    # 3. Same excerpt twice in same sitting (swap excerpt IDs of two opposite-sitting T-E trials so sitting sizes/orders stay valid)
    bad2 = [dict(t) for t in base_trials]
    te_rows = [t for t in bad2 if t['kind'] == 'T-E']
    t1 = te_rows[0]
    t2 = next(t for t in te_rows if t['programme'] == t1['programme'] and t['sitting'] != t1['sitting'])
    t1['excerpt_or_panel_id'], t2['excerpt_or_panel_id'] = t2['excerpt_or_panel_id'], t1['excerpt_or_panel_id']
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad2, ex_ok)
    assert e.value.check == 'B10' and 'two test trials in same sitting' in e.value.detail['what']

    # 3b. Illegal sitting number (e.g. sitting=3) -> B10
    bad_sit = [dict(t) for t in base_trials]
    bad_sit[0]['sitting'] = 3
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad_sit, ex_ok)
    assert e.value.check == 'B10' and 'illegal sitting number' in e.value.detail['what']

    # 4. VF-S and VI share an excerpt
    vfs_id = next(t['excerpt_or_panel_id'] for t in base_trials if t['kind'] == 'VF-S')
    bad3 = [dict(t) for t in base_trials]
    for t in bad3:
        if t['kind'] == 'VI':
            t['excerpt_or_panel_id'] = vfs_id
            break
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad3, ex_ok)
    assert e.value.check == 'B10'

    # 4b. Duplicate VF-S excerpt ID (fewer than 4 distinct VF-S excerpts) -> B10
    bad_vfs = [dict(t) for t in base_trials]
    vfs_idxs = [idx for idx, t in enumerate(bad_vfs) if t['kind'] == 'VF-S']
    bad_vfs[vfs_idxs[1]]['excerpt_or_panel_id'] = bad_vfs[vfs_idxs[0]]['excerpt_or_panel_id']
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad_vfs, ex_ok)
    assert e.value.check == 'B10' and 'VF-S and VI excerpts' in e.value.detail['what']

    # 5. ref_first imbalance in VF-R stratum
    bad4 = [dict(t) for t in base_trials]
    for t in bad4:
        if t['kind'] == 'VF-R':
            t['ref_first'] = True
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad4, ex_ok)
    assert e.value.check == 'B10'

    # 6. Contiguous clip serials broken
    bad5 = [dict(t) for t in base_trials]
    bad5[0]['clip_serials'] = [0, 999]
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad5, ex_ok)
    assert e.value.check == 'B10'

    # 6b. Swapped clip1_arm / clip2_arm
    bad6 = [dict(t) for t in base_trials]
    bad6[0]['clip1_arm'], bad6[0]['clip2_arm'] = bad6[0]['clip2_arm'], bad6[0]['clip1_arm']
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad6, ex_ok)
    assert e.value.check == 'B10'

    # 6c. null=True on T-E
    te_idx = next(idx for idx, t in enumerate(base_trials) if t['kind'] == 'T-E')
    bad7 = [dict(t) for t in base_trials]
    bad7[te_idx]['null'] = True
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad7, ex_ok)
    assert e.value.check == 'B10'

    # 6d. VF-R and VR panel IDs overlap
    vfr_id = next(t['excerpt_or_panel_id'] for t in base_trials if t['kind'] == 'VF-R')
    vr_idx = next(idx for idx, t in enumerate(base_trials) if t['kind'] == 'VR')
    bad8 = [dict(t) for t in base_trials]
    bad8[vr_idx]['excerpt_or_panel_id'] = vfr_id
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.check_b10_trial_list(bad8, ex_ok)
    assert e.value.check == 'B10'

    # 7. _order_ok direct boundary rules: 3 same kind, consecutive same-prog test, >6 consecutive test
    assert LK._order_ok([
        {'kind': 'T-C', 'programme': 0},
        {'kind': 'T-E', 'programme': 1},
        {'kind': 'T-C', 'programme': 0},
    ])
    assert not LK._order_ok([
        {'kind': 'T-C', 'programme': 0},
        {'kind': 'T-E', 'programme': 0},
    ])
    assert not LK._order_ok([
        {'kind': 'T-C', 'programme': 0},
        {'kind': 'T-C', 'programme': 1},
        {'kind': 'T-C', 'programme': 2},
    ])
    assert not LK._order_ok([
        {'kind': 'T-C' if i % 2 == 0 else 'T-E', 'programme': i} for i in range(7)
    ])


# ----------------------------------------------------------------------------------------------------------------
# Blinded trial-order.json and B17 verification
# ----------------------------------------------------------------------------------------------------------------
def test_trial_order_blinding_and_b17_verification(tmp_path):
    ex, _ = _mk_excerpts(SCENARIOS_A_TO_H['A_3prog_all_C_tested_7_7_6'])
    trials, _ = LK.build_trial_list('testsalt', ex)
    rows = LK.trial_order_rows(trials)
    raw = LK.trial_order_bytes(rows)
    sha = LK.trial_order_sha256(trials)
    assert contract.sha256_bytes(raw) == sha
    assert raw.isascii() and raw.endswith(b'\n') and b'\t' not in raw
    for row in rows:
        assert set(row.keys()) == set(LK.TRIAL_ORDER_KEYS)
        assert not (set(row.keys()) & LK.FORBIDDEN_TRIAL_ORDER_KEYS)
    assert 'clip1_arm' not in raw.decode('ascii') and 'clip2_arm' not in raw.decode('ascii')

    to_p = tmp_path / 'trial-order.json'
    to_p.write_bytes(raw)
    key_doc = {'trials': trials, 'order_sha256': sha}
    assert LK.verify_trial_order(key_doc, sha, trial_order_path=to_p) == sha

    # Mutate expected sha -> B17
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.verify_trial_order(key_doc, '0' * 64, trial_order_path=to_p)
    assert e.value.check == 'B17'

    # Mutate a trial position in key_doc -> B17
    bad_key = {'trials': [dict(t) for t in trials]}
    bad_key['trials'][0]['ref_first'] = not bad_key['trials'][0]['ref_first']
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.verify_trial_order(bad_key, sha)
    assert e.value.check == 'B17'

    # Inject forbidden arm key into trial-order.json on disk -> B17
    leaked = [dict(r, clip1_arm='S') for r in rows]
    leaked_raw = LK.trial_order_bytes(leaked)
    leaked_sha = contract.sha256_bytes(leaked_raw)
    to_p.write_bytes(leaked_raw)
    with pytest.raises(LS.BuildCheckFailed) as e:
        LK.verify_trial_order(key_doc, leaked_sha, trial_order_path=to_p)
    assert e.value.check == 'B17'


# ----------------------------------------------------------------------------------------------------------------
# Pilot trial list (13.3: 24 trials, 4 kinds x 6, ref_first == (panel_index % 2 == 0))
# ----------------------------------------------------------------------------------------------------------------
def test_pilot_trial_list_spec_compliance():
    assert LK._pilot_order_ok([{'kind': 'PR'}, {'kind': 'PR'}, {'kind': 'PI'}]) is True
    assert LK._pilot_order_ok([{'kind': 'PR'}, {'kind': 'PR'}, {'kind': 'PR'}]) is False

    spec_sha = 'c' * 64
    trials, attempts = LK.build_pilot_trial_list(spec_sha)
    assert len(trials) == 24 and attempts >= 1
    assert [t['trial'] for t in trials] == ['p%02d' % i for i in range(1, 25)]
    assert all(t['sitting'] == 1 for t in trials)
    counts = collections.Counter(t['kind'] for t in trials)
    assert dict(counts) == {'PF-R': 6, 'PF-S': 6, 'PR': 6, 'PI': 6}
    for i in range(len(trials) - 2):
        assert not (trials[i]['kind'] == trials[i + 1]['kind'] == trials[i + 2]['kind'])
    for t in trials:
        assert t['ref_first'] is (t['panel_index'] % 2 == 0)
        assert t['excerpt_or_panel_id'] == LPN.PANEL_PILOT[t['panel_index']][1]
    assert [s for t in trials for s in t['clip_serials']] == list(range(48))
    trials_2, att_2 = LK.build_pilot_trial_list(spec_sha)
    assert trials == trials_2 and attempts == att_2
    assert trials != LK.build_pilot_trial_list('d' * 64)[0]

    # Exercise rejection branch inside build_pilot_trial_list (find seed where attempts > 1)
    found_retry = False
    for k in range(1, 30):
        t_k, att_k = LK.build_pilot_trial_list('%064x' % k)
        for i in range(len(t_k) - 2):
            assert not (t_k[i]['kind'] == t_k[i + 1]['kind'] == t_k[i + 2]['kind'])
        if att_k > 1:
            found_retry = True
            break
    assert found_retry
