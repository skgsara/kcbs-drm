"""Step 8a, phase select, part 5: the input stage (LISTEN-SESSION-SPEC section 2, build check B15).

UT18  refusals: a frequency-block with valid false or partial true (listed, its programmes unused and counted in K, the other blocks of the
      frequency still read, n of m blocks measured), a keys file with a row of choice > 0 (legacy_choice), a groups file without the column
      mixed_rx (missing_column_mixed_rx), an untracked block manifest, a constants mismatch, a session-manifest.json hash mismatch;
      casting: counters to int64 and margins to float64 exactly, the test on the float32 value (4.999999523162842 is M8LO, 5.0 is M8HI)
B15   inputs: the input stage passes on the Dec-4 dry-run products (development data) and refuses a copy with one changed byte, a LAMBDA_MS
      mismatch, a frequency-block with valid false or partial true, a keys file with a row of choice > 0 and a groups file without mixed_rx
      (13.1 item 4); block manifests tracked and unchanged; session-manifest.json committed and its block hashes equal; every sha256 of
      report.json equals that of the file read; mixed_receiver_all per (block, frequency)

The trees are built by tests/step8a_support.py in a temporary local git repository (the tracked-and-unchanged checks read git): the block
manifests, session-manifest.json and listen-manifest.json are committed there, the replay outputs are not (OUTROOT). Expected values are the
spec's words and fixtures (keys-fields-dec4.json, fc19), independent counts, and the group dicts the trees were built from.
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step8a_support as S  # noqa: E402

from m1lib import contract, interface  # noqa: E402
from m1lib import listen_groups as G  # noqa: E402
from m1lib import listen_inputs as LI  # noqa: E402
from m1lib import listen_select as LS  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

TCX, HQ, MIX = 'music-TCX-heavy', 'music-HQ-heavy', 'music-mixed'


def freq(start, label, minutes, n_tiles, **kw):
    """One frequency of one block with one tile programme of n_tiles selectable windows (1 window of the programme)."""
    c_lo, _ = S.counter_span(start, 1)
    return dict(gs=S.programme_groups(c_lo, 1, S.tiles_n(n_tiles, n_s2=1, a1=2)), programmes=[S.programme_entry(start, 1, minutes, label)], **kw)


def base_blocks(overrides=None):
    """b1: 6140 and 3205 valid; b2: 6140 and 3205 valid. overrides: {(block, khz): extra kwargs of the frequency} (valid, partial, mutate...)."""
    plan = {('b1', 6140): ('2026-12-06T18:00:00Z', TCX, 60.0), ('b1', 3205): ('2026-12-06T18:00:00Z', HQ, 50.0),
            ('b2', 6140): ('2026-12-07T18:00:00Z', MIX, 40.0), ('b2', 3205): ('2026-12-07T18:00:00Z', TCX, 30.0)}
    blocks = {}
    for (b, khz), (start, label, minutes) in plan.items():
        extra = (overrides or {}).get((b, khz), {})
        blocks.setdefault(b, {})[khz] = freq(start, label, minutes, 4, **extra)
    return blocks


def refusal(night, **kw):
    with pytest.raises(Refusal) as e:
        night.read(**kw)
    return e.value


# ----------------------------------------------------------------------------------------------------------------
# the passing case
# ----------------------------------------------------------------------------------------------------------------
def test_B15_the_input_stage_reads_a_clean_night(tmp_path):
    night = S.Night(tmp_path, base_blocks())
    inp = night.read()
    assert inp.head == S.git(night.repo, 'rev-parse', 'HEAD').stdout.decode().strip()
    assert [(f.block_id, f.frequency_khz, f.measured) for f in inp.freq_blocks] == [('b1', 3205, True), ('b1', 6140, True), ('b2', 3205, True),
                                                                                    ('b2', 6140, True)]
    assert inp.n_of_m() == {3205: {'n': 2, 'm': 2, 'measured': ['b1', 'b2'], 'not_measured': []},
                            6140: {'n': 2, 'm': 2, 'measured': ['b1', 'b2'], 'not_measured': []}}
    assert inp.refused() == []
    assert all(len(f.programmes) == 1 and f.labels_available for f in inp.freq_blocks)
    # every sha256 recorded is the sha256 of the file read
    for bid, files in inp.replay_hashes().items():
        for name, sha in files.items():
            assert contract.sha256_file(night.out / bid / name) == sha
    p1 = LS.run_pass1(inp)
    assert p1.K == 4 and len(p1.used) == 4 and p1.total == 16


# ----------------------------------------------------------------------------------------------------------------
# UT18 - frequency-block refusals: listed, programmes unused and counted in K, the other blocks still read
# ----------------------------------------------------------------------------------------------------------------
def test_UT18_valid_false_is_refused_for_that_frequency_block_only(tmp_path):
    night = S.Night(tmp_path, base_blocks({('b2', 6140): dict(valid=False, reasons=['c1_spread:jl1edu-6140-20261206T180000Z'])}))
    inp = night.read()
    (r,) = inp.refused()
    assert (r.block_id, r.frequency_khz, r.measured, r.reasons) == ('b2', 6140, False, ['valid_false'])
    assert r.detail['report_reasons'] == ['c1_spread:jl1edu-6140-20261206T180000Z']
    # the other block of the same frequency and the other frequencies are read as usual; the session line states n of m blocks measured
    assert inp.n_of_m()[6140] == {'n': 1, 'm': 2, 'measured': ['b1'], 'not_measured': [{'block_id': 'b2', 'reasons': ['valid_false']}]}
    assert inp.n_of_m()[3205]['n'] == 2
    assert {(f.block_id, f.frequency_khz) for f in inp.freq_blocks if f.measured} == {('b1', 6140), ('b1', 3205), ('b2', 3205)}
    # its programmes count as unused (frequency_invalid) and in K
    p1 = LS.run_pass1(inp)
    assert p1.K == 4 and len(p1.used) == 3
    assert [(u['block_id'], u['frequency_khz'], u['reason']) for u in p1.unused] == [('b2', 6140, 'frequency_invalid')]
    assert [k for k in p1.allocation.a_p if k[0] == 'b2' and k[1] == 6140] == []


def test_UT18_partial_is_refused_no_file_exists_and_a_listed_labels_file_still_counts_in_K(tmp_path):
    night = S.Night(tmp_path, base_blocks({('b1', 3205): dict(partial=True, reasons=['stop_3h']), ('b2', 3205): dict(partial=True, labels='partial')}))
    inp = night.read()
    assert [(f.block_id, f.frequency_khz, f.reasons) for f in inp.refused()] == [('b1', 3205, ['partial']), ('b2', 3205, ['partial'])]
    assert inp.n_of_m()[3205]['n'] == 0 and inp.n_of_m()[3205]['m'] == 2 and inp.n_of_m()[6140]['n'] == 2
    # b1 3205 has no labels file at all (a partial frequency publishes no file): no programme to count; b2 3205 lists one
    p1 = LS.run_pass1(inp)
    assert p1.K == 2 + 1 and [u['reason'] for u in p1.unused] == ['frequency_invalid'] and len(p1.used) == 2
    assert not (night.out / 'b1' / 'groups_3205.csv').exists()


def test_UT18_valid_false_and_partial_together_list_both_reasons_in_order(tmp_path):
    night = S.Night(tmp_path, base_blocks({('b1', 6140): dict(partial=True, valid=False, reasons=['c1_spread:x'])}))
    (r,) = night.read().refused()
    assert r.reasons == ['valid_false', 'partial']


def test_UT18_legacy_choice_is_refused_for_that_frequency_block_and_counted_nowhere(tmp_path):
    night = S.Night(tmp_path, base_blocks({('b2', 3205): dict(mutate=[S.legacy_choice_row(1)])}))
    inp = night.read()
    (r,) = inp.refused()
    assert (r.block_id, r.frequency_khz, r.reasons) == ('b2', 3205, ['legacy_choice'])
    assert r.detail['legacy_choice_rows'] == 1 and r.table is None and r.mixed_receiver_all is None and r.admitted_counters is None
    assert inp.n_of_m()[3205]['n'] == 1 and inp.n_of_m()[6140]['n'] == 2
    p1 = LS.run_pass1(inp)
    assert [(u['block_id'], u['frequency_khz'], u['reason']) for u in p1.unused] == [('b2', 3205, 'frequency_invalid')]
    assert not any(inp.mixed_receiver_all()[i]['block_id'] == 'b2' and inp.mixed_receiver_all()[i]['frequency_khz'] == 3205
                   for i in range(len(inp.mixed_receiver_all()))), 'a refused file contributes no count'


def test_UT18_groups_file_without_mixed_rx_is_refused_and_mixed_rx_is_never_derived(tmp_path):
    night = S.Night(tmp_path, base_blocks({('b1', 6140): dict(mutate=[S.drop_groups_column('mixed_rx')])}))
    inp = night.read()
    (r,) = inp.refused()
    assert (r.block_id, r.frequency_khz, r.reasons) == ('b1', 6140, ['missing_column_mixed_rx'])
    assert r.table is None
    assert inp.n_of_m()[6140]['n'] == 1


def test_UT18_both_legacy_choice_and_a_missing_column_are_listed(tmp_path):
    night = S.Night(tmp_path, base_blocks({('b1', 6140): dict(mutate=[S.legacy_choice_row(0), S.drop_groups_column('mixed_rx'),
                                                                        S.drop_groups_column('edge')])}))
    (r,) = night.read().refused()
    assert r.reasons == ['legacy_choice', 'missing_column_edge', 'missing_column_mixed_rx']


def test_UT18_a_keys_file_without_margin8_is_refused(tmp_path):
    night = S.Night(tmp_path, base_blocks({('b1', 6140): dict(mutate=[S.drop_keys_field('margin8')])}))
    (r,) = night.read().refused()
    assert r.reasons == ['margin8_missing']


def test_UT18_a_report_without_an_entry_for_a_listed_frequency_is_not_recorded_and_not_a_refusal(tmp_path):
    night = S.Night(tmp_path, base_blocks())
    rpath = night.out / 'b2' / 'report.json'
    rep = json.loads(rpath.read_text())
    del rep['frequencies']['3205']
    rpath.write_bytes(contract.dumps_json(rep).encode('ascii'))
    # the report is now another file: re-issue the manifests that name it (committed again), as a replay that never wrote that frequency would
    night.report_sha['b2'] = contract.sha256_file(rpath)
    night.write_session()
    night.write_listen()
    night.commit_all()
    inp = night.read()
    assert inp.refused() == [] and [(f.block_id, f.frequency_khz) for f in inp.freq_blocks if f.absent] == [('b2', 3205)]


# ----------------------------------------------------------------------------------------------------------------
# UT18 - run-level refusals
# ----------------------------------------------------------------------------------------------------------------
def test_UT18_untracked_block_manifest_is_refused(tmp_path):
    night = S.Night(tmp_path, base_blocks(), untracked_manifest=['b2'])
    r = refusal(night)
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'not committed' in r.detail['what'] and r.detail['path'].endswith('b2/manifest.json')


def test_UT18_block_manifest_that_differs_from_head_is_refused(tmp_path):
    night = S.Night(tmp_path, base_blocks())
    mpath = night.m1 / 'blocks' / 'b1' / 'manifest.json'
    mpath.write_bytes(mpath.read_bytes() + b' ')
    r = refusal(night)
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'differs from HEAD' in r.detail['what']


def test_UT18_block_manifest_committed_with_another_hash_than_listen_manifest_names_is_refused(tmp_path):
    night = S.Night(tmp_path, base_blocks())
    mpath = night.m1 / 'blocks' / 'b1' / 'manifest.json'
    mpath.write_bytes(mpath.read_bytes() + b' ')
    night.commit_one(mpath)                                           # tracked and equal to HEAD, but not the file the manifests name
    r = refusal(night)
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'sha256 differs from listen-manifest.json' in r.detail['what']


@pytest.mark.parametrize('name,value', [('T_REF_MS', 1795934381233), ('C_REF', 44000001), ('W_MS', 600000), ('D_MS', 4500), ('LAMBDA_MS', 250),
                                        ('ACCEPT_MARGIN', 4.0)])
def test_UT18_constants_mismatch_in_report_json_including_lambda_ms(tmp_path, name, value):
    consts = dict(contract.CONSTANTS)
    consts[name] = value
    night = S.Night(tmp_path, base_blocks(), report_constants=consts)
    r = refusal(night)
    assert r.run_level and r.reasons == ['constants_mismatch'] and r.detail['report'][name] == value
    # the right constants are the ones of 2.2 item 3, typed from the spec
    assert dict(contract.CONSTANTS) == {'T_REF_MS': 1795934381232, 'C_REF': 44000000, 'W_MS': 300000, 'D_MS': 4000, 'LAMBDA_MS': 0,
                                        'ACCEPT_MARGIN': 5.0}


@pytest.mark.parametrize('cutoff', [{'base': 't_ref', 'D_MS': 4000, 'LAMBDA_MS': 250}, {'base': 't_ref', 'D_MS': 4500, 'LAMBDA_MS': 0},
                                    {'base': 'first', 'D_MS': 4000, 'LAMBDA_MS': 0}])
def test_UT18_units_sidecar_cutoff_mismatch_is_a_constants_mismatch(tmp_path, cutoff):
    night = S.Night(tmp_path, base_blocks({('b1', 6140): dict(mutate=[S.sidecar_cutoff(cutoff)])}))
    r = refusal(night)
    assert r.run_level and r.reasons == ['constants_mismatch'] and r.detail['sidecar'] == cutoff


def test_UT18_session_manifest_missing_untracked_or_changed_is_refused(tmp_path):
    # missing (the manifests that name it are committed, the file is not there)
    a = tmp_path / 'a'
    a.mkdir()
    night = S.Night(a, base_blocks(), commit=False)
    night.session_path.unlink()
    night.commit_all()
    r = refusal(night)
    assert r.run_level and r.reasons == ['session_manifest_missing']
    # not committed
    b = tmp_path / 'b'
    b.mkdir()
    r = refusal(S.Night(b, base_blocks(), untracked_session=True))
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'not committed' in r.detail['what']
    # edited after the commit
    c = tmp_path / 'c'
    c.mkdir()
    night = S.Night(c, base_blocks())
    night.session_path.write_bytes(night.session_path.read_bytes() + b' ')
    r = refusal(night)
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'differs from HEAD' in r.detail['what']
    # not of the shape of 4.9
    d = tmp_path / 'd'
    d.mkdir()
    night = S.Night(d, base_blocks(), commit=False)
    S.jwrite(night.session_path, {'version': 2, 'spec_sha256': S.SPEC_SHA, 'blocks': []})
    night.commit_all()
    r = refusal(night)
    assert r.run_level and r.reasons == ['session_manifest_malformed']


def test_UT18_session_manifest_block_hash_mismatch_is_refused(tmp_path):
    """A block of listen-manifest.json whose manifest_sha256 or report_sha256 differs from session-manifest.json, a block missing from it,
    a listen-manifest.json that names another session-manifest.json, and one that does not account for every block."""
    def variant(tag, edit):
        d = tmp_path / tag
        d.mkdir()
        night = S.Night(d, base_blocks(), commit=False)
        doc = json.loads(night.listen_path.read_text())
        edit(night, doc)
        S.jwrite(night.listen_path, doc)
        night.commit_all()
        return refusal(night)
    r = variant('m', lambda n, d: d['blocks'][0].update(manifest_sha256='0' * 64))
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'manifest_sha256 or report_sha256' in r.detail['what']
    r = variant('r', lambda n, d: d['blocks'][1].update(report_sha256='f' * 64))
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'manifest_sha256 or report_sha256' in r.detail['what']
    r = variant('s', lambda n, d: d.update(session_manifest_sha256='a' * 64))
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'another session-manifest.json sha256' in r.detail['what']
    r = variant('x', lambda n, d: d['blocks'].append({'block_id': 'b9', 'manifest_sha256': '1' * 64, 'report_sha256': '2' * 64}))
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'missing from session-manifest.json' in r.detail['what']
    r = variant('a', lambda n, d: d.update(analysis_spec_sha256='c' * 64))
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'pins another analysis spec sha256 than session-manifest.json' in r.detail['what']
    # a block that is neither listed nor omitted (a block cannot drop out after its numbers are seen)
    r = variant('d', lambda n, d: d['blocks'].pop())
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'not a partition' in r.detail['what']
    # an omitted block named with its reason is fine and not read
    d = tmp_path / 'ok'
    d.mkdir()
    night = S.Night(d, base_blocks(), listen_blocks=['b1'])
    inp = night.read()
    assert [b['block_id'] for b in inp.blocks] == ['b1'] and inp.omitted == [{'block_id': 'b2', 'reason': 'test: omitted'}]
    assert {f.block_id for f in inp.freq_blocks} == {'b1'}


def test_UT18_report_json_produced_against_another_spec_sha_than_the_one_pinned_is_refused(tmp_path):
    night = S.Night(tmp_path, base_blocks(), report_spec_sha='ab' * 32)
    r = refusal(night)
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'another spec sha256' in r.detail['what']


@pytest.mark.parametrize('name', ['groups_6140.csv', 'keys_6140.npz', 'units_6140.npz', 'units_6140.json', 'labels_6140.json', 'report.json'])
def test_B15_one_changed_byte_in_any_file_is_refused(tmp_path, name):
    night = S.Night(tmp_path, base_blocks())
    S.flip_byte(night.out / 'b1' / name, -2)
    r = refusal(night)
    assert r.run_level and r.reasons == ['manifest_mismatch']
    if name == 'report.json':
        assert r.detail['what'] == 'report.json differs from the report_sha256 of the manifests' and r.detail['block_id'] == 'b1'
    else:
        # the sha256 of the file read is not the one report.json lists (the sidecar of the units file names its npz: its own check)
        assert r.detail['what'] in ('outputs sha256', 'units npz_sha256') and r.detail.get('file', name) == name


def test_B15_the_constants_are_checked_even_when_the_report_has_no_entry_for_a_frequency(tmp_path):
    night = S.Night(tmp_path, base_blocks())
    rpath = night.out / 'b2' / 'report.json'
    rep = json.loads(rpath.read_text())
    rep['frequencies'] = {}
    rep['constants']['LAMBDA_MS'] = 250
    rpath.write_bytes(contract.dumps_json(rep).encode('ascii'))
    night.report_sha['b2'] = contract.sha256_file(rpath)
    night.write_session()
    night.write_listen()
    night.commit_all()
    r = refusal(night)
    assert r.run_level and r.reasons == ['constants_mismatch'] and r.detail['report']['LAMBDA_MS'] == 250


def test_B15_a_complete_in_group_without_a_keys_row_is_a_b6_mismatch(tmp_path):
    c_lo, _ = S.counter_span('2026-12-06T18:00:00Z', 1)
    night = S.Night(tmp_path, base_blocks({('b1', 6140): dict(mutate=[S.drop_keys_row(c_lo + 1)])}))     # c_lo + 1 is an S2 group
    r = refusal(night)
    assert r.run_level and 'B6' in r.detail['what'] and r.detail['mismatches']['row_set'] == [c_lo + 1]


def test_UT18_only_labels_that_begin_with_music_dash_are_programmes(tmp_path):
    f = freq('2026-12-06T18:00:00Z', TCX, 60.0, 4)
    f['programmes'] += [S.programme_entry('2026-12-06T19:00:00Z', 2, 10.0, 'speech'), S.programme_entry('2026-12-06T20:00:00Z', 2, 10.0, 'too-few-words'),
                        S.programme_entry('2026-12-06T21:00:00Z', 2, 10.0, 'musical'), S.programme_entry('2026-12-06T22:00:00Z', 2, 10.0, HQ)]
    night = S.Night(tmp_path, {'b1': {6140: f}})
    inp = night.read()
    assert [(p['start_utc'], p['label']) for p in inp.freq_blocks[0].programmes] == [('2026-12-06T18:00:00Z', TCX), ('2026-12-06T22:00:00Z', HQ)]
    assert LS.run_pass1(inp).K == 2


def test_B15_replay_files_that_contradict_each_other_are_refused_build_check_b6(tmp_path):
    c_lo, _ = S.counter_span('2026-12-06T18:00:00Z', 1)
    night = S.Night(tmp_path, base_blocks({('b1', 6140): dict(mutate=[S.keys_accepted(c_lo, False)])}))
    r = refusal(night)
    assert r.run_level and r.reasons == ['manifest_mismatch'] and 'B6' in r.detail['what'] and r.detail['mismatches']['accepted'] == [c_lo]


# ----------------------------------------------------------------------------------------------------------------
# UT18 - casting and strata
# ----------------------------------------------------------------------------------------------------------------
def test_UT18_counters_cast_to_int64_margins_exactly_and_the_test_is_on_the_float32_value(tmp_path):
    below = float(np.nextafter(np.float32(5.0), np.float32(0)))
    assert below == 4.999999523162842
    c_lo, _ = S.counter_span('2026-12-06T18:00:00Z', 1)
    mut = [S.keys_margin8(c_lo + 3, 4.999999523162842), S.keys_margin8(c_lo + 4, 5.0), S.keys_margin8(c_lo + 5, 5.000000476837158)]
    night = S.Night(tmp_path, {'b1': {6140: freq('2026-12-06T18:00:00Z', TCX, 60.0, 4, mutate=mut)}})
    # on disk: counters uint32, margins float32; after the read: int64 and float64 (exact widening)
    with np.load(night.out / 'b1' / 'keys_6140.npz') as z:
        assert z['counters'].dtype == np.uint32 and z['margin8'].dtype == np.float32
    inp = night.read()
    t = inp.freq_blocks[0].table
    assert t.counters.dtype == np.int64 and int(t.counters[0]) == c_lo
    kt = interface.read_frequency_block(night.out / 'b1', 6140, json.loads((night.out / 'b1' / 'report.json').read_text()),
                                        LI.GROUPS_REQUIRED).keys
    assert kt.counters.dtype == np.int64 and kt.margin8.dtype == np.float64
    i = int(np.flatnonzero(kt.counters == c_lo + 3)[0])
    assert kt.margin8[i] == 4.999999523162842 and float(kt.margin8_f32[i]) == kt.margin8[i], 'the widening is exact'
    pos = {int(c): k for k, c in enumerate(t.counters.tolist())}
    assert t.stratum[pos[c_lo + 3]] == G.STRATUM_LO, '4.999999523162842 is M8LO'
    assert t.stratum[pos[c_lo + 4]] == G.STRATUM_HI, '5.0 is M8HI'
    assert t.stratum[pos[c_lo + 5]] == G.STRATUM_HI
    # the window of the first tile: seven S1 groups, one M8LO among them; its role-1 words leave FILL and enter fill_m8lo
    (w0, *_) = [w for w in G.eligible_windows(t, c_lo, c_lo + 249) if w.c0 == c_lo]
    assert (w0.s1_m8hi, w0.s1_idle, w0.s1_m8lo) == (6, 0, 1)
    assert (w0.fill_slots, w0.fill_m8lo) == (2 * 6, 2 * 1)


def test_UT18_counters_above_int32_are_not_wrapped(tmp_path):
    base = 3_000_000_000
    gs = [S.grp(base + i, 'S1' if i % 5 else 'S2') for i in range(40)]
    night = S.Night(tmp_path, {'b1': {6140: dict(gs=gs, programmes=[])}})
    t = night.read().freq_blocks[0].table
    assert t.counters.dtype == np.int64 and t.counters.tolist() == list(range(base, base + 40))
    assert night.read().freq_blocks[0].first_counter == base and night.read().freq_blocks[0].last_counter == base + 39


def test_UT18_idle_provenance_is_its_own_stratum_and_m8_usable(tmp_path):
    c_lo, _ = S.counter_span('2026-12-06T18:00:00Z', 1)
    gs = S.programme_groups(c_lo, 1, {0: S.tile(n_s2=1, a1=2, stratum='idle'), 1: S.tile(n_s2=1, a1=2, stratum='lo')})
    night = S.Night(tmp_path, {'b1': {6140: dict(gs=gs, programmes=[S.programme_entry('2026-12-06T18:00:00Z', 1, 60.0, TCX)])}})
    inp = night.read()
    fb = inp.freq_blocks[0]
    # the csv margin8 of an idle group is empty (the +inf of the keys file is not written), prov is idle
    text = (night.out / 'b1' / 'groups_6140.csv').read_text().split('\n')
    cols = text[0].split(',')
    row = [r.split(',') for r in text[1:] if r and int(r.split(',')[0]) == c_lo][0]
    assert row[cols.index('prov')] == 'idle' and row[cols.index('margin8')] == ''
    ws = {w.c0: w for w in G.eligible_windows(fb.table, c_lo, c_lo + 249)}
    assert (ws[c_lo].s1_m8hi, ws[c_lo].s1_idle, ws[c_lo].s1_m8lo) == (0, 7, 0) and (ws[c_lo].fill_slots, ws[c_lo].fill_m8lo) == (14, 0)
    assert (ws[c_lo + 25].s1_m8hi, ws[c_lo + 25].s1_idle, ws[c_lo + 25].s1_m8lo) == (0, 0, 7) and (ws[c_lo + 25].fill_slots,
                                                                                                      ws[c_lo + 25].fill_m8lo) == (0, 14)


def test_UT18_mixed_receiver_all_counts_all_complete_in_groups_not_only_those_of_the_excerpts(tmp_path):
    c_lo, _ = S.counter_span('2026-12-06T18:00:00Z', 1)
    gs = S.programme_groups(c_lo, 1, S.tiles_n(3, n_s2=1, a1=2))
    for g in gs:
        if g['counter'] in (c_lo + 2, c_lo + 60, c_lo + 1):                  # c_lo + 1 is S2 (complete_in too), c_lo + 60 is an S6 row
            g['mixed_rx'] = 1
    night = S.Night(tmp_path, {'b1': {6140: dict(gs=gs, programmes=[S.programme_entry('2026-12-06T18:00:00Z', 1, 60.0, TCX)])}})
    inp = night.read()
    complete = sum(1 for g in gs if g['status'] in ('S1', 'S2'))
    # c_lo + 60 is an S6 row: not complete_in, not counted
    assert inp.mixed_receiver_all() == [{'block_id': 'b1', 'frequency_khz': 6140, 'mixed_receiver': 2, 'complete_in': complete}]
    (w0,) = [w for w in G.eligible_windows(inp.freq_blocks[0].table, c_lo, c_lo + 249) if w.c0 == c_lo]
    assert w0.mixed_receiver == 2


# ----------------------------------------------------------------------------------------------------------------
# B15 on the Dec-4 dry-run products (development data): passes, and refuses the damaged copies
# ----------------------------------------------------------------------------------------------------------------
KF = json.loads((S.FIX_LISTEN / 'keys-fields-dec4.json').read_text())
FC19 = json.loads((S.FIX_LISTEN / 'fc19-stage1d-small-checks.json').read_text())


@pytest.fixture(scope='module')
def dec4(tmp_path_factory):
    gs = S.dec4_groups()
    if gs is None:
        pytest.skip('the Dec-4 development transports are not restored under work/reflabel/keyed')
    base = tmp_path_factory.mktemp('dec4base')
    entry = S.write_frequency(base, 6140, gs, [])
    return base, entry, gs


def dec4_night(tmp_path, dec4, **extra):
    base, entry, _ = dec4
    return S.Night(tmp_path, {'dec4': {6140: dict(prebuilt=(base, entry), **extra)}})


def test_B15_dec4_products_pass_with_the_counts_of_the_fixtures(tmp_path, dec4):
    night = dec4_night(tmp_path, dec4)
    inp = night.read()
    fb = inp.freq_blocks[0]
    t = fb.table
    assert fb.measured and len(t) == KF['rows'] == 552 and (t.counters[0], t.counters[-1]) == tuple(KF['counter_range'])
    assert int((t.status == 1).sum()) == KF['accepted_groups'] == 506 and int((t.status == 2).sum()) == 46
    # 495 of the 506 accepted groups are M8HI, 11 are M8LO and none is idle (2.4, FC19)
    strata = KF['strata_among_accepted']
    assert (int((t.stratum == G.STRATUM_HI).sum()), int((t.stratum == G.STRATUM_LO).sum()), int((t.stratum == G.STRATUM_IDLE).sum())) == (
        strata['M8HI'], strata['M8LO'], strata['idle']) == (495, 11, 0)
    # one of 552 complete groups is mixed-receiver (FC19)
    m = FC19['mixed_receiver_dec4_merged']
    assert fb.mixed_receiver_all == {'mixed_receiver': m['mixed_receiver'], 'complete_in': m['complete_in']} == {'mixed_receiver': 1,
                                                                                                              'complete_in': 552}
    assert inp.n_of_m() == {6140: {'n': 1, 'm': 1, 'measured': ['dec4'], 'not_measured': []}}
    # the rescue field of the keys file equals the rule of ANALYSIS-SPEC 3.6 item 4 (no anomaly), and one group has alt_choice >= 1 (not a rescue)
    assert fb.detail == {} and fb.programmes == []


@pytest.mark.parametrize('what', ['byte', 'lambda', 'valid_false', 'partial', 'legacy', 'mixed_rx'])
def test_B15_dec4_damaged_copies_are_refused(tmp_path, dec4, what):
    """13.1 item 4: a copy with one changed byte, a LAMBDA_MS mismatch, a frequency-block with valid false or partial true, a keys file with a
    row of choice > 0 and a groups file without mixed_rx."""
    if what == 'byte':
        night = dec4_night(tmp_path, dec4)
        S.flip_byte(night.out / 'dec4' / 'keys_6140.npz', -3)
        r = refusal(night)
        assert r.run_level and r.reasons == ['manifest_mismatch']
    elif what == 'lambda':
        consts = dict(contract.CONSTANTS, LAMBDA_MS=500)
        base, entry, _ = dec4
        night = S.Night(tmp_path, {'dec4': {6140: dict(prebuilt=(base, entry))}}, report_constants=consts)
        r = refusal(night)
        assert r.run_level and r.reasons == ['constants_mismatch']
    elif what == 'valid_false':
        inp = dec4_night(tmp_path, dec4, valid=False, reasons=['c1_spread:edo-6140-20261204T220757Z']).read()
        assert [(f.reasons, f.measured) for f in inp.freq_blocks] == [(['valid_false'], False)]
    elif what == 'partial':
        inp = dec4_night(tmp_path, dec4, partial=True, reasons=['stop_3h']).read()
        assert [(f.reasons, f.measured) for f in inp.freq_blocks] == [(['partial'], False)]
    elif what == 'legacy':
        inp = dec4_night(tmp_path, dec4, mutate=[S.legacy_choice_row(7)]).read()
        assert [(f.reasons, f.measured) for f in inp.freq_blocks] == [(['legacy_choice'], False)]
    else:
        inp = dec4_night(tmp_path, dec4, mutate=[S.drop_groups_column('mixed_rx')]).read()
        assert [(f.reasons, f.measured) for f in inp.freq_blocks] == [(['missing_column_mixed_rx'], False)]


def test_6_1_programme_counter_span_is_the_ceiling_in_integer_arithmetic():
    """c_lo = C_REF + ceil((start_ms - T_REF_MS) / 1200), c_hi = c_lo + 250 windows - 1 (6.1), against an independent form of the ceiling over a
    range of window starts. (start_ms - T_REF_MS) is never a multiple of 1200 for a start with a whole second (T_REF_MS mod 200 is 32), so the
    +1199 of the spec and a +1200 would agree here; the form is tested on the values, not on that corner."""
    import calendar
    import time
    t0 = calendar.timegm(time.strptime('2026-12-05T00:00:00Z', '%Y-%m-%dT%H:%M:%SZ'))
    for k in range(0, 40 * 288, 7):                                  # every window start of 40 days, thinned
        start = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(t0 + 300 * k))
        c_lo, c_hi = LI.programme_counter_span(start, 3)
        x = 1000 * (t0 + 300 * k) - 1795934381232
        assert c_lo == 44000000 + -((-x) // 1200) and c_hi == c_lo + 749
        assert x % 1200 != 0
        assert 1795934381232 + 1200 * (c_lo - 44000000 - 1) < 1000 * (t0 + 300 * k) <= 1795934381232 + 1200 * (c_lo - 44000000)
