"""The condition-1 counter: slots of a decisions.csv whose reason names no rule of the plan (stage-2 piece X1 (a)).

Source of the task: ANALYSIS-SPEC 0.6 (a) "the condition-1 counter of slots without a named rule (the existing
scheduled_listen.py decisions.csv plus a counter; plan row 1)" [PENDING DECISION X1: owner], plan section 1 row 1
(docs/M1-capture-plan-2026-12-05.md: "every decided slot carries a named rule; count of slots with no named rule;
pass rule 0 unnamed cells") and protocol section 1 (docs/M1-protocol-2026-12-05.md: "Every cell of (role, family, key
state, reception gap) has a named rule - no decoder default").

What this module does. It reads a decisions.csv (one row per 20 ms slot, written by scripts/scheduled_listen.py through
examples/dec04/scheduler/scheduler.py, and, for the shipped M1 receiver, post-filtered by receiver_m8.py) and counts the
rows whose `reason` is not one of the named rules of NAMED_RULES. The count is printed as one report line. REPORT ONLY:
no gate, the exit status does not depend on the count (the plan states the pass rule, 0 unnamed cells; this module prints
it beside the count and decides nothing).

NAMED_RULES is written out here, rule by rule, from the protocol section 1 policy table and the policy table of
examples/dec04/scheduler/DESIGN.md (the measured reasons), plus the three conceal rules of the M8 wrapper of ANALYSIS-SPEC
3.12 (rule RF). It is NOT derived from the code that writes the reasons: a decoder default that a future change of the
scheduler wrote under a new reason must show up here as unnamed. tests/test_step7_x1a_counter.py compares the table with
the reasons examples/dec04/scheduler/frame_policy.decide can emit over its whole input space (every name emitted, no name
dead) and with the treatment each protocol row prescribes.

Two further figures are printed as INFORMATION and are not part of the count: `inconsistent` (rows that name a rule of the
table but whose treatment, role, mode class, received flag or keyed flag is not what that rule declares for its cell)
and `slot_gaps` (slot numbers between the first and the last row that have no row). The spec does not say that either
belongs to the condition-1 number (spec_issues of the build report).

Refusals (the file is NOT MEASURED, nothing is counted): missing_file, unreadable, missing_column_<name>, malformed_row,
bad_slot, duplicate_slot, no_slots. A refusal prints a report line that reads NOT MEASURED with the reasons.

Importing this module has no side effects.
"""
import argparse
import csv
import json
import sys
from collections import Counter, namedtuple
from pathlib import Path

try:
    from .contract import Refusal
except ImportError:                      # run as a script: python3 m1lib/condition1_counter.py DECISIONS_CSV
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from m1lib.contract import Refusal

# The columns scripts/scheduled_listen.py writes (examples/dec04/scheduler/scheduler.py COLUMNS). A reader needs the
# columns below; further columns are ignored, so a later extra column of the scheduler does not refuse a file.
SCHEDULER_COLUMNS = ('slot', 't_s', 'counter', 'role', 'mode', 'mode_class', 'received', 'keyed', 'live',
                     'lsf_solved', 'v1_pass', 'v3_conf', 'gain_solved', 'treatment', 'reason')
REQUIRED_COLUMNS = ('slot', 'role', 'mode_class', 'received', 'keyed', 'treatment', 'reason')

TREATMENTS = ('exact', 'solved', 'fill', 'conceal')      # DESIGN.md "Treatments"
PLAN_PASS_RULE_UNNAMED = 0                               # plan section 1, row 1: "0 unnamed cells"
EMPTY_REASON = '<empty>'                                 # the spelling of a blank reason in the per-reason counts

ACELP_FAMILY = ('acelp', 'inactive')                     # DESIGN.md: ACELP and inactive are one family for every rule
OTHER_FAMILIES = ('tcx20', 'hq', 'other')
ALL_CLASSES = ACELP_FAMILY + OTHER_FAMILIES

# One named rule: the treatment it prescribes, the cell it applies to (roles, mode classes, received flag, keyed flag; None
# means any) and where the plan names it.
Rule = namedtuple('Rule', 'treatment roles classes received keyed source row')

_P = 'protocol 1, '
_D = 'DESIGN.md policy table, '
_W = 'ANALYSIS-SPEC 3.12 rule RF, '


def _rules():
    r = {}
    # a slot that was not received, or that belongs to an unkeyed group, is concealed in every row (DESIGN.md "Policy table")
    r['missing'] = Rule('conceal', (0, 1, 2, 3), ('',), 0, None, 'frame_policy.decide',
                        _P + 'row "any / any / missing group": EVS PLC (the slot has no data, the decoder conceals)')
    r['unkeyed_group'] = Rule('conceal', (0, 1, 2, 3), ALL_CLASSES, 1, 0, 'frame_policy.decide',
                              _P + 'row "any / any / received-unkeyed group": conceal')
    r['role0_keyed'] = Rule('exact', (0,), ALL_CLASSES, 1, 1, 'frame_policy.decide',
                            _P + 'row "0 / any / keyed": exact')
    r['role1_fill'] = Rule('fill', (1,), ACELP_FAMILY, 1, 1, 'frame_policy.decide',
                           _P + 'row "1 / ACELP, inactive / keyed": fill from the role-0 neighbour')
    r['role1_fill_gain'] = Rule('fill', (1,), ACELP_FAMILY, 1, 1, 'frame_policy.decide',
                                _P + 'row "1 / ACELP, inactive / keyed": fill + gain bits where solved (v3)')
    r['role1_no_donor'] = Rule('conceal', (1,), ACELP_FAMILY, 1, 1, 'frame_policy.decide',
                               _D + 'row "1 / ACELP, inactive / keyed, role-0 donor received": no donor received, conceal')
    for cls in OTHER_FAMILIES:
        r['role1_%s_conceal' % cls] = Rule('conceal', (1,), (cls,), 1, 1, 'frame_policy.decide',
                                           _P + 'row "1 / TCX20, HQ, other / keyed": conceal')
        r['hidden_%s_conceal' % cls] = Rule('conceal', (2, 3), (cls,), 1, 1, 'frame_policy.decide',
                                            _P + 'row "2, 3 / TCX20, HQ, other / any": conceal')
    r['hidden_gate_none'] = Rule('conceal', (2, 3), ACELP_FAMILY, 1, 1, 'frame_policy.decide',
                                 _D + 'row "2, 3 / ACELP, inactive / gate = none": conceal')
    r['hidden_group_incomplete'] = Rule('conceal', (2, 3), ACELP_FAMILY, 1, 1, 'frame_policy.decide',
                                        _P + 'row "2, 3 / ACELP, inactive / not live": conceal')
    r['hidden_unsolved'] = Rule('conceal', (2, 3), ACELP_FAMILY, 1, 1, 'frame_policy.decide',
                                _P + 'row "2, 3 / ACELP, inactive / unsolved": conceal')
    for gate in ('v1', 'v3', 'all'):
        r['hidden_%s_accept' % gate] = Rule('solved', (2, 3), ACELP_FAMILY, 1, 1, 'frame_policy.decide',
                                            _P + 'row "2, 3 / ACELP, inactive / live, solved, gate passes": solved')
    for gate in ('v1', 'v3'):         # gate 'all' admits every solved role, so it has no reject
        r['hidden_%s_reject' % gate] = Rule('conceal', (2, 3), ACELP_FAMILY, 1, 1, 'frame_policy.decide',
                                            _P + 'row "2, 3 / ACELP, inactive / gate fails": conceal')
    # the wrapper of the shipped M1 receiver (receiver_m8.py): a slot of an M8LO group the pinned policy would have used
    r['m8lo_role1_fill'] = Rule('conceal', (1,), ACELP_FAMILY, 1, 1, 'receiver_m8',
                                _W + 'role-1 fill withheld in an M8LO group (protocol 7: eight-column margin)')
    r['m8lo_role2_solved'] = Rule('conceal', (2,), ACELP_FAMILY, 1, 1, 'receiver_m8',
                                  _W + 'role-2 solved slot withheld in an M8LO group')
    r['m8lo_role3_solved'] = Rule('conceal', (3,), ACELP_FAMILY, 1, 1, 'receiver_m8',
                                  _W + 'role-3 solved slot withheld in an M8LO group')
    return r


NAMED_RULES = _rules()


# ----------------------------------------------------------------------------------------------------------------
# the pure function
# ----------------------------------------------------------------------------------------------------------------
def _int_or_none(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def row_consistent(row, rule):
    """Does the row sit in the cell the rule declares (role, mode class, received, keyed) and carry its treatment?
    row: a mapping with the REQUIRED_COLUMNS as text. A field that does not parse is not consistent."""
    if row.get('treatment') != rule.treatment:
        return False
    role, received, keyed = _int_or_none(row.get('role')), _int_or_none(row.get('received')), _int_or_none(row.get('keyed'))
    if role not in rule.roles:
        return False
    if row.get('mode_class') not in rule.classes:
        return False
    if received not in (0, 1) or keyed not in (0, 1):
        return False
    if rule.received is not None and received != rule.received:
        return False
    if rule.keyed is not None and keyed != rule.keyed:
        return False
    return True


def count_rows(rows, rules=None):
    """Count the rows (an iterable of mappings with the REQUIRED_COLUMNS) against the named rules.

    Returns a dict: slots, unnamed (rows whose reason is not a key of rules, blank included), unnamed_by_reason,
    named_by_reason, by_treatment, inconsistent (INFORMATION: named reason, but treatment or cell not as the rule declares),
    inconsistent_by_reason. The unnamed count is the condition-1 number; nothing else here enters it."""
    rules = NAMED_RULES if rules is None else rules
    slots = unnamed = inconsistent = 0
    unnamed_by, named_by, by_treatment, inconsistent_by = Counter(), Counter(), Counter(), Counter()
    for row in rows:
        slots += 1
        reason = row.get('reason')
        by_treatment[row.get('treatment') or EMPTY_REASON] += 1
        rule = rules.get(reason) if isinstance(reason, str) else None
        if rule is None:
            unnamed += 1
            unnamed_by[EMPTY_REASON if not reason else reason] += 1
            continue
        named_by[reason] += 1
        if not row_consistent(row, rule):
            inconsistent += 1
            inconsistent_by[reason] += 1
    return {'slots': slots, 'unnamed': unnamed, 'unnamed_by_reason': dict(sorted(unnamed_by.items())),
            'named_by_reason': dict(sorted(named_by.items())), 'by_treatment': dict(sorted(by_treatment.items())),
            'inconsistent': inconsistent, 'inconsistent_by_reason': dict(sorted(inconsistent_by.items()))}


# ----------------------------------------------------------------------------------------------------------------
# reading a decisions.csv
# ----------------------------------------------------------------------------------------------------------------
def _rows_checked(reader, path):
    """Yield the rows of a csv.DictReader after the structural checks; raises Refusal."""
    seen = set()
    lo = hi = None
    for line, row in enumerate(reader, start=2):
        if None in row or any(v is None for v in row.values()):
            raise Refusal(['malformed_row'], {'file': str(path), 'line': line})
        slot = _int_or_none(row['slot'])
        if slot is None or slot < 0:
            raise Refusal(['bad_slot'], {'file': str(path), 'line': line, 'slot': row['slot']})
        if slot in seen:
            raise Refusal(['duplicate_slot'], {'file': str(path), 'line': line, 'slot': slot})
        seen.add(slot)
        lo = slot if lo is None else min(lo, slot)
        hi = slot if hi is None else max(hi, slot)
        yield row
    reader.slot_span = None if lo is None else (lo, hi, len(seen))


def analyse_file(path, rules=None):
    """The condition-1 report of one decisions.csv: count_rows plus path, slot_gaps (INFORMATION) and the plan pass rule.
    Raises Refusal (NOT MEASURED) for a file that cannot be counted."""
    path = Path(path)
    if not path.is_file():
        raise Refusal(['missing_file'], {'file': str(path)})
    try:
        with open(path, newline='', encoding='utf-8') as fh:
            reader = csv.DictReader(fh)
            header = reader.fieldnames or []
            missing = [c for c in REQUIRED_COLUMNS if c not in header]
            if missing:
                raise Refusal(['missing_column_%s' % c for c in missing], {'file': str(path), 'header': list(header)})
            reader.slot_span = None
            result = count_rows(_rows_checked(reader, path), rules)
            span = reader.slot_span
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise Refusal(['unreadable'], {'file': str(path), 'error': type(exc).__name__ + ': ' + str(exc)[:200]})
    if result['slots'] == 0:
        raise Refusal(['no_slots'], {'file': str(path)})
    lo, hi, n = span
    result['slot_gaps'] = (hi - lo + 1) - n
    result['file'] = str(path)
    result['plan_pass_rule_unnamed'] = PLAN_PASS_RULE_UNNAMED
    return result


def report_line(result, label=None):
    """The one report line of a condition-1 result (analyse_file output). ASCII."""
    where = result['file'] if label is None else label
    top = ''
    if result['unnamed']:
        worst = sorted(result['unnamed_by_reason'].items(), key=lambda kv: (-kv[1], kv[0]))[:3]
        top = '; unnamed reasons: ' + ', '.join('%s x%d' % kv for kv in worst)
    return ('M1 condition 1 (policy table; plan row 1; report only, not a gate): unnamed slots %d of %d '
            '(plan pass rule: %d unnamed)%s; information: inconsistent rows %d, slot gaps %d; %s'
            % (result['unnamed'], result['slots'], result['plan_pass_rule_unnamed'], top, result['inconsistent'],
               result['slot_gaps'], where))


def not_measured_line(path, refusal):
    """The report line of a file that was refused: it reads NOT MEASURED with the reasons."""
    return ('M1 condition 1 (policy table; plan row 1; report only, not a gate): NOT MEASURED (%s); %s'
            % (','.join(refusal.reasons), path))


def main(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    ap.add_argument('decisions', nargs='+', help='decisions.csv written by scripts/scheduled_listen.py (one report line per file; '
                                                 'files are never summed)')
    ap.add_argument('--json', metavar='OUT', help='also write the results, one entry per file, as JSON (keys sorted)')
    a = ap.parse_args(argv)
    entries, refused = [], 0
    for p in a.decisions:
        try:
            res = analyse_file(p)
        except Refusal as exc:
            refused += 1
            print(not_measured_line(p, exc))
            entries.append({'file': str(p), 'measured': False, 'reasons': exc.reasons, 'detail': exc.detail})
            continue
        print(report_line(res))
        entries.append(dict(res, measured=True))
    if a.json:
        Path(a.json).write_text(json.dumps({'condition1': entries}, sort_keys=True, indent=1) + '\n', encoding='ascii')
    return 2 if refused else 0


if __name__ == '__main__':
    sys.exit(main())
