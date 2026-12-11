"""Render phase (6.9 step 3) for the LISTEN generator: adapter keyed directory, solver chain,
wrapper-gated arm S, conceal-only arm C, estimator arm E, FLOOR(S), LR1 and B6-B9/B14 checks
(LISTEN-SESSION-SPEC.md sections 4, 6.9 step 3, 7.1, 7.3 B6-B9/B14, 7.4, 13.2 UT6/UT7/UT21/UT22).

When invoked under Python 3.13 / numpy 2.x (where frozen examples/dec03/syn/syn_listen.py hits an
OverflowError), solver scheduling and the estimator call delegate cleanly to driver_python (work/venv311)
under the B14 sitecustomize import-closure hook.

No registered data is touched at import time; importing this module has no side effects.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
import datetime as _dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

import numpy as np

from . import contract
from . import detnpz
from . import listen_audio as LA
from . import listen_constants as K
from . import listen_panel as LPN
from . import listen_pins as LP
from . import listen_select as LS
from . import listen_span as SP
from .contract import Refusal


def _utc_now_iso():
    return _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _ensure_sys_paths(repo_root):
    root = Path(repo_root).resolve()
    need = [
        str(root / 'scripts'),
        str(root / 'examples' / 'dec04' / 'scheduler'),
        str(root / K.M1_REL),
    ]
    for p in need:
        if p not in sys.path:
            sys.path.insert(0, p)


# ----------------------------------------------------------------------------------------------------------------
# 4.1 / B6: adapter keyed directory and padding rule
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class AdapterBundle:
    adapter_dir: Path
    counters: np.ndarray        # (N,) int64 distinct transport counters
    du3: np.ndarray             # (N, 3, 716) uint8
    present: np.ndarray         # (N, 3) bool
    ks16: np.ndarray            # (N, 16) uint8 (zero-padded where not in keys_<kHz>.npz)
    accepted: np.ndarray        # (N,) bool (False where not in keys_<kHz>.npz)
    first_counter: int
    frames0: np.ndarray
    keep0: np.ndarray
    stream_sha256: str
    facts_dict: dict            # serialized GroupFacts arrays for cross-process / in-process use
    statuses_by_counter: dict   # {counter: 'S1'..'S7'}


def _read_groups_subset(csv_path, c_lo, c_hi):
    rows = {}
    with open(csv_path, 'r', encoding='ascii', newline='') as fh:
        for r in csv.DictReader(fh):
            c = int(r['counter'])
            if c_lo <= c <= c_hi:
                rows[c] = r
    return rows


def build_adapter_dir(up, out_root, adapter_dir, repo_root):
    """Build the scheduler.load_keyed-compatible adapter directory for one programme span (4.1) and verify B6."""
    _ensure_sys_paths(repo_root)
    from group_key_audit import write_g192
    from keyed_listen import keyed_timeline
    import scheduler as sc

    bdir = Path(out_root) / up.prog.block_id
    khz = int(up.prog.frequency_khz)
    span = up.span

    units_path = bdir / ('units_%d.npz' % khz)
    keys_path = bdir / ('keys_%d.npz' % khz)
    groups_path = bdir / ('groups_%d.csv' % khz)

    grows = _read_groups_subset(groups_path, span.c_start, span.c_stop)
    statuses_by_counter = {c: r['status'] for c, r in grows.items()}

    with np.load(units_path, allow_pickle=False) as uz:
        u_c = uz['counters'].astype(np.int64)
        u_p = uz['phases'].astype(np.uint8)
        u_du = uz['du'].astype(np.uint8)
        u_held = uz['held'].astype(bool)

    mask = u_held & (u_c >= span.c_start) & (u_c <= span.c_stop)
    sel_idx = np.flatnonzero(mask)
    if sel_idx.size == 0:
        raise LS.BuildCheckFailed('B6', {'what': 'no held unit in span', 'block': up.prog.block_id, 'khz': khz})

    rows_u = sorted(
        ((int(u_c[i]), int(u_p[i]), u_du[i]) for i in sel_idx),
        key=lambda x: (x[0], x[1]),
    )
    t_c_sorted = np.array([x[0] for x in rows_u], dtype=np.int64)
    t_p_sorted = np.array([x[1] for x in rows_u], dtype=np.uint8)
    t_du_sorted = np.stack([x[2] for x in rows_u]).astype(np.uint8)

    if int(t_c_sorted[0]) != span.c_origin or int(t_c_sorted[-1]) != span.c_last:
        raise LS.BuildCheckFailed('B6', {
            'what': 'transport span endpoints mismatch origin rule',
            'got': (int(t_c_sorted[0]), int(t_c_sorted[-1])),
            'expected': (span.c_origin, span.c_last),
        })

    # B6: held phases per counter equal csv admitted bitmask over [c_start, c_stop]
    phase_bits = {}
    for c, p, _d in rows_u:
        phase_bits[c] = phase_bits.get(c, 0) | (1 << p)
    for c in range(span.c_start, span.c_stop + 1):
        gr = grows.get(c)
        if gr is not None and phase_bits.get(c, 0) != int(gr['admitted']):
            raise LS.BuildCheckFailed('B6', {
                'what': 'units held phases disagree with csv admitted bits',
                'counter': c, 'units_bits': phase_bits.get(c, 0), 'csv_admitted': int(gr['admitted']),
            })

    with np.load(keys_path, allow_pickle=False) as kz:
        k_c = kz['counters'].astype(np.int64)
        k_ks = kz['ks'].astype(np.uint8)
        k_acc = kz['accepted'].astype(bool)
        k_m8 = kz['margin8'].astype(np.float32)
        k_ch = kz['choice'].astype(np.int16) if 'choice' in kz.files else None
        k_m5 = kz['margin5'].astype(np.float32) if 'margin5' in kz.files else None
    key_idx = {int(c): i for i, c in enumerate(k_c.tolist())}

    by_cp = {(c, p): d for c, p, d in rows_u}
    distinct_c = sorted({c for c, _p, _d in rows_u})
    n_t = len(distinct_c)
    t_counters = np.array(distinct_c, dtype=np.int64)
    du3 = np.zeros((n_t, 3, 716), dtype=np.uint8)
    present = np.zeros((n_t, 3), dtype=bool)
    ks16 = np.zeros((n_t, 16), dtype=np.uint8)
    accepted = np.zeros(n_t, dtype=bool)

    f_counters, f_acc, f_m8, f_prov = [], [], [], []
    f_ch = [] if k_ch is not None else None
    f_m5 = [] if k_m5 is not None else None

    for i, c in enumerate(distinct_c):
        for p in range(3):
            if (c, p) in by_cp:
                du3[i, p] = by_cp[(c, p)]
                present[i, p] = True
        ki = key_idx.get(c)
        if ki is not None:
            ks16[i] = k_ks[ki]
            acc_val = bool(k_acc[ki])
            accepted[i] = acc_val
            f_counters.append(c)
            f_acc.append(acc_val)
            f_m8.append(float(k_m8[ki]))
            f_prov.append(grows[c]['prov'] if c in grows else '')
            if f_ch is not None:
                f_ch.append(int(k_ch[ki]))
            if f_m5 is not None:
                f_m5.append(float(k_m5[ki]))
        else:
            acc_val = False
            accepted[i] = False
        gr = grows.get(c)
        if gr is not None and int(acc_val) != int(gr['accepted']):
            raise LS.BuildCheckFailed('B6', {
                'what': 'accepted bit disagrees with groups csv',
                'counter': c, 'keys_accepted': acc_val, 'csv_accepted': int(gr['accepted']),
            })

    adapter_dir = Path(adapter_dir)
    (adapter_dir / 'transport').mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        adapter_dir / 'transport' / 'data_units.npz',
        counters=t_c_sorted, phases=t_p_sorted, du=t_du_sorted,
    )
    np.savez(
        adapter_dir / 'keys.npz',
        counters=t_counters, ks=ks16, accepted=accepted, present=present,
    )

    first, frames0, keep0, _kind = keyed_timeline(t_counters, du3, present, ks16, accepted, 'fill')
    if int(first) != span.c_origin:
        raise LS.BuildCheckFailed('B6', {
            'what': 'keyed_timeline first counter differs from span c_origin',
            'first': int(first), 'c_origin': span.c_origin,
        })
    probe = adapter_dir / '_probe_keyed.192'
    write_g192(probe, frames0, keep0)
    stream_sha = contract.sha256_file(probe)
    probe.unlink()

    rep_obj = {
        'transport': str((adapter_dir / 'transport').resolve()),
        'first_counter': int(first),
        'stream_sha256': stream_sha,
    }
    (adapter_dir / 'report.json').write_text(json.dumps(rep_obj, indent=1, sort_keys=True) + '\n', encoding='ascii')

    # Verify scheduler.load_keyed reproduces identical stream hash and c_origin (B6)
    loaded = sc.load_keyed(adapter_dir)
    if int(loaded['first']) != span.c_origin:
        raise LS.BuildCheckFailed('B6', {'what': 'scheduler.load_keyed first counter mismatch'})
    probe2 = adapter_dir / '_probe_load_keyed.192'
    write_g192(probe2, loaded['frames0'], loaded['keep0'])
    rebuilt_sha = contract.sha256_file(probe2)
    probe2.unlink()
    if rebuilt_sha != stream_sha:
        raise LS.BuildCheckFailed('B6', {'what': 'rebuilt keyed stream differs from recorded sha256'})

    facts_dict = {
        'counters': f_counters,
        'accepted': f_acc,
        'margin8': [repr(float(np.float32(v))) for v in f_m8],
        'prov': f_prov,
        'choice': f_ch,
        'margin5': None if f_m5 is None else [repr(float(np.float32(v))) for v in f_m5],
    }
    return AdapterBundle(
        adapter_dir=adapter_dir,
        counters=t_counters,
        du3=du3,
        present=present,
        ks16=ks16,
        accepted=accepted,
        first_counter=int(first),
        frames0=frames0,
        keep0=keep0,
        stream_sha256=stream_sha,
        facts_dict=facts_dict,
        statuses_by_counter=statuses_by_counter,
    )


def group_facts_from_dict(repo_root, facts_dict):
    """Instantiate receiver_m8.GroupFacts from serialized facts dict."""
    _ensure_sys_paths(repo_root)
    import receiver_m8 as rm
    m8 = np.array([float(x) for x in facts_dict['margin8']], dtype=np.float32)
    ch = None if facts_dict.get('choice') is None else np.array(facts_dict['choice'], dtype=np.int64)
    m5 = None if facts_dict.get('margin5') is None else np.array([float(x) for x in facts_dict['margin5']], dtype=np.float32)
    return rm.GroupFacts(
        facts_dict['counters'], facts_dict['accepted'], m8,
        prov=facts_dict.get('prov'), choice=ch, margin5=m5,
    )


# ----------------------------------------------------------------------------------------------------------------
# 4.2 item 2 / B14: hidden_listen_v2 solver chain + import closure check
# ----------------------------------------------------------------------------------------------------------------
def run_solver_chain(repo_root, adapter_dir, hidden_dir, pins_report, expected_stream_sha, *,
                     allow_unpinned_wrapper=False, extra_closure_allowed=(), closure_out=None):
    """Run pinned hidden_listen_v2.py --policies base via driver_python and solver_python under closure hook."""
    repo_root = Path(repo_root).resolve()
    adapter_dir = Path(adapter_dir).resolve()
    hidden_dir = Path(hidden_dir).resolve()
    hidden_dir.mkdir(parents=True, exist_ok=True)

    driver_py = pins_report.interpreters['driver_and_decoder_side']['executable']
    solver_py = pins_report.interpreters['solver_chain']['executable']
    v3_model = repo_root / LP.V3_MODEL_REL
    want_model_sha = pins_report.pins[LP.V3_MODEL_REL]
    if contract.sha256_file(v3_model) != want_model_sha:
        raise Refusal(['pin_mismatch', 'shipped_policy_not_buildable'], {'what': 'v3 model sha256 mismatch'}, run_level=True)

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        hook_dir = td_p / 'hook'
        c_out = Path(closure_out) if closure_out is not None else td_p / 'closure'
        c_out.mkdir(parents=True, exist_ok=True)
        LP.write_closure_hook(hook_dir)
        env = LP.deterministic_env(hook_dir=hook_dir, closure_out=c_out, repo_root=repo_root)

        cmd = [
            str(driver_py),
            str(repo_root / 'examples' / 'dec03' / 'live-v2' / 'hidden_listen_v2.py'),
            str(adapter_dir),
            str(hidden_dir),
            '--model', str(v3_model),
            '--python', str(solver_py),
            '--policies', 'base',
        ]
        proc = subprocess.run(cmd, cwd=str(repo_root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if proc.returncode != 0:
            raise RuntimeError('hidden_listen_v2 failed (%d): %s' % (
                proc.returncode, proc.stderr.decode('utf-8', 'replace'),
            ))

        hrep_path = hidden_dir / 'report.json'
        if not hrep_path.is_file():
            raise LS.BuildCheckFailed('B14', {'what': 'hidden solver report.json missing', 'dir': str(hidden_dir)})
        hrep = json.loads(hrep_path.read_text(encoding='ascii'))
        if hrep.get('keyed_stream_sha256') != expected_stream_sha:
            raise LS.BuildCheckFailed('B14', {
                'what': 'hidden solver keyed_stream_sha256 differs from adapter',
                'got': hrep.get('keyed_stream_sha256'), 'expected': expected_stream_sha,
            })
        if hrep.get('model_sha256') != want_model_sha:
            raise LS.BuildCheckFailed('B14', {
                'what': 'hidden solver model_sha256 differs from pinned v3 model',
                'got': hrep.get('model_sha256'), 'expected': want_model_sha,
            })

        reports = LP.verify_closure_dir(
            c_out, pins_report.pins_doc, repo_root,
            allow_unpinned_wrapper=allow_unpinned_wrapper, extra_allowed=extra_closure_allowed,
            min_reports=4,
        )
    return hidden_dir, reports


# ----------------------------------------------------------------------------------------------------------------
# 4.2 item 3 / 4.3 / B7 / B8 / UT6 / UT23: schedule S (wrapper-gated) and C
# ----------------------------------------------------------------------------------------------------------------
def _schedule_in_process(repo_root, K_dict, facts, lsf, pitch, gain, v3_model, *,
                         hidden_dir=None, stream_sha=None):
    _ensure_sys_paths(repo_root)
    import frame_policy as fp
    import receiver_m8 as rm
    import scheduler as sc
    from hidden_listen import live_groups

    if hidden_dir is not None:
        n_live = int(len(live_groups(K_dict['counters'], K_dict['du'], K_dict['present'], K_dict['ks16'], K_dict['accepted'])[0]))
        lsf, pitch, gain, _msha = sc.load_solvers(hidden_dir, stream_sha, Path(v3_model), 'v3', n_live)

    cfg = fp.Config()
    if cfg.gate != 'v3' or not cfg.use_role1_gain:
        raise Refusal(['proxy_not_allowed', 'shipped_policy_not_buildable'], {'what': 'Config() must be gate v3'}, run_level=True)
    try:
        wrapped = rm.schedule_wrapped(K_dict, cfg, facts, lsf or {}, pitch or {}, gain or {})
    except rm.WrapperRefusal as e:
        raise Refusal(e.reasons, e.detail, run_level=True) from e
    return wrapped.frames, wrapped.keep, [list(r) for r in wrapped.rows], wrapped.report


def _schedule_worker_main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo-root', required=True)
    ap.add_argument('--req', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args(argv)
    repo_root = Path(args.repo_root).resolve()
    _ensure_sys_paths(repo_root)
    import scheduler as sc

    req = json.loads(Path(args.req).read_text(encoding='ascii'))
    facts = group_facts_from_dict(repo_root, req['facts'])
    v3_model = repo_root / LP.V3_MODEL_REL
    out_p = Path(args.out)
    try:
        if req['mode'] == 'adapter':
            K_dict = sc.load_keyed(req['adapter_dir'])
            frames, keep, rows, rep = _schedule_in_process(
                repo_root, K_dict, facts, None, None, None, v3_model,
                hidden_dir=req['hidden_dir'], stream_sha=req['stream_sha'],
            )
        else:
            with np.load(req['k_npz'], allow_pickle=False) as kz:
                K_dict = {k: kz[k] for k in kz.files}
                K_dict['first'] = int(req['first'])
                K_dict['rep'] = {}
            lsf = {}
            for e in req['lsf']:
                v = dict(e['val'])
                for fld in ('v1', 'v3'):
                    if fld in v and isinstance(v[fld], list):
                        v[fld] = tuple(int(x) for x in v[fld])
                lsf[tuple(e['key'])] = v
            pitch = {tuple(e['key']): int(e['val']) for e in req['pitch']}
            gain = {tuple(e['key']): int(e['val']) for e in req['gain']}
            frames, keep, rows, rep = _schedule_in_process(repo_root, K_dict, facts, lsf, pitch, gain, v3_model)
    except Refusal as e:
        (out_p / 'refusal.json').write_text(json.dumps({'reasons': e.reasons, 'detail': e.detail}), encoding='ascii')
        return 2

    np.savez(out_p / 'sched.npz', frames=frames, keep=keep)
    (out_p / 'rows_and_report.json').write_text(json.dumps({'rows': rows, 'report': rep}), encoding='ascii')
    return 0


def schedule_s_and_c(repo_root, K_dict, facts, *, adapter_dir=None, hidden_dir=None, stream_sha=None,
                     lsf=None, pitch=None, gain=None, pins_report=None, driver_python=None,
                     allow_unpinned_wrapper=False, capture_closure=False, tmp_dir=None):
    """Run shipped schedule_wrapped(Config()) + derive arm C (keep_C = keep_S minus FILL and SOLVED)."""
    repo_root = Path(repo_root).resolve()
    use_subproc = capture_closure or (not np.__version__.startswith('1.'))

    if not use_subproc:
        if adapter_dir is not None and hidden_dir is not None and K_dict is None:
            _ensure_sys_paths(repo_root)
            import scheduler as sc
            K_dict = sc.load_keyed(adapter_dir)
        frames_s, keep_s, rows_list, rep = _schedule_in_process(
            repo_root, K_dict, facts, lsf, pitch, gain, repo_root / LP.V3_MODEL_REL,
            hidden_dir=hidden_dir, stream_sha=stream_sha,
        )
    else:
        drv = driver_python or (
            pins_report.interpreters['driver_and_decoder_side']['executable']
            if pins_report is not None else LP.resolve_driver_python(repo_root)
        )
        with tempfile.TemporaryDirectory(dir=str(tmp_dir) if tmp_dir is not None else None) as td:
            td_p = Path(td)
            req_p = td_p / 'req.json'
            out_p = td_p / 'out'
            out_p.mkdir(parents=True, exist_ok=True)
            facts_dict = {
                'counters': facts.counters.tolist(),
                'accepted': facts.accepted.tolist(),
                'margin8': [repr(float(x)) for x in facts.margin8],
                'prov': None if facts.prov is None else list(facts.prov),
                'choice': None if facts.choice is None else facts.choice.tolist(),
                'margin5': None if facts.margin5 is None else [repr(float(x)) for x in facts.margin5],
            }
            if adapter_dir is not None and hidden_dir is not None:
                req = {
                    'mode': 'adapter',
                    'adapter_dir': str(Path(adapter_dir).resolve()),
                    'hidden_dir': str(Path(hidden_dir).resolve()),
                    'stream_sha': str(stream_sha),
                    'facts': facts_dict,
                }
            else:
                k_npz = td_p / 'K.npz'
                np.savez(
                    k_npz, counters=K_dict['counters'], du=K_dict['du'], present=K_dict['present'],
                    ks16=K_dict['ks16'], accepted=K_dict['accepted'],
                    frames0=K_dict['frames0'], keep0=K_dict['keep0'], kind=K_dict['kind'],
                )
                req = {
                    'mode': 'mem',
                    'k_npz': str(k_npz),
                    'first': int(K_dict['first']),
                    'facts': facts_dict,
                    'lsf': [{'key': list(k), 'val': v} for k, v in (lsf or {}).items()],
                    'pitch': [{'key': list(k), 'val': int(v)} for k, v in (pitch or {}).items()],
                    'gain': [{'key': list(k), 'val': int(v)} for k, v in (gain or {}).items()],
                }
            req_p.write_text(json.dumps(req), encoding='ascii')

            with tempfile.TemporaryDirectory() as hook_td:
                hook_dir = Path(hook_td) / 'hook'
                c_out = Path(hook_td) / 'closure'
                LP.write_closure_hook(hook_dir)
                m1_dir = str(Path(__file__).resolve().parents[1])
                env = LP.deterministic_env(hook_dir=hook_dir, closure_out=c_out, repo_root=repo_root)
                env['PYTHONPATH'] = env['PYTHONPATH'] + os.pathsep + m1_dir
                proc = subprocess.run(
                    [str(drv), '-m', 'm1lib.listen_render', '_schedule_worker',
                     '--repo-root', str(repo_root), '--req', str(req_p), '--out', str(out_p)],
                    cwd=str(repo_root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                )
                if proc.returncode == 2 and (out_p / 'refusal.json').is_file():
                    ref_doc = json.loads((out_p / 'refusal.json').read_text(encoding='ascii'))
                    raise Refusal(ref_doc['reasons'], ref_doc['detail'], run_level=True)
                if proc.returncode != 0:
                    raise RuntimeError('schedule worker failed (%d): %s' % (
                        proc.returncode, proc.stderr.decode('utf-8', 'replace'),
                    ))
                if pins_report is not None:
                    LP.verify_closure_dir(
                        c_out, pins_report.pins_doc, repo_root,
                        allow_unpinned_wrapper=allow_unpinned_wrapper, min_reports=1,
                    )
            with np.load(out_p / 'sched.npz', allow_pickle=False) as sz:
                frames_s = np.array(sz['frames'], dtype=np.uint8)
                keep_s = np.array(sz['keep'], dtype=bool)
            rr = json.loads((out_p / 'rows_and_report.json').read_text(encoding='ascii'))
            rows_list = rr['rows']
            rep = rr['report']
            if isinstance(rep.get('m8lo_removed_solved'), dict):
                rep['m8lo_removed_solved'] = {int(k): int(v) for k, v in rep['m8lo_removed_solved'].items()}

    treat = np.array([r[13] for r in rows_list])
    keep_c = keep_s & (treat != 'fill') & (treat != 'solved')
    return frames_s, keep_s, keep_c, rows_list, rep


def check_b7_b8_window(rows_s, keep_s, keep_c, c_origin, c0, facts, *,
                       expected_fill_slots=None, statuses_by_counter=None):
    """Build checks B7 (per-group S treatments, M8LO exclusion, fill_slots parity) and B8 (null_c mask identity).
    Returns (solved_r2, solved_r3), rm_fill, (rm_r2, rm_r3), null_c."""
    a = (int(c0) - int(c_origin)) * K.SLOTS_PER_GROUP
    b = a + K.SLOTS_PER_EXCERPT
    win_rows = rows_s[a:b]
    ks_win = keep_s[a:b]
    kc_win = keep_c[a:b]

    fill_total = 0
    solved_r2 = 0
    solved_r3 = 0
    rm_fill = 0
    rm_r2 = 0
    rm_r3 = 0

    for g_off in range(K.WG):
        c = int(c0) + g_off
        g_rows = win_rows[g_off * K.SLOTS_PER_GROUP:(g_off + 1) * K.SLOTS_PER_GROUP]
        g_keep = ks_win[g_off * K.SLOTS_PER_GROUP:(g_off + 1) * K.SLOTS_PER_GROUP]
        st = None if statuses_by_counter is None else statuses_by_counter.get(c)
        strat = facts.stratum_of(c)
        if st is None:
            st = 'S1' if strat is not None else 'S2'

        n_exact = sum(1 for r in g_rows if r[13] == 'exact')
        n_fill = sum(1 for r in g_rows if r[13] == 'fill')
        n_s2 = sum(1 for r in g_rows if r[13] == 'solved' and int(r[3]) == 2)
        n_s3 = sum(1 for r in g_rows if r[13] == 'solved' and int(r[3]) == 3)
        n_kept = int(g_keep.sum())

        if st == 'S1':
            if n_exact != 15:
                raise LS.BuildCheckFailed('B7', {'what': 'EXACT != 15 in S1 group', 'counter': c, 'exact': n_exact})
            if strat == 'M8LO' and (n_fill != 0 or n_s2 != 0 or n_s3 != 0 or n_kept != 15):
                raise LS.BuildCheckFailed('B7', {'what': 'FILL or SOLVED kept in M8LO group', 'counter': c,
                                                 'fill': n_fill, 'solved': (n_s2, n_s3), 'kept': n_kept})
            if strat != 'M8LO' and n_kept != (n_exact + n_fill + n_s2 + n_s3):
                raise LS.BuildCheckFailed('B7', {
                    'what': 'unexpected kept slot in S1 group', 'counter': c,
                    'kept': n_kept, 'expected': n_exact + n_fill + n_s2 + n_s3,
                })
        else:
            if n_fill != 0 or n_s2 != 0 or n_s3 != 0 or n_kept != 0:
                raise LS.BuildCheckFailed('B7', {'what': 'kept slot in non-S1 group', 'counter': c,
                                                 'status': st, 'kept': n_kept})

        fill_total += n_fill
        solved_r2 += n_s2
        solved_r3 += n_s3
        rm_fill += sum(1 for r in g_rows if r[14] == 'm8lo_role1_fill')
        rm_r2 += sum(1 for r in g_rows if r[14] == 'm8lo_role2_solved')
        rm_r3 += sum(1 for r in g_rows if r[14] == 'm8lo_role3_solved')

    if expected_fill_slots is not None and fill_total != int(expected_fill_slots):
        raise LS.BuildCheckFailed('B7', {
            'what': 'rendered FILL count differs from fill_slots',
            'c0': c0, 'rendered': fill_total, 'expected': int(expected_fill_slots),
        })

    null_c = bool(np.array_equal(ks_win, kc_win))
    if fill_total == 0 and solved_r2 == 0 and solved_r3 == 0 and not null_c:
        raise LS.BuildCheckFailed('B8', {'what': 'fill==0 and solved==0 must imply null_c', 'c0': c0})
    if (fill_total + solved_r2 + solved_r3) > 0 and null_c:
        raise LS.BuildCheckFailed('B8', {'what': 'fill or solved > 0 must imply non-null C', 'c0': c0})
    return (solved_r2, solved_r3), rm_fill, (rm_r2, rm_r3), null_c


# ----------------------------------------------------------------------------------------------------------------
# 4.2 / 7.1 step 6 / UT7 / B9: estimator arm E + partition invariance
# ----------------------------------------------------------------------------------------------------------------
def _est_in_process(repo_root, counters, du3, present, c_origin, out_dir):
    _ensure_sys_paths(repo_root)
    from project_evs_group import projected_octets
    import estimate_kcbs_music as mus
    from kcbs_music_waveform import iter_run, load_model
    from threadpoolctl import threadpool_limits

    ticks, oc, mk = [], [], []
    p_mask = np.ones(4, dtype=bool)
    for i, c in enumerate(counters.tolist()):
        for p in range(3):
            if not present[i, p]:
                continue
            vals, _rec, dirm = projected_octets(du3[i, p], p_mask)
            ticks.append(3 * (int(c) - int(c_origin)) + p)
            oc.append(vals)
            mk.append(dirm)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    proj_path = out_dir / 'proj.npz'
    est_dir = out_dir / 'est'
    if not ticks:
        return {'files': [], '_est_dir': str(est_dir)}
    np.savez(
        proj_path,
        ticks=np.array(ticks, dtype=np.int64),
        direct_octets=np.array(oc, dtype=np.uint8),
        direct_octet_mask=np.array(mk, dtype=bool),
    )
    with threadpool_limits(limits=1):
        info = mus.render(proj_path, est_dir, load_model(mus.MODEL), iter_run, mus.digest(mus.MODEL))
    info = dict(info)
    info['_est_dir'] = str(est_dir)
    return info


def _est_worker_main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo-root', required=True)
    ap.add_argument('--inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--c-origin', type=int, required=True)
    args = ap.parse_args(argv)
    with np.load(args.inp, allow_pickle=False) as z:
        counters = np.array(z['counters'], dtype=np.int64)
        du3 = np.array(z['du3'], dtype=np.uint8)
        present = np.array(z['present'], dtype=bool)
    info = _est_in_process(args.repo_root, counters, du3, present, args.c_origin, Path(args.out))
    (Path(args.out) / 'est_info.json').write_text(json.dumps(info, default=str), encoding='ascii')
    return 0


def assemble_e_pcm(files_info, total_groups, base_counter, c_origin, est_dir=None):
    """Assemble estimated WAV files into a span int16 PCM array starting at `base_counter` using tick 0 == `c_origin`."""
    total_samples = int(total_groups) * K.SAMPLES_PER_GROUP
    pcm = np.zeros(total_samples, dtype=np.int16)
    base_slots = (int(base_counter) - int(c_origin)) * K.SLOTS_PER_GROUP
    for entry in files_info:
        fpath = Path(str(entry['file']))
        if est_dir is not None and not fpath.is_absolute():
            cand = Path(est_dir) / fpath
            if cand.is_file():
                fpath = cand
        with wave.open(str(fpath), 'rb') as wf:
            raw = wf.readframes(wf.getnframes())
        arr = np.frombuffer(raw, dtype='<i2')
        first_slot_abs = int(entry['first_native_tick']) * K.WORDS_PER_UNIT + int(entry['first_slot'])
        start_samp = (first_slot_abs - base_slots) * LA.FRAME_SAMPLES
        if start_samp >= total_samples or start_samp + arr.size <= 0:
            continue
        dst0 = max(0, start_samp)
        src0 = dst0 - start_samp
        count = min(arr.size - src0, total_samples - dst0)
        pcm[dst0:dst0 + count] = arr[src0:src0 + count]
    return pcm


def render_arm_e(repo_root, counters, du3, present, c_origin, base_counter, total_groups, *,
                 pins_report=None, driver_python=None, allow_unpinned_wrapper=False,
                 capture_closure=False, estimator_fn=None, tmp_dir=None):
    """Run pinned music estimator and place runs into span array starting at `base_counter` (7.1 step 6, UT7)."""
    repo_root = Path(repo_root).resolve()
    if estimator_fn is not None:
        return np.asarray(estimator_fn(counters, du3, present, c_origin, base_counter, total_groups), dtype=np.int16)

    use_subproc = capture_closure or (not np.__version__.startswith('1.'))
    with tempfile.TemporaryDirectory(dir=str(tmp_dir) if tmp_dir is not None else None) as td:
        td_p = Path(td)
        if not use_subproc:
            info = _est_in_process(repo_root, counters, du3, present, c_origin, td_p / 'work')
        else:
            drv = driver_python or (
                pins_report.interpreters['driver_and_decoder_side']['executable']
                if pins_report is not None else LP.resolve_driver_python(repo_root)
            )
            inp_p = td_p / 'e_in.npz'
            out_p = td_p / 'e_out'
            out_p.mkdir(parents=True, exist_ok=True)
            np.savez(inp_p, counters=counters, du3=du3, present=present)
            with tempfile.TemporaryDirectory() as hook_td:
                hook_dir = Path(hook_td) / 'hook'
                c_out = Path(hook_td) / 'closure'
                LP.write_closure_hook(hook_dir)
                m1_dir = str(Path(__file__).resolve().parents[1])
                env = LP.deterministic_env(hook_dir=hook_dir, closure_out=c_out, repo_root=repo_root)
                env['PYTHONPATH'] = env['PYTHONPATH'] + os.pathsep + m1_dir
                proc = subprocess.run(
                    [str(drv), '-m', 'm1lib.listen_render', '_est_worker',
                     '--repo-root', str(repo_root), '--inp', str(inp_p),
                     '--out', str(out_p), '--c-origin', str(int(c_origin))],
                    cwd=str(repo_root), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                )
                if proc.returncode != 0:
                    raise RuntimeError('estimator worker failed (%d): %s' % (
                        proc.returncode, proc.stderr.decode('utf-8', 'replace'),
                    ))
                if pins_report is not None:
                    LP.verify_closure_dir(
                        c_out, pins_report.pins_doc, repo_root,
                        allow_unpinned_wrapper=allow_unpinned_wrapper, min_reports=1,
                    )
            info = json.loads((out_p / 'est_info.json').read_text(encoding='ascii'))
        return assemble_e_pcm(info.get('files', []), total_groups, base_counter, c_origin, est_dir=info.get('_est_dir'))


def check_b9_window(repo_root, counters, du3, present, c_origin, c0, e_span_clip, *,
                    pins_report=None, driver_python=None, allow_unpinned_wrapper=False,
                    estimator_fn=None, tmp_dir=None):
    """Build check B9: E rendered on [c0 - 5, c0 + 12] with ticks relative to `c_origin` equals span cut."""
    lo = max(int(c_origin), int(c0) - 5)
    hi = int(c0) + K.WG + 5 - 1
    m = (counters >= lo) & (counters <= hi)
    local_total_groups = hi - lo + 1
    local_arr = render_arm_e(
        repo_root, counters[m], du3[m], present[m], c_origin, lo, local_total_groups,
        pins_report=pins_report, driver_python=driver_python,
        allow_unpinned_wrapper=allow_unpinned_wrapper, estimator_fn=estimator_fn, tmp_dir=tmp_dir,
    )
    a = (int(c0) - lo) * K.SAMPLES_PER_GROUP
    local_clip = local_arr[a:a + K.SAMPLES_PER_EXCERPT]
    if not np.array_equal(local_clip, e_span_clip):
        diff = int(np.abs(local_clip.astype(np.int64) - e_span_clip.astype(np.int64)).max())
        raise LS.BuildCheckFailed('B9', {
            'what': 'E clip with +-5 context differs from full-span E cut',
            'c0': int(c0), 'max_abs_diff': diff,
        })
    return local_clip


# ----------------------------------------------------------------------------------------------------------------
# Span renderer and measure hook (7.1 step 3-11, 7.4, B2/UT16)
# ----------------------------------------------------------------------------------------------------------------
def estimate_build_budget_s(p1):
    """7.4 wall-time range estimate (low, high) in seconds before step 3 of 6.9."""
    g_total = sum(up.span.span_groups for up in p1.used)
    g_max = max((up.span.span_groups for up in p1.used), default=0)
    low_s = (0.376 + 0.061) * g_total + 0.66 * g_max
    high_s = (1.2 + 0.061) * g_total + 0.66 * g_max
    return low_s, high_s


def _extend_span_for_trailing(frames_s, keep_s, keep_c, rows_s, first_c, target_last_c):
    n_cur = int(frames_s.shape[0] // K.SLOTS_PER_GROUP)
    cur_last = int(first_c) + n_cur - 1
    if target_last_c <= cur_last:
        return frames_s, keep_s, keep_c, rows_s, n_cur
    extra_g = int(target_last_c) - cur_last
    extra_slots = extra_g * K.SLOTS_PER_GROUP
    frames_ext = np.concatenate([frames_s, np.zeros((extra_slots, 33), dtype=np.uint8)], axis=0)
    keep_ext = np.concatenate([keep_s, np.zeros(extra_slots, dtype=bool)], axis=0)
    kc_ext = np.concatenate([keep_c, np.zeros(extra_slots, dtype=bool)], axis=0)
    rows_ext = list(rows_s)
    base_n = len(rows_s)
    for idx in range(extra_slots):
        n = base_n + idx
        c = cur_last + 1 + idx // K.SLOTS_PER_GROUP
        role = idx % 4
        rows_ext.append([n, round(n / 50.0, 2), c, role, '', '', 0, 0, 0, 0, 0, '', 0, 'conceal', 'missing'])
    return frames_ext, keep_ext, kc_ext, rows_ext, n_cur + extra_g


def render_programme_span(up, out_root, work_dir, repo_root, pins_report, *,
                          utc_now=None, solver_runner=None, decoder_fn=None, estimator_fn=None,
                          allow_unpinned_wrapper=False, extra_closure_allowed=(), cache_dir=None):
    """Render one UsedProgramme span (steps 3 of 6.9) and save cut clips under work_dir/_internal/clips/."""
    repo_root = Path(repo_root).resolve()
    work_dir = Path(work_dir)
    LP.refuse_if_tracked_path(work_dir / 'clip.wav', repo_root)
    internal = work_dir / '_internal'
    span_root = internal / 'render_spans' / ('p%02d' % up.index)
    clips_dir = internal / 'clips'
    span_root.mkdir(parents=True, exist_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)

    render_ts = (utc_now or _utc_now_iso)()
    windows_all = sorted(up.chosen + up.pool, key=lambda w: w.c0)
    max_win_end = max(w.c0 + K.WG - 1 for w in windows_all)

    with tempfile.TemporaryDirectory(dir=str(span_root)) as td:
        td_p = Path(td)
        adapter_dir = td_p / 'adapter'
        hidden_dir = td_p / 'hidden'
        bundle = build_adapter_dir(up, out_root, adapter_dir, repo_root)
        facts = group_facts_from_dict(repo_root, bundle.facts_dict)

        if solver_runner is not None:
            sol = solver_runner(up, bundle, hidden_dir)
            frames_s, keep_s, keep_c, rows_s, _rep = schedule_s_and_c(
                repo_root,
                {'counters': bundle.counters, 'du': bundle.du3, 'present': bundle.present,
                 'ks16': bundle.ks16, 'accepted': bundle.accepted, 'first': bundle.first_counter,
                 'frames0': bundle.frames0, 'keep0': bundle.keep0, 'kind': np.zeros(len(bundle.keep0), np.uint8)},
                facts,
                lsf=sol.get('lsf'), pitch=sol.get('pitch'), gain=sol.get('gain'),
                pins_report=pins_report, allow_unpinned_wrapper=allow_unpinned_wrapper,
                capture_closure=False, tmp_dir=td_p,
            )
        else:
            run_solver_chain(
                repo_root, adapter_dir, hidden_dir, pins_report, bundle.stream_sha256,
                allow_unpinned_wrapper=allow_unpinned_wrapper,
                extra_closure_allowed=extra_closure_allowed,
            )
            frames_s, keep_s, keep_c, rows_s, _rep = schedule_s_and_c(
                repo_root, None, facts, adapter_dir=adapter_dir, hidden_dir=hidden_dir,
                stream_sha=bundle.stream_sha256, pins_report=pins_report,
                allow_unpinned_wrapper=allow_unpinned_wrapper, capture_closure=True, tmp_dir=td_p,
            )

        target_last = max(up.span.c_last, max_win_end)
        frames_s, keep_s, keep_c, rows_s, n_groups_total = _extend_span_for_trailing(
            frames_s, keep_s, keep_c, rows_s, up.span.c_origin, target_last,
        )

        # Decode S, C, E into temporary span arrays under td_p (deleted after window cutting, 7.4)
        evs_dec = repo_root / LP.EVS_DEC_REL
        dec = decoder_fn or (lambda fr, kp: LPN.decode_evs(fr, kp, evs_dec=evs_dec, repo_root=repo_root, tmp_dir=td_p))

        s_raw = np.asarray(dec(frames_s, keep_s), dtype=np.int16)
        c_raw = np.asarray(dec(frames_s, keep_c), dtype=np.int16)
        want_samples = n_groups_total * K.SAMPLES_PER_GROUP
        if s_raw.size != want_samples or c_raw.size != want_samples:
            raise LS.BuildCheckFailed('B6', {
                'what': 'span decode sample count differs from slots * 640',
                'got': (int(s_raw.size), int(c_raw.size)), 'want': want_samples,
            })

        s_mm = np.memmap(td_p / 's_span.dat', dtype=np.int16, mode='w+', shape=(want_samples,))
        c_mm = np.memmap(td_p / 'c_span.dat', dtype=np.int16, mode='w+', shape=(want_samples,))
        s_mm[:] = s_raw
        c_mm[:] = c_raw

        e_raw = render_arm_e(
            repo_root, bundle.counters, bundle.du3, bundle.present, up.span.c_origin,
            up.span.c_origin, n_groups_total, pins_report=pins_report,
            allow_unpinned_wrapper=allow_unpinned_wrapper,
            capture_closure=(estimator_fn is None), estimator_fn=estimator_fn, tmp_dir=td_p,
        )
        e_mm = np.memmap(td_p / 'e_span.dat', dtype=np.int16, mode='w+', shape=(want_samples,))
        e_mm[:] = e_raw

        win_measures = {}
        span_solved_2 = sum(1 for r in rows_s if r[13] == 'solved' and int(r[3]) == 2 and int(r[2]) <= up.span.c_last)
        span_solved_3 = sum(1 for r in rows_s if r[13] == 'solved' and int(r[3]) == 3 and int(r[2]) <= up.span.c_last)

        for w in windows_all:
            solved_slots, rm_fill, rm_solved, null_c = check_b7_b8_window(
                rows_s, keep_s, keep_c, up.span.c_origin, w.c0, facts,
                expected_fill_slots=w.fill_slots, statuses_by_counter=bundle.statuses_by_counter,
            )
            a, b = SP.cut_range(up.span, w.c0)
            s_clip = np.array(s_mm[a:b], dtype=np.int16)
            c_clip = s_clip.copy() if null_c else np.array(c_mm[a:b], dtype=np.int16)
            e_clip_raw = np.array(e_mm[a:b], dtype=np.int16)

            flo_idx = up.flo[w.c0]
            n_flo_slots = SP.floor_n_slots(up.span, w.c0)
            keep_f = SP.floor_keep(flo_idx, keep_s[:n_flo_slots])
            f_span = np.asarray(dec(frames_s[:n_flo_slots], keep_f), dtype=np.int16)
            f_clip = np.array(f_span[a:b], dtype=np.int16)

            lr1 = LA.apply_lr1(s_clip, e_clip_raw)
            e_clip = lr1.audio

            clip_file = clips_dir / ('p%02d_c%d.npz' % (up.index, w.c0))
            detnpz.write_npz(clip_file, {
                's': s_clip,
                'c': c_clip,
                'e': e_clip,
                'e_raw': e_clip_raw,
                'floor_s': f_clip,
                'lr1_gain': np.array([lr1.gain], dtype=np.float64),
                'lr1_l_s_db': np.array([float('nan') if lr1.l_s_db is None else lr1.l_s_db], dtype=np.float64),
                'lr1_l_e_db': np.array([float('nan') if lr1.l_e_db is None else lr1.l_e_db], dtype=np.float64),
                'b9_e_raw_sha256': np.array([contract.sha256_bytes(e_clip_raw.tobytes()).encode('ascii')], dtype='S64'),
            })

            s_db = LA.rms_dbfs(s_clip)
            win_measures[(up.index, w.c0)] = LS.WindowMeasure(
                s_rms_dbfs=None if s_db == float('-inf') else s_db,
                rail_s=LA.has_rail(s_clip),
                rail_e=LA.has_rail(e_clip),
                rail_floor=LA.has_rail(f_clip),
                rail_c=LA.has_rail(c_clip),
                null_c=null_c,
                solved_slots=solved_slots,
                m8lo_removed_fill=rm_fill,
                m8lo_removed_solved=rm_solved,
            )

        del s_mm, c_mm, e_mm
    return {
        'prog_index': up.index,
        'windows': win_measures,
        'span_solved': (span_solved_2, span_solved_3),
        'render_utc': render_ts,
    }


def make_measure_hook(repo_root, out_root, work_dir, pins_report, *, jobs=1, utc_now=None,
                      solver_runner=None, decoder_fn=None, estimator_fn=None,
                      allow_unpinned_wrapper=False, extra_closure_allowed=(), cache_dir=None):
    """Build the `measure(pass1, inputs) -> LS.Measurements` callable for `listen_session.py` (6.9 step 3)."""
    repo_root = Path(repo_root).resolve()
    jobs = int(jobs)
    if jobs not in (1, 2):
        raise ValueError('--jobs must be 1 or 2 (got %r)' % (jobs,))

    def _measure(p1, _inputs):
        # B14: verify caller process closure before rendering spans
        LP.check_import_closure(
            LP.loaded_repo_modules(repo_root), pins_report.pins_doc, repo_root,
            where='generator_start', allow_unpinned_wrapper=allow_unpinned_wrapper,
            extra_allowed=extra_closure_allowed,
        )
        _ensure_sys_paths(repo_root)

        def _one(up):
            return render_programme_span(
                up, out_root, work_dir, repo_root, pins_report,
                utc_now=utc_now, solver_runner=solver_runner, decoder_fn=decoder_fn,
                estimator_fn=estimator_fn, allow_unpinned_wrapper=allow_unpinned_wrapper,
                extra_closure_allowed=extra_closure_allowed, cache_dir=cache_dir,
            )

        if jobs == 1 or len(p1.used) <= 1:
            results = [_one(up) for up in p1.used]
        else:
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                results = list(pool.map(_one, p1.used))

        windows = {}
        spans = {}
        render_log = []
        for res in sorted(results, key=lambda r: r['prog_index']):
            windows.update(res['windows'])
            spans[res['prog_index']] = {'solved': res['span_solved']}
            render_log.append(res['render_utc'])

        # B14: re-check closure at end of stage
        LP.check_import_closure(
            LP.loaded_repo_modules(repo_root), pins_report.pins_doc, repo_root,
            where='generator_end', allow_unpinned_wrapper=allow_unpinned_wrapper,
            extra_allowed=extra_closure_allowed,
        )
        return LS.Measurements(windows=windows, spans=spans, render_log=render_log)

    return _measure


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    if mode == '_schedule_worker':
        sys.exit(_schedule_worker_main(sys.argv[2:]))
    if mode == '_est_worker':
        sys.exit(_est_worker_main(sys.argv[2:]))
    raise SystemExit('internal worker only: use listen_session.py')
