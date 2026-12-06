"""Step 2, interface: T27 (report.json and sidecar contract read by a consumer), ROLE1-TRUTH-SPEC TS12 (rescue rule LA and
the keys fields) and TS16 (units padding rule, mixed_rx), reading the SAME fixtures as that spec
(results/spec-evidence/role1/: keys_dec4merged.csv, rescue_cases.json, interface_dryrun.json).

The block output tree is built in a tmp dir from the fixture keys and the real merged Dec-4 units (development data, as DRY-1 of
ROLE1-TRUTH-SPEC 6.11 does), then read back with the consumer-side reader m1lib/interface.py. Expected values are the spec's
words, the fixtures and independent computations. The report.json is written by this test: the real writer is the driver of
step 5, so T27 here checks the reader side and the files of this step; it is run again against the driver's own output there.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step2_support as S  # noqa: E402

from m1lib import constants, contract, detnpz, groups, interface, keys, units  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

SPEC_SHA = hashlib.sha256(S.SPEC.read_bytes()).hexdigest()
COMMIT = 'cd' * 20
# the constants of report.json, typed from ANALYSIS-SPEC 6.2
SPEC_CONSTANTS = {'T_REF_MS': 1795934381232, 'C_REF': 44000000, 'W_MS': 300000, 'D_MS': 4000, 'LAMBDA_MS': 0,
                  'ACCEPT_MARGIN': 5.0}
DRY = json.loads((S.FIX_ROLE1 / 'interface_dryrun.json').read_text())
NEG = DRY['input_refusals_prototype_reader']
CASES = json.loads((S.FIX_ROLE1 / 'rescue_cases.json').read_text())


def _need_dev():
    reason = S.dev_data_missing()
    if reason:
        pytest.skip(reason)


# ----------------------------------------------------------------------------------------------------------------
# building a block output tree
# ----------------------------------------------------------------------------------------------------------------
def sidecar_cells(khz):
    dev = json.loads((S.FIX_ANALYSIS / 'dev_inputs.json').read_text())['cells']
    out = []
    for stem in (S.JL_CELL, S.EDO_CELL):
        out.append(dict(stem=stem.replace('-6140-', '-%d-' % khz), wav_sha256=dev[stem]['wav_sha256'],
                        receipt_sha256=dev[stem]['receipt_sha256'], timing_csv_sha256=None,
                        data_units_npz_sha256=dev[stem]['data_units_npz_sha256'],
                        msc_bin_sha256=dev[stem]['msc_bin_sha256']))
    return out


def group_rows(recs, fixture_rows):
    rows = []
    for rec, fx in zip(recs, fixture_rows):
        c = rec.counter
        t_ms = SPEC_CONSTANTS['T_REF_MS'] + 1200 * (c - SPEC_CONSTANTS['C_REF'])
        rows.append(dict(counter=c, window_ms=t_ms // 300000 * 300000, edge=0, status='S1' if rec.accepted else 'S2',
                         held=7, admitted=7, t_complete_ns=rec.t_complete_ns, prev_used=int(rec.prev_used), prov='text',
                         margin5=rec.margin5, margin8=rec.margin8, choice=rec.choice, accepted=int(rec.accepted),
                         alt_choice=rec.alt_choice, rescue=rec.rescue, mixed_rx=int(fx['mixed_rx'])))
    return rows


def make_report(outputs, khz=6140, valid=True, partial=False, reasons=(), stage='done'):
    return {'spec_sha256': SPEC_SHA, 'constants': dict(SPEC_CONSTANTS), 'pins': {}, 'canary': {},
            'frequencies': {str(khz): {'valid': valid, 'reasons': list(reasons), 'partial': partial, 'stage': stage,
                                       'outputs': dict(outputs), 'checks': {}, 'totals': {}}}}


class Block:
    def __init__(self, tmp_path, khz=6140, name='block'):
        _need_dev()
        self.khz = khz
        self.dir = Path(tmp_path) / name
        self.dir.mkdir()
        self.recs, self.fixture_rows = S.records_from_keys_fixture()
        store = S.merged_store()
        self.unit_rows = [(r.counter, p, bytes(store.get_unit(r.counter, p)), True) for r in self.recs
                          for p in range(3)]
        self.group_rows = group_rows(self.recs, self.fixture_rows)
        self.outputs = interface.write_frequency_block(self.dir, khz, self.recs, self.unit_rows, self.group_rows,
                                                       sidecar_cells(khz), COMMIT, SPEC_SHA)
        self.report = make_report(self.outputs, khz)

    def path(self, stem):
        return self.dir / ('%s_%d.%s' % (stem[0], self.khz, stem[1]))

    def rehash(self, name):
        self.outputs[name] = contract.sha256_file(self.dir / name)
        self.report['frequencies'][str(self.khz)]['outputs'] = dict(self.outputs)

    def read(self, **kw):
        return interface.read_frequency_block(self.dir, self.khz, self.report, **kw)

    def keys_arrays(self):
        with np.load(self.dir / ('keys_%d.npz' % self.khz)) as z:
            return {k: z[k] for k in z.files}

    def rewrite_keys(self, **overrides):
        a = self.keys_arrays()
        a.update(overrides)
        a = {k: v for k, v in a.items() if v is not None}
        detnpz.write_npz(self.dir / ('keys_%d.npz' % self.khz), a)
        self.rehash('keys_%d.npz' % self.khz)

    def rewrite_groups(self, drop=()):
        p = self.dir / ('groups_%d.csv' % self.khz)
        lines = p.read_text().rstrip('\n').split('\n')
        cols = lines[0].split(',')
        keep = [i for i, c in enumerate(cols) if c not in drop]
        p.write_text('\n'.join(','.join(line.split(',')[i] for i in keep) for line in lines) + '\n')
        self.rehash('groups_%d.csv' % self.khz)

    def refusal(self, **kw):
        with pytest.raises(Refusal) as e:
            self.read(**kw)
        return e.value


# ----------------------------------------------------------------------------------------------------------------
# T27 - report.json and sidecar contract
# ----------------------------------------------------------------------------------------------------------------
def test_T27_dry_run_output_is_read_back_with_the_dtypes_and_casts_of_6_2(tmp_path):
    b = Block(tmp_path)
    blk = b.read()
    t = blk.keys
    # dtypes on disk, as the fixture of DRY-1 lists them (and as 6.2 writes them)
    with np.load(b.path(('keys', 'npz'))) as z:
        assert {k: str(z[k].dtype) for k in z.files} == DRY['npz_dtypes_keys']
    with np.load(b.path(('units', 'npz'))) as z:
        assert {k: str(z[k].dtype) for k in z.files} == DRY['npz_dtypes_units']
    assert t.n == DRY['keys_rows'] == 552 and blk.units.n == 552 * 3
    # the casts: counters int64, margins float64 (an exact widening of the float32 value)
    assert t.counters.dtype == np.int64 and t.margin5.dtype == np.float64 and t.margin8.dtype == np.float64
    assert t.margin5.tolist() == [float(np.float32(float(r['margin5']))) for r in b.fixture_rows]
    assert t.margin5.tolist() == [float(r['margin5']) for r in b.fixture_rows], 'exact widening, no rounding'
    # margin >= 5.0 on the float32 value: the 506 accepted groups are the rows with choice 0 and margin5 >= 5.0
    m5_ge = t.margin5_f32 >= np.float32(5.0)
    assert int((m5_ge & (t.choice == 0)).sum()) == 506 == int(t.accepted.sum())
    assert (t.accepted == (m5_ge & (t.choice == 0))).all()
    assert len(blk.accepted_counters) == 506 and blk.anomalies == {}
    # the sidecar fields
    s = blk.sidecar
    assert s['frequency_khz'] == 6140 and s['cutoff'] == {'base': 't_ref', 'D_MS': 4000, 'LAMBDA_MS': 0}
    assert s['npz_sha256'] == hashlib.sha256(b.path(('units', 'npz')).read_bytes()).hexdigest()
    assert s['manifest_commit'] == COMMIT and s['spec_sha256'] == SPEC_SHA
    assert [c['stem'] for c in s['cells']] == [S.EDO_CELL, S.JL_CELL]
    # the files are consistent with each other (keys and groups; units and groups)
    assert all(v == [] for v in interface.keys_groups_mismatches(t, blk.groups).values())
    assert interface.units_groups_mismatches(blk.units, blk.groups) == {'admitted': [], 'held_has_row': []}
    # the interface dry run of ROLE1-TRUTH-SPEC 6.11 says the same about this block
    assert DRY['rescue_stored'] == int(t.rescue.sum()) == 0 and DRY['rescue_recomputed'] == int(t.rescue_rule.sum())
    assert DRY['rescue_field_mismatch_npz_vs_rule'] == blk.anomalies.get('rescue_field_mismatch', [])
    assert DRY['rescue_field_mismatch_npz_vs_groups_csv'] == []
    assert DRY['mixed_rx_count'] == len(blk.mixed_rx_counters) == 1


def test_T27_report_structure_and_constants(tmp_path):
    b = Block(tmp_path)
    interface.check_report(b.report)
    for k in contract.REPORT_KEYS:
        r = {kk: vv for kk, vv in b.report.items() if kk != k}
        with pytest.raises(ValueError):
            interface.check_report(r)
    for name, bad in (('T_REF_MS', 1795934381233), ('C_REF', 44000001), ('W_MS', 600000), ('D_MS', 3500),
                      ('LAMBDA_MS', 500), ('ACCEPT_MARGIN', 2.5)):
        r = json.loads(json.dumps(b.report))
        r['constants'][name] = bad
        with pytest.raises(Refusal) as e:
            interface.check_report(r)
        assert e.value.reasons == ['constants_mismatch'] and e.value.run_level is True, name
    r = json.loads(json.dumps(b.report))
    del r['constants']['LAMBDA_MS']
    with pytest.raises(Refusal):
        interface.check_report(r)
    for k in contract.FREQUENCY_ENTRY_KEYS:
        r = json.loads(json.dumps(b.report))
        del r['frequencies']['6140'][k]
        with pytest.raises(ValueError):
            interface.frequency_entry(r, 6140)
    r = json.loads(json.dumps(b.report))
    r['frequencies']['6140']['stage'] = 'finished'
    with pytest.raises(ValueError):
        interface.frequency_entry(r, 6140)
    assert interface.frequency_entry(b.report, 3205) is None            # a frequency the block does not have: absent
    assert interface.read_frequency_block(b.dir, 3205, b.report) is None
    # a canary or pins that the report does not carry is not a reader that checks nothing
    r = json.loads(json.dumps(b.report))
    r['canary'] = None
    with pytest.raises(ValueError):
        interface.check_report(r)
    # the written report.json round trip (ASCII, as the driver will write it)
    p = tmp_path / 'report.json'
    p.write_text(contract.dumps_json(b.report), encoding='ascii')
    assert interface.load_report(p) == b.report and interface.read_frequency_block(b.dir, 6140, interface.load_report(p))


def test_T27_valid_false_and_partial_are_refused_per_frequency_block_before_any_file_is_read(tmp_path):
    b = Block(tmp_path)
    empty = tmp_path / 'empty'
    empty.mkdir()
    cases = {('valid_false',): dict(valid=False, reasons=['c1_spread:' + S.JL_CELL]),
             ('partial',): dict(partial=True, stage='replay'),
             ('valid_false', 'partial'): dict(valid=False, partial=True, reasons=['c1_spread:' + S.EDO_CELL],
                                              stage='replay')}
    for reasons, kw in cases.items():
        rep = make_report(b.outputs, 6140, **kw)
        with pytest.raises(Refusal) as e:
            interface.read_frequency_block(empty, 6140, rep)            # no file exists: none is read
        assert list(e.value.reasons) == list(reasons) and e.value.run_level is False
        assert e.value.detail['stage'] == kw.get('stage', 'done')
    # the fixture of DRY-1 names the same reasons
    assert NEG['report_valid_false'][1] == ['valid_false'] and NEG['report_partial_true'][1] == ['partial']
    # per frequency-block: another frequency of the same report is read as usual
    other = Block(tmp_path, khz=3205, name='block3205')
    rep = make_report(b.outputs, 6140, valid=False, reasons=['c1_spread:x'])
    rep['frequencies']['3205'] = make_report(other.outputs, 3205)['frequencies']['3205']
    with pytest.raises(Refusal):
        interface.read_frequency_block(b.dir, 6140, rep)
    blk = interface.read_frequency_block(other.dir, 3205, rep)
    assert blk.frequency_khz == 3205 and len(blk.accepted_counters) == 506


def test_T27_legacy_choice_is_refused_for_choice_gt_0_and_for_accepted_with_choice_minus1(tmp_path):
    b = Block(tmp_path)
    arrays = b.keys_arrays()
    i = int(np.flatnonzero(arrays['accepted'])[0])
    ch = arrays['choice'].copy()
    ch[i] = 2
    b.rewrite_keys(choice=ch)
    e = b.refusal()
    assert e.reasons == NEG['choice_2_in_an_accepted_row'][1] == ['legacy_choice'] and e.run_level is False
    assert e.detail['legacy_choice_counters'] == [int(arrays['counters'][i])]
    ch = arrays['choice'].copy()
    ch[i] = -1
    b.rewrite_keys(choice=ch)
    assert b.refusal().reasons == NEG['accepted_true_with_choice_minus1'][1] == ['legacy_choice']
    b.rewrite_keys(choice=arrays['choice'])
    assert b.read().keys.n == 552


def test_T27_keys_without_margin8_and_modified_files_are_refused(tmp_path):
    b = Block(tmp_path)
    b.rewrite_keys(margin8=None)
    assert b.refusal().reasons == NEG['keys_without_margin8'][1] == ['margin8_missing']
    b = Block(tmp_path, name='second')
    # a file changed after report.json was written: run-level refusal manifest_mismatch, whichever file it is
    for name in ('keys_6140.npz', 'units_6140.npz', 'units_6140.json', 'groups_6140.csv'):
        c = Block(tmp_path, name='mut_' + name.replace('.', '_'))
        data = bytearray((c.dir / name).read_bytes())
        data[len(data) // 2] ^= 1
        (c.dir / name).write_bytes(bytes(data))
        e = c.refusal()
        assert e.reasons == ['manifest_mismatch'] and e.run_level is True and e.detail['file'] == name
    # an output that report.json does not list cannot be checked: refused the same way
    del b.report['frequencies']['6140']['outputs']['groups_6140.csv']
    assert b.refusal().reasons == ['manifest_mismatch']


def test_T27_sidecar_checks_in_the_reader(tmp_path):
    b = Block(tmp_path)
    side = json.loads(b.path(('units', 'json')).read_text())

    def put(**kw):
        s = dict(side)
        s.update(kw)
        b.path(('units', 'json')).write_text(contract.dumps_json(s))
        b.rehash('units_6140.json')

    put(cutoff={'base': 't_ref', 'D_MS': 3500, 'LAMBDA_MS': 0})
    e = b.refusal()
    assert e.reasons == ['constants_mismatch'] and e.run_level
    put(cutoff={'base': 't_ref', 'D_MS': 4000, 'LAMBDA_MS': 500})
    assert b.refusal().reasons == ['constants_mismatch']
    put(npz_sha256='0' * 64)
    assert b.refusal().reasons == ['manifest_mismatch']
    put(frequency_khz=3205)
    assert b.refusal().reasons == ['manifest_mismatch']
    put(spec_sha256='1' * 64)
    e = b.refusal()
    assert e.reasons == ['manifest_mismatch'] and 'spec_sha256' in e.detail['what']
    put()
    assert b.read().sidecar == side


def test_T27_missing_column_mixed_rx_is_refused_by_the_reader(tmp_path):
    b = Block(tmp_path)
    b.rewrite_groups(drop=('mixed_rx',))
    e = b.refusal()
    assert e.reasons == NEG['groups_without_mixed_rx'][1] == ['missing_column_mixed_rx'] and e.run_level is False
    b = Block(tmp_path, name='both')
    b.rewrite_groups(drop=('rescue', 'mixed_rx'))
    assert b.refusal().reasons == NEG['groups_without_rescue_and_mixed_rx'][1] == ['missing_column_rescue',
                                                                                   'missing_column_mixed_rx']
    # reasons of the two files are collected in one refusal
    b.rewrite_keys(margin8=None)
    assert b.refusal().reasons == ['margin8_missing', 'missing_column_rescue', 'missing_column_mixed_rx']


def test_T27_window_ms_and_edge_are_required_columns_only_when_labels_json_exists(tmp_path):
    # ROLE1-TRUTH-SPEC 3.1: counter, prov, rescue and mixed_rx always; window_ms and edge when labels_<kHz>.json exists
    b = Block(tmp_path)
    assert interface.groups_required_for(b.dir, 6140) == ('counter', 'prov', 'rescue', 'mixed_rx')
    b.rewrite_groups(drop=('window_ms', 'edge'))
    assert b.read().keys.n == 552, 'no labels file: a groups file without window_ms and edge is read'
    (b.dir / 'labels_6140.json').write_text('{}\n', encoding='ascii')          # its content is read by T8, not here
    assert interface.groups_required_for(b.dir, 6140) == ('counter', 'prov', 'rescue', 'mixed_rx', 'window_ms', 'edge')
    e = b.refusal()
    assert e.reasons == ['missing_column_window_ms', 'missing_column_edge'] and e.run_level is False
    assert e.detail['file'] == 'groups_6140.csv'
    # each column on its own
    for keep, reasons in (('window_ms', ['missing_column_edge']), ('edge', ['missing_column_window_ms'])):
        c = Block(tmp_path, name='only_' + keep)
        c.rewrite_groups(drop=tuple(x for x in ('window_ms', 'edge') if x != keep))
        (c.dir / 'labels_6140.json').write_text('{}\n', encoding='ascii')
        assert c.refusal().reasons == reasons
    # the columns present: read as usual with the labels file there
    d = Block(tmp_path, name='full')
    (d.dir / 'labels_6140.json').write_text('{}\n', encoding='ascii')
    assert d.read().keys.n == 552
    # the labels file of another frequency does not count; the column check is of the frequency read
    f = Block(tmp_path, name='other_khz')
    f.rewrite_groups(drop=('window_ms', 'edge'))
    (f.dir / 'labels_3205.json').write_text('{}\n', encoding='ascii')
    assert f.read().keys.n == 552
    # reasons of the always-required columns come first, then the conditional ones, with the keys file reasons before
    g = Block(tmp_path, name='all')
    g.rewrite_groups(drop=('mixed_rx', 'window_ms', 'edge'))
    (g.dir / 'labels_6140.json').write_text('{}\n', encoding='ascii')
    g.rewrite_keys(margin8=None)
    assert g.refusal().reasons == ['margin8_missing', 'missing_column_mixed_rx', 'missing_column_window_ms',
                                   'missing_column_edge']
    # an explicit list from the caller is honoured as it is
    assert g.refusal(groups_required=('counter',)).reasons == ['margin8_missing']


# ----------------------------------------------------------------------------------------------------------------
# TS12 - rescue rule LA and the keys fields (fixture rescue_cases.json, keys_dec4merged.csv)
# ----------------------------------------------------------------------------------------------------------------
def _write_case_file(path, cases):
    n = len(cases)
    m5 = np.array([np.float32(c['margin5']) for c in cases], np.float32)
    detnpz.write_npz(path, dict(
        counters=np.array([c['counter'] for c in cases], np.uint32), ks=np.zeros((n, 16), np.uint8),
        accepted=np.array([c['accepted'] for c in cases], bool), margin5=m5, margin8=m5.copy(),
        choice=np.array([c['choice'] for c in cases], np.int16),
        alt_choice=np.array([c['alt_choice'] for c in cases], np.int16),
        rescue=np.array([c.get('expected_rescue', 0) for c in cases], np.uint8),
        t_complete_ns=np.arange(n, dtype=np.int64), prev_used=np.zeros(n, bool)))


def test_TS12_rescue_rule_on_the_synthetic_cases(tmp_path):
    cases = CASES['cases']
    assert len(cases) == 9
    for c in cases:
        # the fixture's own float32 spelling, checked by an independent route
        assert float(np.float32(c['margin5'])) == c['margin5_float32'], c['name']
        assert keys.rescue_rule(c['choice'], c['alt_choice'], c['margin5']) == c['expected_rescue'], c['name']
        assert keys.rescue_rule(c['choice'], c['alt_choice'], np.float32(c['margin5'])) == c['expected_rescue'], c['name']
    # 4.9999995 gives 0 and 5.0 gives 1 (the two values the TS12 row names)
    assert keys.rescue_rule(-1, 3, CASES['float32_below_5']) == 0 and keys.rescue_rule(-1, 3, 5.0) == 1
    assert CASES['float32_below_5'] == 4.999999523162842 and CASES['float32_above_5'] == 5.000000476837158
    p = tmp_path / 'k.npz'
    _write_case_file(p, cases)
    t = keys.read_keys_npz(p)
    assert t.anomalies == {} and t.rescue.tolist() == [c['expected_rescue'] for c in cases]
    assert t.rescue_rule.tolist() == t.rescue.tolist()
    assert t.rescue_counters() == [c['counter'] for c in cases if c['expected_rescue'] == 1] == [1001, 1002, 1003, 1005]
    # rescue rows are never accepted, and an accepted row is never a rescue
    assert not any(t.accepted[i] and t.rescue[i] for i in range(t.n))
    assert all(not c['accepted'] for c in cases if c['expected_rescue'] == 1)
    assert [bool(a) for a in t.accepted] == [c['accepted'] for c in cases]


def test_TS12_legacy_rows_refuse_the_frequency_block(tmp_path):
    p = tmp_path / 'k.npz'
    for c in CASES['legacy_files']:
        _write_case_file(p, [dict(c, expected_rescue=0)])
        with pytest.raises(Refusal) as e:
            keys.read_keys_npz(p)
        assert e.value.reasons == [c['expected_refusal']] == ['legacy_choice'], c['name']
        assert e.value.detail['legacy_choice_counters'] == [c['counter']]
    # one legacy row among clean rows refuses the whole file, and no row of it is counted anywhere
    rows = [dict(c, expected_rescue=0) for c in CASES['cases'][:3]] + [dict(CASES['legacy_files'][2],
                                                                            counter=5000, expected_rescue=0)]
    _write_case_file(p, rows)
    with pytest.raises(Refusal) as e:
        keys.read_keys_npz(p)
    assert e.value.reasons == ['legacy_choice'] and e.value.detail['legacy_choice_counters'] == [5000]


def test_TS12_stored_rescue_that_differs_from_the_rule_is_the_anomaly_and_the_stored_field_is_the_count(tmp_path):
    m = CASES['stored_field_mismatch']
    row = dict(counter=m['counter'], accepted=False, choice=m['choice'], alt_choice=m['alt_choice'],
               margin5=m['margin5'], expected_rescue=m['stored_rescue'])
    assert row['choice'] == 0 and m['recomputed_rescue'] == 0 and m['stored_rescue'] == 1
    p = tmp_path / 'k.npz'
    _write_case_file(p, [dict(row, accepted=True)])
    t = keys.read_keys_npz(p)
    assert t.anomalies == {m['expected_anomaly']: [m['counter']]} == {'rescue_field_mismatch': [3001]}
    assert int(t.rescue.sum()) == m['expected_count_used'] == 1 and int(t.rescue_rule.sum()) == 0
    assert t.accepted.tolist() == [True], 'the anomaly changes no status'


def test_TS12_dec4_merged_rows_give_no_rescue_and_the_pair_figures(tmp_path):
    b = Block(tmp_path)
    blk = b.read()
    t = blk.keys
    real = CASES['real_dec4merged']
    assert t.n == real['rows'] == 552
    assert int((t.choice == 0).sum()) == real['choice_0'] == 548 and int((t.choice == -1).sum()) == 4
    assert int((t.choice > 0).sum()) == real['choice_gt0'] == 0 and set(t.choice.tolist()) == {0, -1}
    assert int(t.accepted.sum()) == real['accepted'] == 506
    assert int((t.accepted & (t.choice == 0)).sum()) == real['accepted_choice_0'] == 506
    assert not (t.accepted & (t.choice != 0)).any(), 'no accepted group with choice != 0'
    assert t.rescue_counters() == real['rescue'] == [] and int(t.rescue.sum()) == real['rescue_count'] == 0
    assert t.rescue.tolist() == [0] * 552 and t.rescue_rule.tolist() == [0] * 552
    ge1 = np.flatnonzero(t.alt_choice >= 1)
    assert len(ge1) == real['alt_choice_ge1'] == 1
    assert (int(t.counters[ge1[0]]), int(t.alt_choice[ge1[0]]), float(t.margin5[ge1[0]])) == (
        44407245, 3, 0.043829113245010376)
    rows = [dict(counter=int(t.counters[i]), accepted=bool(t.accepted[i]), alt_choice=int(t.alt_choice[i]),
                 margin5=float(t.margin5[i])) for i in np.flatnonzero(t.choice == -1)]
    assert rows == real['choice_minus1_rows']
    assert 44406886 in blk.accepted_counters and t.choice[list(t.counters).index(44406886)] == 0
    assert float(t.margin5[list(t.counters).index(44406886)]) == pytest.approx(39.4, abs=0.05)


# ----------------------------------------------------------------------------------------------------------------
# TS16 - units padding rule, units_incomplete, mixed_rx
# ----------------------------------------------------------------------------------------------------------------
def test_TS16_a_units_row_without_a_keys_row_is_padded_to_accepted_false(tmp_path):
    b = Block(tmp_path)
    pad = NEG['units_row_without_keys_row_padding']
    c_pad = pad['padded_counter']
    extra = [(c_pad, p, bytes([p + 1] * 716), True) for p in range(3)]
    rows = b.unit_rows + extra
    units.write_units(b.dir, 6140, rows, sidecar_cells(6140), COMMIT, SPEC_SHA)
    b.rehash('units_6140.npz')
    b.rehash('units_6140.json')
    blk = b.read()
    assert blk.keys.n == pad['keys_rows'] == 552
    assert len(blk.counters) == pad['union_counters'] == 553
    i = int(np.flatnonzero(blk.counters == c_pad)[0])
    assert bool(blk.accepted[i]) is pad['accepted_after_padding'] is False
    assert blk.ks[i].tolist() == [0] * 16
    assert c_pad not in blk.accepted_counters and pad['in_block_table'] is False
    assert len(blk.accepted_counters) == 506 and pad['accepted_total_unchanged'] is True
    assert pad['units_incomplete'] == [] and blk.anomalies == {}


def test_TS16_an_accepted_group_missing_a_phase_is_units_incomplete(tmp_path):
    b = Block(tmp_path)
    target = NEG['units_missing_phase_of_an_accepted_group']
    c = target['counters'][0]
    assert c == 44406098 and c in [r.counter for r in b.recs if r.accepted]
    rows = [r for r in b.unit_rows if not (r[0] == c and r[1] == 1)]
    units.write_units(b.dir, 6140, rows, sidecar_cells(6140), COMMIT, SPEC_SHA)
    b.rehash('units_6140.npz')
    b.rehash('units_6140.json')
    e = b.refusal()
    assert e.reasons == [target['reason']] == ['units_incomplete'] and e.run_level is False
    assert e.detail['counters'] == target['counters'] == [44406098]
    # a phase that is on file but not held does not count either
    rows = [(r[0], r[1], None, r[3]) if (r[0] == c and r[1] == 1) else r for r in b.unit_rows]
    units.write_units(b.dir, 6140, rows, sidecar_cells(6140), COMMIT, SPEC_SHA)
    b.rehash('units_6140.npz')
    b.rehash('units_6140.json')
    assert b.refusal().detail['counters'] == [44406098]
    # a keys row of a group that is NOT accepted needs no units row
    victim = next(r.counter for r in b.recs if not r.accepted)
    rows = [r for r in b.unit_rows if r[0] != victim]
    units.write_units(b.dir, 6140, rows, sidecar_cells(6140), COMMIT, SPEC_SHA)
    b.rehash('units_6140.npz')
    b.rehash('units_6140.json')
    blk = b.read()
    assert victim not in blk.accepted_counters and len(blk.accepted_counters) == 506


def test_TS16_mixed_rx_count_of_the_dec4_fixture_is_1_counter_44406706(tmp_path):
    b = Block(tmp_path)
    blk = b.read()
    assert blk.mixed_rx_counters == [44406706] == DRY['mixed_rx_counters']
    assert blk.groups.mixed_receiver() == 1 == DRY['mixed_rx_count']
    # the fixture column itself, read straight from keys_dec4merged.csv
    col = [r['mixed_rx'] for r in S.read_csv(S.FIX_ROLE1 / 'keys_dec4merged.csv')]
    assert col.count('1') == 1 and col.count('0') == 551
    assert [r['counter'] for r in S.read_csv(S.FIX_ROLE1 / 'keys_dec4merged.csv') if r['mixed_rx'] == '1'] == ['44406706']
    # the written groups file carries it as the last column
    assert blk.groups.header[-1] == 'mixed_rx'


def test_TS16_stored_rescue_in_the_groups_column_that_differs_from_the_keys_field_is_an_anomaly(tmp_path):
    b = Block(tmp_path)
    p = b.dir / 'groups_6140.csv'
    lines = p.read_text().split('\n')
    cols = lines[0].split(',')
    k = cols.index('rescue')
    for n, line in enumerate(lines):
        f = line.split(',')
        if n and f[0] == '44406093':
            f[k] = '1'
            lines[n] = ','.join(f)
    p.write_text('\n'.join(lines))
    b.rehash('groups_6140.csv')
    blk = b.read()
    assert blk.anomalies == {'rescue_field_mismatch': [44406093]}
    assert NEG['stored_rescue_1_where_rule_gives_0']['anomaly_rescue_field_mismatch'] == [44406093]


def test_TS16_stored_rescue_1_in_the_npz_where_the_rule_gives_0(tmp_path):
    b = Block(tmp_path)
    a = b.keys_arrays()
    i = int(np.flatnonzero(a['counters'] == 44406093)[0])
    r = a['rescue'].copy()
    r[i] = 1
    b.rewrite_keys(rescue=r)
    blk = b.read()
    want = NEG['stored_rescue_1_where_rule_gives_0']
    assert blk.anomalies['rescue_field_mismatch'] == want['anomaly_rescue_field_mismatch'] == [44406093]
    assert int(blk.keys.rescue.sum()) == want['stored_count'] == 1
    assert blk.keys.accepted[i], 'no status changes'


# ----------------------------------------------------------------------------------------------------------------
# TS17-style round trip and the margin edge on the float32 value
# ----------------------------------------------------------------------------------------------------------------
def test_TS17_margin_test_on_the_float32_value_through_the_npz(tmp_path):
    below = np.nextafter(np.float32(5.0), np.float32(0))
    assert float(below) == 4.999999523162842
    cases = [dict(counter=1 + i, accepted=False, choice=0, alt_choice=-1, margin5=float(m)) for i, m in
             enumerate((below, np.float32(5.0)))]
    p = tmp_path / 'k.npz'
    _write_case_file(p, cases)
    t = keys.read_keys_npz(p)
    assert (t.margin8 >= 5.0).tolist() == [False, True]               # M8LO below, M8HI at 5.0
    assert (t.margin8_f32 >= np.float32(5.0)).tolist() == [False, True]
    assert t.margin8.tolist() == [4.999999523162842, 5.0]


def test_T27_legacy_batch_keys_file_of_a_real_cell_is_refused_in_a_block(tmp_path):
    b = Block(tmp_path)
    shutil.copyfile(S.KEYED / S.EDO_CELL / 'keys.npz', b.dir / 'keys_6140.npz')   # the stored batch file, choice up to 4
    b.rehash('keys_6140.npz')
    assert 'legacy_choice' in b.refusal().reasons


def _edit_groups_cell(b, counter, column, value):
    p = b.dir / 'groups_6140.csv'
    lines = p.read_text().split('\n')
    k = lines[0].split(',').index(column)
    for n, line in enumerate(lines):
        f = line.split(',')
        if n and f[0] == str(counter):
            f[k] = value
            lines[n] = ','.join(f)
    p.write_text('\n'.join(lines))
    return groups.read_groups_csv(p)


def test_T17_keys_and_groups_csv_are_compared_column_by_column(tmp_path):
    b = Block(tmp_path)
    t = b.read().keys
    c = 44406094
    i = int(np.flatnonzero(t.counters == c)[0])
    own = {col: g for col, g in zip(('accepted', 'choice', 'alt_choice', 'rescue', 'prev_used'),
                                    (int(t.accepted[i]), int(t.choice[i]), int(t.alt_choice[i]), int(t.rescue[i]),
                                     int(t.prev_used[i])))}
    plants = {'accepted': str(1 - own['accepted']), 'choice': str(own['choice'] - 1),
              'alt_choice': str(own['alt_choice'] + 1), 'rescue': str(1 - own['rescue']),
              'margin5': '0.5', 'margin8': '0.25', 'prev_used': str(1 - own['prev_used']), 't_complete_ns': '5'}
    for column, value in plants.items():
        b = Block(tmp_path, name='plant_' + column)
        g = _edit_groups_cell(b, c, column, value)
        got = interface.keys_groups_mismatches(t, g)
        assert got[column] == [c], column
        assert all(v == [] for k, v in got.items() if k != column), column
    # the row sets must agree: the keys file has rows ONLY for complete_in groups, the csv marks them by a choice
    b = Block(tmp_path, name='rowset')
    g = _edit_groups_cell(b, c, 'choice', '')
    assert interface.keys_groups_mismatches(t, g)['row_set'] == [c]
    b = Block(tmp_path, name='rowset2')
    p = b.dir / 'groups_6140.csv'
    p.write_text(p.read_text() + groups.groups_csv_text([dict(counter=99999999, choice=0)]).split('\n')[1] + '\n')
    assert interface.keys_groups_mismatches(t, groups.read_groups_csv(p))['row_set'] == [99999999]
    # a groups row that is not complete_in must not carry a rescue
    b = Block(tmp_path, name='rowset3')
    p = b.dir / 'groups_6140.csv'
    row = groups.groups_csv_text([dict(counter=99999999, rescue=1)]).split('\n')[1]
    p.write_text(p.read_text() + row + '\n')
    assert interface.keys_groups_mismatches(t, groups.read_groups_csv(p))['rescue'] == [99999999]
