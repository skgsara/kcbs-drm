"""Step 7, piece X1 (a): the condition-1 counter of slots without a named rule (m1lib/condition1_counter.py).

Spec words under test: ANALYSIS-SPEC 0.6 (a) "the condition-1 counter of slots without a named rule (the existing
scheduled_listen.py decisions.csv plus a counter; plan row 1)"; plan section 1 row 1 "every decided slot carries a named rule;
count of slots with no named rule; pass rule 0 unnamed cells"; protocol 1 "Every cell of (role, family, key state, reception
gap) has a named rule - no decoder default".

Evidence that is not the module's own output:
  * the reasons that the pinned policy (examples/dec04/scheduler/frame_policy.decide) can emit over its WHOLE input space,
    enumerated here, against the table of named rules (every emitted reason is named and no name is dead), with the treatment
    of each cell written out again in this file from the protocol 1 table and DESIGN.md (an independent oracle);
  * the three reasons of the M8 wrapper receiver_m8.py (its own constants);
  * the scheduler's own report.json next to each development decisions.csv (its `summary.reasons` and `treatments`, counted by
    the scheduler from its rows, not by this module);
  * planted rows with a hand count.
Development data: the five real decisions.csv under work/store-wiring (Dec-4 pair and Edogawa cell, scheduler gate none); the
tests skip with the reason when they are not restored. Nothing is written under a tracked directory.
"""
import csv
import itertools
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import step3_support as S3  # noqa: E402  (puts m1-capture, scripts and the scheduler directory on sys.path)

from m1lib import condition1_counter as C  # noqa: E402
from m1lib.contract import Refusal  # noqa: E402

M1 = HERE.parent
REPO = S3.REPO
STORE = REPO / 'work' / 'store-wiring'
DEV_FILES = {
    'pair': STORE / 'sched-multi-pair-none',            # the merged Dec-4 pair, 77220 slots
    'edo': STORE / 'sched-new-edo2228-none',            # one Edogawa cell, 3060 slots
}
HEADER = ['slot', 't_s', 'counter', 'role', 'mode', 'mode_class', 'received', 'keyed', 'live', 'lsf_solved', 'v1_pass',
          'v3_conf', 'gain_solved', 'treatment', 'reason']

# the 23 named rules, typed out from the protocol 1 table, DESIGN.md and ANALYSIS-SPEC 3.12 (treatment of each)
EXPECTED_RULES = {
    'missing': 'conceal', 'unkeyed_group': 'conceal', 'role0_keyed': 'exact',
    'role1_fill': 'fill', 'role1_fill_gain': 'fill', 'role1_no_donor': 'conceal',
    'role1_tcx20_conceal': 'conceal', 'role1_hq_conceal': 'conceal', 'role1_other_conceal': 'conceal',
    'hidden_tcx20_conceal': 'conceal', 'hidden_hq_conceal': 'conceal', 'hidden_other_conceal': 'conceal',
    'hidden_gate_none': 'conceal', 'hidden_group_incomplete': 'conceal', 'hidden_unsolved': 'conceal',
    'hidden_v1_accept': 'solved', 'hidden_v3_accept': 'solved', 'hidden_all_accept': 'solved',
    'hidden_v1_reject': 'conceal', 'hidden_v3_reject': 'conceal',
    'm8lo_role1_fill': 'conceal', 'm8lo_role2_solved': 'conceal', 'm8lo_role3_solved': 'conceal',
}


def need_dev(key):
    d = DEV_FILES[key]
    if not (d / 'decisions.csv').is_file() or not (d / 'report.json').is_file():
        pytest.skip('development decisions.csv not restored: %s' % d)
    return d


def write_csv(path, rows, header=HEADER):
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh, lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)
    return path


def mk(slot, reason, role=0, cls='acelp', received=1, keyed=1, treatment=None):
    """One decisions.csv row (text fields as the scheduler writes them). treatment defaults to the rule's own."""
    if treatment is None:
        treatment = EXPECTED_RULES.get(reason, 'conceal')
    return [slot, round(slot / 50, 2), 44406093 + slot // 60, role, '' if not received else '61', cls if received else '',
            received, keyed, 0, 0, 0, '', 0, treatment, reason]


def hand_rows():
    """Ten rows with a hand count: six named and consistent, two blank reasons, one invented reason, one wrong-case name."""
    return [
        mk(0, 'role0_keyed', role=0),
        mk(1, 'role1_fill', role=1),
        mk(2, 'hidden_gate_none', role=2),
        mk(3, 'hidden_hq_conceal', role=3, cls='hq'),
        mk(4, 'unkeyed_group', role=0, keyed=0),
        mk(5, 'missing', role=1, received=0, keyed=0),
        mk(6, '', role=2),
        mk(7, '', role=3),
        mk(8, 'decoder_default', role=0),
        mk(9, 'Role0_keyed', role=0),
    ]


# ----------------------------------------------------------------------------------------------------------------
# the table of named rules against the code that writes the reasons
# ----------------------------------------------------------------------------------------------------------------
def test_X1a_named_rules_are_exactly_the_typed_list():
    assert {k: v.treatment for k, v in C.NAMED_RULES.items()} == EXPECTED_RULES
    assert len(C.NAMED_RULES) == 23
    assert set(C.TREATMENTS) == {'exact', 'solved', 'fill', 'conceal'}
    assert C.PLAN_PASS_RULE_UNNAMED == 0


def protocol_treatment(role, cls, ev, gate):
    """The treatment the protocol 1 table and DESIGN.md prescribe for a cell, written out again here (not read from the code)."""
    if not ev.received:
        return 'conceal'                                  # missing group: EVS PLC
    if not ev.keyed:
        return 'conceal'                                  # received-unkeyed group: conceal
    if role == 0:
        return 'exact'                                    # role 0 / any / keyed
    acelp_family = cls in ('acelp', 'inactive')
    if role == 1:
        return 'fill' if (acelp_family and ev.prev_received) else 'conceal'
    if not acelp_family:
        return 'conceal'                                  # roles 2, 3 / TCX20, HQ, other
    if gate == 'none' or not ev.live or not ev.lsf_solved:
        return 'conceal'
    passes = {'v1': ev.v1_pass, 'v3': ev.v3_pass, 'all': True}[gate]
    return 'solved' if passes else 'conceal'


def enumerate_policy():
    """Every (role, mode class, evidence, gate, role1-gain switch) the pinned frame_policy.decide accepts: 4 x 5 x 256 x 4 x 3."""
    import frame_policy as fp
    flags = ('received', 'keyed', 'prev_received', 'live', 'lsf_solved', 'v1_pass', 'v3_pass', 'gain_solved')
    for role, cls in itertools.product(range(4), fp.MODE_CLASSES):
        for bits in itertools.product((False, True), repeat=len(flags)):
            ev = fp.Evidence(**dict(zip(flags, bits)))
            for gate in fp.GATES:
                for gain in (None, True, False):
                    treatment, reason = fp.decide(role, cls, ev, fp.Config(gate=gate, role1_gain=gain))
                    yield role, cls, ev, gate, treatment, reason


def test_X1a_every_cell_of_the_pinned_policy_has_a_named_rule_and_the_protocol_treatment():
    """No decoder default: over the whole input space of frame_policy.decide every emitted reason is a named rule, carries the
    treatment the protocol prescribes for that cell, and sits in the cell the table declares for it."""
    emitted = {}
    n = 0
    for role, cls, ev, gate, treatment, reason in enumerate_policy():
        n += 1
        assert reason in C.NAMED_RULES, reason
        assert treatment == protocol_treatment(role, cls, ev, gate), (role, cls, ev, gate, treatment, reason)
        assert C.NAMED_RULES[reason].treatment == treatment
        shown_cls = cls if ev.received else ''             # the scheduler writes no mode class for a slot it did not receive
        row = dict(role=str(role), mode_class=shown_cls, received=str(int(ev.received)), keyed=str(int(ev.keyed)),
                   treatment=treatment, reason=reason)
        assert C.row_consistent(row, C.NAMED_RULES[reason]), row
        emitted.setdefault(reason, set()).add((role, shown_cls, int(ev.received), int(ev.keyed)))
    assert n == 4 * 5 * 256 * 4 * 3
    # no name of the table that frame_policy writes is dead, and no cell declared by the table is unreachable
    from_policy = {k for k, v in C.NAMED_RULES.items() if v.source == 'frame_policy.decide'}
    assert set(emitted) == from_policy and len(from_policy) == 20
    for reason in from_policy:
        r = C.NAMED_RULES[reason]
        declared = set(itertools.product(r.roles, r.classes, (0, 1) if r.received is None else (r.received,),
                                         (0, 1) if r.keyed is None else (r.keyed,)))
        assert emitted[reason] == declared, reason


def test_X1a_the_policy_enumeration_counts_zero_unnamed_slots():
    """The same enumeration as decisions.csv rows, run through the counter: 0 unnamed, 0 inconsistent."""
    rows = []
    for role, cls, ev, gate, treatment, reason in enumerate_policy():
        rows.append(dict(role=str(role), mode_class=cls if ev.received else '', received=str(int(ev.received)),
                         keyed=str(int(ev.keyed)), treatment=treatment, reason=reason))
    res = C.count_rows(rows)
    assert res['slots'] == len(rows) == 61440
    assert res['unnamed'] == 0 and res['inconsistent'] == 0
    assert sum(res['named_by_reason'].values()) == 61440


def test_X1a_the_wrapper_receiver_m8_names_its_three_reasons():
    import receiver_m8 as rm
    wrapper = {rm.REASON_FILL, *rm.REASON_SOLVED.values()}
    assert wrapper == {'m8lo_role1_fill', 'm8lo_role2_solved', 'm8lo_role3_solved'}
    assert {k for k, v in C.NAMED_RULES.items() if v.source == 'receiver_m8'} == wrapper
    assert wrapper <= set(C.NAMED_RULES)


def test_X1a_rows_written_by_the_wrapper_are_all_named():
    """The decision rows rule RF writes (hand-worked toy schedule of the step-3 tests: keyed, M8LO, idle, unkeyed and missing
    groups) are all named, and an M8LO group's concealed fill and solved slots carry the m8lo reasons."""
    import receiver_m8 as rm
    from test_step3_wrapper import toy_case
    first, frames, keep, rows, facts = toy_case()
    out = rm.wrap_schedule(frames, keep, rows, facts)
    dict_rows = [dict(zip(rm.ROW_COLUMNS, map(str, r))) for r in out.rows]
    res = C.count_rows(dict_rows)
    assert res['slots'] == 300 and res['unnamed'] == 0 and res['inconsistent'] == 0
    # 8 role-1 fill slots, 5 role-2 and 5 role-3 solved slots of the one M8LO group (hand count in test_step3_wrapper)
    assert (res['named_by_reason']['m8lo_role1_fill'], res['named_by_reason']['m8lo_role2_solved'],
            res['named_by_reason']['m8lo_role3_solved']) == (8, 5, 5)


# ----------------------------------------------------------------------------------------------------------------
# the count itself
# ----------------------------------------------------------------------------------------------------------------
def test_X1a_planted_rows_have_the_hand_count(tmp_path):
    """Six named rows, two blank reasons, one invented reason and one name in the wrong case: 4 unnamed of 10."""
    p = write_csv(tmp_path / 'decisions.csv', hand_rows())
    res = C.analyse_file(p)
    assert res['slots'] == 10 and res['unnamed'] == 4
    assert res['unnamed_by_reason'] == {'<empty>': 2, 'Role0_keyed': 1, 'decoder_default': 1}
    assert res['named_by_reason'] == {'hidden_gate_none': 1, 'hidden_hq_conceal': 1, 'missing': 1, 'role0_keyed': 1,
                                      'role1_fill': 1, 'unkeyed_group': 1}
    assert res['inconsistent'] == 0 and res['slot_gaps'] == 0 and res['plan_pass_rule_unnamed'] == 0
    assert res['by_treatment'] == {'conceal': 8, 'exact': 1, 'fill': 1}


def test_X1a_a_reason_with_stray_whitespace_or_a_plausible_unlisted_name_is_unnamed(tmp_path):
    """Names are exact strings: a padded name and the reasons the pinned policy cannot write (role1_acelp_conceal, which
    would be a decoder default for an ACELP role-1 slot) are not rules of the table."""
    rows = [mk(0, ' role0_keyed'), mk(1, 'role0_keyed '), mk(2, 'role1_acelp_conceal', role=1), mk(3, 'role1_inactive_conceal', role=1),
            mk(4, 'hidden_all_reject', role=2), mk(5, 'role0_keyed')]
    res = C.analyse_file(write_csv(tmp_path / 'd.csv', rows))
    assert res['unnamed'] == 5 and res['slots'] == 6 and res['named_by_reason'] == {'role0_keyed': 1}


def test_X1a_inconsistent_rows_are_information_and_not_part_of_the_count(tmp_path):
    """A named reason in a cell the rule does not declare (or with another treatment) is counted apart, as information."""
    rows = [
        mk(0, 'role0_keyed', role=2),                              # role 0 rule on a role-2 slot
        mk(1, 'role0_keyed', role=0, treatment='conceal'),         # wrong treatment
        mk(2, 'role1_fill', role=1, cls='tcx20'),                  # fill of a TCX20 slot
        mk(3, 'missing', role=0, received=1),                      # missing, but the slot was received
        mk(4, 'unkeyed_group', role=0, keyed=1),                   # unkeyed, but keyed
        mk(5, 'role0_keyed', role=0),                              # consistent
    ]
    res = C.analyse_file(write_csv(tmp_path / 'd.csv', rows))
    assert res['unnamed'] == 0 and res['slots'] == 6
    assert res['inconsistent'] == 5
    assert res['inconsistent_by_reason'] == {'missing': 1, 'role0_keyed': 2, 'role1_fill': 1, 'unkeyed_group': 1}


def test_X1a_slot_gaps_are_counted_as_information(tmp_path):
    rows = [mk(s, 'role0_keyed') for s in (0, 1, 2, 5, 9)]
    res = C.analyse_file(write_csv(tmp_path / 'd.csv', rows))
    assert res['slots'] == 5 and res['slot_gaps'] == (9 - 0 + 1) - 5 == 5 and res['unnamed'] == 0


def test_X1a_extra_columns_and_column_order_are_accepted(tmp_path):
    p = tmp_path / 'd.csv'
    p.write_text('reason,extra,slot,role,mode_class,received,keyed,treatment\n'
                 'role0_keyed,x,0,0,acelp,1,1,exact\nunkeyed_group,y,1,1,tcx20,1,0,conceal\nnope,z,2,2,hq,1,1,conceal\n')
    res = C.analyse_file(p)
    assert (res['slots'], res['unnamed'], res['inconsistent']) == (3, 1, 0)


# ----------------------------------------------------------------------------------------------------------------
# the report line
# ----------------------------------------------------------------------------------------------------------------
def test_X1a_report_line_text(tmp_path):
    p = write_csv(tmp_path / 'd.csv', hand_rows())
    res = C.analyse_file(p)
    line = C.report_line(res)
    assert line == ('M1 condition 1 (policy table; plan row 1; report only, not a gate): unnamed slots 4 of 10 '
                    '(plan pass rule: 0 unnamed); unnamed reasons: <empty> x2, Role0_keyed x1, decoder_default x1; '
                    'information: inconsistent rows 0, slot gaps 0; %s' % p)
    clean = C.analyse_file(write_csv(tmp_path / 'e.csv', [mk(0, 'role0_keyed'), mk(1, 'role1_fill', role=1)]))
    assert C.report_line(clean) == ('M1 condition 1 (policy table; plan row 1; report only, not a gate): unnamed slots 0 of 2 '
                                    '(plan pass rule: 0 unnamed); information: inconsistent rows 0, slot gaps 0; %s' % (tmp_path / 'e.csv'))
    assert C.report_line(clean, label='block 6140').endswith('; block 6140')
    line.encode('ascii')


def test_X1a_module_text_is_ascii_without_tabs_or_todo():
    src = (M1 / 'm1lib' / 'condition1_counter.py').read_text(encoding='utf-8')
    src.encode('ascii')
    assert '\t' not in src and ('TO' + 'DO') not in src


# ----------------------------------------------------------------------------------------------------------------
# the cell of every rule, against a hand-written table (independent of C.NAMED_RULES)
# ----------------------------------------------------------------------------------------------------------------
ACELP2 = ('acelp', 'inactive')
NON_ACELP = ('tcx20', 'hq', 'other')
EVERY_CLASS = ACELP2 + NON_ACELP
# reason -> (treatment, roles, classes, received, keyed); received and keyed None = either value. Typed from the protocol 1 table,
# DESIGN.md and ANALYSIS-SPEC 3.12 rule RF, not read from the module.
CELLS = {
    'missing': ('conceal', (0, 1, 2, 3), ('',), 0, None),
    'unkeyed_group': ('conceal', (0, 1, 2, 3), EVERY_CLASS, 1, 0),
    'role0_keyed': ('exact', (0,), EVERY_CLASS, 1, 1),
    'role1_fill': ('fill', (1,), ACELP2, 1, 1),
    'role1_fill_gain': ('fill', (1,), ACELP2, 1, 1),
    'role1_no_donor': ('conceal', (1,), ACELP2, 1, 1),
    'role1_tcx20_conceal': ('conceal', (1,), ('tcx20',), 1, 1),
    'role1_hq_conceal': ('conceal', (1,), ('hq',), 1, 1),
    'role1_other_conceal': ('conceal', (1,), ('other',), 1, 1),
    'hidden_tcx20_conceal': ('conceal', (2, 3), ('tcx20',), 1, 1),
    'hidden_hq_conceal': ('conceal', (2, 3), ('hq',), 1, 1),
    'hidden_other_conceal': ('conceal', (2, 3), ('other',), 1, 1),
    'hidden_gate_none': ('conceal', (2, 3), ACELP2, 1, 1),
    'hidden_group_incomplete': ('conceal', (2, 3), ACELP2, 1, 1),
    'hidden_unsolved': ('conceal', (2, 3), ACELP2, 1, 1),
    'hidden_v1_accept': ('solved', (2, 3), ACELP2, 1, 1),
    'hidden_v3_accept': ('solved', (2, 3), ACELP2, 1, 1),
    'hidden_all_accept': ('solved', (2, 3), ACELP2, 1, 1),
    'hidden_v1_reject': ('conceal', (2, 3), ACELP2, 1, 1),
    'hidden_v3_reject': ('conceal', (2, 3), ACELP2, 1, 1),
    'm8lo_role1_fill': ('conceal', (1,), ACELP2, 1, 1),
    'm8lo_role2_solved': ('conceal', (2,), ACELP2, 1, 1),
    'm8lo_role3_solved': ('conceal', (3,), ACELP2, 1, 1),
}


def test_X1a_every_rule_declares_exactly_its_hand_written_cell():
    """Over the whole grid of (role 0-3, mode class or blank, received, keyed, treatment) a row is consistent with a rule exactly
    when it sits in the cell of the hand-written table above: no rule is wider (a role, a class, a received or keyed value too
    many) and none is narrower. Includes the three M8LO rules of the wrapper, whose cells the policy enumeration does not reach."""
    assert set(CELLS) == set(C.NAMED_RULES) and len(CELLS) == 23
    n = 0
    for reason, (treatment, roles, classes, received, keyed) in CELLS.items():
        rule = C.NAMED_RULES[reason]
        for role, cls, rec, key, tr in itertools.product(range(4), EVERY_CLASS + ('',), (0, 1), (0, 1), C.TREATMENTS):
            row = dict(role=str(role), mode_class=cls, received=str(rec), keyed=str(key), treatment=tr, reason=reason)
            want = (tr == treatment and role in roles and cls in classes and (received is None or rec == received)
                    and (keyed is None or key == keyed))
            assert C.row_consistent(row, rule) is want, (reason, row)
            n += 1
    assert n == 23 * 4 * 6 * 2 * 2 * 4


@pytest.mark.parametrize('reason,role', [('m8lo_role1_fill', 1), ('m8lo_role2_solved', 2), ('m8lo_role3_solved', 3)])
def test_X1a_an_m8lo_row_in_another_role_or_family_is_inconsistent_not_unnamed(tmp_path, reason, role):
    """The row of rule RF sits in its own role only: the same reason on another role, on a TCX20, HQ or other slot, on an unreceived
    or unkeyed slot, or with a treatment other than conceal is counted as inconsistent information, and never as unnamed."""
    rows = [mk(0, reason, role=role, cls='acelp'),                        # consistent
            mk(1, reason, role=role, cls='inactive'),                     # consistent
            mk(2, reason, role=(role % 3) + 1, cls='acelp'),              # another role
            mk(3, reason, role=0, cls='acelp'),
            mk(4, reason, role=role, cls='tcx20'),
            mk(5, reason, role=role, cls='hq'),
            mk(6, reason, role=role, cls='other'),
            mk(7, reason, role=role, cls='acelp', keyed=0),
            mk(8, reason, role=role, cls='acelp', received=0, keyed=0),
            mk(9, reason, role=role, cls='acelp', treatment='solved')]
    res = C.analyse_file(write_csv(tmp_path / 'd.csv', rows))
    assert res['slots'] == 10 and res['unnamed'] == 0 and res['inconsistent'] == 8
    assert res['inconsistent_by_reason'] == {reason: 8}


# ----------------------------------------------------------------------------------------------------------------
# row_consistent on flags that are not 0 or 1 (a rule that leaves received or keyed open must still refuse them)
# ----------------------------------------------------------------------------------------------------------------
OPEN_RULE = C.Rule('conceal', (0, 1, 2, 3), ('acelp',), None, None, 'test', 'a rule that leaves received and keyed open')


@pytest.mark.parametrize('bad', ['2', '-1', '10', 'x', '', ' ', '1.0', '0.5', 'True', None])
def test_X1a_a_flag_that_is_not_zero_or_one_is_never_consistent(bad):
    base = dict(role='0', mode_class='acelp', received='1', keyed='1', treatment='conceal', reason='open')
    assert C.row_consistent(base, OPEN_RULE) is True
    for good in ('0', '1'):
        assert C.row_consistent(dict(base, received=good, keyed=good), OPEN_RULE) is True
    assert C.row_consistent(dict(base, received=bad), OPEN_RULE) is False
    assert C.row_consistent(dict(base, keyed=bad), OPEN_RULE) is False
    assert C.row_consistent(dict(base, received=bad, keyed=bad), OPEN_RULE) is False
    res = C.count_rows([dict(base, received=bad), dict(base, keyed=bad), dict(base)], rules={'open': OPEN_RULE})
    assert (res['slots'], res['unnamed'], res['inconsistent']) == (3, 0, 2)


def test_X1a_a_flag_that_is_not_zero_or_one_is_inconsistent_with_a_named_rule_too():
    for bad in ('2', 'x', '', '-1'):
        for reason in ('role0_keyed', 'unkeyed_group', 'missing'):
            r = C.NAMED_RULES[reason]
            row = dict(role='0', mode_class='' if reason == 'missing' else 'acelp', received='0' if reason == 'missing' else '1',
                       keyed='0' if reason != 'role0_keyed' else '1', treatment=r.treatment, reason=reason)
            assert C.row_consistent(row, r) is True
            assert C.row_consistent(dict(row, received=bad), r) is False, (reason, bad)
            assert C.row_consistent(dict(row, keyed=bad), r) is False, (reason, bad)


def test_X1a_analyse_file_counts_against_the_rules_it_is_given(tmp_path):
    """The rules argument reaches the count: a file read against a two-rule table has every other reason unnamed."""
    p = write_csv(tmp_path / 'd.csv', [mk(0, 'role0_keyed'), mk(1, 'role1_fill', role=1), mk(2, 'role1_fill', role=1)])
    two = {'role0_keyed': C.NAMED_RULES['role0_keyed']}
    res = C.analyse_file(p, rules=two)
    assert (res['unnamed'], res['unnamed_by_reason'], res['named_by_reason']) == (2, {'role1_fill': 2}, {'role0_keyed': 1})
    assert C.analyse_file(p)['unnamed'] == 0


# ----------------------------------------------------------------------------------------------------------------
# slot gaps, the report line cap and the JSON, on inputs the first tests left open
# ----------------------------------------------------------------------------------------------------------------
def test_X1a_slot_gaps_do_not_depend_on_the_order_of_the_rows(tmp_path):
    """Gaps are the slots missing between the smallest and the largest slot, whatever order the rows are written in."""
    for order, gaps in (([9, 0, 5, 1, 2], 5), ([0, 1, 2, 5, 9], 5), ([2, 1, 0, 9, 5], 5), ([5, 9, 2, 1, 0], 5),
                        ([103, 100], 2), ([100, 103], 2), ([7], 0), ([4, 3, 5], 0), ([3, 5, 4], 0), ([50, 0], 49)):
        res = C.analyse_file(write_csv(tmp_path / 'd.csv', [mk(s, 'role0_keyed') for s in order]))
        assert res['slot_gaps'] == gaps, order
        assert res['slots'] == len(order)
    line = C.report_line(C.analyse_file(write_csv(tmp_path / 'e.csv', [mk(s, 'role0_keyed') for s in (30, 10, 20)])))
    assert 'slot gaps 18;' in line                                        # 10..30 is 21 slots, 3 present


def test_X1a_report_line_lists_the_three_most_frequent_unnamed_reasons_only(tmp_path):
    """Five distinct unnamed reasons: the line names the three most frequent (ties by name), never more, and says nothing of the
    rest; with fewer than three it names what there is."""
    rows, slot = [], 0
    for reason, n in (('zeta', 1), ('beta', 4), ('delta', 2), ('gamma', 2), ('epsilon', 3)):
        for _ in range(n):
            rows.append(mk(slot, reason))
            slot += 1
    p = write_csv(tmp_path / 'd.csv', rows)
    res = C.analyse_file(p)
    assert res['unnamed'] == 12 and len(res['unnamed_by_reason']) == 5          # the result keeps all five
    line = C.report_line(res)
    assert '; unnamed reasons: beta x4, epsilon x3, delta x2; information:' in line
    for other in ('gamma', 'zeta'):
        assert other not in line
    assert line.count(' x') == 3
    two = C.report_line(C.analyse_file(write_csv(tmp_path / 'e.csv', [mk(0, 'b'), mk(1, 'a'), mk(2, 'a')])))
    assert '; unnamed reasons: a x2, b x1; information:' in two
    exactly_three = C.report_line(C.analyse_file(write_csv(tmp_path / 'f.csv', [mk(0, 'c'), mk(1, 'b'), mk(2, 'a')])))
    assert '; unnamed reasons: a x1, b x1, c x1; information:' in exactly_three


def test_X1a_cli_json_keys_are_sorted_at_every_level(tmp_path):
    bad = write_csv(tmp_path / 'bad.csv', hand_rows())
    out = tmp_path / 'r.json'
    assert C.main([str(bad), str(tmp_path / 'absent.csv'), '--json', str(out)]) == 2
    text = out.read_text()
    assert text == json.dumps(json.loads(text), sort_keys=True, indent=1) + '\n'
    entry = json.loads(text)['condition1'][0]
    assert list(entry) == sorted(entry) and list(entry)[0] == 'by_treatment'
    assert list(json.loads(text)['condition1'][1]) == ['detail', 'file', 'measured', 'reasons']


# ----------------------------------------------------------------------------------------------------------------
# refusals: the file is NOT MEASURED, nothing is counted
# ----------------------------------------------------------------------------------------------------------------
def refusal_of(path):
    with pytest.raises(Refusal) as e:
        C.analyse_file(path)
    return e.value


def test_X1a_refuses_a_missing_file(tmp_path):
    e = refusal_of(tmp_path / 'absent.csv')
    assert e.reasons == ['missing_file']
    assert C.not_measured_line('absent.csv', e) == ('M1 condition 1 (policy table; plan row 1; report only, not a gate): '
                                                    'NOT MEASURED (missing_file); absent.csv')


@pytest.mark.parametrize('drop', ['reason', 'slot', 'treatment', 'role', 'mode_class', 'received', 'keyed'])
def test_X1a_refuses_a_file_without_a_column_it_reads(tmp_path, drop):
    i = HEADER.index(drop)
    rows = [[v for j, v in enumerate(r) if j != i] for r in hand_rows()]
    p = write_csv(tmp_path / 'd.csv', rows, header=[h for h in HEADER if h != drop])
    assert refusal_of(p).reasons == ['missing_column_%s' % drop]


def test_X1a_refuses_a_file_without_two_columns_and_names_both(tmp_path):
    keep = [h for h in HEADER if h not in ('reason', 'keyed')]
    rows = [[v for h, v in zip(HEADER, r) if h in keep] for r in hand_rows()]
    p = write_csv(tmp_path / 'd.csv', rows, header=keep)
    assert refusal_of(p).reasons == ['missing_column_keyed', 'missing_column_reason']


def test_X1a_refuses_an_empty_file_and_a_header_only_file(tmp_path):
    p = tmp_path / 'empty.csv'
    p.write_text('')
    assert refusal_of(p).reasons == ['missing_column_slot', 'missing_column_role', 'missing_column_mode_class',
                                     'missing_column_received', 'missing_column_keyed', 'missing_column_treatment',
                                     'missing_column_reason']
    assert refusal_of(write_csv(tmp_path / 'h.csv', [])).reasons == ['no_slots']


def test_X1a_refuses_a_duplicate_slot_a_bad_slot_and_a_malformed_row(tmp_path):
    rows = hand_rows()
    dup = rows + [mk(3, 'role0_keyed')]
    e = refusal_of(write_csv(tmp_path / 'dup.csv', dup))
    assert e.reasons == ['duplicate_slot'] and e.detail['slot'] == 3 and e.detail['line'] == 12
    for bad in ('x', '', '-1', '1.5'):
        r = hand_rows()
        r[4][0] = bad
        assert refusal_of(write_csv(tmp_path / 'bad.csv', r)).reasons == ['bad_slot'], bad
    p = tmp_path / 'short.csv'
    p.write_text(','.join(HEADER) + '\n' + ','.join(map(str, mk(0, 'role0_keyed'))) + '\n0,0.0,1\n')
    assert refusal_of(p).reasons == ['malformed_row']
    p = tmp_path / 'long.csv'
    p.write_text(','.join(HEADER) + '\n' + ','.join(map(str, mk(0, 'role0_keyed') + ['extra'])) + '\n')
    assert refusal_of(p).reasons == ['malformed_row']


def test_X1a_refuses_a_file_that_is_not_text(tmp_path):
    p = tmp_path / 'bin.csv'
    p.write_bytes((','.join(HEADER) + '\n').encode() + b'\xff\xfe\x00\x80,0,0\n')
    assert refusal_of(p).reasons == ['unreadable']
    assert refusal_of(tmp_path).reasons == ['missing_file']          # a directory is not a decisions.csv


# ----------------------------------------------------------------------------------------------------------------
# command line
# ----------------------------------------------------------------------------------------------------------------
def test_X1a_cli_exit_status_does_not_depend_on_the_count(tmp_path, capsys):
    """Report only: unnamed slots do not change the exit status; a refused file does (2) and its line reads NOT MEASURED."""
    bad = write_csv(tmp_path / 'bad.csv', hand_rows())
    good = write_csv(tmp_path / 'good.csv', [mk(0, 'role0_keyed')])
    assert C.main([str(bad)]) == 0
    assert 'unnamed slots 4 of 10' in capsys.readouterr().out
    assert C.main([str(good), str(bad)]) == 0
    out = capsys.readouterr().out.strip().split('\n')
    assert len(out) == 2 and 'unnamed slots 0 of 1 ' in out[0] and 'unnamed slots 4 of 10 ' in out[1]   # one line per file, never summed
    assert C.main([str(good), str(tmp_path / 'absent.csv')]) == 2
    out = capsys.readouterr().out.strip().split('\n')
    assert 'unnamed slots 0 of 1 ' in out[0] and 'NOT MEASURED (missing_file)' in out[1]


def test_X1a_cli_json_output(tmp_path):
    bad = write_csv(tmp_path / 'bad.csv', hand_rows())
    out = tmp_path / 'r.json'
    assert C.main([str(bad), str(tmp_path / 'absent.csv'), '--json', str(out)]) == 2
    data = json.loads(out.read_text())['condition1']
    assert data[0]['measured'] is True and data[0]['unnamed'] == 4 and data[0]['slots'] == 10
    assert data[1] == {'file': str(tmp_path / 'absent.csv'), 'measured': False, 'reasons': ['missing_file'],
                       'detail': {'file': str(tmp_path / 'absent.csv')}}


# ----------------------------------------------------------------------------------------------------------------
# development data: the real decisions.csv of the scheduler
# ----------------------------------------------------------------------------------------------------------------
@pytest.mark.devdata
@pytest.mark.parametrize('key,slots', [('pair', 77220), ('edo', 3060)])
def test_X1a_dev_decisions_equal_the_scheduler_own_report(key, slots):
    """The real decisions.csv of the scheduled listener: 0 unnamed slots of 77220 (merged Dec-4 pair) and of 3060 (one Edogawa
    cell); the per-reason counts equal what the scheduler counted itself in its report.json (summary.reasons)."""
    d = need_dev(key)
    res = C.analyse_file(d / 'decisions.csv')
    rep = json.loads((d / 'report.json').read_text())['summary']
    assert res['slots'] == slots == rep['slots']
    assert res['unnamed'] == 0 and res['inconsistent'] == 0 and res['slot_gaps'] == 0
    assert res['named_by_reason'] == rep['reasons']
    assert res['by_treatment'] == {k: v for k, v in rep['treatments'].items() if v}
    assert sum(1 for _ in open(d / 'decisions.csv')) - 1 == slots
    assert 'unnamed slots 0 of %d (plan pass rule: 0 unnamed)' % slots in C.report_line(res)


@pytest.mark.devdata
def test_X1a_dev_decisions_with_planted_unnamed_reasons(tmp_path):
    """Plant a known number of unnamed reasons into a copy of the real file: the count is exactly the number planted, wherever
    they sit, and the reasons are listed."""
    d = need_dev('edo')
    with open(d / 'decisions.csv', newline='') as fh:
        lines = list(csv.reader(fh))
    header, body = lines[0], lines[1:]
    ri = header.index('reason')
    planted = {0: '', 7: 'decoder_default', 100: 'role1_acelp_conceal', 1500: 'hidden_v2_accept', 3059: '   '}
    for i, v in planted.items():
        body[i][ri] = v
    p = write_csv(tmp_path / 'planted.csv', body, header=header)
    res = C.analyse_file(p)
    assert res['slots'] == 3060 and res['unnamed'] == 5
    assert res['unnamed_by_reason'] == {'   ': 1, '<empty>': 1, 'decoder_default': 1, 'hidden_v2_accept': 1,
                                        'role1_acelp_conceal': 1}
    # and the rest is unchanged: the five named reasons of those slots lose exactly one count each
    rep = json.loads((d / 'report.json').read_text())['summary']['reasons']
    lost = {}
    with open(d / 'decisions.csv', newline='') as fh:
        orig = list(csv.reader(fh))[1:]
    for i in planted:
        lost[orig[i][ri]] = lost.get(orig[i][ri], 0) + 1
    assert res['named_by_reason'] == {k: v - lost.get(k, 0) for k, v in rep.items() if v - lost.get(k, 0)}


@pytest.mark.devdata
def test_X1a_dev_cli_prints_one_line_per_decisions_file(capsys):
    need_dev('pair')
    need_dev('edo')
    assert C.main([str(DEV_FILES['pair'] / 'decisions.csv'), str(DEV_FILES['edo'] / 'decisions.csv')]) == 0
    out = capsys.readouterr().out.strip().split('\n')
    assert len(out) == 2
    assert 'unnamed slots 0 of 77220 (plan pass rule: 0 unnamed)' in out[0]
    assert 'unnamed slots 0 of 3060 (plan pass rule: 0 unnamed)' in out[1]
