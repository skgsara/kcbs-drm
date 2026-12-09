"""Step 8c, phase kit, part 3: end-to-end session kit & --dry-run (B2, B3, B4, B5 + dither redraws,
B9, B11, B12, B17, Appendix B key.json, custody update) and section 13.3 kit --pilot.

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
import wave
import zipfile

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S8  # noqa: E402

import listen_session as LSN  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import listen_audio as LA  # noqa: E402
from m1lib import listen_constants as K  # noqa: E402
from m1lib import listen_kit as LK  # noqa: E402
from m1lib import listen_panel as LPN  # noqa: E402
from m1lib import listen_pins as LP  # noqa: E402
from m1lib import listen_render as LR  # noqa: E402

REPO = S8.REPO
PILOT_CACHE = REPO / 'work' / 'listen-m1-dry' / 'panel-cache'
PILOT_STREAM_SENTINEL = REPO / 'work' / 'phase1' / 'streams' / 'eval' / 'nov27-programme.npz'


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
    tbl = LPN.PANEL_PILOT if which == 'pilot' else (LPN.PANEL_ATTEMPT2 if which == 'attempt2' else LPN.PANEL_REGISTERED)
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


def _setup_rendered_night(root_dir, work_dir):
    LR._ensure_sys_paths(REPO)
    import receiver_m8  # noqa: F401
    start0, start1 = '2026-12-06T18:00:00Z', '2026-12-06T19:00:00Z'
    c0, _ = S8.counter_span(start0, 1)
    c1, _ = S8.counter_span(start1, 1)
    gs0 = S8.programme_groups(c0, 1, S8.tiles_n(12, n_s2=2, a1=2))
    gs1 = S8.programme_groups(c1, 1, S8.tiles_n(12, n_s2=2, a1=2))
    night = S8.Night(
        root_dir,
        {'b1': {6140: dict(gs=gs0 + gs1, programmes=[
            S8.programme_entry(start0, 1, 30.0, 'music-TCX-heavy'),
            S8.programme_entry(start1, 1, 25.0, 'music-HQ-heavy'),
        ])}},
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
    _git_commit_paths(night.repo, copied, 'pins', '2026-12-08T16:30:00Z')
    extra_allow = set(LP.loaded_repo_modules(night.repo))
    cust = night.repo / K.CUSTODY_REL
    lines = []
    rc = LSN.main(
        ['render', '--out-root', str(night.out), '--work', str(work_dir),
         '--repo-root', str(night.repo), '--custody', str(cust),
         '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines.append, probe_fn=_ok_probe, utc_now=lambda: '2026-12-08T19:00:00Z',
        solver_runner=_det_solver, decoder_fn=_det_decoder, estimator_fn=_det_estimator,
        extra_closure_allowed=extra_allow, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc == K.EXIT_OK, '\n'.join(lines)
    _git_commit_paths(night.repo, [K.CUSTODY_REL], 'commit custody', '2026-12-08T19:05:00Z')
    return night, cust


def _check_zip_wavs(zip_path, expected_names):
    wav_bytes = 44 + 2 * K.SAMPLES_PER_EXCERPT
    assert wav_bytes == 614444
    headers = set()
    pcm_by_name = {}
    with zipfile.ZipFile(zip_path, 'r') as zf:
        names = zf.namelist()
        assert names == sorted(expected_names)
        for info in zf.infolist():
            assert info.compress_type == zipfile.ZIP_STORED
            assert info.date_time == (1980, 1, 1, 0, 0, 0)
            assert info.file_size == wav_bytes
            raw = zf.read(info.filename)
            assert len(raw) == wav_bytes
            headers.add(raw[:44])
            with wave.open(io.BytesIO(raw), 'rb') as wf:
                assert wf.getnchannels() == 1
                assert wf.getsampwidth() == 2
                assert wf.getframerate() == 32000
                assert wf.getnframes() == K.SAMPLES_PER_EXCERPT
                pcm = np.frombuffer(wf.readframes(K.SAMPLES_PER_EXCERPT), dtype='<i2').copy()
            assert not LA.has_rail(pcm)
            pcm_by_name[info.filename] = pcm
    assert len(headers) == 1
    return pcm_by_name


# ----------------------------------------------------------------------------------------------------------------
# End-to-end session kit & --dry-run: B2, B3, B4, B5, B9, B12, Appendix B key.json, custody
# ----------------------------------------------------------------------------------------------------------------
def test_kit_e2e_b2_b3_b4_b5_b9_b12_and_dry_run(tmp_path):
    w1 = tmp_path / 'w1'
    night, cust = _setup_rendered_night(tmp_path / 'repo', w1)
    orig_cust_bytes = cust.read_bytes()

    # Clone w1 -> w2 before kit so B2 can verify byte-identical kit rebuild from same render state
    w2 = tmp_path / 'w2'
    shutil.copytree(w1, w2)

    lines1 = []
    rc1 = LSN.main(
        ['kit', '--work', str(w1), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines1.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        estimator_fn=_det_estimator, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc1 == K.EXIT_OK, '\n'.join(lines1)

    # Second identical kit rebuild on w2 (restoring clean committed custody first) -> B2 byte identity
    cust_after_1 = cust.read_bytes()
    to_path = night.repo / LK.DEFAULT_TRIAL_ORDER_REL
    to_bytes_1 = to_path.read_bytes()
    cust.write_bytes(orig_cust_bytes)
    lines2 = []
    rc2 = LSN.main(
        ['kit', '--work', str(w2), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines2.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        estimator_fn=_det_estimator, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc2 == K.EXIT_OK, '\n'.join(lines2)

    for rel in (
        'kit/sitting1.zip', 'kit/sitting2.zip', 'kit/owner-sheet.txt',
        'kit/answers-m1-template.csv', '_internal/key.json', '_internal/trial-order.json',
    ):
        assert (w1 / rel).read_bytes() == (w2 / rel).read_bytes(), rel
    assert to_path.read_bytes() == to_bytes_1
    assert cust.read_bytes() == cust_after_1

    # Verify Appendix B key.json & custody update
    key_doc = json.loads((w1 / '_internal' / 'key.json').read_text(encoding='ascii'))
    for req_key in (
        'session', 'salt', 'seed', 'attempt', 'dry_run', 'panel_list', 'panel_fresh',
        'spec_sha256', 'selection_sha256', 'order_sha256', 'replay_report_sha256',
        'pins', 'pins_digest', 'interpreters', 'policy', 'excerpts', 'panel', 'trials',
    ):
        assert req_key in key_doc
    assert key_doc['dry_run'] is False and key_doc['attempt'] == 1
    assert key_doc['panel_list'] == '5.1' and key_doc['panel_fresh'] == 10
    assert key_doc['seed'] == K.SEED
    assert set(key_doc['policy']) >= {
        'shipped', 'config', 'm8_rule', 'wrapper_sha256', 'v3_model_sha256', 'solver_wall_s',
    }
    for ex_row in key_doc['excerpts']:
        assert {'e_gain', 'l_s_db', 'l_e_db', 'replaced_for', 'c_tested', 'null_c'} <= set(ex_row)

    cust_doc = json.loads(cust_after_1.decode('ascii'))
    assert cust_doc['key_sha256'] == contract.sha256_file(w1 / '_internal' / 'key.json')
    assert cust_doc['order_sha256'] == key_doc['order_sha256'] == contract.sha256_bytes(to_bytes_1)
    assert cust_doc['panel_list'] == '5.1' and cust_doc['panel_fresh'] == 10
    assert cust_doc['kit_zips']['sitting1.zip'] == contract.sha256_file(w1 / 'kit' / 'sitting1.zip')
    assert cust_doc['kit_zips']['sitting2.zip'] == contract.sha256_file(w1 / 'kit' / 'sitting2.zip')
    LK._check_custody_no_forbidden_hashes(cust_doc)
    # stdout must never leak SALT
    assert key_doc['salt'] not in '\n'.join(lines1)

    # Verify B3, B4, B12 on sitting1.zip & sitting2.zip and separate owner files outside zip
    s1_names = ['%s_%d.wav' % (t['trial'], k) for t in key_doc['trials'] if t['sitting'] == 1 for k in (1, 2)]
    s2_names = ['%s_%d.wav' % (t['trial'], k) for t in key_doc['trials'] if t['sitting'] == 2 for k in (1, 2)]
    pcm1 = _check_zip_wavs(w1 / 'kit' / 'sitting1.zip', s1_names)
    pcm2 = _check_zip_wavs(w1 / 'kit' / 'sitting2.zip', s2_names)
    all_wavs = dict(pcm1, **pcm2)
    assert len(all_wavs) == 2 * len(key_doc['trials'])

    # VI identical pairs: NOT bit-identical and within 2 LSB
    vi_trials = [t for t in key_doc['trials'] if t['kind'] == 'VI']
    assert len(vi_trials) == 6
    for t in vi_trials:
        a = all_wavs['%s_1.wav' % t['trial']].astype(np.int32)
        b = all_wavs['%s_2.wav' % t['trial']].astype(np.int32)
        assert not np.array_equal(a, b)
        assert int(np.max(np.abs(a - b))) <= 2

    # Owner sheet & answers template CSV outside zips, LF ASCII, exact headers
    sheet_raw = (w1 / 'kit' / 'owner-sheet.txt').read_bytes()
    assert sheet_raw.isascii() and b'\r' not in sheet_raw
    assert b'FLOOR(' not in sheet_raw and b'clip1_arm' not in sheet_raw
    ans_raw = (w1 / 'kit' / 'answers-m1-template.csv').read_bytes()
    assert ans_raw.isascii() and b'\r' not in ans_raw
    rows_csv = list(csv.reader(io.StringIO(ans_raw.decode('ascii'))))
    assert rows_csv[0] == ['trial', 'sitting', 'answer', 'saved_utc', 'note']
    assert len(rows_csv) == 1 + len(key_doc['trials'])
    assert all(r[2:] == ['', '', ''] for r in rows_csv[1:])

    # --dry-run builds with DRY SALT prefix and leaves results/listen/trial-order.json untouched
    w_dry = tmp_path / 'w_dry'
    shutil.copytree(w2 / '_internal' / 'clips', w_dry / '_internal' / 'clips')
    (w_dry / '_internal' / 'selection.json').write_bytes((w2 / '_internal' / 'selection.json').read_bytes())
    (w_dry / '_internal' / 'render_log.json').write_bytes((w2 / '_internal' / 'render_log.json').read_bytes())
    cust.write_bytes(orig_cust_bytes)
    to_path.unlink()
    lines_dry = []
    rc_dry = LSN.main(
        ['kit', '--work', str(w_dry), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--dry-run', '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_dry.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        estimator_fn=_det_estimator, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_dry == K.EXIT_OK, '\n'.join(lines_dry)
    assert not to_path.exists()
    assert (w_dry / '_internal' / 'trial-order.json').is_file()
    key_dry = json.loads((w_dry / '_internal' / 'key.json').read_text(encoding='ascii'))
    assert key_dry['dry_run'] is True
    assert key_dry['salt'] != key_doc['salt']
    assert key_dry['order_sha256'] != key_doc['order_sha256']


# ----------------------------------------------------------------------------------------------------------------
# Dither redraws, B5 rail stops, B9 failures, and B11 tracked/wav guards
# ----------------------------------------------------------------------------------------------------------------
def test_kit_dither_redraws_b5_rail_b9_fail_and_b11_guards(tmp_path):
    w0 = tmp_path / 'w0'
    night, cust = _setup_rendered_night(tmp_path / 'repo_g', w0)
    orig_cust_bytes = cust.read_bytes()

    # 1. Near-rail 32766 in middle of excerpt S clips -> dither redraw (r >= 1) logged & build succeeds cleanly
    w_rd = tmp_path / 'w_redraw'
    shutil.copytree(w0, w_rd)
    for npz_p in sorted((w_rd / '_internal' / 'clips').glob('*.npz')):
        with np.load(npz_p, allow_pickle=False) as z:
            d = {k: np.array(z[k]) for k in z.files}
        d['s'][2000:2004] = 32766
        np.savez(npz_p, **d)

    lines_rd = []
    rc_rd = LSN.main(
        ['kit', '--work', str(w_rd), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_rd.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        estimator_fn=_det_estimator, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_rd == K.EXIT_OK, '\n'.join(lines_rd)
    key_rd = json.loads((w_rd / '_internal' / 'key.json').read_text(encoding='ascii'))
    redrawn_clips = sum(1 for t in key_rd['trials'] for r in t['dither_redraws'] if r > 0)
    total_redraws = sum(sum(t['dither_redraws']) for t in key_rd['trials'])
    assert redrawn_clips >= 1 and total_redraws >= redrawn_clips
    assert any(('dither_redraws=%d' % redrawn_clips) in ln for ln in lines_rd)
    # Zero post-dither rails in zips
    s1_names = ['%s_%d.wav' % (t['trial'], k) for t in key_rd['trials'] if t['sitting'] == 1 for k in (1, 2)]
    _check_zip_wavs(w_rd / 'kit' / 'sitting1.zip', s1_names)

    # Restore clean committed custody before failure tests
    cust.write_bytes(orig_cust_bytes)

    # 2. Pre-dither rail sample (32767) in excerpt S fade-in region -> caught by pre-dither B5 check, writes nothing
    w_b5 = tmp_path / 'w_b5'
    shutil.copytree(w0, w_b5)
    first_npz = sorted((w_b5 / '_internal' / 'clips').glob('*.npz'))[0]
    with np.load(first_npz, allow_pickle=False) as z:
        d = {k: np.array(z[k]) for k in z.files}
    d['s'][100] = 32767
    np.savez(first_npz, **d)
    lines_b5 = []
    rc_b5 = LSN.main(
        ['kit', '--work', str(w_b5), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--skip-b9', '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_b5.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_b5 == K.EXIT_REFUSAL and any('B5' in ln and 'pre-dither rail' in ln for ln in lines_b5)
    assert 'nothing is written for the owner' in lines_b5
    assert not (w_b5 / 'kit').exists() and not (w_b5 / '_internal' / 'key.json').exists()

    # 3. B9 failure (mismatching estimator_fn on B9 excerpt) -> stops with B9 and writes nothing
    w_b9 = tmp_path / 'w_b9'
    shutil.copytree(w0, w_b9)
    lines_b9 = []
    rc_b9 = LSN.main(
        ['kit', '--work', str(w_b9), '--out-root', str(night.out), '--repo-root', str(night.repo),
         '--custody', str(cust), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines_b9.append, probe_fn=_ok_probe, panel_clips_fn=_stub_panel_fn,
        estimator_fn=lambda *args: np.ones(int(args[-1]) * K.SAMPLES_PER_GROUP, dtype=np.int16) * 77,
        free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_b9 == K.EXIT_REFUSAL and any('B9' in ln for ln in lines_b9)
    assert not (w_b9 / 'kit').exists() and not (w_b9 / '_internal' / 'key.json').exists()

    # 4. B11 tracked work dir guard & tracked wav guard
    tracked_w = night.repo / K.M1_REL / 'results' / 'listen' / 'bad_work'
    tracked_w.mkdir(parents=True, exist_ok=True)
    lines_b11 = []
    rc_b11 = LSN.main(
        ['kit', '--work', str(tracked_w), '--repo-root', str(night.repo),
         '--custody', str(cust), '--skip-b9'],
        out=lines_b11.append, probe_fn=_ok_probe, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_b11 == K.EXIT_REFUSAL and any('B11' in ln for ln in lines_b11)

    wav_tr = night.repo / K.M1_REL / 'results' / 'listen' / 'bad.wav'
    wav_tr.write_bytes(b'RIFF')
    _git_commit_paths(night.repo, [str(wav_tr.relative_to(night.repo))], 'tracked wav', '2026-12-08T19:06:00Z')
    lines_wav = []
    rc_wav = LSN.main(
        ['kit', '--work', str(w0), '--repo-root', str(night.repo), '--custody', str(cust), '--skip-b9'],
        out=lines_wav.append, probe_fn=_ok_probe, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_wav == K.EXIT_REFUSAL and 'nothing is written for the owner' in lines_wav


# ----------------------------------------------------------------------------------------------------------------
# Section 13.3 kit --pilot: zero registered files read, B2 determinism, B5 rail stop, optional real streams
# ----------------------------------------------------------------------------------------------------------------
def test_kit_pilot_zero_registered_data_b2_b5(tmp_path):
    # Minimal git repo with ONLY LISTEN-SESSION-SPEC.md committed (zero manifests, zero custody, zero outroot)
    pil_repo = tmp_path / 'pilot_only_repo'
    m1_dir = pil_repo / K.M1_REL
    m1_dir.mkdir(parents=True)
    spec_dst = m1_dir / 'LISTEN-SESSION-SPEC.md'
    spec_dst.write_bytes((REPO / K.SPEC_REL).read_bytes())
    subprocess.run(['git', '-C', str(pil_repo), 'init', '-q'], check=True)
    _git_commit_paths(pil_repo, [K.SPEC_REL], 'spec only', '2026-12-08T16:00:00Z')

    wp1 = tmp_path / 'wp1'
    wp2 = tmp_path / 'wp2'
    lines1, lines2 = [], []
    rc1 = LSN.main(
        ['kit', '--pilot', '--work', str(wp1), '--repo-root', str(pil_repo)],
        out=lines1.append, panel_clips_fn=_stub_panel_fn, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    rc2 = LSN.main(
        ['kit', '--pilot', '--work', str(wp2), '--repo-root', str(pil_repo)],
        out=lines2.append, panel_clips_fn=_stub_panel_fn, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc1 == K.EXIT_OK and rc2 == K.EXIT_OK

    for rel in (
        'kit/pilot.zip', 'kit/owner-sheet-pilot.txt', 'kit/answers-pilot-template.csv',
        '_internal/pilot-key.json', '_internal/pilot-trial-order.json',
    ):
        assert (wp1 / rel).read_bytes() == (wp2 / rel).read_bytes(), rel

    pkey = json.loads((wp1 / '_internal' / 'pilot-key.json').read_text(encoding='ascii'))
    assert pkey['pilot'] is True and len(pkey['trials']) == 24
    p_names = ['%s_%d.wav' % (t['trial'], k) for t in pkey['trials'] for k in (1, 2)]
    assert len(p_names) == 48
    p_wavs = _check_zip_wavs(wp1 / 'kit' / 'pilot.zip', p_names)

    # PI pairs differ (independent dither) within 2 LSB
    for t in [x for x in pkey['trials'] if x['kind'] == 'PI']:
        a = p_wavs['%s_1.wav' % t['trial']].astype(np.int32)
        b = p_wavs['%s_2.wav' % t['trial']].astype(np.int32)
        assert not np.array_equal(a, b) and int(np.max(np.abs(a - b))) <= 2

    # Separate files outside zip
    sheet_p = (wp1 / 'kit' / 'owner-sheet-pilot.txt').read_bytes()
    assert sheet_p.isascii() and b'\r' not in sheet_p and b'answers-pilot.csv' in sheet_p
    ans_p = (wp1 / 'kit' / 'answers-pilot-template.csv').read_bytes()
    rows_p = list(csv.reader(io.StringIO(ans_p.decode('ascii'))))
    assert rows_p[0] == ['trial', 'sitting', 'answer', 'saved_utc', 'note'] and len(rows_p) == 25

    # --pilot --attempt 2 refused
    rc_a2 = LSN.main(
        ['kit', '--pilot', '--attempt', '2', '--work', str(tmp_path / 'wpa2'), '--repo-root', str(pil_repo)],
        out=lambda _l: None, panel_clips_fn=_stub_panel_fn, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_a2 == K.EXIT_REFUSAL

    # B5 rail sample (-32768) in pilot panel clip stops cleanly and writes nothing
    def _rail_pilot_panel(r, w):
        rows = _stub_panel_fn(r, w)
        rows[0]['ref'][100] = -32768
        return rows

    w_rail = tmp_path / 'wp_rail'
    lines_r = []
    rc_r = LSN.main(
        ['kit', '--pilot', '--work', str(w_rail), '--repo-root', str(pil_repo)],
        out=lines_r.append, panel_clips_fn=_rail_pilot_panel, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc_r == K.EXIT_REFUSAL and any('B5' in ln for ln in lines_r)
    assert not (w_rail / 'kit').exists()


@pytest.mark.skipif(not PILOT_STREAM_SENTINEL.is_file(), reason='development streams absent')
def test_kit_pilot_real_streams_cached(tmp_path):
    if (REPO / LP.PILOT_ANSWERS_REL).exists():
        pytest.skip('pilot answers already committed/present in repo')
    w_real = tmp_path / 'wp_real'
    w_real2 = tmp_path / 'wp_real2'
    lines, lines2 = [], []
    rc = LSN.main(
        ['kit', '--pilot', '--work', str(w_real), '--repo-root', str(REPO),
         '--cache-dir', str(PILOT_CACHE), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines.append, probe_fn=_ok_probe, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    rc2 = LSN.main(
        ['kit', '--pilot', '--work', str(w_real2), '--repo-root', str(REPO),
         '--cache-dir', str(PILOT_CACHE), '--allow-unpinned-wrapper',
         '--driver-python', str(REPO / LP.DRIVER_PY_REL),
         '--solver-python', str(REPO / LP.SOLVER_PY_REL)],
        out=lines2.append, probe_fn=_ok_probe, free_bytes_fn=lambda _p: 30 * (1024 ** 3),
    )
    assert rc == K.EXIT_OK, '\n'.join(lines)
    assert rc2 == K.EXIT_OK, '\n'.join(lines2)
    assert (w_real / 'kit' / 'pilot.zip').read_bytes() == (w_real2 / 'kit' / 'pilot.zip').read_bytes()
    assert (w_real / '_internal' / 'pilot-key.json').read_bytes() == (w_real2 / '_internal' / 'pilot-key.json').read_bytes()
    pkey = json.loads((w_real / '_internal' / 'pilot-key.json').read_text(encoding='ascii'))
    p_names = ['%s_%d.wav' % (t['trial'], k) for t in pkey['trials'] for k in (1, 2)]
    _check_zip_wavs(w_real / 'kit' / 'pilot.zip', p_names)
