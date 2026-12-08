"""Step 5a tests: determinism (T11), cold-pass states (T15), 3h partial stop + attempt 2 (T25),
Step 3 labels-before-replay, Step 2b C1/C5 consequences, and report.json schema (ANALYSIS-SPEC 0.5, 1.3, 6.2-6.4, 7)."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step5a_support as S  # noqa: E402

from m1lib import clock as clk  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import driver  # noqa: E402
from m1lib import groups as grpmod  # noqa: E402


def _tree_hashes(out_dir):
    out_dir = Path(out_dir)
    out_real = str(out_dir.resolve())
    hashes = {}
    for p in sorted(out_dir.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(out_dir).as_posix()
        if rel == 'runtime.json':
            continue
        if rel.endswith('/rx/transport/provenance.json'):
            norm = p.read_text(encoding='ascii').replace(out_real, '<OUT>').encode('ascii')
            hashes[rel] = contract.sha256_bytes(norm)
        else:
            hashes[rel] = contract.sha256_file(p)
    return hashes


def _run(setup, out_dir, *, jobs=1, keep_strace=False, run_c9=False, extra_runners=None, **kw):
    runners = extra_runners or S.make_synthetic_cell_runners(clk.utc_to_ms(setup['manifest']['start_utc']))
    return driver.run_block(
        repo_root=setup['repo'],
        manifest_path=setup['manifest_path'],
        block_dir=setup['block_dir'],
        out_dir=out_dir,
        jobs=jobs,
        keep_strace=keep_strace,
        run_c9=run_c9,
        canary_fn=runners['canary_fn'],
        cold_runner=runners['cold_runner'],
        timing_runner=runners['timing_runner'],
        dream_prefix_factory=runners['dream_prefix_factory'],
        solver=runners.get('solver'),
        role0_flags=runners.get('role0_flags'),
        batch_solver=runners.get('batch_solver'),
        model=runners['model'],
        **S.ok_env_seams(),
        **kw,
    )


# ----------------------------------------------------------------------------------------------------------------
# T11: determinism (two runs and --jobs 1 vs --jobs 2)
# ----------------------------------------------------------------------------------------------------------------
def test_T11_determinism_same_hashes_across_runs_and_jobs_1_vs_2(tmp_path):
    setup = S.make_synthetic_repo(tmp_path, freqs=(3205, 6140))
    out1 = tmp_path / 'out_j1_a'
    out2 = tmp_path / 'out_j1_b'
    out3 = tmp_path / 'out_j2'

    rep1 = _run(setup, out1, jobs=1)
    rep2 = _run(setup, out2, jobs=1)
    rep3 = _run(setup, out3, jobs=2)

    h1, h2, h3 = _tree_hashes(out1), _tree_hashes(out2), _tree_hashes(out3)
    assert set(h1) == set(h2) == set(h3)
    assert h1 == h2
    assert h1 == h3

    # runtime.json exists separately with wall info while report.json stays deterministic
    for d in (out1, out2, out3):
        assert (d / 'runtime.json').is_file()
        assert (d / 'block.json').is_file()
        assert (d / 'report.json').is_file()
        rt = json.loads((d / 'runtime.json').read_text(encoding='ascii'))
        assert 'total_wall_s' in rt and 'frequencies' in rt

    assert rep1 == rep2 == rep3
    assert set(rep1['frequencies']) == {'3205', '6140'}
    assert rep1['absent_frequencies'] == {}
    # strace.log is deleted by default (6.4)
    assert not list(out1.rglob('strace.log'))


def test_single_frequency_block_leaves_absent_frequency_out_of_report_frequencies(tmp_path):
    setup = S.make_synthetic_repo(tmp_path, freqs=(6140,))
    out = tmp_path / 'out'
    rep = _run(setup, out)
    assert list(rep['frequencies']) == ['6140']
    assert rep['absent_frequencies'] == {'3205': 'not recorded'}


# ----------------------------------------------------------------------------------------------------------------
# Step 3 of 0.5: labels_<kHz>.json written & hashed BEFORE replay runs; block.json before cold pass
# ----------------------------------------------------------------------------------------------------------------
def test_step05_order_block_json_before_cold_and_labels_written_before_replay(tmp_path):
    setup = S.make_synthetic_repo(tmp_path, freqs=(6140,))
    out = tmp_path / 'out'
    runners = S.make_synthetic_cell_runners(clk.utc_to_ms(setup['manifest']['start_utc']))
    seen = {'block_before_cold': False, 'labels_sha_before_solve': None}

    orig_cold = runners['cold_runner']
    orig_solver = runners['solver']

    def checked_cold(stem, wav_path, rx_dir):
        if (out / 'block.json').is_file():
            bdoc = json.loads((out / 'block.json').read_text(encoding='ascii'))
            assert 'cold_state' not in bdoc['cells'][0]
            seen['block_before_cold'] = True
        return orig_cold(stem, wav_path, rx_dir)

    def checked_solver(tails, mdl, **kw):
        lp = out / 'labels_6140.json'
        assert lp.is_file()
        if seen['labels_sha_before_solve'] is None:
            seen['labels_sha_before_solve'] = contract.sha256_file(lp)
        return orig_solver(tails, mdl, **kw)

    runners['cold_runner'] = checked_cold
    runners['solver'] = checked_solver
    rep = _run(setup, out, extra_runners=runners)
    assert seen['block_before_cold'] is True
    assert seen['labels_sha_before_solve'] == rep['frequencies']['6140']['outputs']['labels_6140.json']


# ----------------------------------------------------------------------------------------------------------------
# T15: cold-pass states (no_lock, cold_pass_failed, ok+cold_exit_nonzero, K3 no_receipt)
# ----------------------------------------------------------------------------------------------------------------
def test_T15_cold_pass_states_c5_not_applicable_and_s6_coverage(tmp_path):
    cells_spec = [
        {'site': 'jl1edu', 'khz': 6140, 'stamp': '20261210T220000Z', 'receipt': True, 'csv': True},
        {'site': 'edo', 'khz': 6140, 'stamp': '20261210T220000Z', 'receipt': True, 'csv': True},
        {'site': 'jl1edu', 'khz': 6140, 'stamp': '20261210T220500Z', 'receipt': False, 'csv': False},
        {'site': 'edo', 'khz': 6140, 'stamp': '20261210T220500Z', 'receipt': True, 'csv': False},
    ]
    setup = S.make_synthetic_repo(tmp_path, freqs=(6140,), cells_spec=cells_spec)
    out = tmp_path / 'out'
    modes = {
        'jl1edu-6140-20261210T220000Z': 'ok',
        'edo-6140-20261210T220000Z': 'no_lock',
        'jl1edu-6140-20261210T220500Z': 'cold_pass_failed_bad_msc',
        'edo-6140-20261210T220500Z': 'cold_pass_failed_no_transport',
    }
    runners = S.make_synthetic_cell_runners(
        clk.utc_to_ms(setup['manifest']['start_utc']),
        cell_modes=modes,
        exit_code_by_stem={'jl1edu-6140-20261210T220000Z': 1},
    )
    rep = _run(setup, out, extra_runners=runners)
    entry = rep['frequencies']['6140']
    assert entry['valid'] is True
    assert entry['totals']['cold_pass_states'] == {'cold_pass_failed': 2, 'no_lock': 1, 'ok': 1}

    # Check cell.json details and cold_exit_nonzero flag on jl1edu 22:00:00
    c_ok = json.loads((out / 'cells/jl1edu-6140-20261210T220000Z/cell.json').read_text(encoding='ascii'))
    assert c_ok['cold_state'] == 'ok' and 'cold_exit_nonzero' in c_ok['cold_flags']
    c_nl = json.loads((out / 'cells/edo-6140-20261210T220000Z/cell.json').read_text(encoding='ascii'))
    assert c_nl['cold_state'] == 'no_lock'
    c_k3 = json.loads((out / 'cells/jl1edu-6140-20261210T220500Z/cell.json').read_text(encoding='ascii'))
    assert c_k3['cold_state'] == 'cold_pass_failed' and c_k3['clock_tier'] == 'K3'

    # C5 reports not_applicable for no_lock/cold_pass_failed cells, never exception
    c5_by_stem = {r['stem']: r for r in entry['checks']['C5']['cells']}
    assert c5_by_stem['edo-6140-20261210T220000Z']['status'] == 'NOT_APPLICABLE'
    assert c5_by_stem['edo-6140-20261210T220500Z']['status'] == 'NOT_APPLICABLE'

    # Second 5-minute window (22:05-22:10) has only no_transport / cold_pass_failed recorded spans -> all covered groups are S6
    grp = grpmod.read_groups_csv(out / 'groups_6140.csv')
    w2_ms = clk.utc_to_ms('2026-12-10T22:05:00Z')
    w2_rows = [r for r in grp.rows if int(r['window_ms']) == w2_ms]
    assert len(w2_rows) == 250
    assert any(r['status'] == 'S6' for r in w2_rows)
    assert not any(r['status'] in ('S1', 'S2', 'S3', 'S4', 'S5') for r in w2_rows)


# ----------------------------------------------------------------------------------------------------------------
# T25: 3h wall limit stops unfinished frequency cleanly with partial=true & no output files, while other finishes
# ----------------------------------------------------------------------------------------------------------------
def test_T25_partial_stop_and_attempt2_hash_match(tmp_path):
    setup = S.make_synthetic_repo(tmp_path, freqs=(3205, 6140))
    out1 = tmp_path / 'out_attempt1'
    out2 = tmp_path / 'out_attempt2'
    runners = S.make_synthetic_cell_runners(clk.utc_to_ms(setup['manifest']['start_utc']))
    orig_solver = runners['solver']
    clock = [0.0]

    def ticking_solver(tails, mdl, **kw):
        clock[0] += 10.0
        return orig_solver(tails, mdl, **kw)

    # First frequency (3205) makes 59 solver calls (590s < 700s -> done); second frequency (6140) stops during replay
    runners['solver'] = ticking_solver
    rep1 = _run(
        setup, out1, extra_runners=runners,
        wall_clock=lambda: clock[0], block_wall_limit_s=700.0,
    )
    e3205 = rep1['frequencies']['3205']
    e6140 = rep1['frequencies']['6140']
    assert e3205['partial'] is False and e3205['stage'] == 'done' and len(e3205['outputs']) == 7
    assert e6140['partial'] is True and e6140['stage'] == 'replay' and e6140['outputs'] == {}
    # No 6140 files published on disk
    for fname in driver._freq_output_names(6140):
        assert not (out1 / fname).exists(), fname
    # All 7 files of 3205 exist and match sha256
    for fname, sha in e3205['outputs'].items():
        assert contract.sha256_file(out1 / fname) == sha

    # Now attempt 2 with full budget: 6140 completes and 3205 hashes match attempt 1 identically!
    runners2 = S.make_synthetic_cell_runners(clk.utc_to_ms(setup['manifest']['start_utc']))
    r1_before = (out1 / 'report.json').read_bytes()
    rep2 = _run(
        setup, out2, extra_runners=runners2, attempt=2, first_report=out1 / 'report.json',
    )
    assert rep2['attempt'] == 2
    assert rep2['rerun_of'] == contract.sha256_bytes(r1_before)
    assert rep2['rerun_hash_match'] == {'ok': True, 'mismatches': []}
    assert rep2['frequencies']['6140']['partial'] is False and rep2['frequencies']['6140']['stage'] == 'done'
    assert rep2['frequencies']['3205']['outputs'] == e3205['outputs']
    # First report is untouched
    assert (out1 / 'report.json').read_bytes() == r1_before


def test_T25_attempt2_hash_mismatch_detected_and_one_arg_audit(tmp_path):
    setup = S.make_synthetic_repo(tmp_path, freqs=(3205, 6140))
    out1 = tmp_path / 'out1'
    out2 = tmp_path / 'out2'
    runners1 = S.make_synthetic_cell_runners(clk.utc_to_ms(setup['manifest']['start_utc']))
    orig_solver1 = runners1['solver']
    clock = [0.0]

    def ticking_solver(tails, mdl, **kw):
        clock[0] += 10.0
        return orig_solver1(tails, mdl, **kw)

    runners1['solver'] = ticking_solver
    _run(setup, out1, extra_runners=runners1, wall_clock=lambda: clock[0], block_wall_limit_s=700.0)

    runners2 = S.make_synthetic_cell_runners(clk.utc_to_ms(setup['manifest']['start_utc']))
    orig_solver2 = runners2['solver']

    def shifted_solver(tails, mdl, **kw):
        res = orig_solver2(tails, mdl, **kw)
        res = dict(res, column_margin=[3.0] * 6)
        return res

    # Strict 1-arg role0_flags callable exercises _timed_audit forwarding without decoder arg
    def one_arg_audit(items):
        return [0 for _ in items]

    runners2['solver'] = shifted_solver
    runners2['role0_flags'] = one_arg_audit
    rep2 = _run(setup, out2, extra_runners=runners2, attempt=2, first_report=out1 / 'report.json')
    assert rep2['rerun_hash_match']['ok'] is False
    mm = rep2['rerun_hash_match']['mismatches']
    assert len(mm) == 1 and mm[0]['frequency'] == '3205' and mm[0]['first'] != mm[0]['second']


# ----------------------------------------------------------------------------------------------------------------
# Step 2b consequences: C1 void & cell exclusion, C5 block-wide void, C9 opt-in
# ----------------------------------------------------------------------------------------------------------------
def test_C1_void_and_C1_one_cell_exclusion_and_C5_void_E_block(tmp_path):
    # 1. C1 void (all cells on 6140 fail spread)
    setup1 = S.make_synthetic_repo(tmp_path / 'c1v', freqs=(6140,))
    stems1 = [c['stem'] for c in setup1['manifest']['cells']]
    runners1 = S.make_synthetic_cell_runners(
        clk.utc_to_ms(setup1['manifest']['start_utc']),
        k_spread_override={s: 12000000 for s in stems1},
    )
    rep1 = _run(setup1, tmp_path / 'out1', extra_runners=runners1)
    f1 = rep1['frequencies']['6140']
    assert f1['valid'] is False and f1['reasons'] == ['c1_spread:' + s for s in sorted(stems1)]
    cov1 = json.loads((tmp_path / 'out1/coverage_6140.json').read_text(encoding='ascii'))
    dr1 = json.loads((tmp_path / 'out1/drift_6140.json').read_text(encoding='ascii'))
    assert cov1['valid'] is False and cov1['reasons'] == f1['reasons']
    assert dr1['valid'] is False and dr1['reasons'] == f1['reasons']

    # 2. C1 single-cell exclusion (1 of 5 fails): frequency stays valid, failing cell excluded from cell.json & sidecar
    cells_spec5 = [
        {'site': 'jl1edu', 'khz': 6140, 'stamp': '20261210T220000Z', 'receipt': True, 'csv': True},
        {'site': 'edo', 'khz': 6140, 'stamp': '20261210T220000Z', 'receipt': True, 'csv': True},
        {'site': 'jl1edu', 'khz': 6140, 'stamp': '20261210T220200Z', 'receipt': True, 'csv': True},
        {'site': 'edo', 'khz': 6140, 'stamp': '20261210T220200Z', 'receipt': True, 'csv': True},
        {'site': 'jl1edu', 'khz': 6140, 'stamp': '20261210T220400Z', 'receipt': True, 'csv': True},
    ]
    setup2 = S.make_synthetic_repo(tmp_path / 'c1e', freqs=(6140,), cells_spec=cells_spec5)
    bad_stem = 'jl1edu-6140-20261210T220400Z'
    runners2 = S.make_synthetic_cell_runners(
        clk.utc_to_ms(setup2['manifest']['start_utc']),
        k_spread_override={bad_stem: 12000000},
    )
    rep2 = _run(setup2, tmp_path / 'out2', extra_runners=runners2)
    f2 = rep2['frequencies']['6140']
    assert f2['valid'] is True and f2['checks']['C1']['excluded_cells'] == [bad_stem]
    c_bad = json.loads((tmp_path / 'out2/cells' / bad_stem / 'cell.json').read_text(encoding='ascii'))
    assert c_bad['c1_excluded'] is True
    side2 = json.loads((tmp_path / 'out2/units_6140.json').read_text(encoding='ascii'))
    assert bad_stem not in [c['stem'] for c in side2['cells']]

    # 3. C5 block-wide spot check failure -> every cell falls back to tier A3 (and C9 runs when run_c9=True)
    setup3 = S.make_synthetic_repo(tmp_path / 'c5v', freqs=(3205, 6140))
    runners3 = S.make_synthetic_cell_runners(
        clk.utc_to_ms(setup3['manifest']['start_utc']),
        c5_fail_pair=('jl1edu', 6140),
    )
    rep3 = _run(setup3, tmp_path / 'out3', extra_runners=runners3, run_c9=True)
    for khz_s in ('3205', '6140'):
        f3 = rep3['frequencies'][khz_s]
        assert f3['checks']['C5']['void_E_block'] is True
        assert f3['totals']['arrival_tier_counts']['A1'] == 0
        assert f3['totals']['arrival_tier_counts']['A2'] == 0
        assert f3['totals']['arrival_tier_counts']['A3'] > 0
        assert f3['checks']['C9']['status'] == 'INFO'
