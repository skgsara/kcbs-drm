"""Step 8b, phase render, part 1: pins, interpreters, spec parity, import closure and path hygiene
(LISTEN-SESSION-SPEC.md sections 3, 4.2, 7.3 B11/B14, 7.4, 13.2 UT15/UT19/UT22).

No registered data, no network, no audio files written under tracked paths.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

from m1lib import contract  # noqa: E402
from m1lib import listen_constants as K  # noqa: E402
from m1lib import listen_pins as LP  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

REPO = S.REPO
PINS_PATH = REPO / LP.PINS_JSON_REL
LISTEN_SPEC = REPO / K.SPEC_REL
ROLE1_SPEC = REPO / LP.ROLE1_SPEC_REL
ANALYSIS_SPEC = REPO / LP.ANALYSIS_SPEC_REL


def _symlink_mini_repo(tmp_path, *, real_copies=()):
    """Create a lightweight mini repo under tmp_path with real copies for mutable paths and symlinks elsewhere."""
    mini = tmp_path / 'mini_repo'
    mini.mkdir(parents=True, exist_ok=True)
    doc = json.loads(PINS_PATH.read_text(encoding='ascii'))
    real_set = set(real_copies)
    for row in doc['pins']:
        rel = row['file']
        src = REPO / rel
        dst = mini / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rel in real_set:
            shutil.copy2(src, dst)
        else:
            os.symlink(src, dst)
    w_src = REPO / LP.WRAPPER_REL
    w_dst = mini / LP.WRAPPER_REL
    if not (w_dst.exists() or w_dst.is_symlink()):
        w_dst.parent.mkdir(parents=True, exist_ok=True)
        if LP.WRAPPER_REL in real_set:
            shutil.copy2(w_src, w_dst)
        else:
            os.symlink(w_src, w_dst)
    # pins.json as a real writable copy
    p_dst = mini / LP.PINS_JSON_REL
    p_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PINS_PATH, p_dst)
    # EVS C tree: link or copy all *.c/*.h files so existing rom_com.c inside lib_com never collides
    c_rel = doc['evs_c_tree']['root']
    c_src = REPO / c_rel
    c_dst = mini / c_rel
    for p in c_src.rglob('*'):
        if not p.is_file():
            continue
        dst = c_dst / p.relative_to(c_src)
        if dst.exists() or dst.is_symlink():
            if c_rel in real_set and dst.is_symlink():
                dst.unlink()
                shutil.copy2(p, dst)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if c_rel in real_set:
            shutil.copy2(p, dst)
        else:
            os.symlink(p, dst)
    return mini


# ----------------------------------------------------------------------------------------------------------------
# UT19: constants and pin tables match the committed spec texts verbatim
# ----------------------------------------------------------------------------------------------------------------
def test_UT19_printed_constants_match_spec_tables():
    parsed = LP.parse_listen_spec_constants(LISTEN_SPEC)
    assert dict(K.SECTION_6) == parsed['6']
    assert dict(LP.SECTION_9_3) == parsed['9.3']
    assert dict(LP.SECTION_11_2) == parsed['11.2']
    lines = LP.all_constants_lines()
    assert lines[0].startswith('constant [2.2 item 3')
    assert 'constant [6] N_C_MIN = 20' in lines
    assert 'constant [6] N_EX = 20' in lines
    assert 'constant [9.3] SEED = 20261205' in lines
    assert 'constant [9.3] SALT_PREFIX = M1-LISTEN-V1' in lines
    assert 'constant [11.2] TOL = 1' in lines
    assert len(lines) == (
        len(K.SECTIONS['2.2 item 3 (report.json constants)'])
        + len(K.SECTION_6)
        + len(LP.SECTION_9_3)
        + len(LP.SECTION_11_2)
    )


def test_UT19_printed_pins_match_listen_and_role1_and_analysis_spec_tables():
    listen_table = LP.parse_spec_pin_table(LISTEN_SPEC.read_text(encoding='utf-8'))
    role1_table = LP.parse_spec_pin_table(ROLE1_SPEC.read_text(encoding='utf-8'))
    analysis_table = LP.parse_spec_pin_table(ANALYSIS_SPEC.read_text(encoding='utf-8'))

    doc = LP.load_pins_doc(REPO)
    assert len(doc['pins']) == 44
    assert len(listen_table) == 44
    assert {r['file']: r['sha256'] for r in doc['pins']} == listen_table

    # Verify every shared file across LISTEN, ROLE1, and ANALYSIS specs matches byte-for-byte
    shared_analysis = set(analysis_table) & set(listen_table)
    assert len(shared_analysis) == 6
    for rel in shared_analysis:
        assert listen_table[rel] == analysis_table[rel]
    assert set(analysis_table) - set(listen_table) == {'models/kcbs-text-keys-v1.npz'}
    for rel in set(role1_table) & set(listen_table):
        assert listen_table[rel] == role1_table[rel]

    # EVS_dec_traced is in ROLE1-TRUTH-SPEC only, never in LISTEN pin set (3.5, ANALYSIS-SPEC 6.5)
    assert 'work/evs_traced/EVS_dec_traced' in role1_table
    assert 'work/evs_traced/EVS_dec_traced' not in listen_table

    # Post-freeze verification on real disk (receiver_m8.py pinned in specs and pins.json)
    rep = LP.verify_all_pins(REPO, require_wrapper_pin=True)
    assert rep.pins == listen_table
    assert rep.wrapper_pinned is True
    assert rep.evs_c_tree_count == 406
    assert rep.evs_c_tree_sha256 in LISTEN_SPEC.read_text(encoding='utf-8')
    assert len(rep.pins_digest) == 64

    printed = LP.pins_lines(rep)
    for rel, sha in listen_table.items():
        assert ('pin %s %s' % (rel, sha)) in printed


# ----------------------------------------------------------------------------------------------------------------
# UT15: missing or modified model / solver pin / interpreter refuses with no PROXY fallback
# ----------------------------------------------------------------------------------------------------------------
def _ok_probe(exe, packages):
    doc = json.loads(PINS_PATH.read_text(encoding='ascii'))['interpreters']
    if '311' in str(exe) or 'venv311' in str(exe):
        return dict(doc['driver_and_decoder_side'])
    return dict(doc['solver_chain'])


@pytest.mark.parametrize('mode', [
    'missing_model',
    'modified_model',
    'modified_solver_py',
    'modified_evs_c',
    'wrapper_unpinned_strict',
    'wrapper_missing',
])
def test_UT15_missing_or_modified_pins_refuse_with_no_proxy(tmp_path, mode):
    drv = REPO / LP.DRIVER_PY_REL
    slv = REPO / LP.SOLVER_PY_REL
    if mode == 'wrapper_unpinned_strict':
        mini = _symlink_mini_repo(tmp_path)
        pins_file = mini / LP.PINS_JSON_REL
        pdoc = json.loads(pins_file.read_text(encoding='utf-8'))
        pdoc['pins'] = [e for e in pdoc['pins'] if e['file'] != LP.WRAPPER_REL]
        pdoc['not_yet_pinned'] = {'file': LP.WRAPPER_REL, 'exists': False}
        pins_file.write_text(json.dumps(pdoc, indent=1) + '\n', encoding='utf-8')
        rep_ok = LP.verify_all_pins(
            mini, require_wrapper_pin=False, driver_python=drv, solver_python=slv, probe_fn=_ok_probe,
        )
        assert rep_ok.wrapper_pinned is False
        with pytest.raises(Refusal) as exc:
            LP.verify_all_pins(
                mini, require_wrapper_pin=True, driver_python=drv, solver_python=slv, probe_fn=_ok_probe,
            )
        assert 'receiver_m8.py' in str(exc.value.detail)
    elif mode == 'wrapper_missing':
        mini = _symlink_mini_repo(tmp_path, real_copies=(LP.WRAPPER_REL,))
        (mini / LP.WRAPPER_REL).unlink()
        with pytest.raises(Refusal) as exc:
            LP.verify_all_pins(
                mini, require_wrapper_pin=False, driver_python=drv, solver_python=slv, probe_fn=_ok_probe,
            )
        assert 'receiver_m8.py' in str(exc.value.detail)
    elif mode == 'missing_model':
        mini = _symlink_mini_repo(tmp_path, real_copies=(LP.V3_MODEL_REL,))
        (mini / LP.V3_MODEL_REL).unlink()
        with pytest.raises(Refusal) as exc:
            LP.verify_all_pins(
                mini, require_wrapper_pin=False, driver_python=drv, solver_python=slv, probe_fn=_ok_probe,
            )
        assert LP.V3_MODEL_REL in str(exc.value.detail)
    elif mode == 'modified_model':
        mini = _symlink_mini_repo(tmp_path, real_copies=(LP.V3_MODEL_REL,))
        p = mini / LP.V3_MODEL_REL
        data = bytearray(p.read_bytes())
        data[0] ^= 0xFF
        p.write_bytes(bytes(data))
        with pytest.raises(Refusal) as exc:
            LP.verify_all_pins(
                mini, require_wrapper_pin=False, driver_python=drv, solver_python=slv, probe_fn=_ok_probe,
            )
        assert LP.V3_MODEL_REL in str(exc.value.detail)
    elif mode == 'modified_solver_py':
        target = 'examples/dec03/lsf-pair/lsf_joint.py'
        mini = _symlink_mini_repo(tmp_path, real_copies=(target,))
        p = mini / target
        p.write_bytes(p.read_bytes() + b'\n# perturbed\n')
        with pytest.raises(Refusal) as exc:
            LP.verify_all_pins(
                mini, require_wrapper_pin=False, driver_python=drv, solver_python=slv, probe_fn=_ok_probe,
            )
        assert target in str(exc.value.detail)
    else:
        mini = _symlink_mini_repo(tmp_path, real_copies=('work/ref/evs/src/c-code',))
        p = next((mini / 'work/ref/evs/src/c-code').rglob('*.c'))
        p.write_bytes(p.read_bytes() + b' ')
        with pytest.raises(Refusal) as exc:
            LP.verify_all_pins(
                mini, require_wrapper_pin=False, driver_python=drv, solver_python=slv, probe_fn=_ok_probe,
            )
        assert 'EVS C source tree mismatch' in str(exc.value.detail)

    assert exc.value.run_level is True
    assert 'pin_mismatch' in exc.value.reasons
    assert 'shipped_policy_not_buildable' in exc.value.reasons
    assert 'shipped policy not buildable' in str(exc.value)


@pytest.mark.parametrize('role,field,bad_val', [
    ('driver', 'python', '3.12.0'),
    ('driver', 'numpy', '2.5.3'),
    ('driver', 'scipy', '1.14.0'),
    ('driver', 'pystoi', '0.3.3'),
    ('driver', 'threadpoolctl', '3.1.0'),
    ('solver', 'python', '3.11.18'),
    ('solver', 'numpy', '1.26.4'),
    ('solver', 'scikit_learn', '1.5.2'),
    ('solver', 'missing_exe', None),
])
def test_UT15_interpreter_mismatch_refuses_no_proxy(tmp_path, role, field, bad_val):
    doc = LP.load_pins_doc(REPO)

    def bad_probe(exe, packages):
        d = _ok_probe(exe, packages)
        is_drv = '311' in str(exe) or 'venv311' in str(exe)
        if role == 'driver' and is_drv:
            d[field] = bad_val
        if role == 'solver' and not is_drv:
            if field == 'missing_exe':
                raise FileNotFoundError(str(exe))
            d[field] = bad_val
        return d

    with pytest.raises(Refusal) as exc:
        LP.verify_interpreters(REPO, doc, probe_fn=bad_probe)
    assert exc.value.run_level is True
    assert 'interpreter_mismatch' in exc.value.reasons
    assert 'shipped_policy_not_buildable' in exc.value.reasons


# ----------------------------------------------------------------------------------------------------------------
# UT22 / B14: runtime import closure hook (real subprocess + negative unpinned/mutated subprocess)
# ----------------------------------------------------------------------------------------------------------------
def test_UT22_B14_runtime_import_closure_passes_on_pinned_imports_and_refuses_unpinned(tmp_path):
    doc = LP.load_pins_doc(REPO)
    hook_dir = tmp_path / 'hook'
    closure_ok = tmp_path / 'closure_ok'
    LP.write_closure_hook(hook_dir)
    env_ok = LP.deterministic_env(hook_dir=hook_dir, closure_out=closure_ok, repo_root=REPO)

    # Real subprocess importing pinned modules only (keyed_listen + frame_policy) under work/venv311
    drv = LP.resolve_driver_python(REPO)
    cmd = [
        str(drv), '-c',
        'import sys; sys.path[:0] = [%r, %r]; '
        'import keyed_listen, frame_policy, receiver_m8'
        % (str(REPO / 'scripts'), str(REPO / 'examples/dec04/scheduler')),
    ]
    # Add M1 dir so receiver_m8 is resolved under REPO
    cmd[2] = (
        'import sys; sys.path[:0] = [%r, %r, %r]; '
        'import keyed_listen, frame_policy, receiver_m8'
        % (str(REPO / 'scripts'), str(REPO / 'examples/dec04/scheduler'), str(REPO / K.M1_REL))
    )
    proc = subprocess.run(cmd, cwd=str(REPO), env=env_ok, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    reports = LP.verify_closure_dir(closure_ok, doc, REPO, allow_unpinned_wrapper=True)
    assert len(reports) == 1
    assert 'scripts/keyed_listen.py' in reports[0]['modules']
    assert 'examples/dec04/scheduler/frame_policy.py' in reports[0]['modules']

    # Synthetic isolated mini-repo with an unpinned module under scripts/
    mini = tmp_path / 'mini_closure'
    (mini / 'scripts').mkdir(parents=True)
    shutil.copy2(REPO / 'scripts/mask_method_params.py', mini / 'scripts/mask_method_params.py')
    rogue = mini / 'scripts/rogue_unpinned.py'
    rogue.write_text('X = 42\n', encoding='ascii')

    closure_bad = tmp_path / 'closure_bad'
    env_bad = LP.deterministic_env(hook_dir=hook_dir, closure_out=closure_bad, repo_root=mini)
    p2 = subprocess.run(
        [str(drv), '-c', 'import sys; sys.path.insert(0, %r); import mask_method_params, rogue_unpinned' % str(mini / 'scripts')],
        cwd=str(mini), env=env_bad, capture_output=True, text=True, check=False,
    )
    assert p2.returncode == 0, p2.stderr
    with pytest.raises(Refusal) as exc:
        LP.verify_closure_dir(closure_bad, doc, mini)
    assert 'pin_set_not_closed' in exc.value.reasons
    assert 'scripts/rogue_unpinned.py' in exc.value.detail['extra']

    # Pinned module changed on disk after subprocess ran -> pin_mismatch
    closure_mod = tmp_path / 'closure_mod'
    env_mod = LP.deterministic_env(hook_dir=hook_dir, closure_out=closure_mod, repo_root=mini)
    p3 = subprocess.run(
        [str(drv), '-c', 'import sys; sys.path.insert(0, %r); import mask_method_params' % str(mini / 'scripts')],
        cwd=str(mini), env=env_mod, capture_output=True, text=True, check=False,
    )
    assert p3.returncode == 0, p3.stderr
    (mini / 'scripts/mask_method_params.py').write_text('# altered\n', encoding='ascii')
    with pytest.raises(Refusal) as exc2:
        LP.verify_closure_dir(closure_mod, doc, mini)
    assert 'pin_mismatch' in exc2.value.reasons

    # Empty or short closure dir must refuse (B14 min_reports guard)
    empty_closure = tmp_path / 'closure_empty'
    empty_closure.mkdir()
    with pytest.raises(Refusal) as exc_empty:
        LP.verify_closure_dir(empty_closure, doc, mini, min_reports=1)
    assert 'pin_set_not_closed' in exc_empty.value.reasons
    with pytest.raises(Refusal) as exc_short:
        LP.verify_closure_dir(closure_ok, doc, REPO, allow_unpinned_wrapper=True, min_reports=4)
    assert 'pin_set_not_closed' in exc_short.value.reasons


# ----------------------------------------------------------------------------------------------------------------
# B11 and free disk space check (3.6, 7.4)
# ----------------------------------------------------------------------------------------------------------------
def test_B11_no_tracked_audio_and_guard_and_disk_check(tmp_path):
    assert LP.check_no_tracked_audio(REPO) is True

    fake_repo = tmp_path / 'repo'
    (fake_repo / 'examples/dec05/m1-capture').mkdir(parents=True)
    with pytest.raises(LS.BuildCheckFailed) as exc:
        LP.refuse_if_tracked_path(fake_repo / 'examples/dec05/m1-capture/clip.wav', fake_repo)
    assert exc.value.check == 'B11'

    with pytest.raises(LS.BuildCheckFailed) as exc2:
        LP.refuse_if_tracked_path(fake_repo / 'examples/dec05/m1-capture/kit.zip', fake_repo)
    assert exc2.value.check == 'B11'

    # Work directory outside tracked dirs is permitted
    LP.refuse_if_tracked_path(fake_repo / 'work/listen-m1-dry/clip.wav', fake_repo)

    (fake_repo / 'examples/dec05/m1-capture/rogue.wav').write_bytes(b'RIFF')
    with pytest.raises(LS.BuildCheckFailed) as exc3:
        LP.check_no_tracked_audio(fake_repo)
    assert exc3.value.check == 'B11'

    # Disk space threshold: 15 GiB
    assert LP.check_free_space(tmp_path, free_bytes_fn=lambda _p: 15 * (1024 ** 3)) == 15 * (1024 ** 3)
    with pytest.raises(Refusal) as exc4:
        LP.check_free_space(tmp_path, free_bytes_fn=lambda _p: 15 * (1024 ** 3) - 1)
    assert exc4.value.run_level is True and exc4.value.reasons == ['insufficient_disk_space']


# ----------------------------------------------------------------------------------------------------------------
# B16 amendment and ancestry order (6.9 step 1, 7.3 B16 parts a, b, d, 13.3, 17)
# ----------------------------------------------------------------------------------------------------------------
def _git_commit(repo, rel, content_bytes, msg, committer_iso):
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content_bytes)
    env = dict(os.environ)
    env['GIT_CONFIG_NOSYSTEM'] = '1'
    env['GIT_CONFIG_GLOBAL'] = os.devnull
    env['GIT_AUTHOR_DATE'] = committer_iso
    env['GIT_COMMITTER_DATE'] = committer_iso
    subprocess.run(['git', '-C', str(repo), 'add', '--', rel], check=True, env=env)
    subprocess.run(
        ['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
         '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', msg],
        check=True, env=env,
    )


def test_B16_amendment_order_and_ancestry(tmp_path):
    # Real REPO has no Amendment 1 -> vacuous message
    st_real = LP.check_b16_start(REPO)
    assert st_real.has_amendment is False
    assert st_real.message == 'no amendment: the values of 13.3 stand'
    assert LP.check_b16_render_log(st_real, []) is True

    base_spec = LISTEN_SPEC.read_text(encoding='utf-8')
    assert '## 17. Amendments\n\nNone.' in base_spec
    amend1 = (
        '\nAmendment 1 of section 17, dated 2026-12-09: pilot answers ok; '
        'no registered excerpt has been rendered; listen-manifest.json has not been committed.\n'
    )
    amend2 = (
        '\nAmendment 2 of section 17, dated 2026-12-09: second amendment.\n'
    )
    spec_a1 = base_spec.replace('## 17. Amendments\n\nNone.', '## 17. Amendments\n' + amend1, 1)
    spec_a12 = base_spec.replace('## 17. Amendments\n\nNone.', '## 17. Amendments\n' + amend1 + amend2, 1)

    # 1. Valid order: pilot answers -> Amendment 1 -> listen-manifest.json -> render_log later
    r_ok = tmp_path / 'r_ok'
    r_ok.mkdir()
    subprocess.run(['git', '-C', str(r_ok), 'init', '-q'], check=True)
    _git_commit(r_ok, K.SPEC_REL, base_spec.encode('utf-8'), 'init spec', '2026-12-08T10:00:00Z')
    _git_commit(r_ok, LP.PILOT_ANSWERS_REL, b'trial,sitting,answer,saved_utc,note\n', 'pilot answers', '2026-12-08T11:00:00Z')
    _git_commit(r_ok, K.SPEC_REL, spec_a1.encode('utf-8'), 'amendment 1', '2026-12-08T12:00:00Z')
    _git_commit(r_ok, LP.DEFAULT_LISTEN_MANIFEST_REL, b'{}\n', 'listen manifest', '2026-12-08T13:00:00Z')
    st_ok = LP.check_b16_start(r_ok)
    assert st_ok.has_amendment is True
    assert LP.check_b16_render_log(st_ok, ['2026-12-08T14:00:00Z']) is True

    # Failure 1: render_log timestamp <= Amendment 1 committer time (part b)
    with pytest.raises(LS.BuildCheckFailed) as exc_b:
        LP.check_b16_render_log(st_ok, ['2026-12-08T12:00:00Z'])
    assert exc_b.value.check == 'B16'

    # Failure 2: more than one amendment paragraph in section 17 (part a)
    _git_commit(r_ok, K.SPEC_REL, spec_a12.encode('utf-8'), 'amendment 2', '2026-12-08T15:00:00Z')
    with pytest.raises(LS.BuildCheckFailed) as exc_two:
        LP.check_b16_start(r_ok)
    assert exc_two.value.check == 'B16'

    # Failure 3: listen-manifest.json committed BEFORE Amendment 1 (part d)
    r_early_lm = tmp_path / 'r_early_lm'
    r_early_lm.mkdir()
    subprocess.run(['git', '-C', str(r_early_lm), 'init', '-q'], check=True)
    _git_commit(r_early_lm, K.SPEC_REL, base_spec.encode('utf-8'), 'init', '2026-12-08T10:00:00Z')
    _git_commit(r_early_lm, LP.PILOT_ANSWERS_REL, b'trial\n', 'pilot', '2026-12-08T11:00:00Z')
    _git_commit(r_early_lm, LP.DEFAULT_LISTEN_MANIFEST_REL, b'{}\n', 'early lm', '2026-12-08T11:30:00Z')
    _git_commit(r_early_lm, K.SPEC_REL, spec_a1.encode('utf-8'), 'amend 1', '2026-12-08T12:00:00Z')
    with pytest.raises(LS.BuildCheckFailed) as exc_lm:
        LP.check_b16_start(r_early_lm)
    assert exc_lm.value.check == 'B16'

    # Failure 4: pilot answers missing or added AFTER Amendment 1 (part d)
    r_late_p = tmp_path / 'r_late_p'
    r_late_p.mkdir()
    subprocess.run(['git', '-C', str(r_late_p), 'init', '-q'], check=True)
    _git_commit(r_late_p, K.SPEC_REL, base_spec.encode('utf-8'), 'init', '2026-12-08T10:00:00Z')
    _git_commit(r_late_p, K.SPEC_REL, spec_a1.encode('utf-8'), 'amend 1', '2026-12-08T12:00:00Z')
    _git_commit(r_late_p, LP.PILOT_ANSWERS_REL, b'trial\n', 'late pilot', '2026-12-08T12:30:00Z')
    _git_commit(r_late_p, LP.DEFAULT_LISTEN_MANIFEST_REL, b'{}\n', 'lm', '2026-12-08T13:00:00Z')
    with pytest.raises(LS.BuildCheckFailed) as exc_pilot:
        LP.check_b16_start(r_late_p)
    assert exc_pilot.value.check == 'B16'

    # Failure 5: listen-manifest.json committed in the SAME commit as Amendment 1 (lm_sha == amend_sha, part d)
    r_same_lm = tmp_path / 'r_same_lm'
    r_same_lm.mkdir()
    subprocess.run(['git', '-C', str(r_same_lm), 'init', '-q'], check=True)
    _git_commit(r_same_lm, K.SPEC_REL, base_spec.encode('utf-8'), 'init', '2026-12-08T10:00:00Z')
    _git_commit(r_same_lm, LP.PILOT_ANSWERS_REL, b'trial\n', 'pilot', '2026-12-08T11:00:00Z')
    (r_same_lm / K.SPEC_REL).write_bytes(spec_a1.encode('utf-8'))
    lm_same_p = r_same_lm / LP.DEFAULT_LISTEN_MANIFEST_REL
    lm_same_p.parent.mkdir(parents=True, exist_ok=True)
    lm_same_p.write_bytes(b'{}\n')
    env_same = dict(os.environ)
    env_same['GIT_CONFIG_NOSYSTEM'] = '1'
    env_same['GIT_CONFIG_GLOBAL'] = os.devnull
    env_same['GIT_AUTHOR_DATE'] = '2026-12-08T12:00:00Z'
    env_same['GIT_COMMITTER_DATE'] = '2026-12-08T12:00:00Z'
    subprocess.run(
        ['git', '-C', str(r_same_lm), 'add', '--', K.SPEC_REL, LP.DEFAULT_LISTEN_MANIFEST_REL],
        check=True, env=env_same,
    )
    subprocess.run(
        ['git', '-C', str(r_same_lm), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
         '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', 'amend 1 + lm together'],
        check=True, env=env_same,
    )
    with pytest.raises(LS.BuildCheckFailed) as exc_same:
        LP.check_b16_start(r_same_lm)
    assert exc_same.value.check == 'B16'
