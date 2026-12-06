"""Step 2, units and groups: T17 (units npz and sidecar, consistency with groups_<kHz>.csv on random blocks) and the
mixed_rx column of groups_<kHz>.csv (ANALYSIS-SPEC 3.3 and 6.2).

Expected values come from the spec text, from the fixtures and from independent computations (a plain-Python model of
the block, hashlib, the frozen GroupStore); never from this implementation's own output.
"""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step2_support as S  # noqa: E402

from m1lib import contract, detnpz, groups, interface, units  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

SPEC_SHA = hashlib.sha256(S.SPEC.read_bytes()).hexdigest()
COMMIT = 'ab' * 20
H = ['%064x' % (i + 1) for i in range(8)]


# ----------------------------------------------------------------------------------------------------------------
# a random block, modelled independently of the units code
# ----------------------------------------------------------------------------------------------------------------
def random_block(seed, n=70, conflicts=True):
    """(unit rows in random order, groups rows, model dict). Per key one of: no copy, a copy only after the cutoff (a
    row, not held, not in_time), an admitted copy (held, in_time), a copy dropped by a conflict (in_time, not held)."""
    rng = np.random.default_rng(seed)
    counters = np.sort(rng.choice(np.arange(44406000, 44406000 + 3 * n), size=n, replace=False)).tolist()
    kinds = ['none', 'late', 'held'] + (['conflict'] if conflicts else [])
    weights = [0.2, 0.15, 0.55, 0.1] if conflicts else [0.25, 0.15, 0.6]
    rows, grp, model = [], [], {}
    for c in counters:
        any_bits = adm_bits = 0
        for p in range(3):
            kind = str(rng.choice(kinds, p=weights))
            if kind == 'none':
                continue
            if kind == 'late':
                rows.append((c, p, None, False))
                any_bits |= 1 << p
                model[(c, p)] = (None, False)
            elif kind == 'held':
                du = bytes(rng.integers(0, 256, 716, dtype=np.uint8))
                rows.append((c, p, du, True))
                any_bits |= 1 << p
                adm_bits |= 1 << p
                model[(c, p)] = (du, True)
            else:
                rows.append((c, p, None, True))
                model[(c, p)] = (None, True)
        grp.append(dict(counter=c, held=any_bits, admitted=adm_bits))
    order = rng.permutation(len(rows))
    return [rows[i] for i in order], grp, model


# ----------------------------------------------------------------------------------------------------------------
# T17 - units npz
# ----------------------------------------------------------------------------------------------------------------
def test_T17_units_npz_fields_dtypes_row_set_and_order(tmp_path):
    rows, grp, model = random_block(1)
    p = tmp_path / 'units_6140.npz'
    units.write_units_npz(p, rows)
    with np.load(p) as z:
        assert z.files == ['counters', 'phases', 'du', 'held', 'in_time']
        assert {k: str(z[k].dtype) for k in z.files} == dict(counters='int64', phases='uint8', du='uint8', held='bool',
                                                             in_time='bool')
        assert z['du'].shape == (len(model), 716)
        # one row per key with at least one copy, ascending (counter, phase)
        keys_in_file = list(zip(z['counters'].tolist(), z['phases'].tolist()))
        assert keys_in_file == sorted(model)
        for i, k in enumerate(keys_in_file):
            du, in_time = model[k]
            assert bool(z['held'][i]) == (du is not None)
            assert bool(z['in_time'][i]) == in_time
            assert z['du'][i].tobytes() == (du if du is not None else bytes(716)), 'zero bytes where not held'
        assert not (z['held'] & ~z['in_time']).any(), 'held implies in_time'
    t = units.read_units_npz(p)
    assert t.counters.dtype == np.int64 and t.phases.dtype == np.uint8 and t.n == len(model)
    assert (t.held & ~t.in_time).sum() == 0


def test_T17_units_rows_that_cannot_be_written_are_refused(tmp_path):
    p = tmp_path / 'u.npz'
    du = bytes(716)
    with pytest.raises(ValueError):
        units.write_units_npz(p, [(1, 3, du, True)])                  # phase outside 0..2
    with pytest.raises(ValueError):
        units.write_units_npz(p, [(1, 0, du, True), (1, 0, du, True)])  # a key twice
    with pytest.raises(ValueError):
        units.write_units_npz(p, [(1, 0, bytes(715), True)])          # a short unit
    with pytest.raises(ValueError):
        units.write_units_npz(p, [(1, 0, du, False)])                 # held implies in_time


def test_T17_units_reader_rejects_malformed_files(tmp_path):
    rows, _, _ = random_block(2, n=10)
    arrays = units.build_units_arrays(rows)
    p = tmp_path / 'u.npz'

    def put(**kw):
        a = dict(arrays)
        a.update(kw)
        detnpz.write_npz(p, a)

    put(held=~arrays['held'])
    with pytest.raises(ValueError):
        units.read_units_npz(p)                      # held without in_time (or a non-zero du where not held)
    put(counters=arrays['counters'][::-1].copy(), phases=arrays['phases'][::-1].copy())
    with pytest.raises(ValueError, match='ascending'):
        units.read_units_npz(p)
    put(du=arrays['du'].astype(np.int16))
    with pytest.raises(ValueError, match='dtype'):
        units.read_units_npz(p)
    put(phases=np.full_like(arrays['phases'], 3))
    with pytest.raises(ValueError):
        units.read_units_npz(p)


def test_T17_units_reader_each_malformed_property_is_found(tmp_path):
    rows, _, _ = random_block(12, n=15)
    arrays = units.build_units_arrays(rows)
    p = tmp_path / 'u.npz'
    not_held = int(np.flatnonzero(~arrays['held'])[0])
    du = arrays['du'].copy()
    du[not_held, 5] = 9                                    # bytes in a row that is not held
    detnpz.write_npz(p, dict(arrays, du=du))
    with pytest.raises(ValueError, match='not held'):
        units.read_units_npz(p)
    in_time = arrays['in_time'].copy()
    held_row = int(np.flatnonzero(arrays['held'])[0])
    in_time[held_row] = False                              # held without in_time
    detnpz.write_npz(p, dict(arrays, in_time=in_time))
    with pytest.raises(ValueError, match='held implies in_time'):
        units.read_units_npz(p)
    detnpz.write_npz(p, dict(arrays, du=arrays['du'][:, :715].copy()))
    with pytest.raises(ValueError, match='shape'):
        units.read_units_npz(p)
    missing = {k: v for k, v in arrays.items() if k != 'in_time'}
    detnpz.write_npz(p, missing)
    with pytest.raises(ValueError, match='lacks'):
        units.read_units_npz(p)


def test_T17_held_in_time_admitted_consistency_with_groups_csv_on_random_blocks(tmp_path):
    for seed in range(5):
        rows, grp, model = random_block(100 + seed)
        up = tmp_path / ('u%d.npz' % seed)
        units.write_units_npz(up, rows)
        t = units.read_units_npz(up)
        # a groups table with the columns the check reads; the csv held column is merged_any (conflict-dropped units out)
        gp = tmp_path / ('g%d.csv' % seed)
        groups.write_groups_csv(gp, grp)
        g = groups.read_groups_csv(gp)
        assert interface.units_groups_mismatches(t, g) == {'admitted': [], 'held_has_row': []}
        # held in the units file equals the admitted bits of the csv, counter by counter (independent model)
        for r in grp:
            c = r['counter']
            bits = sum(1 << p for p in range(3) if model.get((c, p), (None, False))[0] is not None)
            assert bits == r['admitted'] == t.held_bits().get(c, 0)
        # a planted difference is found, by counter
        broken = [dict(r) for r in grp]
        victim = next(r['counter'] for r in broken if r['admitted'] != 0)
        for r in broken:
            if r['counter'] == victim:
                r['admitted'] = r['admitted'] ^ 1
        groups.write_groups_csv(gp, broken)
        bad = interface.units_groups_mismatches(t, groups.read_groups_csv(gp))
        assert bad['admitted'] == [victim]


def test_T17_in_time_equals_held_when_there_are_no_conflicts(tmp_path):
    rows, grp, model = random_block(7, conflicts=False)
    p = tmp_path / 'u.npz'
    units.write_units_npz(p, rows)
    t = units.read_units_npz(p)
    # rows that are in_time are exactly the held rows; the late rows are neither (a copy after the cutoff)
    assert (t.in_time == t.held).all()
    assert t.held_bits() == t.usable_bits()
    rows, grp, model = random_block(7, conflicts=True)
    units.write_units_npz(p, rows)
    t = units.read_units_npz(p)
    assert (t.in_time & ~t.held).sum() == sum(1 for du, it in model.values() if it and du is None) > 0


def test_T17_units_file_is_a_function_of_the_rows_alone(tmp_path):
    rows, _, _ = random_block(9, n=30)
    a, b = tmp_path / 'a.npz', tmp_path / 'b.npz'
    units.write_units_npz(a, rows)
    time.sleep(2.2)
    units.write_units_npz(b, list(reversed(rows)))                  # input order does not matter either
    assert a.read_bytes() == b.read_bytes()


# ----------------------------------------------------------------------------------------------------------------
# T17 - the sidecar
# ----------------------------------------------------------------------------------------------------------------
def cells_for(khz=6140, stems=('jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z')):
    return [dict(stem=s, wav_sha256=H[0], receipt_sha256=H[1], timing_csv_sha256=None, data_units_npz_sha256=H[2],
                 msc_bin_sha256=H[3]) for s in stems]


def test_T17_sidecar_fields_cutoff_hash_and_spelling(tmp_path):
    rows, _, _ = random_block(3, n=20)
    out = units.write_units(tmp_path, 6140, rows, list(reversed(cells_for())), COMMIT, SPEC_SHA)
    npz, npz_sha = out['npz']
    jpath, jsha = out['json']
    assert npz.name == 'units_6140.npz' and jpath.name == 'units_6140.json'
    assert npz_sha == hashlib.sha256(npz.read_bytes()).hexdigest()           # independent hash of the file on disk
    text = jpath.read_text()
    text.encode('ascii')
    assert text.endswith('\n') and '\r' not in text
    side = json.loads(text)
    assert sorted(side) == ['cells', 'cutoff', 'frequency_khz', 'manifest_commit', 'npz_sha256', 'spec_sha256']
    assert side['frequency_khz'] == 6140
    assert side['cutoff'] == {'base': 't_ref', 'D_MS': 4000, 'LAMBDA_MS': 0}        # the literal text of 6.2
    assert side['npz_sha256'] == npz_sha and side['spec_sha256'] == SPEC_SHA and side['manifest_commit'] == COMMIT
    assert [c['stem'] for c in side['cells']] == ['edo-6140-20261204T220757Z', 'jl1edu-6140-20261204T220059Z']
    for c in side['cells']:
        assert sorted(c) == ['data_units_npz_sha256', 'msc_bin_sha256', 'receipt_sha256', 'stem', 'timing_csv_sha256',
                             'wav_sha256']
        assert c['timing_csv_sha256'] is None
    # keys are written sorted (the file is its own sorted-keys spelling)
    assert text == json.dumps(side, sort_keys=True, indent=1, ensure_ascii=True) + '\n'
    assert jsha == hashlib.sha256(text.encode('ascii')).hexdigest()
    assert units.check_sidecar(units.read_sidecar(jpath), 6140, npz) is True


def test_T17_sidecar_builder_refusals():
    ok = dict(frequency_khz=6140, npz_sha256=H[4], cells=cells_for(), manifest_commit=COMMIT, spec_sha256=H[5])
    units.build_sidecar(**ok)
    for field, value in (('npz_sha256', 'ABC'), ('spec_sha256', H[5][:-1]), ('manifest_commit', 'xyz'),
                         ('cells', cells_for(stems=('jl1edu-3205-20261204T220059Z',))),     # a cell of another frequency
                         ('cells', cells_for(stems=('r1-6140-20261204T220059Z',))),         # not a cell stem (1.1)
                         ('cells', cells_for(stems=('edo-6140-20261204T220757Z',) * 2))):   # listed twice
        bad = dict(ok)
        bad[field] = value
        with pytest.raises(ValueError):
            units.build_sidecar(**bad)
    short = cells_for()
    del short[0]['msc_bin_sha256']
    with pytest.raises(ValueError):
        units.build_sidecar(**dict(ok, cells=short))
    assert units.build_sidecar(**dict(ok, manifest_commit=None))['manifest_commit'] is None   # dry run, no commit


def test_T17_check_sidecar_refusals(tmp_path):
    rows, _, _ = random_block(4, n=12)
    out = units.write_units(tmp_path, 6140, rows, cells_for(), COMMIT, SPEC_SHA)
    npz, jpath = out['npz'][0], out['json'][0]
    side = units.read_sidecar(jpath)

    def refuse(s, f, reason):
        with pytest.raises(Refusal) as e:
            units.check_sidecar(s, f, npz)
        assert e.value.reasons == [reason] and e.value.run_level is True

    refuse(side, 3205, 'manifest_mismatch')                                        # another frequency
    refuse(dict(side, cutoff={'base': 't_ref', 'D_MS': 3500, 'LAMBDA_MS': 0}), 6140, 'constants_mismatch')
    refuse(dict(side, cutoff={'base': 't_ref', 'D_MS': 4000, 'LAMBDA_MS': 500}), 6140, 'constants_mismatch')
    refuse(dict(side, cutoff={'base': 'cutoff', 'D_MS': 4000, 'LAMBDA_MS': 0}), 6140, 'constants_mismatch')
    refuse(dict(side, npz_sha256=H[7]), 6140, 'manifest_mismatch')
    data = bytearray(npz.read_bytes())
    data[len(data) // 2] ^= 0xFF
    npz.write_bytes(bytes(data))                                                    # the npz changed after the sidecar
    refuse(side, 6140, 'manifest_mismatch')
    # a sidecar with a member missing or extra is malformed, not a refusal
    for broken in ({k: v for k, v in side.items() if k != 'cells'}, dict(side, extra=1)):
        jpath.write_text(json.dumps(broken))
        with pytest.raises(ValueError):
            units.read_sidecar(jpath)


def test_T17_sidecar_input_hashes_of_the_dec4_cells_match_the_files_on_disk():
    reason = S.dev_data_missing()
    if reason:
        pytest.skip(reason)
    dev = json.loads((S.FIX_ANALYSIS / 'dev_inputs.json').read_text())['cells']
    for stem in (S.JL_CELL, S.EDO_CELL):
        # the fixture's hash of data_units.npz equals the hash of the transport read here, by hashlib directly
        raw = (S.KEYED / stem / 'rx' / 'transport' / 'data_units.npz').read_bytes()
        assert hashlib.sha256(raw).hexdigest() == dev[stem]['data_units_npz_sha256']
        assert contract.sha256_file(S.KEYED / stem / 'rx' / 'transport' / 'data_units.npz') == \
            dev[stem]['data_units_npz_sha256']
    cells = [dict(stem=s, wav_sha256=dev[s]['wav_sha256'], receipt_sha256=dev[s]['receipt_sha256'],
                  timing_csv_sha256=None, data_units_npz_sha256=dev[s]['data_units_npz_sha256'],
                  msc_bin_sha256=dev[s]['msc_bin_sha256']) for s in (S.JL_CELL, S.EDO_CELL)]
    side = units.build_sidecar(6140, H[0], cells, None, SPEC_SHA)
    assert [c['stem'] for c in side['cells']] == [S.EDO_CELL, S.JL_CELL]


# ----------------------------------------------------------------------------------------------------------------
# groups_<kHz>.csv and the mixed_rx column
# ----------------------------------------------------------------------------------------------------------------
SPEC_COLUMNS = ['counter', 'window_ms', 'edge', 'status', 'held', 'admitted', 'copies', 't_ref_ns', 't_complete_ns',
                'first_rx', 'prev_used', 'prov', 'margin5', 'margin8', 'choice', 'accepted', 'late_accepted',
                'covered', 'tiers', 'alt_choice', 'rescue', 'mixed_rx']       # typed from ANALYSIS-SPEC 6.2


def test_groups_columns_are_the_columns_of_6_2_in_order_and_mixed_rx_is_last():
    assert list(contract.GROUPS_COLUMNS) == SPEC_COLUMNS
    assert contract.GROUPS_COLUMNS[-3:] == ('alt_choice', 'rescue', 'mixed_rx')
    text = groups.groups_csv_text([dict(counter=44406093)])
    assert text.split('\n')[0] == ','.join(SPEC_COLUMNS)


def test_groups_csv_cell_spelling(tmp_path):
    row = dict(counter=44406093, window_ms=1796421600000, edge=0, status='S1', held=7, admitted=7, copies='1:1:2',
               t_ref_ns=1796421697296474864, t_complete_ns=1796421697296474864, first_rx='jl1edu', prev_used=False,
               prov='text', margin5=np.float32(52.61753463745117), margin8=np.float32(20.08597183227539), choice=0,
               accepted=True, late_accepted=None, covered=1, tiers='A2A2A2', alt_choice=-1, rescue=0, mixed_rx=0)
    idle = dict(counter=44406094, prov='idle', margin5=np.float32(np.inf), margin8=float('inf'), choice=0, accepted=1,
                alt_choice=-1, rescue=0, mixed_rx=0)
    text = groups.groups_csv_text([row, idle])
    lines = text.split('\n')
    assert text.endswith('\n') and '\r' not in text and len(lines) == 4
    first = dict(zip(SPEC_COLUMNS, lines[1].split(',')))
    assert first['margin5'] == '52.61753463745117'                  # repr(float(x)) of the float32 widening
    assert first['margin8'] == '20.08597183227539'
    assert first['prev_used'] == '0' and first['accepted'] == '1' and first['late_accepted'] == ''
    assert first['t_ref_ns'] == '1796421697296474864' and first['tiers'] == 'A2A2A2' and first['alt_choice'] == '-1'
    second = dict(zip(SPEC_COLUMNS, lines[2].split(',')))
    assert second['prov'] == 'idle' and second['margin5'] == '' and second['margin8'] == ''   # idle: empty field, no inf
    assert 'inf' not in text and 'nan' not in text
    assert second['status'] == '' and second['window_ms'] == ''      # columns another piece owns stay empty
    p = tmp_path / 'g.csv'
    sha = groups.write_groups_csv(p, [row, idle])
    assert sha == hashlib.sha256(p.read_bytes()).hexdigest() and p.read_text() == text
    t = groups.read_groups_csv(p, required=('counter', 'prov', 'rescue', 'mixed_rx'))
    assert t.header == SPEC_COLUMNS and t.column('counter', int) == [44406093, 44406094]


def test_groups_csv_writer_refusals():
    with pytest.raises(ValueError):
        groups.groups_csv_text([dict(counter=2), dict(counter=1)])           # not ascending
    with pytest.raises(ValueError):
        groups.groups_csv_text([dict(counter=1), dict(counter=1)])
    with pytest.raises(ValueError):
        groups.groups_csv_text([dict(counter=1, nonsense=3)])                # a column that is not in 6.2
    with pytest.raises(ValueError):
        groups.groups_csv_text([dict(counter=1, margin5=0.1)])               # 0.1 is not a float32 value
    with pytest.raises(ValueError):
        groups.groups_csv_text([dict(counter=1, t_ref_ns=float('nan'))])
    with pytest.raises(ValueError):
        groups.groups_csv_text([dict(status='S1')])                          # no counter
    with pytest.raises(ValueError):
        groups.groups_csv_text([dict(counter=1, tiers='A2\xe9')])            # ASCII only


def groups_rows_from_keys_fixture():
    rows = []
    for r in S.read_csv(S.FIX_ROLE1 / 'keys_dec4merged.csv'):
        m5, m8 = contract.parse_margin_text(r['margin5']), contract.parse_margin_text(r['margin8'])
        rows.append(dict(counter=int(r['counter']), prov='text', margin5=m5, margin8=m8, choice=int(r['choice']),
                         accepted=int(r['accepted']), alt_choice=int(r['alt_choice']), rescue=int(r['rescue']),
                         mixed_rx=int(r['mixed_rx'])))
    return rows


def test_missing_column_mixed_rx_is_refused(tmp_path):
    rows = groups_rows_from_keys_fixture()
    text = groups.groups_csv_text(rows)
    p = tmp_path / 'g.csv'
    p.write_text(text)
    t = groups.read_groups_csv(p, required=('mixed_rx',))
    assert t.mixed_receiver() == 1 and t.mixed_rx_counters() == [44406706]
    # drop the column mixed_rx from the file
    header, *body = text.rstrip('\n').split('\n')
    cols = header.split(',')
    k = cols.index('mixed_rx')
    cut = '\n'.join(','.join(f for i, f in enumerate(line.split(',')) if i != k) for line in [header] + body) + '\n'
    p.write_text(cut)
    with pytest.raises(Refusal) as e:
        groups.read_groups_csv(p, required=('mixed_rx',))
    assert e.value.reasons == ['missing_column_mixed_rx'] and e.value.run_level is False
    # the consumer lists of ROLE1-TRUTH-SPEC 3.1 (counter, prov, rescue, mixed_rx): a file without rescue and mixed_rx
    k2 = cols.index('rescue')
    cut2 = '\n'.join(','.join(f for i, f in enumerate(line.split(',')) if i not in (k, k2))
                     for line in [header] + body) + '\n'
    p.write_text(cut2)
    with pytest.raises(Refusal) as e:
        groups.read_groups_csv(p, required=interface.ROLE1_GROUPS_REQUIRED)
    assert e.value.reasons == ['missing_column_rescue', 'missing_column_mixed_rx']
    assert groups.read_groups_csv(p, required=('counter',)).header[-1] == 'alt_choice'    # nothing else is demanded
    # the generator never derives mixed_rx from other columns: nothing in the reader fills it in
    assert 'mixed_rx' not in groups.read_groups_csv(p).header


def test_mixed_rx_values_must_be_0_or_1(tmp_path):
    p = tmp_path / 'g.csv'
    rows = [dict(counter=1, mixed_rx=0), dict(counter=2, mixed_rx=1), dict(counter=3)]
    p.write_text(groups.groups_csv_text(rows))
    t = groups.read_groups_csv(p, required=('mixed_rx',))
    with pytest.raises(ValueError):
        t.mixed_rx_counters()                    # counter 3 has an empty mixed_rx: the column is 0/1 on every row
    p.write_text(groups.groups_csv_text([dict(counter=1, mixed_rx=0), dict(counter=2, mixed_rx=1)]))
    assert groups.read_groups_csv(p).mixed_receiver() == 1


def test_mixed_rx_of_the_dec4_pair_is_1_group_44406706_by_an_independent_computation():
    """The fixture column against a computation from the transports with the frozen GroupStore alone: a group is
    mixed_rx when it is complete in the merged pair and complete at neither site alone. Every complete group of a single
    cell is in time at the literal D (ANALYSIS-SPEC 3.5), so the site-alone test needs no arrival time on this pair."""
    reason = S.dev_data_missing()
    if reason:
        pytest.skip(reason)
    from group_store import GroupStore
    merged = set(S.merged_store().complete_groups())
    jl = set(GroupStore.from_transports([S.KEYED / S.JL_CELL / 'rx' / 'transport']).complete_groups())
    edo = set(GroupStore.from_transports([S.KEYED / S.EDO_CELL / 'rx' / 'transport']).complete_groups())
    assert (len(jl), len(edo), len(jl & edo), len(merged)) == (249, 341, 39, 552)       # ANALYSIS-SPEC 3.3
    mixed = sorted(merged - jl - edo)
    assert mixed == [44406706]
    fixture = {int(r['counter']): r['mixed_rx'] for r in S.read_csv(S.FIX_ROLE1 / 'keys_dec4merged.csv')}
    assert sorted(c for c, v in fixture.items() if v == '1') == mixed
    assert sorted(fixture) == sorted(merged)
