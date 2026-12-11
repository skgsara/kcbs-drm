"""Step 8c, phase kit, part 2: custody B16(a)-(d) & B17, UT17 anti-leak, answers-exist guard,
UT24 attempt 2/3 governance, follow_up_reason / gate-DISCARD owner_decision, Attempt-1 exclusions,
and Attempt 2 panel 5.3 / SALT.

No registered data, no network, no tracked audio files.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S8  # noqa: E402

import listen_session as LSN  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import listen_constants as K  # noqa: E402
from m1lib import listen_groups as G  # noqa: E402
from m1lib import listen_kit as LK  # noqa: E402
from m1lib import listen_panel as LPN  # noqa: E402
from m1lib import listen_pins as LP  # noqa: E402
from m1lib import listen_render as LR  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

REPO = S8.REPO


def _ok_probe(exe, _packages):
    doc = json.loads((REPO / LP.PINS_JSON_REL).read_text(encoding='ascii'))['interpreters']
    if '311' in str(exe) or 'venv311' in str(exe):
        return dict(doc['driver_and_decoder_side'])
    return dict(doc['solver_chain'])


def _det_decoder(frames, keep):
    n = len(frames) * K.SAMPLES_PER_SLOT
    t = np.arange(n, dtype=np.float64)
    base = np.rint(3000.0 * np.sin(2.0 * np.pi * t / 32.0)).astype(np.int16)
    mask_s = np.repeat(keep, K.SAMPLES_PER_SLOT)
    return np.where(mask_s, base, (base // 4)).astype(np.int16)


def _det_estimator(counters, du3, present, c_origin, base_c, total_groups):
    n = int(total_groups) * K.SAMPLES_PER_GROUP
    t = np.arange(n, dtype=np.float64) + float(base_c - c_origin) * K.SAMPLES_PER_GROUP
    return np.rint(1000.0 * np.sin(2.0 * np.pi * t / 47.0)).astype(np.int16)


def _det_solver(_up, _bundle, _hdir):
    return {'lsf': {}, 'pitch': {}, 'gain': {}}


def _stub_panel_fn(_repo_root, which):
    t = np.arange(K.SAMPLES_PER_EXCERPT, dtype=np.float64)
    rows = []
    if which == 'attempt2':
        tbl = LPN.PANEL_ATTEMPT2
    elif which == 'pilot':
        tbl = LPN.PANEL_PILOT
    else:
        tbl = LPN.PANEL_REGISTERED
    for entry in tbl:
        idx = int(entry[0])
        wid = entry[1]
        src = entry[2]
        sg = int(entry[3])
        heard = bool(entry[4]) if which == 'attempt2' else False
        amp = 2500.0 + 50.0 * idx
        ref = np.rint(amp * np.sin(2.0 * np.pi * (idx + 3) * t / 480.0)).astype(np.int16)
        sdev = np.rint((0.8 * amp) * np.sin(2.0 * np.pi * (idx + 3) * t / 480.0)).astype(np.int16)
        floor_r = np.rint((0.4 * amp) * np.sin(2.0 * np.pi * (idx + 5) * t / 480.0)).astype(np.int16)
        row = {
            'id': wid, 'index': idx, 'source': src, 'start_group': sg,
            'source_sha256': '%064x' % (idx + 1), 'q_r': LPN.Q_R,
            'heard_before': heard,
            'ref': ref, 'sdev': sdev, 'floor_r': floor_r,
        }
        if which == 'pilot':
            row['floor_sdev'] = np.rint((0.35 * amp) * np.sin(2.0 * np.pi * (idx + 7) * t / 480.0)).astype(np.int16)
        rows.append(row)
    return rows


def _git_commit_paths(repo, paths, msg, iso_ts):
    env = dict(os.environ)
    env['GIT_CONFIG_NOSYSTEM'] = '1'
    env['GIT_CONFIG_GLOBAL'] = os.devnull
    env['GIT_AUTHOR_DATE'] = iso_ts
    env['GIT_COMMITTER_DATE'] = iso_ts
    subprocess.run(['git', '-C', str(repo), 'add', '--'] + list(paths), check=True, env=env)
    subprocess.run(
        ['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
         '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', msg],
        check=True, env=env,
    )


def _setup_night_repo(root_dir, tiles_per_prog=12, *, with_amendment=False, untracked_listen=None):
    LR._ensure_sys_paths(REPO)
    import receiver_m8  # noqa: F401
    wins = max(1, (tiles_per_prog * 25 + 249) // 250)
    start0, start1 = '2026-12-06T18:00:00Z', '2026-12-06T19:00:00Z'
    c0, _ = S8.counter_span(start0, wins)
    c1, _ = S8.counter_span(start1, wins)
    gs0 = S8.programme_groups(c0, wins, S8.tiles_n(tiles_per_prog, n_s2=2, a1=2))
    gs1 = S8.programme_groups(c1, wins, S8.tiles_n(tiles_per_prog, n_s2=2, a1=2))
    if untracked_listen is None:
        untracked_listen = with_amendment
    night = S8.Night(
        root_dir,
        {'b1': {6140: dict(gs=gs0 + gs1, programmes=[
            S8.programme_entry(start0, wins, 30.0, 'music-TCX-heavy'),
            S8.programme_entry(start1, wins, 25.0, 'music-HQ-heavy'),
        ])}},
        untracked_listen=untracked_listen,
    )

    # Copy pinned files so verify_all_pins + closure work standalone inside temp repo
    doc_pins = json.loads((REPO / LP.PINS_JSON_REL).read_text(encoding='ascii'))
    copied = [LP.PINS_JSON_REL, LP.WRAPPER_REL]
    for row in doc_pins['pins']:
        dst = night.repo / row['file']
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / row['file'], dst)
        copied.append(row['file'])
    (night.repo / LP.PINS_JSON_REL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / LP.PINS_JSON_REL, night.repo / LP.PINS_JSON_REL)
    (night.repo / LP.WRAPPER_REL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / LP.WRAPPER_REL, night.repo / LP.WRAPPER_REL)
    c_src = REPO / doc_pins['evs_c_tree']['root']
    c_dst = night.repo / doc_pins['evs_c_tree']['root']
    for p in c_src.rglob('*'):
        if p.is_file():
            dp = c_dst / p.relative_to(c_src)
            if not dp.exists():
                dp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dp)
    _git_commit_paths(night.repo, copied, 'pins', '2026-12-08T16:30:00Z')

    if with_amendment:
        pilot_p = night.repo / LP.PILOT_ANSWERS_REL
        pilot_p.parent.mkdir(parents=True, exist_ok=True)
        pilot_p.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')
        _git_commit_paths(night.repo, [LP.PILOT_ANSWERS_REL], 'pilot answers', '2026-12-08T17:00:00Z')

        spec_txt = (night.repo / K.SPEC_REL).read_text(encoding='utf-8')
        amend1 = (
            '\nAmendment 1 of section 17, dated 2026-12-09: pilot answers ok; '
            'no registered excerpt has been rendered; listen-manifest.json has not been committed.\n'
        )
        (night.repo / K.SPEC_REL).write_text(
            spec_txt.replace('## 17. Amendments\n\nNone.', '## 17. Amendments\n' + amend1, 1),
            encoding='utf-8',
        )
        _git_commit_paths(night.repo, [K.SPEC_REL], 'amendment 1', '2026-12-08T18:00:00Z')
        _git_commit_paths(
            night.repo, [str(night.listen_path.relative_to(night.repo))],
            'listen manifest', '2026-12-08T18:30:00Z',
        )

    extra_allow = set(LP.loaded_repo_modules(night.repo))
    return night, extra_allow


def _run_render_and_commit(night, extra_allow, work_dir, custody_path, *,
                           attempt=1, session_name='m1', prior_selection=None,
                           iso_render='2026-12-08T19:00:00Z', iso_commit='2026-12-08T19:05:00Z',
                           commit_custody=True):
    lines = []
    argv = [
        'render', '--out-root', str(night.out), '--work', str(work_dir),
        '--repo-root', str(night.repo), '--custody', str(custody_path),
        '--session', session_name, '--attempt', str(attempt),
        '--allow-unpinned-wrapper',
        '--driver-python', str(REPO / LP.DRIVER_PY_REL),
        '--solver-python', str(REPO / LP.SOLVER_PY_REL),
    ]
    if prior_selection is not None:
        argv += ['--prior-selection', str(prior_selection)]
    rc = LSN.main(
        argv, out=lines.append, probe_fn=_ok_probe, utc_now=lambda: iso_render,
        solver_runner=_det_solver, decoder_fn=_det_decoder, estimator_fn=_det_estimator,
        extra_closure_allowed=extra_allow, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    if rc == K.EXIT_OK and commit_custody:
        rel = str(Path(custody_path).resolve().relative_to(night.repo.resolve()))
        _git_commit_paths(night.repo, [rel], 'commit custody', iso_commit)
    return rc, lines


# ----------------------------------------------------------------------------------------------------------------
# Attempt 3 refusal & answers-already-exist guard (UT24, 9.6 step 9, 9.7 item 3)
# ----------------------------------------------------------------------------------------------------------------
def test_UT24_attempt3_refused_and_answers_exist_guards(tmp_path):
    for bad in (0, 3, 4, -1, 'invalid'):
        with pytest.raises(Refusal) as e:
            LK.validate_attempt(bad)
        assert e.value.reasons == ['attempt_limit_exceeded']

    night, extra_allow = _setup_night_repo(tmp_path / 'repo_a3', tiles_per_prog=12)
    cust = night.repo / K.CUSTODY_REL

    # CLI select/render/kit --attempt 3 refuse cleanly (exit 2) and write nothing
    for argv in (
        ['select', '--out-root', str(night.out), '--work', str(tmp_path / 'w3s'),
         '--repo-root', str(night.repo), '--custody', str(cust), '--attempt', '3'],
        ['render', '--out-root', str(night.out), '--work', str(tmp_path / 'w3r'),
         '--repo-root', str(night.repo), '--custody', str(cust), '--attempt', '3',
         '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        ['kit', '--work', str(tmp_path / 'w3k'), '--repo-root', str(night.repo),
         '--custody', str(cust), '--attempt', '3', '--skip-b9'],
    ):
        lines = []
        rc = LSN.main(argv, out=lines.append, probe_fn=_ok_probe)
        assert rc == K.EXIT_REFUSAL
        assert any('attempt_limit_exceeded' in ln for ln in lines)
        assert 'nothing is written for the owner' in lines

    # Render successfully at attempt 1 and commit custody.json
    w1 = tmp_path / 'w1'
    rc, lines = _run_render_and_commit(night, extra_allow, w1, cust)
    assert rc == K.EXIT_OK, '\n'.join(lines)

    # Untracked answers-m1.csv on disk blocks kit rebuild AND select/render
    ans_p = night.repo / LK.DEFAULT_ANSWERS_DIR_REL / 'answers-m1.csv'
    ans_p.parent.mkdir(parents=True, exist_ok=True)
    ans_p.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')

    lines_k = []
    rc_k = LSN.main(
        ['kit', '--work', str(w1), '--repo-root', str(night.repo), '--custody', str(cust),
         '--out-root', str(night.out), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_k.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        estimator_fn=_det_estimator, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_k == K.EXIT_REFUSAL
    assert any('answers_already_exist' in ln for ln in lines_k)
    assert not (w1 / 'kit').exists()

    # Commit answers-m1.csv then remove working copy -> still blocked via HEAD!
    _git_commit_paths(night.repo, [str(ans_p.relative_to(night.repo))], 'answers m1', '2026-12-08T19:10:00Z')
    ans_p.unlink()
    with pytest.raises(Refusal) as e_ans:
        LK.check_no_answers_exist(night.repo, 'm1', attempt=1)
    assert e_ans.value.reasons == ['answers_already_exist']

    # Attempt 2 also blocked if answers-m1-attempt2.csv exists
    ans2_p = night.repo / LK.DEFAULT_ANSWERS_DIR_REL / 'answers-m1-attempt2.csv'
    ans2_p.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')
    with pytest.raises(Refusal) as e_ans2:
        LK.check_no_answers_exist(night.repo, 'm1', attempt=2)
    assert e_ans2.value.reasons == ['answers_already_exist']
    ans2_p.unlink()

    # Pilot answers guard blocks pilot kit rebuild
    pil_ans = night.repo / LP.PILOT_ANSWERS_REL
    pil_ans.parent.mkdir(parents=True, exist_ok=True)
    pil_ans.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')
    rc_pil = LSN.main(
        ['kit', '--pilot', '--work', str(tmp_path / 'wpil'), '--repo-root', str(night.repo)],
        out=lines_k.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
    )
    assert rc_pil == K.EXIT_REFUSAL and not (tmp_path / 'wpil' / 'kit').exists()


# ----------------------------------------------------------------------------------------------------------------
# UT17 & B16(a)-(d) & B17 custody / anti-leak enforcement for phase kit
# ----------------------------------------------------------------------------------------------------------------
def test_UT17_B16_B17_kit_custody_and_anti_leak_gates(tmp_path):
    night, extra_allow = _setup_night_repo(tmp_path / 'repo_b16', tiles_per_prog=12, with_amendment=True)
    cust = night.repo / K.CUSTODY_REL
    work = tmp_path / 'w_b16'

    rc, lines = _run_render_and_commit(
        night, extra_allow, work, cust,
        iso_render='2026-12-08T19:00:00Z', iso_commit='2026-12-08T19:05:00Z',
    )
    assert rc == K.EXIT_OK, '\n'.join(lines)

    # B16 sanity: valid state passes check_b16_kit_custody
    info = LK.check_b16_kit_custody(night.repo, work, cust)
    assert info['b16'].has_amendment

    # 1. UT17: forbidden arm/ref hash keys in committed custody.json -> B17
    orig_cust_bytes = cust.read_bytes()
    for bad_k in ('c_sha256', 'ref_sha256'):
        bad_cust = json.loads(orig_cust_bytes.decode('ascii'))
        bad_cust[bad_k] = 'f' * 64
        cust.write_bytes(contract.dumps_json(bad_cust).encode('ascii'))
        _git_commit_paths(night.repo, [K.CUSTODY_REL], 'bad hash %s in custody' % bad_k, '2026-12-08T19:06:00Z')
        with pytest.raises(LS.BuildCheckFailed) as e_arm:
            LK.check_b16_kit_custody(night.repo, work, cust)
        assert e_arm.value.check == 'B17'

    # Restore clean custody
    cust.write_bytes(orig_cust_bytes)
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'restore custody', '2026-12-08T19:07:00Z')

    # 2. B16: uncommitted modification to custody.json -> B16
    cust.write_bytes(contract.dumps_json(dict(json.loads(orig_cust_bytes.decode('ascii')), note='dirty')).encode('ascii'))
    with pytest.raises(LS.BuildCheckFailed) as e_dirty:
        LK.check_b16_kit_custody(night.repo, work, cust)
    assert e_dirty.value.check == 'B16'
    cust.write_bytes(orig_cust_bytes)

    # 3. B16: tampering work/_internal/selection.json -> sha256 mismatch with custody.json -> B16
    sel_p = work / '_internal' / 'selection.json'
    orig_sel_bytes = sel_p.read_bytes()
    sel_doc = json.loads(orig_sel_bytes.decode('ascii'))
    sel_doc['n_best'] = 999
    sel_p.write_bytes(contract.dumps_json(sel_doc).encode('ascii'))
    with pytest.raises(LS.BuildCheckFailed) as e_sel:
        LK.check_b16_kit_custody(night.repo, work, cust)
    assert e_sel.value.check == 'B16'
    sel_p.write_bytes(orig_sel_bytes)

    # 4. B16: editing spec after custody -> spec_sha256 mismatch -> B16
    spec_p = night.repo / K.SPEC_REL
    orig_spec = spec_p.read_bytes()
    spec_p.write_bytes(orig_spec + b'\n')
    _git_commit_paths(night.repo, [K.SPEC_REL], 'bump spec', '2026-12-08T19:08:00Z')
    with pytest.raises(LS.BuildCheckFailed) as e_spec:
        LK.check_b16_kit_custody(night.repo, work, cust)
    assert e_spec.value.check == 'B16'
    spec_p.write_bytes(orig_spec)
    _git_commit_paths(night.repo, [K.SPEC_REL], 'restore spec', '2026-12-08T19:09:00Z')

    # 5. UT17: committed results/listen/key.json or selection.json in HEAD refuses kit with B17
    unsealed_k = night.repo / K.M1_REL / 'results' / 'listen' / 'key.json'
    unsealed_k.write_text('{"secret": 1}\n', encoding='ascii')
    _git_commit_paths(night.repo, [str(unsealed_k.relative_to(night.repo))], 'leak key', '2026-12-08T19:10:00Z')
    lines_leak = []
    rc_leak = LSN.main(
        ['kit', '--work', str(work), '--repo-root', str(night.repo), '--custody', str(cust),
         '--out-root', str(night.out), '--skip-b9', '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_leak.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_leak == K.EXIT_REFUSAL and any('B17' in ln for ln in lines_leak)
    assert not (work / 'kit').exists()

    # Remove leaked key from git before checking B16(c) ordering
    S8.git(night.repo, 'rm', '-q', '--', str(unsealed_k.relative_to(night.repo)))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'remove leaked key', '2026-12-08T19:11:00Z')

    # 6. B16 part (c): custody.json ADDED before Amendment 1, updated after Amendment 1 (B16(d) passes) -> add_commit refused
    night_bad_c, _ = _setup_night_repo(
        tmp_path / 'repo_b16c', tiles_per_prog=12, with_amendment=False, untracked_listen=True,
    )
    cust_c = night_bad_c.repo / K.CUSTODY_REL
    cust_c.parent.mkdir(parents=True, exist_ok=True)
    cust_c.write_bytes(contract.dumps_json({
        'spec_sha256': '0' * 64,
        'selection_sha256': '0' * 64,
        'render_log_sha256': '0' * 64,
    }).encode('ascii'))
    _git_commit_paths(night_bad_c.repo, [K.CUSTODY_REL], 'custody added before amendment 1', '2026-12-08T17:00:00Z')

    pil_p = night_bad_c.repo / LP.PILOT_ANSWERS_REL
    pil_p.parent.mkdir(parents=True, exist_ok=True)
    pil_p.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')
    _git_commit_paths(night_bad_c.repo, [LP.PILOT_ANSWERS_REL], 'pilot answers', '2026-12-08T17:10:00Z')
    sp_txt = (night_bad_c.repo / K.SPEC_REL).read_text(encoding='utf-8')
    amend1_late = (
        '\nAmendment 1 of section 17, dated 2026-12-09: pilot answers ok; '
        'no registered excerpt has been rendered; listen-manifest.json has not been committed.\n'
    )
    (night_bad_c.repo / K.SPEC_REL).write_text(
        sp_txt.replace('## 17. Amendments\n\nNone.', '## 17. Amendments\n' + amend1_late, 1),
        encoding='utf-8',
    )
    _git_commit_paths(night_bad_c.repo, [K.SPEC_REL], 'amendment 1', '2026-12-08T18:00:00Z')
    _git_commit_paths(
        night_bad_c.repo, [str(night_bad_c.listen_path.relative_to(night_bad_c.repo))],
        'listen manifest', '2026-12-08T18:30:00Z',
    )
    w_c = tmp_path / 'w_b16c'
    (w_c / '_internal').mkdir(parents=True, exist_ok=True)
    post_spec_sha = contract.sha256_file(night_bad_c.repo / K.SPEC_REL)
    sel_c = contract.dumps_json({'spec_sha256': post_spec_sha, 'excerpts': []}).encode('ascii')
    rlog_c = contract.dumps_json(['2026-12-08T19:00:00Z']).encode('ascii')
    (w_c / '_internal' / 'selection.json').write_bytes(sel_c)
    (w_c / '_internal' / 'render_log.json').write_bytes(rlog_c)
    cust_c.write_bytes(contract.dumps_json({
        'spec_sha256': post_spec_sha,
        'selection_sha256': contract.sha256_bytes(sel_c),
        'render_log_sha256': contract.sha256_bytes(rlog_c),
    }).encode('ascii'))
    _git_commit_paths(night_bad_c.repo, [K.CUSTODY_REL], 'custody updated after amendment 1', '2026-12-08T19:05:00Z')
    with pytest.raises(LS.BuildCheckFailed) as e_ord:
        LK.check_b16_kit_custody(night_bad_c.repo, w_c, cust_c)
    assert e_ord.value.check == 'B16'
    assert 'B16 part c' in e_ord.value.detail['what']
    assert e_ord.value.detail.get('which') == 'add_commit'

    # 7. B16 part (c): Amendment 1 and custody.json added in the SAME commit (B16(d) passes) -> refused
    night_same_c, _ = _setup_night_repo(
        tmp_path / 'repo_b16same', tiles_per_prog=12, with_amendment=False, untracked_listen=True,
    )
    pil_s = night_same_c.repo / LP.PILOT_ANSWERS_REL
    pil_s.parent.mkdir(parents=True, exist_ok=True)
    pil_s.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')
    _git_commit_paths(night_same_c.repo, [LP.PILOT_ANSWERS_REL], 'pilot answers', '2026-12-08T17:00:00Z')
    sp_same = (night_same_c.repo / K.SPEC_REL).read_text(encoding='utf-8')
    (night_same_c.repo / K.SPEC_REL).write_text(
        sp_same.replace('## 17. Amendments\n\nNone.', '## 17. Amendments\n' + amend1_late, 1),
        encoding='utf-8',
    )
    new_spec_sha = contract.sha256_file(night_same_c.repo / K.SPEC_REL)
    cust_same = night_same_c.repo / K.CUSTODY_REL
    cust_same.parent.mkdir(parents=True, exist_ok=True)
    w_same = tmp_path / 'w_same'
    (w_same / '_internal').mkdir(parents=True, exist_ok=True)
    sel_same = contract.dumps_json({'spec_sha256': new_spec_sha, 'excerpts': []}).encode('ascii')
    rlog_same = contract.dumps_json(['2026-12-08T19:00:00Z']).encode('ascii')
    (w_same / '_internal' / 'selection.json').write_bytes(sel_same)
    (w_same / '_internal' / 'render_log.json').write_bytes(rlog_same)
    cust_same.write_bytes(contract.dumps_json({
        'spec_sha256': new_spec_sha,
        'selection_sha256': contract.sha256_bytes(sel_same),
        'render_log_sha256': contract.sha256_bytes(rlog_same),
    }).encode('ascii'))
    _git_commit_paths(
        night_same_c.repo, [K.SPEC_REL, K.CUSTODY_REL], 'amendment 1 and custody together', '2026-12-08T18:00:00Z',
    )
    _git_commit_paths(
        night_same_c.repo, [str(night_same_c.listen_path.relative_to(night_same_c.repo))],
        'listen manifest after amendment', '2026-12-08T18:30:00Z',
    )
    with pytest.raises(LS.BuildCheckFailed) as e_same:
        LK.check_b16_kit_custody(night_same_c.repo, w_same, cust_same)
    assert e_same.value.check == 'B16'
    assert 'B16 part c' in e_same.value.detail['what']


# ----------------------------------------------------------------------------------------------------------------
# Attempt-1 exclusion math (exact + MIN_SEP around chosen/replaced_c0 only)
# ----------------------------------------------------------------------------------------------------------------
def test_UT24_attempt1_exclusions_exact_and_min_sep_boundaries():
    start = '2026-12-06T18:00:00Z'
    c_lo, _ = S8.counter_span(start, 1)
    # 120 contiguous S1-hi TCX groups -> every c0 in [c_lo, c_lo + 120 - K.WG] is an eligible window
    gs = [S8.grp(c_lo + i, 'S1', 'hi', S8.modes60(S8.TCX)) for i in range(120)]
    table = S8.table_of(gs)
    adm = np.array([g['counter'] for g in gs], dtype=np.int64)
    ref = LS.BlockRef(table, int(table.counters[0]), int(table.counters[-1]), adm)
    prog_meta = S8.programme_entry(start, 1, 30.0, 'music-TCX-heavy')

    # Synthetic Attempt-1 selection.json: chosen at +30, replaced_c0 at +5, pool at +80
    prior_doc = {
        'programmes': [{
            'index': 0, 'block_id': 'b1', 'frequency_khz': 6140, 'start_utc': start,
            'pool': [{'c0': c_lo + 80}],
        }],
        'excerpts': [{
            'id': 'e01', 'programme': 0, 'block_id': 'b1', 'frequency_khz': 6140, 'start_utc': start,
            'c0': c_lo + 30, 'replaced_c0': c_lo + 5,
        }],
    }
    excl = LK.extract_attempt1_exclusions(prior_doc)
    key = ('b1', 6140, start)
    assert excl[key]['exact'] == {c_lo + 30, c_lo + 5, c_lo + 80}
    assert excl[key]['chosen'] == {c_lo + 30, c_lo + 5}

    p_unfiltered = LS.programme_from_table('b1', 6140, prog_meta, ref)
    p_filtered = LS.programme_from_table(
        'b1', 6140, prog_meta, ref,
        exclude_exact=excl[key]['exact'], exclude_chosen=excl[key]['chosen'],
    )
    elig_all = [int(w.c0) for w in G.eligible_windows(table, p_unfiltered.c_lo, p_unfiltered.c_hi)]
    expected_elig = [
        c for c in elig_all
        if c not in {c_lo + 30, c_lo + 5, c_lo + 80}
        and abs(c - (c_lo + 30)) >= K.MIN_SEP
        and abs(c - (c_lo + 5)) >= K.MIN_SEP
    ]
    assert p_filtered.n_eligible == len(expected_elig)
    # Pool window at c_lo + 80 is excluded ONLY at exact c0; c_lo + 59 and c_lo + 61 remain eligible
    p_pool_only = LS.programme_from_table('b1', 6140, prog_meta, ref, exclude_exact={c_lo + 60}, exclude_chosen=set())
    assert p_pool_only.n_eligible == len(elig_all) - 1
    p_chosen_only = LS.programme_from_table('b1', 6140, prog_meta, ref, exclude_exact=set(), exclude_chosen={c_lo + 40})
    kept_chosen_only = [
        c for c in elig_all if abs(c - (c_lo + 40)) >= K.MIN_SEP
    ]
    assert p_chosen_only.n_eligible == len(kept_chosen_only)
    assert all(abs(int(w.c0) - (c_lo + 40)) >= K.MIN_SEP for w in p_chosen_only.L)


# ----------------------------------------------------------------------------------------------------------------
# Full Attempt 1 -> Attempt 2 governance, gate-DISCARD owner decision, Panel 5.3, different SALT
# ----------------------------------------------------------------------------------------------------------------
def test_UT24_attempt2_end_to_end_custody_exclusions_and_panel53(tmp_path):
    # 20 tiles per programme across 2 programmes -> 40 selectable windows so Attempt 1 AND Attempt 2 each get 20
    night, extra_allow = _setup_night_repo(tmp_path / 'repo_a2', tiles_per_prog=20)
    cust = night.repo / K.CUSTODY_REL
    w1 = tmp_path / 'w_att1'

    # 1. Attempt 1 render + commit custody + kit
    rc1, lines1 = _run_render_and_commit(night, extra_allow, w1, cust, iso_render='2026-12-08T19:00:00Z',
                                         iso_commit='2026-12-08T19:05:00Z')
    assert rc1 == K.EXIT_OK, '\n'.join(lines1)
    rc1_k = LSN.main(
        ['kit', '--work', str(w1), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines1.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        estimator_fn=_det_estimator, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc1_k == K.EXIT_OK, '\n'.join(lines1)
    key1 = json.loads((w1 / '_internal' / 'key.json').read_text(encoding='ascii'))
    sel1_path = w1 / '_internal' / 'selection.json'
    sel1_doc = json.loads(sel1_path.read_text(encoding='ascii'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'commit attempt 1 kit custody', '2026-12-08T19:06:00Z')

    # 2. Attempt 2 without follow_up_reason -> refused cleanly
    w2 = tmp_path / 'w_att2'
    rc_no_why, l_no_why = _run_render_and_commit(
        night, extra_allow, w2, cust, attempt=2, prior_selection=sel1_path, commit_custody=False,
    )
    assert rc_no_why == K.EXIT_REFUSAL
    assert any('missing_follow_up_reason' in ln for ln in l_no_why)

    # 3. Attempt 2 with gate-DISCARD missing explicit owner_decision -> refused
    c_doc = json.loads(cust.read_text(encoding='ascii'))
    c_doc.update({
        'follow_up_reason': 'validity G1 failed in attempt 1',
        'prior_status': 'DISCARD',
        'failed_validity_gate': True,
        'discard_reason': 'G1 below threshold',
    })
    cust.write_bytes(contract.dumps_json(c_doc).encode('ascii'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'follow up gate discard missing owner', '2026-12-08T19:07:00Z')
    rc_no_own, l_no_own = _run_render_and_commit(
        night, extra_allow, w2, cust, attempt=2, prior_selection=sel1_path, commit_custody=False,
    )
    assert rc_no_own == K.EXIT_REFUSAL
    assert any('missing_owner_decision_for_gate_discard' in ln for ln in l_no_own)

    # 4. Commit explicit owner_decision; missing --prior-selection still refused
    c_doc['follow_up_owner_decision'] = 'Owner approved Attempt 2 re-build on 2026-12-09'
    cust.write_bytes(contract.dumps_json(c_doc).encode('ascii'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'follow up owner approved', '2026-12-08T19:08:00Z')
    rc_no_ps, l_no_ps = _run_render_and_commit(
        night, extra_allow, w2, cust, attempt=2, prior_selection=None, commit_custody=False,
    )
    assert rc_no_ps == K.EXIT_REFUSAL and any('prior_selection_missing' in ln for ln in l_no_ps)

    # 5. Tampered --prior-selection sha256 -> B16
    bad_sel1 = tmp_path / 'bad_sel1.json'
    bad_sel1.write_text(sel1_path.read_text(encoding='ascii') + ' ', encoding='ascii')
    rc_bad_ps, l_bad_ps = _run_render_and_commit(
        night, extra_allow, w2, cust, attempt=2, prior_selection=bad_sel1, commit_custody=False,
    )
    assert rc_bad_ps == K.EXIT_REFUSAL and any('B16' in ln for ln in l_bad_ps)

    # 5b. kit --attempt 2 refuses when custody.json is still Attempt 1
    rc_mism, l_mism = [], []
    rc_m = LSN.main(
        ['kit', '--work', str(w1), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--attempt', '2', '--skip-b9', '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=l_mism.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_m == K.EXIT_REFUSAL and any('B16' in ln for ln in l_mism)

    # 5c. Attempt 1's answers-m1.csv committed in HEAD does NOT block Attempt 2, while key.json under DISCARD -> B17
    ans1_p = night.repo / LK.DEFAULT_ANSWERS_DIR_REL / 'answers-m1.csv'
    ans1_p.parent.mkdir(parents=True, exist_ok=True)
    ans1_p.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')
    _git_commit_paths(night.repo, [str(ans1_p.relative_to(night.repo))], 'attempt 1 answers committed', '2026-12-08T19:09:00Z')

    # Check prior_status == 'DISCARD' refuses Attempt-1 key.json in HEAD (B17)
    unsealed_k1 = night.repo / LK.DEFAULT_ANSWERS_DIR_REL / 'key.json'
    unsealed_k1.write_text('{"attempt": 1}\n', encoding='ascii')
    _git_commit_paths(night.repo, [str(unsealed_k1.relative_to(night.repo))], 'attempt 1 key leaked', '2026-12-08T19:09:30Z')
    rc_dis_leak, l_dis_leak = _run_render_and_commit(
        night, extra_allow, w2, cust, attempt=2, prior_selection=sel1_path, commit_custody=False,
    )
    assert rc_dis_leak == K.EXIT_REFUSAL and any('B17' in ln for ln in l_dis_leak)

    # Remove leaked key.json before valid Attempt-2 render
    S8.git(night.repo, 'rm', '-q', '--', str(unsealed_k1.relative_to(night.repo)))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'remove leaked attempt1 key', '2026-12-08T19:09:45Z')

    # 6. Full valid Attempt 2 render -> preserves provenance, clears stale kit fields, excludes Attempt-1 windows
    rc2, lines2 = _run_render_and_commit(
        night, extra_allow, w2, cust, attempt=2, prior_selection=sel1_path,
        iso_render='2026-12-08T19:10:00Z', iso_commit='2026-12-08T19:12:00Z',
    )
    assert rc2 == K.EXIT_OK, '\n'.join(lines2)
    cust_after_r2 = json.loads(cust.read_text(encoding='ascii'))
    assert cust_after_r2['attempt'] == 2
    assert cust_after_r2['follow_up_reason'] == 'validity G1 failed in attempt 1'
    assert cust_after_r2['follow_up_owner_decision'] == 'Owner approved Attempt 2 re-build on 2026-12-09'
    assert cust_after_r2['prior_selection_sha256'] == key1['selection_sha256']
    assert 'key_sha256' not in cust_after_r2 and 'order_sha256' not in cust_after_r2

    sel2_doc = json.loads((w2 / '_internal' / 'selection.json').read_text(encoding='ascii'))
    excl1 = LK.extract_attempt1_exclusions(sel1_doc)
    for ex in sel2_doc['excerpts']:
        pk = (ex['block_id'], int(ex['frequency_khz']), ex['start_utc'])
        assert int(ex['c0']) not in excl1[pk]['exact']
        assert all(abs(int(ex['c0']) - ch) >= K.MIN_SEP for ch in excl1[pk]['chosen'])

    # 7. Attempt 2 kit -> uses Panel 5.3 (fresh=9, label), different SALT, B17 valid, attempt2 filenames
    lines2_k = []
    rc2_k = LSN.main(
        ['kit', '--work', str(w2), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--attempt', '2', '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines2_k.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        estimator_fn=_det_estimator, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc2_k == K.EXIT_OK, '\n'.join(lines2_k)
    key2 = json.loads((w2 / '_internal' / 'key.json').read_text(encoding='ascii'))
    cust2_k = json.loads(cust.read_text(encoding='ascii'))
    assert key2['attempt'] == 2
    assert key2['salt'] != key1['salt']
    assert key2['panel_list'] == '5.3'
    assert key2['panel_fresh'] == 9
    assert [r['id'] for r in key2['panel']] == [p[1] for p in LPN.PANEL_ATTEMPT2]
    assert sum(1 for r in key2['panel'] if not r['heard_before']) == 9
    assert cust2_k['panel_list'] == '5.3' and cust2_k['panel_fresh'] == 9
    assert cust2_k['panel_label'] == LPN.ATTEMPT2_LABEL
    assert (w2 / 'kit' / 'answers-m1-attempt2-template.csv').is_file()
    assert 'answers-m1-attempt2.csv' in (w2 / 'kit' / 'owner-sheet.txt').read_text(encoding='ascii')
    LK.verify_trial_order(key2, key2['order_sha256'], trial_order_path=night.repo / LK.DEFAULT_TRIAL_ORDER_REL)

    # 8. Committed answers-m1-attempt2.csv blocks Attempt 2 rebuild
    ans2_p = night.repo / LK.DEFAULT_ANSWERS_DIR_REL / 'answers-m1-attempt2.csv'
    ans2_p.write_text('trial,sitting,answer,saved_utc,note\n', encoding='ascii')
    _git_commit_paths(night.repo, [str(ans2_p.relative_to(night.repo))], 'attempt 2 answers', '2026-12-08T19:13:00Z')
    lines_blk = []
    rc_blk = LSN.main(
        ['kit', '--work', str(w2), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--attempt', '2', '--skip-b9', '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL), '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_blk.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
    )
    assert rc_blk == K.EXIT_REFUSAL and any('answers_already_exist' in ln for ln in lines_blk)


def test_UT24_custody_valid_prior_allows_attempt1_key_and_requires_prior_sel_sha(tmp_path):
    night, _ = _setup_night_repo(tmp_path / 'repo_val', tiles_per_prog=12)
    cust = night.repo / K.CUSTODY_REL

    # 1. Custody lacking any selection_sha256 -> B16
    c_no_sha = {'follow_up_reason': 'retry', 'prior_status': 'DISCARD'}
    cust.parent.mkdir(parents=True, exist_ok=True)
    cust.write_bytes(contract.dumps_json(c_no_sha).encode('ascii'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'custody without sel sha', '2026-12-08T18:00:00Z')
    dummy_ps = tmp_path / 'dummy_ps.json'
    dummy_ps.write_text('{}', encoding='ascii')
    with pytest.raises(LS.BuildCheckFailed) as e_nosha:
        LK.check_attempt2_custody(night.repo, cust, prior_selection_path=dummy_ps)
    assert e_nosha.value.check == 'B16'

    # 2. prior_status == 'VALID' permits Attempt-1 published results/listen/key.json, still refuses key-attempt2.json
    ps_raw = b'{"excerpts": [], "programmes": []}\n'
    dummy_ps.write_bytes(ps_raw)
    c_val = {
        'follow_up_reason': 'owner requested follow-up after VALID FAIL',
        'prior_status': 'VALID',
        'selection_sha256': contract.sha256_bytes(ps_raw),
    }
    cust.write_bytes(contract.dumps_json(c_val).encode('ascii'))
    pub_k1 = night.repo / LK.DEFAULT_ANSWERS_DIR_REL / 'key.json'
    pub_k1.write_text('{"status": "VALID"}\n', encoding='ascii')
    _git_commit_paths(
        night.repo,
        [K.CUSTODY_REL, str(pub_k1.relative_to(night.repo))],
        'valid attempt1 published key',
        '2026-12-08T18:05:00Z',
    )
    doc_ok, _ = LK.check_attempt2_custody(night.repo, cust, prior_selection_path=dummy_ps)
    assert doc_ok['prior_status'] == 'VALID'

    # Now add key-attempt2.json -> must still be refused (B17) even when prior_status == 'VALID'
    unsealed_k2 = night.repo / LK.DEFAULT_ANSWERS_DIR_REL / 'key-attempt2.json'
    unsealed_k2.write_text('{"attempt": 2}\n', encoding='ascii')
    _git_commit_paths(night.repo, [str(unsealed_k2.relative_to(night.repo))], 'leaked attempt2 key', '2026-12-08T18:06:00Z')
    with pytest.raises(LS.BuildCheckFailed) as e_k2:
        LK.check_attempt2_custody(night.repo, cust, prior_selection_path=dummy_ps)
    assert e_k2.value.check == 'B17'
