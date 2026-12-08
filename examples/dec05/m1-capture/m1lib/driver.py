"""Analysis driver for M1 blocks and the Dec-4 dry run (ANALYSIS-SPEC 0.5, 6.1 to 6.10, 7).

Composes the accepted step-1..4 modules (cells, clock, arrival, merge, keys, replay, checks, dryrun) with the
preflight/manifest modules (manifest, canary). Nothing here modifies committed data, BLOCKDIR or pinned files.
Importing this module has no side effects.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np

from m1lib import arrival as ar
from m1lib import canary as cn
from m1lib import cells as cl
from m1lib import checks as ck
from m1lib import clock as clk
from m1lib import constants as C
from m1lib import contract
from m1lib import coverage as cv
from m1lib import drift as dr
from m1lib import dryrun
from m1lib import keys as keymod
from m1lib import manifest as mf
from m1lib import merge as mg
from m1lib import replay as rp
from m1lib.contract import Refusal


class _PartialStop(Exception):
    """Raised internally when the 3 h block wall budget is exceeded mid-frequency."""

    def __init__(self, stage):
        self.stage = stage
        super().__init__(stage)


def _check_budget(clock_fn, t_start, limit_s, stage):
    if limit_s is not None and (clock_fn() - t_start) > float(limit_s):
        raise _PartialStop(stage)


# ----------------------------------------------------------------------------------------------------------------
# CLI parsing (6.1: no --span, no --freqs)
# ----------------------------------------------------------------------------------------------------------------
def build_arg_parser():
    ap = argparse.ArgumentParser(
        description='Analyse a committed M1 block or the Dec-4 development dry run (ANALYSIS-SPEC 6.1).'
    )
    ap.add_argument('--manifest', type=Path, help='path to committed blocks/<block_id>/manifest.json')
    ap.add_argument('--block', type=Path, help='path to BLOCKDIR holding raw cell WAVs')
    ap.add_argument('--dry-run-dec4', action='store_true', help='run the end-to-end Dec-4 development pair (6.9)')
    ap.add_argument('--out', type=Path, required=True, help='output directory OUT')
    ap.add_argument('--jobs', type=int, choices=(1, 2), default=1, help='per-cell worker processes (1 or 2)')
    ap.add_argument('--keep-strace', action='store_true', help='keep OUT/cells/<stem>/timing/strace.log')
    ap.add_argument('--allow-recording-load', action='store_true', help='allow run while record_ubersdr_iq.py is running')
    ap.add_argument('--attempt', type=int, choices=(1, 2), default=1, help='analysis attempt (1 or 2)')
    ap.add_argument('--first-report', type=Path, help='path to attempt-1 report.json (required with --attempt 2)')
    ap.add_argument('--run-c9', action='store_true', help='run batch comparison check C9 (first block of frequency)')
    return ap


def validate_cli_args(args, parser):
    if args.dry_run_dec4:
        if args.manifest is not None or args.block is not None:
            parser.error('--dry-run-dec4 cannot be combined with --manifest or --block')
    else:
        if args.manifest is None or args.block is None:
            parser.error('--manifest and --block are required unless --dry-run-dec4 is set')


# ----------------------------------------------------------------------------------------------------------------
# refusal R11 (--attempt 2)
# ----------------------------------------------------------------------------------------------------------------
def _candidate_second_reports(out_dir, first_report_path, existing_second_reports):
    candidates = []
    seen = set()

    def _add(p):
        rp = Path(p).resolve()
        if rp not in seen:
            seen.add(rp)
            candidates.append(Path(p))

    for sec in (existing_second_reports or ()):
        _add(sec)
    out_p = Path(out_dir)
    _add(out_p / 'report.json')
    for parent in (out_p.parent, Path(first_report_path).resolve().parent.parent):
        if parent.is_dir():
            for d in sorted(parent.iterdir()):
                if d.is_dir():
                    _add(d / 'report.json')
    return candidates


def check_r11(attempt, first_report_path, *, manifest, spec_sha256, out_dir,
              pins_info=None, existing_second_reports=None):
    """Refusal R11 (6.4, 6.10): validate attempt-2 re-analysis preconditions before running anything."""
    if int(attempt) == 1:
        if first_report_path is not None:
            raise Refusal(['R11', 'first_report_with_attempt1'],
                          {'what': '--first-report is only valid with --attempt 2'}, run_level=True)
        return None, None
    if first_report_path is None:
        raise Refusal(['R11', 'first_report_missing'], {'what': '--attempt 2 requires --first-report'}, run_level=True)
    fpath = Path(first_report_path)
    if not fpath.is_file():
        raise Refusal(['R11', 'first_report_missing'], {'path': str(fpath)}, run_level=True)
    if fpath.parent.resolve() == Path(out_dir).resolve():
        raise Refusal(['R11', 'same_out_dir'],
                      {'what': 'attempt 2 must write to a separate OUT directory', 'out': str(out_dir)}, run_level=True)
    fraw = fpath.read_bytes()
    fsha = contract.sha256_bytes(fraw)
    try:
        rep1 = json.loads(fraw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise Refusal(['R11', 'first_report_malformed'], {'what': str(exc)}, run_level=True)
    if not isinstance(rep1, dict):
        raise Refusal(['R11', 'first_report_malformed'], {'what': 'first report is not a JSON object'}, run_level=True)
    if rep1.get('attempt') != 1:
        raise Refusal(['R11', 'reanalysis_limit'],
                      {'what': 'attempt 2 may only rerun attempt 1 (REANALYSIS_MAX=1)', 'attempt': rep1.get('attempt')},
                      run_level=True)
    if rep1.get('spec_sha256') != spec_sha256:
        raise Refusal(['R11', 'spec_sha256_mismatch'],
                      {'first_spec': rep1.get('spec_sha256'), 'current_spec': spec_sha256}, run_level=True)
    if rep1.get('constants') != contract.CONSTANTS:
        raise Refusal(['R11', 'constants_mismatch'], {'what': 'first report constants differ'}, run_level=True)
    if pins_info is not None:
        p1 = rep1.get('pins')
        if not isinstance(p1, dict) or p1.get('hard_pins') != pins_info.get('hard_pins'):
            raise Refusal(['R11', 'pin_mismatch'],
                          {'what': 'first report pins differ from current pins'}, run_level=True)
    if rep1.get('canary') is None:
        raise Refusal(['R11', 'first_report_failed'], {'what': 'first report has null canary'}, run_level=True)

    bpath = fpath.parent / 'block.json'
    if not bpath.is_file():
        raise Refusal(['R11', 'first_report_wrong_block'], {'what': 'sibling block.json missing', 'path': str(bpath)},
                      run_level=True)
    try:
        b1 = json.loads(bpath.read_bytes().decode('utf-8'))
    except (ValueError, UnicodeDecodeError) as exc:
        raise Refusal(['R11', 'first_report_wrong_block'], {'what': str(exc)}, run_level=True)
    if not isinstance(b1, dict) or b1.get('manifest') != manifest:
        raise Refusal(['R11', 'first_report_wrong_block'], {'what': 'first report is not for this block manifest'},
                      run_level=True)

    freqs = rep1.get('frequencies')
    if not isinstance(freqs, dict) or not freqs:
        raise Refusal(['R11', 'first_report_malformed'], {'what': 'first report has no frequencies'}, run_level=True)
    partials = []
    for k, entry in sorted(freqs.items()):
        if entry.get('valid') is False:
            raise Refusal(['R11', 'void_frequency_never_rerun'], {'frequency': k, 'reasons': entry.get('reasons')},
                          run_level=True)
        if entry.get('partial') is True:
            partials.append(k)
        elif entry.get('stage') != 'done' or entry.get('reasons'):
            raise Refusal(['R11', 'first_report_failed'], {'frequency': k, 'entry': entry}, run_level=True)
    if not partials:
        raise Refusal(['R11', 'no_partial_frequency'], {'what': 'first report has no partial=true frequency'},
                      run_level=True)
    f_res = fpath.resolve()
    for sp in _candidate_second_reports(out_dir, fpath, existing_second_reports):
        if sp.is_file() and sp.resolve() != f_res:
            try:
                sd = json.loads(sp.read_bytes().decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                sd = None
            if isinstance(sd, dict) and sd.get('attempt') == 2 and sd.get('rerun_of') == fsha:
                raise Refusal(['R11', 'reanalysis_limit'], {'what': 'second report already exists', 'path': str(sp)},
                              run_level=True)
    return fsha, rep1


# ----------------------------------------------------------------------------------------------------------------
# real Dream helpers (cold pass, timing pass, C5 prefix spot check)
# ----------------------------------------------------------------------------------------------------------------
def default_cold_runner(repo_root, wav_path, rx_dir, python_exe=None, wall_limit_s=C.CELL_WALL_LIMIT_S):
    """Run scripts/receive_drm_iq.py on one WAV under nice -n 10; return {'exit_code', 'killed'}."""
    rx_dir = Path(rx_dir)
    if rx_dir.exists():
        shutil.rmtree(rx_dir)
    rx_dir.parent.mkdir(parents=True, exist_ok=True)
    py = str(python_exe or sys.executable)
    cmd = ['nice', '-n', '10', py, '-B', str(Path(repo_root) / 'scripts' / 'receive_drm_iq.py'),
           str(wav_path), str(rx_dir)]
    proc = subprocess.Popen(cmd, cwd=str(repo_root), env=cn.deterministic_env(),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        rc = proc.wait(timeout=wall_limit_s)
        return {'exit_code': int(rc), 'killed': False}
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, 9)
        proc.wait()
        return {'exit_code': None, 'killed': True}


def default_timing_runner(repo_root, wav_path, rx_dir, timing_dir, wall_limit_s=C.CELL_WALL_LIMIT_S):
    """Wrap arrival.run_timing_pass using canonical realpaths so strace -y paths always match."""
    wav_real = os.path.realpath(wav_path)
    return ar.run_timing_pass(str(repo_root), wav_real, str(rx_dir), str(timing_dir), wall_limit_s)


def _write_wav_prefix(src_wav, dst_wav, n_pairs):
    n_pairs = int(n_pairs)
    data_bytes = n_pairs * 4
    with open(src_wav, 'rb') as fh:
        fh.seek(C.WAV_HEADER_BYTES)
        pcm = fh.read(data_bytes)
    if len(pcm) != data_bytes:
        raise ValueError('prefix length %d exceeds WAV PCM payload of %s' % (n_pairs, src_wav))
    header = struct.pack(
        '<4sI4s4sIHHIIHH4sI',
        b'RIFF', 36 + data_bytes, b'WAVE', b'fmt ', 16, 1, 2,
        C.SAMPLE_RATE_HZ, C.SAMPLE_RATE_HZ * 4, 4, 16, b'data', data_bytes,
    )
    Path(dst_wav).write_bytes(header + pcm)


def default_dream_prefix_factory(repo_root, wav_by_stem, rx_by_stem):
    """Factory run_dream_for(stem) -> run_dream(n_pairs) -> record count for checks.c5_pairs."""
    dream = Path(repo_root) / 'build' / 'dream-src' / 'dream'

    def run_dream_for(stem):
        src_wav = wav_by_stem[stem]
        ini_src = Path(rx_by_stem[stem]) / 'rf' / 'Dream.ini'

        def run_dream(n_pairs):
            with tempfile.TemporaryDirectory() as td:
                tdir = Path(td)
                pwav = tdir / 'prefix.wav'
                msc = tdir / 'msc.bin'
                shutil.copyfile(ini_src, tdir / 'Dream.ini')
                _write_wav_prefix(src_wav, pwav, n_pairs)
                env = dict(cn.deterministic_env(), QT_QPA_PLATFORM='offscreen',
                           KCBS_DUMP_MSC=str(msc), DREAM_FILE_OFFLINE='1')
                cmd = ['nice', '-n', '10', str(dream), '-c', '6', '--sigsrate', '48000',
                       '-m', '1', '-f', str(pwav), '--mlciter', '1']
                subprocess.run(cmd, cwd=str(tdir), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
                if not msc.is_file():
                    return 0
                return msc.stat().st_size // C.RECORD_BYTES

        return run_dream

    return run_dream_for


# ----------------------------------------------------------------------------------------------------------------
# per-cell execution & deterministic outputs
# ----------------------------------------------------------------------------------------------------------------
def _json_safe(value):
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, np.ndarray):
        return _json_safe(value.tolist())
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    return value


def _write_json(path, obj):
    raw = contract.dumps_json(_json_safe(obj)).encode('ascii')
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(raw)
    return contract.sha256_bytes(raw)


def _receiver_m8_status(pins_info):
    hard = (pins_info or {}).get('hard_pins') or {}
    if 'examples/dec05/m1-capture/receiver_m8.py' in hard:
        return 'receiver_m8: rule RF gated on margin8 (pinned)'
    return 'receiver as built: role-1 fill not gated on margin8'


def _last_window_s7_note():
    return (
        'Last non-edge window keeps all 250 groups and loses 10 to 12 tail groups (4.0 to 4.8 pct) to S7 '
        'because record_loop_grid.sh stops GUARD_S = 10 s early and covered(c) requires T(c) + Kd + COVER_TAIL_S (0.8 s).'
    )


def _precompute_labels(sources, b0_ms, b1_ms, frequency_khz):
    """Step 3 of 0.5: compute labels_<kHz>.json before replay forward pass runs."""
    windows = clk.block_windows(b0_ms, b1_ms)
    in_window = set()
    for w in windows:
        in_window.update(clk.window_counters(w.index))
    pre_merge = mg.merge_frequency(sources)
    units = {(c, p): np.frombuffer(du, dtype=np.uint8) for c, g in pre_merge.groups.items() for p, du in g.du_any.items()}
    label_rows, _label_outside = clk.label_rows(units, windows)
    programmes = clk.programmes_non_edge(label_rows)
    units_outside = sum(1 for (c, _p) in units if c not in in_window)
    mm = clk._mode_mix()
    doc = _json_safe({
        'frequency_khz': int(frequency_khz),
        'windows': label_rows,
        'programmes': programmes,
        'thresholds': {
            'MUSIC_SHARE': mm.MUSIC_SHARE,
            'FAMILY_SHARE': mm.FAMILY_SHARE,
            'MIN_WORDS': mm.MIN_WORDS,
            'MIN_PROGRAMME_WINDOWS': mm.MIN_PROGRAMME_WINDOWS,
            'WINDOW_S': clk.W_MS // 1000,
        },
        'units_outside_block': units_outside,
    })
    return doc


def _freq_output_names(khz):
    khz = int(khz)
    return (
        'keys_%d.npz' % khz,
        'units_%d.npz' % khz,
        'units_%d.json' % khz,
        'groups_%d.csv' % khz,
        'labels_%d.json' % khz,
        'coverage_%d.json' % khz,
        'drift_%d.json' % khz,
    )


def _remove_freq_outputs(out_dir, khz):
    out_dir = Path(out_dir)
    for name in _freq_output_names(khz):
        p = out_dir / name
        if p.is_file():
            p.unlink()


def _cell_wav_record(cell_entry, block_dir, dry_run=False, repo_root=None):
    stem = cell_entry['stem']
    if dry_run:
        di = dryrun.load_dev_inputs()[stem]
        root = Path(repo_root) if repo_root is not None else dryrun.REPO
        wav_path = root / di['wav']
        rec_path = root / di['receipt']
        csv_path = None
    else:
        wav_path = Path(block_dir) / (stem + '.wav')
        rec_path = Path(block_dir) / (stem + '.wav.json')
        csv_candidate = Path(block_dir) / (stem + '.wav.timing.csv')
        csv_path = csv_candidate if csv_candidate.is_file() else None
    cid = cl.parse_stem(stem)
    receipt = cl.load_receipt(rec_path) if rec_path.is_file() else None
    chk = cl.check_wav(str(wav_path), receipt)
    csv_bad = None
    rows = None
    if csv_path is not None and csv_path.is_file():
        try:
            rows = clk.read_timing_csv(str(csv_path))
        except (clk.ClockMapError, ValueError) as exc:
            csv_bad = str(exc)
    if receipt is not None:
        sample_pairs = int(receipt['sample_pairs'])
    else:
        sample_pairs = max(0, (wav_path.stat().st_size - C.WAV_HEADER_BYTES) // 4)
    sel = clk.select_clock_map(receipt=receipt, rows=rows, stamp=cid.stamp, wav_sample_pairs=sample_pairs)
    if csv_bad is not None and 'csv_unusable' not in sel.flags:
        sel = clk.ClockSelection(sel.clock, list(sel.flags) + ['csv_unusable'], (False, [csv_bad]))
    return {
        'entry': cell_entry,
        'cid': cid,
        'wav_path': wav_path,
        'rec_path': rec_path if rec_path.is_file() else None,
        'csv_path': csv_path,
        'receipt': receipt,
        'wav_check': chk,
        'csv_rows': rows,
        'sample_pairs': sample_pairs,
        'clock_sel': sel,
    }


def _block_cell_meta(rec):
    e = rec['entry']
    chk = rec['wav_check']
    sel = rec['clock_sel']
    rec_json = rec['receipt'] or {}
    return {
        'stem': e['stem'],
        'site': e['site'],
        'khz': e['khz'],
        'wav_bytes': e['wav_bytes'],
        'wav_sha256': e['wav_sha256'],
        'receipt_sha256': e['receipt_sha256'],
        'timing_csv_sha256': e['timing_csv_sha256'],
        'iq_pcm_sha256': rec_json.get('iq_pcm_sha256'),
        'sample_pairs': rec['sample_pairs'],
        'v1': chk.v1,
        'v2': chk.v2,
        'v3': chk.v3,
        'v4': sel.v4,
        'excluded': chk.excluded,
        'state': chk.state,
        'reasons': list(chk.reasons),
    }


def _sidecar_cells_from_manifest(manifest, valid_stems, out_dir, rx_dirs):
    out = []
    for entry in manifest['cells']:
        stem = entry['stem']
        if stem not in valid_stems:
            continue
        rx = rx_dirs[stem]
        du_p = rx / 'transport' / 'data_units.npz'
        msc_p = rx / 'rf' / 'msc.bin'
        if not du_p.is_file() or not msc_p.is_file():
            continue
        out.append({
            'stem': stem,
            'wav_sha256': entry['wav_sha256'],
            'receipt_sha256': entry['receipt_sha256'],
            'timing_csv_sha256': entry['timing_csv_sha256'],
            'data_units_npz_sha256': contract.sha256_file(du_p),
            'msc_bin_sha256': contract.sha256_file(msc_p),
        })
    return out


# ----------------------------------------------------------------------------------------------------------------
# main driver entry point
# ----------------------------------------------------------------------------------------------------------------
def run_block(
    *,
    repo_root=None,
    manifest_path=None,
    block_dir=None,
    out_dir,
    dry_run=False,
    jobs=1,
    keep_strace=False,
    allow_recording_load=False,
    attempt=1,
    first_report=None,
    run_c9=False,
    # seams for tests and reproducibility
    git=None,
    require_git=True,
    pins_path=None,
    expected_spec_sha256=None,
    list_processes=None,
    free_bytes_fn=None,
    version_getter=None,
    canary_fn=None,
    cold_runner=None,
    timing_runner=None,
    dream_prefix_factory=None,
    solver=None,
    role0_flags=None,
    decoder=None,
    batch_solver=None,
    reuse_rx_dir=None,
    wall_clock=None,
    block_wall_limit_s=C.BLOCK_WALL_LIMIT_S,
    existing_second_reports=None,
    python_exe=None,
    model=None,
):
    """Run full ANALYSIS-SPEC 0.5 / 6.1-6.10 pipeline for a block or dry run.

    Raises Refusal (run_level=True) before writing OUT artifacts on any pre-flight refusal R1-R9 or R11.
    """
    t_total_start = time.perf_counter()
    wall_clock = wall_clock or time.monotonic
    t_budget_start = wall_clock()
    repo_root = Path(repo_root or dryrun.REPO)
    out_dir = Path(out_dir)

    # 1. Pre-flight refusals BEFORE writing anything into OUT
    cn.check_free_space(out_dir, free_bytes_fn=free_bytes_fn)
    cn.check_no_recorder_running(allow_recording_load=allow_recording_load, list_processes=list_processes)
    lib_info = cn.check_library_versions(version_getter=version_getter)
    spec_sha256 = cn.check_spec_sha256(
        repo_root, expected_spec_sha256=expected_spec_sha256, git=git, require_git=(require_git and not dry_run),
    )
    pins_info = cn.check_pins(repo_root, pins_path=pins_path)

    if dry_run:
        dryrun.require_inputs(dryrun.PAIR, repo=repo_root)
        manifest = dryrun.dry_run_manifest(dryrun.PAIR)
        mf.validate_manifest_dict(manifest)
        manifest_commit = None
        head_commit = (git or mf.GitRepo(repo_root)).head()
        reuse_rx_root = Path(reuse_rx_dir) if reuse_rx_dir is not None else (repo_root / 'work' / 'reflabel' / 'keyed')
        effective_run_c9 = True
    else:
        minfo = mf.load_committed_manifest(
            repo_root, manifest_path, block_dir, git=git, require_git=require_git,
        )
        manifest = minfo['manifest']
        manifest_commit = minfo['manifest_commit']
        head_commit = minfo['head_commit']
        reuse_rx_root = Path(reuse_rx_dir) if reuse_rx_dir is not None else None
        effective_run_c9 = bool(run_c9)

    first_report_sha, first_report_doc = check_r11(
        attempt, first_report, manifest=manifest, spec_sha256=spec_sha256,
        out_dir=out_dir, pins_info=pins_info, existing_second_reports=existing_second_reports,
    )

    if canary_fn is not None:
        canary_info = canary_fn(repo_root, out_dir)
    else:
        canary_info = cn.run_canary(repo_root, out_dir, python_exe=python_exe, keep_strace=keep_strace)

    out_dir.mkdir(parents=True, exist_ok=True)
    if dry_run:
        _write_json(out_dir / 'dry_run_manifest.json', manifest)

    # 2. Validate V1-V4 and write block.json BEFORE any cold or timing decoding
    cell_records = {
        c['stem']: _cell_wav_record(c, block_dir, dry_run=dry_run, repo_root=repo_root)
        for c in manifest['cells']
    }
    block_doc = {
        'block_id': manifest['block_id'],
        'manifest': manifest,
        'manifest_commit': manifest_commit,
        'head_commit': head_commit,
        'spec_sha256': spec_sha256,
        'pins': pins_info,
        'canary': canary_info,
        'cells': [_block_cell_meta(cell_records[c['stem']]) for c in manifest['cells']],
    }
    _write_json(out_dir / 'block.json', block_doc)

    # 3. Cold pass and timing pass per non-excluded cell (1.3, 2.2)
    b0_ms = clk.utc_to_ms(manifest['start_utc'])
    b1_ms = clk.utc_to_ms(manifest['end_utc'])
    cold_fn = cold_runner or (lambda s, w, rx: default_cold_runner(repo_root, w, rx, python_exe=python_exe))
    timing_fn = timing_runner or (lambda s, w, rx, td: default_timing_runner(repo_root, w, rx, td))

    cell_pass_info = {}
    rx_dirs = {}
    stems_sorted = [c['stem'] for c in manifest['cells']]

    def _run_one_cell(stem):
        rec = cell_records[stem]
        chk = rec['wav_check']
        cell_out = out_dir / 'cells' / stem
        rx_dir = cell_out / 'rx'
        timing_dir = cell_out / 'timing'
        cell_out.mkdir(parents=True, exist_ok=True)
        t_cold_wall = 0.0
        t_tim_wall = 0.0
        if chk.excluded:
            return {
                'stem': stem,
                'rx_dir': rx_dir,
                'cold_state': cl.ColdState(chk.state, list(chk.reasons), None),
                'timing_status': 'skipped_wav_invalid',
                'E': None,
                'n_msc_records': None,
                'msc_identity': 'not_applicable',
                'timing_msc': None,
                'cold_wall_s': t_cold_wall,
                'timing_wall_s': t_tim_wall,
            }
        # Cold pass (or validated reuse in dry-run)
        if reuse_rx_root is not None and (reuse_rx_root / stem / 'rx').is_dir():
            src_rx = reuse_rx_root / stem / 'rx'
            cold_state = cl.cold_pass_state(src_rx)
            effective_rx = src_rx
        else:
            t0 = time.perf_counter()
            c_res = cold_fn(stem, rec['wav_path'], rx_dir)
            t_cold_wall = time.perf_counter() - t0
            cold_state = cl.cold_pass_state(rx_dir, exit_code=c_res.get('exit_code'),
                                            killed=bool(c_res.get('killed')))
            effective_rx = rx_dir

        if cold_state.state != 'ok':
            return {
                'stem': stem,
                'rx_dir': effective_rx,
                'cold_state': cold_state,
                'timing_status': 'skipped_' + cold_state.state,
                'E': None,
                'n_msc_records': None,
                'msc_identity': 'not_applicable',
                'timing_msc': None,
                'cold_wall_s': t_cold_wall,
                'timing_wall_s': t_tim_wall,
            }

        cold_msc = effective_rx / 'rf' / 'msc.bin'
        n_rec = cold_msc.stat().st_size // C.RECORD_BYTES
        t0 = time.perf_counter()
        t_res = timing_fn(stem, rec['wav_path'], effective_rx, timing_dir)
        t_tim_wall = time.perf_counter() - t0
        t_stat = t_res.get('status', 'failed')
        tmsc = timing_dir / 'msc.bin'
        strace_log = timing_dir / 'strace.log'
        E = None
        ident = 'not_applicable'
        if t_stat == 'ok':
            ident = ar.msc_identity(str(cold_msc), str(tmsc))
            if strace_log.is_file():
                try:
                    E = ar.parse_strace_file(str(strace_log), os.path.realpath(rec['wav_path']), os.path.realpath(tmsc))
                except Exception:
                    E = None
                    t_stat = 'parse_failed'
            else:
                t_stat = 'strace_missing'
        if not keep_strace and strace_log.is_file():
            strace_log.unlink()
        timing_dir.mkdir(parents=True, exist_ok=True)
        if E is not None:
            np.save(timing_dir / 'emit.npy', E)
        _write_json(timing_dir / 'timing.json', {
            'stem': stem,
            'status': t_stat,
            'msc_identity': ident,
            'records': int(len(E)) if E is not None else 0,
            'E_sha256': ar.e_sha256(E) if E is not None else None,
            'msc_sha256': contract.sha256_file(tmsc) if tmsc.is_file() else None,
        })
        return {
            'stem': stem,
            'rx_dir': effective_rx,
            'cold_state': cold_state,
            'timing_status': t_stat,
            'E': E,
            'n_msc_records': n_rec,
            'msc_identity': ident,
            'timing_msc': tmsc if tmsc.is_file() else None,
            'cold_wall_s': t_cold_wall,
            'timing_wall_s': t_tim_wall,
        }

    # Check partial budget BEFORE / DURING per-frequency processing (T25)
    freq_reports = {}
    runtime_freqs = {}
    partial_triggered = False

    # Process frequencies in deterministic ascending order; cold+timing run per frequency if needed,
    # while Kd resolution follows 2.4 block order over completed cells.
    # Run cold & timing per cell sequentially per frequency so T25 stops unfinished frequencies cleanly
    # and finished frequencies never exceed budget.
    if int(jobs) == 2:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = {}
            for khz in manifest['frequencies_khz']:
                if partial_triggered:
                    break
                f_stems = [c['stem'] for c in manifest['cells'] if int(c['khz']) == int(khz)]
                for s in f_stems:
                    futs[s] = pool.submit(_run_one_cell, s)
                for s in sorted(f_stems):
                    res_cell = futs[s].result()
                    cell_pass_info[s] = res_cell
                    rx_dirs[s] = res_cell['rx_dir']
                    if block_wall_limit_s is not None and (wall_clock() - t_budget_start) > float(block_wall_limit_s):
                        partial_triggered = True
                        break
    else:
        for khz in manifest['frequencies_khz']:
            if partial_triggered:
                break
            f_stems = [c['stem'] for c in manifest['cells'] if int(c['khz']) == int(khz)]
            for s in sorted(f_stems):
                res_cell = _run_one_cell(s)
                cell_pass_info[s] = res_cell
                rx_dirs[s] = res_cell['rx_dir']
                if block_wall_limit_s is not None and (wall_clock() - t_budget_start) > float(block_wall_limit_s):
                    partial_triggered = True
                    break

    # Step 2b: Check C5 across evaluated cells before labels & replay (7, 7.1)
    c5_cell_rows = []
    c5_pair_objs = []
    wav_by_stem = {s: cell_records[s]['wav_path'] for s in stems_sorted}
    ok_stems = [s for s in stems_sorted if s in cell_pass_info and cell_pass_info[s]['cold_state'].state == 'ok']

    for s in stems_sorted:
        if s not in cell_pass_info:
            continue
        pinfo = cell_pass_info[s]
        rec = cell_records[s]
        if rec['wav_check'].excluded:
            continue
        if pinfo['cold_state'].state != 'ok':
            c5_cell_rows.append(ck.c5_cell(s, 'not_applicable', None, rec['sample_pairs'], None))
            continue
        tmsc = pinfo['timing_msc']
        msc_bytes = tmsc.stat().st_size if (tmsc is not None and tmsc.is_file()) else None
        c5_r = ck.c5_cell(s, pinfo['msc_identity'], pinfo['E'], rec['sample_pairs'], msc_bytes)
        c5_cell_rows.append(c5_r)
        if pinfo['E'] is not None and len(pinfo['E']) >= 2 and c5_r['status'] == ck.PASS:
            c5_pair_objs.append(argparse.Namespace(
                stem=s, site=rec['cid'].site, khz=int(rec['cid'].khz), E=pinfo['E'], e_valid=True,
            ))

    completed_freqs = {
        int(khz) for khz in manifest['frequencies_khz']
        if all(c['stem'] in cell_pass_info for c in manifest['cells'] if int(c['khz']) == int(khz))
    }
    c5_pair_objs_filtered = [o for o in c5_pair_objs if int(o.khz) in completed_freqs]
    if dream_prefix_factory is not None:
        pref_fn = dream_prefix_factory(repo_root, wav_by_stem, rx_dirs)
    else:
        pref_fn = default_dream_prefix_factory(repo_root, wav_by_stem, rx_dirs)
    pair_res = ck.c5_pairs(c5_pair_objs_filtered, pref_fn) if c5_pair_objs_filtered else []
    block_c5 = ck.c5_block(c5_cell_rows, pair_res)

    # Prepare cells (Step 2b) and run C1 per frequency before resolving block Kd
    preps_by_stem = {}
    c1_by_freq = {}
    excluded_by_c1 = set()

    for khz in manifest['frequencies_khz']:
        f_cells = [c for c in manifest['cells'] if int(c['khz']) == int(khz)]
        f_stems = [c['stem'] for c in f_cells]
        if any(s not in cell_pass_info for s in f_stems):
            continue
        cell_inputs = []
        c1_inputs = []
        for c in f_cells:
            s = c['stem']
            rec = cell_records[s]
            pinfo = cell_pass_info[s]
            if rec['wav_check'].excluded:
                continue
            if pinfo['cold_state'].state != 'ok':
                c1_inputs.append((s, np.zeros(0, dtype=np.int64)))
                continue
            tr = pinfo['cold_state'].transport
            ci = ar.CellInput(
                stem=s, site=rec['cid'].site, khz=int(rec['cid'].khz),
                counters=tr.counters, phases=tr.phases, du=tr.du, provenance=tr.provenance,
                dump_path=str(rx_dirs[s] / 'rf' / 'msc.bin'), sample_pairs=rec['sample_pairs'],
                clock=rec['clock_sel'].clock, E=pinfo['E'], n_msc_records=pinfo['n_msc_records'],
                msc_identity=pinfo['msc_identity'],
            )
            cell_inputs.append(ci)
        voided_inputs = ck.c5_void_inputs(cell_inputs, block_c5)
        for ci in voided_inputs:
            prep = ar.prepare_cell(ci)
            preps_by_stem[ci.stem] = prep
            c1_inputs.append((ci.stem, prep.k_ns))
        c1_res = ck.c1_frequency(sorted(c1_inputs, key=lambda x: x[0]))
        c1_by_freq[int(khz)] = c1_res
        excluded_by_c1.update(ck.excluded_cells({'C1': c1_res}))

    # Resolve Kd across all active non-excluded cells of the block (2.4)
    kd_candidates = []
    for s in stems_sorted:
        if s in excluded_by_c1 or s not in cell_pass_info:
            continue
        rec = cell_records[s]
        if rec['wav_check'].excluded:
            continue
        own_kd = preps_by_stem[s].own_kd_ns if s in preps_by_stem else None
        kd_candidates.append((s, rec['cid'].site, int(rec['cid'].khz), own_kd))
    kd_choices = ar.resolve_kd(kd_candidates) if kd_candidates else {}

    arrivals_by_stem = {}
    for s, prep in preps_by_stem.items():
        if s not in excluded_by_c1:
            arrivals_by_stem[s] = ar.finish_cell(prep, kd_choices[s])

    # Write OUT/cells/<stem>/cell.json
    for s in stems_sorted:
        if s not in cell_pass_info:
            continue
        rec = cell_records[s]
        pinfo = cell_pass_info[s]
        cs = pinfo['cold_state']
        sel = rec['clock_sel']
        clock = sel.clock
        kd_c = kd_choices.get(s)
        arr = arrivals_by_stem.get(s)
        prep = preps_by_stem.get(s)
        offsets = {}
        if prep is not None:
            offsets = ar.tick_minus_record_offsets(
                prep.cell.counters[prep.rows], prep.cell.phases[prep.rows], prep.records.rec,
            )
        cell_doc = {
            'stem': s,
            'site': rec['cid'].site,
            'khz': int(rec['cid'].khz),
            'wav_excluded': bool(rec['wav_check'].excluded),
            'c1_excluded': s in excluded_by_c1,
            'cold_state': cs.state,
            'cold_flags': list(cs.flags),
            'timing_status': pinfo['timing_status'],
            'c5_void': s in block_c5['void_E_cells'] or block_c5['void_E_block'],
            'clock_tier': clock.tier if clock is not None else None,
            'clock_flags': list(sel.flags),
            'spans_ns': [list(sp) for sp in clock.spans()] if clock is not None else [],
            'breaks': list(getattr(clock, 'breaks', [])) if clock is not None else [],
            'kd_ns': int(kd_c.kd_ns) if kd_c is not None else None,
            'kd_source': kd_c.source if kd_c is not None else None,
            'kd_flags': list(kd_c.flags) if kd_c is not None else [],
            'arrival_tiers': ar.tier_counts(arr.tier) if arr is not None else {'A1': 0, 'A2': 0, 'A3': 0},
            'n_e_units': int(arr.n_e_units) if arr is not None else 0,
            'n_outlier': int(arr.n_outlier) if arr is not None else 0,
            'n_multi_record': int(arr.n_multi_record) if arr is not None else 0,
            'multi_dump': bool(arr.multi_dump) if arr is not None else False,
            'offsets': {str(k): int(v) for k, v in sorted(offsets.items())},
        }
        _write_json(out_dir / 'cells' / s / 'cell.json', cell_doc)

    # 4. Per-frequency labels -> replay -> scoring -> drift -> checks -> outputs
    loaded_model = model
    c9_total_excluded_wall = 0.0

    for khz in manifest['frequencies_khz']:
        khz = int(khz)
        f_cells = [c for c in manifest['cells'] if int(c['khz']) == khz]
        f_stems = [c['stem'] for c in f_cells]
        if any(s not in cell_pass_info for s in f_stems) or khz not in c1_by_freq:
            _remove_freq_outputs(out_dir, khz)
            freq_reports[str(khz)] = {
                'valid': True,
                'reasons': ['wall_limit_exceeded'],
                'partial': True,
                'stage': 'cold' if any(s not in cell_pass_info for s in f_stems) else 'timing',
                'outputs': {},
                'checks': {},
                'totals': {},
            }
            continue

        cold_states_freq = {}
        for s in f_stems:
            st = cell_pass_info[s]['cold_state'].state
            cold_states_freq[st] = cold_states_freq.get(st, 0) + 1

        c1_res = c1_by_freq[khz]
        freq_valid = bool(c1_res['valid'])
        freq_reasons = list(c1_res['reasons'])
        cur_stage = 'timing'

        sources = [arrivals_by_stem[s] for s in f_stems if s in arrivals_by_stem]
        coverage_cells = []
        for s in f_stems:
            if s in excluded_by_c1:
                continue
            rec = cell_records[s]
            if rec['wav_check'].excluded:
                continue
            clock = rec['clock_sel'].clock
            if clock is None or not clock.spans():
                continue
            kd_ns = kd_choices[s].kd_ns if s in kd_choices else C.KD_PRIOR_NS
            coverage_cells.append(clk.CoverageCell(s, clock.spans(), kd_ns))

        # Wrap solver & role0_flags with wall-budget check (no edit to m1lib/replay.py!)
        def _timed_solver(tails, mdl, **kw):
            _check_budget(wall_clock, t_budget_start, block_wall_limit_s, 'replay')
            fn = solver if solver is not None else keymod.frozen_module().solve_group
            return fn(tails, mdl, **kw)

        def _timed_audit(items, *rest):
            _check_budget(wall_clock, t_budget_start, block_wall_limit_s, 'replay')
            if role0_flags is not None:
                return role0_flags(items, *rest)
            dec = rest[0] if rest else None
            rf_real, d_real = keymod.real_audit()
            return rf_real(items, d_real if dec is None else dec)

        try:
            _check_budget(wall_clock, t_budget_start, block_wall_limit_s, cur_stage)
            # Step 3: write and hash labels_<kHz>.json BEFORE replay runs
            labels_doc_pre = _precompute_labels(sources, b0_ms, b1_ms, khz)
            pre_labels_sha = _write_json(out_dir / ('labels_%d.json' % khz), labels_doc_pre)
            cur_stage = 'labels'

            _check_budget(wall_clock, t_budget_start, block_wall_limit_s, cur_stage)
            if loaded_model is None:
                loaded_model = keymod.load_model(verify=True)
            cur_stage = 'replay'
            res = rp.replay_frequency(
                sources, b0_ms, b1_ms, coverage_cells, frequency_khz=khz, model=loaded_model,
                solver=_timed_solver, role0_flags=_timed_audit, decoder=decoder,
            )

            _check_budget(wall_clock, t_budget_start, block_wall_limit_s, 'scoring')
            cur_stage = 'scoring'
            cov_doc = rp.coverage_document(res, valid=freq_valid, reasons=freq_reasons, spec_sha256=spec_sha256)
            _check_budget(wall_clock, t_budget_start, block_wall_limit_s, 'drift')
            cur_stage = 'drift'
            drift_doc = rp.drift_document(res, valid=freq_valid, reasons=freq_reasons)

            # Check Step 3 label identity before writing outputs
            post_labels_raw = contract.dumps_json(rp.labels_document(res)).encode('ascii')
            if contract.sha256_bytes(post_labels_raw) != pre_labels_sha:
                raise AssertionError('pre-written labels_%d.json differs from replay labels' % khz)

            # Assemble Checks C1..C13 for this frequency
            s1_counters = [g.counter for w in res.block.windows for g in res.block.by_window[w.index] if g.status == 'S1']
            f_c4_cells = [
                ck.c4_cell_from_cell(preps_by_stem[s], arrivals_by_stem[s])
                for s in f_stems if s in arrivals_by_stem
            ]
            f_rec_min = None
            if any(c['multi_record_units'] for c in f_c4_cells):
                f_preps = [preps_by_stem[s] for s in f_stems if s in arrivals_by_stem]
                f_rec_min = ck.c4_rec_min_flips(f_preps, kd_choices, res.merge)

            f_c6_cells = []
            for s in f_stems:
                if s not in arrivals_by_stem:
                    continue
                rec = cell_records[s]
                prep = preps_by_stem[s]
                arr = arrivals_by_stem[s]
                if rec['clock_sel'].clock is not None and rec['clock_sel'].clock.tier == 'K1' and prep.e_mask.any():
                    receipt = rec['receipt']
                    k2 = None
                    if receipt is not None:
                        try:
                            k2 = clk.MapK2.from_receipt(receipt)
                        except clk.ClockMapError:
                            k2 = None
                    samples = prep.cell.E[prep.records.rec[prep.e_mask]]
                    f_c6_cells.append(ck.c6_cell(s, rec['clock_sel'].clock, k2, samples, ar.tier_counts(arr.tier)))

            c9_res = ck.c9_not_applicable('c9_not_requested')
            if effective_run_c9:
                t_c9 = time.perf_counter()
                if batch_solver is not None:
                    c9_res = ck.c9(res.merge, res.key_records(), batch_solver)
                else:
                    with tempfile.TemporaryDirectory() as c9_tmp:
                        bsolver = rp.real_batch_solver(loaded_model, c9_tmp)
                        c9_res = ck.c9(res.merge, res.key_records(), bsolver)
                c9_total_excluded_wall += (time.perf_counter() - t_c9)

            c11_rows = {'total': cov_doc['total'], 'music': cov_doc['music']}
            c11_rows.update({'label:' + k: v for k, v in cov_doc['label_classes'].items()})
            c11_rows.update({'prog:' + p['start_utc']: p for p in cov_doc['programmes']})

            c8_res = ck.c8(res.merge, sources)
            c13_res = ck.c13(sources, res.merge)
            f_c5_cells = [r for r in block_c5['cells'] if int(cell_records[r['stem']]['cid'].khz) == khz]
            f_c5_pairs = [p for p in block_c5['pairs'] if int(p['khz']) == khz]
            c5_freq = ck.c5_block(f_c5_cells, f_c5_pairs)
            if block_c5['void_E_block'] and not c5_freq['void_E_block']:
                c5_freq = dict(c5_freq, void_E_block=True, status=ck.FAIL,
                               failed_pairs=list(block_c5['failed_pairs']))

            checks_map = ck.assemble({
                'C1': c1_res,
                'C2': ck.c2_table(sources, s1_counters),
                'C3': ck.c3_pairs(sources),
                'C4': ck.c4_frequency(f_c4_cells, f_rec_min),
                'C5': c5_freq,
                'C6': ck.c6_frequency(f_c6_cells),
                'C7': ck.c7(drift_doc),
                'C8': c8_res,
                'C9': c9_res,
                'C10': ck.c10_deterministic(res.merge, s1_counters),
                'C11': ck.c11(c11_rows),
                'C12': ck.c12(cov_doc, res.label_rows, res.windows, res.block),
                'C13': c13_res,
            })

            side_cells = _sidecar_cells_from_manifest(
                manifest, {s for s in f_stems if s in arrivals_by_stem}, out_dir, rx_dirs,
            )
            outputs = rp.write_outputs(
                res, out_dir, sidecar_cells=side_cells, manifest_commit=manifest_commit,
                spec_sha256=spec_sha256, valid=freq_valid, reasons=freq_reasons,
            )
            cur_stage = 'done'

            tot = dict(cov_doc['total'])
            tot.update({
                'arrival_tier_counts': dict(c13_res['tier_counts']),
                'cold_pass_states': dict(sorted(cold_states_freq.items())),
                'multi_row_keys': {
                    'count': c8_res['counts']['multi_row_keys'],
                    'by_cell': dict(c8_res['multi_row_keys']),
                },
                'label_caveat': cv.caveat(
                    cov_doc['music']['music_qualified']['n'],
                    cov_doc['music']['music_qualified']['m'],
                ),
                'last_window_s7_note': _last_window_s7_note(),
                'a3_flips': c13_res['a3_flips'],
                'dry_run': bool(dry_run),
                'receiver_m8_status': _receiver_m8_status(pins_info),
            })

            freq_reports[str(khz)] = {
                'valid': freq_valid,
                'reasons': freq_reasons,
                'partial': False,
                'stage': 'done',
                'outputs': outputs,
                'checks': checks_map,
                'totals': tot,
            }
            runtime_freqs[str(khz)] = ck.c10_wall(
                res.latencies_s, max(0.0, (time.perf_counter() - t_total_start) - c9_total_excluded_wall),
            )

        except _PartialStop as ps:
            partial_triggered = True
            _remove_freq_outputs(out_dir, khz)
            freq_reports[str(khz)] = {
                'valid': True,
                'reasons': ['wall_limit_exceeded'],
                'partial': True,
                'stage': ps.stage,
                'outputs': {},
                'checks': {},
                'totals': {},
            }

    rerun_hash_match = None
    if int(attempt) == 2 and first_report_doc is not None:
        mismatches = []
        for k, prev_entry in sorted((first_report_doc.get('frequencies') or {}).items()):
            if prev_entry.get('partial') is False and prev_entry.get('stage') == 'done':
                cur_entry = freq_reports.get(k) or {}
                if cur_entry.get('outputs') != prev_entry.get('outputs'):
                    mismatches.append({'frequency': k, 'first': prev_entry.get('outputs'),
                                       'second': cur_entry.get('outputs')})
        rerun_hash_match = {'ok': not mismatches, 'mismatches': mismatches}

    absent_freqs = {
        str(f): 'not recorded' for f in mf.ALLOWED_FREQUENCIES
        if f not in [int(x) for x in manifest['frequencies_khz']]
    }
    report_doc = {
        'spec_sha256': spec_sha256,
        'constants': dict(contract.CONSTANTS),
        'pins': pins_info,
        'canary': canary_info,
        'frequencies': freq_reports,
        'absent_frequencies': absent_freqs,
        'numpy_version': lib_info['numpy_version'],
        'scipy_version': lib_info['scipy_version'],
        'allow_recording_load': bool(allow_recording_load),
        'attempt': int(attempt),
        'rerun_of': first_report_sha,
        'rerun_hash_match': rerun_hash_match,
        'dry_run': bool(dry_run),
    }
    _write_json(out_dir / 'report.json', report_doc)

    total_wall = time.perf_counter() - t_total_start
    runtime_doc = {
        'host': socket.gethostname(),
        'pid': os.getpid(),
        'python': platform.python_version(),
        'total_wall_s': float(total_wall),
        'total_wall_excl_c9_s': float(max(0.0, total_wall - c9_total_excluded_wall)),
        'c9_wall_s': float(c9_total_excluded_wall),
        'cells': {
            s: {'cold_wall_s': cell_pass_info[s]['cold_wall_s'], 'timing_wall_s': cell_pass_info[s]['timing_wall_s']}
            for s in sorted(cell_pass_info)
        },
        'frequencies': runtime_freqs,
    }
    (out_dir / 'runtime.json').write_bytes(contract.dumps_json(runtime_doc).encode('ascii'))
    return report_doc


def main(argv=None):
    ap = build_arg_parser()
    args = ap.parse_args(argv)
    validate_cli_args(args, ap)
    try:
        rep = run_block(
            manifest_path=args.manifest,
            block_dir=args.block,
            out_dir=args.out,
            dry_run=args.dry_run_dec4,
            jobs=args.jobs,
            keep_strace=args.keep_strace,
            allow_recording_load=args.allow_recording_load,
            attempt=args.attempt,
            first_report=args.first_report,
            run_c9=args.run_c9,
        )
    except Refusal as exc:
        print('REFUSED %s' % exc, file=sys.stderr)
        return 2
    summary = {
        k: {
            'valid': v['valid'],
            'partial': v['partial'],
            'stage': v['stage'],
            'reasons': v['reasons'],
        }
        for k, v in sorted(rep['frequencies'].items())
    }
    print(contract.dumps_json({'block_frequencies': summary, 'attempt': rep['attempt'], 'dry_run': rep['dry_run']}), end='')
    return 0
