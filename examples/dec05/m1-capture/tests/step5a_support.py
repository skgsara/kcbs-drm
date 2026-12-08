"""Shared synthetic fixtures and helpers for Step 5a tests (ANALYSIS-SPEC 1.6, 6.1-6.10, 7)."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
REPO = M1.parents[2]
for _p in (str(M1), str(M1 / 'm1lib')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from m1lib import arrival as ar  # noqa: E402
from m1lib import clock as clk  # noqa: E402
from m1lib import constants as C  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import canary as cn  # noqa: E402
from m1lib import manifest as mf  # noqa: E402

SAMPLE_RATE = C.SAMPLE_RATE_HZ
CELL_SECONDS = 60
SAMPLE_PAIRS = SAMPLE_RATE * CELL_SECONDS


def write_pcm_wav(path, n_pairs=SAMPLE_PAIRS, seed=0):
    """Write a valid 48 kHz stereo PCM_16 WAV with deterministic payload."""
    n_pairs = int(n_pairs)
    data_bytes = n_pairs * 4
    header = struct.pack(
        '<4sI4s4sIHHIIHH4sI',
        b'RIFF', 36 + data_bytes, b'WAVE', b'fmt ', 16, 1, 2,
        SAMPLE_RATE, SAMPLE_RATE * 4, 4, 16, b'data', data_bytes,
    )
    rng = np.random.default_rng(seed)
    pcm = rng.integers(-5000, 5000, size=(n_pairs, 2), dtype=np.int16)
    pcm_bytes = pcm.astype('<i2', copy=False).tobytes()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(header + pcm_bytes)
    return contract.sha256_bytes(pcm_bytes)


def write_receipt(path, stem, pcm_sha, n_pairs=SAMPLE_PAIRS, *, max_jump_ns=50000):
    ident = mf.cl.parse_stem(stem)
    t0_ns = clk.stamp_to_ns(ident.stamp) + 3700000000
    t1_ns = t0_ns + (int(n_pairs) * 10 ** 9) // SAMPLE_RATE
    doc = {
        'stem': stem,
        'sample_pairs': int(n_pairs),
        'iq_pcm_sha256': pcm_sha,
        'first_timestamp_sample_and_unix_ns': [0, int(t0_ns)],
        'last_timestamp_sample_and_unix_ns': [int(n_pairs), int(t1_ns)],
        'max_abs_timestamp_jump_ns': int(max_jump_ns),
    }
    Path(path).write_bytes(contract.dumps_json(doc).encode('ascii'))
    return doc


def write_timing_csv(path, n_pairs=SAMPLE_PAIRS, stem=None):
    t0_ns = clk.stamp_to_ns(mf.cl.parse_stem(stem).stamp) + 3700000000
    lines = ['sample_offset,sample_pairs,receiver_unix_ns']
    step = 4800
    s = 0
    while s < int(n_pairs):
        pkt_n = min(step, int(n_pairs) - s)
        t_ns = t0_ns + (s * 10 ** 9) // SAMPLE_RATE
        lines.append('%d,%d,%d' % (s, pkt_n, t_ns))
        s += pkt_n
    Path(path).write_bytes(('\n'.join(lines) + '\n').encode('ascii'))


def _git(root, *args):
    r = subprocess.run(
        ['git', '-C', str(root)] + list(args),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if r.returncode != 0:
        raise RuntimeError('git %s failed: %s' % (args, r.stderr.decode('utf-8', 'replace')))
    return r.stdout.decode('utf-8', 'replace').strip()


def make_synthetic_repo(tmp_path, *, block_id='20261210T220000Z', start_utc='2026-12-10T22:00:00Z',
                        end_utc='2026-12-10T22:10:00Z', freqs=(6140,), cells_spec=None,
                        with_start_end=True, with_csv=True, extra_files=()):
    """Build a standalone committed git repo + BLOCKDIR + pins.json + ANALYIS-SPEC.md for unit tests."""
    repo = Path(tmp_path) / 'repo'
    m1 = repo / 'examples' / 'dec05' / 'm1-capture'
    bdir = Path(tmp_path) / 'blockdir'
    bdir.mkdir(parents=True, exist_ok=True)
    m1.mkdir(parents=True, exist_ok=True)
    (repo / 'scripts').mkdir(parents=True, exist_ok=True)
    (repo / 'models').mkdir(parents=True, exist_ok=True)

    # Copy minimal pinned files so check_pins works identically against real hashes
    for rel in cn.REQUIRED_HARD_PINS:
        src = REPO / rel
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
    # Copy real ANALYSIS-SPEC.md and real pins.json
    spec_dst = repo / cn.SPEC_REL
    spec_dst.parent.mkdir(parents=True, exist_ok=True)
    spec_dst.write_bytes((REPO / cn.SPEC_REL).read_bytes())

    pins_dst = repo / cn.PINS_REL
    pins_dst.parent.mkdir(parents=True, exist_ok=True)
    pins_dst.write_bytes((REPO / cn.PINS_REL).read_bytes())

    if cells_spec is None:
        cells_spec = []
        b0_ms = clk.utc_to_ms(start_utc)
        for khz in freqs:
            for site in ('jl1edu', 'edo'):
                cells_spec.append({'site': site, 'khz': int(khz), 'stamp': block_id, 'receipt': True,
                                   'csv': with_csv, 'n_pairs': SAMPLE_PAIRS})

    manifest_cells = []
    for idx, cs in enumerate(sorted(cells_spec, key=lambda x: '%s-%d-%s' % (x['site'], x['khz'], x['stamp']))):
        stem = '%s-%d-%s' % (cs['site'], cs['khz'], cs['stamp'])
        wav_p = bdir / (stem + '.wav')
        n_pairs = cs.get('n_pairs', SAMPLE_PAIRS)
        pcm_sha = write_pcm_wav(wav_p, n_pairs=n_pairs, seed=10 + idx)
        rec_sha = None
        if cs.get('receipt', True):
            rec_p = bdir / (stem + '.wav.json')
            write_receipt(rec_p, stem, pcm_sha, n_pairs=n_pairs)
            rec_sha = contract.sha256_file(rec_p)
        csv_sha = None
        if cs.get('csv', with_csv) and cs.get('receipt', True):
            csv_p = bdir / (stem + '.wav.timing.csv')
            write_timing_csv(csv_p, n_pairs=n_pairs, stem=stem)
            csv_sha = contract.sha256_file(csv_p)
        manifest_cells.append({
            'stem': stem,
            'site': cs['site'],
            'khz': int(cs['khz']),
            'wav_bytes': wav_p.stat().st_size,
            'wav_sha256': contract.sha256_file(wav_p),
            'receipt_sha256': rec_sha,
            'timing_csv_sha256': csv_sha,
        })

    se_sha = None
    if with_start_end:
        se_p = bdir / 'start_end.txt'
        se_text = 'start_utc=%s\nend_utc=%s\nend_hhmm=%s\n' % (start_utc, end_utc, end_utc[11:16])
        se_p.write_bytes(se_text.encode('ascii'))
        se_sha = contract.sha256_file(se_p)

    manifest = {
        'manifest_version': 1,
        'block_id': block_id,
        'start_utc': start_utc,
        'end_utc': end_utc,
        'frequencies_khz': sorted(set(int(f) for f in freqs)),
        'start_end_sha256': se_sha,
        'cells': sorted(manifest_cells, key=lambda c: c['stem']),
    }
    man_path = m1 / 'blocks' / block_id / 'manifest.json'
    man_path.parent.mkdir(parents=True, exist_ok=True)
    man_path.write_bytes(contract.dumps_json(manifest).encode('ascii'))

    for path_rel, body in extra_files:
        p = repo / path_rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)

    _git(repo, 'init')
    _git(repo, 'config', 'user.email', 'test@example.com')
    _git(repo, 'config', 'user.name', 'Test User')
    _git(repo, 'add', '.')
    _git(repo, 'commit', '-m', 'init synthetic repo')

    return {
        'repo': repo,
        'm1': m1,
        'block_dir': bdir,
        'manifest_path': man_path,
        'manifest': manifest,
        'spec_sha256': contract.sha256_file(spec_dst),
        'pins_path': pins_dst,
    }


def make_unit_du(counter, phase, mode_byte=0x50):
    """Deterministic valid 716-byte unit with clean mode byte positions."""
    du = np.zeros(716, dtype=np.uint8)
    for mpos in ar.clk._mode_mix().MODE_POSITIONS:
        du[mpos] = mode_byte
    du[0] = counter & 0xFF
    du[1] = phase & 0xFF
    return du


def make_synthetic_cell_runners(b0_ms, *, cell_modes=None, k_spread_override=None,
                                n_groups=30, c5_fail_pair=None, exit_code_by_stem=None):
    """Build deterministic offline stubs (canary, cold, timing, prefix, solver, audit, batch) for run_block."""
    cell_modes = dict(cell_modes or {})
    k_spread_override = dict(k_spread_override or {})
    exit_code_by_stem = dict(exit_code_by_stem or {})

    c0 = C.C_REF + (int(b0_ms) - C.T_REF_MS + 1199) // 1200 + 2
    base_E = np.array([1920 + 640 * 30 * r for r in range(n_groups * 3)], dtype=np.int64)

    def canary_fn(repo_root, out_dir):
        return {
            'cell': cn.CANARY_CELL,
            'wav_sha256': cn.CANARY_WAV_SHA256,
            'data_units_npz_sha256': cn.CANARY_DU_SHA256,
            'msc_bin_sha256': cn.CANARY_MSC_SHA256,
            'E_checks': {'records': 2994, 'E_distinct': 2994, 'E0': 119040, 'E_last': 57583360},
            'audit_canary': {'groups': 17, 'matched': 17},
        }

    def cold_runner(stem, wav_path, rx_dir):
        rx = Path(rx_dir)
        (rx / 'rf').mkdir(parents=True, exist_ok=True)
        (rx / 'transport').mkdir(parents=True, exist_ok=True)
        (rx / 'rf' / 'Dream.ini').write_text('[Dream]\n', encoding='ascii')

        mode = cell_modes.get(stem, 'ok')
        if mode == 'killed':
            return {'exit_code': None, 'killed': True}
        if mode == 'no_lock':
            (rx / 'rf' / 'msc.bin').write_bytes(b'')
            return {'exit_code': 0, 'killed': False}
        if mode == 'cold_pass_failed_bad_msc':
            (rx / 'rf' / 'msc.bin').write_bytes(b'x' * 700)
            return {'exit_code': 1, 'killed': False}
        if mode == 'cold_pass_failed_no_transport':
            (rx / 'rf' / 'msc.bin').write_bytes(b'x' * 732)
            return {'exit_code': 1, 'killed': False}

        # Populate valid units (n_groups * 3) anchored to this cell's own stamp when stamped after b0
        ident = mf.cl.parse_stem(stem)
        stamp_ms = clk.stamp_to_ns(ident.stamp) // 1000000
        c_cell0 = C.C_REF + (int(stamp_ms) - C.T_REF_MS + 1199) // 1200 + 2
        n_units = n_groups * 3
        counters = np.array([c_cell0 + i // 3 for i in range(n_units)], dtype=np.int64)
        phases = np.array([i % 3 for i in range(n_units)], dtype=np.uint8)
        du = np.stack([make_unit_du(int(c), int(p)) for c, p in zip(counters, phases)])
        msc_path = rx / 'rf' / 'msc.bin'
        msc_bytes = b''.join(struct.pack('<I', 728) + bytes([i % 251]) * 728 for i in range(n_units))
        msc_path.write_bytes(msc_bytes)
        np.savez(rx / 'transport' / 'data_units.npz', counters=counters, phases=phases, du=du)
        dump = str(msc_path.resolve())
        prov = {'%d,%d,%d' % (int(c), int(p), q): [[dump, i]]
                for i, (c, p) in enumerate(zip(counters, phases)) for q in range(4)}
        (rx / 'transport' / 'provenance.json').write_bytes(contract.dumps_json(prov).encode('ascii'))
        return {'exit_code': exit_code_by_stem.get(stem, 0), 'killed': False}

    def timing_runner(stem, wav_path, rx_dir, timing_dir):
        td = Path(timing_dir)
        td.mkdir(parents=True, exist_ok=True)
        shutil_msc = td / 'msc.bin'
        shutil_msc.write_bytes((Path(rx_dir) / 'rf' / 'msc.bin').read_bytes())

        wav_real = str(Path(wav_path).resolve())
        dump_real = str(shutil_msc.resolve())

        ident = mf.cl.parse_stem(stem)
        stamp_ms = clk.stamp_to_ns(ident.stamp) // 1000000
        c_cell0 = C.C_REF + (int(stamp_ms) - C.T_REF_MS + 1199) // 1200 + 2
        t_stamp_ns = clk.stamp_to_ns(ident.stamp)
        lines = ['openat(-100, "%s", O_RDONLY) = 3<%s>' % (wav_real, wav_real)]
        pos = 44
        lines.append('read(3<%s>, "", 44) = 44' % wav_real)

        n_units = n_groups * 3
        spread_step = k_spread_override.get(stem, 0)
        for i in range(n_units):
            c = c_cell0 + i // 3
            p = i % 3
            # desired t_a = T(c) + 400p ms + 3.70s + optional per-unit spread ramp
            target_ns = (C.T_REF_MS + C.GROUP_MS * (c - C.C_REF) + C.PHASE_MS * p) * 1000000 + 3700000000
            if spread_step:
                # Linear ramp exceeding SPREAD_MAX_S = 0.10 s
                target_ns += (i - n_units // 2) * spread_step
            sample_idx = max(0, min(SAMPLE_PAIRS - 640, ((target_ns - (t_stamp_ns + 3700000000)) * SAMPLE_RATE) // 10 ** 9))
            target_byte = 44 + ((sample_idx + 639) // 640) * 640 * 4
            if target_byte > pos:
                delta = target_byte - pos
                lines.append('read(3<%s>, "", %d) = %d' % (wav_real, delta, delta))
                pos = target_byte
            lines.append('write(4<%s>, "", 732) = 732' % dump_real)
        (td / 'strace.log').write_text('\n'.join(lines) + '\n', encoding='ascii')
        return {'status': 'ok', 'returncode': 0}

    def dream_prefix_factory(repo_root, wav_by_stem, rx_by_stem):
        def run_dream_for(stem):
            ident = mf.cl.parse_stem(stem)
            stamp_ms = clk.stamp_to_ns(ident.stamp) // 1000000
            c_cell0 = C.C_REF + (int(stamp_ms) - C.T_REF_MS + 1199) // 1200 + 2
            def run_dream(n_pairs):
                # Reconstruct exact count of records emitted up to n_pairs
                n_units = n_groups * 3
                spread_step = k_spread_override.get(stem, 0)
                t_stamp_ns = clk.stamp_to_ns(ident.stamp)
                em = []
                pos = 44
                for i in range(n_units):
                    c = c_cell0 + i // 3
                    p = i % 3
                    target_ns = (C.T_REF_MS + C.GROUP_MS * (c - C.C_REF) + C.PHASE_MS * p) * 1000000 + 3700000000
                    if spread_step:
                        target_ns += (i - n_units // 2) * spread_step
                    sample_idx = max(0, min(SAMPLE_PAIRS - 640, ((target_ns - (t_stamp_ns + 3700000000)) * SAMPLE_RATE) // 10 ** 9))
                    target_byte = 44 + ((sample_idx + 639) // 640) * 640 * 4
                    if target_byte > pos:
                        pos = target_byte
                    em.append((pos - 44) // 4)
                if c5_fail_pair == (ident.site, ident.khz):
                    return 0
                return sum(1 for e in em if e <= n_pairs)
            return run_dream
        return run_dream_for

    class StubModel:
        pass

    def stub_solver(tails, mdl, present=None, alternatives=6, prev_unit=None):
        cands = np.zeros((6, 16), dtype=np.uint8)
        cands[0, 0] = 0x11
        n_alt = max(0, min(int(alternatives), 6) - 1)
        return {
            'ks': cands[0],
            'alternatives': [{'ks': cands[j]} for j in range(1, 1 + n_alt)],
            'column_margin': [12.5] * 6,
            'cands': cands,
            'margin': np.float64(12.5),
            'margin_bytes0_11': np.float64(12.5),
            'provenance': 'text',
        }

    def stub_audit(items, decoder=None):
        return [0 for _ in items]

    def stub_batch(counters, du, present):
        n = len(counters)
        ks = np.zeros((n, 16), dtype=np.uint8)
        ks[:, 0] = 0x11
        return {'counters': np.asarray(counters, np.int64), 'ks': ks, 'accepted': present.all(axis=1)}

    return {
        'c0': c0,
        'model': StubModel(),
        'canary_fn': canary_fn,
        'cold_runner': cold_runner,
        'timing_runner': timing_runner,
        'dream_prefix_factory': dream_prefix_factory,
        'solver': stub_solver,
        'role0_flags': stub_audit,
        'batch_solver': stub_batch,
    }


def ok_env_seams():
    return {
        'free_bytes_fn': lambda p: 20 * (1024 ** 3),
        'list_processes': lambda: [['python3', 'something_else.py']],
        'version_getter': lambda: ('1.26.4', '1.13.1'),
    }
