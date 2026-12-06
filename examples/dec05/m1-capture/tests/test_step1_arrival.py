"""ANALYSIS-SPEC 6.8: T2 (strace parser), T23 (rec(u), multi_dump, duplicate keys), T24 (outlier boundary and Kd fallbacks).

Expected values come from the spec text, the fixtures (strace_probe.json, timing_E.csv, kd_cells.csv, worked_examples.json) or from
constructions whose truth is written down in the test, never from m1lib's own output."""
import csv
import os

import numpy as np
import pytest

import helpers as H
from conftest import DEV_CELLS, FIXTURES
from m1lib import arrival as ar
from m1lib import clock as clk
from m1lib.constants import C_REF, GROUP_MS, KD_MIN_UNITS, KD_PRIOR_NS, OUTLIER_NS, T_REF_MS

WAV = '/data/iq/jl1edu-6140-20261204T220059Z.wav'
DUMP = '/out/cells/jl1edu-6140-20261204T220059Z/timing/msc.bin'
SAMPLE_PAIRS = 57_600_000
PID = 24859


# ================================================================================================================= T2

def _decode_script(pid):
    """The log after the last open and the E that the exact rule of 2.2 gives for it (written out by hand: after the header
    block pos = 48 (the 4-byte read after lseek(44)), file offset 44)."""
    L, E = [], []
    # 1 two full 2560-byte reads: offset 5164, pos 5164 -> write -> E = (5164 - 44) // 4 = 1280
    L += [H.strace_read(pid, WAV, 2560), H.strace_read(pid, WAV, 2560), H.strace_write(pid, DUMP, 732)]
    E.append(1280)
    # 2 one more read (7724); write of 100 bytes to the dump, a 732-byte write to ANOTHER file, a 732-byte write that returns
    #   700, none of them an emission; then the real one -> (7724 - 44) // 4 = 1920
    L += [H.strace_read(pid, WAV, 2560), H.strace_write(pid, DUMP, 100), H.strace_write(pid, '/out/other.bin', 732),
          H.strace_write(pid, DUMP, 732, ret=700), H.strace_write(pid, DUMP, 732)]
    E.append(1920)
    # 3 partial read of 1000 bytes (8724), a read that fails (-1 EAGAIN), an EOF read (0), lseek SEEK_SET far away and SEEK_END:
    #   lseek never raises pos -> E = (8724 - 44) // 4 = 2170
    L += [H.strace_read(pid, WAV, 2560, ret=1000), f'{pid} read(3<{WAV}>, ""..., 2560) = -1 EAGAIN (Resource temporarily unavailable)',
          H.strace_read(pid, WAV, 2560, ret=0), H.strace_lseek(pid, WAV, 1_000_000, 'SEEK_SET', 1_000_000),
          H.strace_lseek(pid, WAV, 0, 'SEEK_END', 230_400_044), H.strace_write(pid, DUMP, 732)]
    E.append(2170)
    # 4 pread64 at offset 100000 of 4096 bytes contributes off + r = 104096 and does not move the file offset
    L += [H.strace_pread(pid, WAV, 4096, 100_000), H.strace_write(pid, DUMP, 732)]
    E.append((104_096 - 44) // 4)                                                    # 26013
    # 5 the file offset is still 230400044 after the SEEK_END; seek back to 1000000 then read 2560: offset 1002560
    L += [H.strace_lseek(pid, WAV, 1_000_000, 'SEEK_SET', 1_000_000), H.strace_read(pid, WAV, 2560), H.strace_write(pid, DUMP, 732)]
    E.append((1_002_560 - 44) // 4)                                                  # 250629
    # 6 an openat of the wav that FAILS does not reset the state
    L += [f'{pid} openat(AT_FDCWD</out>, "{WAV}", O_RDONLY) = -1 ENOENT (No such file or directory)', H.strace_write(pid, DUMP, 732)]
    E.append((1_002_560 - 44) // 4)
    # 7 an unfinished/resumed read (strace -f interleaves threads) of 2560 bytes: offset 1005120
    L += [f'{pid} read(3<{WAV}>, <unfinished ...>', f'{pid + 1} write(2</out/dream.err>, ""..., 5) = 5',
          f'{pid} <... read resumed>""..., 2560) = 2560', H.strace_write(pid, DUMP, 732)]
    E.append((1_005_120 - 44) // 4)
    return L, E


def _full_log(pid=PID, probe=None):
    probe = probe or H.fixture_json('strace_probe.json')
    noise = [f'{pid} execve("/x/dream", ["dream"], 0x0 /* 3 vars */) = 0',
             f'{pid} openat(AT_FDCWD</out>, "/lib/libc.so.6", O_RDONLY|O_CLOEXEC) = 3</usr/lib/libc.so.6>',
             f'{pid} read(3</usr/lib/libc.so.6>, ""..., 832) = 832', f'{pid} pread64(3</usr/lib/libc.so.6>, ""..., 784, 64) = 784',
             f'{pid} write(2</out/dream.err>, ""..., 20) = 20', f'{pid} +++ exited with 0 +++']
    total = SAMPLE_PAIRS * 4
    lines = noise[:5]
    for k in range(4):
        lines += H.probe_open_block(pid, WAV, probe, total)
        if k < 3:                                         # decode-like activity of an earlier open: the next open RESETS it
            lines += [H.strace_read(pid, WAV, 2560)] * 3 + [H.strace_write(pid, DUMP, 732)]
    script, expect = _decode_script(pid)
    return lines + script + noise[5:], expect


def test_T2_real_probe_pattern_synthetic_decode_gives_the_constructed_E():
    lines, expect = _full_log()
    E = ar.parse_strace(lines, WAV, DUMP)
    assert E.dtype == np.int64 and E.tolist() == expect          # only the LAST open counts; lseek never raises pos
    assert not ar.check_E(E, SAMPLE_PAIRS, len(expect))


def test_T2_without_f_flag_no_pid_prefix_gives_the_same_E():
    lines, expect = _full_log()
    bare = [line.split(' ', 1)[1] for line in lines]
    assert ar.parse_strace(bare, WAV, DUMP).tolist() == expect
    bracket = [f'[pid {PID}] ' + line.split(' ', 1)[1] for line in lines]
    assert ar.parse_strace(bracket, WAV, DUMP).tolist() == expect


def test_T2_naive_lseek_raises_pos_gives_end_of_file_and_check_C5_rejects_it():
    lines, expect = _full_log()
    naive = ar.parse_strace_naive_lseek_raises(lines, WAV, DUMP)
    assert len(naive) == len(expect)
    assert set(naive.tolist()) == {SAMPLE_PAIRS}                 # E = sample_pairs for every record (fixture strace_probe.json)
    fails = ar.check_E(naive, SAMPLE_PAIRS, len(expect))
    assert 'E0_not_below_10_percent' in fails and 'E_single_value' in fails
    fx = H.fixture_json('strace_probe.json')
    assert fx['naive_parse_E_first'] == [57_600_000] * 3 and fx['naive_parse_E_max'] == 57_600_000


def test_T2_a_wrong_wav_path_yields_negative_E_that_check_C5_rejects():
    lines, expect = _full_log()
    E = ar.parse_strace(lines, WAV + '.other', DUMP)
    # no open of "the" wav was seen, so nothing resets and pos stays 0: all 3 emissions of the three earlier opens plus the 7 of
    # the decode script give (0 - 44) // 4 = -11
    assert E.tolist() == [-11] * (3 + len(expect))
    assert 'E_outside_wav' in ar.check_E(E, SAMPLE_PAIRS)
    assert ar.parse_strace(lines, WAV, DUMP + '.bak').tolist() == []      # a dump that was never written to: no emission


def test_T2_only_the_last_successful_open_counts():
    probe = H.fixture_json('strace_probe.json')
    pre = [H.strace_read(PID, WAV, 2560)] * 4 + [H.strace_write(PID, DUMP, 732)]        # would be E = 2560 pairs
    lines = [H.strace_open(PID, WAV)] + pre + [H.strace_open(PID, WAV)] + [H.strace_read(PID, WAV, 2560)] + \
        [H.strace_write(PID, DUMP, 732)]
    assert ar.parse_strace(lines, WAV, DUMP).tolist() == [(2560 - 44) // 4]              # 629: the earlier emission is dropped
    # the same header-and-probe pattern as the real log, then one read of 2560 bytes after the last open
    lines = []
    for _ in range(4):
        lines += H.probe_open_block(PID, WAV, probe, SAMPLE_PAIRS * 4)
    lines += [H.strace_read(PID, WAV, 2560), H.strace_write(PID, DUMP, 732)]
    assert ar.parse_strace(lines, WAV, DUMP).tolist() == [(44 + 2560 - 44) // 4]         # 640


def test_T2_read_rules_partial_negative_eof_pread_and_lseek_in_isolation():
    base = [H.strace_open(PID, WAV)]
    w = lambda: H.strace_write(PID, DUMP, 732)
    assert ar.parse_strace(base + [H.strace_read(PID, WAV, 2560, ret=100), w()], WAV, DUMP).tolist() == [(100 - 44) // 4]
    assert ar.parse_strace(base + [H.strace_lseek(PID, WAV, 10_000_000, 'SEEK_SET', 10_000_000), w()], WAV, DUMP).tolist() == [-11]
    assert ar.parse_strace(base + [H.strace_pread(PID, WAV, 4096, 8192), w()], WAV, DUMP).tolist() == [(8192 + 4096 - 44) // 4]
    # pread64 returning less than asked contributes off + r
    assert ar.parse_strace(base + [H.strace_pread(PID, WAV, 4096, 8192, ret=10), w()], WAV, DUMP).tolist() == [(8202 - 44) // 4]
    # a read after an lseek advances from the seek position, and pos is a maximum (never lowered by a seek back)
    lines = base + [H.strace_read(PID, WAV, 1000), H.strace_lseek(PID, WAV, 0, 'SEEK_SET', 0), H.strace_read(PID, WAV, 100), w()]
    assert ar.parse_strace(lines, WAV, DUMP).tolist() == [(1000 - 44) // 4]
    # a read of ANOTHER wav and a read on the dump are not counted
    lines = base + [H.strace_read(PID, '/other.wav', 99999), H.strace_read(PID, DUMP, 99999), H.strace_read(PID, WAV, 48), w()]
    assert ar.parse_strace(lines, WAV, DUMP).tolist() == [1]


def _errno_line(name, args, wav, errno='EAGAIN (Resource temporarily unavailable)'):
    return f'{PID} {name}(3<{wav}>, {args}) = -1 {errno}'


def test_T2_a_failed_read_does_not_move_the_file_offset_even_when_the_offset_is_the_maximum():
    """2.2: read(WAV, ..., n) = r advances the file offset only for r >= 0. The offset after the first read is the largest pos, so a
    wrongly applied -1 would lower the offset below pos and the second read would then no longer raise pos."""
    w = H.strace_write(PID, DUMP, 732)
    lines = [H.strace_open(PID, WAV), H.strace_read(PID, WAV, 2560), _errno_line('read', '""..., 2560', WAV),
             H.strace_read(PID, WAV, 2560), w]
    assert ar.parse_strace(lines, WAV, DUMP).tolist() == [(5120 - 44) // 4]
    # the failed read in front of any successful one changes nothing either
    lines = [H.strace_open(PID, WAV), _errno_line('read', '""..., 2560', WAV), H.strace_read(PID, WAV, 2560), w]
    assert ar.parse_strace(lines, WAV, DUMP).tolist() == [(2560 - 44) // 4]


def test_T2_a_failed_pread64_contributes_nothing_and_a_failed_lseek_leaves_the_offset_alone():
    w = H.strace_write(PID, DUMP, 732)
    # pread64 = -1 at offset 100000 must not count as off + r (= 99999): pos stays at the read
    lines = [H.strace_open(PID, WAV), H.strace_read(PID, WAV, 2560), _errno_line('pread64', '""..., 4096, 100000', WAV, 'EIO (Input/output error)'), w]
    assert ar.parse_strace(lines, WAV, DUMP).tolist() == [(2560 - 44) // 4]
    # lseek = -1 must not set the file offset to -1: the next read still continues from 2560
    lines = [H.strace_open(PID, WAV), H.strace_read(PID, WAV, 2560), _errno_line('lseek', '0, SEEK_CUR', WAV, 'ESPIPE (Illegal seek)'),
             H.strace_read(PID, WAV, 2560), w]
    assert ar.parse_strace(lines, WAV, DUMP).tolist() == [(5120 - 44) // 4]


def test_T2_check_E_conditions_each_refuse():
    sp = 1_000_000
    assert ar.check_E([100, 200, 300], sp, 3) == []
    assert ar.check_E([], sp, 0) == []                                    # no records: nothing to check
    assert ar.check_E([100, 200], sp, 3) == ['len_E_ne_msc_records']
    assert ar.check_E([100, 300, 200], sp, 3) == ['E_decreasing']
    assert ar.check_E([100, 200, sp + 1], sp, 3) == ['E_outside_wav']
    assert ar.check_E([100, 200, sp], sp, 3) == []                        # E <= sample_pairs: equality is fine
    assert ar.check_E([-5, 100], sp, 2) == ['E_outside_wav']
    assert ar.check_E([100, 99], sp, 2) == ['E_decreasing']                 # one pair back is already a decrease
    assert ar.check_E([300, 300, 300], sp, 3) == ['E_single_value']
    assert ar.check_E([300, 300], sp, 2) == ['E_single_value']
    assert ar.check_E([300], sp, 1) == []                                 # one record: distinctness is not asked
    assert ar.check_E([100_000, 200_000], sp, 2) == ['E0_not_below_10_percent']   # E[0] = 10 percent exactly is not "below"
    assert ar.check_E([99_999, 200_000], sp, 2) == []


def test_T2_msc_identity_absent_file_is_not_applicable_never_a_failure(tmp_path):
    a, b = tmp_path / 'a.bin', tmp_path / 'b.bin'
    a.write_bytes(b'x' * 732)
    assert ar.msc_identity(str(a), str(b)) == 'not_applicable'
    assert ar.msc_identity(str(b), str(a)) == 'not_applicable'
    b.write_bytes(b'x' * 732)
    assert ar.msc_identity(str(a), str(b)) == 'pass'
    b.write_bytes(b'y' * 732)
    assert ar.msc_identity(str(a), str(b)) == 'fail'


@pytest.mark.devdata
def test_T2_real_timing_pass_E_matches_fixture_timing_E_csv(dev_timing, timing_fixture):
    """The real strace of Dream on the five Dec-4 wavs: record count, first and last E, sha256 of E (int64 little-endian), the
    spacing histogram and the msc identity against the cold pass equal fixture timing_E.csv (made by the spec's prototype)."""
    for c in DEV_CELLS:
        row, E = timing_fixture[c], dev_timing[c]['E']
        assert len(E) == int(row['records']) == int(row['msc_records'])
        assert (int(E[0]), int(E[-1])) == (int(row['E_first']), int(row['E_last']))
        assert ar.e_sha256(E) == row['E_int64_le_sha256']
        assert bool(np.all(np.diff(E) >= 0)) == bool(int(row['nondecreasing'])) and len(np.unique(E)) == int(row['distinct'])
        hist = {}
        for d in np.diff(E).tolist():
            hist[d] = hist.get(d, 0) + 1
        expected = {int(k): int(v) for k, v in (kv.split(':') for kv in row['spacing_histogram_value_count'].split(';'))}
        assert hist == expected
        assert all(int(e) % 640 == 0 for e in E[:50])                      # the 640-pair read quantum of 2.2
        rx = os.path.join(os.path.dirname(os.path.dirname(dev_timing[c]['msc'])), 'unused')
        n_msc = os.path.getsize(dev_timing[c]['msc']) // 732
        assert not ar.check_E(E, 57_600_000 if '222105' not in c and '222802' not in c else (25_680_000 if '222105' in c else 5_664_000), n_msc)


@pytest.mark.devdata
def test_T2_real_canary_cell_first_E_and_naive_parse_failure_on_the_real_log(dev_timing):
    fx = H.fixture_json('strace_probe.json')
    c = 'jl1edu-6140-20261204T220059Z'
    E = dev_timing[c]['E']
    assert E[:3].tolist() == fx['E_first'] and int(E[-1]) == fx['E_last'] and len(E) == fx['records']
    assert len(np.unique(E)) == fx['E_distinct'] and bool(np.all(np.diff(E) >= 0)) == fx['E_nondecreasing']
    log = dev_timing[c]['strace_log']
    wav, dump = dev_timing[c]['wav'], os.path.realpath(dev_timing[c]['msc'])
    with open(log, errors='replace') as fh:
        lines = fh.read().splitlines()
    assert sum(1 for l in lines if ' openat(' in l and f'<{wav}>' in l and ' = 3<' in l) == fx['openat_count_of_wav']
    naive = ar.parse_strace_naive_lseek_raises(lines, wav, dump)
    assert naive[:3].tolist() == fx['naive_parse_E_first'] and int(naive.max()) == fx['naive_parse_E_max']
    assert 'E0_not_below_10_percent' in ar.check_E(naive, 57_600_000, len(naive))
    assert ar.parse_strace(lines, wav, dump).tolist() == E.tolist()


# ================================================================================================================ T23

DUMPFILE = '/out/cells/x/rx/rf/msc.bin'


def _prov(entries):
    """entries: {(c, p, q): [(path, record), ...]} -> provenance dict with the 'c,p,q' keys of the transport."""
    return {f'{c},{p},{q}': [[path, r] for path, r in lst] for (c, p, q), lst in entries.items()}


def test_T23_rec_is_max_over_packets_of_the_minimum_record_per_packet():
    prov = _prov({(100, 0, 0): [(DUMPFILE, 10), (DUMPFILE, 12)],      # minimum 10
                  (100, 0, 1): [(DUMPFILE, 14)],                       # 14
                  (100, 0, 2): [(DUMPFILE, 11), (DUMPFILE, 9)],        # minimum 9
                  (100, 0, 3): [(DUMPFILE, 13)]})                      # 13
    r = ar.unit_records(prov, np.array([100]), np.array([0]), DUMPFILE)
    assert r.rec.tolist() == [14]                                      # the unit exists when its LAST needed packet is in
    assert r.rec_min.tolist() == [9]                                   # smallest over all packets and copies: NON-causal
    assert r.n_records.tolist() == [6]                                 # {9, 10, 11, 12, 13, 14}: a multi-record unit
    assert r.multi_dump is False
    # the causal rec(u) places the unit AFTER the rec_min variant: E is non-decreasing in the record index
    E = np.arange(0, 100) * 640
    assert E[r.rec[0]] > E[r.rec_min[0]]


def test_T23_rec_takes_the_EARLIEST_copy_of_each_packet_never_the_latest():
    """2.1: rec_q is the smallest record index among the entries of (c, p, q). Packet 1 carries the maximum: its earliest copy is
    record 14 while a later copy is record 20, so a rule that took the latest copy would give rec = 20."""
    prov = _prov({(100, 0, q): [(DUMPFILE, r) for r in recs] for q, recs in enumerate(([10, 12], [14, 20], [9, 11], [13]))})
    r = ar.unit_records(prov, np.array([100]), np.array([0]), DUMPFILE)
    assert r.rec.tolist() == [14] and r.rec_min.tolist() == [9]
    # the order of the entries inside a packet is irrelevant
    prov = _prov({(100, 0, q): [(DUMPFILE, r) for r in recs] for q, recs in enumerate(([12, 10], [20, 14], [11, 9], [13]))})
    r = ar.unit_records(prov, np.array([100]), np.array([0]), DUMPFILE)
    assert r.rec.tolist() == [14] and r.rec_min.tolist() == [9]


def test_T23_all_packets_on_one_record_gives_that_record_and_no_multi_record_unit():
    prov = _prov({(7, 1, q): [(DUMPFILE, 55)] for q in range(4)})
    r = ar.unit_records(prov, np.array([7]), np.array([1]), DUMPFILE)
    assert (r.rec[0], r.rec_min[0], r.n_records[0]) == (55, 55, 1)


def test_T23_a_missing_provenance_key_makes_rec_missing_and_the_unit_tier_a3():
    prov = _prov({(7, 1, 0): [(DUMPFILE, 5)], (7, 1, 1): [(DUMPFILE, 5)], (7, 1, 3): [(DUMPFILE, 5)]})   # packet 2 missing
    r = ar.unit_records(prov, np.array([7]), np.array([1]), DUMPFILE)
    assert r.rec[0] == -1 and r.rec_min[0] == -1
    k2 = clk.MapK2(0, 10 ** 18, 10 ** 13, 10 ** 18 + 10 ** 13, 10 ** 13)
    mask, t_e, _k = ar.e_based_arrivals(counters=np.array([7]), phases=np.array([1]), rec=r.rec, E=np.array([0, 100]), clock=k2,
                                        e_valid=True)
    assert not mask.any()                                              # no E-based arrival: tier A3 for that unit
    # rec(u) >= len(E) is also tier A3
    mask, _t, _k = ar.e_based_arrivals(counters=np.array([7]), phases=np.array([1]), rec=np.array([2]), E=np.array([0, 100]),
                                       clock=k2, e_valid=True)
    assert not mask.any()
    mask, _t, _k = ar.e_based_arrivals(counters=np.array([7]), phases=np.array([1]), rec=np.array([1]), E=np.array([0, 100]),
                                       clock=k2, e_valid=True)
    assert mask.all()


def test_T23_provenance_path_under_another_dump_voids_E_realpath_compared(tmp_path):
    real = tmp_path / 'cell' / 'rx' / 'rf'
    real.mkdir(parents=True)
    dump = real / 'msc.bin'
    dump.write_bytes(b'')
    other = tmp_path / 'other' / 'rf'
    other.mkdir(parents=True)
    (other / 'msc.bin').write_bytes(b'')
    link = tmp_path / 'link.bin'
    link.symlink_to(dump)
    counters, phases = np.array([1]), np.array([0])

    def run(path):
        return ar.unit_records(_prov({(1, 0, q): [(str(path), 3)] for q in range(4)}), counters, phases, str(dump)).multi_dump

    assert run(dump) is False
    assert run(link) is False                                          # a symlink to the same dump: same realpath
    assert run(str(real) + '/../rf/msc.bin') is False                  # a non-normalised spelling of the same file
    assert run(other / 'msc.bin') is True                              # another dump
    # one foreign entry among the copies of one packet is enough
    prov = _prov({(1, 0, 0): [(str(dump), 3), (str(other / 'msc.bin'), 4)], **{(1, 0, q): [(str(dump), 3)] for q in (1, 2, 3)}})
    assert ar.unit_records(prov, counters, phases, str(dump)).multi_dump is True


def _chain_cell(tmp_path, *, e_records=None, provenance=None, msc_identity='pass', E=None, void=(), sample_pairs=10 ** 13,
                n_units=30, clock=True):
    """A synthetic cell through the chain: n_units units (3 per counter), record index r = 3 i + p, a K2 map of 1 ns per
    sample (so that arrival = BASE + E and the boundary tests can be exact to the nanosecond), Kd about 3.7 s."""
    base = 1_796_421_000_000_000_000
    c0 = 44_406_000
    counters = np.repeat(np.arange(c0, c0 + n_units // 3 + 1), 3)[:n_units]
    phases = np.tile(np.arange(3), n_units)[:n_units]
    air = ar.air_ns(counters, phases)
    kd = 3_700_000_000
    if E is None:
        E = air + kd - base
    prov = provenance
    if prov is None:
        prov = {f'{c},{p},{q}': [[DUMPFILE, i]] for i, (c, p) in enumerate(zip(counters.tolist(), phases.tolist())) for q in range(4)}
    cm = clk.MapK2(0, base, sample_pairs, base + sample_pairs, sample_pairs) if clock else None
    du = np.array([np.frombuffer(H.du_bytes(i), np.uint8) for i in range(n_units)])
    return ar.CellInput('jl1edu-6140-20261204T220059Z', 'jl1edu', 6140, counters, phases, du, prov, DUMPFILE, sample_pairs,
                        clock=cm, E=np.asarray(E, dtype=np.int64), n_msc_records=len(E), msc_identity=msc_identity,
                        void_reasons=list(void)), base, kd, counters, phases, air


def test_T23_multi_dump_voids_E_for_the_whole_cell_tier_a3(tmp_path):
    prov = {f'{c},{p},{q}': [['/elsewhere/msc.bin' if (c, p, q) == (44_406_001, 0, 0) else DUMPFILE, i]] for i, (c, p) in
            enumerate(zip(np.repeat(np.arange(44_406_000, 44_406_011), 3)[:30].tolist(), np.tile(np.arange(3), 30)[:30].tolist()))
            for q in range(4)}
    cell, _base, _kd, _c, _p, _air = _chain_cell(tmp_path, provenance=prov)
    prep = ar.prepare_cell(cell)
    assert not prep.e_valid and 'multi_dump' in prep.e_reasons and not prep.e_mask.any()
    fin = ar.finish_cell(prep, ar.KdChoice(3_700_000_000, 'prior', []))
    assert set(fin.tier.tolist()) == {3} and fin.multi_dump                         # every unit of the cell is tier A3
    assert np.array_equal(fin.t_a, ar.air_ns(fin.counters, fin.phases) + 3_700_000_000)


def test_T23_duplicate_keys_are_counted_listed_and_the_first_row_wins(tmp_path):
    cell, _b, _k, counters, phases, _a = _chain_cell(tmp_path, n_units=30)
    # plant a second row for key (44406002, 1) and two more rows for (44406004, 2), with different bytes, later in the file
    dup_rows = [(44_406_002, 1, 900), (44_406_004, 2, 901), (44_406_004, 2, 902)]
    cell.counters = np.concatenate([cell.counters, [r[0] for r in dup_rows]])
    cell.phases = np.concatenate([cell.phases, [r[1] for r in dup_rows]]).astype(np.uint8)
    cell.du = np.concatenate([cell.du, [np.frombuffer(H.du_bytes(r[2]), np.uint8) for r in dup_rows]])
    prep = ar.prepare_cell(cell)
    fin = ar.finish_cell(prep, ar.KdChoice(3_700_000_000, 'own', []))
    assert fin.multi_row_keys == [(44_406_002, 1, 2), (44_406_004, 2, 3)]           # the key and its number of rows, sorted
    assert len(fin.counters) == 30 and fin.n_units_in_file == 33
    # the unit kept for a duplicated key is the FIRST row of the file, whatever the later bytes
    i = int(np.flatnonzero((fin.counters == 44_406_002) & (fin.phases == 1))[0])
    assert fin.du[i].tobytes() == H.du_bytes(int(np.flatnonzero((counters == 44_406_002) & (phases == 1))[0]))
    assert fin.du[i].tobytes() != H.du_bytes(900)


def test_T23_tick_minus_record_offset_per_lock_segment():
    c = np.array([100, 100, 100, 101, 101, 101, 200, 200, 200])
    p = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
    rec = np.array([10, 11, 12, 13, 14, 15, 5000, 5001, 5002])
    off = ar.tick_minus_record_offsets(c, p, rec)
    assert off == {300 - 10: 6, 600 - 5000: 3}                         # t = 3c + p, one offset per lock segment
    assert ar.tick_minus_record_offsets(c, p, np.array([10, -1, 12, 13, 14, 15, 5000, 5001, 5002])) == {290: 5, -4400: 3}


# ================================================================================================================ T24

def test_T24_lower_median_of_K_and_of_the_absolute_deviations():
    assert ar.lower_median([5]) == 5
    assert ar.lower_median([40, 10, 30, 20]) == 20                      # element (4 - 1) // 2 = 1 of the sorted list
    assert ar.lower_median([3, 1, 2]) == 2
    assert ar.lower_median([4, 3, 2, 1, 0, 9]) == 2                     # (6 - 1) // 2 = 2 of [0 1 2 3 4 9]
    with pytest.raises(ValueError):
        ar.lower_median([])
    K = [10, 20, 30, 40]
    kd = ar.lower_median(K)
    assert kd == 20
    # absolute deviations 10 0 10 20 -> sorted 0 10 10 20 -> lower median 10; spread = 1.4826 x 10 ns
    assert ar.spread_s(K, kd) == pytest.approx(1.4826 * 10 / 1e9, rel=0, abs=1e-18)
    K = [3_000_000_000, 3_100_000_000, 3_050_000_000]                   # odd n: deviations 50 ms 50 ms 0 -> median 50 ms
    assert ar.spread_s(K, ar.lower_median(K)) == pytest.approx(1.4826 * 0.05)


def test_T24_kd_needs_20_units_boundary_19_and_20():
    assert ar.kd_own([5] * 19) is None
    assert ar.kd_own([5] * 20) == 5 and KD_MIN_UNITS == 20
    assert ar.kd_own(list(range(20))) == 9                               # lower median of 20 values: element 9
    assert ar.kd_own(np.arange(21, dtype=np.int64)) == 10


def test_T24_kd_own_is_the_median_of_all_units_with_no_outlier_filter(tmp_path):
    # 40 units: 22 at 3.70 s, 18 far away at 5.0 s: a median is not robust beyond 49 percent, and no filter is applied first
    k = np.array([3_700_000_000] * 22 + [5_000_000_000] * 18, dtype=np.int64)
    assert ar.kd_own(k) == 3_700_000_000
    k = np.array([3_700_000_000] * 19 + [5_000_000_000] * 21, dtype=np.int64)
    assert ar.kd_own(k) == 5_000_000_000                                 # the majority wins, the outliers were NOT removed first


def test_T24_kd_fallback_order_sibling_then_block_then_prior():
    cells = [('jl-a', 'jl1edu', 6140, None), ('jl-b', 'jl1edu', 6140, 3_700_000_000), ('jl-c', 'jl1edu', 6140, 3_740_000_000),
             ('edo-a', 'edo', 6140, 3_690_000_000), ('edo-x', 'edo', 3205, None), ('jl-3205', 'jl1edu', 3205, None)]
    got = ar.resolve_kd(cells)
    assert got['jl-b'] == ar.KdChoice(3_700_000_000, 'own', []) and got['edo-a'].source == 'own'
    # (a) sibling: other cells of the same SITE and FREQUENCY with their own Kd; lower median of [3.70, 3.74] is 3.70
    assert got['jl-a'] == ar.KdChoice(3_700_000_000, 'sibling', [])
    # (b) no sibling (edo 3205 has no other edo 3205 cell; jl1edu 3205 neither): lower median over all cells with their own Kd
    #     [3.69, 3.70, 3.74] -> 3.70
    assert got['edo-x'] == ar.KdChoice(3_700_000_000, 'block', [])
    assert got['jl-3205'] == ar.KdChoice(3_700_000_000, 'block', [])
    # (c) no cell has an own Kd: KD_PRIOR_S with the flag kd_prior
    got = ar.resolve_kd([('a', 'jl1edu', 6140, None), ('b', 'edo', 6140, None)])
    assert got['a'] == ar.KdChoice(KD_PRIOR_NS, 'prior', ['kd_prior']) == got['b'] and KD_PRIOR_NS == 3_720_000_000
    # an even number of siblings takes the LOWER median
    got = ar.resolve_kd([('x', 'edo', 6140, None)] + [(f's{i}', 'edo', 6140, v) for i, v in enumerate((10, 20, 30, 40))])
    assert got['x'] == ar.KdChoice(20, 'sibling', [])
    # a cell never uses itself as its own sibling, and an excluded cell (not passed) does not contribute
    got = ar.resolve_kd([('only', 'edo', 6140, None), ('far', 'jl1edu', 3205, 3_650_000_000)])
    assert got['only'] == ar.KdChoice(3_650_000_000, 'block', [])


def _outlier_cell(tmp_path, deltas, n_units=60):
    """n_units units at exactly Kd = 3.7 s from their air time, except units whose index is in deltas, which are placed delta ns
    away from the counter-clock model. 1 ns per sample map, so the placement is exact to the nanosecond."""
    cell, base, kd, counters, phases, air = _chain_cell(tmp_path, n_units=n_units)
    E = air + kd - base
    for i, d in deltas.items():
        E[i] += d
    cell.E = E.astype(np.int64)
    return cell, base, kd, counters, phases, air


def test_T24_outlier_boundary_exactly_0_25_s_stays_on_E_and_plus_1_ns_is_replaced(tmp_path):
    deltas = {5: OUTLIER_NS, 10: -OUTLIER_NS, 15: OUTLIER_NS + 1, 20: -OUTLIER_NS - 1, 25: OUTLIER_NS - 1}
    cell, base, kd, counters, phases, air = _outlier_cell(tmp_path, deltas)
    prep = ar.prepare_cell(cell)
    assert prep.e_valid, prep.e_reasons
    assert prep.own_kd_ns == kd                                           # the planted units are a minority: the median is Kd
    fin = ar.finish_cell(prep, ar.KdChoice(prep.own_kd_ns, 'own', []))
    model = air + kd
    for i, d in deltas.items():
        if abs(d) <= 250_000_000:                                         # exactly 0.25 s (or less): not an outlier
            assert fin.tier[i] == 2 and fin.t_a[i] == model[i] + d, (i, d)       # tier A2, the E-based arrival is kept
        else:
            assert fin.tier[i] == 3 and fin.t_a[i] == model[i], (i, d)           # 0.25 s + 1 ns: re-placed on the model
    assert fin.n_outlier == 2
    untouched = [i for i in range(60) if i not in deltas]
    assert (fin.tier[untouched] == 2).all() and np.array_equal(fin.t_a[untouched], model[untouched])


def test_T24_tiers_a1_for_a_k1_map_and_a3_without_a_usable_map_or_valid_E(tmp_path):
    n_units = 30
    counters = np.repeat(np.arange(44_406_000, 44_406_011), 3)[:n_units]
    phases = np.tile(np.arange(3), n_units)[:n_units]
    # timestamps such that sample 48000 (1 s into the wav) is at air(0) + 3.7 s - 0 : K = 3.7 s for every unit, and the span of
    # the wav (120 s) holds all the model times (they lie 1 s .. 12 s after its start)
    base = int(ar.air_ns(counters[:1], phases[:1])[0]) + 2_700_000_000
    rows, _t, _s, _b = H.synth_rows(48000 * 120, ppm=0.0, noise_us=0.0, base_ns=base)
    k1 = clk.MapK1.from_rows(rows, 48000 * 120)
    E = 48000 + np.arange(n_units) * 19200                                  # one record per 400 ms of audio
    k_ns = k1.map_many(E) - ar.air_ns(counters, phases)
    assert ar.kd_own(k_ns) is not None and abs(int(k_ns.max()) - int(k_ns.min())) < 100                  # a steady clock
    prov = {f'{c},{p},{q}': [[DUMPFILE, i]] for i, (c, p) in enumerate(zip(counters.tolist(), phases.tolist())) for q in range(4)}
    du = np.zeros((n_units, 716), np.uint8)

    def cell(**kw):
        d = dict(stem='edo-6140-20261204T220757Z', site='edo', khz=6140, counters=counters, phases=phases, du=du,
                 provenance=prov, dump_path=DUMPFILE, sample_pairs=48000 * 120, clock=k1, E=E, n_msc_records=n_units,
                 msc_identity='pass')
        d.update(kw)
        return ar.CellInput(**d)

    fin = ar.finish_cell(ar.prepare_cell(cell()), ar.KdChoice(ar.kd_own(k_ns), 'own', []))
    assert set(fin.tier.tolist()) == {1}                                    # K1 + valid E + within 0.25 s: tier A1
    # no clock map (clock_break_no_csv), K3 map, void identity, no timing pass, killed timing pass: all tier A3
    for kw in ({'clock': None}, {'clock': clk.MapK3(base, 48000 * 120)}, {'msc_identity': 'fail'}, {'msc_identity': 'not_applicable'},
               {'E': None}, {'void_reasons': ['timing_pass_killed']}):
        prep = ar.prepare_cell(cell(**kw))
        assert not prep.e_valid and prep.own_kd_ns is None, kw
        fin = ar.finish_cell(prep, ar.KdChoice(3_700_000_000, 'prior', ['kd_prior']))
        assert set(fin.tier.tolist()) == {3}, kw
        assert np.array_equal(fin.t_a, ar.air_ns(counters, phases) + 3_700_000_000)           # t_m, a unit is never unplaced
    # an E that fails a sanity condition voids the cell
    bad = E.copy()
    bad[3] = 0                                                              # decreasing
    assert 'E_decreasing' in ar.prepare_cell(cell(E=bad)).e_reasons


def test_T24_kd_19_units_fall_back_and_20_units_are_own(tmp_path):
    for n_e, own in ((19, False), (20, True)):
        cell, base, kd, counters, phases, air = _chain_cell(tmp_path, n_units=n_e)
        prep = ar.prepare_cell(cell)
        assert prep.e_valid and len(prep.k_ns) == n_e
        assert (prep.own_kd_ns == kd) is own and (prep.own_kd_ns is None) is (not own)
    # 19 E-based units because 21 of 40 units have rec >= len(E): the boundary counts E-based units only, and the units are
    # placed against the effective (fallback) Kd
    cell, base, kd, counters, phases, air = _chain_cell(tmp_path, n_units=40)
    cell.E = cell.E[:19]
    cell.n_msc_records = 19
    prep = ar.prepare_cell(cell)
    assert prep.e_valid and len(prep.k_ns) == 19 and prep.own_kd_ns is None
    fin = ar.finish_cell(prep, ar.KdChoice(3_600_000_000, 'sibling', []))          # 0.1 s from K: inside 0.25 s
    assert (fin.tier[:19] == 2).all() and np.array_equal(fin.t_a[:19], air[:19] + kd)          # the E-based arrival is kept
    assert (fin.tier[19:] == 3).all() and np.array_equal(fin.t_a[19:], air[19:] + 3_600_000_000)    # rec >= len(E): t_m, fallback Kd
    assert fin.kd_source == 'sibling' and fin.own_kd_ns is None and fin.n_e_units == 19
    fin = ar.finish_cell(prep, ar.KdChoice(3_400_000_000, 'block', []))            # 0.3 s from K: every E-based unit an outlier
    assert (fin.tier == 3).all() and fin.n_outlier == 19 and np.array_equal(fin.t_a, air + 3_400_000_000)


def test_T24_implausible_counter_is_excluded_from_the_store_and_listed(tmp_path):
    cell, base, kd, counters, phases, air = _chain_cell(tmp_path, n_units=30)
    far = 44_406_000 + 200_000                                              # 240000 s later than the span of the cell
    cell.counters = cell.counters.copy()
    cell.counters[7] = far
    prov = dict(cell.provenance)
    prov.update({f'{far},{cell.phases[7]},{q}': [[DUMPFILE, 7]] for q in range(4)})
    cell.provenance = prov
    cell.E = (ar.air_ns(cell.counters, cell.phases) + kd - base)
    # the span of the 1 ns/sample map is 10**13 ns = 10000 s: far outside the 120 s slack for counter `far`
    prep = ar.prepare_cell(cell)
    fin = ar.finish_cell(prep, ar.KdChoice(kd, 'own', []))
    assert fin.implausible == [(far, int(cell.phases[7]))]
    assert len(fin.counters) == 29 and far not in fin.counters.tolist()


def test_T24_a_cell_without_a_clock_span_has_no_hull_and_no_implausible_units(tmp_path):
    cell, base, kd, counters, phases, air = _chain_cell(tmp_path, n_units=30, clock=False)
    prep = ar.prepare_cell(cell)
    fin = ar.finish_cell(prep, ar.KdChoice(kd, 'prior', ['kd_prior']))
    assert fin.implausible == [] and len(fin.counters) == 30 and set(fin.tier.tolist()) == {3}


@pytest.mark.devdata
def test_T24_dev_cells_kd_and_k_statistics_reproduce_fixture_kd_cells_csv(dev_cells):
    """Per-cell Kd (lower median), mean and std of K, the spread 1.4826 x MAD, record offset and unit counts of the five Dec-4
    cells, against fixture kd_cells.csv (written from data_units rows and the E parse by the spec's prototype)."""
    _arr, preps = dev_cells
    with open(FIXTURES / 'kd_cells.csv', newline='') as fh:
        fixture = {r['cell']: r for r in csv.DictReader(fh)}
    c1 = H.fixture_json('c1_spread.json')['cells']
    for c in DEV_CELLS:
        row, prep = fixture[c], preps[c]
        k = prep.k_ns.astype(np.float64) / 1e9
        assert len(prep.k_ns) == int(row['units']) == int(row['units_with_E']) == int(row['rows_in_data_units'])
        assert round(prep.own_kd_ns / 1e9, 6) == float(row['Kd_median_s'])
        assert round(float(k.mean()), 6) == float(row['K_mean_s']) and round(float(k.std()), 6) == float(row['K_std_s'])
        assert round(float(k.min()), 6) == float(row['K_min_s']) and round(float(k.max()), 6) == float(row['K_max_s'])
        # the rule of 2.4 / check C1 (lower median): fixture c1_spread.json agrees to the 6th decimal for every cell; the column of
        # kd_cells.csv was made with an averaging median and differs by 1e-6 s for the one cell with an even n (920 units)
        spread = ar.spread_s(prep.k_ns, prep.own_kd_ns)
        assert round(spread, 6) == c1[c]['spread_s'] and round(prep.own_kd_ns / 1e9, 9) == c1[c]['Kd_s']
        assert abs(round(spread, 6) - float(row['spread_1p4826_mad_s'])) <= (1.1e-6 if len(prep.k_ns) % 2 == 0 else 0.0)
        assert prep.n_multi_record == int(row['multi_record_units']) == 0
        assert int((prep.records.rec != prep.records.rec_min).sum()) == int(row['units_rec_differs_from_rec_alt']) == 0
        assert not prep.multi_row_keys
        offs = ar.tick_minus_record_offsets(prep.cell.counters[prep.rows], prep.cell.phases[prep.rows], prep.records.rec)
        assert list(offs) == [int(row['tick_minus_record_offsets'])] and list(offs.values()) == [int(row['units'])]
        assert len({tuple(k.split(',')[:2]) for k in prep.cell.provenance}) == int(row['provenance_unit_keys'])   # (c, p) keys
        assert prep.e_valid and len(prep.cell.E) == int(row['records_E']) == int(row['E_distinct'])
        assert int(prep.cell.E[0]) == int(row['E_first_pairs'])
    # the 2.4 summary numbers: mean of cell means 3.7162, std 0.0208, range 3.6905..3.7414
    means = np.array([float(fixture[c]['K_mean_s']) for c in DEV_CELLS])
    assert round(float(means.mean()), 4) == 3.7162 and round(float(means.min()), 4) == 3.6905 and round(float(means.max()), 4) == 3.7414


@pytest.mark.devdata
def test_T24_dev_cells_are_all_tier_a2_with_receipt_linear_map_and_own_kd(dev_cells):
    arrivals, _ = dev_cells
    assert ar.tier_counts(arrivals['jl1edu-6140-20261204T220059Z'].tier) == {'A1': 0, 'A2': 920, 'A3': 0}      # 4.8
    assert ar.tier_counts(arrivals['edo-6140-20261204T220757Z'].tier) == {'A1': 0, 'A2': 1313, 'A3': 0}
    for c, a in arrivals.items():
        assert a.kd_source == 'own' and a.n_outlier == 0 and not a.implausible and a.e_valid
    assert arrivals['jl1edu-6140-20261204T220059Z'].kd_ns == 3_690_938_743            # fixture worked_examples.json Kd_ns


def test_T24_implausible_hull_boundaries_120_s_outside_the_span_are_exact():
    """2.5: a unit whose model time lies MORE than 120 s outside the hull of the cell span is implausible (equality is not)."""
    base = 1_796_421_000_000_000_000
    span = 10 ** 11                                                          # 100 s at one ns per sample
    kd = 3_700_000_000
    slack = 120 * 10 ** 9
    counters = np.arange(44_406_000, 44_410_000)
    phases = np.zeros(len(counters), dtype=np.uint8)
    t_m = ar.air_ns(counters, phases) + kd                                  # model times, 1.2 s apart
    nothing = dict(counters=counters, phases=phases, mask=np.zeros(len(counters), bool), t_e=np.zeros(0, np.int64), kd_ns=kd)

    def implausible(start):
        return ar.place_units(clock=clk.MapK2(0, start, span, start + span, span), **nothing).implausible

    for side in ('low', 'high'):
        edge = base - slack if side == 'low' else base + span + slack        # the model time that sits on the 120 s limit
        i = int(np.argmin(np.abs(t_m - edge)))
        start = base + int(t_m[i] - edge)                                    # move the span (|shift| < 1.2 s) so that unit i is ON it
        on_the_limit = implausible(start)
        assert np.array_equal(on_the_limit, (t_m < start - slack) | (t_m > start + span + slack))    # the definition of 2.5
        assert not on_the_limit[i]                                           # equality is plausible
        nudged = implausible(start + 1 if side == 'low' else start - 1)      # unit i is now 1 ns beyond the limit
        assert nudged[i]
        assert on_the_limit.sum() > 0 and (~on_the_limit).sum() > 0


def test_T24_hull_of_a_multi_segment_K1_map_runs_from_the_first_segment_start_to_the_LAST_segment_end():
    """2.5: the hull runs from the start of the first segment to the end of the last. A hull that ended with the first segment would
    drop as implausible every unit more than 120 s after it, which is most of a cell with a break in its first half."""
    n = 57_600_000
    rows, _truth, _step_sample, _base = H.synth_rows(n, step_ns=5_000_000)
    k1 = clk.MapK1.from_rows(rows, n)
    assert len(k1.segments) == 2
    sp = k1.spans()
    assert clk.clock_hull(k1) == (sp[0][0], sp[-1][1]) and sp[-1][1] - sp[0][1] > 500 * 10 ** 9
    kd, slack = 3_700_000_000, 120 * 10 ** 9
    c0 = C_REF + ((sp[0][0] - kd) // 10 ** 6 - T_REF_MS) // GROUP_MS
    counters = c0 + np.arange(0, 1400)                                     # about 1680 s of units over a 1200 s wav
    phases = np.zeros(len(counters), dtype=np.uint8)
    pu = ar.place_units(counters=counters, phases=phases, mask=np.zeros(len(counters), bool), t_e=np.zeros(0, np.int64),
                        kd_ns=kd, clock=k1)
    t_m = ar.air_ns(counters, phases) + kd
    assert np.array_equal(pu.implausible, (t_m < sp[0][0] - slack) | (t_m > sp[-1][1] + slack))
    inside_second_segment = (t_m > sp[0][1] + slack + 10 ** 9) & (t_m < sp[-1][1])
    assert inside_second_segment.sum() > 100 and not pu.implausible[inside_second_segment].any()
    assert pu.implausible.any() and (~pu.implausible).any()


def test_T24_implausible_is_decided_on_the_MODEL_time_not_on_the_E_based_arrival():
    """2.5: 'a unit whose model time lies this far outside the hull'. The unit sits 1 ns beyond the limit on the counter-clock model
    but its E-based arrival (0.1 s earlier, so not an outlier) lies inside it: it is still implausible."""
    kd, span, slack = 3_700_000_000, 10 ** 11, 120 * 10 ** 9
    counters = np.arange(44_406_000, 44_406_010)
    phases = np.zeros(10, dtype=np.uint8)
    t_m = ar.air_ns(counters, phases) + kd
    i = 4
    start = int(t_m[i]) - span - slack - 1                                  # t_m[i] is 1 ns beyond the high limit
    mask = np.zeros(10, bool)
    mask[i] = True
    t_e = np.array([int(t_m[i]) - 100_000_000], dtype=np.int64)             # E-based arrival 0.1 s earlier: inside the limit, not an outlier
    pu = ar.place_units(counters=counters, phases=phases, mask=mask, t_e=t_e, kd_ns=kd, clock=clk.MapK2(0, start, span, start + span, span))
    assert pu.tier[i] == 2 and pu.t_a[i] == t_e[0]
    assert pu.implausible[i]


def test_T24_n_multi_record_counts_the_units_whose_entries_name_more_than_one_record(tmp_path):
    cell, _base, kd, counters, phases, _air = _chain_cell(tmp_path, n_units=30)
    assert ar.prepare_cell(cell).n_multi_record == 0                        # one record per unit: none
    prov = dict(cell.provenance)
    for i in (4, 9, 17):                                                    # a second copy of packet 2 sits in the next record
        prov[f'{int(counters[i])},{int(phases[i])},2'] = [[DUMPFILE, i], [DUMPFILE, i + 1]]
    cell.provenance = prov
    prep = ar.prepare_cell(cell)
    assert prep.n_multi_record == 3
    assert ar.finish_cell(prep, ar.KdChoice(kd, 'own', [])).n_multi_record == 3


def test_T24_own_kd_is_taken_over_ALL_E_based_units_even_those_that_become_outliers(tmp_path):
    """2.4: the cell's own Kd is the lower median of K(u) over every unit with a valid E, before the outlier rule; here half of the
    units are 0.6 s away from the other half (all of them outliers against one of the two medians)."""
    cell, base, kd, counters, phases, air = _chain_cell(tmp_path, n_units=40)
    E = air + kd - base
    E[:20] -= 600_000_000                                                  # half of the units: K is 0.6 s lower
    cell.E = E
    cell.n_msc_records = len(E)
    prep = ar.prepare_cell(cell)
    assert len(prep.k_ns) == 40 and prep.own_kd_ns == kd - 600_000_000       # lower median of 20 + 20 values is the lower one


def test_T24_own_kd_also_counts_the_units_whose_counters_turn_out_to_be_implausible(tmp_path):
    """2.4: Kd_cell is the lower median over ALL units of U_E(cell), taken before the implausible rule of 2.5 (which needs Kd itself).
    25 of 40 units carry a counter 100000 groups (about 33 h) away: they are E-based units like any other, their K is huge and
    they decide the median; filtering them out would leave 15 units, below KD_MIN_UNITS, and no own Kd at all."""
    cell, base, kd, counters, phases, air = _chain_cell(tmp_path, n_units=40)
    far_counters = counters.copy()
    far_counters[:25] = 44_406_000 + 100_000 + np.arange(25)
    cell.counters = far_counters
    cell.provenance = {f'{int(c)},{int(p)},{q}': [[DUMPFILE, i]] for i, (c, p) in enumerate(zip(far_counters, phases)) for q in range(4)}
    cell.E = air + kd - base                                                # E is that of the ORIGINAL counters
    prep = ar.prepare_cell(cell)
    assert prep.e_valid, prep.e_reasons
    air_far = (T_REF_MS + GROUP_MS * (far_counters - C_REF) + 400 * phases.astype(np.int64)) * 10 ** 6
    k_expect = sorted((air + kd - air_far).tolist())                       # t_E = base + E = air + kd, at one ns per sample
    assert len(prep.k_ns) == 40 and sorted(prep.k_ns.tolist()) == k_expect
    assert prep.own_kd_ns == k_expect[19] and prep.own_kd_ns < -10 ** 14    # the lower median is one of the far units
