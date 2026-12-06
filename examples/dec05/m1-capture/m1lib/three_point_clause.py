"""The protocol 3 "3-point clause" as a report line (stage-2 piece X1 (c)).

Source of the task: ANALYSIS-SPEC 0.6 (c): the protocol 3 3-point clause ("end-to-end within 3 points of the worse of
inside-keyed and estimator-alone"), "which protocol 3 retains as a reported metric and not as a gate: a report line only,
labelled not a gate, and it reads not measured when no estimator-alone number exists (the estimator is retired as an M1 gap
fill, protocol 4, and no spec of this directory produces an estimator-alone number)" [PENDING DECISION X1: owner].
Protocol 3: "The 3-point clause ... was a metric clause; for the fallback arms it is replaced by the section 2 listening
check. It is retained as a reported metric, not a gate." The sentence of origin (docs/consult/mythos-music-strategy.md,
condition 3) reads "The end-to-end figure at the capture's real key coverage is within 3 points of the worse of 'inside keyed
groups' and 'estimator alone'", a figure of equivalent erasure in percent (lower is better), so the worse of two figures is
the larger one.

What this module does. clause(end_to_end, inside_keyed, estimator_alone) takes the three numbers (any may be None) and
returns the status and the figures; report_line() writes the one line. The clause is NOT MEASURED when a number is missing
or not finite; the estimator-alone number is named first because it is the one the specs say never exists in M1. When all
three numbers exist the clause reads WITHIN 3 POINTS or NOT WITHIN 3 POINTS. "Within 3 points of X" is read literally as
abs(end_to_end - X) <= 3 with X = max(inside_keyed, estimator_alone), the boundary included; the signed difference is
printed so that a reader who means the one-sided reading (end_to_end - X <= 3) sees it (spec_issues of the build report).
The difference is computed with decimal arithmetic on the repr of the floats, so a value exactly 3 points away is WITHIN.
No number is produced here: where the three numbers come from, and on which scale, no spec says. The line is labelled
"reported metric, not a gate" in every case and no exit status depends on the status.

Importing this module has no side effects.
"""
import argparse
import json
import math
import numbers
import sys
from decimal import Decimal
from pathlib import Path

POINTS = Decimal(3)                       # protocol 3: "within 3 points"
LABEL = 'protocol 3 3-point clause (reported metric, not a gate)'
NAMES = ('estimator_alone', 'end_to_end', 'inside_keyed')      # the order the missing numbers are named in
NOT_MEASURED_TEXT = {
    'estimator_alone': 'no estimator-alone number (the estimator is retired as an M1 gap fill, protocol 4; '
                       'no spec of this directory produces one)',
    'end_to_end': 'no end-to-end number',
    'inside_keyed': 'no inside-keyed number',
}


def _coerce(name, value):
    """The value as a plain Python int or float (None stays None). Any numbers.Real is accepted, so the numpy scalars
    (float64, float32, int64 and so on) read like Python numbers; a numpy scalar is reduced to a Python one before repr,
    because on numpy 2 repr(np.float64(76.0)) is 'np.float64(76.0)'. A value that is not a real number (text, bool,
    numpy bool, a container, a Decimal) is a TypeError: the clause is not measured from a value nobody can read as a
    number."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise TypeError('%s must be a number or None, got %r' % (name, value))
    return int(value) if isinstance(value, numbers.Integral) else float(value)


def _number(name, value):
    """(Decimal, None) for a usable number; (None, reason) for a missing or non-finite one. See _coerce for the refusals."""
    plain = _coerce(name, value)
    if plain is None:
        return None, 'no_%s_number' % name
    if isinstance(plain, float) and not math.isfinite(plain):
        return None, 'not_finite_%s' % name
    return Decimal(repr(plain)), None


def clause(end_to_end=None, inside_keyed=None, estimator_alone=None, scale=None):
    """The 3-point clause. Returns a dict: gate False; status NOT MEASURED, WITHIN 3 POINTS or NOT WITHIN 3 POINTS; reasons
    (reason ids, estimator first); the numbers as plain Python int or float (a numpy scalar is reduced to one); and, when measured, worse_of (the larger of inside_keyed and
    estimator_alone), difference (end_to_end - worse_of, a decimal string) and abs_difference."""
    given = {'end_to_end': end_to_end, 'inside_keyed': inside_keyed, 'estimator_alone': estimator_alone}
    given = {name: _coerce(name, given[name]) for name in NAMES}       # plain int/float/None: the line and the JSON stay plain
    nums, reasons = {}, []
    for name in NAMES:
        d, why = _number(name, given[name])
        if why:
            reasons.append(why)
        else:
            nums[name] = d
    out = {'clause': 'end-to-end within 3 points of the worse of inside-keyed and estimator-alone', 'gate': False,
           'points': int(POINTS), 'scale': scale, 'end_to_end': given['end_to_end'],
           'inside_keyed': given['inside_keyed'], 'estimator_alone': given['estimator_alone']}
    if reasons:
        out.update(status='NOT MEASURED', reasons=reasons)
        return out
    worse = max(nums['inside_keyed'], nums['estimator_alone'])
    diff = nums['end_to_end'] - worse
    out.update(status='WITHIN 3 POINTS' if abs(diff) <= POINTS else 'NOT WITHIN 3 POINTS', reasons=[],
               worse_of=str(worse), difference=str(diff), abs_difference=str(abs(diff)))
    return out


def _plain(x):
    return repr(x)


def report_line(result):
    """The one report line of a clause() result. ASCII."""
    if result['status'] == 'NOT MEASURED':
        texts = []
        for why in result['reasons']:
            name = why[3:-7] if why.startswith('no_') else why[len('not_finite_'):]
            texts.append(NOT_MEASURED_TEXT[name] if why.startswith('no_') else '%s is not a finite number' % name)
        return '%s: NOT MEASURED (%s)' % (LABEL, '; '.join(texts))
    unit = 'points' if not result.get('scale') else 'points of %s' % result['scale']
    diff = Decimal(result['difference'])
    return ('%s: %s; end-to-end %s, inside-keyed %s, estimator-alone %s, worse of the two %s, end-to-end minus worse %s%s %s'
            % (LABEL, result['status'], _plain(result['end_to_end']), _plain(result['inside_keyed']),
               _plain(result['estimator_alone']), result['worse_of'], '+' if diff > 0 else '', result['difference'], unit))


def main(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    ap.add_argument('--end-to-end', type=float, help='the end-to-end figure (equivalent erasure, percent; lower is better)')
    ap.add_argument('--inside-keyed', type=float, help='the inside-keyed-groups figure, same scale')
    ap.add_argument('--estimator-alone', type=float, help='the estimator-alone figure, same scale (none exists in M1)')
    ap.add_argument('--scale', help='name of the scale the three figures are on, printed after "points of"')
    ap.add_argument('--numbers', metavar='JSON', help='a JSON object with end_to_end, inside_keyed, estimator_alone '
                                                      '(null or absent = no number); the flags above override it')
    ap.add_argument('--json', metavar='OUT', help='also write the result as JSON (keys sorted)')
    a = ap.parse_args(argv)
    given = {}
    if a.numbers:
        given = json.loads(Path(a.numbers).read_text(encoding='ascii'))
        if not isinstance(given, dict):
            ap.error('--numbers: the file must hold a JSON object')
    for name in NAMES:
        flag = getattr(a, name)
        if flag is not None:
            given[name] = flag
    try:
        res = clause(given.get('end_to_end'), given.get('inside_keyed'), given.get('estimator_alone'),
                     a.scale if a.scale is not None else given.get('scale'))
    except TypeError as exc:
        ap.error(str(exc))
    print(report_line(res))
    if a.json:
        Path(a.json).write_text(json.dumps(res, sort_keys=True, indent=1) + '\n', encoding='ascii')
    return 0


if __name__ == '__main__':
    sys.exit(main())
