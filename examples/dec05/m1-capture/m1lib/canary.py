"""Preflight environment checks, pins and the end-to-end canary (ANALYSIS-SPEC 6.4, 6.5, 6.10 R4-R9).

Importing this module has no side effects and reads no files until a function is called.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import scipy

from m1lib import arrival as ar
from m1lib import cells as cl
from m1lib import constants as C
from m1lib import contract
from m1lib import keys as keymod
from m1lib.contract import Refusal

REANALYSIS_MAX = 1
MIN_FREE_OUT_GB = 6
PINNED_NUMPY = '1.26.4'
PINNED_SCIPY = '1.13.1'

REQUIRED_HARD_PINS = (
    'scripts/group_text_keys.py',
    'scripts/group_key_audit.py',
    'scripts/group_store.py',
    'scripts/keyed_listen.py',
    'models/kcbs-text-keys-v1.npz',
    'examples/dec05/m1-capture/mode_mix.py',
    'examples/dec05/m1-capture/receiver_m8.py',
)

CANARY_CELL = 'jl1edu-6140-20261204T220059Z'
CANARY_WAV_REL = 'work/streams/probe-2000/iq/jl1edu-6140-20261204T220059Z.wav'
CANARY_WAV_SHA256 = '0e4a4a38202422ab044e969f0a3bacc080b05d1fab858272b1f6b31ec697ee16'
CANARY_DU_SHA256 = '90d2bb97d12efb654bd2ee14b2d76eaf923e418fb97879f2061a350fbe14e1a9'
CANARY_MSC_SHA256 = '9b0e96a678ceb6cff833a16c79ef6e37f86ed49f81d5e9dff628a1fcfc6772cb'
CANARY_FIXTURE_REL = 'examples/dec05/m1-capture/results/spec-evidence/analysis/canary.json'
PINS_REL = 'examples/dec05/m1-capture/results/spec-evidence/analysis/pins.json'
SPEC_REL = 'examples/dec05/m1-capture/ANALYSIS-SPEC.md'


def deterministic_env(base=None):
    """Deterministic child-process environment of ANALYSIS-SPEC 6.3."""
    env = dict(os.environ if base is None else base)
    env['PYTHONHASHSEED'] = '0'
    env['OMP_NUM_THREADS'] = '1'
    env['OPENBLAS_NUM_THREADS'] = '1'
    env['MKL_NUM_THREADS'] = '1'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    return env


def list_processes_proc():
    """Scan /proc for active process argv lists without spawning external tools."""
    my_pid = os.getpid()
    procs = []
    proc_root = Path('/proc')
    if not proc_root.is_dir():
        return procs
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        if int(entry.name) == my_pid:
            continue
        try:
            raw = (entry / 'cmdline').read_bytes()
        except OSError:
            continue
        if not raw:
            continue
        argv = [arg.decode('utf-8', 'replace') for arg in raw.split(b'\x00') if arg]
        if argv:
            procs.append(argv)
    return procs


def _is_recorder_argv(argv):
    if isinstance(argv, str):
        tokens = argv.split()
    else:
        tokens = list(argv)
    for tok in tokens:
        if tok == 'record_ubersdr_iq.py' or tok.endswith('/record_ubersdr_iq.py'):
            return True
    return False


def check_no_recorder_running(allow_recording_load=False, list_processes=None):
    """Refusal R7: refuse while record_ubersdr_iq.py is running unless --allow-recording-load was passed."""
    if allow_recording_load:
        return {'allow_recording_load': True, 'recorder_detected': False}
    procs = (list_processes or list_processes_proc)()
    matches = [p for p in procs if _is_recorder_argv(p)]
    if matches:
        raise Refusal(['R7', 'recorder_running'], {'processes': matches[:10]}, run_level=True)
    return {'allow_recording_load': False, 'recorder_detected': False}


def _nearest_existing_ancestor(path):
    cur = Path(path).resolve()
    while not cur.exists():
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    return cur


def check_free_space(out_dir, min_gb=MIN_FREE_OUT_GB, free_bytes_fn=None):
    """Refusal R9: free space on OUT must be at least MIN_FREE_OUT_GB GB before writing anything."""
    anc = _nearest_existing_ancestor(out_dir)
    free_fn = free_bytes_fn or (lambda p: shutil.disk_usage(p).free)
    free_bytes = int(free_fn(anc))
    need_bytes = int(min_gb) * (1024 ** 3)
    if free_bytes < need_bytes:
        raise Refusal(['R9', 'insufficient_disk_space'], {
            'path': str(anc), 'free_bytes': free_bytes, 'min_bytes': need_bytes,
            'free_gb': free_bytes / (1024 ** 3), 'min_gb': int(min_gb),
        }, run_level=True)
    return free_bytes


def check_library_versions(version_getter=None):
    """Refusal R8: exact numpy (1.26.4) and scipy (1.13.1) versions required."""
    if version_getter is not None:
        np_ver, sp_ver = version_getter()
    else:
        np_ver, sp_ver = np.__version__, scipy.__version__
    if (str(np_ver), str(sp_ver)) != (PINNED_NUMPY, PINNED_SCIPY):
        raise Refusal(['R8', 'library_version_mismatch'], {
            'numpy': str(np_ver), 'scipy': str(sp_ver),
            'expected_numpy': PINNED_NUMPY, 'expected_scipy': PINNED_SCIPY,
        }, run_level=True)
    return {'numpy_version': str(np_ver), 'scipy_version': str(sp_ver)}


def check_spec_sha256(repo_root, expected_spec_sha256=None, *, git=None, require_git=True):
    """Refusal R6: verify ANALYSIS-SPEC.md sha256 and git HEAD clean state."""
    from m1lib.manifest import GitRepo

    repo_root = Path(repo_root)
    spec_path = repo_root / SPEC_REL
    if not spec_path.is_file():
        raise Refusal(['R6', 'spec_sha256_mismatch'], {'what': 'ANALYSIS-SPEC.md missing', 'path': str(spec_path)},
                      run_level=True)
    got = contract.sha256_file(spec_path)
    if require_git:
        git = git or GitRepo(repo_root)
        if not git.in_head(SPEC_REL) or not git.same_as_head(SPEC_REL):
            raise Refusal(['R6', 'spec_sha256_mismatch'],
                          {'what': 'ANALYSIS-SPEC.md is untracked or modified relative to HEAD'}, run_level=True)
    if expected_spec_sha256 is not None and got != expected_spec_sha256:
        raise Refusal(['R6', 'spec_sha256_mismatch'],
                      {'expected': expected_spec_sha256, 'got': got}, run_level=True)
    return got


def check_pins(repo_root, pins_path=None):
    """Refusal R4: verify hard pins from pins.json and frozen module constants; record info_only hashes."""
    repo_root = Path(repo_root)
    pfile = Path(pins_path) if pins_path is not None else repo_root / PINS_REL
    if not pfile.is_file():
        raise Refusal(['R4', 'pin_mismatch'], {'what': 'pins.json missing', 'path': str(pfile)}, run_level=True)
    try:
        doc = json.loads(pfile.read_text(encoding='ascii'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise Refusal(['R4', 'pin_mismatch'], {'what': 'pins.json malformed: %s' % exc}, run_level=True)
    hard = doc.get('hard_pins')
    info = doc.get('info_only')
    if not isinstance(hard, dict) or not isinstance(info, dict):
        raise Refusal(['R4', 'pin_mismatch'], {'what': 'pins.json must have hard_pins and info_only'}, run_level=True)
    missing_req = [r for r in REQUIRED_HARD_PINS if r not in hard]
    if missing_req:
        raise Refusal(['R4', 'pin_mismatch'], {'what': 'pins.json lacks required hard pins', 'missing': missing_req},
                      run_level=True)
    mismatched = []
    verified_hard = {}
    for rel, want in sorted(hard.items()):
        fp = repo_root / rel
        if not fp.is_file():
            mismatched.append({'file': rel, 'expected': want, 'got': None})
            continue
        got = contract.sha256_file(fp)
        if got != want:
            mismatched.append({'file': rel, 'expected': want, 'got': got})
        else:
            verified_hard[rel] = got
    if mismatched:
        raise Refusal(['R4', 'pin_mismatch'], {'mismatched': mismatched}, run_level=True)
    try:
        if keymod.accept_margin() != contract.ACCEPT_MARGIN or int(keymod.frozen_module().NUNITS) != 8:
            raise Refusal(['R4', 'pin_mismatch'], {'what': 'ACCEPT_MARGIN or NUNITS mismatch'}, run_level=True)
    except Refusal as exc:
        if 'R4' not in exc.reasons:
            raise Refusal(['R4'] + exc.reasons, exc.detail, run_level=True)
        raise
    live_info = {}
    for rel in sorted(info):
        fp = repo_root / rel
        live_info[rel] = contract.sha256_file(fp) if fp.is_file() else None
    return {'hard_pins': verified_hard, 'info_only': live_info}


def run_canary(repo_root, out_dir, *, python_exe=None, canary_wav=None, canary_fixture=None,
               keep_strace=False, wall_limit_s=C.CELL_WALL_LIMIT_S):
    """Refusal R5: end-to-end canary on jl1edu-6140-20261204T220059Z in OUT/canary/ (6.5)."""
    repo_root = Path(repo_root)
    out_dir = Path(out_dir)
    wav_path = Path(canary_wav) if canary_wav is not None else repo_root / CANARY_WAV_REL
    fix_path = Path(canary_fixture) if canary_fixture is not None else repo_root / CANARY_FIXTURE_REL
    if not wav_path.is_file():
        raise Refusal(['R5', 'canary_failed'], {'what': 'canary wav missing', 'path': str(wav_path)}, run_level=True)
    if not fix_path.is_file():
        raise Refusal(['R5', 'canary_failed'], {'what': 'canary fixture missing', 'path': str(fix_path)}, run_level=True)
    wav_sha = contract.sha256_file(wav_path)
    if wav_sha != CANARY_WAV_SHA256:
        raise Refusal(['R5', 'canary_failed'],
                      {'what': 'canary wav sha256 mismatch', 'expected': CANARY_WAV_SHA256, 'got': wav_sha},
                      run_level=True)
    try:
        fixture = json.loads(fix_path.read_text(encoding='ascii'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise Refusal(['R5', 'canary_failed'], {'what': 'canary fixture unreadable: %s' % exc}, run_level=True)

    canary_dir = out_dir / 'canary'
    rx_dir = canary_dir / 'rx'
    timing_dir = canary_dir / 'timing'
    if rx_dir.exists():
        shutil.rmtree(rx_dir)
    if timing_dir.exists():
        shutil.rmtree(timing_dir)
    canary_dir.mkdir(parents=True, exist_ok=True)

    py = str(python_exe or sys.executable)
    cmd = ['nice', '-n', '10', py, '-B', str(repo_root / 'scripts' / 'receive_drm_iq.py'),
           str(wav_path), str(rx_dir)]
    try:
        proc = subprocess.run(cmd, cwd=str(repo_root), env=deterministic_env(),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=wall_limit_s, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Refusal(['R5', 'canary_failed'], {'stage': 'cold_pass', 'error': str(exc)}, run_level=True)

    state = cl.cold_pass_state(rx_dir, exit_code=proc.returncode)
    du_path = rx_dir / 'transport' / 'data_units.npz'
    msc_path = rx_dir / 'rf' / 'msc.bin'
    if state.state != 'ok' or not du_path.is_file() or not msc_path.is_file():
        raise Refusal(['R5', 'canary_failed'], {'stage': 'cold_pass', 'state': state.state}, run_level=True)
    du_sha = contract.sha256_file(du_path)
    msc_sha = contract.sha256_file(msc_path)
    if du_sha != CANARY_DU_SHA256 or msc_sha != CANARY_MSC_SHA256:
        raise Refusal(['R5', 'canary_failed'], {
            'stage': 'cold_pass', 'du_sha': du_sha, 'want_du': CANARY_DU_SHA256,
            'msc_sha': msc_sha, 'want_msc': CANARY_MSC_SHA256,
        }, run_level=True)

    wav_real = os.path.realpath(wav_path)
    t_res = ar.run_timing_pass(str(repo_root), wav_real, str(rx_dir), str(timing_dir), wall_limit_s)
    if t_res.get('status') != 'ok':
        raise Refusal(['R5', 'canary_failed'], {'stage': 'timing_pass', 'status': t_res}, run_level=True)
    tmsc = timing_dir / 'msc.bin'
    strace_log = timing_dir / 'strace.log'
    ident = ar.msc_identity(str(msc_path), str(tmsc))
    if ident != 'pass':
        raise Refusal(['R5', 'canary_failed'], {'stage': 'timing_pass', 'msc_identity': ident}, run_level=True)
    try:
        E = ar.parse_strace_file(str(strace_log), wav_real, os.path.realpath(tmsc))
    except Exception as exc:
        raise Refusal(['R5', 'canary_failed'], {'stage': 'strace_parse', 'error': str(exc)}, run_level=True)
    if not keep_strace and strace_log.is_file():
        strace_log.unlink()

    e_checks = {
        'records': int(len(E)),
        'E_distinct': int(len(np.unique(E))) if len(E) else 0,
        'E0': int(E[0]) if len(E) else None,
        'E_last': int(E[-1]) if len(E) else None,
    }
    if e_checks != fixture.get('E_checks') or bool(np.any(np.diff(E) < 0)):
        raise Refusal(['R5', 'canary_failed'],
                      {'stage': 'E_checks', 'got': e_checks, 'expected': fixture.get('E_checks')}, run_level=True)

    try:
        model = keymod.load_model(verify=True)
        solve = keymod.frozen_module().solve_group
        role0_flags, decoder = keymod.real_audit()
        tr = state.transport
        by_group = {}
        for c, p, du in zip(tr.counters.tolist(), tr.phases.tolist(), tr.du):
            by_group.setdefault(int(c), {}).setdefault(int(p), du)
        want_groups = fixture['audit_canary']['groups']
        for want in want_groups:
            c = int(want['counter'])
            du3 = np.stack([by_group[c][p] for p in (0, 1, 2)])
            tails = np.ascontiguousarray(du3[:, 698:714])
            r = solve(tails, model, present=np.ones(3, bool), alternatives=keymod.MAX_CANDIDATES, prev_unit=None)
            gk = keymod.decide_group(r, du3, role0_flags=role0_flags, decoder=decoder,
                                     prev_used=False, counter=c, t_complete_ns=0)
            got = {
                'counter': int(gk.counter),
                'choice': int(gk.choice),
                'alt_choice': int(gk.alt_choice),
                'accepted': bool(gk.accepted),
                'rescue': bool(gk.rescue),
                'margin5': contract.margin_text(gk.margin5),
                'margin8': contract.margin_text(gk.margin8),
                'ks': gk.ks.hex(),
            }
            for k, val in got.items():
                if want.get(k) != val:
                    raise Refusal(['R5', 'canary_failed'],
                                  {'stage': 'audit_canary', 'counter': c, 'field': k,
                                   'got': val, 'expected': want.get(k)}, run_level=True)
    except Refusal:
        raise
    except Exception as exc:
        raise Refusal(['R5', 'canary_failed'], {'stage': 'audit_canary', 'error': str(exc)}, run_level=True)

    return {
        'cell': CANARY_CELL,
        'wav_sha256': wav_sha,
        'data_units_npz_sha256': du_sha,
        'msc_bin_sha256': msc_sha,
        'E_checks': e_checks,
        'audit_canary': {'groups': len(want_groups), 'matched': len(want_groups)},
    }
