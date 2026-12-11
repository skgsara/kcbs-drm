"""Step 5b tests: session_manifest.py builder, canonical ordering, and R10 refusals (T26, ANALYSIS-SPEC 4.9, 6.10)."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step5b_support as S5  # noqa: E402

from m1lib import aggregate as agg  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402


def _two_block_specs():
    # Intentionally unsorted in spec list to verify canonical (date, B0, block_id) sorting
    return [
        {
            'block_id': '20261211T204500Z',
            'start_utc': '2026-12-11T20:45:00Z',
            'end_utc': '2026-12-11T20:55:00Z',
            'frequencies_khz': [6140],
            'freq_cfg': {6140: {'state': 'measured', 'windows': [{'mode': 'speech', 's1': 30}] * 2}},
        },
        {
            'block_id': '20261210T220000Z',
            'start_utc': '2026-12-10T22:00:00Z',
            'end_utc': '2026-12-10T22:10:00Z',
            'frequencies_khz': [3205, 6140],
            'freq_cfg': {
                3205: {'state': 'measured', 'windows': [{'mode': 'speech', 's1': 30}] * 2},
                6140: {'state': 'partial', 'stage': 'replay'},
            },
        },
    ]


def test_T26_session_manifest_cli_builds_canonical_sorted_json(tmp_path):
    assert agg.REPO_DEFAULT == S5.REPO
    assert (agg.REPO_DEFAULT / 'examples/dec05/m1-capture/ANALYSIS-SPEC.md').is_file()

    setup = S5.build_synthetic_session_repo(tmp_path, _two_block_specs(), commit_session_manifest=False)
    out_sm = tmp_path / 'custom' / 'session-manifest.json'
    assert not out_sm.exists() and not setup['session_manifest_path'].exists()

    p = subprocess.run(
        [
            sys.executable, '-B', str(S5.M1 / 'session_manifest.py'),
            '--repo-root', str(setup['repo']),
            '--out-root', str(setup['out_root']),
            '--output', str(out_sm),
        ],
        cwd=str(S5.REPO), capture_output=True, text=True, check=False,
    )
    assert p.returncode == 0, p.stderr
    assert out_sm.is_file() and not setup['session_manifest_path'].exists()
    raw = out_sm.read_bytes()
    doc = json.loads(raw.decode('ascii'))
    assert raw == contract.dumps_json(doc).encode('ascii')
    assert doc['version'] == 1
    assert doc['spec_sha256'] == setup['spec_sha256']
    assert [b['block_id'] for b in doc['blocks']] == ['20261210T220000Z', '20261211T204500Z']
    for b in doc['blocks']:
        assert set(b) == {'block_id', 'manifest_sha256', 'report_sha256'}
        assert len(b['manifest_sha256']) == 64 and len(b['report_sha256']) == 64

    # Default --repo-root and --spec must resolve to REPO_DEFAULT without broken paths
    out_sm_def = tmp_path / 'custom' / 'sm_default_repo.json'
    p_def = subprocess.run(
        [
            sys.executable, '-B', str(S5.M1 / 'session_manifest.py'),
            '--allow-uncommitted',
            '--blocks-dir', str(setup['blocks_dir']),
            '--registry', str(setup['registry_path']),
            '--out-root', str(setup['out_root']),
            '--output', str(out_sm_def),
        ],
        cwd=str(tmp_path), capture_output=True, text=True, check=False,
    )
    assert p_def.returncode == 0, p_def.stderr
    assert out_sm_def.read_bytes() == raw


def test_T26_session_manifest_refuses_r10_conditions(tmp_path):
    # 1. Recorded block in recorded-blocks.txt without a committed manifest -> CLI exits 2 without writing file
    setup = S5.build_synthetic_session_repo(tmp_path / 's1', _two_block_specs(), commit_session_manifest=False)
    out_sm = tmp_path / 's1' / 'sm.json'
    orig_reg = setup['registry_path'].read_bytes()
    setup['registry_path'].write_bytes(orig_reg + b'20261212T085500Z,2026-12-12T08:55:00Z,2026-12-12T09:05:00Z\n')
    p = subprocess.run(
        [
            sys.executable, '-B', str(S5.M1 / 'session_manifest.py'),
            '--repo-root', str(setup['repo']),
            '--out-root', str(setup['out_root']),
            '--output', str(out_sm),
        ],
        cwd=str(S5.REPO), capture_output=True, text=True, check=False,
    )
    assert p.returncode == 2 and 'R10' in p.stderr and 'recorded_block_missing_manifest' in p.stderr
    assert not out_sm.exists()
    setup['registry_path'].write_bytes(orig_reg)

    # 2. Committed manifest without a report.json
    rpath = setup['out_root'] / '20261211T204500Z' / 'report.json'
    r_bytes = rpath.read_bytes()
    rpath.unlink()
    with pytest.raises(Refusal) as ex:
        agg.build_session_manifest(setup['repo'], setup['out_root'])
    assert ex.value.run_level and 'R10' in ex.value.reasons and 'report_missing' in ex.value.reasons
    rpath.write_bytes(r_bytes)

    # 3. Edited uncommitted manifest refused by BOTH API and CLI without --allow-uncommitted
    mpath = setup['blocks_dir'] / '20261210T220000Z' / 'manifest.json'
    m_bytes = mpath.read_bytes()
    mpath.write_bytes(m_bytes + b' ')
    with pytest.raises(Refusal) as ex2:
        agg.build_session_manifest(setup['repo'], setup['out_root'])
    assert ex2.value.run_level and 'R10' in ex2.value.reasons and 'manifest_modified' in ex2.value.reasons
    p_cli = subprocess.run(
        [
            sys.executable, '-B', str(S5.M1 / 'session_manifest.py'),
            '--repo-root', str(setup['repo']),
            '--out-root', str(setup['out_root']),
            '--output', str(out_sm),
        ],
        cwd=str(S5.REPO), capture_output=True, text=True, check=False,
    )
    assert p_cli.returncode == 2 and 'R10' in p_cli.stderr and not out_sm.exists()
    mpath.write_bytes(m_bytes)

    # 4. Dry-run report refused
    rep_dry = json.loads(r_bytes.decode('ascii'))
    rep_dry['dry_run'] = True
    rpath.write_bytes(contract.dumps_json(rep_dry).encode('ascii'))
    with pytest.raises(Refusal) as ex3:
        agg.build_session_manifest(setup['repo'], setup['out_root'])
    assert ex3.value.run_level and 'R10' in ex3.value.reasons and 'dry_run_report_refused' in ex3.value.reasons

    # 5. Attempt-2 report refused from session-manifest (including bool True!)
    for bad_att in (2, True):
        rep_att2 = json.loads(r_bytes.decode('ascii'))
        rep_att2['attempt'] = bad_att
        rpath.write_bytes(contract.dumps_json(rep_att2).encode('ascii'))
        with pytest.raises(Refusal) as ex4:
            agg.build_session_manifest(setup['repo'], setup['out_root'])
        assert ex4.value.run_level and 'R10' in ex4.value.reasons
        assert 'attempt2_cannot_enter_session_manifest' in ex4.value.reasons

    # 5b. Bool False for LAMBDA_MS (equal to 0 in Python) refused as constants_mismatch
    rep_bool_c = json.loads(r_bytes.decode('ascii'))
    rep_bool_c['constants']['LAMBDA_MS'] = False
    rpath.write_bytes(contract.dumps_json(rep_bool_c).encode('ascii'))
    with pytest.raises(Refusal) as ex_bc:
        agg.build_session_manifest(setup['repo'], setup['out_root'])
    assert ex_bc.value.run_level and 'R10' in ex_bc.value.reasons and 'constants_mismatch' in ex_bc.value.reasons

    # 6. Wrong spec_sha256 in report refused
    rep_spec = json.loads(r_bytes.decode('ascii'))
    rep_spec['spec_sha256'] = '0' * 64
    rpath.write_bytes(contract.dumps_json(rep_spec).encode('ascii'))
    with pytest.raises(Refusal) as ex5:
        agg.build_session_manifest(setup['repo'], setup['out_root'])
    assert ex5.value.run_level and 'R10' in ex5.value.reasons
    rpath.write_bytes(r_bytes)

    # 7. Extra directory in out_root with report.json refused
    extra_dir = setup['out_root'] / '20261212T220000Z'
    extra_dir.mkdir(parents=True, exist_ok=True)
    (extra_dir / 'report.json').write_bytes(r_bytes)
    with pytest.raises(Refusal) as ex6:
        agg.build_session_manifest(setup['repo'], setup['out_root'])
    assert ex6.value.run_level and 'R10' in ex6.value.reasons and 'block_not_in_manifest' in ex6.value.reasons


def test_T26_session_manifest_refuses_bad_registry_or_empty_blocks(tmp_path):
    setup = S5.build_synthetic_session_repo(tmp_path / 's2', _two_block_specs(), commit_session_manifest=False)
    for bad_text, expect_reason in (
        ('bad_line_without_commas\n', 'registry_malformed'),
        ('20261210T220500Z,2026-12-10T22:00:00Z,2026-12-10T22:10:00Z\n', 'registry_malformed'),
        ('20261210T220000Z,2026-12-10T22:00:00Z,2026-12-10T22:00:00Z\n', 'registry_malformed'),
        ('20261210T220000Z,2026-12-10T22:00:00Z,2026-12-10T22:15:00Z\n', 'registry_manifest_span_mismatch'),
        ('20261210T220000Z,2026-12-10T22:00:00Z,2026-12-10T22:10:00Z\n'
         '20261210T220000Z,2026-12-10T22:00:00Z,2026-12-10T22:10:00Z\n', 'registry_duplicate'),
    ):
        setup['registry_path'].write_text(bad_text, encoding='ascii')
        with pytest.raises(Refusal) as ex:
            agg.build_session_manifest(setup['repo'], setup['out_root'])
        assert ex.value.run_level and 'R10' in ex.value.reasons and expect_reason in ex.value.reasons

    setup['registry_path'].unlink()
    with pytest.raises(Refusal) as ex2:
        agg.build_session_manifest(setup['repo'], setup['out_root'])
    assert ex2.value.run_level and 'R10' in ex2.value.reasons and 'registry_missing' in ex2.value.reasons
