"""ANALYSIS-SPEC 1.1 to 1.3, 6.6: cell identity, cell validation V1 to V3, the cold-pass states (T15) and the pass kills of T24.

Expected values come from the spec tables (1.2, 1.3) and from artefacts the tests build with known content; nothing is asserted
from m1lib's own output alone."""
import hashlib
import json
import os
import shutil
import stat
import time

import numpy as np
import pytest

import helpers as H
from conftest import REPO
from m1lib import arrival as ar
from m1lib import cells as cl
from m1lib import clock as clk
from m1lib import merge as mg
from m1lib.constants import RECORD_BYTES

SCOUT_OUT = REPO / 'work' / 'm1-scout' / 'out' / 'decode'
SCOUT_RAW = REPO / 'work' / 'm1-scout' / 'raw'


# ------------------------------------------------------------------------------------------------ 1.1 identity

@pytest.mark.parametrize('stem,expect', [
    ('jl1edu-6140-20261205T180056Z', ('jl1edu', 6140, '20261205T180056Z')),
    ('edo-3205-20261204T220757Z', ('edo', 3205, '20261204T220757Z')),
])
def test_cell_stem_parses_site_khz_stamp(stem, expect):
    assert tuple(cl.parse_stem(stem)) == expect


@pytest.mark.parametrize('stem', [
    'edo-6140-r1-20261205T180056Z',            # a scout cell carries an extra field
    'jl1edu-6140-r2-20261205T204016Z', 'edo-6140-20261205T180056', 'edo-6140-20261205T180056Zx', 'x-6140-20261205T180056Z',
    'edo-7000-20261205T180056Z', 'edo-6140-2026120T180056Z', 'edo-6140-20261205T180056Z.wav', '', 'EDO-6140-20261205T180056Z',
    'edo-6140-20261205T180056Z\n', None, 61])
def test_cell_stem_refusals(stem):
    with pytest.raises(cl.CellNameError):
        cl.parse_stem(stem)


# ------------------------------------------------------------------------------------------------ 1.2 V1 to V3

def _receipt_for(wav, sample_pairs):
    return {'sample_pairs': sample_pairs, 'sample_rate_hz': 48000, 'iq_pcm_sha256': cl.pcm_sha256(wav)}


def test_T15_V1_V2_valid_cell(tmp_path):
    wav = H.write_wav(tmp_path / 'a.wav', 1000, fill=7)
    rc = _receipt_for(wav, 1000)
    assert rc['iq_pcm_sha256'] == hashlib.sha256(bytes([7]) * 4000).hexdigest()        # the PCM bytes after the 44 byte header
    chk = cl.check_wav(wav, rc)
    assert (chk.v1, chk.v2, chk.v3, chk.excluded, chk.state, chk.reasons) == ('pass', 'pass', 'pass', False, 'valid', [])


def test_T24_V1_truncated_wav_is_excluded_and_never_trusted(tmp_path):
    full = H.write_wav(tmp_path / 'full.wav', 1000, fill=3)
    rc = _receipt_for(full, 1000)
    short = H.write_wav(tmp_path / 'short.wav', 600, fill=3)                  # the PCM prefix: its hash cannot match the receipt
    chk = cl.check_wav(short, rc)
    assert chk.state == 'truncated' and chk.excluded and chk.v1 == 'truncated' and chk.v2 == 'na'
    assert chk.reasons == ['shorter_than_receipt']
    # one sample pair short, and a wav cut inside a sample pair: both are shorter than the receipt, so truncated (1.2 V1)
    one_short = H.write_wav(tmp_path / 'one_short.wav', 999, fill=3)
    chk = cl.check_wav(one_short, rc)
    assert (chk.state, chk.excluded) == ('truncated', True)
    cut = tmp_path / 'cut.wav'
    cut.write_bytes(full.read_bytes()[:44 + 3999])                                # 999 pairs and 3 bytes
    assert (cl.check_wav(cut, rc).state, cl.check_wav(cut, rc).excluded) == ('truncated', True)
    exact_minus_one_byte = tmp_path / 'minus1.wav'
    exact_minus_one_byte.write_bytes(full.read_bytes()[:-1])
    assert cl.check_wav(exact_minus_one_byte, rc).state == 'truncated'
    # a header-only wav against a non-empty receipt
    empty = H.write_wav(tmp_path / 'empty.wav', 0)
    assert cl.check_wav(empty, rc).state == 'truncated'


def test_T24_V1_longer_wav_and_bad_headers_fail(tmp_path):
    wav = H.write_wav(tmp_path / 'a.wav', 1000, fill=1)
    rc = _receipt_for(wav, 1000)
    longer = H.write_wav(tmp_path / 'l.wav', 1001, fill=1)
    chk = cl.check_wav(longer, rc)
    assert (chk.state, chk.excluded, chk.v1, chk.reasons) == ('v1_failed', True, 'fail', ['longer_than_receipt'])
    raw = wav.read_bytes()
    for name, mutate in (('mono', lambda b: b[:22] + b'\x01\x00' + b[24:]), ('rate', lambda b: b[:24] + (44100).to_bytes(4, 'little') + b[28:]),
                         ('bits', lambda b: b[:34] + b'\x08\x00' + b[36:]), ('riff', lambda b: b'RIFX' + b[4:]),
                         ('fmt', lambda b: b[:20] + b'\x03\x00' + b[22:]), ('data', lambda b: b[:36] + b'list' + b[40:]),
                         ('block', lambda b: b[:32] + b'\x02\x00' + b[34:])):
        bad = tmp_path / f'{name}.wav'
        bad.write_bytes(mutate(raw))
        chk = cl.check_wav(bad, rc)
        assert (chk.state, chk.excluded, chk.v1) == ('v1_failed', True, 'fail'), name
        assert chk.reasons == ['bad_header'], name
    short_header = tmp_path / 'tiny.wav'
    short_header.write_bytes(raw[:30])
    assert cl.check_wav(short_header, rc).state == 'v1_failed'


def test_T24_V2_pcm_hash_mismatch_is_excluded(tmp_path):
    wav = H.write_wav(tmp_path / 'a.wav', 1000, fill=5)
    rc = _receipt_for(wav, 1000)
    data = bytearray(wav.read_bytes())
    data[44 + 17] ^= 0x01                                                       # one flipped bit in the PCM payload
    wav.write_bytes(bytes(data))
    chk = cl.check_wav(wav, rc)
    assert (chk.state, chk.excluded, chk.v1, chk.v2, chk.reasons) == ('v2_failed', True, 'pass', 'fail', ['pcm_sha256_mismatch'])
    # a flipped bit in the HEADER is not covered by the PCM hash but the header check passes only for the exact PCM format
    wav2 = H.write_wav(tmp_path / 'b.wav', 1000, fill=5)
    assert cl.check_wav(wav2, dict(rc, iq_pcm_sha256='0' * 64)).state == 'v2_failed'
    assert cl.check_wav(wav2, {k: v for k, v in rc.items() if k != 'iq_pcm_sha256'}).state == 'v2_failed'


def test_T15_V3_no_receipt_cell_is_kept_with_tier_k3(tmp_path):
    wav = H.write_wav(tmp_path / 'a.wav', 1000)
    for receipt in (None, {}):
        chk = cl.check_wav(wav, receipt)
        assert (chk.state, chk.excluded, chk.v1, chk.v2, chk.v3) == ('no_receipt', False, 'pass', 'na', 'no_receipt')
    odd = tmp_path / 'odd.wav'
    odd.write_bytes(wav.read_bytes() + b'\x00\x00')                             # no whole number of pairs
    chk = cl.check_wav(odd, None)
    assert (chk.state, chk.excluded, chk.v1, chk.v3) == ('v1_failed', True, 'fail', 'no_receipt')
    # the span and the clock of a no_receipt cell come from the stamp and the wav length; only arrival tier A3
    sel = clk.select_clock_map(receipt=None, rows=None, stamp='20261205T180209Z', wav_sample_pairs=1000)
    assert sel.flags == ['no_receipt'] and sel.clock.tier == 'K3' and not sel.clock.usable_for_arrival
    start = clk.stamp_to_ns('20261205T180209Z')
    assert sel.clock.spans() == [(start, start + 1000 * 1_000_000_000 // 48000)]


def test_T15_load_receipt_missing_empty_unreadable_and_good(tmp_path):
    assert cl.load_receipt(tmp_path / 'nope.json') is None
    (tmp_path / 'empty.json').write_text('')
    assert cl.load_receipt(tmp_path / 'empty.json') is None
    (tmp_path / 'ws.json').write_text('  \n')
    assert cl.load_receipt(tmp_path / 'ws.json') is None
    (tmp_path / 'bad.json').write_text('{"sample_pairs": ')
    assert cl.load_receipt(tmp_path / 'bad.json') is None
    (tmp_path / 'list.json').write_text('[1, 2]')
    assert cl.load_receipt(tmp_path / 'list.json') is None
    (tmp_path / 'good.json').write_text('{"sample_pairs": 5}')
    assert cl.load_receipt(tmp_path / 'good.json') == {'sample_pairs': 5}


# ------------------------------------------------------------------------------------------------ 1.3 / T15 cold-pass

def _rx(tmp_path, name, *, msc=None, transport=None, provenance='{}', corrupt=None):
    """Build rx/ of a cell: msc given as bytes (None: no msc.bin, rf/ present), transport as (counters, phases, du) or None."""
    rx = tmp_path / name / 'rx'
    (rx / 'rf').mkdir(parents=True)
    (rx / 'rf' / 'Dream.ini').write_text('[x]\n')
    if msc is not None:
        (rx / 'rf' / 'msc.bin').write_bytes(msc)
    if transport is not None:
        t = rx / 'transport'
        t.mkdir()
        c, p, d = transport
        np.savez(t / 'data_units.npz', counters=np.asarray(c, dtype=np.int64), phases=np.asarray(p, dtype=np.uint8),
                 du=np.asarray(d, dtype=np.uint8).reshape(len(c), 716))
        (t / 'provenance.json').write_text(provenance)
        if corrupt == 'npz':
            (t / 'data_units.npz').write_bytes(b'not an npz')
        elif corrupt == 'json':
            (t / 'provenance.json').write_text('{"1,0,0": ')
        elif corrupt == 'no_json':
            (t / 'provenance.json').unlink()
        elif corrupt == 'no_npz':
            (t / 'data_units.npz').unlink()
    return rx


def _three_units():
    return [44_406_000] * 3, [0, 1, 2], np.array([np.frombuffer(H.du_bytes(i), np.uint8) for i in range(3)])


def test_T15_no_lock_cell_without_rx_transport_and_without_msc(tmp_path):
    rx = _rx(tmp_path, 'a')                                        # rf/ directory, no msc.bin, no transport directory
    st = cl.cold_pass_state(rx)
    assert (st.state, st.flags, st.transport) == ('no_lock', [], None)
    # no rx directory at all, or no rf directory: still no_lock, no exception
    assert cl.cold_pass_state(tmp_path / 'absent' / 'rx').state == 'no_lock'
    (tmp_path / 'norf' / 'rx').mkdir(parents=True)
    assert cl.cold_pass_state(tmp_path / 'norf' / 'rx').state == 'no_lock'
    # an empty msc.bin (size 0) is no_lock too, whatever the exit code: the artefacts decide, never the exit code
    rx0 = _rx(tmp_path, 'b', msc=b'')
    for code in (None, 0, 1, 137):
        st = cl.cold_pass_state(rx0, exit_code=code)
        assert (st.state, st.flags, st.transport) == ('no_lock', [], None), code
    # even a complete transport next to a zero-size msc.bin does not make the cell ok
    rx1 = _rx(tmp_path, 'c', msc=b'', transport=_three_units())
    assert cl.cold_pass_state(rx1).state == 'no_lock'


def test_T15_cold_pass_failed_msc_size_not_a_multiple_of_732_and_no_transport(tmp_path):
    for size in (1, 731, 733, 1000, 2 * 732 + 1):
        rx = _rx(tmp_path, f'm{size}', msc=b'\x00' * size)
        st = cl.cold_pass_state(rx)
        assert (st.state, st.flags, st.transport) == ('cold_pass_failed', ['msc_size_not_multiple_of_732'], None), size
    # the same with a complete transport on disk: the size rule alone fails the cell (units are not trusted)
    rx = _rx(tmp_path, 'withT', msc=b'\x00' * 733, transport=_three_units())
    assert cl.cold_pass_state(rx).state == 'cold_pass_failed'


def test_T15_cold_pass_failed_transport_absent_or_not_loading(tmp_path):
    msc = b'\x00' * (3 * RECORD_BYTES)
    st = cl.cold_pass_state(_rx(tmp_path, 'none', msc=msc))
    assert st.state == 'cold_pass_failed' and st.flags == ['transport files absent'] and st.transport is None
    for corrupt in ('npz', 'json', 'no_json', 'no_npz'):
        rx = _rx(tmp_path, corrupt, msc=msc, transport=_three_units(), corrupt=corrupt)
        st = cl.cold_pass_state(rx)
        assert st.state == 'cold_pass_failed' and st.transport is None, corrupt
    # arrays of the wrong shape or dtype, or of unequal length, do not load
    bad = tmp_path / 'shape' / 'rx'
    (bad / 'rf').mkdir(parents=True)
    (bad / 'rf' / 'msc.bin').write_bytes(msc)
    (bad / 'transport').mkdir()
    np.savez(bad / 'transport' / 'data_units.npz', counters=np.arange(3, dtype=np.int64), phases=np.arange(3, dtype=np.uint8),
             du=np.zeros((3, 715), np.uint8))
    (bad / 'transport' / 'provenance.json').write_text('{}')
    assert cl.cold_pass_state(bad).state == 'cold_pass_failed'
    np.savez(bad / 'transport' / 'data_units.npz', counters=np.arange(3, dtype=np.int64), phases=np.arange(2, dtype=np.uint8),
             du=np.zeros((3, 716), np.uint8))
    assert cl.cold_pass_state(bad).state == 'cold_pass_failed'
    np.savez(bad / 'transport' / 'data_units.npz', counters=np.arange(3, dtype=np.int64), phases=np.arange(3, dtype=np.uint8),
             du=np.zeros((3, 716), np.int16))
    assert cl.cold_pass_state(bad).state == 'cold_pass_failed'
    # provenance.json that is valid json but not an object
    rx = _rx(tmp_path, 'list', msc=msc, transport=_three_units(), provenance='[1, 2]')
    assert cl.cold_pass_state(rx).state == 'cold_pass_failed'


def test_T15_valid_transport_with_exit_code_1_is_ok_with_cold_exit_nonzero(tmp_path):
    c, p, d = _three_units()
    prov = json.dumps({'44406000,0,0': [['/x/msc.bin', 5]]})
    rx = _rx(tmp_path, 'ok', msc=b'\x00' * (3 * RECORD_BYTES), transport=(c, p, d), provenance=prov)
    st = cl.cold_pass_state(rx, exit_code=1)
    assert st.state == 'ok' and st.flags == ['cold_exit_nonzero']
    assert st.transport.counters.tolist() == c and st.transport.phases.tolist() == p
    assert st.transport.du.dtype == np.uint8 and st.transport.du.shape == (3, 716)
    assert st.transport.du.tobytes() == b''.join(H.du_bytes(i) for i in range(3))
    assert st.transport.provenance == {'44406000,0,0': [['/x/msc.bin', 5]]}
    for code in (None, 0):
        st = cl.cold_pass_state(rx, exit_code=code)
        assert st.state == 'ok' and st.flags == []
    assert cl.cold_pass_state(rx, exit_code=-9).flags == ['cold_exit_nonzero']
    # an empty transport (N = 0) with a non-empty msc.bin is ok: zero units, but a lock
    rx = _rx(tmp_path, 'n0', msc=b'\x00' * RECORD_BYTES, transport=([], [], np.zeros((0, 716), np.uint8)))
    st = cl.cold_pass_state(rx)
    assert st.state == 'ok' and len(st.transport.counters) == 0


def test_T15_load_transport_casts_uint32_counters_to_int64_so_differences_do_not_wrap(tmp_path):
    """The cold-pass transport stores the counters as an unsigned type; every later subtraction (counter - C_REF, c - 1, window
    arithmetic) is signed, so the loaded array must be int64 and a counter below a reference must give a negative difference."""
    rx = _rx(tmp_path, 'u32', msc=b'\x00' * (2 * RECORD_BYTES))
    (rx / 'transport').mkdir()
    np.savez(rx / 'transport' / 'data_units.npz', counters=np.array([44_000_000, 44_000_001], dtype=np.uint32),
             phases=np.array([0, 1], dtype=np.uint8), du=np.zeros((2, 716), dtype=np.uint8))
    (rx / 'transport' / 'provenance.json').write_text('{}')
    tr = cl.load_transport(rx)
    assert tr.counters.dtype == np.int64 and tr.phases.dtype == np.uint8
    assert tr.counters.tolist() == [44_000_000, 44_000_001]
    assert (tr.counters - 44_000_001 - 1).tolist() == [-2, -1]              # no uint32 wrap-around below the reference
    assert cl.cold_pass_state(rx).transport.counters.dtype == np.int64


def test_T15_cold_pass_killed_at_the_wall_limit_is_cold_pass_failed(tmp_path):
    """T24: a pass killed at CELL_WALL_LIMIT_S gives cold_pass_failed, even when the artefacts on disk look complete."""
    rx = _rx(tmp_path, 'k', msc=b'\x00' * (3 * RECORD_BYTES), transport=_three_units())
    st = cl.cold_pass_state(rx, killed=True)
    assert (st.state, st.flags, st.transport) == ('cold_pass_failed', ['killed_at_wall_limit'], None)
    st = cl.cold_pass_state(tmp_path / 'absent' / 'rx', killed=True)
    assert st.state == 'cold_pass_failed'


def test_T15_check_C5_equality_is_not_applicable_when_a_dump_is_absent(tmp_path):
    rx = _rx(tmp_path, 'nl')                                         # a no_lock cell: no cold msc.bin and no timing pass
    assert ar.msc_identity(str(rx / 'rf' / 'msc.bin'), str(tmp_path / 'nl' / 'timing' / 'msc.bin')) == 'not_applicable'
    # a cell with only the cold dump (timing pass skipped) and one with only the timing dump
    cold = tmp_path / 'cold.bin'
    cold.write_bytes(b'a' * 732)
    assert ar.msc_identity(str(cold), str(tmp_path / 'timing_missing.bin')) == 'not_applicable'
    assert ar.msc_identity(str(tmp_path / 'cold_missing.bin'), str(cold)) == 'not_applicable'


def test_T15_zero_unit_cells_cover_their_span_so_their_groups_are_S6_not_S7(tmp_path):
    """no_lock and cold_pass_failed cells count as RECORDED: their span is a covered span, their groups S6 where no other cell
    holds them; with no span at all (no usable clock map) the groups are S7. No exception for a source with zero units."""
    base = clk.counter_time_ns(44_406_100) - 300 * 10 ** 9                       # a K2 span starting 300 s before the counter
    k2 = clk.MapK2(0, base, 48000 * 600, base + 600 * 10 ** 9, 48000 * 600)
    kd = 3_700_000_000
    cells = [clk.CoverageCell('edo-6140-20261204T220000Z', k2.spans(), kd)]
    c = 44_406_100
    assert clk.covered(c, cells)
    empty = H.Src('edo-6140-20261204T220000Z', 'edo', [])                        # a no_lock cell: zero units
    assert len(empty.counters) == 0
    res = mg.merge_frequency([empty])
    assert res.groups == {} and res.conflicts_in == [] and mg.summarize(res)['complete_in'] == 0
    assert mg.structural_status(res.groups.get(c), clk.covered(c, cells)) == 'S6'
    # a counter outside every span (or no cell with a map) is S7
    far = c + 5000                                                              # 6 000 s later
    assert mg.structural_status(res.groups.get(far), clk.covered(far, cells)) == 'S7'
    assert mg.structural_status(None, clk.covered(c, [])) == 'S7'
    # a zero-unit cell next to a cell with units: the merge of the pair equals the merge of the cell alone
    one = H.Src('jl1edu-6140-20261204T220059Z', 'jl1edu', [(c, 0, 10, 0), (c, 1, 20, 1), (c, 2, 30, 2)])
    both = mg.merge_frequency([empty, one])
    alone = mg.merge_frequency([one])
    assert both.groups[c].complete_in == alone.groups[c].complete_in and both.groups[c].t_complete == alone.groups[c].t_complete == 30


def test_T15_zero_unit_cell_kd_comes_from_the_fallbacks():
    got = ar.resolve_kd([('a', 'edo', 6140, None), ('b', 'jl1edu', 6140, 3_650_000_000)])
    assert got['a'].source == 'block' and got['a'].kd_ns == 3_650_000_000
    got = ar.resolve_kd([('a', 'edo', 6140, None)])
    assert got['a'] == ar.KdChoice(3_720_000_000, 'prior', ['kd_prior'])


# ------------------------------------------------------------------------------------------------ timing pass (fake dream)

pytestmark_strace = pytest.mark.skipif(shutil.which('strace') is None or shutil.which('nice') is None,
                                       reason='strace or nice not installed')


def _fake_repo(tmp_path, script):
    repo = tmp_path / 'repo'
    d = repo / 'build' / 'dream-src'
    d.mkdir(parents=True)
    exe = d / 'dream'
    exe.write_text(script)
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    rx = _rx(tmp_path, 'cellrx', msc=b'\x00' * 732)
    return repo, rx


FAKE_DREAM = '''#!/usr/bin/env python3
import os, sys
wav = sys.argv[sys.argv.index('-f') + 1]
dump = os.environ['KCBS_DUMP_MSC']
fd = os.open(wav, os.O_RDONLY)
os.read(fd, 44)
os.lseek(fd, 0, os.SEEK_END)
os.lseek(fd, 44, os.SEEK_SET)
out = os.open(dump, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
for k in range(1, 6):
    os.read(fd, 2560)
    os.write(out, b'x' * 732)
    if k == 2:
        os.pread(fd, 4096, 30000)
        os.write(out, b'y' * 100)
'''


@pytestmark_strace
def test_T2_run_timing_pass_with_a_fake_dream_gives_the_E_the_script_constructs(tmp_path):
    repo, rx = _fake_repo(tmp_path, FAKE_DREAM)
    wav = H.write_wav(tmp_path / 'cell.wav', 20000)                              # 80044 bytes
    td = tmp_path / 'timing'
    res = ar.run_timing_pass(str(repo), os.path.realpath(wav), str(rx), str(td), 60)
    assert res == {'status': 'ok', 'returncode': 0}
    E = ar.parse_strace_file(str(td / 'strace.log'), os.path.realpath(wav), os.path.realpath(td / 'msc.bin'))
    # after read(44), read(2560) x k the position is 44 + 2560 k; the SEEK_END probe never raises it. At k = 2 a pread64 of
    # 4096 bytes at 30000 reaches 34096 > 5164 and raises pos for the rest of the run.
    truth = [(44 + 2560 * k - 44) // 4 for k in (1, 2)] + [(34096 - 44) // 4] * 3
    assert E.tolist() == truth
    assert os.path.getsize(td / 'msc.bin') == 5 * 732 + 100                    # the 100-byte write is no record (non-732)
    assert (td / 'Dream.ini').read_text() == '[x]\n'                             # copied from the cold pass
    # the cold-pass dump (a different file) and this dump are told apart by msc_identity
    assert ar.msc_identity(str(rx / 'rf' / 'msc.bin'), str(td / 'msc.bin')) == 'fail'
    assert not ar.check_E(E, 20000, 5)


@pytestmark_strace
def test_T24_timing_pass_killed_at_the_wall_limit_is_void_and_the_cell_goes_to_tier_a3(tmp_path):
    marker = f'31.{os.getpid() % 90 + 10}'
    repo, rx = _fake_repo(tmp_path, f'#!/bin/sh\nsleep {marker}\n')
    wav = H.write_wav(tmp_path / 'cell.wav', 2000)
    td = tmp_path / 'timing'
    t0 = time.monotonic()
    res = ar.run_timing_pass(str(repo), os.path.realpath(wav), str(rx), str(td), 1.5)
    assert res == {'status': 'killed', 'returncode': None}
    assert time.monotonic() - t0 < 20                                           # killed at the limit, not after the sleep
    for _ in range(40):                                                         # the whole process group is gone
        gone = shutil.which('pgrep') is None or __import__('subprocess').run(
            ['pgrep', '-f', f'sleep {marker}'], capture_output=True).returncode == 1
        if gone:
            break
        time.sleep(0.05)
    assert gone
    # a killed pass leaves a partial msc.bin/strace.log that must not be used: the driver passes void_reasons, E is not valid
    cell = ar.CellInput('edo-6140-20261204T220757Z', 'edo', 6140, np.array([44_406_000]), np.array([0], np.uint8),
                        np.zeros((1, 716), np.uint8), {}, str(td / 'msc.bin'), 2000, clock=clk.MapK2(0, 10 ** 18, 2000, 10 ** 18 + 10 ** 9, 2000),
                        E=np.array([1, 2], dtype=np.int64), n_msc_records=2, msc_identity='pass', void_reasons=['timing_pass_killed'])
    prep = ar.prepare_cell(cell)
    assert not prep.e_valid and 'timing_pass_killed' in prep.e_reasons and not prep.e_mask.any() and prep.own_kd_ns is None


@pytestmark_strace
def test_T24_timing_pass_that_fails_returns_failed(tmp_path):
    repo, rx = _fake_repo(tmp_path, '#!/bin/sh\nexit 3\n')
    wav = H.write_wav(tmp_path / 'cell.wav', 2000)
    res = ar.run_timing_pass(str(repo), os.path.realpath(wav), str(rx), str(tmp_path / 'timing'), 30)
    assert res['status'] == 'failed' and res['returncode'] == 3


def test_T2_timing_pass_command_is_the_one_of_2_2():
    cmd = ar.timing_pass_command('/r', '/w/x.wav')
    assert cmd == ['strace', '-f', '-y', '-s', '0', '-e', 'trace=openat,read,pread64,write,lseek', '-o', 'strace.log',
                   '/r/build/dream-src/dream', '-c', '6', '--sigsrate', '48000', '-m', '1', '-f', '/w/x.wav', '--mlciter', '1']


# ------------------------------------------------------------------------------------------------ real scout artefacts

@pytest.mark.devdata
def test_T15_real_scout_cells_that_did_not_lock_are_no_lock_and_the_others_ok():
    """Spec 1.3 (development data): every Dec-5 scout cell that did not lock has rx/report.json status no_msc_output, an rf/
    directory without msc.bin and no transport directory; the four that locked have a transport."""
    if not SCOUT_OUT.is_dir():
        pytest.skip('scout decode directory missing')
    states = {}
    for d in sorted(SCOUT_OUT.iterdir()):
        if not d.is_dir():
            continue
        rx = d / 'rx'
        report = json.loads((rx / 'report.json').read_text())
        st = cl.cold_pass_state(rx)
        states[d.name] = (st.state, report['status'])
        if report['status'] == 'no_msc_output':
            assert not (rx / 'rf' / 'msc.bin').exists() and not (rx / 'transport').exists()
            assert (st.state, st.flags, st.transport) == ('no_lock', [], None)
        else:
            assert report['status'] == 'transport_only'
            size = (rx / 'rf' / 'msc.bin').stat().st_size
            assert size % 732 == 0 and size > 0
            assert st.state == 'ok' and st.transport is not None and len(st.transport.counters) > 0
            assert st.transport.du.shape == (len(st.transport.counters), 716)
    assert sorted(v[0] for v in states.values()) == ['no_lock'] * 5 + ['ok'] * 4


@pytest.mark.devdata
def test_T15_V3_real_scout_cells_with_an_empty_receipt_are_no_receipt_and_the_zero_length_ones_do_not_raise():
    if not SCOUT_RAW.is_dir():
        pytest.skip('scout raw directory missing')
    empty = ['edo-3205-r1-20261205T180209Z', 'edo-6140-r1-20261205T180209Z']              # the two of the spec ("the scout had two")
    for stem in empty:
        wav = SCOUT_RAW / f'{stem}.wav'
        assert (SCOUT_RAW / f'{stem}.wav.json').stat().st_size == 0
        rc = cl.load_receipt(SCOUT_RAW / f'{stem}.wav.json')
        chk = cl.check_wav(wav, rc)
        assert (chk.state, chk.excluded) == ('no_receipt', False)
        pairs = (wav.stat().st_size - 44) // 4
        sel = clk.select_clock_map(receipt=rc, rows=None, stamp=stem.rsplit('-', 1)[1], wav_sample_pairs=pairs)
        assert sel.clock.tier == 'K3' and not sel.clock.usable_for_arrival
    # the seven zero-length wavs (44 bytes, sample_pairs 0, csv without rows): no exception anywhere on the way to a clock map
    zero = sorted(p for p in SCOUT_RAW.glob('*.wav') if p.stat().st_size == 44)
    assert len(zero) == 7
    for wav in zero:
        rc = cl.load_receipt(str(wav) + '.json')
        assert rc['sample_pairs'] == 0
        chk = cl.check_wav(wav, rc)
        assert chk.state == 'valid'
        rows = clk.read_timing_csv(str(wav) + '.timing.csv')
        sel = clk.select_clock_map(receipt=rc, rows=rows, stamp=wav.stem.rsplit('-', 1)[1], wav_sample_pairs=0)
        assert sel.clock is None and 'no_clock_points' in sel.flags
