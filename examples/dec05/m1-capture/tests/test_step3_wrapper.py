"""Step 3, receiver_m8.py (rules RF and LA, ANALYSIS-SPEC 3.12 and T21; LISTEN-SESSION-SPEC 4.2 item 3, B13, UT23): the parts that
need no solver output.

Expected values come from the spec text (the strata of 4.2, the 5.0 boundary of LISTEN 2.4, the Dec-4 counts 495 / 11 / 0), the
committed fixtures (keys_dec4merged.csv, the pin tables of the specs) and hand-worked toy schedules, never from the wrapper's own
output. The tests that run the pinned scheduler on development data are in test_step3_scheduler.py.
"""
import ast
import csv
import hashlib
import re
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step3_support as S  # noqa: E402  (also puts m1-capture, scripts and the scheduler directory on sys.path)

import receiver_m8 as rm  # noqa: E402
from receiver_m8 import WrapperRefusal  # noqa: E402

M1 = S.M1
REPO = S.REPO
FILL, SOLVED, CONCEAL, EXACT = 'fill', 'solved', 'conceal', 'exact'


# ----------------------------------------------------------------------------------------------------------------
# a hand-worked toy schedule: 60 slots per group, role = slot mod 4
#   role 0: EXACT (kept)
#   role 1: FILL when slot mod 8 == 1 (8 slots: 1, 9, ..., 57), reason role1_fill_gain when slot mod 16 == 1, else CONCEAL
#   role 2: SOLVED when slot mod 12 == 2 (5 slots: 2, 14, 26, 38, 50)
#   role 3: SOLVED when slot mod 12 == 3 (5 slots: 3, 15, 27, 39, 51)
# a group that is not keyed: every slot CONCEAL 'unkeyed_group'; a counter without units: every slot CONCEAL 'missing'
# ----------------------------------------------------------------------------------------------------------------
TOY_FILL_PER_GROUP = 8
TOY_SOLVED_PER_GROUP = {2: 5, 3: 5}


def toy_rows(first, kinds):
    """kinds: one of 'keyed', 'unkeyed', 'missing' per counter first, first + 1, ...; returns (frames, keep, rows)."""
    n = 60 * len(kinds)
    frames = np.zeros((n, 33), np.uint8)
    keep = np.zeros(n, bool)
    rows = []
    for gi, kind in enumerate(kinds):
        c = first + gi
        for s in range(60):
            slot = gi * 60 + s
            role = s % 4
            t, why = CONCEAL, 'missing' if kind == 'missing' else 'unkeyed_group'
            if kind == 'keyed':
                t, why = CONCEAL, 'role1_tcx20_conceal' if role == 1 else 'hidden_unsolved'
                if role == 0:
                    t, why = EXACT, 'role0_keyed'
                elif role == 1 and s % 8 == 1:
                    t, why = FILL, 'role1_fill_gain' if s % 16 == 1 else 'role1_fill'
                elif role == 2 and s % 12 == 2:
                    t, why = SOLVED, 'hidden_v3_accept'
                elif role == 3 and s % 12 == 3:
                    t, why = SOLVED, 'hidden_v3_accept'
            if t != CONCEAL:
                keep[slot] = True
                # frame content depends on the slot and (for FILL, SOLVED) on a stand-in for ks[11..15]
                frames[slot] = (slot * 7 + 11 * (t != EXACT) + 1) % 251 + 1
            elif kind == 'keyed':
                frames[slot] = 200                      # the not-kept frames of an accepted group carry content
            rows.append((slot, round(slot / 50, 2), c, role, '60' if kind != 'missing' else '', 'acelp',
                         int(kind != 'missing'), int(kind == 'keyed'), int(kind == 'keyed'), 0, 0, '', 0, t, why))
    return frames, keep, rows


def toy_facts(first, spec):
    """spec: {counter offset: (accepted, margin8)}; counters without an entry have no replay row."""
    cs = sorted(spec)
    return rm.GroupFacts([first + o for o in cs], [spec[o][0] for o in cs], np.array([spec[o][1] for o in cs], np.float32))


def toy_case():
    """c0 M8HI (margin 8.0), c1 M8LO (the float32 neighbour below 5.0), c2 idle (+inf), c3 received but not accepted
    (margin 0.5), c4 not in the transport."""
    first = 43679000
    frames, keep, rows = toy_rows(first, ['keyed', 'keyed', 'keyed', 'unkeyed', 'missing'])
    nb = struct.unpack('<f', struct.pack('<I', struct.unpack('<I', struct.pack('<f', 5.0))[0] - 1))[0]
    assert repr(nb) == '4.999999523162842'
    facts = toy_facts(first, {0: (True, 8.0), 1: (True, nb), 2: (True, np.inf), 3: (False, 0.5)})
    return first, frames, keep, rows, facts


# ----------------------------------------------------------------------------------------------------------------
# T21, B13: pass-through, M8LO concealment, idle, strata
# ----------------------------------------------------------------------------------------------------------------
def test_T21_group_set_without_m8lo_passes_through_slot_by_slot():
    first = 43679000
    frames, keep, rows = toy_rows(first, ['keyed', 'keyed', 'unkeyed', 'missing', 'keyed'])
    facts = toy_facts(first, {0: (True, 5.0), 1: (True, 123.0), 2: (False, 0.1), 4: (True, np.inf)})
    out = rm.wrap_schedule(frames, keep, rows, facts)
    assert out.frames.tobytes() == frames.tobytes()
    assert out.keep.tobytes() == keep.tobytes()
    assert [tuple(r) for r in out.rows] == [tuple(r) for r in rows]
    assert out.report['m8lo_counters'] == [] and out.report['m8lo_removed_fill'] == 0
    assert out.report['m8lo_removed_solved'] == {2: 0, 3: 0} and out.report['slots_cut'] == 0
    assert (out.report['S1_m8hi'], out.report['S1_idle'], out.report['S1_m8lo']) == (2, 1, 0)


def test_T21_m8lo_group_conceals_every_role1_fill_and_role23_solved_slot():
    first, frames, keep, rows, facts = toy_case()
    out = rm.wrap_schedule(frames, keep, rows, facts)
    c1 = range(60, 120)                              # the M8LO group occupies slots 60..119
    n_fill = n2 = n3 = 0
    for r_in, r_out in zip(rows, out.rows):
        slot, role, t = r_in[0], r_in[3], r_in[13]
        assert r_out[0] == slot
        if slot in c1 and ((role == 1 and t == FILL) or (role in (2, 3) and t == SOLVED)):
            assert r_out[13] == CONCEAL and not out.keep[slot] and not out.frames[slot].any()
            assert r_out[14] == {1: 'm8lo_role1_fill', 2: 'm8lo_role2_solved', 3: 'm8lo_role3_solved'}[role]
            n_fill += role == 1
            n2 += role == 2
            n3 += role == 3
        else:
            assert tuple(r_out) == tuple(r_in) and out.keep[slot] == (keep[slot] and not (slot in c1 and role != 0))
            if slot in c1 and role != 0:
                # not kept before, not kept now, and no byte of the pinned policy's leftover frame stays
                assert not keep[slot] and not out.frames[slot].any()
            else:
                assert out.frames[slot].tobytes() == frames[slot].tobytes()
        if slot in c1 and role == 0:
            assert r_out[13] == EXACT and out.keep[slot]          # role 0 is never touched
    # hand-worked: 8 fill slots, 5 role-2 and 5 role-3 solved slots in the toy group
    assert (n_fill, n2, n3) == (TOY_FILL_PER_GROUP, TOY_SOLVED_PER_GROUP[2], TOY_SOLVED_PER_GROUP[3])
    rep = out.report
    assert rep['m8lo_counters'] == [first + 1]
    assert rep['m8lo_removed_fill'] == 8 and rep['m8lo_removed_solved'] == {2: 5, 3: 5} and rep['slots_cut'] == 18
    assert rep['slots_cut_by'] == {'role1:fill:role1_fill': 4, 'role1:fill:role1_fill_gain': 4,
                                   'role2:solved:hidden_v3_accept': 5, 'role3:solved:hidden_v3_accept': 5}
    assert (rep['S1_m8hi'], rep['S1_idle'], rep['S1_m8lo']) == (1, 1, 1)
    # kept slots of the M8LO group after the wrap: role 0 only
    kept_roles = {s % 4 for s in c1 if out.keep[s]}
    assert kept_roles == {0}
    # the other groups are unchanged byte for byte
    other = np.ones(len(keep), bool)
    other[list(c1)] = False
    assert out.keep[other].tobytes() == keep[other].tobytes() and out.frames[other].tobytes() == frames[other].tobytes()


def test_T21_idle_group_is_m8_usable_and_untouched():
    first, frames, keep, rows, facts = toy_case()
    out = rm.wrap_schedule(frames, keep, rows, facts)
    idle = slice(120, 180)                           # counter first + 2: margin +inf
    assert out.keep[idle].tobytes() == keep[idle].tobytes() and out.frames[idle].tobytes() == frames[idle].tobytes()
    assert [tuple(r) for r in out.rows[idle]] == [tuple(r) for r in rows[idle]]
    assert rm.m8_usable(True, np.inf) and rm.stratum(True, np.inf) == 'idle'
    assert rm.stratum(True, np.inf, prov='idle') == 'idle'
    # the prov column decides when it is given: 'idle' with a finite margin is idle (usable), 'text' with +inf passes 5.0
    assert rm.stratum(True, 1.0, prov='idle') == 'idle' and rm.m8_usable(True, 1.0, prov='idle')
    assert rm.stratum(True, np.inf, prov='text') == 'M8HI'


def test_T21_strata_boundary_on_the_float32_value():
    nb = float(np.nextafter(np.float32(5.0), np.float32(0)))
    assert nb == 4.999999523162842                   # the float32 neighbour below 5.0, as LISTEN-SESSION-SPEC 2.4 spells it
    assert rm.stratum(True, np.float32(nb)) == 'M8LO' and rm.stratum(True, np.float32(5.0)) == 'M8HI'
    assert rm.stratum(True, nb) == 'M8LO'            # the float64 widening of that float32 is M8LO too
    assert rm.stratum(True, 4.9999999) == 'M8HI'     # a float64 below 5.0 that rounds to float32 5.0 is M8HI
    assert rm.stratum(True, 4.999999) == 'M8LO'
    assert rm.stratum(True, -1.0) == 'M8LO' and rm.stratum(True, 0.0) == 'M8LO'
    assert rm.stratum(False, 99.0) is None and rm.stratum(False, np.inf) is None
    assert rm.accept_margin() == 5.0
    assert [rm.m8_usable(True, m) for m in (nb, 5.0, 5.0000005, np.inf)] == [False, True, True, True]
    # margin_passes itself rounds to float32 first: the midpoint of nb and 5.0 is 4.99999976..., the float64 values on either side
    assert [rm.margin_passes(v) for v in (4.9999997, 4.9999998, 5.0, nb, np.inf, -np.inf)] == [False, True, True, False, True, False]


def test_T21_strata_counts_of_the_dec4_merged_pair_fixture():
    """ANALYSIS-SPEC / LISTEN-SESSION-SPEC 2.4: of the 506 accepted groups of the 552 of the Dec-4 merged pair 495 are M8HI, 11 are
    M8LO and none is idle; the margin text of the fixture is the exact float32 widening."""
    with open(S.FIX_ROLE1 / 'keys_dec4merged.csv', newline='') as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 552
    counters = [int(r['counter']) for r in rows]
    facts = rm.GroupFacts(counters, [r['accepted'] == '1' for r in rows], np.array([float(r['margin8']) for r in rows], np.float32),
                          choice=[int(r['choice']) for r in rows], margin5=np.array([float(r['margin5']) for r in rows], np.float32))
    facts.check_la()                                 # the fixture is a rule-LA output: no refusal
    strata = [facts.stratum_of(c) for c in counters]
    assert strata.count('M8HI') == 495 and strata.count('M8LO') == 11 and strata.count('idle') == 0
    assert strata.count(None) == 46
    # independent count with plain Python on the text
    lo = [r for r in rows if r['accepted'] == '1' and struct.unpack('<f', struct.pack('<f', float(r['margin8'])))[0] < 5.0]
    assert len(lo) == 11 and [int(r['counter']) for r in lo] == [c for c, s in zip(counters, strata) if s == 'M8LO']


def test_T21_unaccepted_group_untouched_and_rescue_never_read():
    """A group that is not accepted keeps every slot as the pinned scheduler left it (concealed), whatever its margin or its
    alternative candidate; the wrapper never reads alt_choice or rescue (rule LA of LISTEN 4.2 item 3)."""
    first = 43679000
    frames, keep, rows = toy_rows(first, ['unkeyed', 'keyed'])

    class Poisoned(rm.GroupFacts):
        __slots__ = ()
        alt_choice = property(lambda self: (_ for _ in ()).throw(AssertionError('alt_choice read')))
        rescue = property(lambda self: (_ for _ in ()).throw(AssertionError('rescue read')))

    # c0: complete_in, not accepted, a RESCUE group on paper (alt_choice >= 1, margin5 >= 5.0): margin8 is high
    facts = Poisoned([first, first + 1], [False, True], np.array([99.0, 99.0], np.float32))
    out = rm.wrap_schedule(frames, keep, rows, facts)
    assert out.keep.tobytes() == keep.tobytes() and not out.keep[:60].any()
    assert [tuple(r) for r in out.rows] == [tuple(r) for r in rows]
    # the class has no field for them, so a caller cannot pass them
    with pytest.raises(TypeError):
        rm.GroupFacts([first], [False], [1.0], alt_choice=[3])
    with pytest.raises(TypeError):
        rm.GroupFacts([first], [False], [1.0], rescue=[1])
    # an M8LO group stays concealed-by-policy outside the cut set, and a low-margin unaccepted group needs no cut
    facts2 = rm.GroupFacts([first, first + 1], [False, True], np.array([0.0, 99.0], np.float32))
    out2 = rm.wrap_schedule(frames, keep, rows, facts2)
    assert out2.report['m8lo_counters'] == [] and out2.keep.tobytes() == keep.tobytes()


def test_T21_wrapper_is_idempotent_and_does_not_modify_its_inputs():
    first, frames, keep, rows, facts = toy_case()
    f0, k0, r0 = frames.copy(), keep.copy(), list(rows)
    once = rm.wrap_schedule(frames, keep, rows, facts)
    assert frames.tobytes() == f0.tobytes() and keep.tobytes() == k0.tobytes() and rows == r0
    twice = rm.wrap_schedule(once.frames, once.keep, once.rows, facts)
    assert twice.frames.tobytes() == once.frames.tobytes() and twice.keep.tobytes() == once.keep.tobytes()
    assert [tuple(r) for r in twice.rows] == [tuple(r) for r in once.rows]
    assert twice.report['slots_cut'] == 0 and twice.report['m8lo_counters'] == once.report['m8lo_counters']


def test_T21_gated_scheduler_is_left_unchanged():
    """LISTEN B13: if a pinned scheduler is ever re-pinned with the gate built in (no FILL or SOLVED slot in an M8LO group)
    the wrapper changes no slot."""
    first, frames, keep, rows, facts = toy_case()
    gated = rm.wrap_schedule(frames, keep, rows, facts)          # stand-in: an output that already has the gate built in
    again = rm.wrap_schedule(gated.frames, gated.keep, gated.rows, facts)
    assert again.keep.tobytes() == gated.keep.tobytes() and again.frames.tobytes() == gated.frames.tobytes()
    assert [tuple(r) for r in again.rows] == [tuple(r) for r in gated.rows] and again.report['slots_cut'] == 0


def test_T21_planted_key_bytes_of_m8lo_groups_do_not_reach_the_output_toy():
    """Toy of the UT23 property: a stand-in pinned scheduler whose FILL and SOLVED frames and whose not-kept role-1 frames
    are functions of the withheld bytes. After the wrapper the M8LO group's slots do not depend on them."""
    first, _f, keep, rows, facts = toy_case()

    def frames_with(ks_bytes):
        f = np.zeros((len(keep), 33), np.uint8)
        for r in rows:
            slot, role, t = r[0], r[3], r[13]
            c_off = r[2] - first
            if keep[slot]:
                f[slot] = (slot + (0 if role == 0 else ks_bytes[c_off])) % 250 + 1
        return f

    ref = rm.wrap_schedule(frames_with([0, 0, 0, 0, 0]), keep, rows, facts)
    rng = np.random.default_rng(7)
    for _ in range(5):
        planted = [int(x) for x in rng.integers(0, 256, 5)]
        planted[0] = planted[2] = 0            # the M8HI and the idle group keep their bytes; only c1 (M8LO) is perturbed
        out = rm.wrap_schedule(frames_with(planted), keep, rows, facts)
        m8lo = slice(60, 120)
        assert out.keep[m8lo].tobytes() == ref.keep[m8lo].tobytes()
        assert out.frames[m8lo].tobytes() == ref.frames[m8lo].tobytes()
    # and without the wrapper the same planted bytes change the frames of that group (the toy is sensitive)
    plain = frames_with([0, 9, 0, 0, 0])
    assert plain[60:120].tobytes() != frames_with([0, 0, 0, 0, 0])[60:120].tobytes()
    # in a group that is M8-usable different bytes change the emitted frames: the wrapper is not a no-op there
    hi_a = rm.wrap_schedule(frames_with([0, 0, 0, 0, 0]), keep, rows, facts)
    hi_b = rm.wrap_schedule(frames_with([77, 0, 0, 0, 0]), keep, rows, facts)
    assert hi_a.frames[0:60].tobytes() != hi_b.frames[0:60].tobytes()
    assert hi_a.keep[0:60].tobytes() == hi_b.keep[0:60].tobytes()


# ----------------------------------------------------------------------------------------------------------------
# refusals
# ----------------------------------------------------------------------------------------------------------------
def test_T21_refuses_a_keyed_group_without_a_replay_row():
    first = 43679000
    frames, keep, rows = toy_rows(first, ['keyed', 'keyed'])
    facts = toy_facts(first, {0: (True, 9.0)})                   # counter first + 1 has no row: its stratum is unknown
    with pytest.raises(WrapperRefusal) as e:
        rm.wrap_schedule(frames, keep, rows, facts)
    assert e.value.reason == 'keyed_group_not_in_replay' and e.value.detail['counters'] == [first + 1]


@pytest.mark.parametrize('scheduler_keyed,replay_accepted', [(True, False), (False, True)])
def test_T21_refuses_when_the_scheduler_and_the_replay_disagree_on_accepted(scheduler_keyed, replay_accepted):
    first = 43679000
    frames, keep, rows = toy_rows(first, ['keyed' if scheduler_keyed else 'unkeyed'])
    facts = toy_facts(first, {0: (replay_accepted, 9.0)})
    with pytest.raises(WrapperRefusal) as e:
        rm.wrap_schedule(frames, keep, rows, facts)
    assert e.value.reason == 'accepted_mismatch' and e.value.detail['counters'] == [first]


def test_T21_refuses_nan_margin8_of_an_accepted_group_and_accepts_it_for_an_unaccepted_one():
    first = 43679000
    frames, keep, rows = toy_rows(first, ['keyed'])
    with pytest.raises(WrapperRefusal) as e:
        rm.wrap_schedule(frames, keep, rows, toy_facts(first, {0: (True, np.nan)}))
    assert e.value.reason == 'margin8_not_a_number'
    frames, keep, rows = toy_rows(first, ['unkeyed'])
    rm.wrap_schedule(frames, keep, rows, toy_facts(first, {0: (False, np.nan)}))      # no stratum is needed


def test_T21_refuses_legacy_choice_and_accepted_without_top_audit_and_low_margin5():
    c = [43679000, 43679001, 43679002]
    m8 = np.array([9.0, 9.0, 9.0], np.float32)
    ok = rm.GroupFacts(c, [True, False, True], m8, choice=[0, -1, 0], margin5=np.array([9.0, 1.0, 5.0], np.float32))
    ok.check_la()                                                # top audit passed, margin5 >= 5.0 (exactly 5.0 is enough)
    with pytest.raises(WrapperRefusal) as e:
        rm.GroupFacts(c, [True, False, True], m8, choice=[0, 2, 0]).check_la()           # a row of choice > 0
    assert e.value.reason == 'legacy_choice' and e.value.detail['counters'] == [43679001]
    with pytest.raises(WrapperRefusal) as e:
        rm.GroupFacts(c, [True, False, True], m8, choice=[0, -1, -1]).check_la()         # accepted but the top audit failed
    assert e.value.reason == 'accepted_without_top_audit' and e.value.detail['counters'] == [43679002]
    nb = np.nextafter(np.float32(5.0), np.float32(0))
    with pytest.raises(WrapperRefusal) as e:
        rm.GroupFacts(c, [True, False, True], m8, margin5=np.array([9.0, 9.0, nb], np.float32)).check_la()
    assert e.value.reason == 'accepted_below_margin5' and e.value.detail['counters'] == [43679002]
    # an idle group has no margin: margin5 +inf passes, and an idle group is never refused for the margin
    rm.GroupFacts([1, 2], [True, True], np.array([np.inf, 9.0], np.float32), choice=[0, 0],
                  margin5=np.array([np.inf, 6.0], np.float32)).check_la()
    # wrap_schedule runs the check
    first = 43679000
    frames, keep, rows = toy_rows(first, ['keyed'])
    bad = rm.GroupFacts([first], [True], np.array([9.0], np.float32), choice=[1])
    with pytest.raises(WrapperRefusal) as e:
        rm.wrap_schedule(frames, keep, rows, bad)
    assert e.value.reason == 'legacy_choice'


def test_T21_facts_from_keys_npz_refuses_a_file_without_margin8(tmp_path):
    np.savez(tmp_path / 'k.npz', counters=np.array([1, 2], np.uint32), accepted=np.array([True, False]))
    with pytest.raises(WrapperRefusal) as e:
        rm.facts_from_keys_npz(tmp_path / 'k.npz')
    assert e.value.reason == 'margin8_missing'
    np.savez(tmp_path / 'k2.npz', counters=np.array([1, 2], np.uint32), accepted=np.array([True, False]),
             margin8=np.array([np.inf, 7.5], np.float32), choice=np.array([0, -1], np.int16),
             margin5=np.array([np.inf, 7.5], np.float32))
    f = rm.facts_from_keys_npz(tmp_path / 'k2.npz')
    assert f.counters.dtype == np.int64 and f.margin8.dtype == np.float32 and f.stratum_of(1) == 'idle'
    assert f.stratum_of(2) is None and f.stratum_of(3) is None


def test_T21_constants_mismatch_and_shadowed_module_are_refused(monkeypatch):
    import types
    fake = types.SimpleNamespace(ACCEPT_MARGIN=4.5, __file__=str(REPO / 'scripts' / 'group_text_keys.py'))
    monkeypatch.setitem(sys.modules, 'group_text_keys', fake)
    monkeypatch.setattr(rm, '_cache', {})
    with pytest.raises(WrapperRefusal) as e:
        rm.accept_margin()
    assert e.value.reason == 'constants_mismatch'
    shadow = types.ModuleType('frame_policy')
    shadow.__file__ = str(Path('/tmp/not-the-pinned-dir/frame_policy.py'))
    monkeypatch.setitem(sys.modules, 'frame_policy', shadow)
    with pytest.raises(WrapperRefusal) as e:
        rm.treatments()
    assert e.value.reason == 'pinned_module_shadowed'
    nofile = types.SimpleNamespace(FILL='fill', SOLVED='solved', CONCEAL='conceal')        # a module that has no file at all
    monkeypatch.setitem(sys.modules, 'frame_policy', nofile)
    with pytest.raises(WrapperRefusal) as e:
        rm.treatments()
    assert e.value.reason == 'pinned_module_shadowed'


def test_T21_rows_of_one_counter_must_agree_on_keyed():
    first = 43679000
    frames, keep, rows = toy_rows(first, ['keyed'])
    rows = list(rows)
    r = list(rows[5])
    r[7] = 0
    rows[5] = tuple(r)
    with pytest.raises(ValueError):
        rm.wrap_schedule(frames, keep, rows, toy_facts(first, {0: (True, 9.0)}))


def test_T21_m8lo_group_with_a_kept_slot_of_unknown_kind_is_refused():
    """Rule RF names role-1 FILL and role-2/3 SOLVED; a kept non-role-0 slot of any other kind in an M8LO group would be a
    receiver the wrapper does not know, and is not passed through silently."""
    first, frames, keep, rows, facts = toy_case()
    rows = list(rows)
    r = list(rows[60 + 5])                                  # slot 65 of the M8LO group: role 1, CONCEAL
    assert r[3] == 1 and r[13] == CONCEAL
    r[13] = EXACT
    rows[60 + 5] = tuple(r)
    keep = keep.copy()
    keep[60 + 5] = True
    with pytest.raises(ValueError):
        rm.wrap_schedule(frames, keep, rows, facts)


def test_T21_m8lo_group_zeroes_leftover_frames_of_slots_the_policy_concealed():
    """The pinned policy leaves ks[11..15]-dependent plaintext in the frame of a role-1 slot it conceals in an accepted group
    (toy: content 200); in an M8LO group that leftover is zeroed too, in an M8HI group it is not touched."""
    first, frames, keep, rows, facts = toy_case()
    out = rm.wrap_schedule(frames, keep, rows, facts)
    for slot in range(60):
        if slot % 4 != 0 and not keep[slot]:
            assert frames[slot].tolist() == [200] * 33            # the toy input has the leftover in the M8HI group
            assert out.frames[slot].tolist() == [200] * 33        # and the M8HI group keeps it
            assert not out.frames[60 + slot].any()                # the M8LO group does not
    assert out.keep.tobytes() == np.array([bool(k) and not (60 <= n < 120 and n % 4 != 0) for n, k in enumerate(keep)]).tobytes()


def test_T21_rows_must_cover_every_slot_exactly_once_in_order():
    """Rule RF is applied through the decision rows: a slot with no row (a kept frame nobody examined) is refused."""
    first, frames, keep, rows, facts = toy_case()
    with pytest.raises(ValueError):
        rm.wrap_schedule(frames, keep, rows[:-1], facts)                       # one row short
    with pytest.raises(ValueError):
        rm.wrap_schedule(frames, keep, rows[:70] + rows[71:] + [rows[70]], facts)   # out of order
    dup = list(rows)
    dup[71] = dup[70]
    with pytest.raises(ValueError):
        rm.wrap_schedule(frames, keep, dup, facts)                              # a slot twice, another missing
    with pytest.raises(ValueError):
        rm.wrap_schedule(frames[:-1], keep[:-1], rows, facts)                   # fewer slots than rows


# ----------------------------------------------------------------------------------------------------------------
# the pinned interface the wrapper stands on
# ----------------------------------------------------------------------------------------------------------------
def test_T21_row_columns_and_treatment_names_are_the_pinned_ones():
    sc = S.sched()
    assert tuple(sc.COLUMNS) == rm.ROW_COLUMNS
    import frame_policy
    assert rm.treatments() == ('fill', 'solved', 'conceal') == (frame_policy.FILL, frame_policy.SOLVED, frame_policy.CONCEAL)
    assert frame_policy.EXACT == 'exact'


def test_T21_wrapper_text_files_are_ascii_without_tabs_or_todo():
    for path in (M1 / 'receiver_m8.py', Path(__file__), S.HERE / 'step3_support.py', S.HERE / 'test_step3_scheduler.py'):
        text = path.read_bytes().decode('ascii')
        assert '\t' not in text, path
        assert 'TO' + 'DO' not in text, path


def test_T21_module_imports_no_m1lib_and_nothing_at_import_time():
    """receiver_m8.py is a single pinned file: its static imports are the standard library and numpy; the pinned scheduler
    modules are imported on first use only. A fresh interpreter importing it loads none of them."""
    tree = ast.parse((M1 / 'receiver_m8.py').read_text())
    top = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            top |= {a.name.split('.')[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            top.add(node.module.split('.')[0])
    assert top == {'hashlib', 'importlib', 'sys', 'collections', 'pathlib', 'numpy'}
    code = ("import sys; sys.path.insert(0, %r); before = list(sys.path); import receiver_m8; "
            "bad = [m for m in ('scheduler', 'frame_policy', 'group_text_keys', 'keyed_listen', 'm1lib') if m in sys.modules]; "
            "print(bad, sys.path == before)" % str(M1))
    p = subprocess.run([sys.executable, '-I', '-c', code], cwd='/', capture_output=True, text=True,
                       env={'PATH': '/usr/bin:/bin'})
    assert p.returncode == 0, p.stderr
    assert p.stdout.strip() == '[] True'


def test_T21_module_is_deterministic_and_reports_its_own_hash():
    assert rm.module_sha256() == hashlib.sha256((M1 / 'receiver_m8.py').read_bytes()).hexdigest()
    assert rm.AS_BUILT_SENTENCE == 'receiver as built: role-1 fill not gated on margin8'
    assert rm.RULES == ('RF', 'LA') and rm.RECEIVER_DATE == '2026-12-05'


# ----------------------------------------------------------------------------------------------------------------
# T21: the pin tables are unchanged (and no pin is written for the wrapper here)
# ----------------------------------------------------------------------------------------------------------------
def _table_rows(spec_name, start_pat, end_pat):
    text = (M1 / spec_name).read_text()
    s = re.search(start_pat, text, re.M)
    assert s, start_pat
    e = re.search(end_pat, text[s.end():], re.M)
    assert e, end_pat
    seg = text[s.end():s.end() + e.start()]
    out = []
    for line in seg.splitlines():
        m = re.match(r'\|\s*([^|]+?)\s*\|\s*([0-9a-f]{64})\s*\|', line)
        if m:
            out.append((m.group(1).strip('`'), m.group(2)))
    return out


PIN_TABLES = {
    'ANALYSIS-SPEC 6.5 hard pins': ('ANALYSIS-SPEC.md', r'^Hard pins \(six files', r'^INFO only', 6),
    'LISTEN-SESSION-SPEC 3.1': ('LISTEN-SESSION-SPEC.md', r'^3\.1 Stage-1 pins', r'^3\.2 ', 21),
    'LISTEN-SESSION-SPEC 3.5': ('LISTEN-SESSION-SPEC.md', r'^3\.5 Import closure', r'^3\.6 ', 8),
}
PIN_ROWS = [(name, f, h) for name, (spec, a, b, n) in PIN_TABLES.items() for f, h in _table_rows(spec, a, b)]


def test_T21_pin_tables_have_the_row_counts_the_specs_state():
    for name, (spec, a, b, n) in PIN_TABLES.items():
        assert len(_table_rows(spec, a, b)) == n, name


@pytest.mark.parametrize('table,path,sha', PIN_ROWS, ids=['%s::%s' % (t, p) for t, p, _ in PIN_ROWS])
def test_T21_hash_of_every_pinned_file_is_unchanged(table, path, sha):
    f = REPO / path
    if not f.is_file():
        pytest.skip('pinned file %s is not on this machine' % path)
    assert hashlib.sha256(f.read_bytes()).hexdigest() == sha


def test_T21_no_pin_for_the_wrapper_is_written_here():
    """The pin row of receiver_m8.py stays empty until the freeze pin script fills it: this build wrote no sha256 for the
    wrapper in any spec table or in pins.json. If the pin script has filled a row, it must equal the file (so the test stays
    true after the freeze)."""
    mine = rm.module_sha256()
    for spec in ('ANALYSIS-SPEC.md', 'ROLE1-TRUTH-SPEC.md', 'LISTEN-SESSION-SPEC.md'):
        text = (M1 / spec).read_text()
        for line in text.splitlines():
            if line.lstrip().startswith('|') and 'receiver_m8.py' in line.split('|')[1]:
                m = re.search(r'\b([0-9a-f]{64})\b', line)
                if m:
                    assert m.group(1) == mine, '%s carries a pin for receiver_m8.py that differs from the file' % spec
    import json
    pins = json.loads((S.FIX_LISTEN / 'pins.json').read_text())
    assert all(p['file'] != 'examples/dec05/m1-capture/receiver_m8.py' for p in pins['pins'])      # no row in the pin list
    for entry in ([pins['not_yet_pinned']] if isinstance(pins['not_yet_pinned'], dict) else pins['not_yet_pinned']):
        if entry['file'].endswith('receiver_m8.py'):
            assert 'sha256' not in entry or entry['sha256'] == mine      # the row is empty until the pin script fills it
    # the module never writes anything: its source has no file-write call
    src = (M1 / 'receiver_m8.py').read_text()
    assert not re.search(r'\bopen\(|write_text|write_bytes|np\.save', src)
