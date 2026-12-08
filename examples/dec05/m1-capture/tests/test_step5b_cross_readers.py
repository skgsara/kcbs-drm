"""Step 5b cross-reader integration test: driver.run_block -> session_manifest.py -> aggregate_blocks.py -> role1_audit & listen_inputs."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step5a_support as S5A  # noqa: E402
import step5b_support as S5B  # noqa: E402

import role1_audit as ra  # noqa: E402
from m1lib import aggregate as agg  # noqa: E402
from m1lib import canary as cn  # noqa: E402
from m1lib import clock as clk  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import driver  # noqa: E402
from m1lib import listen_inputs as li  # noqa: E402


def _add_committed_block(repo, block_dir, *, block_id, start_utc, end_utc, freqs):
    manifest_cells = []
    cells_spec = []
    for khz in freqs:
        for site in ('jl1edu', 'edo'):
            cells_spec.append({'site': site, 'khz': int(khz), 'stamp': block_id, 'receipt': True,
                               'csv': True, 'n_pairs': S5A.SAMPLE_PAIRS})
    for idx, cs in enumerate(sorted(cells_spec, key=lambda x: '%s-%d-%s' % (x['site'], x['khz'], x['stamp']))):
        stem = '%s-%d-%s' % (cs['site'], cs['khz'], cs['stamp'])
        wav_p = block_dir / (stem + '.wav')
        pcm_sha = S5A.write_pcm_wav(wav_p, n_pairs=cs['n_pairs'], seed=50 + idx)
        rec_p = block_dir / (stem + '.wav.json')
        S5A.write_receipt(rec_p, stem, pcm_sha, n_pairs=cs['n_pairs'])
        csv_p = block_dir / (stem + '.wav.timing.csv')
        S5A.write_timing_csv(csv_p, n_pairs=cs['n_pairs'], stem=stem)
        manifest_cells.append({
            'stem': stem,
            'site': cs['site'],
            'khz': int(cs['khz']),
            'wav_bytes': wav_p.stat().st_size,
            'wav_sha256': contract.sha256_file(wav_p),
            'receipt_sha256': contract.sha256_file(rec_p),
            'timing_csv_sha256': contract.sha256_file(csv_p),
        })
    se_p = block_dir / 'start_end.txt'
    se_p.write_text('start_utc=%s\nend_utc=%s\nend_hhmm=%s\n' % (start_utc, end_utc, end_utc[11:16]), encoding='ascii')
    man = {
        'manifest_version': 1,
        'block_id': block_id,
        'start_utc': start_utc,
        'end_utc': end_utc,
        'frequencies_khz': sorted(set(int(f) for f in freqs)),
        'start_end_sha256': contract.sha256_file(se_p),
        'cells': sorted(manifest_cells, key=lambda c: c['stem']),
    }
    man_path = repo / 'examples' / 'dec05' / 'm1-capture' / 'blocks' / block_id / 'manifest.json'
    man_path.parent.mkdir(parents=True, exist_ok=True)
    man_path.write_bytes(contract.dumps_json(man).encode('ascii'))
    return man_path, man


def test_end_to_end_driver_session_manifest_aggregate_role1_and_listen(tmp_path):
    # 1. Initialize 2-block repo (Night 1: 3205+6140 valid; Night 2: 3205 valid, 6140 partial + separate attempt 2)
    b1_id = '20261210T220000Z'
    b2_id = '20261211T204500Z'
    setup1 = S5A.make_synthetic_repo(
        tmp_path, block_id=b1_id, start_utc='2026-12-10T22:00:00Z', end_utc='2026-12-10T22:10:00Z',
        freqs=(3205, 6140),
    )
    repo = setup1['repo']
    b2_dir = tmp_path / 'blockdir_2'
    b2_dir.mkdir(parents=True, exist_ok=True)
    b2_man_path, _b2_man = _add_committed_block(
        repo, b2_dir, block_id=b2_id, start_utc='2026-12-11T20:45:00Z', end_utc='2026-12-11T20:55:00Z',
        freqs=(3205, 6140),
    )
    reg_path = setup1['m1'] / 'results' / 'session' / 'recorded-blocks.txt'
    reg_path.parent.mkdir(parents=True, exist_ok=True)
    reg_path.write_text(
        '%s,2026-12-10T22:00:00Z,2026-12-10T22:10:00Z\n'
        '%s,2026-12-11T20:45:00Z,2026-12-11T20:55:00Z\n' % (b1_id, b2_id),
        encoding='ascii',
    )
    S5B.git(repo, 'add', str(b2_man_path.relative_to(repo)), str(reg_path.relative_to(repo)))
    S5B.git(repo, 'commit', '-m', 'add block 2 and registry')

    out_root = tmp_path / 'out_root'
    out1 = out_root / b1_id
    out2 = out_root / b2_id
    out2_supp = tmp_path / 'out_attempt2' / b2_id

    r1 = S5A.make_synthetic_cell_runners(clk.utc_to_ms('2026-12-10T22:00:00Z'))
    driver.run_block(
        repo_root=repo, manifest_path=setup1['manifest_path'], block_dir=setup1['block_dir'],
        out_dir=out1, canary_fn=r1['canary_fn'], cold_runner=r1['cold_runner'],
        timing_runner=r1['timing_runner'], dream_prefix_factory=r1['dream_prefix_factory'],
        solver=r1['solver'], role0_flags=r1['role0_flags'], model=r1['model'], **S5A.ok_env_seams(),
    )

    r2 = S5A.make_synthetic_cell_runners(clk.utc_to_ms('2026-12-11T20:45:00Z'))
    clock = [0.0]
    orig_solver = r2['solver']
    def ticking(tails, mdl, **kw):
        clock[0] += 10.0
        return orig_solver(tails, mdl, **kw)
    r2['solver'] = ticking
    driver.run_block(
        repo_root=repo, manifest_path=b2_man_path, block_dir=b2_dir, out_dir=out2,
        canary_fn=r2['canary_fn'], cold_runner=r2['cold_runner'], timing_runner=r2['timing_runner'],
        dream_prefix_factory=r2['dream_prefix_factory'], solver=r2['solver'], role0_flags=r2['role0_flags'],
        model=r2['model'], wall_clock=lambda: clock[0], block_wall_limit_s=700.0, **S5A.ok_env_seams(),
    )

    # Attempt 2 written cleanly OUTSIDE out_root (so role1_audit does not reject extra subdirs in out_root!)
    r2_full = S5A.make_synthetic_cell_runners(clk.utc_to_ms('2026-12-11T20:45:00Z'))
    driver.run_block(
        repo_root=repo, manifest_path=b2_man_path, block_dir=b2_dir, out_dir=out2_supp,
        attempt=2, first_report=out2 / 'report.json',
        canary_fn=r2_full['canary_fn'], cold_runner=r2_full['cold_runner'],
        timing_runner=r2_full['timing_runner'], dream_prefix_factory=r2_full['dream_prefix_factory'],
        solver=r2_full['solver'], role0_flags=r2_full['role0_flags'], model=r2_full['model'], **S5A.ok_env_seams(),
    )

    # 2. Build & commit session-manifest.json
    sm_path = setup1['m1'] / 'results' / 'session' / 'session-manifest.json'
    sm_doc = agg.build_session_manifest(repo, out_root)
    agg.write_session_manifest(sm_path, sm_doc)
    S5B.git(repo, 'add', str(sm_path.relative_to(repo)))
    S5B.git(repo, 'commit', '-m', 'commit session-manifest')

    # Commit a matching listen-manifest.json so m1lib.listen_inputs.read_inputs reads the same session
    lm_path = setup1['m1'] / 'results' / 'listen' / 'listen-manifest.json'
    lm_path.parent.mkdir(parents=True, exist_ok=True)
    lm_doc = {
        'version': 1,
        'session_manifest_sha256': contract.sha256_file(sm_path),
        'analysis_spec_sha256': sm_doc['spec_sha256'],
        'blocks': list(sm_doc['blocks']),
        'omitted': [],
    }
    lm_path.write_bytes(contract.dumps_json(lm_doc).encode('ascii'))
    S5B.git(repo, 'add', str(lm_path.relative_to(repo)))
    S5B.git(repo, 'commit', '-m', 'commit listen-manifest')

    # 3. aggregate_blocks agrees across both frequencies and keeps supplementary separate
    agg_doc = agg.aggregate_session(
        sm_path, repo, out_root,
        supplementary_reports={b2_id: out2_supp / 'report.json'},
    )
    assert agg_doc['frequencies']['3205']['blocks_measured'] == {'n': 2, 'm': 2, 'line': '2 of 2 blocks measured'}
    assert agg_doc['frequencies']['3205']['condition_5']['nights'] == 2
    assert agg_doc['frequencies']['6140']['blocks_measured'] == {'n': 1, 'm': 2, 'line': '1 of 2 blocks measured'}
    assert agg_doc['frequencies']['6140']['condition_5']['nights'] == 1
    assert agg_doc['frequencies']['6140']['not_measured_blocks'][0]['block_id'] == b2_id
    assert agg_doc['supplementary'][0]['block_id'] == b2_id and agg_doc['supplementary'][0]['enters_sums'] is False

    # 4. role1_audit reads the exact same committed session seamlessly
    sess_r = ra.load_session(sm_path, out_root, blocks_dir=setup1['m1'] / 'blocks')
    assert [b['block_id'] for b in sess_r.blocks] == [b1_id, b2_id]
    b1_r = ra.read_frequency_block(
        sess_r.blocks[0]['dir'], 6140, sess_r.blocks[0]['report'],
        sess_r.blocks[0]['report']['frequencies']['6140'],
        sess_r.blocks[0]['manifest_sha256'], sess_r.blocks[0]['report_sha256'],
    )
    assert len(b1_r.table) == int(sess_r.blocks[0]['report']['frequencies']['6140']['totals']['S']['S1'])

    # 5. listen_inputs reads the exact same committed session seamlessly (including partial B2:6140)
    lin = li.read_inputs(repo, out_root, session_manifest=sm_path, listen_manifest=lm_path)
    by_pair = {(fb.block_id, fb.frequency_khz): fb for fb in lin.freq_blocks}
    assert by_pair[(b1_id, 3205)].measured is True and by_pair[(b1_id, 6140)].measured is True
    assert by_pair[(b2_id, 3205)].measured is True
    assert by_pair[(b2_id, 6140)].measured is False and by_pair[(b2_id, 6140)].reasons == ['partial']
