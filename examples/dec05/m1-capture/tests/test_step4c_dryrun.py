"""Step 4c, T12 (the end-to-end Dec-4 dry run of ANALYSIS-SPEC 6.9), T14 (check C13, what-if mode) and T17 (file side) on development data.

The dry run goes through the whole replay: the cold-pass transports and receipts of the pair jl1edu 22:00:59 + edo 22:07:57 (6140 kHz,
receipt-linear map K2, tier A2, own Kd, literal cutoff), the real timing pass of Dream under strace, the real solver and the real isolated
TRACED-decoder audit (m1lib.replay.replay_frequency), the real frozen batch run on the merged transport (check C9) and the five Dec-4 cells
replayed separately. Every expected value is read from the committed fixtures (results/spec-evidence/analysis) or computed here from the raw
files by an independent loop; nothing is taken from the replay's own output.

Inputs are checked first against fixture dev_inputs.json (sha256): a missing file skips the part of T12 that needs it and names the file and
what could not be reproduced; a file that differs fails. M1_STEP1_CACHE=<dir> keeps the strace logs of the timing pass and M1_STEP4C_CACHE=<dir>
keeps a memo of the pure solver and audit calls and the batch run of check C9 between runs (a speed-up only: the replay glue and every
comparison run every time; the memo is keyed by the sha256 of the pinned files the two functions run)."""
import csv
import hashlib
import json
import os
import shutil

import numpy as np
import pytest

import step4b_support as T4
import step4c_support as T
from conftest import DEV_CELLS, DREAM, FIXTURES, RECEIPT_DIR, RX_DIR, WAV_DIR
from m1lib import arrival as ar
from m1lib import checks as ck
from m1lib import clock as clk
from m1lib import contract
from m1lib import coverage as cv
from m1lib import dryrun
from m1lib import interface
from m1lib import keys as keymod
from m1lib import replay as rp

pytestmark = pytest.mark.devdata

JL, EDO = dryrun.PAIR
PAIR, FIVE = dryrun.PAIR, dryrun.FIVE
B0, B1 = dryrun.B0_MS, dryrun.B1_MS
# the five comparison cells run from 21:48 to 22:48 UTC: one span that holds every counter any of them has
B0_FIVE = clk.utc_to_ms('2026-12-04T21:45:00Z')
B1_FIVE = clk.utc_to_ms('2026-12-04T22:50:00Z')
SPEC_SHA = hashlib.sha256((T.M1 / 'ANALYSIS-SPEC.md').read_bytes()).hexdigest()
KD_PRIOR_NS = 3720000000                                                  # KD_PRIOR_S = 3.72 of 2.4
S_IDS = ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')


def fx(name):
    return json.loads((FIXTURES / name).read_text())


def read_csv(name):
    with open(FIXTURES / name, newline='') as fh:
        return list(csv.DictReader(fh))


def counter_ms(c):
    """T(c) of 0.2 written out: 1795934381232 + 1200 * (c - 44000000) ms."""
    return 1795934381232 + 1200 * (c - 44000000)


def statuses(res):
    return {g.counter: g.status for w in res.windows for g in res.block.by_window[w.index]}


# ================================================================================================================ fixtures

def test_the_five_stems_are_the_five_development_cells():
    assert tuple(DEV_CELLS) == FIVE and PAIR == FIVE[:2]


@pytest.fixture(scope='session')
def inputs_check():
    """Every input of the five cells against fixture dev_inputs.json (about 1 GB of wav hashed)."""
    return dryrun.check_inputs(FIVE)


@pytest.fixture(scope='session')
def memo():
    m = T.Memo(os.environ.get('M1_STEP4C_CACHE'))
    yield m
    m.save()


@pytest.fixture(scope='session')
def model():
    return keymod.load_model()                                          # checks the pinned sha256 of the model


@pytest.fixture(scope='session')
def timing(request, inputs_check, tmp_path_factory):
    """{stem: {'E', 'msc'}} of the timing pass of every cell the dry run can use (all five when all five inputs are present, else the
    pair); the sha256 of every E is compared with fixture timing_E.csv."""
    T.apply_gate(inputs_check, PAIR)
    if shutil.which('strace') is None:
        pytest.skip('strace is not installed: the timing pass of 6.9 cannot run, T12 is not reproduced')
    if not DREAM.is_file():
        pytest.skip('the Dream binary build/dream-src/dream is missing: the timing pass of 6.9 cannot run, T12 is not reproduced')
    if inputs_check.restricted(FIVE).ok:
        got = request.getfixturevalue('dev_timing')                       # the conftest fixture: one timing pass for all the step tests
    else:
        root = tmp_path_factory.mktemp('timing')
        got = {}
        for stem in PAIR:
            td = root / stem
            wav = os.path.realpath(WAV_DIR / ('%s.wav' % stem))
            status = ar.run_timing_pass(str(T.REPO), wav, str(RX_DIR / stem / 'rx'), str(td), 900)
            assert status['status'] == 'ok', status
            got[stem] = dict(E=ar.parse_strace_file(str(td / 'strace.log'), wav, os.path.realpath(td / 'msc.bin')), msc=td / 'msc.bin')
    want = {r['cell']: r['E_int64_le_sha256'] for r in read_csv('timing_E.csv')}
    for stem, v in got.items():
        assert ar.e_sha256(v['E']) == want[stem], 'E of %s differs from fixture timing_E.csv' % stem
    return got


def arrivals_of(stems, timing):
    return dryrun.prepare_arrivals(stems, {s: timing[s]['E'] for s in stems}, {s: timing[s]['msc'] for s in stems})


@pytest.fixture(scope='session')
def pair_arrivals(inputs_check, timing):
    T.apply_gate(inputs_check, PAIR)
    return arrivals_of(PAIR, timing)


@pytest.fixture(scope='session')
def five_arrivals(inputs_check, timing):
    T.apply_gate(inputs_check, FIVE)
    return arrivals_of(FIVE, timing)


def run_replay(sources, coverage, model, memo, b0, b1):
    return rp.replay_frequency(sources, b0, b1, coverage, frequency_khz=6140, model=model, solver=T.MemoSolver(memo),
                               role0_flags=T.MemoAudit(memo))


@pytest.fixture(scope='session')
def pair(pair_arrivals, model, memo):
    """The replay of the dry run: the real solver and audit (behind the memo)."""
    return run_replay(pair_arrivals.sources(PAIR), pair_arrivals.coverage(PAIR), model, memo, B0, B1)


@pytest.fixture(scope='session')
def singles(five_arrivals, model, memo):
    """The five Dec-4 cells replayed separately with the literal cutoff: {stem: ReplayResult}."""
    return {s: run_replay(five_arrivals.sources([s]), five_arrivals.coverage([s]), model, memo, B0_FIVE, B1_FIVE) for s in FIVE}


# ================================================================================================================ T12: the inputs

def test_T12_the_inputs_equal_fixture_dev_inputs_json_for_every_file(inputs_check):
    T.apply_gate(inputs_check, FIVE)
    assert inputs_check.ok and inputs_check.checked == 25 and not inputs_check.missing and not inputs_check.mismatched
    assert not inputs_check.unlisted and inputs_check.not_reproduced() == {}


# ================================================================================================================ T12: arrival, Kd, 2.9 and 3.5

def test_T12_the_Kd_medians_equal_the_fixture_to_the_nanosecond_and_the_spec_text_to_1_ms(pair_arrivals):
    kd = {r['cell']: r for r in read_csv('kd_cells.csv')}
    a = pair_arrivals.arrivals
    assert a[JL].kd_ns == fx('worked_examples.json')['Kd_ns'] == 3690938743
    for stem in PAIR:
        assert a[stem].kd_flags == [] and a[stem].e_valid is True and a[stem].own_kd_ns == a[stem].kd_ns
        assert round(a[stem].kd_ns / 1e9, 6) == float(kd[stem]['Kd_median_s'])
    assert round(a[JL].kd_ns / 1e9, 3) == 3.691 and round(a[EDO].kd_ns / 1e9, 3) == 3.718                  # 2.4 of the spec text
    assert [a[s].n_e_units for s in PAIR] == [int(kd[s]['units_with_E']) for s in PAIR] == [920, 1313]
    assert [a[s].n_outlier for s in PAIR] == [0, 0] and [a[s].n_multi_record for s in PAIR] == [0, 0]


def test_T12_the_arrivals_of_2_9_equal_worked_examples_to_the_nanosecond(pair_arrivals, pair):
    ex = fx('worked_examples.json')['example_2_9']
    c = ex['counter']
    assert c == 44406093
    arr = pair_arrivals.arrivals[JL]
    prep = pair_arrivals.preps[JL]
    receipt = json.loads((RECEIPT_DIR / ('%s.wav.json' % JL)).read_text())
    (fs, fns), (ls_, lns) = receipt['first_timestamp_sample_and_unix_ns'], receipt['last_timestamp_sample_and_unix_ns']
    assert [fs, fns] == ex['receipt_first'] and [ls_, lns] == ex['receipt_last'] and receipt['sample_pairs'] == ex['sample_pairs']
    first_counters, first_phases, E = prep.cell.counters[prep.rows], prep.cell.phases[prep.rows], prep.cell.E
    for p in range(3):
        i = int(np.flatnonzero((first_counters == c) & (first_phases == p))[0])
        rec = int(prep.records.rec[i])
        assert rec == ex['rec'][p] and int(E[rec]) == ex['E_at_rec'][p]
        # the receipt-linear map written out again: M(s) = first_ns + (s - first_s) * (last_ns - first_ns) // (last_s - first_s)
        assert fns + ((int(E[rec]) - fs) * (lns - fns)) // (ls_ - fs) == ex['arrival_ns'][p]
        j = int(np.flatnonzero((arr.counters == c) & (arr.phases == p))[0])
        assert int(arr.t_a[j]) == ex['arrival_ns'][p] and int(arr.tier[j]) == 2                              # tier A2
        assert round((int(arr.t_a[j]) - (counter_ms(c) + 400 * p) * 1000000) / 1e9, 9) == ex['offset_from_T_plus_0p4p_s'][p]
    g = pair.merge.groups[c]
    assert (g.t_ref, g.cutoff, g.t_complete) == (ex['t_ref_ns'], ex['cutoff_ns'], ex['t_complete_ns'])
    assert g.t_ref == ex['arrival_ns'][2] and g.cutoff == g.t_ref + 4000 * 1000000 and g.complete_in is ex['complete_in'] is True
    assert list(g.tier_first) == ex['tiers'] == ['A2', 'A2', 'A2'] and g.first_rx == 'jl1edu'
    assert counter_ms(c) == ex['T_ms'] and (ex['T_ms'] // 300000) * 300000 == ex['window_start_ms']


def test_T12_the_hint_example_of_3_5_arrivals_gap_pass1_key_and_both_margins(pair_arrivals, pair, model, memo):
    ex = fx('worked_examples.json')['example_3_5_hint_changes_accept']
    prev, cur = ex['prev'], ex['cur']
    groups = pair.merge.groups
    arr = pair_arrivals.arrivals[JL]
    for want in (prev, cur):
        c = want['counter']
        g = groups[c]
        got = [int(arr.t_a[np.flatnonzero((arr.counters == c) & (arr.phases == p))[0]]) for p in range(3)]
        assert got == want['arrival_ns'] and (g.t_ref, g.t_complete, g.cutoff) == (want['t_ref_ns'], want['t_complete_ns'], want['cutoff_ns'])
        assert list(g.tier_first) == want['tiers'] and counter_ms(c) == want['T_ms']
        assert [round((got[p] - (want['T_ms'] + 400 * p) * 1000000) / 1e9, 9) for p in range(3)] == want['offset_from_T_plus_0p4p_s']
    c, c1 = cur['counter'], prev['counter']
    assert c1 == c - 1
    assert groups[c].t_complete - groups[c1].t_complete == ex['gap_ns'] == 1199999280
    assert ex['gap_ns'] >= ex['S1_ns'] == 150000000                                                      # the hint is ready (equality admits)
    ctx = pair.contexts[c]
    assert ctx.used and ctx.reason == 'ready' and ctx.prev_counter == c1 and ctx.prev_unit == ex['prev_unit'] == 48372
    # pass-1 of c - 1 (no context): the key the spec prints; prev_unit is the last unit of phase 2 under it (the definition of 3.5)
    solver = T.MemoSolver(memo)
    ones = np.ones(3, bool)
    tails_prev = np.ascontiguousarray(groups[c1].du3_in()[:, 698:714])
    r1 = solver(tails_prev, model, present=ones, alternatives=6)
    assert bytes(r1['ks']).hex() == ex['prev_pass1_ks']
    gtk = keymod.frozen_module()
    assert int(gtk.units_of(tails_prev ^ np.asarray(r1['ks'], np.uint8))[2, gtk.NUNITS - 1]) == 48372
    with_hint = pair.keys[c]
    assert (with_hint.accepted, with_hint.choice) == (ex['with_hint']['accepted'], ex['with_hint']['choice'])
    assert contract.margin_text(with_hint.margin5) == ex['with_hint']['margin5'] == '5.346545219421387'
    assert contract.margin_text(with_hint.margin8) == ex['with_hint']['margin8']
    # the same group solved without the hint: the margin the spec prints, and NOT accepted
    audit = T.MemoAudit(memo)
    tails = np.ascontiguousarray(groups[c].du3_in()[:, 698:714])
    without = keymod.decide_group(solver(tails, model, present=ones, alternatives=6, prev_unit=None), groups[c].du3_in(), role0_flags=audit,
                                  prev_used=False, counter=c)
    assert (without.accepted, without.choice) == (ex['without_hint']['accepted'], ex['without_hint']['choice']) == (False, 0)
    assert contract.margin_text(without.margin5) == ex['without_hint']['margin5'] == '4.134799003601074'
    assert contract.margin_text(without.margin8) == ex['without_hint']['margin8']
    # the neutral pair: the margin is the same with and without the hint, accepted either way
    nu = fx('worked_examples.json')['example_3_5_neutral']
    n = nu['counter']
    assert pair.contexts[n].prev_unit == nu['prev_unit'] == 48059 and pair.contexts[n].prev_counter == nu['prev_counter'] == n - 1
    assert contract.margin_text(pair.keys[n].margin5) == nu['with_hint']['margin5'] == '6.708065509796143' and pair.keys[n].accepted
    tails_n = np.ascontiguousarray(groups[n].du3_in()[:, 698:714])
    no_hint = keymod.decide_group(solver(tails_n, model, present=ones, alternatives=6, prev_unit=None), groups[n].du3_in(), role0_flags=audit,
                                  prev_used=False, counter=n)
    assert contract.margin_text(no_hint.margin5) == nu['without_hint']['margin5'] and no_hint.accepted is nu['without_hint']['accepted'] is True


def test_T12_the_LA_alternative_example_44407245(pair):
    ex = fx('worked_examples.json')['example_LA_alternative_pass']
    k = pair.keys[ex['counter']]
    assert (k.choice, k.alt_choice, k.accepted, bool(k.rescue)) == (ex['choice'], ex['alt_choice'], ex['accepted'], ex['rescue']) == (-1, 3, False, False)
    assert contract.margin_text(k.margin5) == ex['margin5'] == '0.043829113245010376'
    assert k.margin5 < np.float32(5.0)                       # candidate 3 would pass the audit, but its margin is far below 5.0 (no rescue)


# ================================================================================================================ T12: the 552 keys

def test_T12_the_552_keys_choices_margins_and_statuses_equal_dryrun_keys_csv(pair):
    rows = read_csv('dryrun_keys.csv')
    assert list(rows[0]) == ['counter', 'status', 'prev_used', 'prov', 'choice', 'alt_choice', 'accepted', 'rescue', 'margin5', 'margin8',
                             'complete_lag_ms', 'first_rx', 'ks_hex']
    assert len(rows) == 552 and sorted(pair.keys) == [int(r['counter']) for r in rows]
    status = statuses(pair)
    for r in rows:
        c = int(r['counter'])
        k, g = pair.keys[c], pair.merge.groups[c]
        assert status[c] == r['status'], c
        assert str(int(k.prev_used)) == r['prev_used'] and k.prov == r['prov'], c
        assert (str(k.choice), str(k.alt_choice), str(int(k.accepted)), str(int(k.rescue))) == (r['choice'], r['alt_choice'], r['accepted'], r['rescue']), c
        assert repr(float(k.margin5)) == r['margin5'] and repr(float(k.margin8)) == r['margin8'], c       # the text spelling of 6.2
        assert (g.t_complete - g.t_ref) // 1000000 == int(r['complete_lag_ms']) and g.first_rx == r['first_rx'], c
        assert bytes(k.ks).hex() == r['ks_hex'], c
    assert sum(r['accepted'] == '1' for r in rows) == 506 and sum(r['choice'] == '-1' for r in rows) == 4
    assert sum(1 for r in rows if r['choice'] == '0' and r['accepted'] == '0') == 42 and {r['rescue'] for r in rows} == {'0'}
    assert {r['complete_lag_ms'] for r in rows} == {'0'}


def test_T12_506_accepted_of_552_136_without_prev_context_no_late_group_one_mixed_receiver(pair):
    s = pair.summary()
    assert (s['complete_in'], s['keyed'], s['accepted']) == (552, 552, 506) and s['complete_any'] == 552
    assert s['no_prev_context'] == 136 and s['prev_used'] == 416
    assert s['context_reasons'] == {'absent': 47, 'partial': 89, 'ready': 416}          # none because c - 1 was not ready, none late
    assert s['late'] == 0 and s['late_keyed'] == 0 and pair.late_keys == {} and pair.late_accepted == {}
    assert s['mixed_rx'] == 1 and s['outside_complete_in'] == 0 and s['units_outside_block'] == 0
    assert s['conflicts_in'] == 0 and s['conflicts_any'] == 0 and len(pair.latencies_s) == 552
    assert pair.order == sorted((c for c, g in pair.merge.groups.items() if g.complete_in), key=lambda c: (pair.merge.groups[c].t_complete, c))
    # 3.6: choice 0 in 548 groups, -1 in 4, no accepted group with choice != 0, rescue 0 in all 552, one alt_choice >= 1 (44407245: 3)
    ks = list(pair.keys.values())
    assert sum(k.choice == 0 for k in ks) == 548 and sum(k.choice == -1 for k in ks) == 4 and sum(k.rescue for k in ks) == 0
    assert all(k.choice == 0 for k in ks if k.accepted) and [(k.counter, k.alt_choice) for k in ks if k.alt_choice >= 1] == [(44407245, 3)]
    assert keymod.choice_hist([k.choice for k in ks], [k.alt_choice for k in ks]) == [548, 0, 0, 1, 0, 0, 3]
    assert ck.float64_accept_changes(ks) == 0


# ================================================================================================================ T12: tables, words, drift

def test_T12_the_status_table_and_the_word_tables_equal_the_fixtures_byte_for_byte(pair):
    doc = rp.coverage_document(pair, valid=True, reasons=[], spec_sha256=SPEC_SHA)
    got = cv.status_table_csv(doc['windows'], doc['total'])
    assert got == (FIXTURES / 'dryrun_table_4_8.csv').read_text()
    assert got.splitlines()[-1] == 'total,all,506,46,0,0,266,530,152,495,495,0,4,42,0,249,341,1,552,1500,506,552,0,506'
    tables = cv.words_tables(pair.windows, pair.accounts, pair.label_rows)
    assert contract.dumps_json(tables) == (FIXTURES / 'dryrun_words.json').read_text()
    t = doc['total']
    assert t['S'] == {'S1': 506, 'S2': 46, 'S3': 0, 'S4': 0, 'S5': 266, 'S6': 530, 'S7': 152}
    assert (t['S1_m8'], t['S1_m8hi'], t['S1_idle'], t['S1_m8lo']) == (495, 495, 0, 11)
    assert (t['S2_audit_fail'], t['S2_margin_fail'], t['rescue'], t['mixed_receiver']) == (4, 42, 0, 1)
    assert {s: v['num'] for s, v in t['N1_site'].items()} == {'jl1edu': 249, 'edo': 341}
    assert (t['N1']['num'], t['N1']['den'], t['N2']['num'], t['N2']['den']) == (552, 1500, 506, 552)
    w = t['words']
    assert w['Wrx'] == [32376, 622, 122, 0] and w['Wkeyed'] == [29691, 547, 122, 0] and (w['E3'], w['E3_8']) == (32, 32)
    assert pair.block.outside == [] and pair.block.anomalies == {}


def test_T12_the_drift_histograms_equal_dryrun_drift_reference(pair):
    ref = fx('dryrun_drift_reference.json')
    rep = rp.drift_document(pair, valid=True, reasons=[])
    assert rep['bins'] == ref['bin_edges'] and rep['ref']['REF_HIST5'] == ref['block']['hist5']
    for key, want in ref['block'].items():
        assert rep['block'][key] == want, key
    by_start = {w['start_utc']: w for w in rep['windows']}
    assert sorted(by_start) == sorted(ref['windows']) and len(by_start) == 6
    for start, want in ref['windows'].items():
        for key, value in want.items():
            assert by_start[start][key] == value, (start, key)
    for key, value in ref['labels']['speech'].items():
        assert rep['label_classes']['speech'][key] == value, key
    # independent: bin the margins of the replay's keys with the naive edge loop
    m5 = [T4.f32(k.margin5) for k in pair.keys.values()]
    m8 = [T4.f32(k.margin8) for k in pair.keys.values()]
    assert [sum(1 for m in m5 if T4.naive_bin(m) == b) for b in range(14)] == rep['block']['hist5'] == ref['block']['hist5']
    assert [sum(1 for m in m8 if T4.naive_bin(m) == b) for b in range(14)] == rep['block']['hist8'] == ref['block']['hist8']
    assert rep['block']['share20'] == sum(1 for m in m8 if m >= 20) and rep['flags'] == []
    assert rep['block']['n'] == sum(w['n'] for w in rep['windows']) == 552 and rep['block']['accepted'] == 506
    json.dumps(rep, allow_nan=False)


# ================================================================================================================ T12 + T17: the files of the dry run

def report_of(outputs):
    return {'spec_sha256': SPEC_SHA, 'constants': {'T_REF_MS': 1795934381232, 'C_REF': 44000000, 'W_MS': 300000, 'D_MS': 4000,
                                                   'LAMBDA_MS': 0, 'ACCEPT_MARGIN': 5.0},
            'pins': {}, 'canary': {'ok': True},
            'frequencies': {'6140': {'valid': True, 'reasons': [], 'partial': False, 'stage': 'done', 'outputs': dict(outputs),
                                     'checks': {}, 'totals': {}}}}


@pytest.fixture(scope='module')
def dry_files(pair, tmp_path_factory):
    out = tmp_path_factory.mktemp('dryrun_files')
    outputs = rp.write_outputs(pair, out, sidecar_cells=dryrun.sidecar_cells(PAIR), manifest_commit=None, spec_sha256=SPEC_SHA)
    return out, outputs


def test_T17_the_dry_run_writes_the_files_of_6_2_and_the_dtypes_are_the_spec_dtypes(dry_files):
    out, outputs = dry_files
    names = ['coverage_6140.json', 'drift_6140.json', 'groups_6140.csv', 'keys_6140.npz', 'labels_6140.json', 'units_6140.json', 'units_6140.npz']
    assert sorted(outputs) == names and sorted(p.name for p in out.iterdir()) == names
    for name, sha in outputs.items():
        assert contract.sha256_file(out / name) == sha
    with np.load(out / 'keys_6140.npz') as z:
        assert z.files == [n for n, _ in contract.KEYS_FIELDS]
        for n, dt in contract.KEYS_FIELDS:
            assert z[n].dtype == np.dtype(dt), n
        assert z['ks'].shape == (552, 16) and z['counters'].shape == (552,)
    with np.load(out / 'units_6140.npz') as z:
        assert z.files == [n for n, _ in contract.UNITS_FIELDS]
        for n, dt in contract.UNITS_FIELDS:
            assert z[n].dtype == np.dtype(dt), n
    for name in ('labels_6140.json', 'coverage_6140.json', 'drift_6140.json', 'units_6140.json'):
        text = (out / name).read_bytes().decode('ascii')
        assert text.endswith('\n') and '\t' not in text and json.dumps(json.loads(text), sort_keys=True, indent=1) + '\n' == text
    head = (out / 'groups_6140.csv').read_text().splitlines()[0]
    assert head.split(',') == list(contract.GROUPS_COLUMNS) and head.endswith(',mixed_rx')


def test_T12_the_files_are_read_back_and_agree_with_dryrun_keys_csv(pair, dry_files):
    out, outputs = dry_files
    block = interface.read_frequency_block(out, 6140, report_of(outputs))
    assert len(block.accepted_counters) == 506 and block.mixed_rx_counters == sorted(c for c, g in pair.merge.groups.items() if g.mixed_rx)
    assert len(block.mixed_rx_counters) == 1 and block.anomalies == {}
    assert all(v == [] for v in interface.keys_groups_mismatches(block.keys, block.groups).values())
    assert all(v == [] for v in interface.units_groups_mismatches(block.units, block.groups).values())
    rows = read_csv('dryrun_keys.csv')
    grows = block.groups.by_counter()
    k = block.keys
    assert k.counters.tolist() == [int(r['counter']) for r in rows]
    for i, r in enumerate(rows):
        g = grows[int(r['counter'])]
        # the text of the groups file equals the text of the fixture: repr(float(float32)) of the margins, empty field for none
        assert (g['margin5'], g['margin8'], g['prov'], g['status'], g['choice'], g['alt_choice'], g['rescue'], g['prev_used'], g['first_rx'],
                g['accepted']) == (r['margin5'], r['margin8'], r['prov'], r['status'], r['choice'], r['alt_choice'], r['rescue'], r['prev_used'],
                                   r['first_rx'], r['accepted'])
        assert bytes(k.ks[i]).hex() == r['ks_hex'] and str(int(k.accepted[i])) == r['accepted']
        assert repr(float(k.margin5_f32[i])) == r['margin5'] and repr(float(k.margin8_f32[i])) == r['margin8']
        assert (int(k.choice[i]), int(k.alt_choice[i]), int(k.rescue[i])) == (int(r['choice']), int(r['alt_choice']), 0)
    assert len(grows) == 1500 and {g['window_ms'] for g in grows.values()} == {str(B0 + 300000 * i) for i in range(6)}
    assert {g['edge'] for g in grows.values()} == {'0'} and sum(1 for g in grows.values() if g['status'] == 'S7') == 152


def test_T17_the_units_file_of_the_dry_run_has_the_rows_of_6_2_and_the_sidecar_names_the_inputs(pair, dry_files):
    out, outputs = dry_files
    block = interface.read_frequency_block(out, 6140, report_of(outputs))
    u = block.units
    # one row per (counter, phase) with at least one copy in any source, ascending; held rows are the admitted ones
    want = sorted((c, p) for c, g in pair.merge.groups.items() for p in range(3) if g.copies[p] > 0)
    assert list(zip(u.counters.tolist(), u.phases.tolist())) == want
    # 2029 rows = the units_held of dryrun_words.json (merged_any); the held flag of a row is the admitted bit (6.2): a group with no phase-2
    # copy has no t_ref, nothing of it is admitted and its units are rows with held false
    assert len(u.counters) == 2029 == sum(bin(g.held).count('1') for g in pair.merge.groups.values())
    assert int(u.held.sum()) == sum(bin(g.admitted).count('1') for g in pair.merge.groups.values()) < 2029
    assert {(c, p) for c, p in zip(u.counters[u.held].tolist(), u.phases[u.held].tolist())} == \
        {(c, p) for c, g in pair.merge.groups.items() for p in range(3) if g.admitted >> p & 1}
    assert bool((u.held <= u.in_time).all()) and not u.du[~u.held].any()
    for i in np.flatnonzero(u.held)[:50].tolist():
        g = pair.merge.groups[int(u.counters[i])]
        assert bytes(u.du[i]) == g.du_in[int(u.phases[i])]
    side = block.sidecar
    cells = dryrun.load_dev_inputs()
    assert side['manifest_commit'] is None and side['spec_sha256'] == SPEC_SHA and side['frequency_khz'] == 6140
    assert side['cells'] == [{'stem': s, 'wav_sha256': cells[s]['wav_sha256'], 'receipt_sha256': cells[s]['receipt_sha256'],
                              'timing_csv_sha256': None, 'data_units_npz_sha256': cells[s]['data_units_npz_sha256'],
                              'msc_bin_sha256': cells[s]['msc_bin_sha256']} for s in sorted(PAIR)]
    assert side['npz_sha256'] == contract.sha256_file(out / 'units_6140.npz') == outputs['units_6140.npz']


def test_T12_the_files_of_the_dry_run_are_deterministic(pair, dry_files, tmp_path):
    out, outputs = dry_files
    again = rp.write_outputs(pair, tmp_path, sidecar_cells=dryrun.sidecar_cells(PAIR), manifest_commit=None, spec_sha256=SPEC_SHA)
    assert again == outputs
    for name in outputs:
        assert (tmp_path / name).read_bytes() == (out / name).read_bytes()


# ================================================================================================================ T12: the batch comparison (check C9)

# The merged batch run of the fixture is the stored run of the frozen scripts on the GroupStore merge of the two cells: scripts/merge_transports.py
# -> work/store-wiring/pair-offline-merge, scripts/keyed_listen.py -> work/store-wiring/pair-offline-keyed/keys.npz. The frozen solve_and_audit is
# numerically sensitive to the numpy/scipy version (the spec pins 1.26.4 and 1.13.1, R8): a fresh run reproduces the stored file bit for bit
# under the pinned versions only (test_T12_a_fresh_run_of_the_frozen_batch_equals_the_stored_run_bit_for_bit).
STORE_DIR = T.REPO / 'work' / 'store-wiring'
PINNED_NUMPY, PINNED_SCIPY = '1.26.4', '1.13.1'


@pytest.fixture(scope='session')
def stored_pair_batch(inputs_check, pair):
    """The arrays of the stored merged batch run, after checking that it ran on exactly the transport the replay merges (counters, present
    and every byte of du)."""
    T.apply_gate(inputs_check, PAIR)
    merge_dir, keys_path = STORE_DIR / 'pair-offline-merge', STORE_DIR / 'pair-offline-keyed' / 'keys.npz'
    for path in (merge_dir / 'data_units.npz', keys_path):
        if not path.is_file():
            pytest.skip('stored merged batch run missing (%s): the exact comparison with the merged batch run of 3.10 is not reproduced' % path)
    import keyed_listen
    c_gs, du_gs, p_gs = keyed_listen.load_transport(merge_dir)
    counters, du, present = ck.merged_transport(pair.merge)
    assert np.array_equal(counters, c_gs) and np.array_equal(present, p_gs) and np.array_equal(du, du_gs), \
        'the replay merges another transport than the one the stored batch run decoded'
    with np.load(keys_path) as z:
        return {k: z[k] for k in z.files}


@pytest.fixture(scope='session')
def c9_stored(pair, stored_pair_batch):
    """Check C9 of the replay against the stored merged batch run."""
    return ck.c9(pair.merge, pair.key_records(), lambda counters, du, present: dict(stored_pair_batch))


def test_T12_the_merged_batch_run_gives_the_same_accept_set_506_of_552_and_the_key_differences_of_3_10(pair, c9_stored, stored_pair_batch):
    res, batch = c9_stored, stored_pair_batch
    ref = fx('merged_pair_comparison_3_10.json')['merged_pair']
    assert res['batch_groups'] == ref['batch_groups'] == 818 and res['batch_complete'] == ref['batch_complete'] == 552
    assert res['batch_accepted'] == ref['batch_accepted'] == 506 and res['replay_accepted'] == ref['replay_accepted'] == 506
    assert res['replay_complete_in'] == ref['replay_complete_in'] == 552 and res['both_accepted'] == ref['both_accepted'] == 506
    assert res['accept_set_only_batch'] == res['accept_set_only_replay'] == ref['accept_set_only_batch'] == [] and res['accept_set_differences'] == 0
    assert res['key_differences'] == ref['key_differences'] == [[44406372, [14]], [44406886, [0, 1]], [44407189, [14, 15]]]
    assert (res['ks0_10_identical'], res['ks16_identical']) == (ref['ks0_10_identical'], ref['ks16_identical']) == (505, 503)
    assert res['ks0_10_differences'] == 1 and sum(1 for _c, d in res['key_differences'] if all(i > 10 for i in d)) == 2     # 1 + 2 role-1 only
    assert res['float64_vs_float32_accept_differences'] == ref['float64_vs_float32_accept_differences'] == 0
    assert res['within'] == {'accept_set': True, 'ks0_10': True, 'float64': True} and res['status'] == 'INFO'
    # the batch's own numbers, from its own arrays: 506 accepted, one through an alternative candidate (44406886)
    counters = batch['counters'].astype(np.int64)
    complete = batch['present'].all(axis=1)
    acc = batch['accepted'] & complete
    assert int(acc.sum()) == 506 and int(((batch['choice'] >= 1) & acc).sum()) == ref['batch_accepted_via_alternative'] == 1
    assert counters[(batch['choice'] >= 1) & acc].tolist() == [44406886] and not (batch['accepted'] & ~complete).any()
    equal = sum(1 for i, c in enumerate(counters.tolist()) if complete[i] and abs(float(batch['margin_bytes0_11'][i]) - float(pair.keys[c].margin5)) < 1e-3)
    assert equal == ref['margin_equal_1e3'] == 515
    assert sum(1 for k in pair.keys.values() if not k.prev_used) == ref['groups_without_prev_context'] == 136
    assert sum(1 for k in pair.keys.values() if k.choice == -1) == ref['replay_audit_fail_top'] == 4
    assert sum(1 for k in pair.keys.values() if k.alt_choice >= 1) == ref['replay_alt_pass'] == 1 and ref['replay_rescue'] == 0
    assert keymod.choice_hist([k.choice for k in pair.keys.values()], [k.alt_choice for k in pair.keys.values()]) == ref['replay_offline_choice_hist']
    top = fx('merged_pair_comparison_3_10.json')
    assert top['replay_choice_of_44406886'] == pair.keys[44406886].choice == 0 and top['replay_ks_of_44406886_is_top_candidate'] is True
    assert bytes(pair.keys[44406886].ks) != bytes(batch['ks'][int(np.flatnonzero(counters == 44406886)[0])])   # the batch took the alternative


@pytest.fixture(scope='session')
def fresh_batch(pair, model, tmp_path_factory):
    """A fresh run of the unmodified solve_and_audit on the merged transport (about 130 s unless M1_STEP4C_CACHE holds it)."""
    solver = T.CachedBatchSolver(model, tmp_path_factory.mktemp('c9'), os.environ.get('M1_STEP4C_CACHE'))
    counters, du, present = ck.merged_transport(pair.merge)
    return solver(counters, du, present)


def test_T12_a_fresh_run_of_the_frozen_batch_gives_the_same_accept_set_whatever_the_numpy_version(pair, fresh_batch, stored_pair_batch):
    """The version-independent part of check C9 on a fresh run: the accept set is the replay's, 506 = 506, nothing is accepted from an
    incomplete group and the three thresholds of C9 hold."""
    res = ck.c9(pair.merge, pair.key_records(), lambda counters, du, present: dict(fresh_batch))
    assert res['batch_groups'] == 818 and res['batch_complete'] == 552 and res['batch_accepted'] == 506 and res['both_accepted'] == 506
    assert res['accept_set_only_batch'] == res['accept_set_only_replay'] == [] and res['float64_vs_float32_accept_differences'] == 0
    assert res['within'] == {'accept_set': True, 'ks0_10': True, 'float64': True}
    assert not (fresh_batch['accepted'] & ~fresh_batch['present'].all(axis=1)).any()
    assert np.array_equal(fresh_batch['accepted'], stored_pair_batch['accepted'])
    assert np.array_equal(fresh_batch['counters'], stored_pair_batch['counters']) and np.array_equal(fresh_batch['present'], stored_pair_batch['present'])
    assert [name for name in ('ks', 'accepted', 'choice', 'role0_flags_best', 'margin_bytes0_11', 'margin', 'present', 'provenance')
            if name in fresh_batch and name in stored_pair_batch] == ['ks', 'accepted', 'choice', 'role0_flags_best', 'margin_bytes0_11', 'margin',
                                                                       'present', 'provenance']


def test_T12_a_fresh_run_of_the_frozen_batch_equals_the_stored_run_bit_for_bit(fresh_batch, stored_pair_batch):
    import scipy
    names = ('ks', 'accepted', 'choice', 'role0_flags_best', 'margin_bytes0_11', 'margin', 'present', 'provenance', 'candidate_mask')
    differing = {n: int((fresh_batch[n] != stored_pair_batch[n]).reshape(len(fresh_batch['counters']), -1).any(axis=1).sum()) for n in names}
    if (np.__version__, scipy.__version__) != (PINNED_NUMPY, PINNED_SCIPY):
        pytest.skip('numpy %s / scipy %s are installed, the spec pins numpy %s / scipy %s (R8): the frozen solve_and_audit is numerically '
                    'version-sensitive, a fresh run differs from the stored merged batch run (rows differing per array: %s); the stored run '
                    'itself was reproduced bit for bit under the pinned versions in a diagnostic run, not by this test'
                    % (np.__version__, scipy.__version__, PINNED_NUMPY, PINNED_SCIPY, differing))
    assert not any(differing.values()) and all(np.array_equal(fresh_batch[n], stored_pair_batch[n]) for n in fresh_batch)


# ================================================================================================================ T12: the five cells replayed separately

def stored_batch(stem):
    """The batch keys.npz as stored under work/reflabel/keyed/<cell> (keyed_listen + solve_and_audit)."""
    with np.load(RX_DIR / stem / 'keys.npz') as z:
        d = {k: z[k] for k in z.files}
    d['counters'] = d['counters'].astype(np.int64)
    d['complete'] = d['present'].all(axis=1)
    return d


def compare_to_batch(stem, result):
    """The per-cell comparison numbers of the fixtures (rule_variants_3_5 complete_per_cell, merged_pair_comparison_3_10 per_cell), by plain
    loops over the stored batch keys and the replay's keys."""
    b = stored_batch(stem)
    idx = {int(c): i for i, c in enumerate(b['counters'].tolist())}
    keys = result.keys
    complete = sorted(int(c) for c in b['counters'][b['complete']].tolist())
    assert complete == sorted(keys), 'the replay keys exactly the complete groups of a single cell'
    out = dict(complete=len(complete), replay_acc=sum(1 for k in keys.values() if k.accepted), batch_acc=0, both=0, both_diff=[],
               both_ks0_10=0, both_ks16=0, margin_equal=0, same_set=0, only_ref=[], only_variant=[],
               batch_acc_incomplete=int((b['accepted'] & ~b['complete']).sum()))
    for c in complete:
        i, k = idx[c], keys[c]
        b_acc = bool(b['accepted'][i])
        out['batch_acc'] += int(b_acc)
        out['same_set'] += int(b_acc == k.accepted)
        out['margin_equal'] += int(abs(float(b['margin_bytes0_11'][i]) - float(k.margin5)) < 1e-3)
        if b_acc and not k.accepted:
            out['only_ref'].append(c)
        if k.accepted and not b_acc:
            out['only_variant'].append(c)
        if b_acc and k.accepted:
            out['both'] += 1
            kb, kr = bytes(b['ks'][i]), bytes(k.ks)
            diff = [j for j in range(16) if kb[j] != kr[j]]
            out['both_ks16'] += int(not diff)
            out['both_ks0_10'] += int(not any(j <= 10 for j in diff))
            if diff:
                out['both_diff'].append([c, diff])
    return out


def test_T12_the_stored_batch_reference_equals_batch_reference_5_3(inputs_check):
    T.apply_gate(inputs_check, FIVE)
    ref = fx('batch_reference_5_3.json')['batch_as_stored']
    tot = ref['total']
    allb = {s: stored_batch(s) for s in FIVE}
    for stem in FIVE:
        b, want = allb[stem], ref['per_cell'][stem]
        assert (int((b['accepted'] & b['complete']).sum()), int(b['complete'].sum()), len(b['counters'])) == \
               (want['accepted'], want['complete'], want['groups_in_file']), stem
    assert sum(int((b['accepted'] & b['complete']).sum()) for b in allb.values()) == tot['accepted'] == tot['rate_num'] == 693
    assert sum(int(b['complete'].sum()) for b in allb.values()) == tot['complete'] == tot['rate_den'] == 757
    cat = lambda name: np.concatenate([b[name][b['complete']] for b in allb.values()])          # noqa: E731
    choice, m5, m8, acc = cat('choice'), cat('margin_bytes0_11'), cat('margin'), cat('accepted')
    assert [int((choice == j).sum()) for j in range(6)] + [int((choice == -1).sum())] == tot['choice_hist'] == [746, 1, 0, 4, 0, 3, 3]
    assert int((acc & (choice >= 1)).sum()) == tot['accepted_via_alternative'] == 1 and int((choice == -1).sum()) == tot['audit_fail'] == 3
    assert int(((choice >= 0) & ~acc).sum()) == tot['margin_fail'] == 61
    assert [sum(1 for m in m5 if T4.naive_bin(T4.f32(m)) == b) for b in range(14)] == tot['hist_margin_bytes0_11']
    assert [sum(1 for m in m8 if T4.naive_bin(T4.f32(m)) == b) for b in range(14)] == tot['hist_margin_all8']
    assert sum(1 for m in m8 if T4.f32(m) >= 20) == tot['share20_num'] == 190 and tot['idle'] == 0


def test_T12_the_five_cells_replayed_separately_give_693_accepts_of_757_with_the_two_flips(singles):
    rule = fx('rule_variants_3_5.json')
    per_cell_ref = dict(zip(rule['cells'], rule['complete_per_cell']))
    assert rule['cells'] == list(FIVE)
    pair_ref = fx('merged_pair_comparison_3_10.json')
    got = {s: compare_to_batch(s, singles[s]) for s in FIVE}
    for stem in FIVE:
        g, want = got[stem], per_cell_ref[stem]
        for key in ('both', 'both_diff', 'both_ks0_10', 'both_ks16', 'margin_equal', 'same_set', 'only_ref', 'only_variant'):
            assert g[key] == want[key], (stem, key)
        assert g['replay_acc'] == want['accepted'] == want['accepted_fallback'] and want['rescue'] == []
        pc = pair_ref['per_cell'][stem]
        assert (g['batch_acc'], g['replay_acc'], g['both'], g['complete'], g['both_ks0_10'], g['both_ks16'], g['margin_equal'],
                g['batch_acc_incomplete']) == (pc['batch_acc'], pc['replay_acc'], pc['both'], pc['complete'], pc['ks10'], pc['ks16'],
                                               pc['margin_equal'], pc['batch_acc_incomplete']), stem
        ks = list(singles[stem].keys.values())
        assert sum(1 for k in ks if not k.prev_used) == pc['noprev'] and ck.float64_accept_changes(ks) == pc['acc64_diff'] == 0, stem
        s = singles[stem].summary()
        assert s['late'] == 0 and singles[stem].late_keys == {} and singles[stem].outside_complete_in == [] and s['conflicts_any'] == 0
    tot = pair_ref['total']
    assert sum(g['replay_acc'] for g in got.values()) == tot['replay_acc'] == 693 and sum(g['batch_acc'] for g in got.values()) == tot['batch_acc'] == 693
    assert sum(g['both'] for g in got.values()) == tot['both'] == 692 and sum(g['complete'] for g in got.values()) == tot['complete'] == 757
    assert sum(g['both_ks0_10'] for g in got.values()) == tot['ks10'] == 691 and sum(g['both_ks16'] for g in got.values()) == tot['ks16'] == 689
    assert sum(g['margin_equal'] for g in got.values()) == tot['margin_equal'] == 703 == rule['rules']['complete']['margin_equal_1e3']
    # the two flips of 3.10, one each way: replay margin and batch margin
    flips_batch = [[s, c] for s in FIVE for c in got[s]['only_ref']]
    flips_replay = [[s, c] for s in FIVE for c in got[s]['only_variant']]
    assert flips_batch == [r[:2] for r in pair_ref['only_batch']] == [['jl1edu-6140-20261204T222105Z', 44407214]]
    assert flips_replay == [r[:2] for r in pair_ref['only_replay']] == [['edo-6140-20261204T220757Z', 44406761]]
    for stem, c, replay_margin, batch_margin in pair_ref['only_batch'] + pair_ref['only_replay']:
        b = stored_batch(stem)
        assert float(singles[stem].keys[c].margin5) == replay_margin
        assert float(b['margin_bytes0_11'][int(np.flatnonzero(b['counters'] == c)[0])]) == batch_margin
        assert (replay_margin >= 5.0) != (batch_margin >= 5.0)                       # the flip is a margin that crosses 5.0 and nothing else
    assert pair_ref['rescue'] == [] and sum(k.rescue for s in FIVE for k in singles[s].keys.values()) == 0
    assert [[s] + d for s in FIVE for d in got[s]['both_diff']] == pair_ref['key_diffs']
    r = rule['rules']['complete']
    assert (r['accepted'], r['both_accepted'], r['ks0_10_identical'], r['ks16_identical'], r['only_batch'], r['only_variant']) == \
           (693, 692, 691, 689, [44407214], [44406761])
    assert r['key_differences'] == [[44406372, [14]], [44406886, [0, 1]], [44407189, [14, 15]]]
    assert r['accept_set_equal_to_batch_as_stored'] == sum(g['same_set'] for g in got.values()) == 755


def test_T12_the_failure_split_the_alternatives_and_the_histograms_of_the_five_cells(singles):
    ref = fx('batch_reference_5_3.json')['la_single_cell_replay']
    pair_ref = fx('merged_pair_comparison_3_10.json')
    for stem in FIVE:
        ks = list(singles[stem].keys.values())
        want = ref['per_cell'][stem]
        assert (sum(k.accepted for k in ks), sum(k.choice == -1 for k in ks), len(ks), sum(1 for k in ks if k.choice == 0 and not k.accepted),
                sum(1 for k in ks if not k.prev_used), sum(k.rescue for k in ks)) == \
               (want['accepted'], want['audit_fail'], want['complete'], want['margin_fail'], want['no_prev_context'], want['rescue']), stem
    allk = [(s, k) for s in FIVE for k in sorted(singles[s].keys.values(), key=lambda x: x.counter)]
    tot = ref['total']
    assert len(allk) == tot['complete'] == tot['rate_den'] == 757 and sum(k.accepted for _s, k in allk) == tot['accepted'] == tot['rate_num'] == 693
    assert sum(k.choice == -1 for _s, k in allk) == tot['audit_fail_top'] == 9
    assert sum(1 for _s, k in allk if k.choice == -1 and k.alt_choice >= 1) == tot['alt_pass_top_fail'] == 5 and tot['rescue'] == 0
    assert sum(1 for _s, k in allk if k.choice == 0 and not k.accepted) == tot['margin_fail'] == 55 and tot['idle'] == 0
    assert keymod.choice_hist([k.choice for _s, k in allk], [k.alt_choice for _s, k in allk]) == tot['choice_hist_offline'] == \
           pair_ref['offline_choice_hist'] == [748, 0, 0, 2, 0, 3, 4]
    assert [[s, k.counter, float(k.margin5), k.alt_choice] for s, k in allk if k.choice == -1 and k.alt_choice >= 1] == pair_ref['alt_pass']
    h5 = [sum(1 for _s, k in allk if T4.naive_bin(T4.f32(k.margin5)) == b) for b in range(14)]
    h8 = [sum(1 for _s, k in allk if T4.naive_bin(T4.f32(k.margin8)) == b) for b in range(14)]
    assert h5 == tot['hist_margin_bytes0_11'] and h8 == tot['hist_margin_all8']
    assert sum(1 for _s, k in allk if T4.f32(k.margin8) >= 20) == tot['share20_num'] == 177
    assert all(singles[s].late_keys == {} for s in FIVE)


# ================================================================================================================ T14: check C13 what-if mode

def model_arrivals(src, kd_ns):
    """t_m = (T(c) + 400 p) * 10^6 + Kd, written out from 0.2 and 2.5 with python ints."""
    return [(counter_ms(int(c)) + 400 * int(p)) * 1000000 + kd_ns for c, p in zip(src.counters.tolist(), src.phases.tolist())]


@pytest.fixture(scope='session')
def whatif(pair_arrivals, model, memo):
    """The what-if replays of check C13: every arrival replaced by its counter-clock model value (tier A3), with each cell's own Kd and with
    KD_PRIOR_S for both cells, each through the whole replay; the recorded span of the cells gets the same Kd (the covered test of 2.7)."""
    out = {}
    base = pair_arrivals.sources(PAIR)
    for name in ('own', 'prior'):
        srcs = ck.a3_whatif_sources(base, name)
        cells = [clk.CoverageCell(s.stem, pair_arrivals.clocks[s.stem].spans(), s.kd_ns if name == 'own' else KD_PRIOR_NS) for s in srcs]
        out[name] = (srcs, run_replay(srcs, cells, model, memo, B0, B1))
    return out


def test_T14_the_what_if_arrivals_are_the_counter_clock_model_values_and_within_0_1_s_of_the_E_placed_ones(pair_arrivals, whatif):
    base = pair_arrivals.sources(PAIR)
    assert ck.KD_PRIOR_NS == KD_PRIOR_NS
    for name in ('own', 'prior'):
        srcs, _res = whatif[name]
        worst = 0
        for orig, what in zip(base, srcs):
            want = model_arrivals(orig, orig.kd_ns if name == 'own' else KD_PRIOR_NS)
            assert what.t_a.tolist() == want and set(what.tier.tolist()) == {3}                      # tier A3: model time
            assert what.counters.tolist() == orig.counters.tolist() and what.du.tobytes() == orig.du.tobytes()
            worst = max(worst, int(np.max(np.abs(orig.t_a.astype(np.int64) - np.array(want, dtype=np.int64)))))
        assert 0 < worst <= 100000000, (name, worst)                                              # arrival differences within 0.1 s
    assert all(set(s.tier.tolist()) == {2} for s in base)                                          # the E-placed dry run is tier A2 throughout


def test_T14_every_status_and_every_accept_is_equal_across_the_E_placed_run_and_the_two_what_if_runs(pair, whatif):
    ref = fx('a3_sensitivity.json')
    base_status, base_keys = statuses(pair), pair.keys
    assert ref['modes']['E']['status_counts'] == {s: sum(1 for v in base_status.values() if v == s) for s in S_IDS}
    shifts = {}
    for name, mode in (('own', 'A3_own_Kd'), ('prior', 'A3_prior_Kd')):
        _srcs, res = whatif[name]
        status = statuses(res)
        flips = [c for c in status if status[c] != base_status[c]]
        accept_flips = [c for c in base_keys if res.keys[c].accepted != base_keys[c].accepted]
        assert flips == [] and accept_flips == [] and set(res.keys) == set(base_keys) and set(status) == set(base_status)       # 0 and 0
        assert ref['modes'][mode]['status_flips_vs_E'] == ref['modes'][mode]['accept_flips_vs_E'] == 0
        counts = {s: sum(1 for v in status.values() if v == s) for s in S_IDS}
        assert counts == ref['modes'][mode]['status_counts'] and sum(k.accepted for k in res.keys.values()) == ref['modes'][mode]['accepted'] == 506
        # the keys themselves are equal: the solver sees the same bytes and the same context in all three runs
        assert all(bytes(res.keys[c].ks) == bytes(base_keys[c].ks) and res.keys[c].margin5 == base_keys[c].margin5 and
                   res.keys[c].prev_used == base_keys[c].prev_used for c in base_keys)
        assert {c: g.complete_in for c, g in res.merge.groups.items()} == {c: g.complete_in for c, g in pair.merge.groups.items()}
        shift = max(abs(pair.merge.groups[c].t_complete - res.merge.groups[c].t_complete) for c in base_keys)
        shifts[name] = shift
        assert round(shift / 1e6, 6) == ref['modes'][mode]['max_abs_t_complete_shift_ms']
    assert round(shifts['own'] / 1e6) == 27 and round(shifts['prior'] / 1e6) == 56                  # "27 ms with own Kd, 56 ms with KD_PRIOR_S"


def test_T14_check_C13_reports_zero_flips_for_both_what_if_modes_and_identical_solver_inputs(pair_arrivals, pair):
    out = ck.c13(pair_arrivals.sources(PAIR), base_result=pair.merge)
    f = fx('a3_sensitivity.json')
    assert out['tier_counts'] == {'A1': 0, 'A2': 920 + 1313, 'A3': 0} and out['a3_share'] == {'num': 0, 'den': 2233, 'value': 0.0}
    assert out['a3_flips'] == out['own_kd']['flips'] == out['prior_kd']['flips'] == 0 == f['modes']['A3_own_Kd']['status_flips_vs_E']
    assert out['own_kd']['max_t_complete_shift_ms'] == f['modes']['A3_own_Kd']['max_abs_t_complete_shift_ms'] == 27.143463
    assert out['prior_kd']['max_t_complete_shift_ms'] == f['modes']['A3_prior_Kd']['max_abs_t_complete_shift_ms'] == 56.20472
    for mode in ('own_kd', 'prior_kd'):
        assert out[mode]['solver_inputs_identical'] is True and out[mode]['solver_input_differences'] == {'bytes': [], 'context': []}
