"""Step 5a tests: refusals R1-R9 and R11, CLI argument validation (T16, T25 part, ANALYSIS-SPEC 6.1, 6.10)."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step5a_support as S  # noqa: E402

from m1lib import canary as cn  # noqa: E402
from m1lib import clock as clk  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import driver  # noqa: E402
from m1lib import manifest as mf  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402


def _call(setup, out_dir, **overrides):
    runners = S.make_synthetic_cell_runners(clk.utc_to_ms(setup['manifest']['start_utc']))
    kw = dict(
        repo_root=setup['repo'],
        manifest_path=setup['manifest_path'],
        block_dir=setup['block_dir'],
        out_dir=out_dir,
        canary_fn=runners['canary_fn'],
        cold_runner=runners['cold_runner'],
        timing_runner=runners['timing_runner'],
        dream_prefix_factory=runners['dream_prefix_factory'],
        solver=runners['solver'],
        role0_flags=runners['role0_flags'],
        model=runners['model'],
    )
    kw.update(S.ok_env_seams())
    kw.update(overrides)
    return driver.run_block(**kw)


def _assert_no_outputs(out_dir):
    out_dir = Path(out_dir)
    assert not (out_dir / 'block.json').exists()
    assert not (out_dir / 'report.json').exists()


# ----------------------------------------------------------------------------------------------------------------
# CLI restrictions (6.1: no --span, no --freqs; exit 2 on refusal)
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('flag', ['--span', '--freqs'])
def test_T16_cli_rejects_span_and_freqs_options(tmp_path, flag):
    out = tmp_path / 'out'
    ap = driver.build_arg_parser()
    with pytest.raises(SystemExit) as ex:
        ap.parse_args(['--dry-run-dec4', '--out', str(out), flag, 'foo'])
    assert ex.value.code != 0


@pytest.mark.parametrize('extra', ['--manifest', '--block'])
def test_T16_cli_rejects_dry_run_with_manifest_or_block(tmp_path, extra):
    ap = driver.build_arg_parser()
    args = ap.parse_args(['--dry-run-dec4', '--out', str(tmp_path / 'out'), extra, str(tmp_path / 'x')])
    with pytest.raises(SystemExit) as ex:
        driver.validate_cli_args(args, ap)
    assert ex.value.code != 0


def test_T16_cli_exits_2_on_refusal_without_writing_outputs(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out = tmp_path / 'out'
    p = subprocess.run(
        [sys.executable, '-B', str(S.M1 / 'analyze_block.py'),
         '--manifest', str(setup['manifest_path']), '--block', str(setup['block_dir']), '--out', str(out)],
        cwd=str(S.REPO), capture_output=True, text=True, check=False,
    )
    # In venv313 (or wrong numpy/scipy) R8 fires first; either R8 or R11/etc. exits 2 without writing OUT
    assert p.returncode == 2
    assert 'REFUSED' in p.stderr
    _assert_no_outputs(out)


# ----------------------------------------------------------------------------------------------------------------
# R1: manifest missing, untracked, edited, malformed, start_end.txt
# ----------------------------------------------------------------------------------------------------------------
def test_T16_R1_manifest_missing_untracked_or_modified(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out = tmp_path / 'out'

    # 1. Missing manifest
    missing = setup['m1'] / 'blocks' / 'missing' / 'manifest.json'
    with pytest.raises(Refusal) as ex:
        _call(setup, out, manifest_path=missing)
    assert ex.value.run_level and 'R1' in ex.value.reasons
    _assert_no_outputs(out)

    # 2. Untracked manifest
    untracked = setup['manifest_path'].parent / 'untracked.json'
    untracked.write_bytes(setup['manifest_path'].read_bytes())
    with pytest.raises(Refusal) as ex:
        _call(setup, out, manifest_path=untracked)
    assert ex.value.run_level and 'R1' in ex.value.reasons and 'manifest_uncommitted' in ex.value.reasons
    _assert_no_outputs(out)

    # 3. Edited committed manifest
    orig = setup['manifest_path'].read_bytes()
    setup['manifest_path'].write_bytes(orig + b' ')
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R1' in ex.value.reasons and 'manifest_modified' in ex.value.reasons
    setup['manifest_path'].write_bytes(orig)


@pytest.mark.parametrize('mut', [
    'bad_version', 'bad_block_id', 'b0_ge_b1', 'cell_outside_span', 'cell_at_end_utc',
    'unsorted_cells', 'freq_mismatch', 'bad_site', 'extra_key',
])
def test_T16_R1_manifest_malformed_variants(tmp_path, mut):
    setup = S.make_synthetic_repo(tmp_path)
    doc = json.loads(json.dumps(setup['manifest']))
    if mut == 'bad_version':
        doc['manifest_version'] = 2
    elif mut == 'bad_block_id':
        doc['block_id'] = '20261210T220500Z'
    elif mut == 'b0_ge_b1':
        doc['end_utc'] = doc['start_utc']
    elif mut == 'cell_outside_span':
        doc['cells'][0]['stem'] = 'edo-6140-20261210T215959Z'
    elif mut == 'cell_at_end_utc':
        doc['cells'][0]['stem'] = 'edo-6140-20261210T221000Z'
    elif mut == 'unsorted_cells':
        doc['cells'] = list(reversed(doc['cells']))
    elif mut == 'freq_mismatch':
        doc['frequencies_khz'] = [3205, 6140]
    elif mut == 'bad_site':
        doc['cells'][0]['site'] = 'other'
    elif mut == 'extra_key':
        doc['extra'] = 1
    with pytest.raises(Refusal) as ex:
        mf.validate_manifest_dict(doc)
    assert ex.value.run_level and 'R1' in ex.value.reasons


def test_T16_R1_start_end_txt_checks(tmp_path):
    setup = S.make_synthetic_repo(tmp_path, with_start_end=True)
    out = tmp_path / 'out'
    se = setup['block_dir'] / 'start_end.txt'

    # Edited content fails sha256
    orig = se.read_bytes()
    se.write_bytes(orig.replace(b'22:10', b'22:15'))
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R1' in ex.value.reasons
    _assert_no_outputs(out)
    se.write_bytes(orig)

    # Matching start_end_sha256 but mismatched end_hhmm or start_utc fails start_end field verification
    man = dict(setup['manifest'])
    bad_hhmm = orig.replace(b'end_hhmm=22:10', b'end_hhmm=22:11')
    se.write_bytes(bad_hhmm)
    man['start_end_sha256'] = contract.sha256_bytes(bad_hhmm)
    with pytest.raises(Refusal) as ex_hhmm:
        mf.check_start_end_file(man, setup['block_dir'])
    assert ex_hhmm.value.run_level and 'R1' in ex_hhmm.value.reasons
    bad_start = orig.replace(b'start_utc=2026-12-10T22:00:00Z', b'start_utc=2026-12-10T22:01:00Z')
    se.write_bytes(bad_start)
    man['start_end_sha256'] = contract.sha256_bytes(bad_start)
    with pytest.raises(Refusal) as ex_st:
        mf.check_start_end_file(man, setup['block_dir'])
    assert ex_st.value.run_level and 'R1' in ex_st.value.reasons
    se.write_bytes(orig)

    # Unhashed start_end.txt when manifest says start_end_sha256 is null
    setup2 = S.make_synthetic_repo(tmp_path / 's2', with_start_end=False)
    (setup2['block_dir'] / 'start_end.txt').write_text(
        'start_utc=2026-12-10T22:00:00Z\nend_utc=2026-12-10T22:10:00Z\nend_hhmm=22:10\n', encoding='ascii'
    )
    with pytest.raises(Refusal) as ex2:
        _call(setup2, tmp_path / 'out2')
    assert ex2.value.run_level and 'R1' in ex2.value.reasons


# ----------------------------------------------------------------------------------------------------------------
# R2 & R3: BLOCKDIR wav/receipt/csv mismatches and extra frequencies
# ----------------------------------------------------------------------------------------------------------------
def test_T16_R2_extra_missing_and_mismatched_files(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out = tmp_path / 'out'

    # 1. Extra wav on same frequency (6140)
    extra = setup['block_dir'] / 'jl1edu-6140-20261210T220500Z.wav'
    S.write_pcm_wav(extra, n_pairs=4800, seed=99)
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R2' in ex.value.reasons
    extra.unlink()

    # 2. Tampered receipt sha256
    stem = setup['manifest']['cells'][0]['stem']
    rp = setup['block_dir'] / (stem + '.wav.json')
    rorig = rp.read_bytes()
    rp.write_bytes(rorig + b' ')
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R2' in ex.value.reasons
    rp.write_bytes(rorig)

    # 3. Tampered timing csv sha256
    cp = setup['block_dir'] / (stem + '.wav.timing.csv')
    corig = cp.read_bytes()
    cp.write_bytes(corig + b'#x\n')
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R2' in ex.value.reasons
    cp.write_bytes(corig)

    # 4. Tampered wav bytes
    wp = setup['block_dir'] / (stem + '.wav')
    worig = wp.read_bytes()
    wp.write_bytes(worig[:-1] + bytes([(worig[-1] + 1) & 0xFF]))
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R2' in ex.value.reasons
    wp.write_bytes(worig)

    # 5. Missing manifest wav
    wp.unlink()
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R2' in ex.value.reasons
    _assert_no_outputs(out)


def test_T16_R3_extra_frequency_in_blockdir_refused(tmp_path):
    setup = S.make_synthetic_repo(tmp_path, freqs=(6140,))
    out = tmp_path / 'out'
    foreign = setup['block_dir'] / 'edo-3205-20261210T220000Z.wav'
    S.write_pcm_wav(foreign, n_pairs=4800, seed=7)
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R3' in ex.value.reasons
    _assert_no_outputs(out)


# ----------------------------------------------------------------------------------------------------------------
# R4-R9: pins, canary, spec, recorder, numpy/scipy, free space
# ----------------------------------------------------------------------------------------------------------------
def test_T16_R4_pins_hard_refuses_info_only_never_refuses(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out = tmp_path / 'out'

    # info_only paths do not exist in synthetic repo and must NOT refuse
    info = cn.check_pins(setup['repo'], pins_path=setup['pins_path'])
    assert set(info['hard_pins']) == set(cn.REQUIRED_HARD_PINS)
    assert info['info_only']['build/dream-src/dream'] is None

    # Modify a hard-pinned file
    mm = setup['repo'] / 'examples/dec05/m1-capture/mode_mix.py'
    orig = mm.read_bytes()
    mm.write_bytes(orig + b'\n')
    with pytest.raises(Refusal) as ex:
        _call(setup, out)
    assert ex.value.run_level and 'R4' in ex.value.reasons and 'pin_mismatch' in ex.value.reasons
    _assert_no_outputs(out)
    mm.write_bytes(orig)


def test_T16_R5_canary_missing_or_mismatch(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out = tmp_path / 'out'
    real_fixture = S.REPO / cn.CANARY_FIXTURE_REL

    # Missing canary fixture refuses R5 before any block outputs
    with pytest.raises(Refusal) as ex0:
        cn.run_canary(setup['repo'], out)
    assert ex0.value.run_level and 'R5' in ex0.value.reasons

    # Real canary fixture without canary wav refuses R5 before any block outputs
    with pytest.raises(Refusal) as ex:
        cn.run_canary(setup['repo'], out, canary_fixture=real_fixture)
    assert ex.value.run_level and 'R5' in ex.value.reasons

    # Bad canary wav sha256 refuses R5
    w = setup['repo'] / cn.CANARY_WAV_REL
    S.write_pcm_wav(w, n_pairs=4800, seed=1)
    with pytest.raises(Refusal) as ex2:
        cn.run_canary(setup['repo'], out, canary_fixture=real_fixture)
    assert ex2.value.run_level and 'R5' in ex2.value.reasons and ex2.value.detail.get('what') == 'canary wav sha256 mismatch'
    _assert_no_outputs(out)


def test_T16_R6_spec_modified_or_mismatched_sha(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out = tmp_path / 'out'

    # Wrong expected_spec_sha256
    with pytest.raises(Refusal) as ex:
        _call(setup, out, expected_spec_sha256='0' * 64)
    assert ex.value.run_level and 'R6' in ex.value.reasons

    # Modified ANALYSIS-SPEC.md vs git HEAD
    spec_p = setup['repo'] / cn.SPEC_REL
    orig = spec_p.read_bytes()
    spec_p.write_bytes(orig + b'\n')
    with pytest.raises(Refusal) as ex2:
        _call(setup, out)
    assert ex2.value.run_level and 'R6' in ex2.value.reasons
    _assert_no_outputs(out)
    spec_p.write_bytes(orig)


def test_T16_R7_recorder_running_refuses_unless_allowed(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out1 = tmp_path / 'out1'
    out2 = tmp_path / 'out2'
    rec_procs = lambda: [['python3', 'scripts/record_ubersdr_iq.py', 'https://example.com']]
    with pytest.raises(Refusal) as ex:
        _call(setup, out1, list_processes=rec_procs, allow_recording_load=False)
    assert ex.value.run_level and 'R7' in ex.value.reasons and 'recorder_running' in ex.value.reasons
    _assert_no_outputs(out1)

    rep = _call(setup, out2, list_processes=rec_procs, allow_recording_load=True)
    assert rep['allow_recording_load'] is True


def test_T16_R8_library_version_refusal(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out = tmp_path / 'out'
    with pytest.raises(Refusal) as ex:
        _call(setup, out, version_getter=lambda: ('2.0.0', '1.13.1'))
    assert ex.value.run_level and 'R8' in ex.value.reasons and 'library_version_mismatch' in ex.value.reasons
    _assert_no_outputs(out)


def test_T25_R9_free_space_below_6gb_refuses_before_creating_out(tmp_path):
    setup = S.make_synthetic_repo(tmp_path)
    out = tmp_path / 'never_created_out'
    below = cn.MIN_FREE_OUT_GB * (1024 ** 3) - 1
    with pytest.raises(Refusal) as ex:
        _call(setup, out, free_bytes_fn=lambda p: below)
    assert ex.value.run_level and 'R9' in ex.value.reasons
    assert not out.exists()


# ----------------------------------------------------------------------------------------------------------------
# R11: --attempt 2 preconditions and REANALYSIS_MAX=1
# ----------------------------------------------------------------------------------------------------------------
def test_T25_R11_attempt2_refusals(tmp_path):
    setup = S.make_synthetic_repo(tmp_path, freqs=(3205, 6140))
    # First create a complete report (no partial frequencies)
    out_complete = tmp_path / 'out_complete'
    _call(setup, out_complete)
    r1_complete = out_complete / 'report.json'

    out2 = tmp_path / 'out2'
    # 1. --attempt 1 with --first-report
    with pytest.raises(Refusal) as ex:
        _call(setup, out2, attempt=1, first_report=r1_complete)
    assert 'R11' in ex.value.reasons

    # 2. --attempt 2 without --first-report
    with pytest.raises(Refusal) as ex:
        _call(setup, out2, attempt=2, first_report=None)
    assert 'R11' in ex.value.reasons

    # 3. --attempt 2 when first_report has no partial=true
    with pytest.raises(Refusal) as ex:
        _call(setup, out2, attempt=2, first_report=r1_complete)
    assert 'R11' in ex.value.reasons and 'no_partial_frequency' in ex.value.reasons

    # 4. --attempt 2 when first_report has valid=false
    bad_dir = tmp_path / 'out_void'
    runners = S.make_synthetic_cell_runners(
        clk.utc_to_ms(setup['manifest']['start_utc']),
        k_spread_override={setup['manifest']['cells'][0]['stem']: 12000000,
                           setup['manifest']['cells'][1]['stem']: 12000000},
    )
    driver.run_block(
        repo_root=setup['repo'], manifest_path=setup['manifest_path'], block_dir=setup['block_dir'],
        out_dir=bad_dir, canary_fn=runners['canary_fn'], cold_runner=runners['cold_runner'],
        timing_runner=runners['timing_runner'], dream_prefix_factory=runners['dream_prefix_factory'],
        solver=runners['solver'], role0_flags=runners['role0_flags'], model=runners['model'], **S.ok_env_seams(),
    )
    # Force one frequency partial while the other stays valid=False -> still must refuse R11!
    rep_void = json.loads((bad_dir / 'report.json').read_text(encoding='ascii'))
    rep_void['frequencies']['6140']['partial'] = True
    (bad_dir / 'report.json').write_bytes(contract.dumps_json(rep_void).encode('ascii'))
    with pytest.raises(Refusal) as ex:
        _call(setup, out2, attempt=2, first_report=bad_dir / 'report.json')
    assert 'R11' in ex.value.reasons and 'void_frequency_never_rerun' in ex.value.reasons

    # 5. --attempt 2 with wrong spec_sha256
    partial_dir = tmp_path / 'out_partial'
    clock = [0.0]
    def slow_solver(tails, mdl, **kw):
        clock[0] += 50.0
        return runners['solver'](tails, mdl, **kw)
    _call(setup, partial_dir, solver=slow_solver, wall_clock=lambda: clock[0], block_wall_limit_s=100.0)
    pr = partial_dir / 'report.json'
    raw_pr = pr.read_bytes()
    pdoc = json.loads(raw_pr.decode('ascii'))
    assert pdoc['frequencies']['6140']['partial'] is True
    pdoc_bad_spec = dict(pdoc, spec_sha256='f' * 64)
    (partial_dir / 'bad_spec_report.json').write_bytes(contract.dumps_json(pdoc_bad_spec).encode('ascii'))
    with pytest.raises(Refusal) as ex:
        _call(setup, out2, attempt=2, first_report=partial_dir / 'bad_spec_report.json')
    assert 'R11' in ex.value.reasons and 'spec_sha256_mismatch' in ex.value.reasons

    # 6. --attempt 2 refused if a second report already exists (explicit seam and auto-discovery)
    first_sha = contract.sha256_bytes(raw_pr)
    existing = tmp_path / 'already_attempt2.json'
    existing.write_bytes(contract.dumps_json({'attempt': 2, 'rerun_of': first_sha}).encode('ascii'))
    with pytest.raises(Refusal) as ex:
        _call(setup, out2, attempt=2, first_report=pr, existing_second_reports=[existing])
    assert 'R11' in ex.value.reasons and 'reanalysis_limit' in ex.value.reasons

    # 7. --attempt 2 refused if first_report hard_pins differ
    pdoc_bad_pins = json.loads(raw_pr.decode('ascii'))
    first_hp = next(iter(pdoc_bad_pins['pins']['hard_pins']))
    pdoc_bad_pins['pins']['hard_pins'][first_hp] = '0' * 64
    (partial_dir / 'bad_pins_report.json').write_bytes(contract.dumps_json(pdoc_bad_pins).encode('ascii'))
    with pytest.raises(Refusal) as ex_pin:
        _call(setup, out2, attempt=2, first_report=partial_dir / 'bad_pins_report.json')
    assert 'R11' in ex_pin.value.reasons and 'pin_mismatch' in ex_pin.value.reasons

    # 8. Auto-discovery WITHOUT existing_second_reports enforces REANALYSIS_MAX=1 on sibling and target out_dir
    out_real2 = tmp_path / 'out_real_attempt2'
    out_real2.mkdir(parents=True, exist_ok=True)
    (out_real2 / 'report.json').write_bytes(contract.dumps_json({'attempt': 2, 'rerun_of': first_sha}).encode('ascii'))
    with pytest.raises(Refusal) as ex_sib:
        _call(setup, tmp_path / 'out_real_attempt3', attempt=2, first_report=pr)
    assert 'R11' in ex_sib.value.reasons and 'reanalysis_limit' in ex_sib.value.reasons
    with pytest.raises(Refusal) as ex_ov:
        _call(setup, out_real2, attempt=2, first_report=pr)
    assert 'R11' in ex_ov.value.reasons and 'reanalysis_limit' in ex_ov.value.reasons
