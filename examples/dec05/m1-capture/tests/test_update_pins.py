#!/usr/bin/env python3
"""Tests for examples/dec05/m1-capture/update_pins.py (contract C-3)."""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Callable

import pytest

M1_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = M1_DIR.parents[2]
VENV311_PYTHON = REPO_ROOT / 'work' / 'venv311' / 'bin' / 'python'
VENV313_PYTHON = REPO_ROOT / 'work' / 'venv313' / 'bin' / 'python'

if str(M1_DIR) not in sys.path:
    sys.path.insert(0, str(M1_DIR))

import update_pins as up  # noqa: E402
from m1lib import listen_pins as LP  # noqa: E402


MUTABLE_TARGETS = (
    up.ANALYSIS_SPEC_REL,
    up.ROLE1_SPEC_REL,
    up.LISTEN_SPEC_REL,
    up.LISTEN_EVS_TREE_CSV_REL,
    up.ANALYSIS_PINS_REL,
    up.LISTEN_PINS_REL,
    up.ROLE1_AUDIT_REL,
    up.CANARY_PY_REL,
    up.ANALYSIS_MANIFEST_REL,
    up.ROLE1_MANIFEST_REL,
    up.LISTEN_MANIFEST_REL,
)

MUTABLE_INPUTS = (
    up.WRAPPER_REL,
    'examples/dec05/m1-capture/mode_mix.py',
)


def _write_bytes_no_symlink(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or path.exists():
        path.unlink()
    path.write_bytes(data)


def _symlink_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        dst.unlink()
    os.symlink(src, dst)


def _make_sandbox(tmp_path: Path, *, copy_traced: bool = False) -> Path:
    """Create a fast isolated sandbox clone of REPO_ROOT pin targets & inputs."""
    sandbox = tmp_path / 'repo'
    sandbox.mkdir(parents=True, exist_ok=True)

    # Copy the 11 mutable target files + small mutable code inputs.
    for rel in MUTABLE_TARGETS + MUTABLE_INPUTS:
        dst = sandbox / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, dst)

    # Symlink remaining m1lib modules and top-level m1-capture helpers needed when
    # dynamically loading sandbox canary.py or role1_audit.py.
    m1lib_src = REPO_ROOT / up.M1_DIR_REL / 'm1lib'
    m1lib_dst = sandbox / up.M1_DIR_REL / 'm1lib'
    m1lib_dst.mkdir(parents=True, exist_ok=True)
    for item in m1lib_src.iterdir():
        if item.is_file() and item.name != 'canary.py':
            _symlink_file(item, m1lib_dst / item.name)
    for helper in ('__init__.py',):
        hp = REPO_ROOT / up.M1_DIR_REL / helper
        if hp.is_file():
            _symlink_file(hp, sandbox / up.M1_DIR_REL / helper)

    # Symlink read-only pinned/info files (unless explicitly copied for mutation).
    copied_set = set(MUTABLE_TARGETS) | set(MUTABLE_INPUTS)
    all_pinned = (
        set(up.ANALYSIS_HARD_PINS_BASE)
        | set(up.ANALYSIS_INFO_ONLY)
        | set(up.LISTEN_31_FILES)
        | set(up.LISTEN_32_FILES)
        | set(up.LISTEN_35_FILES_BASE)
        | {up.WRAPPER_REL}
    )
    for rel in sorted(all_pinned):
        if rel in copied_set:
            continue
        src = REPO_ROOT / rel
        dst = sandbox / rel
        if copy_traced and rel == up.TRACED_BIN_REL:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        else:
            _symlink_file(src, dst)

    # Mirror EVS C source tree with directory structure + file symlinks so tests
    # can edit or add single .c/.h files inside sandbox without touching REPO_ROOT.
    evs_src = REPO_ROOT / up.EVS_C_ROOT_REL
    evs_dst = sandbox / up.EVS_C_ROOT_REL
    for src_file in evs_src.rglob('*'):
        if src_file.is_file() and src_file.suffix in ('.c', '.h'):
            rel_sub = src_file.relative_to(evs_src)
            _symlink_file(src_file, evs_dst / rel_sub)

    # Symlink work/venv311 for full LP.verify_all_pins interpreter checks.
    venv_dst = sandbox / 'work' / 'venv311'
    venv_dst.parent.mkdir(parents=True, exist_ok=True)
    _symlink_file(REPO_ROOT / 'work' / 'venv311', venv_dst)

    return sandbox


def _load_module_from_path(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_cli(python_bin: Path, args: list[str], cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess[str]:
    cmd = [str(python_bin), str(M1_DIR / 'update_pins.py'), *args]
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


# ---------------------------------------------------------------------------
# Group 1: Real-repo read-only verification in both interpreters
# ---------------------------------------------------------------------------

def test_real_repo_check_all_in_process():
    summary = up.check_all(REPO_ROOT)
    assert summary['pin_wrapper'] is True
    assert summary['targets_checked'] == 11
    assert summary['pinned_files_checked'] == 51
    assert summary['evs_c_tree_files'] == 406
    lp_doc = json.loads((REPO_ROOT / up.LISTEN_PINS_REL).read_text(encoding='utf-8'))
    assert summary['evs_c_tree_sha256'] == lp_doc['evs_c_tree']['tree_sha256']


@pytest.mark.parametrize('py_path', [VENV313_PYTHON, VENV311_PYTHON])
def test_real_repo_cli_check_succeeds_in_both_venvs(py_path: Path):
    assert py_path.is_file()
    res = _run_cli(py_path, ['--check'])
    assert res.returncode == 0, res.stderr
    assert 'UPDATE_PINS_CHECK_OK targets=11 pin_wrapper=True files=51 evs_c=406' in res.stdout

    # Default mode without --check/--write behaves as --check.
    res_def = _run_cli(py_path, [])
    assert res_def.returncode == 0, res_def.stderr
    assert 'UPDATE_PINS_CHECK_OK' in res_def.stdout


def test_real_repo_no_pin_wrapper_check_refuses_post_freeze():
    with pytest.raises(up.PinError, match='Pin verification failed'):
        up.check_all(REPO_ROOT, pin_wrapper=False)
    res = _run_cli(VENV311_PYTHON, ['--check', '--no-pin-wrapper'])
    assert res.returncode == 1
    assert 'PIN_ERROR:' in res.stderr


# ---------------------------------------------------------------------------
# Group 2: Sandbox --write --pin-wrapper, idempotence, M1 validators
# ---------------------------------------------------------------------------

def test_sandbox_write_pin_wrapper_idempotent_and_validator_compatible(tmp_path: Path):
    sandbox = _make_sandbox(tmp_path)
    up.write_all(sandbox, pin_wrapper=False)
    freeze_date = '2026-12-08'
    freeze_head = 'a' * 40
    orig_mode = stat.S_IMODE((sandbox / up.ANALYSIS_SPEC_REL).stat().st_mode)

    # Pre-freeze sandbox check runs cleanly after --no-pin-wrapper.
    assert up.check_all(sandbox)['pin_wrapper'] is False

    # Run freeze pin generation via CLI under venv311.
    res = _run_cli(
        VENV311_PYTHON,
        [
            '--repo-root', str(sandbox),
            '--write',
            '--pin-wrapper',
            '--date', freeze_date,
            '--head', freeze_head,
            '--stamp-all-spec-shas',
        ],
    )
    assert res.returncode == 0, res.stderr
    assert 'UPDATE_PINS_WRITE_OK targets=11' in res.stdout
    assert 'pin_wrapper=True files=51 evs_c=406' in res.stdout

    # Second --write (both with explicit --pin-wrapper and auto-detected) is a no-op.
    second_auto = up.write_all(
        sandbox,
        verified_date=freeze_date,
        head=freeze_head,
        stamp_all_spec_shas=True,
    )
    assert second_auto['changed'] == []
    assert second_auto['pin_wrapper'] is True

    second_explicit = up.write_all(
        sandbox,
        pin_wrapper=True,
        verified_date=freeze_date,
        head=freeze_head,
        stamp_all_spec_shas=True,
    )
    assert second_explicit['changed'] == []

    # Check mode auto-detects pinned state and passes cleanly.
    chk = up.check_all(sandbox)
    assert chk['pin_wrapper'] is True
    assert chk['pinned_files_checked'] == 51

    # Inspect individual targets and validate with REAL M1 validators.
    wrapper_sha = up.sha256_file(sandbox / up.WRAPPER_REL)

    # 1) LISTEN-SESSION-SPEC.md + listen/pins.json + LP.parse_spec_pin_table + LP.verify_all_pins
    ls_text = (sandbox / up.LISTEN_SPEC_REL).read_text(encoding='utf-8')
    parsed_ls = LP.parse_spec_pin_table(ls_text)
    assert len(parsed_ls) == 44
    assert parsed_ls[up.WRAPPER_REL] == wrapper_sha

    lp_doc = LP.load_pins_doc(sandbox)
    assert lp_doc['head'] == freeze_head
    assert lp_doc['not_yet_pinned'] == []
    assert len(lp_doc['pins']) == 44
    assert lp_doc['pins'][-1]['file'] == up.WRAPPER_REL
    assert lp_doc['pins'][-1]['sha256'] == wrapper_sha

    # Run LP.verify_all_pins inside sandbox cleanly.
    res_lp = subprocess.run(
        [
            str(VENV311_PYTHON),
            '-c',
            (
                'import sys; sys.path.insert(0, "examples/dec05/m1-capture"); '
                'from pathlib import Path; from m1lib import listen_pins as LP; '
                f'LP.verify_all_pins(Path("."), require_wrapper_pin=True, solver_python={str(VENV313_PYTHON)!r}); '
                'print("LP_VERIFY_OK")'
            ),
        ],
        cwd=str(sandbox),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_lp.returncode == 0, res_lp.stderr
    assert 'LP_VERIFY_OK' in res_lp.stdout

    # 2) ANALYSIS-SPEC.md & analysis/pins.json & updated sandbox canary.py
    an_text = (sandbox / up.ANALYSIS_SPEC_REL).read_text(encoding='utf-8')
    assert f'Hard pins (seven files, sha256, verified {freeze_date};' in an_text
    assert f'| {up.WRAPPER_REL} | {wrapper_sha} |' in an_text

    ap_doc = json.loads((sandbox / up.ANALYSIS_PINS_REL).read_text(encoding='utf-8'))
    assert ap_doc['verified_utc'] == freeze_date
    assert len(ap_doc['hard_pins']) == 7
    assert ap_doc['hard_pins'][up.WRAPPER_REL] == wrapper_sha

    # Verify updated canary.py in sandbox executes check_pins cleanly with 7 hard pins.
    res_canary = subprocess.run(
        [
            str(VENV311_PYTHON),
            '-c',
            (
                'import sys; sys.path.insert(0, "examples/dec05/m1-capture"); '
                'from pathlib import Path; from m1lib import canary; '
                'assert len(canary.REQUIRED_HARD_PINS) == 7; '
                'canary.check_pins(Path(".")); '
                'print("CANARY_PINS_OK")'
            ),
        ],
        cwd=str(sandbox),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_canary.returncode == 0, res_canary.stderr
    assert 'CANARY_PINS_OK' in res_canary.stdout

    # 3) ROLE1-TRUTH-SPEC.md ordering (EVS_dec_traced stays last) & updated role1_audit.py
    r1_text = (sandbox / up.ROLE1_SPEC_REL).read_text(encoding='utf-8')
    idx_wrap = r1_text.index(f'| {up.WRAPPER_REL} | {wrapper_sha} |')
    idx_traced = r1_text.index(f'| {up.TRACED_BIN_REL} |')
    assert idx_wrap < idx_traced

    res_ra = subprocess.run(
        [
            str(VENV311_PYTHON),
            '-c',
            (
                'import sys; sys.path.insert(0, "examples/dec05/m1-capture"); '
                'from pathlib import Path; import role1_audit as ra; '
                'assert len(ra.HARD_PINS) == 6; '
                f'assert ra.RECEIVER_M8_SHA256 == {wrapper_sha!r}; '
                'ra.check_environment(root=Path(".")); '
                'ra.check_rf_gate("gated", "rf_conformance_v1", "0" * 64, root=Path(".")); '
                'print("ROLE1_AUDIT_GATE_OK")'
            ),
        ],
        cwd=str(sandbox),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_ra.returncode == 0, res_ra.stderr
    assert 'ROLE1_AUDIT_GATE_OK' in res_ra.stdout

    # 4) All 3 MANIFEST.json files updated accurately
    am = json.loads((sandbox / up.ANALYSIS_MANIFEST_REL).read_text(encoding='utf-8'))
    ap_bytes = (sandbox / up.ANALYSIS_PINS_REL).read_bytes()
    assert am['files']['pins.json']['bytes'] == len(ap_bytes)
    assert am['files']['pins.json']['sha256'] == up.sha256_bytes(ap_bytes)
    assert am['spec_sha256_at_generation'] == up.sha256_file(sandbox / up.ANALYSIS_SPEC_REL)

    rm = json.loads((sandbox / up.ROLE1_MANIFEST_REL).read_text(encoding='utf-8'))
    assert rm['source_hashes'][up.WRAPPER_REL] == wrapper_sha
    assert rm['source_hashes'][up.ANALYSIS_PINS_REL] == up.sha256_bytes(ap_bytes)
    assert rm['spec_sha256_at_generation'] == up.sha256_file(sandbox / up.ROLE1_SPEC_REL)

    lm = json.loads((sandbox / up.LISTEN_MANIFEST_REL).read_text(encoding='utf-8'))
    lp_bytes = (sandbox / up.LISTEN_PINS_REL).read_bytes()
    csv_bytes = (sandbox / up.LISTEN_EVS_TREE_CSV_REL).read_bytes()
    assert lm['head_at_generation'] == freeze_head
    assert lm['files']['pins.json']['bytes'] == len(lp_bytes)
    assert lm['files']['pins.json']['sha256'] == up.sha256_bytes(lp_bytes)
    assert lm['files']['evs-c-tree.csv']['bytes'] == len(csv_bytes)
    assert lm['files']['evs-c-tree.csv']['sha256'] == up.sha256_bytes(csv_bytes)
    assert lm['spec_sha256_at_generation'] == up.sha256_file(sandbox / up.LISTEN_SPEC_REL)
    assert stat.S_IMODE((sandbox / up.ANALYSIS_SPEC_REL).stat().st_mode) == orig_mode


# ---------------------------------------------------------------------------
# Group 3: Re-pin propagation across disk edits and --no-pin-wrapper roundtrip
# ---------------------------------------------------------------------------

def test_wrapper_edit_fails_check_then_re_pins_cleanly(tmp_path: Path):
    sandbox = _make_sandbox(tmp_path)
    up.write_all(sandbox, pin_wrapper=True)

    # Modify receiver_m8.py safely via unlinked write.
    w_path = sandbox / up.WRAPPER_REL
    orig_wrapper = w_path.read_bytes()
    _write_bytes_no_symlink(w_path, orig_wrapper + b'# harmless comment bump\n')
    new_sha = up.sha256_file(w_path)

    with pytest.raises(up.PinError) as excinfo:
        up.check_all(sandbox)
    err = str(excinfo.value)
    for rel in (
        up.ANALYSIS_SPEC_REL,
        up.ROLE1_SPEC_REL,
        up.LISTEN_SPEC_REL,
        up.ANALYSIS_PINS_REL,
        up.LISTEN_PINS_REL,
        up.ROLE1_AUDIT_REL,
        up.ROLE1_MANIFEST_REL,
    ):
        assert rel in err

    res = up.write_all(sandbox)  # auto-preserves pin_wrapper=True
    assert res['pin_wrapper'] is True
    assert up.ANALYSIS_PINS_REL in res['changed']
    assert json.loads((sandbox / up.ANALYSIS_PINS_REL).read_text())['hard_pins'][up.WRAPPER_REL] == new_sha
    assert up.check_all(sandbox)['pin_wrapper'] is True

    # Transition back to --no-pin-wrapper cleanly removes wrapper pins everywhere.
    unpin = up.write_all(sandbox, pin_wrapper=False)
    assert unpin['pin_wrapper'] is False
    assert up.CANARY_PY_REL in unpin['changed']
    assert up.WRAPPER_REL not in json.loads((sandbox / up.ANALYSIS_PINS_REL).read_text())['hard_pins']
    assert up.WRAPPER_REL not in json.loads((sandbox / up.ROLE1_MANIFEST_REL).read_text())['source_hashes']


def test_traced_mode_mix_and_evs_c_tree_updates_propagate(tmp_path: Path):
    sandbox = _make_sandbox(tmp_path, copy_traced=True)
    up.write_all(sandbox, pin_wrapper=True)

    # Modify mode_mix.py, EVS_dec_traced, and add a dummy .c file in EVS tree.
    mm = sandbox / 'examples/dec05/m1-capture/mode_mix.py'
    _write_bytes_no_symlink(mm, mm.read_bytes() + b'\n# test bump\n')
    tr = sandbox / up.TRACED_BIN_REL
    _write_bytes_no_symlink(tr, b'dummy-traced-binary\n')
    extra_c = sandbox / up.EVS_C_ROOT_REL / 'lib_com' / 'dummy_extra_check.c'
    _write_bytes_no_symlink(extra_c, b'int dummy_extra_check(void) { return 0; }\n')

    with pytest.raises(up.PinError):
        up.check_all(sandbox)

    out = up.write_all(sandbox, pin_wrapper=True)
    assert out['evs_c_tree_files'] == 407
    assert up.LISTEN_EVS_TREE_CSV_REL in out['changed']
    assert up.ANALYSIS_SPEC_REL in out['changed']
    assert up.ROLE1_SPEC_REL in out['changed']
    assert up.LISTEN_SPEC_REL in out['changed']
    assert up.ROLE1_AUDIT_REL in out['changed']

    # TRACED binary must appear in ANALYSIS/ROLE1, NEVER in LISTEN pins.json.
    lp_doc = json.loads((sandbox / up.LISTEN_PINS_REL).read_text(encoding='utf-8'))
    assert all(e['file'] != up.TRACED_BIN_REL for e in lp_doc['pins'])
    assert lp_doc['evs_c_tree']['file_count'] == 407
    ls_text = (sandbox / up.LISTEN_SPEC_REL).read_text(encoding='utf-8')
    assert 'listing: 407 files (*.c and *.h)' in ls_text
    assert lp_doc['evs_c_tree']['tree_sha256'] in ls_text

    # Check mode verifies all 11 targets match disk after propagation.
    assert up.check_all(sandbox)['evs_c_tree_files'] == 407


# ---------------------------------------------------------------------------
# Group 4: Parametrized tamper matrix (>= 14 distinct corruption vectors)
# ---------------------------------------------------------------------------

def _tamper_delete_analysis_row(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    lines = p.read_text(encoding='utf-8').splitlines(keepends=True)
    lines = [ln for ln in lines if not ln.startswith('| examples/dec05/m1-capture/mode_mix.py |')]
    _write_bytes_no_symlink(p, ''.join(lines).encode('utf-8'))


def _tamper_duplicate_analysis_row(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    lines = p.read_text(encoding='utf-8').splitlines(keepends=True)
    out = []
    for ln in lines:
        out.append(ln)
        if ln.startswith('| scripts/group_store.py |'):
            out.append(ln)
    _write_bytes_no_symlink(p, ''.join(out).encode('utf-8'))


def _tamper_bad_hex_analysis(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    target = '| scripts/group_store.py | 43d26581'
    assert target in txt
    _write_bytes_no_symlink(p, txt.replace(target, '| scripts/group_store.py | f3d26581', 1).encode('utf-8'))


def _tamper_header_count_word(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    _write_bytes_no_symlink(p, txt.replace('Hard pins (seven files', 'Hard pins (six files', 1).encode('utf-8'))


def _tamper_inline_traced_hash(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    sha = up.sha256_file(sandbox / up.TRACED_BIN_REL)
    _write_bytes_no_symlink(
        p,
        txt.replace(f'EVS_dec_traced (sha256 {sha})', f'EVS_dec_traced (sha256 {"0" * 64})', 1).encode('utf-8'),
    )


def _tamper_inline_traced_src_hash(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    sha = up.sha256_file(sandbox / up.TRACED_SRC_REL)
    _write_bytes_no_symlink(
        p,
        txt.replace(f'decoder_traced.c (sha256 {sha};', f'decoder_traced.c (sha256 {"1" * 64};', 1).encode('utf-8'),
    )


def _tamper_role1_traced_not_last(sandbox: Path) -> None:
    p = sandbox / up.ROLE1_SPEC_REL
    lines = p.read_text(encoding='utf-8').splitlines()
    i_w = next(i for i, ln in enumerate(lines) if ln.startswith(f'| {up.WRAPPER_REL} |'))
    i_t = next(i for i, ln in enumerate(lines) if ln.startswith(f'| {up.TRACED_BIN_REL} |'))
    lines[i_w], lines[i_t] = lines[i_t], lines[i_w]
    _write_bytes_no_symlink(p, ('\n'.join(lines) + '\n').encode('utf-8'))


def _tamper_listen_31_hash(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    target = '| scripts/keyed_listen.py | 6572edd3'
    assert target in txt
    _write_bytes_no_symlink(p, txt.replace(target, '| scripts/keyed_listen.py | f572edd3', 1).encode('utf-8'))


def _tamper_listen_32_hash(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    target = '| scripts/mask_method_params.py | 1cb1f794'
    assert target in txt
    _write_bytes_no_symlink(p, txt.replace(target, '| scripts/mask_method_params.py | fcb1f794', 1).encode('utf-8'))


def _tamper_listen_35_hash(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    target = '| scripts/tail_fill_audit.py | e488d244'
    assert target in txt
    _write_bytes_no_symlink(p, txt.replace(target, '| scripts/tail_fill_audit.py | f488d244', 1).encode('utf-8'))


def _tamper_listen_ctree_prose(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    _write_bytes_no_symlink(p, txt.replace('listing: 406 files', 'listing: 405 files', 1).encode('utf-8'))


def _tamper_evs_csv_drop_row(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_EVS_TREE_CSV_REL
    lines = p.read_text(encoding='utf-8').splitlines(keepends=True)
    _write_bytes_no_symlink(p, ''.join(lines[:-1]).encode('utf-8'))


def _tamper_analysis_pins_extra_key(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_PINS_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    doc['hard_pins']['scripts/evil_unpinned.py'] = '0' * 64
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=True) + '\n').encode('utf-8'))


def _tamper_listen_pins_reorder(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_PINS_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    doc['pins'][0], doc['pins'][1] = doc['pins'][1], doc['pins'][0]
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=False) + '\n').encode('utf-8'))


def _tamper_partial_freeze_unpin_audit_only(sandbox: Path) -> None:
    p = sandbox / up.ROLE1_AUDIT_REL
    txt = p.read_text(encoding='utf-8')
    sha = up.sha256_file(sandbox / up.WRAPPER_REL)
    _write_bytes_no_symlink(
        p,
        txt.replace(f'RECEIVER_M8_SHA256 = {sha!r}', 'RECEIVER_M8_SHA256 = None', 1).encode('utf-8'),
    )


def _tamper_role1_audit_traced_const(sandbox: Path) -> None:
    p = sandbox / up.ROLE1_AUDIT_REL
    txt = p.read_text(encoding='utf-8')
    sha = up.sha256_file(sandbox / up.TRACED_BIN_REL)
    _write_bytes_no_symlink(
        p,
        txt.replace(f'TRACED_SHA256 = {sha!r}', f'TRACED_SHA256 = {"2" * 64!r}', 1).encode('utf-8'),
    )


def _tamper_canary_required_hard_pins(sandbox: Path) -> None:
    p = sandbox / up.CANARY_PY_REL
    txt = p.read_text(encoding='utf-8')
    _write_bytes_no_symlink(p, txt.replace(f"    {up.WRAPPER_REL!r},\n", '', 1).encode('utf-8'))


def _tamper_manifest_bytes_mismatch(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_MANIFEST_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    doc['files']['pins.json']['bytes'] += 1
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=True) + '\n').encode('utf-8'))


def _tamper_listen_manifest_spec_sha(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_MANIFEST_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    doc['spec_sha256_at_generation'] = '3' * 64
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=True) + '\n').encode('utf-8'))


def _tamper_missing_wrapper_file(sandbox: Path) -> None:
    (sandbox / up.WRAPPER_REL).unlink()


def _tamper_crlf_spec(sandbox: Path) -> None:
    p = sandbox / up.ROLE1_SPEC_REL
    _write_bytes_no_symlink(p, p.read_bytes().replace(b'\n', b'\r\n', 1))


def _tamper_listen_pins_evs_root(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_PINS_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    doc['evs_c_tree']['root'] = 'work/other/c-code'
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=False) + '\n').encode('utf-8'))


def _tamper_listen_pins_missing_group(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_PINS_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    del doc['pins'][0]['group']
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=False) + '\n').encode('utf-8'))


def _tamper_role1_audit_syntax_error(sandbox: Path) -> None:
    p = sandbox / up.ROLE1_AUDIT_REL
    _write_bytes_no_symlink(p, b'def broken(:\n    pass\n')


def _tamper_non_64_hex_analysis(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    sha = up.sha256_file(sandbox / 'scripts/group_store.py')
    target = f'| scripts/group_store.py | {sha} |'
    assert target in txt
    _write_bytes_no_symlink(p, txt.replace(target, '| scripts/group_store.py | not_a_valid_sha |', 1).encode('utf-8'))


def _tamper_analysis_row_reorder(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    lines = p.read_text(encoding='utf-8').splitlines()
    i1 = next(i for i, ln in enumerate(lines) if ln.startswith('| scripts/group_store.py |'))
    i2 = next(i for i, ln in enumerate(lines) if ln.startswith('| scripts/keyed_listen.py |'))
    lines[i1], lines[i2] = lines[i2], lines[i1]
    _write_bytes_no_symlink(p, ('\n'.join(lines) + '\n').encode('utf-8'))


def _tamper_analysis_date_drift(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_SPEC_REL
    txt = p.read_text(encoding='utf-8')
    new_txt, count = re.subn(r'verified \d{4}-\d{2}-\d{2};', 'verified 2026-12-01;', txt, count=1)
    assert count == 1
    _write_bytes_no_symlink(p, new_txt.encode('utf-8'))


def _tamper_null_hard_pins_json(sandbox: Path) -> None:
    p = sandbox / up.ANALYSIS_PINS_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    doc['hard_pins'] = None
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=True) + '\n').encode('utf-8'))


def _tamper_null_listen_pins_json(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_PINS_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    doc['pins'] = None
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=False) + '\n').encode('utf-8'))


def _tamper_null_manifest_files(sandbox: Path) -> None:
    p = sandbox / up.LISTEN_MANIFEST_REL
    doc = json.loads(p.read_text(encoding='utf-8'))
    doc['files'] = None
    _write_bytes_no_symlink(p, (json.dumps(doc, indent=1, sort_keys=True) + '\n').encode('utf-8'))


TAMPER_CASES: list[tuple[str, Callable[[Path], None]]] = [
    ('delete_analysis_row', _tamper_delete_analysis_row),
    ('duplicate_analysis_row', _tamper_duplicate_analysis_row),
    ('bad_hex_analysis', _tamper_bad_hex_analysis),
    ('non_64_hex_analysis', _tamper_non_64_hex_analysis),
    ('analysis_row_reorder', _tamper_analysis_row_reorder),
    ('header_count_word', _tamper_header_count_word),
    ('analysis_date_drift', _tamper_analysis_date_drift),
    ('inline_traced_hash', _tamper_inline_traced_hash),
    ('inline_traced_src_hash', _tamper_inline_traced_src_hash),
    ('role1_traced_not_last', _tamper_role1_traced_not_last),
    ('listen_31_hash', _tamper_listen_31_hash),
    ('listen_32_hash', _tamper_listen_32_hash),
    ('listen_35_hash', _tamper_listen_35_hash),
    ('listen_ctree_prose', _tamper_listen_ctree_prose),
    ('evs_csv_drop_row', _tamper_evs_csv_drop_row),
    ('analysis_pins_extra_key', _tamper_analysis_pins_extra_key),
    ('listen_pins_reorder', _tamper_listen_pins_reorder),
    ('listen_pins_evs_root', _tamper_listen_pins_evs_root),
    ('listen_pins_missing_group', _tamper_listen_pins_missing_group),
    ('null_hard_pins_json', _tamper_null_hard_pins_json),
    ('null_listen_pins_json', _tamper_null_listen_pins_json),
    ('null_manifest_files', _tamper_null_manifest_files),
    ('partial_freeze_audit_only', _tamper_partial_freeze_unpin_audit_only),
    ('role1_audit_traced_const', _tamper_role1_audit_traced_const),
    ('role1_audit_syntax_error', _tamper_role1_audit_syntax_error),
    ('canary_required_hard_pins', _tamper_canary_required_hard_pins),
    ('manifest_bytes_mismatch', _tamper_manifest_bytes_mismatch),
    ('listen_manifest_spec_sha', _tamper_listen_manifest_spec_sha),
    ('missing_wrapper_file', _tamper_missing_wrapper_file),
    ('crlf_spec', _tamper_crlf_spec),
]


@pytest.mark.parametrize('name,mutator', TAMPER_CASES, ids=[c[0] for c in TAMPER_CASES])
def test_tamper_cases_fail_check(tmp_path: Path, name: str, mutator: Callable[[Path], None]):
    sandbox = _make_sandbox(tmp_path)
    up.write_all(sandbox, pin_wrapper=True)
    mutator(sandbox)
    with pytest.raises(up.PinError):
        up.check_all(sandbox)


@pytest.mark.parametrize(
    'mutator',
    [
        _tamper_non_64_hex_analysis,
        _tamper_analysis_row_reorder,
        _tamper_listen_pins_reorder,
        _tamper_null_hard_pins_json,
        _tamper_null_listen_pins_json,
        _tamper_null_manifest_files,
    ],
    ids=[
        'write_rejects_non_64_hex',
        'write_rejects_table_reorder',
        'write_rejects_listen_pins_reorder',
        'write_rejects_null_hard_pins',
        'write_rejects_null_listen_pins',
        'write_rejects_null_manifest_files',
    ],
)
def test_write_all_rejects_structural_corruption(tmp_path: Path, mutator: Callable[[Path], None]):
    sandbox = _make_sandbox(tmp_path)
    up.write_all(sandbox, pin_wrapper=True)
    mutator(sandbox)
    with pytest.raises(up.PinError):
        up.write_all(sandbox, pin_wrapper=True)


def test_prefreeze_not_yet_pinned_tamper_caught_and_normalized(tmp_path: Path):
    sandbox = _make_sandbox(tmp_path)
    up.write_all(sandbox, pin_wrapper=False)
    lp_path = sandbox / up.LISTEN_PINS_REL
    doc = json.loads(lp_path.read_text(encoding='utf-8'))
    doc['not_yet_pinned']['reason'] = 'tampered reason'
    _write_bytes_no_symlink(lp_path, (json.dumps(doc, indent=1, sort_keys=False) + '\n').encode('utf-8'))

    with pytest.raises(up.PinError):
        up.check_all(sandbox, pin_wrapper=False)

    res = up.write_all(sandbox, pin_wrapper=False)
    assert up.LISTEN_PINS_REL in res['changed']
    restored = json.loads(lp_path.read_text(encoding='utf-8'))
    assert restored['not_yet_pinned'] == up.DEFAULT_NOT_YET_PINNED


# ---------------------------------------------------------------------------
# Group 5: Atomic preflight, rollback, CLI flags, stdlib-only & hygiene
# ---------------------------------------------------------------------------

def test_write_all_preflight_is_atomic_on_later_parse_error(tmp_path: Path):
    sandbox = _make_sandbox(tmp_path)
    up.write_all(sandbox, pin_wrapper=False)
    before = {rel: (sandbox / rel).read_bytes() for rel in MUTABLE_TARGETS}

    # Edit receiver_m8.py AND corrupt the last target (listen MANIFEST JSON)
    # so preflight fails AFTER earlier specs/JSONs would have changed.
    _write_bytes_no_symlink(sandbox / up.WRAPPER_REL, b'# modified\n')
    _write_bytes_no_symlink(sandbox / up.LISTEN_MANIFEST_REL, b'{not valid json')

    with pytest.raises(up.PinError):
        up.write_all(sandbox, pin_wrapper=True)

    # Strictly zero bytes modified anywhere before abort.
    for rel in MUTABLE_TARGETS:
        if rel == up.LISTEN_MANIFEST_REL:
            continue
        assert (sandbox / rel).read_bytes() == before[rel], f'Preflight leaked write to {rel}'


def test_write_all_rolls_back_on_midway_write_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    sandbox = _make_sandbox(tmp_path)
    up.write_all(sandbox, pin_wrapper=False)
    before = {rel: (sandbox / rel).read_bytes() for rel in MUTABLE_TARGETS}

    orig_atomic = up._atomic_write
    calls = {'count': 0}

    def flaky_atomic(path: Path, data: bytes) -> None:
        calls['count'] += 1
        if calls['count'] == 3:
            raise OSError('simulated disk full')
        orig_atomic(path, data)

    monkeypatch.setattr(up, '_atomic_write', flaky_atomic)
    with pytest.raises(OSError, match='simulated disk full'):
        up.write_all(sandbox, pin_wrapper=True)

    for rel in MUTABLE_TARGETS:
        assert (sandbox / rel).read_bytes() == before[rel], f'Rollback missed {rel}'


@pytest.mark.parametrize(
    'bad_args,expected_rc,expect_pin_error',
    [
        (['--check', '--head', 'not_40_hex'], 1, True),
        (['--check', '--date', '20261208'], 1, True),
        (['--check', '--repo-root', '/nonexistent/path/unlikely_xyz'], 1, True),
        (['--check', '--write'], 2, False),
    ],
)
def test_invalid_cli_flags_fail_cleanly(bad_args: list[str], expected_rc: int, expect_pin_error: bool):
    res = _run_cli(VENV313_PYTHON, bad_args)
    assert res.returncode == expected_rc
    if expect_pin_error:
        assert 'PIN_ERROR:' in res.stderr


def test_update_pins_is_stdlib_only_clean_and_hygienic():
    for rel_path in (M1_DIR / 'update_pins.py', M1_DIR / 'tests' / 'test_update_pins.py'):
        raw_f = rel_path.read_bytes()
        assert b'\r' not in raw_f
        assert b'\t' not in raw_f
        txt_f = raw_f.decode('ascii')
        txt_upper = txt_f.upper()
        for marker in ('TO' + 'DO', 'FIX' + 'ME', 'X' + 'XX'):
            assert marker not in txt_upper, f'Placeholder {marker} found in {rel_path}'

    script_path = M1_DIR / 'update_pins.py'
    raw = script_path.read_bytes()

    for forbidden in (
        'quarantine',
        'contrib/kcbsdrm/reference',
        'contrib/kcbsdrm/keys',
        'work/m1-blocks',
        'data-',
    ):
        assert forbidden not in raw.decode('ascii')

    tree = ast.parse(raw.decode('ascii'))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split('.')[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported.add(node.module.split('.')[0])

    non_stdlib = imported - sys.stdlib_module_names
    assert not non_stdlib, f'Non-stdlib imports in update_pins.py: {non_stdlib}'
