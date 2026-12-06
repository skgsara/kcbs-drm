"""Step 3, receiver_m8.py against the PINNED receiver (ANALYSIS-SPEC T21, LISTEN-SESSION-SPEC B13 and UT23, the FC18 runs).

The receiver under test is the real pinned examples/dec04/scheduler/scheduler.py schedule() on the development span dev0448
(counters 43679422 to 43680000, 564 groups, 502 accepted: the span of the FC18 fixtures of LISTEN-SESSION-SPEC), with the
output of the real pinned solver chain stored as text in tests/data/step3_solver_records.json (base, and one run per
perturbation of ks[11..15]: XOR 0x55 in 23 groups ('span'), XOR 0x55 in the 16 groups that carry all 155 SOLVED slots
('solved'), seeded random bytes in the 23 groups ('rand'), zeros in the 23 groups ('zero'), and seeded random bytes and zeros
in the 16 SOLVED-bearing groups ('solved_rand', 'solved_zero', for UT23 on groups that carry SOLVED slots)). The solver records are inputs
of the pinned scheduler; every expected value below comes from the FC18 fixtures (results/spec-evidence/listen/), the spec text,
slot arithmetic done here, or the pinned solver run as a black box, never from the wrapper's own output.

The development sets store no usable margin8 (LISTEN-SESSION-SPEC 15), so the strata of the FC18 runs are DECLARED: the perturbed
groups are the M8LO groups. test_B13_real_margin8_* use the margin8 the pinned solver gives on the real rows instead.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step3_support as S  # noqa: E402

import receiver_m8 as rm  # noqa: E402

_why = S.dev_missing()
if _why is None and not (S.REPO / 'work' / 'venv311' / 'bin' / 'python').is_file():
    _why = 'work/venv311/bin/python (the interpreter of the pinned receiver, LISTEN-SESSION-SPEC 3.3) is missing'
pytestmark = pytest.mark.skipif(_why is not None, reason=_why or '')

FILL, SOLVED, CONCEAL, EXACT = 'fill', 'solved', 'conceal', 'exact'
SPAN_RUNS = {'span': ('xor', S.SPAN_POSITIONS), 'solved': ('xor', S.SOLVED_POSITIONS),
             'rand': ('random', S.SPAN_POSITIONS), 'zero': ('zero', S.SPAN_POSITIONS),
             'solved_rand': ('random', S.SOLVED_POSITIONS), 'solved_zero': ('zero', S.SOLVED_POSITIONS)}
JOBS = [
    dict(name='base', tag='base', mode='none', positions=[], wrap_m8lo_positions=S.SOLVED_POSITIONS),
    dict(name='span', tag='span', mode='xor', positions=S.SPAN_POSITIONS),
    dict(name='solved', tag='solved', mode='xor', positions=S.SOLVED_POSITIONS),
    dict(name='rand', tag='rand', mode='random', positions=S.SPAN_POSITIONS),
    dict(name='zero', tag='zero', mode='zero', positions=S.SPAN_POSITIONS),
    dict(name='solved_rand', tag='solved_rand', mode='random', positions=S.SOLVED_POSITIONS),
    dict(name='solved_zero', tag='solved_zero', mode='zero', positions=S.SOLVED_POSITIONS),
    dict(name='plant', tag='base', mode='none', positions=[], plant_first_fill_group=0xA5),
]


# ----------------------------------------------------------------------------------------------------------------
# fixtures: the pinned receiver on the span, once per process, in its own interpreter (work/venv311, numpy 1.26.4: the pinned
# solved-word builder does not run on numpy 2); the wrapper is then applied here, under the interpreter of the tests
# ----------------------------------------------------------------------------------------------------------------
class Run:
    def __init__(self, out_dir, name):
        d = Path(out_dir)
        z = np.load(d / (name + '.npz'))
        self.name = name
        self.frames, self.keep = z['frames'], z['keep']
        self.rows = [tuple(r) for r in json.loads((d / (name + '.rows.json')).read_text())]
        self.meta = json.loads((d / (name + '.meta.json')).read_text())
        self.first = self.meta['first']
        ks = None if self.meta['mode'] == 'none' else S.perturbed_ks(self.meta['mode'], self.meta['positions'])
        if 'planted_counter' in self.meta:
            ks = S.perturbed_ks('none', [])
            pos = int(np.flatnonzero(S.span_arrays()[0] == self.meta['planted_counter'])[0])
            ks[pos, 11:16] ^= np.uint8(0xA5)
        self.K = S.build_K(ks)
        assert self.K['first'] == self.first

    def load_wrapped(self, d, suffix):
        d = Path(d)
        z = np.load(d / ('%s.%s.npz' % (self.name, suffix)))
        rows = [tuple(r) for r in json.loads((d / ('%s.%s.rows.json' % (self.name, suffix))).read_text())]
        return z['frames'], z['keep'], rows, json.loads((d / ('%s.%s.report.json' % (self.name, suffix))).read_text())


@pytest.fixture(scope='module')
def out_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp('step3_runner')
    jobs = d / 'jobs.json'
    jobs.write_text(json.dumps(JOBS))
    env = dict(os.environ, PYTHONHASHSEED='0', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    venv = S.REPO / 'work' / 'venv311' / 'bin' / 'python'
    p = subprocess.run([str(venv), str(S.HERE / 'step3_runner.py'), str(d / 'out'), str(jobs)], env=env, capture_output=True, text=True,
                       cwd=str(S.REPO))
    assert p.returncode == 0, p.stderr[-3000:]
    return d / 'out'


@pytest.fixture(scope='module')
def runs(out_dir):
    return {j['name']: Run(out_dir, j['name']) for j in JOBS}


@pytest.fixture(scope='module')
def base(runs):
    return runs['base']


def wrapped(run, m8lo, **kw):
    facts = S.facts_for(run.K, m8lo, **kw)
    return rm.wrap_schedule(run.frames, run.keep, run.rows, facts), facts


def pert_counters(runs, tag):
    return S.counters_at(runs['base'].K, SPAN_RUNS[tag][1])


def decision_view(rows):
    """The decision of every slot: slot, counter, role and treatment. The reason text of a slot the pinned policy concealed on its
    own ('hidden_v3_reject' and the like) and the evidence columns are the solver's log, not decisions; the wrapper's own
    concealments carry a reason that is a function of the role alone (tested in test_step3_wrapper.py)."""
    return [(r[0], r[2], r[3], r[13]) for r in rows]


# ----------------------------------------------------------------------------------------------------------------
# the harness reproduces the FC18 base numbers of the pinned receiver
# ----------------------------------------------------------------------------------------------------------------
def test_B13_pinned_receiver_on_the_span_reproduces_the_fc18_base_counts(runs):
    solved = S.fc18('fc18-wrapper-invariance-perturbed-solved-groups.json')
    span = S.fc18('fc18-wrapper-invariance-perturbed-span.json')
    b = runs['base']
    assert len(b.K['counters']) == solved['n_groups'] == span['n_groups'] == 564
    assert int(b.K['accepted'].sum()) == solved['n_accepted'] == 502
    assert int(b.keep.sum()) == solved['kept_slots_base'] == span['kept_slots_base'] == 8059
    n_solved = sum(1 for r in b.rows if r[13] == SOLVED)
    assert n_solved == solved['solved_slots_total']['base'] == span['solved_slots_total']['base'] == 155
    # the slots the receiver as built keeps are exactly its EXACT, FILL and SOLVED rows
    assert int(b.keep.sum()) == sum(1 for r in b.rows if r[13] in (EXACT, FILL, SOLVED))
    # the perturbed groups of the two runs are the ones the fixtures count
    assert len(S.SPAN_POSITIONS) == span['n_perturbed_groups'] == 23 and len(S.SOLVED_POSITIONS) == solved['n_perturbed_groups'] == 16
    groups_with_solved = {r[2] for r in b.rows if r[13] == SOLVED}
    assert groups_with_solved == set(S.counters_at(b.K, S.SOLVED_POSITIONS))


# ----------------------------------------------------------------------------------------------------------------
# T21 / B13: no M8LO group -> the receiver as built passes through, slot by slot, byte for byte
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('kind', ['all_m8hi', 'all_idle', 'boundary_5.0'])
def test_T21_real_span_without_m8lo_groups_is_unchanged(runs, base, tmp_path, kind):
    if kind == 'all_m8hi':
        facts = S.facts_for(base.K, ())
    elif kind == 'all_idle':
        facts = S.facts_for(base.K, (), idle_counters=[int(c) for c in base.K['counters']])
    else:
        facts = S.facts_for(base.K, (), margin_hi=5.0)              # every accepted group exactly on the threshold: M8HI
    out = rm.wrap_schedule(base.frames, base.keep, base.rows, facts)
    assert out.frames.tobytes() == base.frames.tobytes()
    assert out.keep.tobytes() == base.keep.tobytes()
    assert [tuple(r) for r in out.rows] == [tuple(r) for r in base.rows]
    assert out.report['slots_cut'] == 0 and out.report['m8lo_counters'] == []
    assert S.g192_sha256(out.frames, out.keep, tmp_path) == S.g192_sha256(base.frames, base.keep, tmp_path)
    assert out.report['S1_m8hi'] + out.report['S1_idle'] == 502 == int(base.K['accepted'].sum())


def test_T21_schedule_wrapped_is_the_pinned_scheduler_followed_by_the_wrapper_in_both_interpreters(base, out_dir):
    """receiver_m8.schedule_wrapped (run under the pinned receiver's interpreter) equals wrap_schedule applied here, under the
    test interpreter, to the output of the pinned scheduler: the wrapper is deterministic across numpy 1.26.4 and numpy 2."""
    m8lo = S.counters_at(base.K, S.SOLVED_POSITIONS)
    here = rm.wrap_schedule(base.frames, base.keep, base.rows, S.facts_for(base.K, m8lo))
    for suffix in ('wrapped', 'sw'):
        f, k, rows, rep = base.load_wrapped(out_dir, suffix)
        assert f.tobytes() == here.frames.tobytes() and k.tobytes() == here.keep.tobytes(), suffix
        assert rows == [tuple(r) for r in json.loads(json.dumps([list(x) for x in here.rows]))], suffix
        assert rep == json.loads(json.dumps(here.report, sort_keys=True)), suffix
    assert here.report['slots_cut'] == 246


# ----------------------------------------------------------------------------------------------------------------
# B13 and the FC18 runs: invariance with and without the wrapper, against the fixture numbers
# ----------------------------------------------------------------------------------------------------------------
def _breakdown_without_wrapper(base_run, pert_run, m8lo_set):
    """Slots that differ between the base and the perturbed run of the receiver as built, by (stratum, role, treatment:reason),
    the way the FC18 fixture counts them, from slot arithmetic."""
    d = S.differing_slots(base_run.frames, base_run.keep, pert_run.frames, pert_run.keep)
    by_slot = {r[0]: r for r in base_run.rows}
    cnt = {}
    for n in d.tolist():
        c, role = S.slot_identity(base_run.first, n)
        r = by_slot[n]
        assert (r[2], r[3]) == (c, role)
        key = ('M8LO' if c in m8lo_set else 'other', role, '%s:%s' % (r[13], r[14]))
        cnt[key] = cnt.get(key, 0) + 1
    return d, cnt


def _fixture_breakdown(d):
    return {S.parse_fc18_key(k): v for k, v in d.items()}


def _cut_by(report):
    out = {}
    for k, v in report['slots_cut_by'].items():
        role, t, why = k.split(':')
        out[(int(role[4:]), t, why)] = v
    return out


@pytest.mark.parametrize('tag,fixture', [('span', 'fc18-wrapper-invariance-perturbed-span.json'),
                                         ('solved', 'fc18-wrapper-invariance-perturbed-solved-groups.json')])
def test_B13_fc18_perturbation_runs_with_and_without_the_wrapper(runs, tag, fixture):
    fx = S.fc18(fixture)
    b, p = runs['base'], runs[tag]
    m8lo = pert_counters(runs, tag)
    m8lo_set = set(m8lo)
    # the perturbation touched only ks[11..15] of the declared groups
    diff_ks = np.flatnonzero((b.K['ks16'] != p.K['ks16']).any(axis=1))
    assert [int(b.K['counters'][i]) for i in diff_ks.tolist()] == sorted(m8lo)
    assert not (b.K['ks16'] != p.K['ks16'])[:, :11].any() and not (b.K['ks16'] != p.K['ks16'])[:, 16:].any()
    # without the wrapper the receiver as built changes slots (the FC18 'without_wrapper' block)
    d, cnt = _breakdown_without_wrapper(b, p, m8lo_set)
    assert not fx['without_wrapper']['identical'] and len(d) > 0
    exp = _fixture_breakdown(fx['differing_slots_without_wrapper_by_group_role_decision'])
    assert cnt == exp
    n_keep_diff = int((b.keep != p.keep).sum())              # the FC18 script counts keep decisions when they differ, else frames
    assert (n_keep_diff if n_keep_diff else len(d)) == fx['without_wrapper']['slots_differing']
    # with the wrapper no slot differs
    wb, _ = wrapped(b, m8lo)
    wp, _ = wrapped(p, m8lo)
    assert len(S.differing_slots(wb.frames, wb.keep, wp.frames, wp.keep)) == fx['with_wrapper']['slots_differing'] == 0
    assert fx['with_wrapper']['identical']
    # the decisions (treatment of every row) and every byte of the frame array, kept or not, in M8LO groups or not, are equal
    assert decision_view(wb.rows) == decision_view(wp.rows)
    assert wb.keep.tobytes() == wp.keep.tobytes() and wb.frames.tobytes() == wp.frames.tobytes()
    # what the wrapper cut, base and perturbed
    assert wb.report['slots_cut'] == fx['slots_cut_by_wrapper_base']['total']
    assert wp.report['slots_cut'] == fx['slots_cut_by_wrapper_perturbed']['total']
    assert _cut_by(wb.report) == {S.parse_fc18_key(k): v for k, v in fx['slots_cut_by_wrapper_base']['by'].items()}
    assert _cut_by(wp.report) == {S.parse_fc18_key(k): v for k, v in fx['slots_cut_by_wrapper_perturbed']['by'].items()}
    assert int(wb.keep.sum()) == fx['kept_slots_base_wrapped']
    assert int(b.keep.sum()) == fx['kept_slots_base']
    # fill_m8lo: the role-1 slots of ACELP-coded class of the M8LO groups = what the receiver as built filled there (the fixture's
    # count), and, being a function of the clear mode bytes, the same in the perturbed run
    assert wb.report['fill_m8lo'] == wp.report['fill_m8lo'] == fx['role1_fill_slots_in_M8LO_groups']['base']
    # solved slots in M8LO groups (counted from the unwrapped rows by slot arithmetic) and in all
    for run, key in ((b, 'base'), (p, 'perturbed')):
        n_lo = sum(1 for r in run.rows if r[13] == SOLVED and r[2] in m8lo_set)
        assert n_lo == fx['solved_slots_in_M8LO_groups'][key]
        assert sum(1 for r in run.rows if r[13] == SOLVED) == fx['solved_slots_total'][key]
    assert sum(1 for r in b.rows if r[13] == FILL and r[3] == 1 and r[2] in m8lo_set) == fx['role1_fill_slots_in_M8LO_groups']['base']
    # a perturbed group that is not accepted has no stratum (M8LO is a stratum of accepted groups)
    acc = {int(c) for c, a in zip(b.K['counters'], b.K['accepted']) if a}
    assert wb.report['m8lo_counters'] == sorted(m8lo_set & acc) and wb.report['S1_m8lo'] == len(m8lo_set & acc)
    assert len(m8lo_set & acc) < len(m8lo_set) or tag == 'solved'


def test_B13_fc18_solved_groups_run_matches_the_numbers_quoted_in_the_spec_text(runs):
    """LISTEN-SESSION-SPEC 4.2 item 3 and FC18 (c): with the role-1 key bytes made wrong in the 16 groups that carry all 155
    SOLVED slots, 98 SOLVED slots change (67 of role 2, 31 of role 3), 25 of the 155 stop passing the v3 gate, 189 slots differ
    in all (91 of them role-1 fill); with the wrapper 0 slots differ and the wrapper cut 246 slots in the base run and 221 in the
    perturbed run."""
    b, p = runs['base'], runs['solved']
    m8lo = set(pert_counters(runs, 'solved'))
    d = S.differing_slots(b.frames, b.keep, p.frames, p.keep)
    assert len(d) == 189
    rows_b = {r[0]: r for r in b.rows}
    fill_diff = [n for n in d.tolist() if rows_b[n][3] == 1]
    solved_diff = [n for n in d.tolist() if rows_b[n][3] in (2, 3)]
    assert len(fill_diff) == 91 and len(solved_diff) == 98
    assert sum(1 for n in solved_diff if rows_b[n][3] == 2) == 67 and sum(1 for n in solved_diff if rows_b[n][3] == 3) == 31
    assert int((b.keep != p.keep).sum()) == 25                              # 25 of the 155 SOLVED slots stop passing the gate
    assert int((b.keep & ~p.keep).sum()) == 25 and not (~b.keep & p.keep).any()
    wb, _ = wrapped(b, m8lo)
    wp, _ = wrapped(p, m8lo)
    assert (wb.report['slots_cut'], wp.report['slots_cut']) == (246, 221)
    assert len(S.differing_slots(wb.frames, wb.keep, wp.frames, wp.keep)) == 0
    assert wb.report['m8lo_removed_solved'] == {2: 67, 3: 88} and wb.report['m8lo_removed_fill'] == 91


# ----------------------------------------------------------------------------------------------------------------
# B13: output byte-equal to the unwrapped receiver in every group that is not M8LO
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('tag', ['span', 'solved'])
def test_B13_output_is_byte_equal_to_the_unwrapped_receiver_outside_m8lo_groups(runs, tag):
    b = runs['base']
    m8lo = set(pert_counters(runs, tag))
    out, _ = wrapped(b, m8lo)
    inside = np.zeros(len(b.keep), bool)
    for n in range(len(b.keep)):
        if S.slot_identity(b.first, n)[0] in m8lo:
            inside[n] = True
    assert inside.sum() == 60 * len(m8lo)
    outside = ~inside
    assert out.keep[outside].tobytes() == b.keep[outside].tobytes()
    assert out.frames[outside].tobytes() == b.frames[outside].tobytes()
    rin = [r for r in b.rows if r[2] not in m8lo]
    rout = [r for r in out.rows if r[2] not in m8lo]
    assert [tuple(r) for r in rout] == [tuple(r) for r in rin]
    # inside the M8LO groups: role 0 byte-equal, every other slot concealed (the only kept slots are the EXACT role-0 words)
    for n in np.flatnonzero(inside).tolist():
        role = n % 4
        if role == 0:
            assert out.keep[n] == b.keep[n] and out.frames[n].tobytes() == b.frames[n].tobytes()
        else:
            assert not out.keep[n] and not out.frames[n].any()
    # every wrapper change is a FILL or SOLVED slot of an M8LO group turned CONCEAL
    changed = np.flatnonzero(out.keep != b.keep)
    rows_b = {r[0]: r for r in b.rows}
    for n in changed.tolist():
        r = rows_b[n]
        assert r[2] in m8lo and ((r[3] == 1 and r[13] == FILL) or (r[3] in (2, 3) and r[13] == SOLVED))
    assert not (~b.keep & out.keep).any()


def test_B13_zeroed_frames_of_concealed_slots_change_no_emitted_bit(runs, tmp_path):
    """The wrapper zeroes the frame of every slot it conceals; the G.192 writer ignores the frame of a slot with keep False, so
    the stream equals the one made from the unwrapped frames with the wrapper's keep."""
    b = runs['base']
    m8lo = pert_counters(runs, 'solved')
    out, _ = wrapped(b, m8lo)
    assert S.g192_sha256(out.frames, out.keep, tmp_path) == S.g192_sha256(b.frames, out.keep, tmp_path)
    assert S.g192_sha256(out.frames, out.keep, tmp_path) != S.g192_sha256(b.frames, b.keep, tmp_path)


# ----------------------------------------------------------------------------------------------------------------
# UT23: random bytes, zeros and wrong bytes in ks[11..15] of M8LO groups give the same slot decisions
# ----------------------------------------------------------------------------------------------------------------
def test_UT23_planted_bytes_in_m8lo_groups_give_the_same_slot_decisions_as_zeros(runs):
    m8lo = pert_counters(runs, 'zero')
    assert m8lo == pert_counters(runs, 'rand') == pert_counters(runs, 'span')
    # the planted bytes are different from each other and from the original
    z, r, x, b = (runs[t].K['ks16'] for t in ('zero', 'rand', 'span', 'base'))
    pos = S.SPAN_POSITIONS
    assert (z[pos, 11:16] == 0).all() and (r[pos, 11:16] != z[pos, 11:16]).any() and (r[pos, 11:16] != x[pos, 11:16]).any()
    assert (r[pos, 11:16] != b[pos, 11:16]).any()
    ref, _ = wrapped(runs['zero'], m8lo)
    for tag in ('rand', 'span', 'base'):
        out, _ = wrapped(runs[tag], m8lo)
        assert out.keep.tobytes() == ref.keep.tobytes(), tag
        assert out.frames.tobytes() == ref.frames.tobytes() or len(S.differing_slots(out.frames, out.keep, ref.frames, ref.keep)) == 0, tag
        assert decision_view(out.rows) == decision_view(ref.rows), tag
        assert len(S.differing_slots(out.frames, out.keep, ref.frames, ref.keep)) == 0, tag
    # the receiver as built is NOT invariant: random bytes against zeros change slots in the M8LO groups (the test is sensitive)
    d = S.differing_slots(runs['rand'].frames, runs['rand'].keep, runs['zero'].frames, runs['zero'].keep)
    assert len(d) > 0
    in_lo = {S.slot_identity(runs['base'].first, n)[0] in set(m8lo) for n in d.tolist()}
    assert in_lo == {True}                               # and only there: group-local


def test_UT23_planted_bytes_in_solved_bearing_m8lo_groups_give_the_same_slot_decisions_as_zeros(runs):
    """UT23 and B13 'random bytes give the same slot decisions as zeros', on the 16 groups that carry all 155 SOLVED slots (the
    case in which the solved words, built on the role-1 fill word, move with the planted bytes): zeros, seeded random bytes and
    XOR 0x55 in ks[11..15] of those groups, and the original bytes, give identical decisions and frames after the wrapper."""
    m8lo = pert_counters(runs, 'solved')
    assert m8lo == S.counters_at(runs['base'].K, S.SOLVED_POSITIONS) and len(m8lo) == 16
    z, r, x, b = (runs[t].K['ks16'] for t in ('solved_zero', 'solved_rand', 'solved', 'base'))
    pos = S.SOLVED_POSITIONS
    assert (z[pos, 11:16] == 0).all() and (r[pos, 11:16] != z[pos, 11:16]).any() and (r[pos, 11:16] != x[pos, 11:16]).any()
    assert (r[pos, 11:16] != b[pos, 11:16]).any() and (z[pos, 11:16] != b[pos, 11:16]).any()
    # only ks[11..15] of those groups differ from the base run
    for t in ('solved_zero', 'solved_rand'):
        diff = runs[t].K['ks16'] != b
        assert not diff[:, :11].any() and not diff[:, 16:].any()
        assert [int(c) for c in runs['base'].K['counters'][np.flatnonzero(diff.any(axis=1))].tolist()] == sorted(m8lo)
    # the groups carry SOLVED slots in the receiver as built, 155 in all
    assert sum(1 for row in runs['base'].rows if row[13] == SOLVED and row[2] in set(m8lo)) == 155
    ref, _ = wrapped(runs['solved_zero'], m8lo)
    for tag in ('solved_rand', 'solved', 'base'):
        out, _ = wrapped(runs[tag], m8lo)
        assert out.keep.tobytes() == ref.keep.tobytes(), tag
        assert out.frames.tobytes() == ref.frames.tobytes(), tag
        assert decision_view(out.rows) == decision_view(ref.rows), tag
        assert len(S.differing_slots(out.frames, out.keep, ref.frames, ref.keep)) == 0, tag
        assert out.report['slots_cut'] > 0 and out.report['m8lo_counters'] == sorted(m8lo), tag
    # the test is sensitive: the receiver as built differs between random bytes and zeros, in role 1 and in SOLVED slots of roles 2 and
    # 3, and only inside these groups
    d = S.differing_slots(runs['solved_rand'].frames, runs['solved_rand'].keep, runs['solved_zero'].frames, runs['solved_zero'].keep)
    assert len(d) > 0
    rows_b = {row[0]: row for row in runs['base'].rows}
    assert {S.slot_identity(runs['base'].first, n)[0] in set(m8lo) for n in d.tolist()} == {True}
    assert {rows_b[n][3] for n in d.tolist()} >= {1, 2, 3}
    assert any(runs['solved_zero'].rows[n][13] == SOLVED or runs['solved_rand'].rows[n][13] == SOLVED for n in d.tolist())
    # the SOLVED slots that the receiver as built keeps change with the planted bytes, so the wrapper has something to remove
    kept_solved_zero = {row[0] for row in runs['solved_zero'].rows if row[13] == SOLVED}
    kept_solved_rand = {row[0] for row in runs['solved_rand'].rows if row[13] == SOLVED}
    assert kept_solved_zero and kept_solved_rand
    for n in kept_solved_zero | kept_solved_rand:
        assert not ref.keep[n] and not ref.frames[n].any()


def test_UT23_m8lo_groups_have_no_role1_fill_and_no_role23_solved_slot(runs):
    for tag in ('base', 'span', 'solved', 'rand', 'zero'):
        m8lo = pert_counters(runs, 'span') if tag in ('base', 'span', 'rand', 'zero') else pert_counters(runs, 'solved')
        out, _ = wrapped(runs[tag], m8lo)
        lo = set(m8lo)
        for r in out.rows:
            if r[2] in lo:
                assert not (r[3] == 1 and r[13] == FILL)
                assert not (r[3] in (2, 3) and r[13] == SOLVED)
                if out.keep[r[0]]:
                    assert r[3] == 0 and r[13] == EXACT


def test_UT23_in_m8hi_groups_other_bytes_change_the_fill(base, runs):
    """The wrapper is not a no-op in an M8HI group: other bytes in ks[11..15] change the kept role-1 FILL frames (the pinned
    receiver is re-run on the span with 0xA5 XORed into ks[11..15] of the first group that has role-1 FILL slots)."""
    plant = runs['plant']
    target = plant.meta['planted_counter']
    fill_slots = [r[0] for r in base.rows if r[13] == FILL and r[3] == 1 and r[2] == target]
    assert fill_slots
    out_a, _ = wrapped(base, ())
    out_b, _ = wrapped(plant, ())                       # the group is declared M8HI in both
    assert out_a.keep.tobytes() == out_b.keep.tobytes()                       # same decisions
    assert any(not np.array_equal(out_a.frames[n], out_b.frames[n]) for n in fill_slots)      # other fill content
    # while the same plant in a group declared M8LO changes nothing of what is emitted
    lo_a, _ = wrapped(base, [target])
    lo_b, _ = wrapped(plant, [target])
    assert lo_a.keep.tobytes() == lo_b.keep.tobytes() and lo_a.frames.tobytes() == lo_b.frames.tobytes()
    assert decision_view(lo_a.rows) == decision_view(lo_b.rows)
    assert not any(lo_a.keep[n] for n in fill_slots)


# ----------------------------------------------------------------------------------------------------------------
# the strata from margin8 as the pinned solver gives it on the real rows (no declaration)
# ----------------------------------------------------------------------------------------------------------------
def test_B13_real_margin8_strata_of_the_span_and_the_wrapper_on_them(base):
    """LISTEN-SESSION-SPEC 15 (stage 1e): of the 502 accepted rows, 9 have margin8 < 5.0; 5 are genuine M8LO (counters 43679448,
    43679490, 43679506, 43679771, 43679813: margin5 >= 5.0 and the stored ks[0..11] equals the top candidate) and 4 are
    acceptances by an alternative candidate (43679524, 43679536, 43679847, 43679859: margin5 < 5.0). The wrapper, given these
    real margins, removes exactly the FILL and SOLVED slots of those groups."""
    mg = S.real_margin8()
    assert len(mg) == 502 and all(v[2] == 'text' for v in mg.values())           # no idle group on this span
    lo = sorted(c for c, v in mg.items() if v[0] < 5.0)
    assert len(lo) == 9
    genuine = [c for c in lo if mg[c][1] >= 5.0]
    alt = [c for c in lo if mg[c][1] < 5.0]
    assert genuine == [43679448, 43679490, 43679506, 43679771, 43679813]
    assert alt == [43679524, 43679536, 43679847, 43679859]
    c = base.K['counters']
    m8 = np.array([np.float32(mg[int(x)][0]) if int(x) in mg else np.float32(np.inf) for x in c], np.float32)
    facts = rm.GroupFacts(c, base.K['accepted'], m8)
    # the unaccepted rows of the span have no margin in this dict: they are not accepted, so no stratum is needed
    out = rm.wrap_schedule(base.frames, base.keep, base.rows, facts)
    assert out.report['m8lo_counters'] == lo and out.report['S1_m8lo'] == 9 and out.report['S1_m8hi'] == 493
    # independent expectation: the slots of those groups the receiver as built keeps as FILL or SOLVED
    lo_set = set(lo)
    exp = np.zeros(len(base.keep), bool)
    for n in range(len(base.keep)):
        cc, role = S.slot_identity(base.first, n)
        if cc in lo_set and base.keep[n] and role != 0:
            exp[n] = True
    assert np.array_equal(base.keep & ~out.keep, exp)
    assert int(exp.sum()) == out.report['slots_cut'] == out.report['m8lo_removed_fill'] + sum(out.report['m8lo_removed_solved'].values())
    assert out.report['m8lo_removed_fill'] > 0
    # fill_m8lo from the clear mode bytes, counted here (role-1 slots with mode byte 0x50..0x9F of the nine groups)
    from keyed_listen import words
    cc, du, _ks, _acc = S.span_arrays()
    exp_fill = 0
    for i, x in enumerate(cc.tolist()):
        if x in lo_set:
            modes, _ = words(du[i])
            exp_fill += int(sum(1 for s in range(60) if s % 4 == 1 and 0x50 <= int(modes[s]) < 0xa0))
    assert exp_fill > 0 and out.report['fill_m8lo'] == exp_fill == out.report['m8lo_removed_fill']
    # everything outside those 9 groups is byte-equal
    other = np.array([S.slot_identity(base.first, n)[0] not in lo_set for n in range(len(base.keep))])
    assert out.frames[other].tobytes() == base.frames[other].tobytes() and out.keep[other].tobytes() == base.keep[other].tobytes()


# ----------------------------------------------------------------------------------------------------------------
# opt-in: re-run the pinned solver chain and compare with the stored records (about 3.5 minutes per tag)
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.skipif(not os.environ.get('M1_STEP3_RUN_SOLVER'), reason='set M1_STEP3_RUN_SOLVER=<tag> to re-run the solver chain')
def test_solver_records_regenerate_from_the_pinned_solver_chain(tmp_path):
    """Writes the keyed directory of a run (the adapter of the stage-1 fixtures), runs hidden_listen_v2.py with the v3 model
    under the interpreters of LISTEN-SESSION-SPEC 3.3 and compares the records the pinned scheduler.load_solvers returns with the
    stored ones."""
    import hashlib
    import json
    from keyed_listen import keyed_timeline
    from group_key_audit import write_g192
    tag = os.environ['M1_STEP3_RUN_SOLVER']
    venv = S.REPO / 'work' / 'venv311' / 'bin' / 'python'
    if not venv.is_file():
        pytest.skip('work/venv311 is missing')
    mode, pos = ('none', []) if tag == 'base' else SPAN_RUNS[tag]
    K = S.build_K(None if tag == 'base' else S.perturbed_ks(mode, pos))
    kd = tmp_path / 'keyed'
    (kd / 'transport').mkdir(parents=True)
    c, du = K['counters'], K['du']
    np.savez_compressed(kd / 'transport' / 'data_units.npz', counters=np.repeat(c, 3), phases=np.tile(np.arange(3, dtype=np.int64), len(c)),
                        du=du.reshape(-1, 716))
    first, frames, keep, _ = keyed_timeline(c, du, K['present'], K['ks16'], K['accepted'], 'fill')
    p = kd / 'k.192'
    write_g192(p, frames, keep)
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    p.unlink()
    np.savez(kd / 'keys.npz', counters=c, ks=K['ks16'], accepted=K['accepted'], present=K['present'])
    (kd / 'report.json').write_text(json.dumps(dict(transport=str((kd / 'transport').resolve()), first_counter=int(first), stream_sha256=sha)))
    env = dict(os.environ, PYTHONHASHSEED='0', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    cmd = ['nice', '-n', '10', str(venv), str(S.REPO / 'examples/dec03/live-v2/hidden_listen_v2.py'), str(kd), str(tmp_path / 'hidden'),
           '--model', str(S.REPO / 'work/dec03-rerank/model-v3-signed-nostatic.pkl'), '--python', 'python3', '--policies', 'base']
    subprocess.run(cmd, check=True, env=env, cwd=str(S.REPO), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sc = S.sched()
    rep = json.loads((tmp_path / 'hidden' / 'report.json').read_text())
    n_live = int((K['accepted'] & K['present'].all(1)).sum())
    lsf, pitch, gain, _ = sc.load_solvers(tmp_path / 'hidden', rep['keyed_stream_sha256'], sc.V3_MODEL, 'v3', n_live)
    s_lsf, s_pitch, s_gain = S.solver_records(tag)
    assert lsf == s_lsf and pitch == s_pitch and gain == s_gain
