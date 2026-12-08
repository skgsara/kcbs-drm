"""Step 5b tests: M1 cross-block aggregation (T18, T26, A2, A15, ANALYSIS-SPEC 4.9, 6.10 R10)."""
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step5b_support as S5  # noqa: E402

from m1lib import aggregate as agg  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import words as wd  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402


def _t18_block_specs():
    # B1: 2026-12-10T21:58..22:22 (leading & trailing edge=True windows + 4 non-edge windows!)
    #     3205: speech, speech, tcx, tcx (1 TCX programme ending right at block right edge!)
    #     6140: high S1 window count (120 groups/win, 20 S2_mf)
    # B2: 2026-12-11T08:55..09:10 (6140 ONLY -> 3205 ABSENT; 6140 partial=True at replay)
    # B3: 2026-12-11T20:45..21:16 (trailing edge=True window + 6 non-edge windows; 3205 & 6140;
    #     6140 valid=False c1_spread; 3205: tcx, tcx, speech, hq, hq, speech)
    return [
        {
            'block_id': '20261210T215800Z',
            'start_utc': '2026-12-10T21:58:00Z',
            'end_utc': '2026-12-10T22:22:00Z',
            'frequencies_khz': [3205, 6140],
            'freq_cfg': {
                3205: {
                    'state': 'measured',
                    'windows': [
                        {'mode': 'speech', 's1_hi': 40, 's2_af': 10, 's5': 5},
                        {'mode': 'speech', 's1_hi': 50, 's2_mf': 5},
                        {'mode': 'tcx', 's1_hi': 80, 's2_mf': 20, 'mixed_rx': 2},
                        {'mode': 'tcx', 's1_hi': 90, 's2_af': 10, 'rescue': 3},
                    ],
                },
                6140: {
                    'state': 'measured',
                    'windows': [
                        {'mode': 'hq', 's1_hi': 100, 's2_mf': 20},
                        {'mode': 'hq', 's1_hi': 100, 's2_mf': 20},
                        {'mode': 'speech', 's1_hi': 40, 's2_af': 5},
                        {'mode': 'speech', 's1_hi': 40, 's2_af': 5},
                    ],
                },
            },
        },
        {
            'block_id': '20261211T085500Z',
            'start_utc': '2026-12-11T08:55:00Z',
            'end_utc': '2026-12-11T09:10:00Z',
            'frequencies_khz': [6140],
            'freq_cfg': {
                6140: {'state': 'partial', 'stage': 'replay'},
            },
        },
        {
            'block_id': '20261211T204500Z',
            'start_utc': '2026-12-11T20:45:00Z',
            'end_utc': '2026-12-11T21:16:00Z',
            'frequencies_khz': [3205, 6140],
            'freq_cfg': {
                3205: {
                    'state': 'measured',
                    'windows': [
                        {'mode': 'tcx', 's1_hi': 35, 's2_mf': 5},
                        {'mode': 'tcx', 's1_hi': 35, 's2_mf': 5},
                        {'mode': 'speech', 's1_hi': 40, 's5': 4},
                        {'mode': 'hq', 's1_hi': 50, 's1_lo': 10, 's2_af': 10},
                        {'mode': 'hq', 's1_hi': 60, 's2_mf': 5, 's1_idle': 5},
                        {'mode': 'speech', 's1_hi': 40},
                    ],
                },
                6140: {
                    'state': 'valid_false',
                    'reasons': ['c1_spread:edo-6140-20261211T204500Z'],
                    'windows': [{'mode': 'speech', 's1_hi': 10}] * 6,
                },
            },
        },
    ]


def _make_aligned_specs():
    specs = _t18_block_specs()
    from m1lib import clock as clk
    for s in specs:
        b0 = clk.utc_to_ms(s['start_utc'])
        b1 = clk.utc_to_ms(s['end_utc'])
        ws = clk.block_windows(b0, b1)
        for khz, cfg in s['freq_cfg'].items():
            if 'windows' in cfg:
                base = cfg['windows']
                assert sum(1 for w in ws if not w.edge) == len(base)
                out_w = []
                j = 0
                for w in ws:
                    if w.edge:
                        # Put music words in edge=True windows to prove edge windows are never aggregated
                        out_w.append({'mode': 'tcx', 's1_hi': 40})
                    else:
                        out_w.append(base[j])
                        j += 1
                cfg['windows'] = out_w
    return specs


def test_T18_and_A2_aggregation_sums_ratios_programmes_nights_and_not_measured(tmp_path):
    specs = _make_aligned_specs()
    setup = S5.build_synthetic_session_repo(tmp_path, specs, commit_session_manifest=True)

    # Confirm aggregate_blocks reads NO keys/units/groups (none exist in out_root!)
    for p in setup['out_root'].rglob('*'):
        assert not p.name.startswith(('keys_', 'units_', 'groups_'))

    out_agg = tmp_path / 'agg_out'
    p = subprocess.run(
        [
            sys.executable, '-B', str(S5.M1 / 'aggregate_blocks.py'),
            '--repo-root', str(setup['repo']),
            '--out-root', str(setup['out_root']),
            '--session-manifest', str(setup['session_manifest_path']),
            '--out', str(out_agg),
        ],
        cwd=str(S5.REPO), capture_output=True, text=True, check=False,
    )
    assert p.returncode == 0, p.stderr
    doc = json.loads((out_agg / 'aggregate.json').read_text(encoding='ascii'))
    summary = (out_agg / 'aggregate_summary.txt').read_text(encoding='ascii')
    assert sorted(doc['frequencies']) == ['3205', '6140']

    # 1. Frequency 3205: measured in B1 & B3; absent in B2 -> "2 of 2 blocks measured", 2 nights
    f3205 = doc['frequencies']['3205']
    assert f3205['blocks_measured'] == {'n': 2, 'm': 2, 'line': '2 of 2 blocks measured'}
    assert [b['block_id'] for b in f3205['measured_blocks']] == ['20261210T215800Z', '20261211T204500Z']
    assert f3205['not_measured_blocks'] == []
    assert f3205['absent_blocks'] == [{'block_id': '20261211T085500Z', 'status': 'not_recorded'}]

    c3205_b1 = setup['blocks']['20261210T215800Z']['freq_artifacts'][3205]['coverage']
    c3205_b3 = setup['blocks']['20261211T204500Z']['freq_artifacts'][3205]['coverage']

    # Genuine edge=True windows existed and were excluded from non-edge totals
    assert any(w['edge'] for w in c3205_b1['windows']) and any(w['edge'] for w in c3205_b3['windows'])
    for s_id in ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7'):
        assert f3205['total']['S'][s_id] == c3205_b1['total']['S'][s_id] + c3205_b3['total']['S'][s_id]
    assert f3205['total']['windows'] == 4 + 6 == c3205_b1['total']['windows'] + c3205_b3['total']['windows']

    # Exact ratio checks from summed integers across N1, N1_rec, N1_unit, N1_late, N1_site, N2, N2_m8, N2_words, N1_hat
    t_row = f3205['total']
    for key in ('N1', 'N1_rec', 'N1_unit', 'N1_late', 'N2', 'N2_m8'):
        num = c3205_b1['total'][key]['num'] + c3205_b3['total'][key]['num']
        den = c3205_b1['total'][key]['den'] + c3205_b3['total'][key]['den']
        assert t_row[key]['num'] == num and t_row[key]['den'] == den
        if 'value' in t_row[key]:
            assert t_row[key]['value'] == pytest.approx(num / den)
    for site in ('jl1edu', 'edo'):
        snum = c3205_b1['total']['N1_site'][site]['num'] + c3205_b3['total']['N1_site'][site]['num']
        sden = c3205_b1['total']['N1_site'][site]['den'] + c3205_b3['total']['N1_site'][site]['den']
        assert t_row['N1_site'][site]['num'] == snum and t_row['N1_site'][site]['den'] == sden
    for k_idx in range(4):
        wk_num = c3205_b1['total']['words']['Wkeyed'][k_idx] + c3205_b3['total']['words']['Wkeyed'][k_idx]
        wk_den = c3205_b1['total']['words']['Wrx'][k_idx] + c3205_b3['total']['words']['Wrx'][k_idx]
        assert t_row['N2_words'][k_idx]['num'] == wk_num and t_row['N2_words'][k_idx]['den'] == wk_den
        if wk_den > 0:
            assert t_row['N2_words'][k_idx]['value'] == pytest.approx(wk_num / wk_den)
    avg_block_n1 = 0.5 * (c3205_b1['total']['N1']['value'] + c3205_b3['total']['N1']['value'])
    assert abs(t_row['N1']['value'] - avg_block_n1) > 1e-4

    # Music qualified & exact N1_hat / C11 consistency
    want_mq_n = c3205_b1['music']['music_qualified']['n'] + c3205_b3['music']['music_qualified']['n']
    want_mq_m = c3205_b1['music']['music_qualified']['m'] + c3205_b3['music']['music_qualified']['m']
    assert f3205['music']['music_qualified'] == {'n': want_mq_n, 'm': want_mq_m}
    import numpy as np
    def _wt(wdict):
        wt = wd.WordTally()
        for vec_name in agg.WORD_VECTORS:
            setattr(wt, vec_name, np.asarray(wdict[vec_name], dtype=np.int64))
        wt.other_e8_f7 = int(wdict['other_e8_f7'])
        return wt
    non_edge_tallies = [_wt(w['words']) for w in c3205_b1['windows'] + c3205_b3['windows'] if not w['edge']]
    want_n1_hat = wd.n1_hat(non_edge_tallies, 250)
    assert t_row['N1_hat'] == want_n1_hat
    assert len(t_row['N1_hat']) == 4 and len(f3205['c11_bias']['rows']['total']) == 4
    c11 = f3205['c11_bias']
    assert c11['id'] == 'C11'
    assert c11['status'] == ('FAIL' if c11['failing'] else 'PASS')
    for c_entry, hat_entry in zip(c11['rows']['total'], t_row['N1_hat']):
        assert c_entry['bias'] == hat_entry['bias']
        assert c_entry['reason'] == hat_entry['reason']
        assert c_entry['reliable'] == hat_entry['reliable']
    for c_m, hat_m in zip(c11['rows']['music'], f3205['music']['N1_hat']):
        assert c_m['bias'] == hat_m['bias'] and c_m['reliable'] == hat_m['reliable']

    # Adjacent TCX programmes at B1 end & B3 start MUST NOT merge into one programme!
    progs = f3205['programmes']
    assert len(progs) == 3
    assert [(p['block_id'], p['label'], p['windows']) for p in progs] == [
        ('20261210T215800Z', 'music-TCX-heavy', 2),
        ('20261211T204500Z', 'music-TCX-heavy', 2),
        ('20261211T204500Z', 'music-HQ-heavy', 2),
    ]
    l3205_b1 = setup['blocks']['20261210T215800Z']['freq_artifacts'][3205]['labels']
    l3205_b3 = setup['blocks']['20261211T204500Z']['freq_artifacts'][3205]['labels']
    want_hq = sum(int(w['hq']) for w in l3205_b1['windows'] + l3205_b3['windows'] if not w['edge'])
    want_tcx = sum(int(w['tcx20']) for w in l3205_b1['windows'] + l3205_b3['windows'] if not w['edge'])
    assert want_hq > 0 and want_tcx > 0 and want_hq != want_tcx
    c5_3205 = f3205['condition_5']
    assert c5_3205['hq_share_frequency'] == {
        'num': want_hq, 'den': want_hq + want_tcx, 'value': want_hq / (want_hq + want_tcx),
    }
    assert c5_3205['nights'] == 2 and c5_3205['night_dates'] == ['2026-12-10', '2026-12-11']
    assert c5_3205['programmes'] == 3 and c5_3205['tcx_heavy_programmes'] == 2 and c5_3205['hq_heavy_programmes'] == 1
    assert c5_3205['meets_condition_5'] is True

    # Drift integers, rates, label_classes, word_classes match exact sums; per-block flags preserved
    d3205_b1 = setup['blocks']['20261210T215800Z']['freq_artifacts'][3205]['drift']
    d3205_b3 = setup['blocks']['20261211T204500Z']['freq_artifacts'][3205]['drift']
    db = f3205['drift']['block']
    assert db['n'] == d3205_b1['block']['n'] + d3205_b3['block']['n']
    assert db['accepted'] == d3205_b1['block']['accepted'] + d3205_b3['block']['accepted']
    assert db['rescue'] == d3205_b1['block']['rescue'] + d3205_b3['block']['rescue']
    assert db['rate'] == pytest.approx(db['accepted'] / db['n'])
    assert db['prev_rate'] == pytest.approx(db['prev_used'] / db['n'])
    assert 'word_classes' in db and set(f3205['drift']['label_classes']) == set(d3205_b1['label_classes'])
    assert len(f3205['drift']['flags']) == len(d3205_b1['flags']) + len(d3205_b3['flags'])

    # 2. Frequency 6140: B1 measured, B2 partial=True, B3 valid=False -> "1 of 3 blocks measured", nights=1 (NOT 2!)
    f6140 = doc['frequencies']['6140']
    assert f6140['blocks_measured'] == {'n': 1, 'm': 3, 'line': '1 of 3 blocks measured'}
    assert [b['block_id'] for b in f6140['measured_blocks']] == ['20261210T215800Z']
    assert f6140['not_measured_blocks'] == [
        {'block_id': '20261211T085500Z', 'valid': True, 'partial': True, 'stage': 'replay', 'reasons': ['wall_limit_exceeded', 'partial']},
        {'block_id': '20261211T204500Z', 'valid': False, 'partial': False, 'stage': 'done', 'reasons': ['c1_spread:edo-6140-20261211T204500Z']},
    ]
    c6140_b1 = setup['blocks']['20261210T215800Z']['freq_artifacts'][6140]['coverage']
    assert f6140['total']['S'] == c6140_b1['total']['S']
    assert f6140['condition_5']['nights'] == 1 and f6140['condition_5']['meets_nights'] is False
    assert '1 of 3 blocks measured' in summary
    assert 'NOT MEASURED 20261211T085500Z' in summary
    assert 'NOT MEASURED 20261211T204500Z' in summary
    assert 'ABSENT 20261211T085500Z: not recorded' in summary

    # 3. Default --repo-root and --spec resolve cleanly to REPO_DEFAULT without broken paths
    out_agg_def = tmp_path / 'agg_default_repo'
    p_def = subprocess.run(
        [
            sys.executable, '-B', str(S5.M1 / 'aggregate_blocks.py'),
            '--allow-uncommitted',
            '--allow-uncommitted-session-manifest',
            '--blocks-dir', str(setup['blocks_dir']),
            '--registry', str(setup['registry_path']),
            '--session-manifest', str(setup['session_manifest_path']),
            '--out-root', str(setup['out_root']),
            '--out', str(out_agg_def),
        ],
        cwd=str(tmp_path), capture_output=True, text=True, check=False,
    )
    assert p_def.returncode == 0, p_def.stderr
    assert (out_agg_def / 'aggregate.json').read_bytes() == (out_agg / 'aggregate.json').read_bytes()


def test_late_conflict_on_s1_and_drift_flags_not_recomputed_when_pooled(tmp_path):
    # Construct two blocks testing:
    # (a) late_conflict on S1 group (held_units = 2 < 3 while complete_in = True & Wpart = 20*S5)
    # (b) two unflagged 50% blocks (n=80 each -> 40/80 F1 False per block) pooled n=160 still emits 0 flags!
    # (c) Block 1 flagged + Block 2 passing preserves Block 1's flag without pooled test recomputation!
    b1_id, b2_id = '20261210T220000Z', '20261211T220000Z'
    specs = [
        {
            'block_id': b1_id, 'start_utc': '2026-12-10T22:00:00Z', 'end_utc': '2026-12-10T22:10:00Z',
            'frequencies_khz': [6140],
            'freq_cfg': {6140: {'state': 'measured', 'windows': [
                {'mode': 'speech', 's1_hi': 20, 's2_mf': 20, 's5': 2},
                {'mode': 'speech', 's1_hi': 20, 's2_mf': 20},
            ]}},
        },
        {
            'block_id': b2_id, 'start_utc': '2026-12-11T22:00:00Z', 'end_utc': '2026-12-11T22:10:00Z',
            'frequencies_khz': [6140],
            'freq_cfg': {6140: {'state': 'measured', 'windows': [
                {'mode': 'speech', 's1_hi': 20, 's2_mf': 20},
                {'mode': 'speech', 's1_hi': 20, 's2_mf': 20},
            ]}},
        },
    ]
    setup = S5.build_synthetic_session_repo(tmp_path, specs, commit_session_manifest=False)

    # Modify B1 coverage_6140.json non-edge window 0 to represent an S1 group with a late_conflict (held_units=2 < 3)
    b1_dir = setup['out_root'] / b1_id
    cov1_p = b1_dir / 'coverage_6140.json'
    cov1 = json.loads(cov1_p.read_text(encoding='ascii'))
    # S1=40 -> 3*40=120 without conflict, 119 with 1 late_conflict; S5=2 -> 2 held units -> total units_held=121!
    cov1['windows'][0]['N1_unit']['num'] -= 1
    cov1_raw = contract.dumps_json(cov1).encode('ascii')
    cov1_p.write_bytes(cov1_raw)
    rep1_p = b1_dir / 'report.json'
    rep1 = json.loads(rep1_p.read_text(encoding='ascii'))
    rep1['frequencies']['6140']['outputs']['coverage_6140.json'] = contract.sha256_bytes(cov1_raw)
    rep1_p.write_bytes(contract.dumps_json(rep1).encode('ascii'))

    sm_path = setup['session_manifest_path']
    sm_doc = agg.build_session_manifest(setup['repo'], setup['out_root'])
    agg.write_session_manifest(sm_path, sm_doc)
    S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
    S5.git(setup['repo'], 'commit', '-m', 'commit late-conflict sm')

    doc = agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
    f6140 = doc['frequencies']['6140']
    # Late conflict preserved in summed N1_unit (1 missing unit out of total) while Wpart/S5 stay exact!
    assert f6140['total']['words']['Wpart'] == [40, 0, 0, 0]
    # 80 + 80 = 160 groups at 50% accepted (each block n=80 < N_MIN=100 unflagged -> pooled still 0 flags!)
    assert f6140['drift']['block']['n'] == 160 and f6140['drift']['block']['accepted'] == 80
    assert f6140['drift']['flags'] == []


def test_A15_supplementary_attempt2_printed_without_entering_any_sum(tmp_path):
    specs = _make_aligned_specs()
    setup = S5.build_synthetic_session_repo(tmp_path, specs, commit_session_manifest=True)
    base_doc = agg.aggregate_session(setup['session_manifest_path'], setup['repo'], setup['out_root'])

    # Build a supplementary attempt-2 report for partial block B2 (20261211T085500Z) in a SEPARATE dir outside out_root
    b2_id = '20261211T085500Z'
    first_sha = next(b['report_sha256'] for b in setup['session_manifest']['blocks'] if b['block_id'] == b2_id)
    supp_dir = tmp_path / 'out_attempt2' / b2_id
    supp_res = S5.build_synthetic_freq_files(
        supp_dir, khz=6140, start_utc='2026-12-11T08:55:00Z', end_utc='2026-12-11T09:10:00Z',
        spec_sha256=setup['spec_sha256'],
        window_specs=[{'mode': 'hq', 's1_hi': 60}] * 3,
    )
    rep2 = S5.make_synthetic_report(
        setup['blocks'][b2_id]['manifest'],
        setup['spec_sha256'],
        {
            '6140': {
                'valid': True, 'reasons': [], 'partial': False, 'stage': 'done',
                'outputs': supp_res['outputs'], 'checks': {}, 'totals': dict(supp_res['coverage']['total']),
            }
        },
        attempt=2,
        rerun_of=first_sha,
        rerun_hash_match={'ok': True, 'mismatches': []},
    )
    supp_rpath = supp_dir / 'report.json'
    supp_rpath.write_bytes(contract.dumps_json(rep2).encode('ascii'))

    out_agg = tmp_path / 'agg_supp'
    p = subprocess.run(
        [
            sys.executable, '-B', str(S5.M1 / 'aggregate_blocks.py'),
            '--repo-root', str(setup['repo']),
            '--out-root', str(setup['out_root']),
            '--session-manifest', str(setup['session_manifest_path']),
            '--out', str(out_agg),
            '--supplementary-report', '%s=%s' % (b2_id, supp_rpath),
        ],
        cwd=str(S5.REPO), capture_output=True, text=True, check=False,
    )
    assert p.returncode == 0, p.stderr
    supp_doc = json.loads((out_agg / 'aggregate.json').read_text(encoding='ascii'))
    summary = (out_agg / 'aggregate_summary.txt').read_text(encoding='ascii')

    # Frequencies / sums / nights / programmes / blocks_measured are IDENTICAL to base_doc
    assert supp_doc['frequencies'] == base_doc['frequencies']
    assert len(supp_doc['supplementary']) == 1
    assert supp_doc['supplementary'][0]['block_id'] == b2_id
    assert supp_doc['supplementary'][0]['enters_sums'] is False
    assert supp_doc['supplementary'][0]['frequencies']['6140']['stage'] == 'done'
    assert 'SUPPLEMENTARY attempt=2 20261211T085500Z' in summary
    assert 'windows=3,N1=' in summary and ',N2=' in summary

    # Bad supplementary attempt=1, attempt=True (bool), and malformed totals refused R10
    bad_s = tmp_path / 'bad_supp.json'
    for bad_supp_mut in (
        lambda d: d.__setitem__('attempt', 1),
        lambda d: d.__setitem__('attempt', True),
        lambda d: d['frequencies']['6140'].__setitem__('totals', {'windows': 3, 'N1': 'bad', 'N2': {'num': 1}}),
    ):
        rep_bad = json.loads(contract.dumps_json(rep2))
        bad_supp_mut(rep_bad)
        bad_s.write_bytes(contract.dumps_json(rep_bad).encode('ascii'))
        with pytest.raises(Refusal) as ex:
            agg.aggregate_session(setup['session_manifest_path'], setup['repo'], setup['out_root'],
                                  supplementary_reports={b2_id: bad_s})
        assert ex.value.run_level and 'R10' in ex.value.reasons

    # CLI malformed & duplicate --supplementary-report exit 2 without creating out_dir
    for bad_args in (
        ['--supplementary-report', 'missing_equals'],
        ['--supplementary-report', '%s=%s' % (b2_id, supp_rpath), '--supplementary-report', '%s=%s' % (b2_id, supp_rpath)],
    ):
        bad_out = tmp_path / ('bad_cli_out_%d' % len(bad_args))
        p_bad = subprocess.run(
            [
                sys.executable, '-B', str(S5.M1 / 'aggregate_blocks.py'),
                '--repo-root', str(setup['repo']),
                '--out-root', str(setup['out_root']),
                '--session-manifest', str(setup['session_manifest_path']),
                '--out', str(bad_out),
            ] + bad_args,
            cwd=str(S5.REPO), capture_output=True, text=True, check=False,
        )
        assert p_bad.returncode == 2 and 'R10' in p_bad.stderr and not bad_out.exists()


def test_T26_aggregate_blocks_r10_refusals(tmp_path):
    setup = S5.build_synthetic_session_repo(tmp_path / 'r1', _make_aligned_specs(), commit_session_manifest=True)
    sm_path = setup['session_manifest_path']
    sm_orig = sm_path.read_bytes()

    # 1. Uncommitted edit to session-manifest.json
    sm_path.write_bytes(sm_orig + b' ')
    out_ref = tmp_path / 'ref_out'
    p = subprocess.run(
        [
            sys.executable, '-B', str(S5.M1 / 'aggregate_blocks.py'),
            '--repo-root', str(setup['repo']),
            '--out-root', str(setup['out_root']),
            '--session-manifest', str(sm_path),
            '--out', str(out_ref),
        ],
        cwd=str(S5.REPO), capture_output=True, text=True, check=False,
    )
    assert p.returncode == 2 and 'R10' in p.stderr and not out_ref.exists()
    sm_path.write_bytes(sm_orig)

    # 2. Missing block from session-manifest
    sm_data = json.loads(sm_orig.decode('ascii'))
    sm_missing = dict(sm_data, blocks=sm_data['blocks'][:-1])
    sm_path.write_bytes(contract.dumps_json(sm_missing).encode('ascii'))
    S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
    S5.git(setup['repo'], 'commit', '-m', 'drop one block')
    with pytest.raises(Refusal) as ex1:
        agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
    assert ex1.value.run_level and 'R10' in ex1.value.reasons and 'session_manifest_blocks_mismatch' in ex1.value.reasons

    # 3. Extra listed block in session-manifest that does not exist in blocks/
    sm_extra = dict(sm_data, blocks=sm_data['blocks'] + [{
        'block_id': '20261212T220000Z', 'manifest_sha256': 'a' * 64, 'report_sha256': 'b' * 64,
    }])
    sm_path.write_bytes(contract.dumps_json(sm_extra).encode('ascii'))
    S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
    S5.git(setup['repo'], 'commit', '-m', 'extra block')
    with pytest.raises(Refusal) as ex2:
        agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
    assert ex2.value.run_level and 'R10' in ex2.value.reasons

    # 4. Unsorted committed session-manifest.json and bool version=True
    sm_unsorted = dict(sm_data, blocks=list(reversed(sm_data['blocks'])))
    sm_path.write_bytes(contract.dumps_json(sm_unsorted).encode('ascii'))
    S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
    S5.git(setup['repo'], 'commit', '-m', 'unsorted sm')
    with pytest.raises(Refusal) as ex_sort:
        agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
    assert ex_sort.value.run_level and 'R10' in ex_sort.value.reasons and 'session_manifest_unsorted' in ex_sort.value.reasons

    sm_bool_ver = dict(sm_data, version=True)
    sm_path.write_bytes(contract.dumps_json(sm_bool_ver).encode('ascii'))
    S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
    S5.git(setup['repo'], 'commit', '-m', 'bool version sm')
    with pytest.raises(Refusal) as ex_ver:
        agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
    assert ex_ver.value.run_level and 'R10' in ex_ver.value.reasons and 'session_manifest_malformed' in ex_ver.value.reasons

    # Restore exact sm_orig and commit
    sm_path.write_bytes(sm_orig)
    S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
    S5.git(setup['repo'], 'commit', '-m', 'restore sm')

    # 5. Tampered report.json, coverage, labels, drift sha256s on disk
    rp = setup['out_root'] / '20261210T215800Z' / 'report.json'
    rp_bytes = rp.read_bytes()
    rp.write_bytes(rp_bytes + b' ')
    with pytest.raises(Refusal) as ex3:
        agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
    assert ex3.value.run_level and 'R10' in ex3.value.reasons and 'report_sha256_mismatch' in ex3.value.reasons
    rp.write_bytes(rp_bytes)

    for out_file in ('coverage_3205.json', 'labels_3205.json', 'drift_3205.json'):
        fp = setup['out_root'] / '20261210T215800Z' / out_file
        orig_fp = fp.read_bytes()
        fp.write_bytes(orig_fp + b' ')
        with pytest.raises(Refusal) as ex_f:
            agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
        assert ex_f.value.run_level and 'R10' in ex_f.value.reasons and 'output_sha256_mismatch' in ex_f.value.reasons
        fp.write_bytes(orig_fp)

    # 5b. SHA-consistent semantic tampering of labels, drift, and coverage refused cleanly as R10
    def _expect_r10_with_mutated_output(bid, fname, mut_fn, expected_reason):
        bdir = setup['out_root'] / bid
        fp = bdir / fname
        brp = bdir / 'report.json'
        orig_f = fp.read_bytes()
        orig_r = brp.read_bytes()
        try:
            doc_m = json.loads(orig_f.decode('ascii'))
            mut_fn(doc_m)
            raw_m = contract.dumps_json(doc_m).encode('ascii')
            fp.write_bytes(raw_m)
            rep_m = json.loads(orig_r.decode('ascii'))
            rep_m['frequencies']['3205']['outputs'][fname] = contract.sha256_bytes(raw_m)
            raw_r = contract.dumps_json(rep_m).encode('ascii')
            brp.write_bytes(raw_r)
            sm_m = json.loads(sm_orig.decode('ascii'))
            for bentry in sm_m['blocks']:
                if bentry['block_id'] == bid:
                    bentry['report_sha256'] = contract.sha256_bytes(raw_r)
            sm_path.write_bytes(contract.dumps_json(sm_m).encode('ascii'))
            S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
            S5.git(setup['repo'], 'commit', '-m', 'semantic tamper ' + expected_reason)
            with pytest.raises(Refusal) as ex_sem:
                agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
            assert ex_sem.value.run_level and 'R10' in ex_sem.value.reasons
            assert expected_reason in ex_sem.value.reasons
        finally:
            fp.write_bytes(orig_f)
            brp.write_bytes(orig_r)
            sm_path.write_bytes(sm_orig)
            S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
            S5.git(setup['repo'], 'commit', '-m', 'restore after ' + expected_reason)

    for lbl_mut in (
        lambda d: d['windows'][1].__setitem__('label', 'music-mixed'),
        lambda d: d['windows'][1].__setitem__('start_utc', '2099-01-01T00:00:00Z'),
        lambda d: d['windows'][0].__setitem__('edge', not d['windows'][0]['edge']),
    ):
        _expect_r10_with_mutated_output('20261210T215800Z', 'labels_3205.json', lbl_mut, 'labels_coverage_window_mismatch')
    _expect_r10_with_mutated_output(
        '20261211T204500Z', 'labels_3205.json',
        lambda d: d['programmes'][0].__setitem__('label', 'music-HQ-heavy'),
        'labels_coverage_programme_mismatch',
    )
    _expect_r10_with_mutated_output(
        '20261210T215800Z', 'drift_3205.json',
        lambda d: d.__setitem__('valid', False),
        'drift_header_mismatch',
    )
    _expect_r10_with_mutated_output(
        '20261210T215800Z', 'drift_3205.json',
        lambda d: d.__setitem__('flags', [123]),
        'drift_row_invalid',
    )

    def _neg_s6_preserve_sum(doc_c):
        s_map = doc_c['windows'][1]['S']
        s_map['S7'] += s_map['S6'] + 5
        s_map['S6'] = -5

    for cov_mut in (
        lambda d: d['windows'][1]['S'].__setitem__('S7', True),
        lambda d: d['windows'][1]['S'].__setitem__('S7', False),
        lambda d: d['windows'][1]['S'].__setitem__('S7', -10),
        _neg_s6_preserve_sum,
        lambda d: d['windows'][1].__setitem__('airtime_groups', 10),
    ):
        _expect_r10_with_mutated_output('20261210T215800Z', 'coverage_3205.json', cov_mut, 'coverage_row_invalid')

    # 6. Pathological partial=True with stage='done' stays NOT MEASURED (allow_uncommitted_session_manifest test check)
    rep_p = json.loads(rp_bytes.decode('ascii'))
    rep_p['frequencies']['3205']['partial'] = True
    rep_p['frequencies']['3205']['stage'] = 'done'
    rp_new = contract.dumps_json(rep_p).encode('ascii')
    rp.write_bytes(rp_new)
    sm_p = json.loads(sm_orig.decode('ascii'))
    sm_p['blocks'][0]['report_sha256'] = contract.sha256_bytes(rp_new)
    sm_path.write_bytes(contract.dumps_json(sm_p).encode('ascii'))
    S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
    S5.git(setup['repo'], 'commit', '-m', 'partial with stage done')
    doc_p = agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
    assert doc_p['frequencies']['3205']['blocks_measured'] == {'n': 1, 'm': 2, 'line': '1 of 2 blocks measured'}
    assert doc_p['frequencies']['3205']['not_measured_blocks'][0]['partial'] is True

    # 7. External spec_path outside repo_root under require_git=True refused R10
    ext_spec = tmp_path / 'external_spec.md'
    ext_spec.write_bytes(setup['spec_path'].read_bytes())
    with pytest.raises(Refusal) as ex_ext:
        agg.aggregate_session(sm_path, setup['repo'], setup['out_root'], spec_path=ext_spec, require_git=True)
    assert ex_ext.value.run_level and 'R10' in ex_ext.value.reasons

    # 8. Spec sha256 mismatch in session-manifest.json
    sm_bad_spec = dict(sm_p, spec_sha256='f' * 64)
    sm_path.write_bytes(contract.dumps_json(sm_bad_spec).encode('ascii'))
    S5.git(setup['repo'], 'add', str(sm_path.relative_to(setup['repo'])))
    S5.git(setup['repo'], 'commit', '-m', 'bad spec in sm')
    with pytest.raises(Refusal) as ex5:
        agg.aggregate_session(sm_path, setup['repo'], setup['out_root'])
    assert ex5.value.run_level and 'R10' in ex5.value.reasons and 'spec_sha256_mismatch' in ex5.value.reasons
