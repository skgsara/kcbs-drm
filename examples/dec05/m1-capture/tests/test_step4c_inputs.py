"""Step 4c, the inputs of the Dec-4 dry run (ANALYSIS-SPEC 6.9, 6.5 restore note): the check against fixture dev_inputs.json, the refusals
when a file is missing or differs, the skip rule of T12, and the dry-run manifest.

The refusal tests run on a small fake repository built under tmp_path (files of a few bytes with known sha256), so they do not need the
development data. The last tests read the committed fixture only."""
import hashlib
import json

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
