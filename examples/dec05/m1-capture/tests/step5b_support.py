"""Shared synthetic repo and multi-block fixtures for Stage 2 Unit 5b tests (T18, T26, A2, A15)."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
REPO = M1.parents[2]
for _p in (str(M1), str(M1 / 'm1lib')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from m1lib import aggregate as agg  # noqa: E402
from m1lib import canary as cn  # noqa: E402
from m1lib import clock as clk  # noqa: E402
from m1lib import constants as C  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import coverage as cv  # noqa: E402
from m1lib import drift as dr  # noqa: E402
from m1lib import merge as mg  # noqa: E402
from m1lib import replay as rp  # noqa: E402
from m1lib import taxonomy as tx  # noqa: E402


def git(root, *args):
    r = subprocess.run(
        ['git', '-C', str(root)] + list(args),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if r.returncode != 0:
        raise RuntimeError('git %s failed: %s' % (args, r.stderr.decode('utf-8', 'replace')))
    return r.stdout.decode('utf-8', 'replace').strip()


def make_mode_du(mode):
    du = np.zeros(716, dtype=np.uint8)
    mpos = clk._mode_mix().MODE_POSITIONS
    if mode == 'speech':
        for p in mpos:
            du[p] = 0x50
    elif mode == 'hq':
        for p in mpos:
            du[p] = 0xF8
    elif mode == 'tcx':
        for p in mpos:
            du[p] = 0xFC
    elif mode == 'mixed':
        # 10 HQ + 10 TCX20 words -> 50% HQ of transform -> music-mixed
        for idx, p in enumerate(mpos):
            du[p] = 0xF8 if idx % 2 == 0 else 0xFC
    elif mode == 'few':
        for p in mpos:
            du[p] = 0x50
    else:
        raise ValueError('unknown mode %r' % (mode,))
    return du


def build_synthetic_freq_files(out_dir, *, khz, start_utc, end_utc, spec_sha256, window_specs,
                               valid=True, reasons=()):
    """Create genuine labels_<kHz>.json, coverage_<kHz>.json, drift_<kHz>.json from window specs."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    b0_ms = clk.utc_to_ms(start_utc)
    b1_ms = clk.utc_to_ms(end_utc)
    windows = clk.block_windows(b0_ms, b1_ms)
    if len(window_specs) != len(windows):
        raise ValueError('expected %d window_specs for [%s, %s), got %d' % (
            len(windows), start_utc, end_utc, len(window_specs)))

    groups = {}
    facts = {}
    units = {}
    cov_cells = [clk.CoverageCell('jl1edu-%d-%s' % (khz, start_utc.replace('-', '').replace(':', '')),
                                  [(b0_ms * 1000000, b1_ms * 1000000)], C.KD_PRIOR_NS)]
    for w, ws in zip(windows, window_specs):
        ctrs = clk.window_counters(w.index)
        mode = ws.get('mode', 'speech')
        s1_hi = int(ws.get('s1_hi', ws.get('s1', 40)))
        s1_lo = int(ws.get('s1_lo', 0))
        s1_idle = int(ws.get('s1_idle', 0))
        s2_af = int(ws.get('s2_af', 0))
        s2_mf = int(ws.get('s2_mf', 0))
        rescue_n = int(ws.get('rescue', 0))
        s5_n = int(ws.get('s5', 0))
        site_edo_offset = int(ws.get('mixed_rx', 0))
        if rescue_n > s2_af:
            raise ValueError('rescue_n > s2_af')

        s1_tot = s1_hi + s1_lo + s1_idle
        total_used = s1_tot + s2_af + s2_mf + s5_n
        if total_used > len(ctrs):
            raise ValueError('window counts exceed 250')

        du_template = make_mode_du(mode)
        idx = 0
        for j in range(total_used):
            c = ctrs[idx]
            idx += 1
            if j < s1_tot + s2_af + s2_mf:
                t_ref = ((C.T_REF_MS + C.GROUP_MS * (c - C.C_REF) + 2 * C.PHASE_MS) * 1000000)
                t_c = t_ref + 10000000
                du_dict = {0: du_template.tobytes(), 1: du_template.tobytes(), 2: du_template.tobytes()}
                mixed = j < site_edo_offset
                sc = {'jl1edu': not mixed, 'edo': mixed}
                groups[c] = mg.GroupMerge(
                    counter=c, copies=(1, 1, 1), t_ref=t_ref, first_rx='jl1edu',
                    cutoff=t_ref + C.D_MS * 1000000,
                    admitted=7, held=7, in_time=7, complete_in=True, complete_any=True,
                    t_complete=t_c, first_t=(t_ref, t_ref, t_ref),
                    tier_first=('A1', 'A1', 'A1'),
                    conflict_in=0, conflict_any=0, late_conflict=0,
                    site_complete=sc, mixed_rx=mixed,
                    du_in=du_dict, du_any=du_dict,
                )
                for p in (0, 1, 2):
                    units[(c, p)] = du_template.copy()
                if j < s1_hi:
                    facts[c] = tx.make_facts(c, True, 0, -1, 0, 25.0, 25.0, 'text', True)
                elif j < s1_hi + s1_lo:
                    facts[c] = tx.make_facts(c, True, 0, -1, 0, 10.0, 2.0, 'text', True)
                elif j < s1_tot:
                    facts[c] = tx.make_facts(c, True, 0, -1, 0, None, None, 'idle', False)
                elif j < s1_tot + s2_af:
                    is_r = 1 if (j - s1_tot) < rescue_n else 0
                    m5 = 12.0 if is_r else 3.0
                    facts[c] = tx.make_facts(c, False, -1, 2 if is_r else -1, is_r, m5, 2.0, 'text', False)
                else:
                    facts[c] = tx.make_facts(c, False, 0, -1, 0, 3.0, 1.0, 'text', False)
            else:
                du_one = du_template.tobytes()
                groups[c] = mg.GroupMerge(
                    counter=c, copies=(1, 0, 0), t_ref=None, first_rx='jl1edu',
                    cutoff=None,
                    admitted=1, held=1, in_time=1, complete_in=False, complete_any=False,
                    t_complete=None, first_t=(0, None, None),
                    tier_first=('A1', '-', '-'),
                    conflict_in=0, conflict_any=0, late_conflict=0,
                    site_complete={'jl1edu': False, 'edo': False}, mixed_rx=False,
                    du_in={0: du_one}, du_any={0: du_one},
                )
                units[(c, 0)] = du_template.copy()

    block = tx.classify_block(windows, groups, facts, {}, cov_cells)
    accounts = cv.window_accounts(block)
    label_rows, label_outside = clk.label_rows(units, windows)
    programmes = clk.programmes_non_edge(label_rows)
    wdrifts = dr.window_drifts(block, facts, accounts, label_rows)

    cov_doc = cv.coverage_report(
        windows, accounts, label_rows, frequency_khz=khz, valid=valid,
        reasons=list(reasons), span=rp.span_document(b0_ms, b1_ms), spec_sha256=spec_sha256,
        programmes=programmes,
    )
    drift_doc = dr.drift_report(wdrifts, valid=valid, reasons=list(reasons), frequency_khz=khz)
    mm = clk._mode_mix()
    lbl_doc = rp._plain({
        'frequency_khz': int(khz),
        'windows': label_rows,
        'programmes': programmes,
        'thresholds': {
            'MUSIC_SHARE': mm.MUSIC_SHARE,
            'FAMILY_SHARE': mm.FAMILY_SHARE,
            'MIN_WORDS': mm.MIN_WORDS,
            'MIN_PROGRAMME_WINDOWS': mm.MIN_PROGRAMME_WINDOWS,
            'WINDOW_S': clk.W_MS // 1000,
        },
        'units_outside_block': 0,
    })

    outputs = {}
    for fname, text in (
        ('labels_%d.json' % khz, contract.dumps_json(lbl_doc)),
        ('coverage_%d.json' % khz, cv.coverage_json_text(cov_doc)),
        ('drift_%d.json' % khz, dr.drift_json_text(drift_doc)),
    ):
        raw = text.encode('ascii')
        (out_dir / fname).write_bytes(raw)
        outputs[fname] = contract.sha256_bytes(raw)
    return {
        'outputs': outputs,
        'coverage': cov_doc,
        'drift': drift_doc,
        'labels': lbl_doc,
        'programmes': programmes,
    }


def make_dummy_manifest(block_id, start_utc, end_utc, freqs):
    cells = []
    for khz in sorted(set(int(f) for f in freqs)):
        for site in ('jl1edu', 'edo'):
            cells.append({
                'stem': '%s-%d-%s' % (site, khz, block_id),
                'site': site,
                'khz': khz,
                'wav_bytes': 1024,
                'wav_sha256': 'a' * 64,
                'receipt_sha256': 'b' * 64,
                'timing_csv_sha256': 'c' * 64,
            })
    cells.sort(key=lambda c: c['stem'])
    return {
        'manifest_version': 1,
        'block_id': block_id,
        'start_utc': start_utc,
        'end_utc': end_utc,
        'frequencies_khz': sorted(set(int(f) for f in freqs)),
        'start_end_sha256': None,
        'cells': cells,
    }


def make_synthetic_report(manifest, spec_sha256, freq_entries, *, attempt=1, rerun_of=None, rerun_hash_match=None, dry_run=False):
    absent = {str(f): 'not recorded' for f in (3205, 6140) if f not in manifest['frequencies_khz']}
    return {
        'spec_sha256': spec_sha256,
        'constants': dict(contract.CONSTANTS),
        'pins': {'hard_pins': {}, 'info_only': {}},
        'canary': {'cell': cn.CANARY_CELL, 'audit_canary': {'groups': 17, 'matched': 17}},
        'frequencies': freq_entries,
        'absent_frequencies': absent,
        'numpy_version': '1.26.4',
        'scipy_version': '1.13.1',
        'allow_recording_load': False,
        'attempt': int(attempt),
        'rerun_of': rerun_of,
        'rerun_hash_match': rerun_hash_match,
        'dry_run': bool(dry_run),
    }


def build_synthetic_session_repo(tmp_path, block_specs, *, commit_session_manifest=True):
    """Build committed git repo with blocks/, recorded-blocks.txt, out_root/, and optional session-manifest.json."""
    repo = Path(tmp_path) / 'repo'
    m1 = repo / 'examples' / 'dec05' / 'm1-capture'
    blocks_dir = m1 / 'blocks'
    reg_path = m1 / 'results' / 'session' / 'recorded-blocks.txt'
    sm_path = m1 / 'results' / 'session' / 'session-manifest.json'
    out_root = Path(tmp_path) / 'out_root'
    blocks_dir.mkdir(parents=True, exist_ok=True)
    reg_path.parent.mkdir(parents=True, exist_ok=True)
    out_root.mkdir(parents=True, exist_ok=True)

    spec_dst = repo / cn.SPEC_REL
    spec_dst.parent.mkdir(parents=True, exist_ok=True)
    spec_dst.write_bytes((REPO / cn.SPEC_REL).read_bytes())
    spec_sha256 = contract.sha256_file(spec_dst)

    reg_lines = []
    block_docs = {}
    for bs in block_specs:
        bid = bs['block_id']
        start_utc = bs['start_utc']
        end_utc = bs['end_utc']
        freqs = sorted(int(f) for f in bs['frequencies_khz'])
        man = make_dummy_manifest(bid, start_utc, end_utc, freqs)
        mpath = blocks_dir / bid / 'manifest.json'
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_bytes(contract.dumps_json(man).encode('ascii'))
        if bs.get('in_registry', True):
            reg_lines.append('%s,%s,%s' % (bid, start_utc, end_utc))

        bdir = out_root / bid
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir / 'block.json').write_bytes(contract.dumps_json({'block_id': bid, 'manifest': man}).encode('ascii'))

        freq_entries = {}
        freq_artifacts = {}
        for khz in freqs:
            fcfg = bs['freq_cfg'][khz]
            state = fcfg.get('state', 'measured')
            if state == 'partial':
                freq_entries[str(khz)] = {
                    'valid': True,
                    'reasons': ['wall_limit_exceeded'],
                    'partial': True,
                    'stage': fcfg.get('stage', 'replay'),
                    'outputs': {},
                    'checks': {},
                    'totals': {},
                }
            else:
                valid = (state != 'valid_false')
                reasons = list(fcfg.get('reasons', ['c1_spread:edo-%d-%s' % (khz, bid)] if not valid else []))
                res = build_synthetic_freq_files(
                    bdir, khz=khz, start_utc=start_utc, end_utc=end_utc, spec_sha256=spec_sha256,
                    window_specs=fcfg['windows'], valid=valid, reasons=reasons,
                )
                freq_artifacts[khz] = res
                freq_entries[str(khz)] = {
                    'valid': valid,
                    'reasons': reasons,
                    'partial': False,
                    'stage': 'done',
                    'outputs': res['outputs'],
                    'checks': {},
                    'totals': dict(res['coverage']['total']),
                }

        rep = make_synthetic_report(
            man, spec_sha256, freq_entries,
            dry_run=bool(bs.get('dry_run', False)),
            attempt=int(bs.get('attempt', 1)),
        )
        (bdir / 'report.json').write_bytes(contract.dumps_json(rep).encode('ascii'))
        block_docs[bid] = {
            'manifest': man,
            'report': rep,
            'dir': bdir,
            'freq_artifacts': freq_artifacts,
        }

    reg_path.write_bytes(('\n'.join(reg_lines) + ('\n' if reg_lines else '')).encode('ascii'))

    git(repo, 'init')
    git(repo, 'config', 'user.email', 'test@example.com')
    git(repo, 'config', 'user.name', 'Test User')
    git(repo, 'add', '.')
    git(repo, 'commit', '-m', 'init session repo')

    sm_doc = None
    if commit_session_manifest:
        sm_doc = agg.build_session_manifest(repo, out_root, blocks_dir=blocks_dir, registry_path=reg_path, spec_path=spec_dst)
        agg.write_session_manifest(sm_path, sm_doc)
        git(repo, 'add', str(sm_path.relative_to(repo)))
        git(repo, 'commit', '-m', 'commit session-manifest')

    return {
        'repo': repo,
        'm1': m1,
        'blocks_dir': blocks_dir,
        'registry_path': reg_path,
        'session_manifest_path': sm_path,
        'spec_path': spec_dst,
        'spec_sha256': spec_sha256,
        'out_root': out_root,
        'blocks': block_docs,
        'session_manifest': sm_doc,
    }
