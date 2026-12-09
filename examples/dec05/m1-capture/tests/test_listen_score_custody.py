"""Step 8d, phase score, part 3: UT14 end-to-end round trip, UT17/B17 score custody & anti-leak refusals,
UT24 VALID/FAIL/DISCARD/INCOMPLETE key publication & Attempt-2/Attempt-3 lifecycle, and 13.3 score --pilot
(LISTEN-SESSION-SPEC.md sections 9.6-9.7, 11.1, 11.7-11.8, 13.2 UT14/UT17/UT24, 13.3).

No registered data, no network, no tracked audio files.
"""
import csv
import io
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
from m1lib import listen_kit as LK  # noqa: E402
from m1lib import listen_panel as LPN  # noqa: E402
from m1lib import listen_pins as LP  # noqa: E402
from m1lib import listen_render as LR  # noqa: E402
from m1lib import listen_score as LSC  # noqa: E402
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
        idx, wid, src, sg = int(entry[0]), entry[1], entry[2], int(entry[3])
        heard = bool(entry[4]) if which == 'attempt2' else False
        amp = 2500.0 + 50.0 * idx
        row = {
            'id': wid, 'index': idx, 'source': src, 'start_group': sg,
            'source_sha256': '%064x' % (idx + 1), 'q_r': LPN.Q_R,
            'heard_before': heard,
            'ref': np.rint(amp * np.sin(2.0 * np.pi * (idx + 3) * t / 480.0)).astype(np.int16),
            'sdev': np.rint((0.8 * amp) * np.sin(2.0 * np.pi * (idx + 3) * t / 480.0)).astype(np.int16),
            'floor_r': np.rint((0.4 * amp) * np.sin(2.0 * np.pi * (idx + 5) * t / 480.0)).astype(np.int16),
        }
        if which == 'pilot':
            row['floor_sdev'] = np.rint((0.35 * amp) * np.sin(2.0 * np.pi * (idx + 7) * t / 480.0)).astype(np.int16)
        rows.append(row)
    return rows


def _git_commit_paths(repo, paths, msg, iso_ts='2026-12-08T01:00:00Z'):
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


def _setup_night_repo(root_dir, tiles_per_prog=12):
    """3-programme night (TCX, HQ, mixed) giving 20 excerpts on Attempt 1 (non-supplementary)."""
    LR._ensure_sys_paths(REPO)
    import receiver_m8  # noqa: F401
    wins = max(1, (tiles_per_prog * 25 + 249) // 250)
    starts = ['2026-12-06T18:00:00Z', '2026-12-06T19:00:00Z', '2026-12-06T20:00:00Z']
    labels = ['music-TCX-heavy', 'music-HQ-heavy', 'music-mixed']
    minutes = [40.0, 35.0, 30.0]
    gs_all = []
    prog_entries = []
    for st_utc, lab, mins in zip(starts, labels, minutes):
        c_lo, _ = S8.counter_span(st_utc, wins)
        gs_all.extend(S8.programme_groups(c_lo, wins, S8.tiles_n(tiles_per_prog, n_s2=2, a1=2)))
        prog_entries.append(S8.programme_entry(st_utc, wins, mins, lab))
    night = S8.Night(
        root_dir,
        {'b1': {6140: dict(gs=gs_all, programmes=prog_entries)}},
        untracked_listen=False,
    )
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
    _git_commit_paths(night.repo, copied, 'pins', '2026-12-08T00:05:00Z')
    return night


def _build_full_kit(night, work, *, attempt=1, prior_selection=None, custody_rel=K.CUSTODY_REL):
    custody_p = night.repo / custody_rel
    lines_sel = []
    rc_sel = LSN.run_select(
        night.repo, night.out, work, custody_p,
        out=lines_sel.append, render=True, allow_unpinned_wrapper=True,
        driver_python=REPO / LP.DRIVER_PY_REL, solver_python=REPO / LP.SOLVER_PY_REL,
        probe_fn=_ok_probe, utc_now=lambda: '2026-12-08T00:10:00Z',
        solver_runner=_det_solver, decoder_fn=_det_decoder, estimator_fn=_det_estimator,
        extra_closure_allowed={LP.WRAPPER_REL}, free_bytes_fn=lambda _: 50 * 1024**3,
        attempt=attempt, prior_selection=prior_selection,
    )
    assert rc_sel == K.EXIT_OK, '\n'.join(lines_sel)
    _git_commit_paths(night.repo, [custody_rel], 'commit select custody attempt %d' % attempt, '2026-12-08T00:20:00Z')

    lines_kit = []
    rc_kit = LSN.run_kit(
        night.repo, work, custody_p,
        attempt=attempt, out_root=night.out,
        panel_clips_fn=_stub_panel_fn, estimator_fn=_det_estimator,
        allow_unpinned_wrapper=True, driver_python=REPO / LP.DRIVER_PY_REL,
        solver_python=REPO / LP.SOLVER_PY_REL, probe_fn=_ok_probe,
        free_bytes_fn=lambda _: 50 * 1024**3, out=lines_kit.append,
    )
    assert rc_kit == K.EXIT_OK, '\n'.join(lines_kit)
    _git_commit_paths(
        night.repo, [custody_rel, LK.DEFAULT_TRIAL_ORDER_REL],
        'commit kit custody and trial-order attempt %d' % attempt, '2026-12-08T00:30:00Z',
    )
    return custody_p


def _answers_csv_from_key(key_doc, mode='ideal'):
    trials = key_doc['trials']
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(LSC.ANSWERS_HEADER)
    for tr in trials:
        k = tr['kind']
        rf = bool(tr['ref_first'])
        say_a = 'first' if rf else 'second'
        say_b = 'second' if rf else 'first'
        if mode == 'ideal':
            ans = 'tie' if (k == 'VI' or (k == 'T-C' and tr.get('null'))) else say_a
        elif mode == 'alt_better_E':
            ans = say_a if k in ('VF-S', 'VF-R', 'VR') else (say_b if k == 'T-E' else 'tie')
        elif mode == 'alt_better_C':
            ans = say_a if k in ('VF-S', 'VF-R', 'VR') else (say_b if (k == 'T-C' and not tr.get('null')) else 'tie')
        elif mode == 'fail_G1':
            ans = 'tie' if k in ('VF-S', 'VF-R') else ('tie' if k == 'VI' else say_a)
        elif mode == 'always_first':
            ans = 'first'
        elif mode == 'too_many_voids':
            ans = 'void' if tr['position'] <= 2 and tr['sitting'] in (1, 2) else say_a
        else:
            raise ValueError(mode)
        note = 'void reason' if ans == 'void' else ('HD650 fixed_vol=yes' if tr['position'] == 1 else '')
        w.writerow([tr['trial'], tr['sitting'], ans, '2026-12-08T09:00:00Z', note])
    return buf.getvalue().encode('utf-8')


@pytest.fixture(scope='module')
def built_kit_template(tmp_path_factory):
    """Build one complete 3-programme (20-excerpt, C_TESTED) repo+work kit once per test module."""
    base = tmp_path_factory.mktemp('score_custody_tmpl')
    night = _setup_night_repo(base / 'night', tiles_per_prog=12)
    work = base / 'work_m1'
    _build_full_kit(night, work, attempt=1)
    key_doc = json.loads((work / '_internal' / 'key.json').read_text(encoding='ascii'))
    assert len(key_doc['excerpts']) == 20
    return base


def _clone_template(tmpl_base, dst_dir):
    shutil.copytree(tmpl_base, dst_dir, symlinks=True)
    repo = dst_dir / 'night' / 'repo'
    out = dst_dir / 'night' / 'out'
    work = dst_dir / 'work_m1'
    custody_p = repo / K.CUSTODY_REL
    return repo, out, work, custody_p


# ----------------------------------------------------------------------------------------------------------------
# UT14: full synthetic select+render -> kit -> commit answers -> score round trip
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('mode,want_status,want_c2', [
    ('ideal', 'VALID', 'PASS'),
    ('alt_better_E', 'VALID', 'FAIL'),
    ('always_first', 'DISCARD', 'NOT_MEASURED'),
    ('too_many_voids', 'DISCARD', 'NOT_MEASURED'),
])
def test_UT14_end_to_end_round_trip(tmp_path, built_kit_template, mode, want_status, want_c2):
    repo, _out, work, custody_p = _clone_template(built_kit_template, tmp_path / 'case')
    key_p = work / '_internal' / 'key.json'
    key_doc = json.loads(key_p.read_text(encoding='ascii'))

    ans_rel = K.M1_REL + '/results/listen/answers-m1.csv'
    ans_p = repo / ans_rel
    ans_p.parent.mkdir(parents=True, exist_ok=True)
    ans_p.write_bytes(_answers_csv_from_key(key_doc, mode=mode))
    _git_commit_paths(repo, [ans_rel], 'commit listener answers (%s)' % mode, '2026-12-08T09:10:00Z')

    out_dir = tmp_path / 'score_out'
    pub_dir = repo / K.M1_REL / 'results' / 'listen'
    lines = []
    rc = LSN.main([
        'score',
        '--key', str(key_p),
        '--answers', str(ans_p),
        '--out', str(out_dir),
        '--custody', str(custody_p),
        '--repo-root', str(repo),
        '--publish-dir', str(pub_dir),
    ], out=lines.append)
    assert rc == K.EXIT_OK, '\n'.join(lines)

    res_doc = json.loads((out_dir / LSC.RESULT_FILENAME_ATT1).read_text(encoding='ascii'))
    assert res_doc['status'] == want_status
    assert res_doc['condition2_listen'] == want_c2

    # Determinism: re-running to a second directory gives byte-identical listen-result.json
    out_dir2 = tmp_path / 'score_out2'
    rc2 = LSN.main([
        'score',
        '--key', str(key_p),
        '--answers', str(ans_p),
        '--out', str(out_dir2),
        '--custody', str(custody_p),
        '--repo-root', str(repo),
        '--no-publish',
    ], out=[].append)
    assert rc2 == K.EXIT_OK
    assert (out_dir / LSC.RESULT_FILENAME_ATT1).read_bytes() == (out_dir2 / LSC.RESULT_FILENAME_ATT1).read_bytes()

    if want_status == 'VALID':
        assert (pub_dir / 'key.json').is_file()
        assert (pub_dir / 'selection.json').is_file()
        assert contract.sha256_file(pub_dir / 'key.json') == res_doc['key_sha256']
        assert contract.sha256_file(pub_dir / 'selection.json') == res_doc['selection_sha256']
    else:
        assert not (pub_dir / 'key.json').exists()
        assert not (pub_dir / 'selection.json').exists()
        assert res_doc['programmes'] == []
        assert res_doc['alt_preferences'] == []


# ----------------------------------------------------------------------------------------------------------------
# UT17 & B17: score custody & anti-leak refusals
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('tamper,want_substr', [
    ('key_hash_mismatch', 'REFUSED (run level) key_hash_mismatch'),
    ('order_sha256_tampered_trial', 'REFUSED (run level) order_sha256_mismatch'),
    ('order_sha256_tampered_file', 'REFUSED (run level) order_sha256_mismatch'),
    ('selection_hash_mismatch', 'REFUSED (run level) selection_hash_mismatch'),
    ('spec_hash_mismatch', 'REFUSED (run level) spec_hash_mismatch'),
    ('attempt_mismatch', 'REFUSED (run level) attempt_mismatch'),
    ('forbidden_arm_hash_in_custody', 'forbidden arm or decode hash'),
    ('uncommitted_answers', 'REFUSED (run level) answers_not_committed'),
    ('dirty_answers', 'REFUSED (run level) answers_not_committed'),
    ('answers_outside_repo', 'REFUSED (run level) answers_not_committed'),
    ('uncommitted_custody', 'REFUSED (run level) manifest_mismatch'),
    ('custody_outside_repo', 'REFUSED (run level) custody_outside_repo'),
    ('uncommitted_trial_order', 'REFUSED (run level) manifest_mismatch'),
    ('trial_order_outside_repo', 'REFUSED (run level) trial_order_outside_repo'),
    ('unsealed_key_in_head', 'REFUSED (run level) unsealed_artifact_in_head'),
    ('unsealed_selection_in_head', 'REFUSED (run level) unsealed_artifact_in_head'),
])
def test_UT17_B17_score_custody_refusals(tmp_path, built_kit_template, tamper, want_substr):
    repo, _out, work, custody_p = _clone_template(built_kit_template, tmp_path / 'case')
    key_p = work / '_internal' / 'key.json'
    sel_p = work / '_internal' / 'selection.json'
    to_p = repo / LK.DEFAULT_TRIAL_ORDER_REL
    key_doc = json.loads(key_p.read_text(encoding='ascii'))
    ans_rel = K.M1_REL + '/results/listen/answers-m1.csv'
    ans_p = repo / ans_rel
    ans_p.parent.mkdir(parents=True, exist_ok=True)
    ans_bytes = _answers_csv_from_key(key_doc, mode='ideal')
    ans_p.write_bytes(ans_bytes)
    _git_commit_paths(repo, [ans_rel], 'commit answers', '2026-12-08T09:10:00Z')

    out_dir = tmp_path / 'score_out'
    extra_args = []

    if tamper == 'key_hash_mismatch':
        key_doc['seed'] = 999
        key_p.write_bytes(contract.dumps_json(key_doc).encode('ascii'))
    elif tamper == 'order_sha256_tampered_trial':
        key_doc['trials'][0]['ref_first'] = not key_doc['trials'][0]['ref_first']
        new_k = contract.dumps_json(key_doc).encode('ascii')
        key_p.write_bytes(new_k)
        c = json.loads(custody_p.read_text(encoding='ascii'))
        c['key_sha256'] = contract.sha256_bytes(new_k)
        custody_p.write_bytes(contract.dumps_json(c).encode('ascii'))
        _git_commit_paths(repo, [K.CUSTODY_REL], 'recompute key sha on tampered ref_first', '2026-12-08T09:11:00Z')
    elif tamper == 'order_sha256_tampered_file':
        rows = json.loads(to_p.read_text(encoding='ascii'))
        rows[0]['ref_first'] = not rows[0]['ref_first']
        to_p.write_bytes(contract.dumps_json(rows).encode('ascii'))
        _git_commit_paths(repo, [LK.DEFAULT_TRIAL_ORDER_REL], 'commit tampered trial-order.json', '2026-12-08T09:11:00Z')
    elif tamper == 'selection_hash_mismatch':
        sel_doc = json.loads(sel_p.read_text(encoding='ascii'))
        sel_doc['total'] = 999
        sel_p.write_bytes(contract.dumps_json(sel_doc).encode('ascii'))
    elif tamper == 'spec_hash_mismatch':
        sel_doc = json.loads(sel_p.read_text(encoding='ascii'))
        sel_doc['spec_sha256'] = 'f' * 64
        new_sel = contract.dumps_json(sel_doc).encode('ascii')
        new_sel_sha = contract.sha256_bytes(new_sel)
        sel_p.write_bytes(new_sel)
        key_doc['selection_sha256'] = new_sel_sha
        new_k = contract.dumps_json(key_doc).encode('ascii')
        key_p.write_bytes(new_k)
        c = json.loads(custody_p.read_text(encoding='ascii'))
        c['selection_sha256'] = new_sel_sha
        c['key_sha256'] = contract.sha256_bytes(new_k)
        custody_p.write_bytes(contract.dumps_json(c).encode('ascii'))
        _git_commit_paths(repo, [K.CUSTODY_REL], 'mismatched sel spec sha with consistent key and sel sha', '2026-12-08T09:11:00Z')
    elif tamper == 'attempt_mismatch':
        c = json.loads(custody_p.read_text(encoding='ascii'))
        c['attempt'] = 2
        custody_p.write_bytes(contract.dumps_json(c).encode('ascii'))
        _git_commit_paths(repo, [K.CUSTODY_REL], 'bad attempt in custody', '2026-12-08T09:11:00Z')
    elif tamper == 'forbidden_arm_hash_in_custody':
        c = json.loads(custody_p.read_text(encoding='ascii'))
        c['s_sha256'] = '1' * 64
        custody_p.write_bytes(contract.dumps_json(c).encode('ascii'))
        _git_commit_paths(repo, [K.CUSTODY_REL], 'commit custody with forbidden arm hash', '2026-12-08T09:11:00Z')
    elif tamper == 'uncommitted_answers':
        ans2 = repo / K.M1_REL / 'results/listen/answers-untracked.csv'
        ans2.write_bytes(ans_bytes)
        ans_p = ans2
    elif tamper == 'dirty_answers':
        ans_p.write_bytes(ans_bytes.replace(b'fixed_vol=yes', b'fixed_vol=changed'))
    elif tamper == 'answers_outside_repo':
        ans_ext = tmp_path / 'external_answers.csv'
        ans_ext.write_bytes(ans_bytes)
        ans_p = ans_ext
    elif tamper == 'uncommitted_custody':
        c = json.loads(custody_p.read_text(encoding='ascii'))
        c['note'] = 'uncommitted'
        custody_p.write_bytes(contract.dumps_json(c).encode('ascii'))
    elif tamper == 'custody_outside_repo':
        c_ext = tmp_path / 'external_custody.json'
        c_ext.write_bytes(custody_p.read_bytes())
        custody_p = c_ext
    elif tamper == 'uncommitted_trial_order':
        env = dict(os.environ)
        env['GIT_CONFIG_NOSYSTEM'] = '1'
        env['GIT_CONFIG_GLOBAL'] = os.devnull
        subprocess.run(['git', '-C', str(repo), 'rm', '-q', '--cached', LK.DEFAULT_TRIAL_ORDER_REL], check=True, env=env)
        subprocess.run(
            ['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
             '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', 'untrack trial-order.json'],
            check=True, env=env,
        )
        assert to_p.is_file()
    elif tamper == 'trial_order_outside_repo':
        to_ext = tmp_path / 'external_trial_order.json'
        to_ext.write_bytes(to_p.read_bytes())
        extra_args = ['--trial-order', str(to_ext)]
    elif tamper == 'unsealed_key_in_head':
        k_pub_rel = K.M1_REL + '/results/listen/key.json'
        (repo / k_pub_rel).write_bytes(key_p.read_bytes())
        _git_commit_paths(repo, [k_pub_rel], 'premature key leak', '2026-12-08T09:11:00Z')
    elif tamper == 'unsealed_selection_in_head':
        s_pub_rel = K.M1_REL + '/results/listen/selection.json'
        (repo / s_pub_rel).write_bytes(sel_p.read_bytes())
        _git_commit_paths(repo, [s_pub_rel], 'premature selection leak', '2026-12-08T09:11:00Z')

    lines = []
    rc = LSN.main([
        'score',
        '--key', str(key_p),
        '--answers', str(ans_p),
        '--out', str(out_dir),
        '--custody', str(custody_p),
        '--repo-root', str(repo),
    ] + extra_args, out=lines.append)
    out_txt = '\n'.join(lines)
    assert rc == K.EXIT_REFUSAL, out_txt
    assert want_substr in out_txt, (tamper, want_substr, out_txt)
    assert not (out_dir / LSC.RESULT_FILENAME_ATT1).exists()


# ----------------------------------------------------------------------------------------------------------------
# UT24: VALID FAIL -> Attempt 2 -> Attempt 3 refused; DISCARD G1 owner decision gate
# ----------------------------------------------------------------------------------------------------------------
def test_UT24_valid_fail_publishes_and_attempt2_scores_beside_attempt1(tmp_path):
    # 18 tiles/prog across 3 programmes -> 20 excerpts on Attempt 1 AND >= 18 fresh excerpts on Attempt 2
    night = _setup_night_repo(tmp_path / 'repo', tiles_per_prog=18)
    work1 = tmp_path / 'work_a1'
    custody_p = _build_full_kit(night, work1, attempt=1)

    key1_p = work1 / '_internal' / 'key.json'
    key1_doc = json.loads(key1_p.read_text(encoding='ascii'))
    ans1_rel = K.M1_REL + '/results/listen/answers-m1.csv'
    ans1_p = night.repo / ans1_rel
    ans1_p.parent.mkdir(parents=True, exist_ok=True)
    ans1_p.write_bytes(_answers_csv_from_key(key1_doc, mode='alt_better_E'))
    _git_commit_paths(night.repo, [ans1_rel], 'commit attempt-1 answers (FAIL)', '2026-12-08T09:10:00Z')

    listen_dir = night.repo / K.M1_REL / 'results' / 'listen'
    rc1 = LSN.main([
        'score',
        '--key', str(key1_p),
        '--answers', str(ans1_p),
        '--out', str(listen_dir),
        '--custody', str(custody_p),
        '--repo-root', str(night.repo),
        '--update-custody',
    ])
    assert rc1 == K.EXIT_OK
    res1_bytes = (listen_dir / LSC.RESULT_FILENAME_ATT1).read_bytes()
    res1_doc = json.loads(res1_bytes.decode('ascii'))
    assert res1_doc['status'] == 'VALID' and res1_doc['condition2_listen'] == 'FAIL'

    cust = json.loads(custody_p.read_text(encoding='ascii'))
    assert cust['prior_status'] == 'VALID' and cust['failed_validity_gate'] is False
    cust['follow_up_reason'] = 'Follow-up after Attempt-1 E-half FAIL (9.7 item 3)'
    custody_p.write_bytes(contract.dumps_json(cust).encode('ascii'))
    _git_commit_paths(
        night.repo,
        [K.CUSTODY_REL, K.M1_REL + '/results/listen/key.json', K.M1_REL + '/results/listen/selection.json',
         K.M1_REL + '/results/listen/listen-result.json'],
        'publish attempt-1 VALID FAIL + follow_up_reason', '2026-12-08T10:00:00Z',
    )

    work2 = tmp_path / 'work_a2'
    _build_full_kit(night, work2, attempt=2, prior_selection=listen_dir / 'selection.json')
    key2_p = work2 / '_internal' / 'key.json'
    key2_doc = json.loads(key2_p.read_text(encoding='ascii'))
    assert key2_doc['attempt'] == 2 and key2_doc['panel_list'] == '5.3' and key2_doc['panel_fresh'] == 9

    ans2_rel = K.M1_REL + '/results/listen/answers-m1-attempt2.csv'
    ans2_p = night.repo / ans2_rel
    ans2_p.write_bytes(_answers_csv_from_key(key2_doc, mode='ideal'))
    _git_commit_paths(night.repo, [ans2_rel], 'commit attempt-2 answers', '2026-12-08T11:00:00Z')

    rc2 = LSN.main([
        'score',
        '--key', str(key2_p),
        '--answers', str(ans2_p),
        '--out', str(listen_dir),
        '--custody', str(custody_p),
        '--repo-root', str(night.repo),
        '--update-custody',
    ])
    assert rc2 == K.EXIT_OK
    res2_doc = json.loads((listen_dir / LSC.RESULT_FILENAME_ATT2).read_text(encoding='ascii'))
    assert res2_doc['attempt'] == 2 and res2_doc['status'] == 'VALID'
    assert res2_doc['panel'] == {'list': '5.3', 'panel_fresh': 9, 'label': LPN.ATTEMPT2_LABEL}
    assert LPN.ATTEMPT2_LABEL in res2_doc['session_line']
    assert (listen_dir / 'key-attempt2.json').is_file() and (listen_dir / 'selection-attempt2.json').is_file()
    # Attempt 1 listen-result.json stays untouched alongside Attempt 2!
    assert (listen_dir / LSC.RESULT_FILENAME_ATT1).read_bytes() == res1_bytes

    rc3 = LSN.main(['select', '--out-root', str(night.out), '--work', str(tmp_path / 'work_a3'),
                    '--repo-root', str(night.repo), '--attempt', '3'])
    assert rc3 == K.EXIT_REFUSAL


def test_UT24_discard_withholds_key_and_gate_discard_requires_owner_decision(tmp_path):
    night = _setup_night_repo(tmp_path / 'repo', tiles_per_prog=18)
    work1 = tmp_path / 'work_g1'
    custody_p = _build_full_kit(night, work1, attempt=1)

    key1_p = work1 / '_internal' / 'key.json'
    key1_doc = json.loads(key1_p.read_text(encoding='ascii'))
    ans1_rel = K.M1_REL + '/results/listen/answers-m1.csv'
    ans1_p = night.repo / ans1_rel
    ans1_p.parent.mkdir(parents=True, exist_ok=True)
    ans1_p.write_bytes(_answers_csv_from_key(key1_doc, mode='fail_G1'))
    _git_commit_paths(night.repo, [ans1_rel], 'commit G1 DISCARD answers', '2026-12-08T09:10:00Z')

    listen_dir = night.repo / K.M1_REL / 'results' / 'listen'
    rc1 = LSN.main([
        'score',
        '--key', str(key1_p),
        '--answers', str(ans1_p),
        '--out', str(listen_dir),
        '--custody', str(custody_p),
        '--repo-root', str(night.repo),
        '--update-custody',
    ])
    assert rc1 == K.EXIT_OK
    res1 = json.loads((listen_dir / LSC.RESULT_FILENAME_ATT1).read_text(encoding='ascii'))
    assert res1['status'] == 'DISCARD' and res1['validity']['failed_gates'] == ['G1']
    assert not (listen_dir / 'key.json').exists()
    assert not (listen_dir / 'selection.json').exists()

    # Check publish_or_withhold refuses if a leaked key.json is present in publish_dir after DISCARD
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'commit updated discard custody', '2026-12-08T09:15:00Z')
    (listen_dir / 'key.json').write_text('{}', encoding='ascii')
    with pytest.raises(Refusal) as exc_leak:
        LSC.score_session(
            key1_p, ans1_p, tmp_path / 'out_leak',
            custody_path=custody_p, repo_root=night.repo, publish_dir=listen_dir,
        )
    assert 'unsealed_artifact_present' in exc_leak.value.reasons
    assert not (tmp_path / 'out_leak').exists()
    (listen_dir / 'key.json').unlink()

    cust = json.loads(custody_p.read_text(encoding='ascii'))
    assert cust['failed_validity_gate'] is True
    cust['follow_up_reason'] = 'retry after G1'
    custody_p.write_bytes(contract.dumps_json(cust).encode('ascii'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'commit custody without owner decision', '2026-12-08T09:20:00Z')

    lines_ref = []
    rc_no_dec = LSN.run_select(
        night.repo, night.out, tmp_path / 'work_a2_ref', custody_p,
        out=lines_ref.append, attempt=2, prior_selection=work1 / '_internal' / 'selection.json',
    )
    assert rc_no_dec == K.EXIT_REFUSAL
    assert 'missing_owner_decision_for_gate_discard' in '\n'.join(lines_ref)

    cust['follow_up_owner_decision'] = 'Owner approves one repeat after correcting chain volume'
    custody_p.write_bytes(contract.dumps_json(cust).encode('ascii'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'commit explicit owner decision', '2026-12-08T09:30:00Z')
    _build_full_kit(night, tmp_path / 'work_a2_ok', attempt=2, prior_selection=work1 / '_internal' / 'selection.json')


def test_UT24_void_discard_and_incomplete_allow_attempt2_without_owner_decision(tmp_path):
    night = _setup_night_repo(tmp_path / 'repo', tiles_per_prog=18)
    work1 = tmp_path / 'work_a1'
    custody_p = _build_full_kit(night, work1, attempt=1)
    cust_orig = custody_p.read_bytes()

    key1_p = work1 / '_internal' / 'key.json'
    key1_doc = json.loads(key1_p.read_text(encoding='ascii'))
    listen_dir = night.repo / K.M1_REL / 'results' / 'listen'
    ans1_rel = K.M1_REL + '/results/listen/answers-m1.csv'
    ans1_p = night.repo / ans1_rel
    ans1_p.parent.mkdir(parents=True, exist_ok=True)

    # 1. INCOMPLETE -> failed_validity_gate=False, keys withheld, Attempt-2 select allowed WITHOUT owner decision
    ideal_lines = _answers_csv_from_key(key1_doc, mode='ideal').splitlines()
    ans1_p.write_bytes(b'\n'.join(ideal_lines[:-1]) + b'\n')
    _git_commit_paths(night.repo, [ans1_rel], 'commit incomplete answers', '2026-12-08T09:10:00Z')
    rc_inc = LSN.main([
        'score', '--key', str(key1_p), '--answers', str(ans1_p),
        '--out', str(listen_dir), '--custody', str(custody_p),
        '--repo-root', str(night.repo), '--update-custody',
    ], out=[].append)
    assert rc_inc == K.EXIT_OK
    res_inc = json.loads((listen_dir / LSC.RESULT_FILENAME_ATT1).read_text(encoding='ascii'))
    assert res_inc['status'] == 'INCOMPLETE'
    assert not (listen_dir / 'key.json').exists()
    assert not (listen_dir / 'selection.json').exists()
    cust_inc = json.loads(custody_p.read_text(encoding='ascii'))
    assert cust_inc['prior_status'] == 'INCOMPLETE' and cust_inc['failed_validity_gate'] is False
    cust_inc['follow_up_reason'] = 'Retry after interrupted Attempt 1 sitting'
    custody_p.write_bytes(contract.dumps_json(cust_inc).encode('ascii'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'commit incomplete custody with reason only', '2026-12-08T09:15:00Z')
    lines_inc = []
    rc_sel_inc = LSN.run_select(
        night.repo, night.out, tmp_path / 'work_a2_inc', custody_p,
        out=lines_inc.append, attempt=2, prior_selection=work1 / '_internal' / 'selection.json',
    )
    assert rc_sel_inc == K.EXIT_NO_RENDER, '\n'.join(lines_inc)
    assert 'pass 1 is complete' in '\n'.join(lines_inc)

    # 2. Void-DISCARD (4 VR voids + VF-S ties that would fail G1) -> validity=None, failed_validity_gate=False
    custody_p.write_bytes(cust_orig)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(LSC.ANSWERS_HEADER)
    vr_seen = 0
    for tr in key1_doc['trials']:
        k = tr['kind']
        if k == 'VR' and vr_seen < 4:
            ans, note = 'void', 'vr glitch'
            vr_seen += 1
        elif k in ('VF-S', 'VI'):
            ans, note = 'tie', ''
        else:
            ans = 'first' if tr['ref_first'] else 'second'
            note = 'HD650 fixed_vol=yes' if tr['position'] == 1 else ''
        w.writerow([tr['trial'], tr['sitting'], ans, '2026-12-08T09:20:00Z', note])
    ans1_p.write_bytes(buf.getvalue().encode('utf-8'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL, ans1_rel], 'reset custody and commit void answers', '2026-12-08T09:20:00Z')

    rc_void = LSN.main([
        'score', '--key', str(key1_p), '--answers', str(ans1_p),
        '--out', str(listen_dir), '--custody', str(custody_p),
        '--repo-root', str(night.repo), '--update-custody',
    ], out=[].append)
    assert rc_void == K.EXIT_OK
    res_void = json.loads((listen_dir / LSC.RESULT_FILENAME_ATT1).read_text(encoding='ascii'))
    assert res_void['status'] == 'DISCARD'
    assert res_void['reason'] == 'too many unjudged trials'
    assert res_void['validity'] is None
    assert not (listen_dir / 'key.json').exists()
    cust_v = json.loads(custody_p.read_text(encoding='ascii'))
    assert cust_v['prior_status'] == 'DISCARD' and cust_v['failed_validity_gate'] is False
    cust_v['follow_up_reason'] = 'Retry after 4 voided trials'
    custody_p.write_bytes(contract.dumps_json(cust_v).encode('ascii'))
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'commit void-discard custody with reason only', '2026-12-08T09:25:00Z')
    lines_void = []
    rc_sel_void = LSN.run_select(
        night.repo, night.out, tmp_path / 'work_a2_void', custody_p,
        out=lines_void.append, attempt=2, prior_selection=work1 / '_internal' / 'selection.json',
    )
    assert rc_sel_void == K.EXIT_NO_RENDER, '\n'.join(lines_void)
    assert 'pass 1 is complete' in '\n'.join(lines_void)


# ----------------------------------------------------------------------------------------------------------------
# Section 13.3: score --pilot (24 trials, counts per kind and per window, no verdict, zero registered files)
# ----------------------------------------------------------------------------------------------------------------
def test_pilot_score_13_3(tmp_path):
    mini = tmp_path / 'pilot_only_repo'
    (mini / K.M1_REL).mkdir(parents=True)
    spec_text = (REPO / K.SPEC_REL).read_bytes()
    (mini / K.M1_REL / K.SPEC_NAME).write_bytes(spec_text)
    subprocess.run(['git', '-C', str(mini), 'init', '-q'], check=True)
    _git_commit_paths(mini, [K.M1_REL + '/' + K.SPEC_NAME], 'commit spec only')

    work_p = tmp_path / 'work_pilot'
    rc_k = LSN.run_kit(
        mini, work_p, pilot=True,
        panel_clips_fn=_stub_panel_fn, free_bytes_fn=lambda _: 50 * 1024**3,
        out=[].append,
    )
    assert rc_k == K.EXIT_OK

    pkey_p = work_p / '_internal' / 'pilot-key.json'
    pto_p = work_p / '_internal' / 'pilot-trial-order.json'
    pkey_doc = json.loads(pkey_p.read_text(encoding='ascii'))
    assert pkey_doc['pilot'] is True and len(pkey_doc['trials']) == 24

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(LSC.ANSWERS_HEADER)
    seen_kind = {'PF-R': 0, 'PF-S': 0, 'PR': 0, 'PI': 0}
    for tr in pkey_doc['trials']:
        k = tr['kind']
        idx = seen_kind[k]
        seen_kind[k] += 1
        if k == 'PF-R':
            want_p = 'tie' if idx == 0 else 'a'
        elif k == 'PF-S':
            want_p = 'a'
        elif k == 'PR':
            want_p = 'b' if idx == 0 else ('tie' if idx == 1 else 'a')
        else:
            want_p = 'a' if idx == 0 else 'tie'
        if want_p == 'tie':
            ans = 'tie'
        elif want_p == 'a':
            ans = 'first' if tr['ref_first'] else 'second'
        else:
            ans = 'second' if tr['ref_first'] else 'first'
        w.writerow([tr['trial'], 1, ans, '2026-12-08T12:00:00Z', 'pilot check'])

    ans_p = tmp_path / 'answers-pilot.csv'
    ans_p.write_bytes(buf.getvalue().encode('utf-8'))

    out_p = tmp_path / 'pilot_score_out'
    lines = []
    rc_s = LSN.main([
        'score', '--pilot',
        '--key', str(pkey_p),
        '--answers', str(ans_p),
        '--out', str(out_p),
        '--trial-order', str(pto_p),
    ], out=lines.append)
    assert rc_s == K.EXIT_OK, '\n'.join(lines)

    res = json.loads((out_p / LSC.PILOT_RESULT_FILENAME).read_text(encoding='ascii'))
    assert res['pilot'] is True
    assert res['status'] == 'COMPLETE'
    assert res['verdict'] is None
    assert res['counts_by_kind'] == {
        'PF-R': {'a': 5, 'tie': 1, 'b': 0, 'void': 0, 'total': 6},
        'PF-S': {'a': 6, 'tie': 0, 'b': 0, 'void': 0, 'total': 6},
        'PI': {'a': 1, 'tie': 5, 'b': 0, 'void': 0, 'total': 6},
        'PR': {'a': 4, 'tie': 1, 'b': 1, 'void': 0, 'total': 6},
    }
    assert len(res['per_window']) == 24
    assert 'verdict: none' in '\n'.join(lines)

    cross_lines = []
    rc_cross = LSN.main([
        'score', '--key', str(pkey_p), '--selection', str(pkey_p), '--custody', str(pkey_p),
        '--answers', str(ans_p), '--out', str(tmp_path / 'bad1'), '--no-git-custody',
    ], out=cross_lines.append)
    assert rc_cross == K.EXIT_REFUSAL
    assert 'pilot_key_in_registered_score' in '\n'.join(cross_lines)
    with pytest.raises(Refusal) as exc_pil_in_reg_cust:
        LSC.verify_score_custody(pkey_p, pkey_p, pkey_p, ans_p, check_git=False)
    assert 'pilot_key_in_registered_score' in exc_pil_in_reg_cust.value.reasons
    with pytest.raises(Refusal) as exc_pil_in_reg_ans:
        LSC.score_answers(pkey_doc, buf.getvalue().encode('utf-8'))
    assert 'pilot_key_in_registered_score' in exc_pil_in_reg_ans.value.reasons
    with pytest.raises(Refusal) as exc_reg_in_pilot:
        LSC.score_pilot_answers({'pilot': False, 'trials': pkey_doc['trials'], 'order_sha256': pkey_doc['order_sha256']}, buf.getvalue().encode('utf-8'))
    assert 'registered_key_in_pilot_score' in exc_reg_in_pilot.value.reasons

    bad_csv = buf.getvalue().replace(',1,', ',2,', 1).encode('utf-8')
    res_inc = LSC.score_pilot_answers(pkey_doc, bad_csv)
    assert res_inc['status'] == 'INCOMPLETE' and res_inc['verdict'] is None

    pto_p.write_bytes(b'[]')
    rc_pto = LSN.main(['score', '--pilot', '--key', str(pkey_p), '--answers', str(ans_p),
                       '--out', str(tmp_path / 'bad2'), '--trial-order', str(pto_p)])
    assert rc_pto == K.EXIT_REFUSAL
