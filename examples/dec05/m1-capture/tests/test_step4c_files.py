"""Step 4c, the file side of the replay (gate test T17; the C-1 contract test T27 reads the same files in step 5): dtypes, row sets,
the units sidecar, the text spelling of margins, held / in_time / admitted consistency, and the refusals a consumer makes on a
planted defect. The files are written by replay.write_outputs from a synthetic block (stub solver and audit); every expected value is
computed here from the raw events (step4c_support.oracle_replay and step4a_support.naive_merge), and the dtypes, column order and
constants of 6.2 are written out again in this file, not read from m1lib.contract."""
import csv
import datetime as dt
import hashlib
import io
import json
import zipfile

import numpy as np
import pytest

import mode_mix as MM
import step4a_support as S
import step4c_support as T
from m1lib import clock as clk
from m1lib import contract
from m1lib import groups as grp
from m1lib import interface
from m1lib import keys as keymod
from m1lib import replay as rp
from m1lib.contract import Refusal

SPEC_SHA = hashlib.sha256((S.M1 / 'ANALYSIS-SPEC.md').read_bytes()).hexdigest()
KEYS_DTYPES = [('counters', 'uint32'), ('ks', 'uint8'), ('accepted', 'bool'), ('margin5', 'float32'), ('margin8', 'float32'),
               ('choice', 'int16'), ('alt_choice', 'int16'), ('rescue', 'uint8'), ('t_complete_ns', 'int64'), ('prev_used', 'bool')]
UNITS_DTYPES = [('counters', 'int64'), ('phases', 'uint8'), ('du', 'uint8'), ('held', 'bool'), ('in_time', 'bool')]
GROUP_COLUMNS = ['counter', 'window_ms', 'edge', 'status', 'held', 'admitted', 'copies', 't_ref_ns', 't_complete_ns', 'first_rx',
                 'prev_used', 'prov', 'margin5', 'margin8', 'choice', 'accepted', 'late_accepted', 'covered', 'tiers', 'alt_choice',
                 'rescue', 'mixed_rx']
MODEL = object()


def sha_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sidecar_cells(blk):
    return [{'stem': s.stem, 'wav_sha256': hashlib.sha256((s.stem + 'wav').encode()).hexdigest(),
             'receipt_sha256': hashlib.sha256((s.stem + 'receipt').encode()).hexdigest(), 'timing_csv_sha256': None,
             'data_units_npz_sha256': hashlib.sha256((s.stem + 'npz').encode()).hexdigest(),
             'msc_bin_sha256': hashlib.sha256((s.stem + 'msc').encode()).hexdigest()} for s in blk['sources']]


def build(seed, tmp_path, edge=False, name='out'):
    blk = S.random_block(seed, n_windows=3 if edge else 2)
    b0, b1 = blk['w0'] * S.W_MS, (blk['w0'] + blk['n_windows']) * S.W_MS
    if edge:
        b0, b1 = b0 + 60000, b1 - 90000
    cov = [clk.CoverageCell('cell%d' % i, spans, kd) for i, (spans, kd) in enumerate(blk['cells'])]
    res = rp.replay_frequency(blk['sources'], b0, b1, cov, frequency_khz=6140, model=MODEL, solver=T.StubSolver(),
                              role0_flags=T.StubAudit())
    out = tmp_path / name
    out.mkdir()
    outputs = rp.write_outputs(res, out, sidecar_cells=sidecar_cells(blk), manifest_commit='ab' * 20, spec_sha256=SPEC_SHA)
    orc = T.oracle_replay(blk['events'], blk['counters'], T.window_set(res.windows), [(sp, kd) for sp, kd in blk['cells']])
    return dict(blk=blk, res=res, out=out, outputs=outputs, orc=orc, b0=b0, b1=b1)


def report_of(outputs, valid=True, partial=False, reasons=()):
    return {'spec_sha256': SPEC_SHA, 'constants': {'T_REF_MS': 1795934381232, 'C_REF': 44000000, 'W_MS': 300000, 'D_MS': 4000,
                                                   'LAMBDA_MS': 0, 'ACCEPT_MARGIN': 5.0},
            'pins': {}, 'canary': {'ok': True},
            'frequencies': {'6140': {'valid': valid, 'reasons': list(reasons), 'partial': partial, 'stage': 'done',
                                     'outputs': dict(outputs), 'checks': {}, 'totals': {}}}}


@pytest.fixture(scope='module', params=[(1, False), (4, False), (6, True)], ids=['seed1', 'seed4', 'seed6-edge'])
def built(request, tmp_path_factory):
    seed, edge = request.param
    return build(seed, tmp_path_factory.mktemp('b%d' % seed), edge)


def load(path):
    with np.load(path, allow_pickle=False) as z:
        return z.files, {k: z[k] for k in z.files}


def expected_status_counts_rows(b):
    return sum(250 for _w in b['res'].windows)


# ------------------------------------------------------------------------------------------------ the output tree

def test_the_output_tree_of_one_frequency_has_exactly_the_files_of_6_2(built):
    names = sorted(p.name for p in built['out'].iterdir())
    assert names == ['coverage_6140.json', 'drift_6140.json', 'groups_6140.csv', 'keys_6140.npz', 'labels_6140.json',
                     'units_6140.json', 'units_6140.npz']
    assert sorted(built['outputs']) == names
    for n in names:
        assert built['outputs'][n] == sha_file(built['out'] / n)


def test_every_json_file_is_ascii_with_sorted_keys_indent_1_and_a_final_lf(built):
    for n in ('coverage_6140.json', 'drift_6140.json', 'labels_6140.json', 'units_6140.json'):
        raw = (built['out'] / n).read_bytes()
        text = raw.decode('ascii')
        assert text.endswith('\n') and not text.endswith('\n\n') and '\t' not in text and '\r' not in text
        assert text == json.dumps(json.loads(text), sort_keys=True, indent=1, ensure_ascii=True) + '\n'
        assert 'NaN' not in text and 'Infinity' not in text


@pytest.mark.parametrize('seed,edge', [(2, False), (6, True)])
def test_two_runs_on_the_same_block_give_the_same_sha256_for_every_output(seed, edge, tmp_path):
    a = build(seed, tmp_path, edge, 'a')
    b = build(seed, tmp_path, edge, 'b')
    assert a['outputs'] == b['outputs'] and len(a['outputs']) == 7


# ------------------------------------------------------------------------------------------------ keys_<kHz>.npz

def test_keys_fields_dtypes_shapes_and_member_order(built):
    files, d = load(built['out'] / 'keys_6140.npz')
    assert files == [n for n, _ in KEYS_DTYPES]
    n = len(d['counters'])
    assert n == len(built['orc']['keys']) > 20
    for name, dt in KEYS_DTYPES:
        assert d[name].dtype == np.dtype(dt), name
        assert d[name].shape == ((n, 16) if name == 'ks' else (n,)), name


def test_keys_rows_are_exactly_the_complete_in_groups_of_the_block_ascending(built):
    _f, d = load(built['out'] / 'keys_6140.npz')
    want = sorted(built['orc']['keys'])
    assert d['counters'].tolist() == want and np.all(np.diff(d['counters'].astype(np.int64)) > 0)
    # complete_in by the naive merge, also for the groups that are NOT in the file
    not_in = [c for c, m in built['orc']['merges'].items() if not m['complete_in']]
    assert not set(not_in) & set(want)


def test_keys_values_equal_the_oracle_and_choice_alt_choice_and_rescue_follow_3_6(built):
    _f, d = load(built['out'] / 'keys_6140.npz')
    orc = built['orc']['keys']
    for i, c in enumerate(d['counters'].tolist()):
        want = orc[c]
        assert bytes(d['ks'][i]) == want['ks'] and d['choice'][i] == want['choice'] and d['alt_choice'][i] == want['alt_choice']
        assert d['margin5'][i] == want['margin5'] and d['margin8'][i] == want['margin8']
        assert bool(d['accepted'][i]) is want['accepted'] and bool(d['prev_used'][i]) is want['prev_used']
        assert d['t_complete_ns'][i] == want['t_complete'] and d['rescue'][i] == want['rescue']
    # the rules of 3.6 re-derived from the stored arrays alone
    five = np.float32(5.0)
    assert set(np.unique(d['choice']).tolist()) <= {0, -1}
    assert set(np.unique(d['alt_choice']).tolist()) <= {-1, 1, 2, 3, 4, 5}
    assert np.all(d['alt_choice'][d['choice'] == 0] == -1)
    assert np.array_equal(d['rescue'], ((d['choice'] == -1) & (d['alt_choice'] >= 1) & (d['margin5'] >= five)).astype(np.uint8))
    assert np.all(d['accepted'] <= (d['choice'] == 0))                          # accepted implies choice 0 (never a rescue)
    assert np.all(d['accepted'][d['rescue'] == 1] == False)                      # noqa: E712 (a rescue is never accepted)


def test_the_synthetic_blocks_exercise_the_rescue_and_the_margin_failure_and_idle_branches():
    seen = set()
    for seed in range(8):
        blk = S.random_block(seed)
        keyed = T.window_set(clk.block_windows(blk['w0'] * S.W_MS, (blk['w0'] + 2) * S.W_MS))
        orc = T.oracle_replay(blk['events'], blk['counters'], keyed, [(sp, kd) for sp, kd in blk['cells']])
        for k in orc['keys'].values():
            if k['rescue']:
                seen.add('rescue')
            if k['choice'] == 0 and not k['accepted']:
                seen.add('margin_fail')
            if k['prov'] == 'idle' and k['accepted']:
                seen.add('idle_accept')
            if k['choice'] == -1 and k['alt_choice'] == -1:
                seen.add('no_alt')
            if k['choice'] == -1 and k['alt_choice'] >= 1 and not k['rescue']:
                seen.add('alt_low_margin')
    assert seen == {'rescue', 'margin_fail', 'idle_accept', 'no_alt', 'alt_low_margin'}


def test_an_idle_group_has_infinite_margins_in_the_npz_and_empty_fields_in_the_csv(built):
    _f, d = load(built['out'] / 'keys_6140.npz')
    rows = {int(r['counter']): r for r in csv.DictReader(io.StringIO((built['out'] / 'groups_6140.csv').read_text(), newline=''))}
    idle = [c for c, k in built['orc']['keys'].items() if k['prov'] == 'idle']
    for i, c in enumerate(d['counters'].tolist()):
        if c in idle:
            assert np.isposinf(d['margin5'][i]) and np.isposinf(d['margin8'][i])
            assert rows[c]['prov'] == 'idle' and rows[c]['margin5'] == '' and rows[c]['margin8'] == ''
        else:
            assert np.isfinite(d['margin5'][i]) and rows[c]['prov'] == 'text'


# ------------------------------------------------------------------------------------------------ units_<kHz>.npz and its sidecar

def test_units_fields_dtypes_and_the_row_set(built):
    files, d = load(built['out'] / 'units_6140.npz')
    assert files == [n for n, _ in UNITS_DTYPES]
    for name, dt in UNITS_DTYPES:
        assert d[name].dtype == np.dtype(dt), name
    n = len(d['counters'])
    assert d['du'].shape == (n, 716) and all(d[k].shape == (n,) for k in ('counters', 'phases', 'held', 'in_time'))
    want = sorted((c, p) for c, ev in built['blk']['events'].items() for p in range(3) if ev[p])
    got = list(zip(d['counters'].tolist(), d['phases'].tolist()))
    assert got == want and len(want) > 100                                         # one row per key with at least one copy, ascending


def test_units_rows_held_in_time_and_bytes_follow_3_3(built):
    _f, d = load(built['out'] / 'units_6140.npz')
    nm = built['orc']['merges']
    for i, (c, p) in enumerate(zip(d['counters'].tolist(), d['phases'].tolist())):
        m = nm[c]
        cutoff = m['cutoff']
        ev = built['blk']['events'][c][p]
        in_time = cutoff is not None and any(t <= cutoff for t, _s, _d in ev)
        assert bool(d['in_time'][i]) is in_time, (c, p)
        want_held = m['adm'][p] is not None
        assert bool(d['held'][i]) is want_held, (c, p)
        if want_held:
            assert bytes(d['du'][i]) == m['adm'][p]
        else:
            assert not d['du'][i].any()
        if d['held'][i]:
            assert d['in_time'][i]
        elif d['in_time'][i]:                                                     # in time but not held: dropped by a conflict
            adm = {x for t, _s, x in ev if t <= cutoff}
            assert len(adm) > 1
    assert np.all(d['in_time'][d['held']])


def test_the_sidecar_carries_the_named_members_and_the_sha256_of_every_input(built):
    side = json.loads((built['out'] / 'units_6140.json').read_text())
    assert sorted(side) == ['cells', 'cutoff', 'frequency_khz', 'manifest_commit', 'npz_sha256', 'spec_sha256']
    assert side['frequency_khz'] == 6140 and side['cutoff'] == {'base': 't_ref', 'D_MS': 4000, 'LAMBDA_MS': 0}
    assert side['npz_sha256'] == sha_file(built['out'] / 'units_6140.npz')
    assert side['manifest_commit'] == 'ab' * 20 and side['spec_sha256'] == SPEC_SHA
    stems = [c['stem'] for c in side['cells']]
    assert stems == sorted(s.stem for s in built['blk']['sources'])
    for c in side['cells']:
        assert sorted(c) == ['data_units_npz_sha256', 'msc_bin_sha256', 'receipt_sha256', 'stem', 'timing_csv_sha256', 'wav_sha256']
        assert c['timing_csv_sha256'] is None and len(c['wav_sha256']) == 64


def test_a_dry_run_sidecar_may_carry_no_manifest_commit(tmp_path):
    blk = S.random_block(0)
    cov = [clk.CoverageCell('c', spans, kd) for spans, kd in blk['cells']]
    res = rp.replay_frequency(blk['sources'], blk['w0'] * S.W_MS, (blk['w0'] + 2) * S.W_MS, cov, frequency_khz=6140, model=MODEL,
                              solver=T.StubSolver(), role0_flags=T.StubAudit())
    rp.write_outputs(res, tmp_path, sidecar_cells=sidecar_cells(blk), manifest_commit=None, spec_sha256=SPEC_SHA)
    assert json.loads((tmp_path / 'units_6140.json').read_text())['manifest_commit'] is None


# ------------------------------------------------------------------------------------------------ groups_<kHz>.csv

def read_groups(built):
    text = (built['out'] / 'groups_6140.csv').read_text()
    return text, list(csv.DictReader(io.StringIO(text, newline='')))


def test_groups_header_row_set_and_line_format(built):
    text, rows = read_groups(built)
    assert text.splitlines()[0].split(',') == GROUP_COLUMNS
    assert '\r' not in text and text.endswith('\n') and text.isascii() and '\t' not in text
    counters = [int(r['counter']) for r in rows]
    assert counters == sorted(counters) and len(counters) == len(set(counters)) == expected_status_counts_rows(built)
    want = []
    for w in built['res'].windows:
        want += S.window_counters_naive(w.index)
    assert counters == sorted(want)
    for r in rows:
        w = clk.window_index(int(r['counter']))
        assert int(r['window_ms']) == w * 300000
        assert r['edge'] == ('1' if any(x.edge for x in built['res'].windows if x.index == w) else '0')


def test_groups_columns_equal_the_oracle_per_counter(built):
    _t, rows = read_groups(built)
    nm, orc = built['orc']['merges'], built['orc']
    for r in rows:
        c = int(r['counter'])
        m = nm[c]
        ev = built['blk']['events'][c]
        assert r['status'] == orc['status'][c], c
        assert int(r['held']) == m['held_bits'] and int(r['admitted']) == sum(1 << p for p in range(3) if m['adm'][p] is not None)
        assert r['copies'] == ':'.join(str(len(ev[p])) for p in range(3))
        assert r['mixed_rx'] == str(int(m['mixed_rx']))
        assert r['covered'] == str(int(S.naive_covered(c, built['blk']['cells'])))
        if m['t_ref'] is None:
            assert r['t_ref_ns'] == '' and r['first_rx'] == ''
        else:
            assert r['t_ref_ns'] == str(m['t_ref'])
            first = min((t, 0 if s == S.JL else 1, s) for t, s, _d in ev[2])
            assert r['first_rx'] == first[2]
        assert r['tiers'] == ''.join('A2' if ev[p] else '-' for p in range(3))        # the synthetic sources are all tier A2
        k = orc['keys'].get(c)
        if k is None:
            for col in ('prev_used', 'prov', 'margin5', 'margin8', 'choice', 'alt_choice', 't_complete_ns'):
                assert r[col] == '', (c, col)
            assert r['accepted'] == '0' and r['rescue'] == '0'
        else:
            assert r['choice'] == str(k['choice']) and r['alt_choice'] == str(k['alt_choice']) and r['rescue'] == str(k['rescue'])
            assert r['accepted'] == str(int(k['accepted'])) and r['prev_used'] == str(int(k['prev_used']))
            assert r['t_complete_ns'] == str(k['t_complete']) and r['prov'] == k['prov']
        late = orc['late'].get(c)
        assert r['late_accepted'] == ('' if late is None else str(int(late['accepted'])))


def test_margins_are_written_as_repr_of_the_float64_widening_of_the_float32_value(built):
    _t, rows = read_groups(built)
    long_spelling = 0
    for r in rows:
        c = int(r['counter'])
        k = built['orc']['keys'].get(c)
        if k is None or k['prov'] == 'idle':
            continue
        for col, val in (('margin5', k['margin5']), ('margin8', k['margin8'])):
            want = repr(float(np.float32(val)))
            assert r[col] == want, (c, col)
            assert np.float32(float(r[col])) == val and float(r[col]) == float(val)      # exact after the cast to float64
            long_spelling += int(want != str(np.float32(val)))                          # numpy's short repr differs from the spec's
    assert long_spelling > 10
    # the one spelling the spec names: float32(52.6) is 52.599998474121094, never numpy's 52.6
    assert repr(float(np.float32(52.6))) == '52.599998474121094' and str(np.float32(52.6)) == '52.6'
    assert any(r['margin5'] == '52.599998474121094' for r in rows)


def test_accepted_in_the_csv_is_s1_only_and_never_a_rescue_or_a_late_group(built):
    _t, rows = read_groups(built)
    for r in rows:
        assert r['accepted'] == ('1' if r['status'] == 'S1' else '0')
        if r['rescue'] == '1':
            assert r['status'] == 'S2' and r['accepted'] == '0' and r['choice'] == '-1' and int(r['alt_choice']) >= 1
        if r['late_accepted'] != '':
            assert r['status'] in ('S3', 'S4')


# ------------------------------------------------------------------------------------------------ the consumer reads the files

def test_the_consumer_reads_the_written_block_and_every_cross_check_holds(built):
    block = interface.read_frequency_block(built['out'], 6140, report_of(built['outputs']))
    orc = built['orc']
    acc = sorted(c for c, k in orc['keys'].items() if k['accepted'])
    assert block.accepted_counters == acc and len(acc) > 10
    assert block.mixed_rx_counters == sorted(c for c, m in orc['merges'].items() if m['mixed_rx'])
    assert all(v == [] for v in interface.keys_groups_mismatches(block.keys, block.groups).values())
    assert all(v == [] for v in interface.units_groups_mismatches(block.units, block.groups).values())
    assert block.anomalies == {}
    # the padding rule: a counter with a units row and no keys row is accepted false and ks zero
    pad = {int(c): i for i, c in enumerate(block.counters.tolist())}
    for c, m in orc['merges'].items():
        if c not in orc['keys'] and any(built['blk']['events'][c][p] for p in range(3)):
            assert not block.accepted[pad[c]] and not block.ks[pad[c]].any()
    # every window holds 250 rows; labels_<kHz>.json exists, so window_ms and edge are required columns and present
    assert 'window_ms' in block.groups.header and 'edge' in block.groups.header


def test_labels_json_lists_every_window_with_the_edge_flag_programmes_and_thresholds(built):
    doc = json.loads((built['out'] / 'labels_6140.json').read_text())
    assert sorted(doc) == ['frequency_khz', 'programmes', 'thresholds', 'units_outside_block', 'windows']
    assert [w['start_epoch'] for w in doc['windows']] == [w.start_ms // 1000 for w in built['res'].windows]
    assert [w['edge'] for w in doc['windows']] == [w.edge for w in built['res'].windows]
    for w in doc['windows']:
        for key in ('words', 'acelp', 'hq', 'tcx20', 'other', 'transform_share', 'label', 'start_utc'):
            assert key in w
    assert doc['thresholds'] == {'MUSIC_SHARE': 0.5, 'FAMILY_SHARE': 0.6, 'MIN_WORDS': 2000, 'MIN_PROGRAMME_WINDOWS': 2,
                                 'WINDOW_S': 300}
    assert doc['units_outside_block'] == 0


def utc_of(ms):
    return dt.datetime.fromtimestamp(ms // 1000, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def test_the_coverage_span_member_carries_the_manifest_span_of_the_block(built):
    """6.2 names the member `span` and gives it no content; the glue writes {start_utc, end_utc, b0_ms, b1_ms} of the block span
    (spec issue reported in Step 4c). Written out again here from the b0 and b1 the replay was given (edge blocks have b0 and b1 off the
    300 s grid, so a start taken for an end, or the end of the first window for the end of the block, shows)."""
    cov = json.loads((built['out'] / 'coverage_6140.json').read_text())
    b0, b1 = built['b0'], built['b1']
    assert cov['span'] == {'start_utc': utc_of(b0), 'end_utc': utc_of(b1), 'b0_ms': b0, 'b1_ms': b1}
    assert b0 < b1 and cov['span']['start_utc'] < cov['span']['end_utc']


# ------------------------------------------------------------------------------------------------ programmes (4.5(a)) in labels and coverage

MUSIC_POOLS = {'hq': [0xF8, 0xF9, 0xFB, 0xFC, 0x50], 'speech': [0x50, 0x6A, 0x9F]}
EVERY_COVERED = [clk.CoverageCell('c', [(0, 4 * 10 ** 18)], 3690939000)]


def programme_block(kinds, groups, b0_off_ms, b1_off_ms):
    """A block over len(kinds) consecutive windows from w0 = 5988072. Window i holds groups[i] complete groups (all three phases, at
    jl1edu) whose clear mode bytes come from the pool kinds[i]: 'hq' gives about 60 percent HQ, 20 percent TCX20 and 20 percent ACELP
    words (label music-HQ-heavy), 'speech' only ACELP words. 45 groups are 2700 words, above MIN_WORDS = 2000. b0_off_ms moves B0 into
    the first window and b1_off_ms moves B1 into the last (both give an edge window). Returns (events, b0, b1, w0)."""
    w0 = 5988072
    ev = {}
    for i, (kind, n) in enumerate(zip(kinds, groups)):
        for c in S.window_counters_naive(w0 + i)[:n]:
            ev[c] = S.in_time_events(c, S.JL, seed=i + 1, modes_pool=MUSIC_POOLS[kind])
    return ev, w0 * S.W_MS + b0_off_ms, (w0 + len(kinds)) * S.W_MS - b1_off_ms, w0


def independent_programmes(ev, b0, b1, w0):
    """What mode_mix says, written from the spec text: the rows of mode_mix.windows() on the units of the events (no conflicts here, so
    merged_any is every unit), the edge flag of a window set by its position against B0 and B1, the edge rows REMOVED from the list,
    then mode_mix.programmes() on what is left. Returns (all rows with their edge flag, programmes)."""
    units = {(c, p): np.frombuffer(ev[c][p][0][2], np.uint8) for c in ev for p in range(3)}
    rows = MM.windows(units, 300)
    for r in rows:
        start, end = r['start_epoch'] * 1000, (r['start_epoch'] + 300) * 1000
        r['edge'] = bool(start < b0 or end > b1)
    return rows, MM.programmes([r for r in rows if not r['edge']], 300)


LAYOUTS = [
    pytest.param((['hq', 'hq', 'hq', 'hq'], [60, 45, 60, 70], 60000, 90000, [True, False, False, True], 1), id='edge-N-N-edge-one-programme'),
    pytest.param((['hq', 'hq', 'speech'], [60, 45, 60], 60000, 0, [True, False, False], 0), id='edge-music-then-one-music-window'),
    pytest.param((['speech', 'hq', 'hq'], [60, 45, 70], 0, 90000, [False, False, True], 0), id='one-music-window-then-edge-music'),
]


@pytest.fixture(scope='module', params=LAYOUTS)
def programmes_case(request, tmp_path_factory):
    kinds, groups, b0_off, b1_off, edges, n_prog = request.param
    ev, b0, b1, w0 = programme_block(kinds, groups, b0_off, b1_off)
    sources = S.sources_from_events(ev)
    res = rp.replay_frequency(sources, b0, b1, EVERY_COVERED, frequency_khz=6140, model=MODEL, solver=T.StubSolver(),
                              role0_flags=T.StubAudit())
    out = tmp_path_factory.mktemp('prog')
    cells = [{'stem': x.stem, 'wav_sha256': '0' * 64, 'receipt_sha256': '1' * 64, 'timing_csv_sha256': None,
              'data_units_npz_sha256': '2' * 64, 'msc_bin_sha256': '3' * 64} for x in sources]
    rp.write_outputs(res, out, sidecar_cells=cells, manifest_commit=None, spec_sha256=SPEC_SHA)
    rows, want = independent_programmes(ev, b0, b1, w0)
    return dict(ev=ev, res=res, out=out, rows=rows, want=want, w0=w0, b0=b0, b1=b1, edges=edges, n_prog=n_prog, kinds=kinds,
                groups=groups)


def test_the_programme_blocks_are_what_the_cases_say_they_are(programmes_case):
    c = programmes_case
    assert [w.edge for w in c['res'].windows] == c['edges']                                    # the edge windows sit where expected
    assert len(c['want']) == c['n_prog']                                                       # the independent mode_mix call
    labels = [r['label'] for r in c['rows']]
    assert labels == ['music-HQ-heavy' if k == 'hq' else 'speech' for k in c['kinds']]          # every window has >= 2000 words
    assert all(r['words'] >= 2000 for r in c['rows']) and [r['edge'] for r in c['rows']] == c['edges']
    if c['n_prog']:
        p = c['want'][0]
        assert p['windows'] == 2 and p['label'] == 'music-HQ-heavy' and p['start_utc'] == utc_of((c['w0'] + 1) * S.W_MS)
        assert p['words'] == sum(r['words'] for r in c['rows'] if not r['edge']) == c['rows'][1]['words'] + c['rows'][2]['words']
        assert 0.6 < p['hq_share_of_transform'] < 0.9


def test_labels_json_programmes_equal_mode_mix_on_the_rows_with_the_edge_windows_removed(programmes_case):
    c = programmes_case
    doc = json.loads((c['out'] / 'labels_6140.json').read_text())
    assert doc['programmes'] == c['want']
    assert json.loads(json.dumps(c['res'].programmes)) == c['want']
    # the windows of the file are the rows of mode_mix.windows(), edge windows included and flagged
    for got, want in zip(doc['windows'], c['rows']):
        for key in ('start_epoch', 'start_utc', 'words', 'acelp', 'hq', 'tcx20', 'other', 'label', 'edge'):
            assert got[key] == want[key], key
    # an edge window starts, extends or ends no programme
    edge_starts = {r['start_utc'] for r in c['rows'] if r['edge']}
    for p in doc['programmes']:
        first = clk.utc_to_ms(p['start_utc']) // S.W_MS
        assert not {utc_of((first + i) * S.W_MS) for i in range(p['windows'])} & edge_starts


def test_coverage_json_programme_rows_are_those_of_mode_mix_with_the_status_counts_of_their_windows(programmes_case):
    c = programmes_case
    cov = json.loads((c['out'] / 'coverage_6140.json').read_text())
    assert len(cov['programmes']) == c['n_prog']
    every = [x for i in range(len(c['kinds'])) for x in S.window_counters_naive(c['w0'] + i)]
    orc = T.oracle_replay({x: c['ev'].get(x, {0: [], 1: [], 2: []}) for x in every}, every, set(every),
                          [([(0, 4 * 10 ** 18)], 3690939000)])
    for got, want in zip(cov['programmes'], c['want']):
        for key in ('start_utc', 'minutes', 'label', 'hq_share_of_transform'):
            assert got[key] == want[key], key
        members = [w for w in cov['windows'] if clk.utc_to_ms(want['start_utc']) <= clk.utc_to_ms(w['start_utc'])
                   < clk.utc_to_ms(want['start_utc']) + want['windows'] * S.W_MS]
        assert len(members) == want['windows'] and not any(w['edge'] for w in members)
        assert got['S'] == {s: sum(w['S'][s] for w in members) for s in ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')}
        assert got['airtime_groups'] == 250 * want['windows']
        # the status counts of the programme, from the raw events alone: the counters of its member windows (edge windows are none of them)
        first = clk.utc_to_ms(want['start_utc']) // S.W_MS
        counters = [x for i in range(want['windows']) for x in S.window_counters_naive(first + i)]
        assert got['S'] == {s: sum(1 for x in counters if orc['status'][x] == s) for s in ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')}
        assert got['S']['S1'] + got['S']['S2'] > 60                                       # the programme holds keyed groups, not only S6
    # edge windows are in the per-window table only: the totals count the non-edge windows
    assert cov['total']['windows'] == sum(1 for e in c['edges'] if not e)
    assert [w['edge'] for w in cov['windows']] == c['edges']


def test_coverage_and_drift_files_repeat_valid_and_reasons_and_the_spec_hash(tmp_path):
    b = build(3, tmp_path)
    again = tmp_path / 'again'
    again.mkdir()
    reasons = ['c1_spread:edo-6140-20261204T220757Z']
    rp.write_outputs(b['res'], again, sidecar_cells=sidecar_cells(b['blk']), manifest_commit=None, spec_sha256=SPEC_SHA,
                     valid=False, reasons=reasons)
    cov = json.loads((again / 'coverage_6140.json').read_text())
    dft = json.loads((again / 'drift_6140.json').read_text())
    assert cov['valid'] is False and cov['reasons'] == reasons and cov['spec_sha256'] == SPEC_SHA
    assert dft['valid'] is False and dft['reasons'] == reasons
    assert cov['frequency_khz'] == 6140 and sorted(cov['span']) == ['b0_ms', 'b1_ms', 'end_utc', 'start_utc']
    good = json.loads((b['out'] / 'coverage_6140.json').read_text())
    assert good['valid'] is True and good['reasons'] == []


# ------------------------------------------------------------------------------------------------ refusals on planted defects

def rewrite(built, tmp_path, name, mutate, mode='bytes'):
    """Copy the block to tmp_path/<name>, apply mutate to the named file and return (dir, report listing the NEW hash)."""
    import shutil
    dst = tmp_path / ('m_' + name)
    shutil.copytree(built['out'], dst)
    path = dst / name
    mutate(path)
    outputs = dict(built['outputs'])
    outputs[name] = sha_file(path)
    return dst, report_of(outputs)


def edit_npz(fn):
    def apply(path):
        files, d = load(path)
        d = fn(dict(d))
        np.savez(path.with_suffix(''), **d)           # numpy appends .npz
    return apply


def test_a_keys_row_with_choice_above_zero_is_a_legacy_file_and_refused(built, tmp_path):
    def mutate(d):
        d['choice'] = d['choice'].copy()
        d['choice'][0] = 1
        return d
    out, rep = rewrite(built, tmp_path, 'keys_6140.npz', edit_npz(mutate))
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(out, 6140, rep)
    assert e.value.reasons == ['legacy_choice'] and not e.value.run_level


def test_an_accepted_row_with_choice_minus_one_is_refused_as_legacy(built, tmp_path):
    def mutate(d):
        d['accepted'] = d['accepted'].copy()
        i = int(np.flatnonzero(d['choice'] == -1)[0])
        d['accepted'][i] = True
        return d
    out, rep = rewrite(built, tmp_path, 'keys_6140.npz', edit_npz(mutate))
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(out, 6140, rep)
    assert e.value.reasons == ['legacy_choice']


def test_a_keys_file_without_margin8_is_refused(built, tmp_path):
    out, rep = rewrite(built, tmp_path, 'keys_6140.npz', edit_npz(lambda d: {k: v for k, v in d.items() if k != 'margin8'}))
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(out, 6140, rep)
    assert e.value.reasons == ['margin8_missing']


def test_a_groups_file_without_the_mixed_rx_column_is_refused(built, tmp_path):
    def mutate(path):
        rows = list(csv.reader(io.StringIO(path.read_text(), newline='')))
        i = rows[0].index('mixed_rx')
        assert i == len(rows[0]) - 1                                              # the last column
        buf = io.StringIO(newline='')
        csv.writer(buf, lineterminator='\n').writerows([r[:i] + r[i + 1:] for r in rows])
        path.write_text(buf.getvalue())
    out, rep = rewrite(built, tmp_path, 'groups_6140.csv', mutate)
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(out, 6140, rep)
    assert e.value.reasons == ['missing_column_mixed_rx'] and not e.value.run_level


def test_a_groups_file_without_window_ms_is_refused_because_labels_exist(built, tmp_path):
    def mutate(path):
        rows = list(csv.reader(io.StringIO(path.read_text(), newline='')))
        i = rows[0].index('window_ms')
        buf = io.StringIO(newline='')
        csv.writer(buf, lineterminator='\n').writerows([r[:i] + r[i + 1:] for r in rows])
        path.write_text(buf.getvalue())
    out, rep = rewrite(built, tmp_path, 'groups_6140.csv', mutate)
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(out, 6140, rep)
    assert e.value.reasons == ['missing_column_window_ms']


def test_a_changed_byte_in_any_listed_file_is_a_manifest_mismatch(built, tmp_path):
    import shutil
    dst = tmp_path / 'mm'
    shutil.copytree(built['out'], dst)
    p = dst / 'groups_6140.csv'
    p.write_bytes(p.read_bytes().replace(b'S1', b'S2', 1) if b'S1' in p.read_bytes() else p.read_bytes() + b'\n')
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(dst, 6140, report_of(built['outputs']))
    assert e.value.reasons == ['manifest_mismatch'] and e.value.run_level


def test_a_frequency_block_with_valid_false_or_partial_is_refused_before_any_file_is_read(built, tmp_path):
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(tmp_path / 'nothing-here', 6140, report_of({}, valid=False, reasons=['c1_spread:x']))
    assert e.value.reasons == ['valid_false']
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(tmp_path / 'nothing-here', 6140, report_of({}, partial=True))
    assert e.value.reasons == ['partial']
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(tmp_path / 'nothing-here', 6140, report_of({}, valid=False, partial=True))
    assert e.value.reasons == ['valid_false', 'partial']


def test_an_accepted_group_without_all_three_usable_units_is_refused(built, tmp_path):
    victim = {}

    def mutate(d):
        counters = d['counters']
        acc = sorted(c for c, k in built['orc']['keys'].items() if k['accepted'])[0]
        victim['c'] = acc
        i = int(np.flatnonzero((counters == acc) & (d['phases'] == 1))[0])
        d['held'] = d['held'].copy()
        d['held'][i] = False
        d['du'] = d['du'].copy()
        d['du'][i] = 0
        return d
    out, rep = rewrite(built, tmp_path, 'units_6140.npz', edit_npz(mutate))
    # the sidecar names the npz hash: update it as a writer would, so the refusal under test is the incomplete unit set
    side_path = out / 'units_6140.json'
    side = json.loads(side_path.read_text())
    side['npz_sha256'] = sha_file(out / 'units_6140.npz')
    side_path.write_text(contract.dumps_json(side))
    rep['frequencies']['6140']['outputs']['units_6140.json'] = sha_file(side_path)
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(out, 6140, rep)
    assert e.value.reasons == ['units_incomplete'] and victim['c'] in e.value.detail['counters']


def test_a_report_with_other_constants_is_a_constants_mismatch(built):
    rep = report_of(built['outputs'])
    rep['constants']['D_MS'] = 3500
    with pytest.raises(Refusal) as e:
        interface.read_frequency_block(built['out'], 6140, rep)
    assert e.value.reasons == ['constants_mismatch'] and e.value.run_level


def test_the_keys_writer_refuses_what_rule_LA_cannot_produce(tmp_path):
    ok = keymod.GroupKey(counter=1, ks=bytes(16), accepted=False, choice=-1, alt_choice=3, rescue=0, margin5=np.float32(0.5),
                         margin8=np.float32(0.5), margin5_f64=0.5, prov='text', prev_used=False, t_complete_ns=5, flags=(), ncands=6)
    keymod.write_keys_npz(tmp_path / 'ok.npz', [ok])
    import dataclasses
    for bad in (dataclasses.replace(ok, choice=1), dataclasses.replace(ok, choice=0, alt_choice=2),
                dataclasses.replace(ok, accepted=True), dataclasses.replace(ok, rescue=1),
                dataclasses.replace(ok, margin5=np.float32(9.0), rescue=0)):
        with pytest.raises(ValueError):
            keymod.write_keys_npz(tmp_path / 'bad.npz', [bad])
