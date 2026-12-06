"""Step 4a on development data: the Dec-4 dry run of ANALYSIS-SPEC 4.8 (pair jl1edu 22:00:59 + edo 22:07:57, 6140 kHz, receipt-linear
map, own Kd, literal cutoff, keys of fixture dryrun_keys.csv, rule LA). The status table and the word tables must equal the fixtures
dryrun_table_4_8.csv and dryrun_words.json byte for byte, the numbers the spec text quotes must come out, and an independent naive
reference written here from the raw transports (no merge, arrival, taxonomy, words or coverage code) must agree.

Needs the Dec-4 wavs, receipts and cold-pass transports, strace and the Dream binary (skips with the reason when an input is missing);
set M1_STEP1_CACHE to keep the strace logs of the timing pass between runs."""
import csv
import json
from collections import Counter

import numpy as np
import pytest

import step4a_support as S
from conftest import FIXTURES, RX_DIR
from m1lib import clock as clk
from m1lib import contract
from m1lib import coverage as cv
from m1lib import groups as grp
from m1lib import interface
from m1lib import keys as keymod
from m1lib import taxonomy as tx
from m1lib import units as unitsmod

pytestmark = pytest.mark.devdata

JL, EDO = 'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z'
B0 = clk.utc_to_ms('2026-12-04T22:00:00Z')
CLASSES = ['ACELP', 'HQ', 'TCX20', 'other']


def read_csv(name):
    with open(FIXTURES / name, newline='') as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope='module')
def dry(dev_pair, dev_cells):
    """The dry run through the layer under test: merge (as built) -> facts of the fixture keys -> taxonomy -> rows."""
    _pair, res = dev_pair
    arrivals, preps = dev_cells
    cells = [clk.CoverageCell(c, preps[c].cell.clock.spans(), arrivals[c].kd_ns) for c in (JL, EDO)]
    windows = clk.block_windows(B0, B0 + 6 * 300000)                  # six whole windows: no edge window in the dry run
    assert [w.edge for w in windows] == [False] * 6
    keyrows = read_csv('dryrun_keys.csv')
    facts = {}
    for r in keyrows:
        facts[int(r['counter'])] = tx.make_facts(
            int(r['counter']), r['accepted'] == '1', int(r['choice']), int(r['alt_choice']), int(r['rescue']),
            contract.parse_margin_text(r['margin5']), contract.parse_margin_text(r['margin8']), r['prov'], r['prev_used'] == '1')
    blk = tx.classify_block(windows, res.groups, facts, {}, cells)
    accs = cv.window_accounts(blk)
    units = {(c, p): np.frombuffer(du, dtype=np.uint8) for c, g in res.groups.items() for p, du in g.du_any.items()}
    label_rows, outside = clk.label_rows(units, windows)
    rep = cv.coverage_report(windows, accs, label_rows, frequency_khz=6140, valid=True, reasons=[],
                             span={'b0_ms': B0, 'b1_ms': B0 + 6 * 300000}, spec_sha256='0' * 64)
    return dict(res=res, windows=windows, facts=facts, keyrows=keyrows, blk=blk, accs=accs, units=units, label_rows=label_rows,
                outside=outside, rep=rep, cells=cells)


# ------------------------------------------------------------------------------------------------ the fixtures, byte for byte

def test_T12_the_status_table_equals_the_fixture_byte_for_byte(dry):
    got = cv.status_table_csv(dry['rep']['windows'], dry['rep']['total'])
    want = (FIXTURES / 'dryrun_table_4_8.csv').read_text()
    assert got == want
    assert got.splitlines()[-1] == 'total,all,506,46,0,0,266,530,152,495,495,0,4,42,0,249,341,1,552,1500,506,552,0,506'


def test_T12_the_word_tables_equal_the_fixture_byte_for_byte(dry):
    tables = cv.words_tables(dry['windows'], dry['accs'], dry['label_rows'])
    want = (FIXTURES / 'dryrun_words.json').read_text()
    assert contract.dumps_json(tables) == want


def test_T12_the_dry_run_has_no_group_outside_its_windows_and_no_anomaly(dry):
    assert dry['blk'].outside == [] and dry['outside'] == 0 and dry['blk'].anomalies == {}


# ------------------------------------------------------------------------------------------------ the numbers of the spec text

def test_T12_the_status_counts_and_the_three_numbers_of_4_8(dry):
    t = dry['rep']['total']
    assert t['S'] == {'S1': 506, 'S2': 46, 'S3': 0, 'S4': 0, 'S5': 266, 'S6': 530, 'S7': 152}
    assert (t['S1_m8'], t['S1_m8hi'], t['S1_idle'], t['S1_m8lo']) == (495, 495, 0, 11)
    assert (t['S2_audit_fail'], t['S2_margin_fail'], t['rescue']) == (4, 42, 0)
    assert (t['N1']['num'], t['N1']['den']) == (552, 1500) and (t['N2']['num'], t['N2']['den']) == (506, 552)
    assert (t['N2_m8']['num'], t['N2_m8']['den']) == (495, 552)
    assert (t['N1_rec']['num'], t['N1_rec']['den']) == (552, 1500 - 152) and (t['N1_late']['num'], t['N1_late']['den']) == (0, 1500)
    assert (t['N1_unit']['num'], t['N1_unit']['den']) == (2029, 4500) and round(t['N1_unit']['value'], 3) == 0.451
    assert {s: v['num'] for s, v in t['N1_site'].items()} == {'jl1edu': 249, 'edo': 341} and t['mixed_receiver'] == 1
    assert round(495 / 506, 3) == 0.978 and 506 - 495 == 11 and round(11 / 506 * 100, 1) == 2.2     # the 2.2 percent M8LO
    n3 = t['N3_committer']
    assert [(n3[k]['num'], n3[k]['den']) for k in ('group', 'm8_group', 'word', 'm8_word')] == [(0, 506), (0, 495), (0, 32), (0, 32)]
    per_window = [(r['S']['S1'], r['S1_m8'], r['S']['S2'], r['S']['S5'], r['S']['S6'], r['S']['S7']) for r in dry['rep']['windows']]
    assert per_window == [(65, 64, 6, 26, 105, 48), (72, 69, 13, 45, 120, 0), (75, 74, 7, 71, 97, 0), (112, 110, 9, 62, 67, 0),
                          (131, 128, 10, 47, 62, 0), (51, 50, 1, 15, 79, 104)]


def test_T12_the_word_numbers_of_4_8(dry):
    w = dry['rep']['total']['words']
    assert w['Wrx'] == [32376, 622, 122, 0] and sum(w['Wrx']) == 33120 == 60 * 552
    assert w['Wkeyed'] == [29691, 547, 122, 0] and sum(w['Wkeyed']) == 30360 == 60 * 506
    assert w['Waf'] == [240, 0, 0, 0] and w['Wmf'] == [2445, 75, 0, 0] and w['Wresc'] == [0, 0, 0, 0]
    assert w['R0'] == [7423, 136, 31, 0] and sum(w['R0']) == 7590 == 15 * 506
    assert w['R1'] == [7424, 134, 32, 0] and w['R1_8'] == [7263, 130, 32, 0] and sum(w['R1_8']) == 7425 == 15 * 495
    assert w['R23'] == [14844, 277, 59, 0] and w['R23_8'] == [14524, 267, 59, 0]
    assert sum(w['R23']) == 15180 == 30 * 506 and sum(w['R23_8']) == 14850 == 30 * 495
    assert (w['E3'], w['E3_8'], w['other_e8_f7']) == (32, 32, 0)
    assert 7424 - 7263 == 161 and 15180 - 14850 == 330 and round(161 / 7424 * 100, 1) == 2.2
    n2 = dry['rep']['total']['N2_words']
    assert [(e['num'], e['den']) for e in n2] == [(29691, 32376), (547, 622), (122, 122), (0, 0)]
    assert [round(e['value'], 4) for e in n2[:3]] == [0.9171, 0.8794, 1.0] and n2[3]['value'] is None
    assert w['Wpart'] == [7335, 61, 64, 0] and w['Wlate'] == [0, 0, 0, 0]
    assert dry['accs'][dry['windows'][0].index].tally.Wrx.sum() == 60 * (65 + 6)


def test_T12_groups_with_data_and_the_label_rows_of_4_8(dry):
    total_groups = sum(a.groups_with_data for a in dry['accs'].values())
    assert total_groups == 818 and sum(a.units_held for a in dry['accs'].values()) == 2029
    rows = dry['label_rows']
    assert [r['words'] for r in rows] == [4960, 6360, 6880, 9000, 9900, 3480]
    assert [r['transform_share'] for r in rows] == [0.025, 0.039, 0.071, 0.0, 0.0, 0.0]
    assert [r['hq'] for r in rows] == [111, 171, 399, 2, 0, 0] and [r['tcx20'] for r in rows] == [14, 79, 90, 1, 2, 0]
    assert {r['label'] for r in rows} == {'speech'}
    rep = dry['rep']
    assert rep['programmes'] == [] and rep['music']['music_qualified'] == {'n': 0, 'm': 0}
    assert rep['music']['label_caveat'].endswith('0 of 0 music windows qualified.')
    assert rep['label_classes']['speech']['windows'] == 6 and rep['label_classes']['speech']['N1'] == dict(rep['total']['N1'])
    assert all(rep['label_classes'][lab]['windows'] == 0 for lab in ('music-TCX-heavy', 'music-HQ-heavy', 'music-mixed', 'too-few-words'))
    assert rep['label_classes']['music-mixed']['N1']['value'] is None


def test_T12_every_key_row_of_the_fixture_gets_its_status_and_first_rx(dry):
    """dryrun_keys.csv names the status, the first-arriving receiver and the completion lag of each of the 552 groups: the taxonomy
    and the merge reproduce them."""
    by = {g.counter: g for w in dry['windows'] for g in dry['blk'].by_window[w.index]}
    groups = dry['res'].groups
    assert len(dry['keyrows']) == 552
    for r in dry['keyrows']:
        c = int(r['counter'])
        assert by[c].status == r['status'], c
        assert groups[c].first_rx == r['first_rx'] and (groups[c].t_complete - groups[c].t_ref) // 1000000 == int(r['complete_lag_ms'])
    assert Counter(r['status'] for r in dry['keyrows']) == {'S1': 506, 'S2': 46}


# ------------------------------------------------------------------------------------------------ an independent reference

def raw_union():
    """{(counter, phase): 716 bytes}: the first copy of every key over the two cold-pass transports, read straight from the npz files
    (no merge code); a second copy that differs is a conflict and stops the test."""
    out = {}
    for cell in (JL, EDO):
        z = np.load(RX_DIR / cell / 'rx' / 'transport' / 'data_units.npz')
        for c, p, d in zip(z['counters'].astype(np.int64).tolist(), z['phases'].tolist(), z['du']):
            b = bytes(d)
            assert out.setdefault((c, p), b) == b, 'conflict at %s' % ((c, p),)
    return out


def test_T12_independent_reference_from_the_raw_transports(dry):
    """Group and word numbers per window from the raw transports and the fixture keys alone: a group with all three phases is complete,
    and (4.8, 2.8) every complete group of this pair completes at t_ref, so it is in time; S1 and S2 follow the fixture's accepted
    column, S5 is a group with one or two phases, nothing else has data. Words by the mode bytes at MODE_POSITIONS and the plain
    class boundaries; margin8 against 5.0 on float32."""
    union = raw_union()
    keyrows = {int(r['counter']): r for r in dry['keyrows']}
    assert {r['complete_lag_ms'] for r in keyrows.values()} == {'0'}
    phases = {}
    for (c, p) in union:
        phases.setdefault(c, set()).add(p)
    for w, row in zip(dry['windows'], dry['rep']['windows']):
        cs = S.window_counters_naive(w.index)
        statuses, mats, e8s, strata, kinds, rescues = [], [], [], [], [], []
        units_held = 0
        label_units = []
        for c in cs:
            ph = sorted(phases.get(c, ()))
            us = [union[(c, p)] for p in ph]
            units_held += len(us)
            label_units += us
            if len(ph) == 3:
                assert c in keyrows                                  # every complete group has a key row
                k = keyrows[c]
                acc = k['accepted'] == '1'
                statuses.append('S1' if acc else 'S2')
                strata.append(('m8hi' if np.float32(float(k['margin8'])) >= np.float32(5.0) else 'm8lo') if acc else None)
                kinds.append(None if acc else ('audit_fail' if k['choice'] == '-1' else 'margin_fail'))
                rescues.append(int(k['rescue']))
                mats.append(S.naive_matrix(us))
                e8s.append(S.naive_e8f7(us))
            else:
                assert c not in keyrows
                statuses.append('S5' if ph else 'S6')              # S6 and S7 together: nothing held
                strata.append(None), kinds.append(None), rescues.append(0), e8s.append(0)
                mats.append(S.naive_matrix(us) if us else [[0] * 4] * 4)
        tal, other = S.naive_tallies(statuses, mats, e8s, strata, kinds, rescues)
        got = row['words']
        for name in tal:
            assert got[name] == tal[name], (row['start_utc'], name)
        assert got['other_e8_f7'] == other == 0
        cnt = Counter(statuses)
        assert (row['S']['S1'], row['S']['S2'], row['S']['S5']) == (cnt['S1'], cnt['S2'], cnt['S5'])
        assert row['S']['S6'] + row['S']['S7'] == cnt['S6'] and row['S']['S3'] == row['S']['S4'] == 0
        assert row['S1_m8hi'] == sum(1 for s in strata if s == 'm8hi') and row['S1_m8lo'] == sum(1 for s in strata if s == 'm8lo')
        assert row['S2_audit_fail'] == kinds.count('audit_fail') and row['S2_margin_fail'] == kinds.count('margin_fail')
        assert (row['N1_unit']['num'], row['N1_unit']['den']) == (units_held, 750)
        mat = S.naive_matrix(label_units) if label_units else [[0] * 4] * 4
        cls = [sum(mat[r][k] for r in range(4)) for k in range(4)]
        lab = next(r for r in dry['label_rows'] if r['start_epoch'] * 1000 == w.start_ms)
        assert [lab['acelp'], lab['hq'], lab['tcx20'], lab['other']] == cls and lab['words'] == sum(cls)


# ------------------------------------------------------------------------------------------------ the groups file on real data

def test_T12_groups_csv_of_the_dry_run_reads_back_and_agrees_with_the_keys_and_units_files(dry, tmp_path):
    res = dry['res']
    rows = cv.group_rows(dry['blk'], res.groups, dry['facts'], {})
    text = grp.groups_csv_text(rows)
    assert len(rows) == 1500 and text.isascii() and '\r' not in text
    path = tmp_path / 'groups_6140.csv'
    path.write_text(text, encoding='ascii', newline='')
    table = grp.read_groups_csv(path, required=('mixed_rx',))
    recs = []
    for r in dry['keyrows']:
        c = int(r['counter'])
        f = dry['facts'][c]
        recs.append(keymod.GroupKey(counter=c, ks=bytes.fromhex(r['ks_hex']), accepted=f.accepted, choice=f.choice,
                                    alt_choice=f.alt_choice, rescue=f.rescue, margin5=f.margin5, margin8=f.margin8,
                                    margin5_f64=float(f.margin5), prov=f.prov, prev_used=bool(f.prev_used),
                                    t_complete_ns=res.groups[c].t_complete, flags=(), ncands=0))
    keys_path, units_path = tmp_path / 'keys_6140.npz', tmp_path / 'units_6140.npz'
    keymod.write_keys_npz(keys_path, recs)
    unitsmod.write_units_npz(units_path, [(c, p, g.du_in.get(p), bool(g.in_time >> p & 1)) for c, g in res.groups.items()
                                          for p in range(3) if g.copies[p]])
    assert all(v == [] for v in interface.keys_groups_mismatches(keymod.read_keys_npz(keys_path), table).values())
    assert all(v == [] for v in interface.units_groups_mismatches(unitsmod.read_units_npz(units_path), table).values())
    st = Counter(r['status'] for r in table.rows)
    assert st == {'S1': 506, 'S2': 46, 'S5': 266, 'S6': 530, 'S7': 152}
    assert table.mixed_receiver() == 1
    assert all((r['covered'] == '0') == (r['status'] == 'S7') for r in table.rows if r['status'] in ('S6', 'S7'))


def test_T12_the_groups_rows_written_equal_the_fixture_keys_and_the_raw_transports_column_by_column(dry, tmp_path):
    """The csv rows that group_rows writes (read back from the file), not the merge objects: the key columns of the 552 keyed groups equal
    dryrun_keys.csv as text (status, prev_used, prov, margins in the repr spelling, choice, alt_choice, accepted, rescue, first_rx, and
    t_complete - t_ref = the fixture's completion lag); held, copies and tiers of all 1500 rows equal what the two raw transports hold
    (every unit of this pair is tier A2); admitted is held when phase 2 is held and 0 otherwise (no group of this pair is late)."""
    rows = cv.group_rows(dry['blk'], dry['res'].groups, dry['facts'], {})
    path = tmp_path / 'groups_6140.csv'
    path.write_text(grp.groups_csv_text(rows), encoding='ascii', newline='')
    table = grp.read_groups_csv(path, required=('mixed_rx',))
    by = table.by_counter()
    per_cell = []
    for cell in (JL, EDO):
        z = np.load(RX_DIR / cell / 'rx' / 'transport' / 'data_units.npz')
        per_cell.append(set(zip(z['counters'].astype(np.int64).tolist(), z['phases'].tolist())))
    assert len(by) == 1500
    for c, r in by.items():
        held_phases = [p for p in range(3) if any((c, p) in cell for cell in per_cell)]
        held = sum(1 << p for p in held_phases)
        assert r['held'] == str(held), c
        assert r['copies'] == ':'.join(str(sum((c, p) in cell for cell in per_cell)) for p in range(3)), c
        assert r['tiers'] == ''.join('A2' if p in held_phases else '-' for p in range(3)), c
        assert r['admitted'] == str(held if 2 in held_phases else 0), c
        assert (r['t_ref_ns'] != '') == (2 in held_phases) and (r['first_rx'] != '') == (2 in held_phases), c
        assert (r['t_complete_ns'] != '') == (held == 7), c
    keyed = 0
    for k in dry['keyrows']:
        r = by[int(k['counter'])]
        keyed += 1
        assert r['status'] == k['status'] and r['first_rx'] == k['first_rx'] and r['prov'] == k['prov'], k['counter']
        assert (r['prev_used'], r['choice'], r['alt_choice'], r['accepted'], r['rescue']) == (
            k['prev_used'], k['choice'], k['alt_choice'], k['accepted'], k['rescue']), k['counter']
        assert (r['margin5'], r['margin8']) == (k['margin5'], k['margin8']), k['counter']
        assert (int(r['t_complete_ns']) - int(r['t_ref_ns'])) // 1000000 == int(k['complete_lag_ms']), k['counter']
        assert r['late_accepted'] == '' and r['admitted'] == r['held'] == '7'
    assert keyed == 552 and Counter(r['first_rx'] for r in by.values()) == Counter(
        {'jl1edu': sum(r['first_rx'] == 'jl1edu' for r in by.values()), 'edo': sum(r['first_rx'] == 'edo' for r in by.values()), '': sum(r['first_rx'] == '' for r in by.values())})
    assert {r['first_rx'] for r in by.values()} == {'jl1edu', 'edo', ''}
    assert {r['tiers'] for r in by.values() if r['status'] in ('S1', 'S2')} == {'A2A2A2'}


def test_T12_the_coverage_json_of_the_dry_run_is_deterministic(dry):
    text = cv.coverage_json_text(dry['rep'])
    assert text == cv.coverage_json_text(json.loads(text)) and text.endswith('\n') and text.isascii()
    back = json.loads(text)
    assert back['total']['N1']['num'] == 552 and back['total']['N1']['ci95'][0] < 552 / 1500 < back['total']['N1']['ci95'][1]
