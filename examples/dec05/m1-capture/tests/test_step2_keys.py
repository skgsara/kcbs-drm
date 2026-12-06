"""Step 2, keys: rule LA (ANALYSIS-SPEC 3.6), tests T7 and T20, the keys npz of T17.

Expected values come from the spec text, the committed fixtures (results/spec-evidence/) and independent computations
(plain Python and struct for float32, a pure-Python rule), never from this implementation's own output. Tests that need
the Dec-4 development transports skip with a reason when they are not restored; the tests that need nothing else run
on stubs.
"""
import dataclasses
import hashlib
import re
import struct
import sys
import time
import types
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step2_support as S  # noqa: E402  (also puts m1-capture and scripts on sys.path)

from m1lib import contract, detnpz, keys  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402


# ----------------------------------------------------------------------------------------------------------------
# stub of the role-0 audit: records every call, answers from a table keyed by the candidate bytes
# ----------------------------------------------------------------------------------------------------------------
class StubAudit:
    def __init__(self, flags):
        self.flags = flags              # {candidate key bytes: flag count}
        self.calls = []

    def __call__(self, items, decoder=None):
        assert len(items) == 1, 'rule LA calls the audit with ONE item'
        du3, ks, present = items[0]
        assert np.asarray(du3).shape == (3, 716) and np.asarray(du3).dtype == np.uint8
        assert np.asarray(present).tolist() == [True, True, True]
        self.calls.append(bytes(np.asarray(ks, np.uint8)))
        return [self.flags[self.calls[-1]]]


def cand(i):
    return bytes([i] * 16)


def r2_stub(n_cands, margins, margin8=None, prov='text'):
    """A solver result with n_cands candidates (the best key and n_cands - 1 alternatives)."""
    return dict(ks=np.frombuffer(cand(0), np.uint8), score=0.0, margin=min(margins) if margin8 is None else margin8,
                provenance=prov, column_margin=list(margins),
                alternatives=[dict(score=0.0, ks=cand(j).hex()) for j in range(1, n_cands)])


DU3 = np.zeros((3, 716), np.uint8)


def f32(x):
    """float32 value of x by an independent route (struct), as a float."""
    return struct.unpack('f', struct.pack('f', x))[0]


def run(r2, flags):
    stub = StubAudit({cand(j): f for j, f in enumerate(flags)})
    rec = keys.decide_group(r2, DU3, role0_flags=stub, decoder='stub-decoder', counter=1)
    return rec, stub


# ----------------------------------------------------------------------------------------------------------------
# T7 - isolated audit with a stub role0_flags and six candidates
# ----------------------------------------------------------------------------------------------------------------
def test_T7_only_top_candidate_audited_on_live_path():
    rec, stub = run(r2_stub(6, [20.0] * 8), [0, 0, 0, 0, 0, 0])
    assert stub.calls == [cand(0)], 'one call, one item, the top candidate only'
    assert (rec.choice, rec.accepted, rec.alt_choice, rec.rescue) == (0, True, -1, 0)
    assert rec.ks == cand(0) and rec.ncands == 6 and rec.flags == ((0, 0),)


def test_T7_failing_top_gives_choice_minus1_and_ks_is_the_top_candidate():
    # candidate 2 passes the audit and the margin is large: the batch harness would take it, rule LA does not
    rec, stub = run(r2_stub(6, [30.0] * 8), [3, 1, 0, 0, 0, 0])
    assert rec.choice == -1 and rec.accepted is False
    assert rec.ks == cand(0), 'ks = cands[0] whatever the alternatives'
    assert rec.alt_choice == 2
    # the alternatives are audited offline, one isolated call each, in rank order, up to the first pass
    assert stub.calls == [cand(0), cand(1), cand(2)]


def test_T7_a_seventh_candidate_never_exists():
    r2 = r2_stub(7, [20.0] * 8)           # best key plus six alternatives = seven candidates
    with pytest.raises(AssertionError):
        keys.candidates_of(r2)
    with pytest.raises(AssertionError):
        run(r2, [0] * 7)
    assert len(keys.candidates_of(r2_stub(6, [20.0] * 8))) == 6


def test_T7_idle_provenance_bypasses_the_margin_but_not_the_audit():
    idle = dict(ks=np.frombuffer(cand(0), np.uint8), score=float('inf'), margin=float('inf'), provenance='idle',
                column_margin=[float('inf')] * 8, alternatives=[])
    stub = StubAudit({cand(0): 0})
    rec = keys.decide_group(idle, DU3, role0_flags=stub, decoder='d')
    assert rec.accepted is True and rec.choice == 0 and np.isinf(rec.margin5) and np.isinf(rec.margin8)
    # margin5 is +inf so the margin test would pass anyway; a low margin with provenance idle is the isolating case
    low = dict(idle, column_margin=[0.5] * 8, margin=0.5)
    assert keys.decide_group(low, DU3, role0_flags=stub, decoder='d').accepted is True
    stub = StubAudit({cand(0): 2})
    rec = keys.decide_group(idle, DU3, role0_flags=stub, decoder='d')
    assert rec.accepted is False and rec.choice == -1 and rec.alt_choice == -1


@pytest.mark.parametrize('margin, accepted', [
    (5.0, True),                              # exactly 5.0 (float32) is accepted
    (4.999999, False),                        # float32(4.999999) = 4.99999905 < 5.0
    (float(np.nextafter(np.float32(5.0), np.float32(0))), False),   # the float32 just below 5.0, 4.999999523162842
    (float(np.nextafter(np.float32(5.0), np.float32(9))), True),    # the float32 just above 5.0
    (4.9999999, True),                        # the float64 literal is below 5.0 but its float32 value is 5.0
])
def test_T7_margin_threshold_is_tested_on_the_float32_value(margin, accepted):
    rec, _ = run(r2_stub(1, [margin] + [50.0] * 7), [0])
    assert rec.margin5 == np.float32(margin)
    assert rec.accepted is accepted
    assert (f32(margin) >= 5.0) is accepted, 'independent float32 route agrees with the table'


def test_T7_margin5_is_the_minimum_over_the_first_six_columns_only():
    # columns 6 and 7 are below 5.0 but do not enter the gate; margin8 is the solver's own field
    cm = [20.0, 30.0, 25.0, 40.0, 33.0, 22.0, 1.0, 2.0]
    rec, _ = run(r2_stub(1, cm, margin8=1.0), [0])
    assert float(rec.margin5) == 20.0 and float(rec.margin8) == 1.0 and rec.accepted is True
    cm = [20.0, 30.0, 4.0, 40.0, 33.0, 22.0, 90.0, 90.0]
    rec, _ = run(r2_stub(1, cm, margin8=4.0), [0])
    assert float(rec.margin5) == 4.0 and rec.accepted is False and rec.choice == 0


def test_T7_choice_hist_has_seven_entries():
    choice = np.array([0, 0, -1, -1, -1, -1, 0], np.int16)
    alt = np.array([-1, -1, 3, -1, 5, 1, -1], np.int16)
    h = keys.choice_hist(choice, alt)
    assert len(h) == 7 and h == [3, 1, 0, 1, 0, 1, 1] and sum(h) == 7
    with pytest.raises(ValueError):
        keys.choice_hist([1], [-1])           # a legacy choice has no place in the histogram


# ----------------------------------------------------------------------------------------------------------------
# T20 - rule LA with a stub role0_flags
# ----------------------------------------------------------------------------------------------------------------
def test_T20_top_passes_and_margin_ok_is_accepted_alternatives_never_audited():
    rec, stub = run(r2_stub(6, [7.0] * 8), [0, 0, 0, 0, 0, 0])
    assert rec.accepted and rec.choice == 0 and rec.alt_choice == -1 and rec.rescue == 0
    assert stub.calls == [cand(0)]


@pytest.mark.parametrize('j', [1, 2, 3, 4, 5])
def test_T20_top_fails_alternative_j_passes_margin_ok_is_a_rescue_not_accepted(j):
    flags = [4] + [0 if k >= j else 1 for k in range(1, 6)]     # alternative j is the first that passes
    rec, stub = run(r2_stub(6, [8.0] * 8), flags)
    assert (rec.choice, rec.alt_choice, rec.rescue, rec.accepted) == (-1, j, 1, False)
    assert rec.ks == cand(0)
    assert stub.calls == [cand(k) for k in range(0, j + 1)], 'rank order, stop at the first pass'


def test_T20_top_fails_and_no_alternative_passes():
    rec, stub = run(r2_stub(6, [9.5] * 8), [3, 1, 2, 1, 4, 1])
    assert (rec.choice, rec.alt_choice, rec.rescue, rec.accepted) == (-1, -1, 0, False)
    assert stub.calls == [cand(k) for k in range(6)], 'every alternative audited once, each alone'


def test_T20_top_fails_alternative_passes_but_margin_low_is_not_a_rescue():
    # the real shape of counter 44407245 (alt_choice 3, margin5 0.0438)
    rec, _ = run(r2_stub(6, [0.043829113245010376] * 8), [2, 1, 1, 0, 0, 0])
    assert (rec.choice, rec.alt_choice, rec.rescue, rec.accepted) == (-1, 3, 0, False)


def test_T20_top_passes_and_margin_just_below_threshold_is_a_margin_failure():
    rec, stub = run(r2_stub(6, [4.999999] + [30.0] * 7), [0, 0, 0, 0, 0, 0])
    assert (rec.choice, rec.alt_choice, rec.rescue, rec.accepted) == (0, -1, 0, False)
    assert stub.calls == [cand(0)]


def test_T20_every_audit_call_has_exactly_one_decoder_item():
    # StubAudit asserts len(items) == 1 on every call; a harness that batched the candidates would fail here
    for flags in ([0] * 6, [1] * 6, [1, 1, 1, 0, 1, 1]):
        run(r2_stub(6, [12.0] * 8), flags)
    # the real entry point also gets one item per call
    seen = []

    def spy(items, decoder=None):
        seen.append(len(items))
        return [1] * len(items)

    keys.decide_group(r2_stub(6, [12.0] * 8), DU3, role0_flags=spy, decoder='d')
    assert seen == [1] * 6


def test_T20_rescue_rule_against_independent_computation_on_random_values():
    rng = np.random.default_rng(20261205)
    special = [5.0, 4.999999523162842, 5.000000476837158, 4.9999999, 0.0, 4.999999, 1e9]
    for _ in range(2000):
        choice = int(rng.choice([0, -1]))
        alt = int(rng.choice([-1, 0, 1, 2, 3, 4, 5]))          # 0 is never written; the expression is alt_choice >= 1
        m = float(rng.choice(special)) if rng.random() < 0.5 else float(rng.uniform(0, 10))
        expect = int(choice == -1 and alt >= 1 and f32(m) >= 5.0)
        assert keys.rescue_rule(choice, alt, m) == expect
    assert keys.rescue_rule(-1, 0, 9.0) == 0 and keys.rescue_rule(-1, 1, 9.0) == 1


def test_accept_margin_is_read_from_the_frozen_module_and_is_5():
    assert keys.accept_margin() == 5.0
    gtk = keys.frozen_module()
    assert gtk.ACCEPT_MARGIN == 5.0 and gtk.NUNITS == 8


# ----------------------------------------------------------------------------------------------------------------
# T20 - the 17-group audit canary of 6.5 on the canary transport (real solver, real isolated audit)
# ----------------------------------------------------------------------------------------------------------------
def _canary_fixture():
    import json
    return json.loads((S.FIX_ANALYSIS / 'canary.json').read_text())['audit_canary']


def test_T20_audit_canary_17_groups_reproduced_exactly():
    reason = S.dev_data_missing()
    if reason:
        pytest.skip(reason)
    from group_store import read_transport_units
    canary = _canary_fixture()
    counters, phases, du, sha = read_transport_units(S.KEYED / S.JL_CELL / 'rx' / 'transport')
    assert sha == '90d2bb97d12efb654bd2ee14b2d76eaf923e418fb97879f2061a350fbe14e1a9', 'the canary transport of 6.5'
    first = {}
    for i, (c, p) in enumerate(zip(counters.tolist(), phases.tolist())):
        first.setdefault((c, p), i)
    complete = sorted(c for c in {k[0] for k in first} if all((c, p) in first for p in range(3)))
    assert len(complete) == canary['n_complete'] == 249
    # the selection rule of 6.5, recomputed: 12 indices round(linspace(0, n - 1, 12)) plus the 5 edge groups
    idx = [int(round(x)) for x in np.linspace(0, len(complete) - 1, 12)]
    expect_index = [complete[i] for i in idx]
    listed = canary['groups']
    assert [g['counter'] for g in listed if g['role'] == 'index'] == expect_index
    assert sorted(g['counter'] for g in listed if g['role'] == 'edge') == [44406142, 44406167, 44406374, 44406736,
                                                                          44406809]
    model = S.model()
    for g in listed:
        c = g['counter']
        du3 = np.stack([du[first[(c, p)]] for p in range(3)])
        rec = keys.key_group(du3, model, None, counter=c, t_complete_ns=0)      # no context, pass-1 style
        assert rec.choice == g['choice'], c
        assert rec.alt_choice == g['alt_choice'], c
        assert rec.accepted == g['accepted'], c
        assert bool(rec.rescue) == g['rescue'], c
        assert rec.ncands == g['ncands'], c
        assert rec.ks.hex() == g['ks'], c
        # the stored spelling is repr(float(x)) of the exact widening; compare as text and as float64 after the cast
        assert contract.margin_text(rec.margin5) == g['margin5'], c
        assert contract.margin_text(rec.margin8) == g['margin8'], c
        assert float(rec.margin5) == float(g['margin5']) and float(rec.margin8) == float(g['margin8']), c


# ----------------------------------------------------------------------------------------------------------------
# the context worked example of 3.5 and the single group 44406886 (real data)
# ----------------------------------------------------------------------------------------------------------------
def test_context_worked_example_3_5_hint_changes_the_accept():
    reason = S.dev_data_missing()
    if reason:
        pytest.skip(reason)
    import json
    ex = json.loads((S.FIX_ANALYSIS / 'worked_examples.json').read_text())['example_3_5_hint_changes_accept']
    store, model = S.merged_store(), S.model()
    prev_unit = keys.pass1_prev_unit(S.du3_of(store, ex['prev']['counter']), model)
    assert prev_unit == ex['prev_unit'] == 48372
    du3 = S.du3_of(store, ex['cur']['counter'])
    no_hint = keys.key_group(du3, model, None, counter=ex['cur']['counter'])
    with_hint = keys.key_group(du3, model, prev_unit, counter=ex['cur']['counter'])
    for rec, want in ((no_hint, ex['without_hint']), (with_hint, ex['with_hint'])):
        assert rec.choice == want['choice'] and rec.accepted == want['accepted']
        assert contract.margin_text(rec.margin5) == want['margin5']
        assert contract.margin_text(rec.margin8) == want['margin8']
    assert no_hint.prev_used is False and with_hint.prev_used is True


def test_44406886_isolated_audit_keeps_candidate_0_where_the_batch_took_candidate_1():
    reason = S.dev_data_missing()
    if reason:
        pytest.skip(reason)
    c = 44406886
    store, model = S.merged_store(), S.model()
    rec = keys.key_group(S.du3_of(store, c), model, None, counter=c)       # prev_used 0 for this group (fixture)
    assert rec.choice == 0 and rec.accepted is True and rec.alt_choice == -1 and rec.rescue == 0
    assert rec.flags == ((0, 0),)
    assert abs(float(rec.margin5) - 39.4) < 0.05, 'margin 39.4 (ANALYSIS-SPEC 3.6)'
    fx = {int(r['counter']): r for r in S.read_csv(S.FIX_ANALYSIS / 'dryrun_keys.csv')}[c]
    assert rec.ks.hex() == fx['ks_hex'] == '0d6546db2dada1328af2e38197ba7377'
    assert contract.margin_text(rec.margin5) == fx['margin5'] == '39.36919021606445'
    # the batch harness, as stored: choice 1 for this group in the edo cell's keys.npz, a legacy-format file
    with np.load(S.KEYED / S.EDO_CELL / 'keys.npz') as z:
        i = int(np.flatnonzero(z['counters'] == c)[0])
        assert int(z['choice'][i]) == 1 and bool(z['accepted'][i])
        assert z['ks'][i].tobytes() != rec.ks, 'the batch accepted the key of candidate 1'


# ----------------------------------------------------------------------------------------------------------------
# the Dec-4 merged pair: 552 groups keyed with the real solver and the real isolated audit
# ----------------------------------------------------------------------------------------------------------------
def test_T20_dec4_pair_552_groups_reproduce_the_fixture_and_the_spec_figures():
    reason = S.dev_data_missing()
    if reason:
        pytest.skip(reason)
    rows = S.read_csv(S.FIX_ANALYSIS / 'dryrun_keys.csv')
    got = S.replay_pair()
    assert sorted(got) == [int(r['counter']) for r in rows] and len(got) == 552
    # field by field against the committed fixture produced by the reference prototype
    for r in rows:
        g = got[int(r['counter'])]
        assert (g.choice, g.alt_choice, int(g.accepted), g.rescue) == (
            int(r['choice']), int(r['alt_choice']), int(r['accepted']), int(r['rescue'])), r['counter']
        assert g.ks.hex() == r['ks_hex'], r['counter']
        assert contract.margin_text(g.margin5) == r['margin5'], r['counter']
        assert contract.margin_text(g.margin8) == r['margin8'], r['counter']
        assert g.prov == r['prov'] == 'text' and int(g.prev_used) == int(r['prev_used']), r['counter']
    # the figures the spec states in words (3.6 and the gate of this step)
    choice = [g.choice for g in got.values()]
    assert choice.count(0) == 548 and choice.count(-1) == 4 and all(c in (0, -1) for c in choice)
    assert sum(g.accepted for g in got.values()) == 506
    assert all(g.choice == 0 for g in got.values() if g.accepted), 'no accepted group has choice != 0'
    assert [g.rescue for g in got.values()] == [0] * 552
    ge1 = [(c, g.alt_choice, float(g.margin5)) for c, g in got.items() if g.alt_choice >= 1]
    assert len(ge1) == 1 and ge1[0][0] == 44407245 and ge1[0][1] == 3
    assert abs(ge1[0][2] - 0.0438) < 5e-5
    assert sorted(c for c, g in got.items() if g.choice == -1) == [44406142, 44406809, 44407005, 44407245]
    # the drift reference of 5.3 (counts only; the binning is recomputed here with searchsorted, 5.2)
    import json
    ref = json.loads((S.FIX_ANALYSIS / 'dryrun_drift_reference.json').read_text())['block']
    edges = [1, 2, 3, 4, 5, 7.5, 10, 15, 20, 30, 40, 50, 60]
    m5 = np.array([float(g.margin5) for g in got.values()])
    m8 = np.array([float(g.margin8) for g in got.values()])
    h5 = np.bincount(np.searchsorted(edges, m5, side='right'), minlength=14).tolist()
    h8 = np.bincount(np.searchsorted(edges, m8, side='right'), minlength=14).tolist()
    assert h5 == ref['hist5'] and h8 == ref['hist8']
    assert int((m8 >= 20).sum()) == ref['share20'] == 133
    assert ref['accepted'] == 506 and ref['audit_fail'] == 4 and ref['margin_fail'] == 42
    assert sum(1 for g in got.values() if g.choice == -1) == ref['audit_fail']
    assert sum(1 for g in got.values() if g.choice == 0 and float(g.margin5) < 5.0) == ref['margin_fail']
    assert sum(g.prev_used for g in got.values()) == ref['prev_used'] == 416
    assert keys.choice_hist([g.choice for g in got.values()], [g.alt_choice for g in got.values()]) == \
        ref['choice_hist'] == [548, 0, 0, 1, 0, 0, 3]


# ----------------------------------------------------------------------------------------------------------------
# T17 - keys npz: fields, dtypes, rescue on random keys, text spelling, determinism, refusals
# ----------------------------------------------------------------------------------------------------------------
def random_records(n, seed):
    rng = np.random.default_rng(seed)
    special = [5.0, 4.999999523162842, 5.000000476837158, 0.0438, 12.5, 52.61753463745117]
    counters = np.sort(rng.choice(np.arange(44000000, 44000000 + 5 * n), size=n, replace=False))
    recs = []
    for c in counters.tolist():
        choice = int(rng.choice([0, 0, 0, -1]))
        alt = int(rng.choice([-1, 1, 2, 3, 4, 5])) if choice == -1 else -1
        m5 = np.float32(rng.choice(special) if rng.random() < 0.4 else rng.uniform(0, 70))
        m8 = np.float32(min(float(m5), rng.uniform(0, 70)))
        accepted = bool(choice == 0 and f32(float(m5)) >= 5.0)
        rescue = int(choice == -1 and alt >= 1 and f32(float(m5)) >= 5.0)      # independent of keys.rescue_rule
        recs.append(keys.GroupKey(counter=c, ks=bytes(rng.integers(0, 256, 16, dtype=np.uint8)), accepted=accepted,
                                  choice=choice, alt_choice=alt, rescue=rescue, margin5=m5, margin8=m8,
                                  margin5_f64=float(m5), prov='text', prev_used=bool(rng.random() < 0.7),
                                  t_complete_ns=int(rng.integers(1, 2 ** 62)), flags=(), ncands=6))
    return recs


def test_T17_keys_npz_fields_dtypes_and_rescue_on_random_keys(tmp_path):
    recs = random_records(400, 17)
    p = tmp_path / 'keys_6140.npz'
    keys.write_keys_npz(p, recs)
    with np.load(p) as z:
        names = z.files
        # the field list and dtypes exactly as ANALYSIS-SPEC 6.2 writes them
        assert names == ['counters', 'ks', 'accepted', 'margin5', 'margin8', 'choice', 'alt_choice', 'rescue',
                         't_complete_ns', 'prev_used']
        dt = {k: str(z[k].dtype) for k in names}
        assert dt == dict(counters='uint32', ks='uint8', accepted='bool', margin5='float32', margin8='float32',
                          choice='int16', alt_choice='int16', rescue='uint8', t_complete_ns='int64', prev_used='bool')
        assert z['ks'].shape == (400, 16)
        assert z['rescue'].tolist() == [r.rescue for r in recs]
        assert set(z['choice'].tolist()) <= {0, -1}
        assert z['counters'].tolist() == sorted(z['counters'].tolist())
    t = keys.read_keys_npz(p)
    assert t.counters.dtype == np.int64 and t.margin5.dtype == np.float64 and t.margin8.dtype == np.float64
    assert t.rescue.tolist() == t.rescue_rule.tolist() == [r.rescue for r in recs] and t.anomalies == {}
    # the test margin >= 5.0 on the float32 value equals the same test on its exact float64 widening
    assert ((t.margin5 >= 5.0) == (t.margin5_f32 >= np.float32(5.0))).all()
    assert [bool(a) for a in t.accepted] == [r.accepted for r in recs]
    assert any(r.rescue for r in recs) and any(r.accepted for r in recs) and any(r.choice == 0 and not r.accepted for r in recs)


def test_T17_writer_refuses_what_rule_la_cannot_produce(tmp_path):
    base = random_records(5, 3)
    p = tmp_path / 'k.npz'

    def bad(i, **kw):
        recs = list(base)
        d = dict(recs[i].__dict__)
        d.update(kw)
        recs[i] = keys.GroupKey(**d)
        with pytest.raises(ValueError):
            keys.write_keys_npz(p, recs)

    bad(1, choice=2, accepted=False, rescue=0)                  # a batch-format choice
    bad(1, choice=1, accepted=False, rescue=0, alt_choice=-1)
    bad(2, choice=0, alt_choice=3, accepted=base[2].accepted)   # alternatives of a choice-0 group are never audited
    bad(2, accepted=not base[2].accepted)                       # accepted is not (choice == 0 and margin5 >= 5.0)
    bad(2, rescue=1 - base[2].rescue)                           # rescue is not the rule
    bad(2, alt_choice=6, choice=-1, accepted=False, rescue=0)
    with pytest.raises(ValueError):
        keys.write_keys_npz(p, [base[1], base[0]])              # counters not ascending
    with pytest.raises(ValueError):
        keys.write_keys_npz(p, [base[0], base[0]])              # a repeated counter


def test_T17_margin_text_spelling_is_repr_of_the_float64_widening():
    x = np.float32(52.61753463745117)
    assert contract.margin_text(x) == '52.61753463745117'          # the spelling of canary.json and dryrun_keys.csv
    assert contract.margin_text(x) != '52.617535'                  # never the shorter float32 repr
    assert contract.margin_text(np.float32(5.0)) == '5.0'
    assert contract.margin_text(np.nextafter(np.float32(5.0), np.float32(0))) == '4.999999523162842'
    assert contract.margin_text(np.float32(np.inf)) == ''          # an idle group: empty field
    assert contract.parse_margin_text('52.61753463745117') == x
    assert contract.parse_margin_text('') is None
    with pytest.raises(ValueError):
        contract.parse_margin_text('52.617535')                   # not the exact widening of a float32
    # every margin of the two committed keys tables is such a widening
    for path in (S.FIX_ANALYSIS / 'dryrun_keys.csv', S.FIX_ROLE1 / 'keys_dec4merged.csv'):
        for r in S.read_csv(path):
            for k in ('margin5', 'margin8'):
                assert contract.margin_text(contract.parse_margin_text(r[k])) == r[k]


def test_T17_keys_file_is_a_function_of_the_arrays_alone(tmp_path):
    recs = random_records(50, 5)
    a, b = tmp_path / 'a.npz', tmp_path / 'b.npz'
    keys.write_keys_npz(a, recs)
    time.sleep(2.2)                                  # the zip date resolution is 2 s: a wall-clock stamp would show
    keys.write_keys_npz(b, recs)
    assert a.read_bytes() == b.read_bytes()
    assert contract.sha256_file(a) == contract.sha256_file(b)
    assert not list(tmp_path.glob('*.tmp'))


def _write_raw_keys(path, **overrides):
    """A keys file written without the writer's validation, for the refusal tests."""
    recs = random_records(6, 11)
    arrays = keys.build_keys_arrays(recs)
    arrays.update(overrides)
    arrays = {k: v for k, v in arrays.items() if v is not None}
    detnpz.write_npz(path, arrays)
    return arrays


def test_T17_reader_refuses_a_keys_file_with_a_row_of_choice_gt_0(tmp_path):
    p = tmp_path / 'k.npz'
    arrays = _write_raw_keys(p)
    ch = arrays['choice'].copy()
    ch[2] = 2
    _write_raw_keys(p, choice=ch)
    with pytest.raises(Refusal) as e:
        keys.read_keys_npz(p)
    assert e.value.reasons == ['legacy_choice'] and e.value.run_level is False
    assert e.value.detail['legacy_choice_counters'] == [int(arrays['counters'][2])]


def test_T17_reader_refuses_accepted_true_with_choice_minus1(tmp_path):
    p = tmp_path / 'k.npz'
    arrays = _write_raw_keys(p)
    ch, acc = arrays['choice'].copy(), arrays['accepted'].copy()
    ch[3], acc[3] = -1, True
    _write_raw_keys(p, choice=ch, accepted=acc)
    with pytest.raises(Refusal) as e:
        keys.read_keys_npz(p)
    assert e.value.reasons == ['legacy_choice']


def test_T17_reader_refuses_the_stored_batch_keys_npz_of_the_dec4_cells():
    reason = S.dev_data_missing()
    if reason:
        pytest.skip(reason)
    for cell in (S.JL_CELL, S.EDO_CELL):
        with pytest.raises(Refusal) as e:
            keys.read_keys_npz(S.KEYED / cell / 'keys.npz')       # the history-carrying batch format, choice up to 4
        assert 'legacy_choice' in e.value.reasons


def test_T17_reader_margin8_missing_and_malformed_files(tmp_path):
    p = tmp_path / 'k.npz'
    _write_raw_keys(p, margin8=None)
    with pytest.raises(Refusal) as e:
        keys.read_keys_npz(p)
    assert e.value.reasons == ['margin8_missing']
    # reasons are collected in one refusal when a file has both faults
    arrays = _write_raw_keys(p)
    ch = arrays['choice'].copy()
    ch[0] = 3
    _write_raw_keys(p, choice=ch, margin8=None)
    with pytest.raises(Refusal) as e:
        keys.read_keys_npz(p)
    assert e.value.reasons == ['legacy_choice', 'margin8_missing']
    # faults the spec names no refusal for are errors, not refusals
    _write_raw_keys(p, margin5=_write_raw_keys(p)['margin5'].astype(np.float64))
    with pytest.raises(ValueError, match='dtype'):
        keys.read_keys_npz(p)
    arrays = _write_raw_keys(p)
    _write_raw_keys(p, counters=arrays['counters'][::-1].copy())
    with pytest.raises(ValueError, match='ascending'):
        keys.read_keys_npz(p)
    _write_raw_keys(p, alt_choice=np.full(6, 7, np.int16))
    with pytest.raises(ValueError, match='alt_choice'):
        keys.read_keys_npz(p)


def test_T17_stored_rescue_that_differs_from_the_rule_is_an_anomaly_and_stays_the_count(tmp_path):
    p = tmp_path / 'k.npz'
    arrays = _write_raw_keys(p)
    assert int(arrays['rescue'].sum()) == int(keys.rescue_rule(arrays['choice'], arrays['alt_choice'],
                                                               arrays['margin5']).sum())
    r = arrays['rescue'].copy()
    i = int(np.flatnonzero(r == 0)[0])
    r[i] = 1
    _write_raw_keys(p, rescue=r)
    t = keys.read_keys_npz(p)
    assert t.anomalies == {'rescue_field_mismatch': [int(arrays['counters'][i])]}
    assert int(t.rescue.sum()) == int(arrays['rescue'].sum()) + 1, 'the stored field is the count'
    assert t.rescue_counters().count(int(arrays['counters'][i])) == 1


def test_T17_reader_rejects_a_nan_margin_and_a_wrong_shape(tmp_path):
    p = tmp_path / 'k.npz'
    arrays = _write_raw_keys(p)
    m = arrays['margin8'].copy()
    m[1] = np.nan
    _write_raw_keys(p, margin8=m)
    with pytest.raises(ValueError, match='NaN'):
        keys.read_keys_npz(p)
    _write_raw_keys(p, ks=arrays['ks'][:, :15].copy())
    with pytest.raises(ValueError, match='shape'):
        keys.read_keys_npz(p)
    # +inf is the idle margin and is accepted by the reader
    m = arrays['margin5'].copy()
    m[0] = np.inf
    _write_raw_keys(p, margin5=m, accepted=np.where(np.arange(6) == 0, arrays['choice'] == 0, arrays['accepted']))
    assert np.isinf(keys.read_keys_npz(p).margin5[0])


# ----------------------------------------------------------------------------------------------------------------
# review round 2: normative sentences that no test pinned (ANALYSIS-SPEC 3.4 item 4, 0.1/6.5, 6.2, 6.5)
# ----------------------------------------------------------------------------------------------------------------
def mk_rec(counter, choice, alt, m5, m8=None):
    """A GroupKey whose accepted and rescue fields are computed here by plain Python on the float32 value, not by
    keys.rescue_rule: the writer and the reader are then tested against a record that satisfies rule LA, so the only
    fault a test puts in (an alt_choice outside its domain) is the one that is checked."""
    m5 = np.float32(m5)
    m8 = m5 if m8 is None else np.float32(m8)
    accepted = bool(choice == 0 and f32(float(m5)) >= 5.0)
    rescue = int(choice == -1 and alt >= 1 and f32(float(m5)) >= 5.0)
    return keys.GroupKey(counter=counter, ks=bytes([counter % 256] * 16), accepted=accepted, choice=choice,
                         alt_choice=alt, rescue=rescue, margin5=m5, margin8=m8, margin5_f64=float(m5), prov='text',
                         prev_used=False, t_complete_ns=counter * 1000, flags=(), ncands=6)


# ---- 3.4 item 4: margin_all8 = R2['margin'], the solver's own field, never recomputed ----------------------------
def test_T7_margin8_is_the_solver_field_and_never_recomputed_from_the_columns():
    # all eight column margins are 20.0 and the solver's field is 3.0: min(column_margin) would give 20.0
    rec, _ = run(r2_stub(1, [20.0] * 8, margin8=3.0), [0])
    assert isinstance(rec.margin8, np.float32) and rec.margin8 == np.float32(3.0)
    assert float(rec.margin5) == 20.0, 'margin5 is still the minimum over columns 0-5'
    assert rec.accepted is True, 'margin8 never enters the accept test'
    # the other direction: a field above every column margin
    rec, _ = run(r2_stub(1, [20.0, 30.0, 25.0, 40.0, 33.0, 22.0, 9.0, 8.0], margin8=37.5), [0])
    assert rec.margin8 == np.float32(37.5) and float(rec.margin5) == 20.0
    # a low margin5 with a high margin8 is a margin failure all the same
    rec, _ = run(r2_stub(1, [4.0] + [60.0] * 7, margin8=55.0), [0])
    assert float(rec.margin5) == 4.0 and rec.margin8 == np.float32(55.0) and rec.accepted is False
    # stored as the float32 value of the field (float64 in, float32 out), +inf kept for an idle group
    rec, _ = run(r2_stub(1, [20.0] * 8, margin8=4.9999999), [0])
    assert rec.margin8 == np.float32(5.0) and f32(4.9999999) == 5.0
    idle = dict(ks=np.frombuffer(cand(0), np.uint8), score=float('inf'), margin=float('inf'), provenance='idle',
                column_margin=[20.0] * 8, alternatives=[])
    rec = keys.decide_group(idle, DU3, role0_flags=StubAudit({cand(0): 0}), decoder='d')
    assert np.isposinf(rec.margin8) and float(rec.margin5) == 20.0


def test_T17_margin8_that_differs_from_the_column_minimum_reaches_the_file(tmp_path):
    rec, _ = run(r2_stub(1, [20.0] * 8, margin8=3.0), [0])
    p = tmp_path / 'k.npz'
    keys.write_keys_npz(p, [dataclasses.replace(rec, counter=44406000, t_complete_ns=7)])
    with np.load(p) as z:
        assert z['margin8'].tolist() == [3.0] and z['margin5'].tolist() == [20.0]
    t = keys.read_keys_npz(p)
    assert t.margin8.tolist() == [3.0] and t.margin5.tolist() == [20.0]


# ---- 0.1 and 6.5: ACCEPT_MARGIN == 5.0 and NUNITS == 8 are asserted from the imported module ---------------------
@pytest.fixture
def fake_frozen(monkeypatch):
    """install(accept_margin, nunits) puts a stand-in for scripts/group_text_keys.py into sys.modules and gives keys an
    empty module cache. monkeypatch puts the real module and the real cache back after the test."""
    def install(accept_margin, nunits):
        mod = types.ModuleType('group_text_keys')
        mod.ACCEPT_MARGIN = accept_margin
        mod.NUNITS = nunits
        monkeypatch.setitem(sys.modules, 'group_text_keys', mod)
        monkeypatch.setattr(keys, '_cache', {})
        return mod
    return install


@pytest.mark.parametrize('accept_margin, nunits', [
    (2.5, 8), (4.999999, 8), (5.000001, 8), (10.0, 8),        # ACCEPT_MARGIN is not 5.0
    (5.0, 7), (5.0, 9),                                       # NUNITS is not 8
    (2.5, 7),                                                 # both
])
def test_T20_frozen_constants_other_than_5_and_8_refuse_the_run(fake_frozen, accept_margin, nunits):
    fake_frozen(accept_margin, nunits)
    with pytest.raises(Refusal) as e:
        keys.frozen_module()
    assert e.value.reasons == ['constants_mismatch'] and e.value.run_level is True
    assert e.value.detail == {'ACCEPT_MARGIN': accept_margin, 'NUNITS': nunits}
    assert 'gtk' not in keys._cache, 'a module that fails the assertion is not kept'
    with pytest.raises(Refusal) as e:
        keys.accept_margin()
    assert e.value.reasons == ['constants_mismatch']
    # rule LA never runs on the wrong threshold: margin5 3.0 would be accepted under 2.5, so it must refuse
    stub = StubAudit({cand(0): 0})
    with pytest.raises(Refusal) as e:
        keys.decide_group(r2_stub(1, [3.0] * 8), DU3, role0_flags=stub, decoder='d')
    assert e.value.reasons == ['constants_mismatch'] and e.value.run_level is True
    with pytest.raises(Refusal):
        keys.margin_passes(3.0)
    with pytest.raises(Refusal):
        keys.rescue_rule(-1, 3, 3.0)


def test_T20_stand_in_module_with_the_frozen_values_passes_the_assertion(fake_frozen):
    # the control of the table above: the same stand-in with 5.0 and 8 is accepted, so the refusals there come from the
    # two constants and from nothing else
    mod = fake_frozen(5.0, 8)
    assert keys.frozen_module() is mod and keys._cache['gtk'] is mod
    assert keys.accept_margin() == 5.0
    rec = keys.decide_group(r2_stub(1, [5.0] + [9.0] * 7), DU3, role0_flags=StubAudit({cand(0): 0}), decoder='d')
    assert rec.accepted is True


def test_T20_real_frozen_module_is_untouched_after_the_stand_in_tests():
    gtk = keys.frozen_module()
    assert gtk.__file__.endswith('group_text_keys.py') and gtk.ACCEPT_MARGIN == 5.0 and gtk.NUNITS == 8


# ---- 6.5: the frozen model is pinned by sha256 ------------------------------------------------------------------
def _pinned_model_sha_of_the_spec():
    text = S.SPEC.read_text(encoding='ascii')
    m = re.search(r'\| models/kcbs-text-keys-v1\.npz \| ([0-9a-f]{64}) \|', text)
    assert m, 'the pin table of 6.5 lists the model'
    return m.group(1)


def test_model_pin_is_the_spec_value_and_the_model_file_has_it():
    assert keys.MODEL_SHA256 == _pinned_model_sha_of_the_spec() == \
        'a8bce147e6e51d7f3a2000868b2d01f0604cea92efeb19e109d4f4f1d28f8321'
    assert hashlib.sha256(keys.MODEL_PATH.read_bytes()).hexdigest() == keys.MODEL_SHA256
    assert keys.load_model() is not None                      # verify is the default and passes on the real file


def test_model_with_another_sha256_is_refused_with_pin_mismatch(tmp_path, monkeypatch):
    wrong = tmp_path / 'kcbs-text-keys-v1.npz'
    junk = b'this is not the pinned model'
    wrong.write_bytes(junk)
    monkeypatch.setattr(keys, 'MODEL_PATH', wrong)
    with pytest.raises(Refusal) as e:                         # verify defaults to True
        keys.load_model()
    assert e.value.reasons == ['pin_mismatch'] and e.value.run_level is True
    assert e.value.detail == {'file': 'models/kcbs-text-keys-v1.npz', 'sha256': hashlib.sha256(junk).hexdigest()}
    with pytest.raises(Refusal) as e:
        keys.load_model(verify=True)
    assert e.value.reasons == ['pin_mismatch']
    # one flipped bit of the real model file is a different model
    raw = bytearray((keys.REPO_ROOT / 'models' / 'kcbs-text-keys-v1.npz').read_bytes())
    raw[len(raw) // 2] ^= 1
    wrong.write_bytes(bytes(raw))
    with pytest.raises(Refusal) as e:
        keys.load_model()
    assert e.value.reasons == ['pin_mismatch'] and e.value.detail['sha256'] == hashlib.sha256(bytes(raw)).hexdigest()


# ---- 3.4 item 4 / 3.6: the audit gets the merged units as they are, phase 0, 1, 2 in this order ----------------------
def test_T7_every_audit_call_gets_the_merged_units_in_phase_order():
    du3 = ((np.arange(3 * 716).reshape(3, 716) * 7 + np.arange(3).reshape(3, 1) * 31) % 256).astype(np.uint8)
    assert not np.array_equal(du3, du3[::-1]) and len({du3[p].tobytes() for p in range(3)}) == 3
    for given in (du3, np.asfortranarray(du3), du3.copy().tolist()):
        seen = []

        def spy(items, decoder=None):
            d, k, present = items[0]
            seen.append(np.array(d, copy=True))
            return [1] * len(items)                          # every candidate fails: top and five alternatives audited

        keys.decide_group(r2_stub(6, [12.0] * 8), given, role0_flags=spy, decoder='d')
        assert len(seen) == 6
        for d in seen:
            assert d.dtype == np.uint8 and d.shape == (3, 716)
            for p in range(3):
                assert d[p].tobytes() == du3[p].tobytes(), 'row p is phase p'
            assert not np.array_equal(d, du3[::-1])


# ---- 6.2: alt_choice is -1 or 1..5 in the writer and in the reader; the bounds 0 and 6 ---------------------------------
GOOD_ALT = [-1, 1, 2, 3, 4, 5]
BAD_ALT = [-2, 0, 6, 7, 300]


@pytest.mark.parametrize('m5', [1.0, 9.0])
@pytest.mark.parametrize('alt', BAD_ALT)
def test_T17_writer_refuses_alt_choice_outside_minus1_and_1_to_5(tmp_path, alt, m5):
    # accepted and rescue are the rule's values for this record (m5 below and above 5.0), so only the domain is wrong
    recs = [mk_rec(1, 0, -1, 9.0), mk_rec(2, -1, alt, m5), mk_rec(3, 0, -1, 9.0)]
    with pytest.raises(ValueError, match=r'alt_choice is -1 or 1\.\.5'):
        keys.write_keys_npz(tmp_path / 'k.npz', recs)
    assert not (tmp_path / 'k.npz').exists()


@pytest.mark.parametrize('m5', [1.0, 9.0])
def test_T17_writer_and_reader_accept_every_alt_choice_of_the_domain(tmp_path, m5):
    recs = [mk_rec(10 + i, -1, alt, m5) for i, alt in enumerate(GOOD_ALT)] + [mk_rec(20, 0, -1, 9.0)]
    p = tmp_path / 'k.npz'
    keys.write_keys_npz(p, recs)
    t = keys.read_keys_npz(p)
    assert t.alt_choice.tolist() == GOOD_ALT + [-1] and t.anomalies == {}
    assert t.rescue.tolist() == [int(alt >= 1 and m5 >= 5.0) for alt in GOOD_ALT] + [0]


def _write_alt_row(path, alt, m5):
    """A keys file written without the writer's validation: three rows, the middle one choice -1 with this alt_choice
    and the rescue the rule gives, so the alt_choice domain is the only thing wrong with it."""
    arrays = keys.build_keys_arrays([mk_rec(1, 0, -1, 9.0), mk_rec(2, -1, -1, m5), mk_rec(3, 0, -1, 9.0)])
    arrays['alt_choice'][1] = alt
    arrays['rescue'][1] = int(alt >= 1 and f32(m5) >= 5.0)
    detnpz.write_npz(path, arrays)


@pytest.mark.parametrize('m5', [1.0, 9.0])
@pytest.mark.parametrize('alt', BAD_ALT)
def test_T17_reader_rejects_alt_choice_outside_minus1_and_1_to_5(tmp_path, alt, m5):
    p = tmp_path / 'k.npz'
    _write_alt_row(p, alt, m5)
    with pytest.raises(ValueError, match='alt_choice outside'):
        keys.read_keys_npz(p)


@pytest.mark.parametrize('alt', GOOD_ALT)
def test_T17_reader_reads_every_alt_choice_of_the_domain(tmp_path, alt):
    p = tmp_path / 'k.npz'
    _write_alt_row(p, alt, 9.0)
    t = keys.read_keys_npz(p)
    assert int(t.alt_choice[1]) == alt and t.anomalies == {}


# ---- 6.2: a rescue is never an accepted group ---------------------------------------------------------------------------
def test_T17_accepted_list_never_holds_a_rescue_and_rescue_list_never_an_accepted_group(tmp_path):
    #            counter choice alt  margin5
    spec = [(100, 0, -1, 30.0),      # accepted
            (101, 0, -1, 4.0),       # margin failure
            (102, -1, 2, 9.0),       # rescue
            (103, -1, 3, 0.04),      # audit failure, alternative passes, margin too low: not a rescue
            (104, -1, -1, 50.0),     # audit failure, no alternative
            (105, 0, -1, 5.0),       # exactly 5.0: accepted
            (106, -1, 5, 5.0)]       # rescue at exactly 5.0
    p = tmp_path / 'k.npz'
    keys.write_keys_npz(p, [mk_rec(*row) for row in spec])
    t = keys.read_keys_npz(p)
    assert t.accepted_counters() == [100, 105]
    assert t.rescue_counters() == [102, 106]
    assert set(t.accepted_counters()).isdisjoint(t.rescue_counters())
    assert all(type(c) is int for c in t.accepted_counters() + t.rescue_counters())
    assert [bool(a) for a in t.accepted] == [True, False, False, False, False, True, False]
