"""Step 5a tests: cross-spec consumer contract check T27 across interface, role1_audit, and listen_inputs
(ANALYSIS-SPEC 6.2, 6.8 T27, ROLE1-TRUTH-SPEC 3.1, LISTEN-SESSION-SPEC 2.1-2.4)."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step5a_support as S  # noqa: E402

import role1_audit as ra  # noqa: E402
from m1lib import clock as clk  # noqa: E402
from m1lib import contract  # noqa: E402
from m1lib import driver  # noqa: E402
from m1lib import groups as grpmod  # noqa: E402
from m1lib import interface  # noqa: E402
from m1lib import keys as keymod  # noqa: E402
from m1lib import listen_inputs as li  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402


def _make_block_output(tmp_path, *, freqs=(6140,), k_spread_override=None, partial=False):
    setup = S.make_synthetic_repo(tmp_path, freqs=freqs)
    out = tmp_path / 'out'
    runners = S.make_synthetic_cell_runners(
        clk.utc_to_ms(setup['manifest']['start_utc']),
        k_spread_override=k_spread_override,
    )
    extra = {}
    if partial:
        clock = [0.0]
        orig = runners['solver']
        def slow(tails, mdl, **kw):
            clock[0] += 15.0
            return orig(tails, mdl, **kw)
        runners['solver'] = slow
        extra = {'wall_clock': lambda: clock[0], 'block_wall_limit_s': 1000.0}

    rep = driver.run_block(
        repo_root=setup['repo'],
        manifest_path=setup['manifest_path'],
        block_dir=setup['block_dir'],
        out_dir=out,
        canary_fn=runners['canary_fn'],
        cold_runner=runners['cold_runner'],
        timing_runner=runners['timing_runner'],
        dream_prefix_factory=runners['dream_prefix_factory'],
        solver=runners['solver'],
        role0_flags=runners['role0_flags'],
        model=runners['model'],
        **S.ok_env_seams(),
        **extra,
    )
    return setup, out, rep


def test_T27_contract_with_interface_role1_and_listen_readers(tmp_path):
    setup, out, rep = _make_block_output(tmp_path, freqs=(6140,))
    report = interface.load_report(out / 'report.json')
    interface.check_report(report)
    assert report['constants'] == contract.CONSTANTS
    assert 'hard_pins' in report['pins'] and 'info_only' in report['pins']
    assert report['canary'] is not None
    entry = interface.frequency_entry(report, 6140)
    assert entry is not None and entry['valid'] is True and entry['partial'] is False and entry['stage'] == 'done'
    assert interface.frequency_entry(report, 3205) is None
    assert set(entry['checks']) == set('C%d' % i for i in range(1, 14))

    # 1. m1lib.interface consumer
    fb = interface.read_frequency_block(out, 6140, report)
    assert fb.counters.dtype == np.int64
    assert fb.keys.margin5.dtype == np.float64 and fb.keys.margin8.dtype == np.float64
    with np.load(out / 'keys_6140.npz', allow_pickle=False) as kz:
        assert kz['counters'].dtype == np.uint32
        assert kz['margin5'].dtype == np.float32 and kz['margin8'].dtype == np.float32
        assert kz['choice'].dtype == np.int16 and set(np.unique(kz['choice']).tolist()) <= {-1, 0}
        assert np.array_equal(fb.keys.margin5, kz['margin5'].astype(np.float64))
        assert np.array_equal(fb.keys.margin8, kz['margin8'].astype(np.float64))
    assert fb.sidecar['frequency_khz'] == 6140
    assert fb.sidecar['cutoff'] == {'base': 't_ref', 'D_MS': 4000, 'LAMBDA_MS': 0}

    # 2. LISTEN-SESSION-SPEC reader + build check B6
    l_in = li.read_frequency_block_input(out, setup['manifest']['block_id'], 6140, report)
    assert l_in.measured is True and l_in.reasons == []
    assert l_in.labels_available is True

    # 3. ROLE1-TRUTH-SPEC session loader + read_frequency_block
    bid = setup['manifest']['block_id']
    out_root = tmp_path / 'out_root'
    out_root.mkdir()
    (out_root / bid).symlink_to(out)
    sm = {
        'version': 1,
        'spec_sha256': setup['spec_sha256'],
        'blocks': [{
            'block_id': bid,
            'manifest_sha256': contract.sha256_file(setup['manifest_path']),
            'report_sha256': contract.sha256_file(out / 'report.json'),
        }],
    }
    sm_path = setup['m1'] / 'results' / 'session' / 'session-manifest.json'
    sm_path.parent.mkdir(parents=True, exist_ok=True)
    sm_path.write_bytes(contract.dumps_json(sm).encode('ascii'))
    sess = ra.load_session(sm_path, out_root, blocks_dir=setup['m1'] / 'blocks')
    b0 = sess.blocks[0]
    r_read = ra.read_frequency_block(b0['dir'], 6140, b0['report'], b0['report']['frequencies']['6140'],
                                     b0['manifest_sha256'], b0['report_sha256'])
    assert len(r_read.table) == int(entry['totals']['S']['S1'])
    # report['pins'] is accepted cleanly by role1_audit.check_environment against real repo hard pins
    env_reasons = ra.check_environment(
        setup['repo'], report_pins=[report['pins']],
        interpreter={'python': '3.11.18', 'numpy': '1.26.4', 'scipy': '1.13.1'},
    )
    assert 'pin_mismatch' not in env_reasons


def test_T27_valid_false_and_partial_refused_per_frequency_block_only(tmp_path):
    # 1. C1 spread voids 6140 while 3205 stays valid and readable
    setup1, out1, rep1 = _make_block_output(
        tmp_path / 'vf', freqs=(3205, 6140),
        k_spread_override={
            'jl1edu-6140-20261210T220000Z': 12000000,
            'edo-6140-20261210T220000Z': 12000000,
        },
    )
    assert rep1['frequencies']['6140']['valid'] is False and rep1['frequencies']['3205']['valid'] is True
    with pytest.raises(Refusal) as ex_i:
        interface.read_frequency_block(out1, 6140, rep1)
    assert ex_i.value.reasons == ['valid_false'] and not ex_i.value.run_level
    assert interface.read_frequency_block(out1, 3205, rep1).frequency_khz == 3205
    li_6140 = li.read_frequency_block_input(out1, setup1['manifest']['block_id'], 6140, rep1)
    li_3205 = li.read_frequency_block_input(out1, setup1['manifest']['block_id'], 3205, rep1)
    assert li_6140.measured is False and li_6140.reasons == ['valid_false'] and li_3205.measured is True

    # 2. 3h partial on one frequency leaves the other readable
    setup2, out2, rep2 = _make_block_output(tmp_path / 'pf', freqs=(3205, 6140), partial=True)
    assert rep2['frequencies']['6140']['partial'] is True and rep2['frequencies']['3205']['partial'] is False
    with pytest.raises(Refusal) as ex_p:
        interface.read_frequency_block(out2, 6140, rep2)
    assert ex_p.value.reasons == ['partial'] and not ex_p.value.run_level
    assert interface.read_frequency_block(out2, 3205, rep2).frequency_khz == 3205
    li_p = li.read_frequency_block_input(out2, setup2['manifest']['block_id'], 6140, rep2)
    assert li_p.measured is False and li_p.reasons == ['partial']


def _rehash_report_output(out_dir, khz, filename):
    p = Path(out_dir) / 'report.json'
    rep = json.loads(p.read_text(encoding='ascii'))
    rep['frequencies'][str(khz)]['outputs'][filename] = contract.sha256_file(Path(out_dir) / filename)
    p.write_bytes(contract.dumps_json(rep).encode('ascii'))
    return rep


def test_T27_legacy_choice_and_missing_column_mixed_rx_refused_by_all_readers(tmp_path):
    setup, out, _rep = _make_block_output(tmp_path, freqs=(6140,))
    bid = setup['manifest']['block_id']

    # Plant choice > 0 in keys_6140.npz
    kp = out / 'keys_6140.npz'
    orig_k = kp.read_bytes()
    with np.load(kp, allow_pickle=False) as z:
        arrays = {k: z[k].copy() for k in z.files}
    arrays['choice'][0] = 1
    np.savez(kp, **arrays)
    rep_lc = _rehash_report_output(out, 6140, 'keys_6140.npz')
    with pytest.raises(Refusal) as ex_i:
        interface.read_frequency_block(out, 6140, rep_lc)
    assert 'legacy_choice' in ex_i.value.reasons
    li_lc = li.read_frequency_block_input(out, bid, 6140, rep_lc)
    assert li_lc.measured is False and 'legacy_choice' in li_lc.reasons
    with pytest.raises(ra.Refusal) as ex_r:
        ra.read_frequency_block(out, 6140, rep_lc, rep_lc['frequencies']['6140'], '0' * 64, '0' * 64)
    assert 'legacy_choice' in ex_r.value.reasons
    kp.write_bytes(orig_k)

    # Plant missing column mixed_rx in groups_6140.csv
    gp = out / 'groups_6140.csv'
    lines = gp.read_text(encoding='ascii').splitlines()
    hdr = lines[0].split(',')
    idx = hdr.index('mixed_rx')
    stripped = [','.join(line.split(',')[:idx] + line.split(',')[idx + 1:]) for line in lines]
    gp.write_bytes(('\n'.join(stripped) + '\n').encode('ascii'))
    rep_mc = json.loads((out / 'report.json').read_text(encoding='ascii'))
    rep_mc['frequencies']['6140']['outputs']['keys_6140.npz'] = contract.sha256_file(kp)
    rep_mc['frequencies']['6140']['outputs']['groups_6140.csv'] = contract.sha256_file(gp)
    (out / 'report.json').write_bytes(contract.dumps_json(rep_mc).encode('ascii'))

    with pytest.raises(Refusal) as ex_i2:
        interface.read_frequency_block(out, 6140, rep_mc)
    assert 'missing_column_mixed_rx' in ex_i2.value.reasons
    li_mc = li.read_frequency_block_input(out, bid, 6140, rep_mc)
    assert li_mc.measured is False and 'missing_column_mixed_rx' in li_mc.reasons
    with pytest.raises(ra.Refusal) as ex_r2:
        ra.read_frequency_block(out, 6140, rep_mc, rep_mc['frequencies']['6140'], '0' * 64, '0' * 64)
    assert 'missing_column_mixed_rx' in ex_r2.value.reasons
