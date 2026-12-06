"""Step 4c, the inputs of the Dec-4 dry run (ANALYSIS-SPEC 6.9, 6.5 restore note): the check against fixture dev_inputs.json, the refusals
when a file is missing or differs, the skip rule of T12, and the dry-run manifest.

The refusal tests run on a small fake repository built under tmp_path (files of a few bytes with known sha256), so they do not need the
development data. The manifest tests read the committed fixture or a fake dev_inputs dict. The last section runs dryrun.prepare_arrivals
on synthetic cells built under tmp_path (a receipt, a cold-pass transport with its provenance, a dump, an E): the cold-pass state, the
check of the two dumps (C5), the Kd fallback into the coverage cells and the selection of cells, none of which can be told apart from a
wrong wiring on the real Dec-4 cells (identical dumps, own Kd in every cell)."""
import hashlib
import json

import numpy as np
import pytest

import step4c_support  # noqa: F401  (puts the tests directory and m1lib on sys.path)
from m1lib import dryrun
from m1lib.contract import Refusal

PAIR, FIVE = dryrun.PAIR, dryrun.FIVE
KINDS = ('wav', 'receipt', 'data_units_npz', 'provenance_json', 'msc_bin')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def content(stem, kind):
    return ('%s|%s' % (stem, kind)).encode()


def fake_repo(tmp_path, stems=FIVE, skip=()):
    """A repository root with the five input files of every cell in stems (small contents) and the matching dev_inputs dict."""
    cells = {}
    for stem in stems:
        entry = {'wav': 'work/streams/probe-2000/iq/%s.wav' % stem, 'receipt': 'work/dec04-pack/iq-receipts/%s.wav.json' % stem,
                 'wav_bytes': len(content(stem, 'wav'))}
        paths = dryrun.input_paths(stem, entry, tmp_path)
        for kind in KINDS:
            entry[dryrun.SHA_KEY[kind]] = sha(content(stem, kind))
            if (stem, kind) in skip:
                continue
            paths[kind].parent.mkdir(parents=True, exist_ok=True)
            paths[kind].write_bytes(content(stem, kind))
        cells[stem] = entry
    return cells


# ------------------------------------------------------------------------------------------------ the check

def test_a_complete_matching_input_set_passes_and_every_file_is_hashed(tmp_path):
    cells = fake_repo(tmp_path)
    check = dryrun.check_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    assert check.ok and check.checked == 25 and check.missing == [] and check.mismatched == [] and check.unlisted == []
    assert check.not_reproduced() == {} and check.describe() == ''
    assert dryrun.require_inputs(FIVE, repo=tmp_path, dev_inputs=cells).ok


def test_the_paths_are_the_ones_of_6_9(tmp_path):
    cells = fake_repo(tmp_path, PAIR[:1])
    p = dryrun.input_paths(PAIR[0], cells[PAIR[0]], tmp_path)
    s = PAIR[0]
    assert p['wav'] == tmp_path / 'work/streams/probe-2000/iq' / (s + '.wav')
    assert p['receipt'] == tmp_path / 'work/dec04-pack/iq-receipts' / (s + '.wav.json')
    assert p['data_units_npz'] == tmp_path / 'work/reflabel/keyed' / s / 'rx/transport/data_units.npz'
    assert p['provenance_json'] == tmp_path / 'work/reflabel/keyed' / s / 'rx/transport/provenance.json'
    assert p['msc_bin'] == tmp_path / 'work/reflabel/keyed' / s / 'rx/rf/msc.bin'


@pytest.mark.parametrize('kind', KINDS)
def test_a_missing_file_is_named_exactly_and_the_run_is_refused_as_dev_input_missing(tmp_path, kind):
    victim = PAIR[1]
    cells = fake_repo(tmp_path, skip={(victim, kind)})
    check = dryrun.check_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    path = str(dryrun.input_paths(victim, cells[victim], tmp_path)[kind])
    assert not check.ok and check.missing == [(victim, kind, path)] and check.mismatched == []
    text = check.describe()
    assert 'missing %s of cell %s: %s' % (kind, victim, path) in text
    # the victim is a cell of the pair, so everything of T12 that needs the pair is named as not reproduced
    assert sorted(check.not_reproduced()) == ['a3_what_if', 'dry_run_pair', 'five_cell_comparison', 'merged_batch_comparison']
    with pytest.raises(Refusal) as e:
        dryrun.require_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    assert e.value.reasons == ['dev_input_missing'] and e.value.run_level and path in e.value.detail['text']


def test_a_missing_cell_outside_the_pair_only_costs_the_five_cell_comparison(tmp_path):
    victim = 'edo-6140-20261204T214752Z'
    cells = fake_repo(tmp_path, skip={(victim, 'wav'), (victim, 'receipt')})
    check = dryrun.check_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    assert [m[:2] for m in check.missing] == [(victim, 'wav'), (victim, 'receipt')]
    assert list(check.not_reproduced()) == ['five_cell_comparison']
    assert dryrun.check_inputs(PAIR, repo=tmp_path, dev_inputs=cells).ok                    # the pair part still runs
    assert check.restricted(PAIR).ok and not check.restricted(FIVE).ok


@pytest.mark.parametrize('kind', KINDS)
def test_a_file_that_differs_is_a_dev_input_mismatch_with_both_hashes(tmp_path, kind):
    victim = PAIR[0]
    cells = fake_repo(tmp_path)
    path = dryrun.input_paths(victim, cells[victim], tmp_path)[kind]
    if kind == 'wav':
        path.write_bytes(content(victim, 'wav')[:-1] + b'X')                                   # same size, other bytes
    else:
        path.write_bytes(content(victim, kind) + b'!')
    check = dryrun.check_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    assert check.missing == [] and len(check.mismatched) == 1
    stem, k, p, want, got = check.mismatched[0]
    assert (stem, k, p) == (victim, kind, str(path)) and want == sha(content(victim, kind)) and got == sha(path.read_bytes()) != want
    with pytest.raises(Refusal) as e:
        dryrun.require_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    assert e.value.reasons == ['dev_input_mismatch'] and e.value.run_level
    assert want in e.value.detail['text'] and got in e.value.detail['text']


def test_a_wav_of_another_size_is_a_mismatch_named_wav_bytes(tmp_path):
    cells = fake_repo(tmp_path)
    path = dryrun.input_paths(PAIR[0], cells[PAIR[0]], tmp_path)['wav']
    path.write_bytes(path.read_bytes() + b'extra')
    check = dryrun.check_inputs(PAIR, repo=tmp_path, dev_inputs=cells)
    assert [(m[0], m[1]) for m in check.mismatched] == [(PAIR[0], 'wav_bytes')] and check.mismatched[0][3:] == (len(content(PAIR[0], 'wav')),
                                                                                                           len(content(PAIR[0], 'wav')) + 5)


def test_a_stem_that_dev_inputs_does_not_list_is_refused(tmp_path):
    cells = fake_repo(tmp_path, PAIR)
    with pytest.raises(Refusal) as e:
        dryrun.require_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    assert e.value.reasons == ['dev_input_mismatch'] and sorted(e.value.detail['unlisted']) == sorted(set(FIVE) - set(PAIR))


def test_missing_and_differing_files_together_give_both_reasons_in_order(tmp_path):
    cells = fake_repo(tmp_path, skip={(PAIR[0], 'msc_bin')})
    dryrun.input_paths(PAIR[1], cells[PAIR[1]], tmp_path)['receipt'].write_bytes(b'other')
    with pytest.raises(Refusal) as e:
        dryrun.require_inputs(PAIR, repo=tmp_path, dev_inputs=cells)
    assert e.value.reasons == ['dev_input_missing', 'dev_input_mismatch']


def test_the_check_reads_nothing_that_is_not_listed_and_does_not_create_files(tmp_path):
    cells = fake_repo(tmp_path)
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob('*'))
    dryrun.check_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob('*')) == before


# ------------------------------------------------------------------------------------------------ the skip rule of T12

def test_the_dry_run_skips_with_a_clear_reason_when_heavy_inputs_are_absent_and_runs_when_present(tmp_path):
    dry_run_gate = step4c_support.dry_run_gate
    cells = fake_repo(tmp_path, skip={(PAIR[0], 'wav')})
    check = dryrun.check_inputs(FIVE, repo=tmp_path, dev_inputs=cells)
    kind, msg = dry_run_gate(check, PAIR)
    assert kind == 'skip' and 'missing wav of cell %s' % PAIR[0] in msg and 'not reproduced (dry_run_pair)' in msg
    ok = tmp_path / 'ok'
    ok_cells = fake_repo(ok)
    assert dry_run_gate(dryrun.check_inputs(FIVE, repo=ok, dev_inputs=ok_cells), PAIR) == ('run', '')
    # a differing file is never a skip: it fails
    other = tmp_path / 'diff'
    cells = fake_repo(other)
    dryrun.input_paths(PAIR[1], cells[PAIR[1]], other)['data_units_npz'].write_bytes(b'x')
    kind, msg = dry_run_gate(dryrun.check_inputs(FIVE, repo=other, dev_inputs=cells), PAIR)
    assert kind == 'fail' and 'differs from dev_inputs.json' in msg


# ------------------------------------------------------------------------------------------------ the committed fixture and the manifest

def test_the_committed_dev_inputs_fixture_lists_the_five_cells_of_the_dry_run():
    cells = dryrun.load_dev_inputs()
    assert sorted(cells) == sorted(FIVE) and set(PAIR) <= set(cells)
    for stem, e in cells.items():
        assert e['wav'] == 'work/streams/probe-2000/iq/%s.wav' % stem and e['receipt'] == 'work/dec04-pack/iq-receipts/%s.wav.json' % stem
        assert isinstance(e['wav_bytes'], int) and all(len(e[k]) == 64 for k in dryrun.SHA_KEY.values())
    assert cells['jl1edu-6140-20261204T220059Z']['wav_sha256'] == '0e4a4a38202422ab044e969f0a3bacc080b05d1fab858272b1f6b31ec697ee16'
    assert cells['jl1edu-6140-20261204T220059Z']['data_units_npz_sha256'] == \
        '90d2bb97d12efb654bd2ee14b2d76eaf923e418fb97879f2061a350fbe14e1a9'
    assert cells['jl1edu-6140-20261204T220059Z']['msc_bin_sha256'] == '9b0e96a678ceb6cff833a16c79ef6e37f86ed49f81d5e9dff628a1fcfc6772cb'


def test_the_dry_run_manifest_has_the_keys_of_1_6_and_only_cells_inside_the_span():
    m = dryrun.dry_run_manifest()
    assert sorted(m) == ['block_id', 'cells', 'end_utc', 'frequencies_khz', 'manifest_version', 'start_end_sha256', 'start_utc']
    assert m['manifest_version'] == 1 and m['block_id'] == '20261204T220000Z' and m['start_utc'] == '2026-12-04T22:00:00Z'
    assert m['end_utc'] == '2026-12-04T22:30:00Z' and m['frequencies_khz'] == [6140] and m['start_end_sha256'] is None
    assert [c['stem'] for c in m['cells']] == sorted(PAIR)
    for c in m['cells']:
        assert sorted(c) == ['khz', 'receipt_sha256', 'site', 'stem', 'timing_csv_sha256', 'wav_bytes', 'wav_sha256']
        assert c['timing_csv_sha256'] is None and c['khz'] == 6140 and c['site'] == c['stem'].split('-')[0]
    json.dumps(m)
    # the five-cell comparison set has a cell stamped 21:47:52, outside the span: it cannot be a manifest (1.6 rule 1)
    with pytest.raises(ValueError, match='outside the span'):
        dryrun.dry_run_manifest(FIVE)


def test_the_dry_run_sidecar_cells_come_from_dev_inputs_with_a_null_timing_csv():
    side = dryrun.sidecar_cells(PAIR)
    cells = dryrun.load_dev_inputs()
    assert [c['stem'] for c in side] == sorted(PAIR)
    for c in side:
        e = cells[c['stem']]
        assert c == {'stem': c['stem'], 'wav_sha256': e['wav_sha256'], 'receipt_sha256': e['receipt_sha256'], 'timing_csv_sha256': None,
                     'data_units_npz_sha256': e['data_units_npz_sha256'], 'msc_bin_sha256': e['msc_bin_sha256']}


def test_importing_the_dryrun_module_reads_no_input():
    import subprocess
    import sys
    code = ('import sys; sys.path.insert(0, %r); import m1lib.dryrun; '
            'print([m for m in ("group_text_keys", "group_key_audit", "group_store") if m in sys.modules])' % str(step4c_support.M1))
    assert subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True).stdout.strip() == '[]'


# ------------------------------------------------------------------------------------------------ the manifest span [B0, B1) (1.6 rule 1)

def fake_dev_inputs(stems):
    return {s: {'wav_bytes': 10, 'wav_sha256': 'a' * 64, 'receipt_sha256': 'b' * 64} for s in stems}


@pytest.mark.parametrize('stem,inside', [
    ('jl1edu-6140-20261204T215959Z', False),          # one second before B0
    ('jl1edu-6140-20261204T220000Z', True),           # exactly B0: the span is closed below
    ('edo-6140-20261204T222959Z', True),              # one second before B1
    ('edo-6140-20261204T223000Z', False),             # exactly B1: the span is open above
    ('edo-6140-20261204T223001Z', False),
])
def test_the_manifest_span_is_closed_at_B0_and_open_at_B1(stem, inside):
    stems = (stem,)
    if inside:
        m = dryrun.dry_run_manifest(stems, dev_inputs=fake_dev_inputs(stems))
        assert [c['stem'] for c in m['cells']] == [stem]
    else:
        with pytest.raises(ValueError, match='outside the span'):
            dryrun.dry_run_manifest(stems, dev_inputs=fake_dev_inputs(stems))


# ------------------------------------------------------------------------------------------------ prepare_arrivals on synthetic cells

KD_NS = 3700000000
SAMPLES = 48000 * 3600                                           # a one hour wav at 48 kHz
STEM_A, STEM_B = 'jl1edu-6140-20261204T220059Z', 'jl1edu-6140-20261204T222105Z'         # the same site and frequency: siblings
STEM_C = 'edo-6140-20261204T220757Z'


def counter_ns(c):
    return (1795934381232 + 1200 * (c - 44000000)) * 1000000


class MiniCell:
    """One synthetic cell under tmp_path: ten groups of three units (30 units, above KD_MIN_UNITS = 20) whose four packets each sit at
    record 4 k + q of the dump, a receipt whose first and last timestamp pair define a receipt-linear map, the cold-pass files
    (rf/msc.bin, transport/data_units.npz, transport/provenance.json), a timing msc.bin that is a byte copy and the E of the timing pass
    (every packet of unit k read at the sample whose mapped time is T(c) + 400 p ms + Kd + a jitter below 1 ms)."""

    def __init__(self, root, stem, c0, kd_ns=KD_NS):
        self.stem, self.kd_ns, n_groups = stem, kd_ns, 10
        self.first_ns = counter_ns(c0) - 60 * 10 ** 9
        self.last_ns = self.first_ns + 3600 * 10 ** 9
        n_units = 3 * n_groups
        self.counters = np.repeat(np.arange(c0, c0 + n_groups, dtype=np.int64), 3)
        self.phases = np.tile(np.arange(3, dtype=np.uint8), n_groups)
        self.rx = root / 'work' / 'reflabel' / 'keyed' / stem / 'rx'
        (self.rx / 'rf').mkdir(parents=True)
        (self.rx / 'transport').mkdir()
        self.msc = self.rx / 'rf' / 'msc.bin'
        self.msc.write_bytes(bytes((i + c0) % 251 for i in range(4 * n_units * 732)))      # a content of its own per cell
        du = (np.arange(n_units * 716, dtype=np.int64) % 256).astype(np.uint8).reshape(n_units, 716)
        np.savez(self.rx / 'transport' / 'data_units.npz', counters=self.counters, phases=self.phases, du=du)
        prov, E = {}, np.zeros(4 * n_units, np.int64)
        for k in range(n_units):
            c, p = int(self.counters[k]), int(self.phases[k])
            target = counter_ns(c) + 400 * p * 10 ** 6 + kd_ns + (k * 7919 % 1000) * 1000
            s = int(round((target - self.first_ns) * 48000 / 10 ** 9))
            for q in range(4):
                prov['%d,%d,%d' % (c, p, q)] = [[str(self.msc), 4 * k + q]]
                E[4 * k + q] = s
        (self.rx / 'transport' / 'provenance.json').write_text(json.dumps(prov))
        self.E = E
        receipt_dir = root / 'work' / 'dec04-pack' / 'iq-receipts'
        receipt_dir.mkdir(parents=True, exist_ok=True)
        (receipt_dir / ('%s.wav.json' % stem)).write_text(json.dumps({
            'sample_pairs': SAMPLES, 'max_abs_timestamp_jump_ns': 1000,
            'first_timestamp_sample_and_unix_ns': [0, self.first_ns], 'last_timestamp_sample_and_unix_ns': [SAMPLES, self.last_ns]}))
        self.timing_msc = root / 'timing' / stem / 'msc.bin'
        self.timing_msc.parent.mkdir(parents=True)
        self.timing_msc.write_bytes(self.msc.read_bytes())

    def mapped(self, s):
        return self.first_ns + (int(s) * (self.last_ns - self.first_ns)) // SAMPLES

    def own_kd(self):
        """Lower median of K_ns = M(E[rec(u)]) - (T(c) + 400 p) * 10^6 over the 30 units, written out again."""
        k = sorted(self.mapped(self.E[4 * i + 3]) - counter_ns(int(c)) - 400 * int(p) * 10 ** 6
                   for i, (c, p) in enumerate(zip(self.counters, self.phases)))
        return k[(len(k) - 1) // 2]


def prepare(root, cells, E=None, timing=None):
    E = E if E is not None else {c.stem: c.E for c in cells}
    timing = timing if timing is not None else {c.stem: c.timing_msc for c in cells}
    return dryrun.prepare_arrivals([c.stem for c in cells], E, timing, repo=root)


def test_a_synthetic_cell_is_E_based_with_its_own_Kd_and_the_coverage_cell_is_its_clock_span(tmp_path):
    a = MiniCell(tmp_path, STEM_A, 44406093)
    res = prepare(tmp_path, [a])
    arr, prep = res.arrivals[STEM_A], res.preps[STEM_A]
    assert prep.e_valid and arr.e_valid and arr.e_reasons == [] and arr.kd_source == 'own' and arr.kd_flags == []
    assert arr.kd_ns == arr.own_kd_ns == a.own_kd() and abs(arr.kd_ns - KD_NS) < 1000000
    assert arr.n_e_units == 30 and set(arr.tier.tolist()) == {2} and len(arr.counters) == 30            # receipt-linear map: tier A2
    assert [(c.stem, c.kd_ns) for c in res.coverage_cells] == [(STEM_A, arr.kd_ns)]
    assert res.coverage_cells[0].spans == [(a.first_ns, a.last_ns)] == res.clocks[STEM_A].spans()


def test_a_timing_msc_that_differs_from_the_cold_pass_msc_voids_E_as_check_C5_says(tmp_path):
    """C5 compares the msc.bin of the timing pass with the cold pass's: a difference voids E for the cell (tier A3, reason
    msc_identity_fail). The dumps of the dry run are identical, so only a planted difference shows that the right two files are compared."""
    a = MiniCell(tmp_path, STEM_A, 44406093)
    other = bytearray(a.msc.read_bytes())
    other[1000] ^= 1
    a.timing_msc.write_bytes(bytes(other))
    arr = prepare(tmp_path, [a]).arrivals[STEM_A]
    assert arr.e_valid is False and arr.e_reasons == ['msc_identity_fail'] and set(arr.tier.tolist()) == {3}
    assert arr.n_e_units == 0 and arr.own_kd_ns is None and arr.kd_source == 'prior' and arr.kd_ns == 3720000000 and arr.kd_flags == ['kd_prior']


def test_identical_timing_and_cold_dumps_pass_and_an_absent_timing_dump_is_not_applicable(tmp_path):
    a = MiniCell(tmp_path, STEM_A, 44406093)
    assert prepare(tmp_path, [a]).preps[STEM_A].cell.msc_identity == 'pass'
    ghost = tmp_path / 'timing' / 'no-such-dump' / 'msc.bin'
    res = prepare(tmp_path, [a], timing={STEM_A: ghost})
    assert res.preps[STEM_A].cell.msc_identity == 'not_applicable'
    assert res.arrivals[STEM_A].e_valid is False and res.arrivals[STEM_A].e_reasons == ['msc_identity_not_applicable']


def test_the_dumps_compared_are_the_cold_pass_one_and_the_one_of_the_cell_given(tmp_path):
    """Two cells, the timing dump of A is B's (a different file): A fails C5 and B, given its own, passes."""
    a, b = MiniCell(tmp_path, STEM_A, 44406093), MiniCell(tmp_path, STEM_B, 44406500)
    swapped = {STEM_A: b.timing_msc, STEM_B: b.timing_msc}
    res = prepare(tmp_path, [a, b], timing=swapped)
    assert res.preps[STEM_A].cell.msc_identity == 'fail' and res.preps[STEM_B].cell.msc_identity == 'pass'


@pytest.mark.parametrize('how,state', [('absent', 'no_lock'), ('empty', 'no_lock'), ('size', 'cold_pass_failed'),
                                       ('transport', 'cold_pass_failed')])
def test_a_cell_whose_cold_pass_is_not_ok_is_refused_with_its_state(tmp_path, how, state):
    """The dry run has no such cell: a state other than ok stops the arrival chain with a ValueError that names the cell and the state."""
    a = MiniCell(tmp_path, STEM_A, 44406093)
    if how == 'absent':
        a.msc.unlink()
    elif how == 'empty':
        a.msc.write_bytes(b'')
    elif how == 'size':
        a.msc.write_bytes(a.msc.read_bytes()[:-1])
    else:
        (a.rx / 'transport' / 'data_units.npz').unlink()
    with pytest.raises(ValueError, match='cell %s: cold pass state %s' % (STEM_A, state)):
        prepare(tmp_path, [a])


def test_a_cell_without_E_takes_the_sibling_Kd_and_the_coverage_cell_carries_the_resolved_Kd(tmp_path):
    """2.4: a cell with no E-based units has no own Kd; the Kd of the OTHER cell of the same site and frequency stands in (source
    sibling). The coverage cell of the dry run is built from the RESOLVED Kd (the one the arrivals use), never from the own Kd (None)."""
    a, b = MiniCell(tmp_path, STEM_A, 44406093), MiniCell(tmp_path, STEM_B, 44406500, kd_ns=KD_NS + 20000000)
    res = prepare(tmp_path, [a, b], E={STEM_A: a.E, STEM_B: None})
    assert res.arrivals[STEM_A].kd_source == 'own' and res.arrivals[STEM_B].kd_source == 'sibling'
    assert res.arrivals[STEM_B].own_kd_ns is None and res.arrivals[STEM_B].kd_ns == res.arrivals[STEM_A].kd_ns == a.own_kd()
    assert [(c.stem, c.kd_ns) for c in res.coverage_cells] == [(STEM_A, a.own_kd()), (STEM_B, a.own_kd())]
    assert res.arrivals[STEM_B].e_reasons == ['no_timing_pass'] and set(res.arrivals[STEM_B].tier.tolist()) == {3}


def test_the_block_fallback_comes_from_the_other_site_when_no_sibling_exists(tmp_path):
    a, c = MiniCell(tmp_path, STEM_A, 44406093), MiniCell(tmp_path, STEM_C, 44406500)
    res = prepare(tmp_path, [a, c], E={STEM_A: None, STEM_C: c.E})
    assert res.arrivals[STEM_A].kd_source == 'block' and res.arrivals[STEM_A].kd_ns == c.own_kd()
    assert [(x.stem, x.kd_ns) for x in res.coverage_cells] == [(STEM_A, c.own_kd()), (STEM_C, c.own_kd())]


def test_sources_and_coverage_default_to_every_cell_sorted_and_a_given_list_selects_and_keeps_its_order(tmp_path):
    a, b = MiniCell(tmp_path, STEM_A, 44406093), MiniCell(tmp_path, STEM_B, 44406500)
    res = prepare(tmp_path, [b, a])                                                       # prepared in the other order
    assert [x.stem for x in res.sources()] == [STEM_A, STEM_B]                             # sorted by stem
    assert [x.stem for x in res.sources([STEM_B])] == [STEM_B] and [x.stem for x in res.sources([STEM_B, STEM_A])] == [STEM_B, STEM_A]
    assert [x.stem for x in res.coverage()] == [STEM_B, STEM_A]                            # the order of the cells given
    assert [x.stem for x in res.coverage([STEM_A])] == [STEM_A] and [x.stem for x in res.coverage([STEM_B])] == [STEM_B]
    assert res.sources([STEM_A])[0] is res.arrivals[STEM_A] and res.coverage([STEM_A])[0].stem == STEM_A
