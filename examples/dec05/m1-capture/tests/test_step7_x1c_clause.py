"""Step 7, piece X1 (c): the protocol 3 "3-point clause" report line (m1lib/three_point_clause.py).

Spec words under test (ANALYSIS-SPEC 0.6 (c), protocol 3): "end-to-end within 3 points of the worse of inside-keyed and
estimator-alone", "a reported metric and not a gate: a report line only, labelled not a gate, and it reads not measured when
no estimator-alone number exists". Every expected value below is a hand-written line or a hand computation (Fraction
arithmetic on the decimal spelling of the inputs), never taken from the module under test.

Development data: none exists for this piece. No estimator-alone number exists anywhere in the repository on the scale of the
clause, which is the situation the spec describes; test_X1c_m1_as_specified checks that sentence in the spec text itself.
"""
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from m1lib import three_point_clause as T  # noqa: E402

M1 = Path(__file__).resolve().parents[1]
GATE_WORDS = 'protocol 3 3-point clause (reported metric, not a gate)'
NOT_MEASURED_ESTIMATOR = ('no estimator-alone number (the estimator is retired as an M1 gap fill, protocol 4; '
                          'no spec of this directory produces one)')


def line(**kw):
    return T.report_line(T.clause(**kw))


# ----------------------------------------------------------------------------------------------------------------
# NOT MEASURED: the spec's named case, and the others
# ----------------------------------------------------------------------------------------------------------------
def test_X1c_not_measured_when_no_estimator_alone_number():
    """The spec: it reads NOT MEASURED when no estimator-alone number exists, whatever the other two numbers are."""
    for kw in ({}, {'end_to_end': 40.0}, {'inside_keyed': 30.0}, {'end_to_end': 40.0, 'inside_keyed': 30.0}):
        res = T.clause(**kw)
        assert res['status'] == 'NOT MEASURED'
        assert res['reasons'][0] == 'no_estimator_alone_number'      # the estimator is named first
        assert res['gate'] is False
    full = line(end_to_end=40.0, inside_keyed=30.0)
    assert full == '%s: NOT MEASURED (%s)' % (GATE_WORDS, NOT_MEASURED_ESTIMATOR)


def test_X1c_not_measured_names_every_missing_number():
    assert line(estimator_alone=30.0) == '%s: NOT MEASURED (no end-to-end number; no inside-keyed number)' % GATE_WORDS
    assert line(estimator_alone=30.0, end_to_end=33.0) == '%s: NOT MEASURED (no inside-keyed number)' % GATE_WORDS
    assert line(estimator_alone=30.0, inside_keyed=20.0) == '%s: NOT MEASURED (no end-to-end number)' % GATE_WORDS
    assert T.clause(estimator_alone=30.0)['reasons'] == ['no_end_to_end_number', 'no_inside_keyed_number']


def test_X1c_a_number_that_is_not_finite_is_not_measured():
    """A nan or an inf is not a figure the clause can compare (an off-scale equivalent erasure is infinite)."""
    inf, nan = float('inf'), float('nan')
    res = T.clause(end_to_end=inf, inside_keyed=20.0, estimator_alone=30.0)
    assert res['status'] == 'NOT MEASURED' and res['reasons'] == ['not_finite_end_to_end']
    assert line(end_to_end=inf, inside_keyed=20.0, estimator_alone=30.0) == \
        '%s: NOT MEASURED (end_to_end is not a finite number)' % GATE_WORDS
    assert T.clause(end_to_end=20.0, inside_keyed=nan, estimator_alone=30.0)['reasons'] == ['not_finite_inside_keyed']
    assert T.clause(end_to_end=20.0, inside_keyed=20.0, estimator_alone=-inf)['reasons'] == ['not_finite_estimator_alone']


@pytest.mark.parametrize('bad', ['30', True, False, [30.0], {'a': 1}, (1,)])
def test_X1c_refuses_a_value_that_is_not_a_number(bad):
    """Text, a bool or a container is not read as a number: TypeError, nothing is reported as measured."""
    with pytest.raises(TypeError):
        T.clause(end_to_end=bad, inside_keyed=20.0, estimator_alone=30.0)
    with pytest.raises(TypeError):
        T.clause(end_to_end=30.0, inside_keyed=bad, estimator_alone=30.0)
    with pytest.raises(TypeError):
        T.clause(end_to_end=30.0, inside_keyed=20.0, estimator_alone=bad)


# ----------------------------------------------------------------------------------------------------------------
# measured: the clause itself
# ----------------------------------------------------------------------------------------------------------------
def test_X1c_worked_examples_by_hand():
    """Worked examples written out by hand. worse = the larger of inside-keyed and estimator-alone; WITHIN iff the end-to-end
    figure is at most 3 points away from it (boundary included)."""
    # worse of (28, 30) = 30; 33 is exactly 3 above: within
    r = T.clause(end_to_end=33.0, inside_keyed=28.0, estimator_alone=30.0)
    assert (r['status'], r['worse_of'], r['difference']) == ('WITHIN 3 POINTS', '30.0', '3.0')
    # 33.5 is 3.5 above: not within
    r = T.clause(end_to_end=33.5, inside_keyed=28.0, estimator_alone=30.0)
    assert (r['status'], r['worse_of'], r['difference']) == ('NOT WITHIN 3 POINTS', '30.0', '3.5')
    # the worse one is inside-keyed here: worse of (41, 30) = 41
    r = T.clause(end_to_end=44.0, inside_keyed=41.0, estimator_alone=30.0)
    assert (r['status'], r['worse_of'], r['difference']) == ('WITHIN 3 POINTS', '41.0', '3.0')
    r = T.clause(end_to_end=44.2, inside_keyed=41.0, estimator_alone=30.0)
    assert r['status'] == 'NOT WITHIN 3 POINTS'
    # the real situation named in the protocol's source sentence: end-to-end over 75 percent, the others far below
    r = T.clause(end_to_end=76.0, inside_keyed=30.0, estimator_alone=45.0)
    assert (r['status'], r['difference']) == ('NOT WITHIN 3 POINTS', '31.0')


def test_X1c_the_difference_is_exact_on_the_decimal_spelling():
    """4.4 - 1.4 is 3.0000000000000004 in binary floating point; the clause is decided on the decimal spelling of the inputs,
    so a figure exactly 3 points away is WITHIN. Independent oracle: Fraction on the same decimal text."""
    assert 4.4 - 1.4 > 3 and 8.3 - 5.3 > 3                  # the trap of plain float arithmetic
    for e2e, worse in ((4.4, 1.4), (8.3, 5.3), (6.9, 3.9), (0.3, -2.7), (100.1, 97.1), (12.7, 9.7)):
        want = abs(Fraction(repr(e2e)) - Fraction(repr(worse))) <= 3
        got = T.clause(end_to_end=e2e, inside_keyed=worse - 5.0, estimator_alone=worse)
        assert want is True
        assert got['status'] == 'WITHIN 3 POINTS'
    r = T.clause(end_to_end=4.4000001, inside_keyed=0.0, estimator_alone=1.4)
    assert r['status'] == 'NOT WITHIN 3 POINTS'


def test_X1c_literal_two_sided_reading_and_the_signed_difference():
    """'Within 3 points of X' is read literally, abs(end_to_end - X) <= 3, so an end-to-end figure far BELOW the worse of the
    two is NOT WITHIN under this reading; the signed difference is printed so a reader who means the one-sided reading sees the
    value (spec_issues). This test fixes the reading the module implements."""
    r = T.clause(end_to_end=20.0, inside_keyed=28.0, estimator_alone=30.0)
    assert r['status'] == 'NOT WITHIN 3 POINTS' and r['difference'] == '-10.0'
    assert 'end-to-end minus worse -10.0 points' in T.report_line(r)


def test_X1c_report_line_text_when_measured():
    r = T.clause(end_to_end=33.0, inside_keyed=28.0, estimator_alone=30.0)
    assert T.report_line(r) == ('protocol 3 3-point clause (reported metric, not a gate): WITHIN 3 POINTS; end-to-end 33.0, '
                                'inside-keyed 28.0, estimator-alone 30.0, worse of the two 30.0, end-to-end minus worse +3.0 points')
    r = T.clause(end_to_end=80.0, inside_keyed=28.0, estimator_alone=30.0, scale='lsd equivalent erasure percent')
    assert T.report_line(r).endswith('end-to-end minus worse +50.0 points of lsd equivalent erasure percent')
    assert T.report_line(r).startswith(GATE_WORDS + ': NOT WITHIN 3 POINTS;')


def test_X1c_it_is_never_a_gate_and_the_line_says_so():
    """Labelled not a gate in every status, and the result carries gate False; the line is plain ASCII on one line."""
    cases = [dict(), dict(end_to_end=33.0, inside_keyed=28.0, estimator_alone=30.0),
             dict(end_to_end=90.0, inside_keyed=28.0, estimator_alone=30.0), dict(end_to_end=float('nan'))]
    for kw in cases:
        res = T.clause(**kw)
        text = T.report_line(res)
        assert res['gate'] is False
        assert text.startswith(GATE_WORDS + ':')
        assert 'not a gate' in text and '\n' not in text
        text.encode('ascii')


def test_X1c_module_text_is_ascii_without_tabs_or_todo():
    src = (M1 / 'm1lib' / 'three_point_clause.py').read_text(encoding='utf-8')
    src.encode('ascii')
    assert '\t' not in src and ('TO' + 'DO') not in src


# ----------------------------------------------------------------------------------------------------------------
# command line
# ----------------------------------------------------------------------------------------------------------------
def test_X1c_cli_prints_the_line_and_never_fails_on_a_status(capsys, tmp_path):
    assert T.main([]) == 0
    assert capsys.readouterr().out.strip() == '%s: NOT MEASURED (%s; no end-to-end number; no inside-keyed number)' % (
        GATE_WORDS, NOT_MEASURED_ESTIMATOR)
    assert T.main(['--end-to-end', '90', '--inside-keyed', '28', '--estimator-alone', '30']) == 0     # a failing status is exit 0
    assert 'NOT WITHIN 3 POINTS' in capsys.readouterr().out
    out = tmp_path / 'clause.json'
    assert T.main(['--end-to-end', '33', '--inside-keyed', '28', '--estimator-alone', '30', '--json', str(out)]) == 0
    data = json.loads(out.read_text())
    assert data['status'] == 'WITHIN 3 POINTS' and data['gate'] is False and data['difference'] == '3.0'
    assert list(data) == sorted(data), 'keys sorted'


def test_X1c_cli_numbers_file_and_flags_override(capsys, tmp_path):
    f = tmp_path / 'n.json'
    f.write_text(json.dumps({'end_to_end': 33.0, 'inside_keyed': 28.0, 'estimator_alone': None}))
    assert T.main(['--numbers', str(f)]) == 0
    assert 'NOT MEASURED' in capsys.readouterr().out                       # a null estimator-alone is no number
    assert T.main(['--numbers', str(f), '--estimator-alone', '30']) == 0
    assert 'WITHIN 3 POINTS' in capsys.readouterr().out                    # a flag fills it
    assert T.main(['--numbers', str(f), '--end-to-end', '50', '--estimator-alone', '30']) == 0
    assert 'NOT WITHIN 3 POINTS' in capsys.readouterr().out                # a flag overrides the file


def test_X1c_cli_refuses_input_that_is_not_a_number(tmp_path):
    f = tmp_path / 'n.json'
    f.write_text(json.dumps({'end_to_end': '33', 'inside_keyed': 28.0, 'estimator_alone': 30.0}))
    with pytest.raises(SystemExit) as e:
        T.main(['--numbers', str(f)])
    assert e.value.code == 2
    f.write_text(json.dumps([1, 2, 3]))
    with pytest.raises(SystemExit) as e:
        T.main(['--numbers', str(f)])
    assert e.value.code == 2
    with pytest.raises(SystemExit) as e:
        T.main(['--end-to-end', 'abc'])
    assert e.value.code == 2


# ----------------------------------------------------------------------------------------------------------------
# the situation of M1: no estimator-alone number exists
# ----------------------------------------------------------------------------------------------------------------
def test_X1c_m1_as_specified_reads_not_measured():
    """ANALYSIS-SPEC 0.6 (c) says the estimator is retired as an M1 gap fill and no spec of this directory produces an
    estimator-alone number; so the clause of an M1 report is NOT MEASURED. The sentence is read from the spec text, and the line
    for the M1 situation (no estimator-alone number given) is the one that sentence asks for."""
    text = ' '.join((M1 / 'ANALYSIS-SPEC.md').read_text(encoding='utf-8').split())
    assert 'it reads not measured when no estimator-alone number exists' in text
    assert 'no spec of this directory produces an estimator-alone number' in text
    assert re.search(r'3-point clause .{0,40}end-to-end within 3 points of the worse of inside-keyed and estimator-alone', text)
    res = T.clause(end_to_end=76.0, inside_keyed=30.0, estimator_alone=None)
    assert res['status'] == 'NOT MEASURED' and res['reasons'] == ['no_estimator_alone_number']


# ----------------------------------------------------------------------------------------------------------------
# numpy scalars: a driver that feeds scorer values (numpy float64, float32, int64) must get the same line as Python numbers
# ----------------------------------------------------------------------------------------------------------------
NUMPY_KINDS = [np.float64, np.float32, np.float16, np.int64, np.int32, np.int8]


@pytest.mark.parametrize('kind', NUMPY_KINDS)
def test_X1c_numpy_scalars_without_an_estimator_alone_number_read_not_measured(kind):
    """The M1 situation with numpy figures: end-to-end and inside-keyed are numpy scalars, no estimator-alone number exists. On
    numpy 2 repr(np.float64(76.0)) is 'np.float64(76.0)', which once raised decimal.InvalidOperation instead of this line."""
    res = T.clause(end_to_end=kind(76), inside_keyed=kind(30), estimator_alone=None)
    assert res['status'] == 'NOT MEASURED' and res['reasons'] == ['no_estimator_alone_number'] and res['gate'] is False
    assert T.report_line(res) == '%s: NOT MEASURED (%s)' % (GATE_WORDS, NOT_MEASURED_ESTIMATOR)
    assert line(end_to_end=kind(76), inside_keyed=kind(30)) == '%s: NOT MEASURED (%s)' % (GATE_WORDS, NOT_MEASURED_ESTIMATOR)
    res = T.clause(end_to_end=None, inside_keyed=kind(30), estimator_alone=kind(45))
    assert res['reasons'] == ['no_end_to_end_number']


@pytest.mark.parametrize('kind', NUMPY_KINDS)
def test_X1c_numpy_scalars_measure_like_python_numbers(kind):
    """76 against the worse of (30, 45) is 31 points away: NOT WITHIN; 48 is exactly 3 away: WITHIN. The result holds plain
    Python numbers, so the line shows no 'np.float64(...)' and the JSON dump works."""
    tail = '' if kind in (np.int64, np.int32, np.int8) else '.0'        # an integer scalar reads as an int, a float scalar as a float
    r = T.clause(end_to_end=kind(76), inside_keyed=kind(30), estimator_alone=kind(45))
    assert (r['status'], r['worse_of'], r['difference'], r['abs_difference']) == (
        'NOT WITHIN 3 POINTS', '45' + tail, '31' + tail, '31' + tail)
    r = T.clause(end_to_end=kind(48), inside_keyed=kind(30), estimator_alone=kind(45))
    assert r['status'] == 'WITHIN 3 POINTS' and Fraction(r['difference']) == 3
    for key in ('end_to_end', 'inside_keyed', 'estimator_alone'):
        assert type(r[key]) in (int, float), (kind, key, type(r[key]))
    text = T.report_line(r)
    assert 'np.' not in text and 'numpy' not in text
    text.encode('ascii')
    json.dumps(r)                                                    # the numbers are plain: float32 and int64 are not JSON types


def test_X1c_numpy_float_values_are_the_value_of_the_float_and_the_line_matches_python_floats():
    """float64 is a Python float: the result and the line are equal to those of the Python floats. float32 is read as the double
    that holds its value (np.float32(0.5) is exactly 0.5)."""
    py = T.clause(end_to_end=33.0, inside_keyed=28.0, estimator_alone=30.0)
    assert T.clause(end_to_end=np.float64(33.0), inside_keyed=np.float64(28.0), estimator_alone=np.float64(30.0)) == py
    f32 = T.clause(end_to_end=np.float32(33.5), inside_keyed=np.float32(28.25), estimator_alone=np.float32(30.25))
    assert (f32['status'], f32['worse_of'], f32['difference']) == ('NOT WITHIN 3 POINTS', '30.25', '3.25')
    assert T.report_line(f32) == ('protocol 3 3-point clause (reported metric, not a gate): NOT WITHIN 3 POINTS; end-to-end 33.5, '
                                  'inside-keyed 28.25, estimator-alone 30.25, worse of the two 30.25, end-to-end minus worse +3.25 points')
    i64 = T.clause(end_to_end=np.int64(33), inside_keyed=np.int64(28), estimator_alone=np.int64(30))
    assert i64 == T.clause(end_to_end=33, inside_keyed=28, estimator_alone=30) and i64['status'] == 'WITHIN 3 POINTS'


@pytest.mark.parametrize('kind', [np.float64, np.float32, np.float16])
def test_X1c_numpy_non_finite_is_not_measured(kind):
    res = T.clause(end_to_end=kind('inf'), inside_keyed=kind(20), estimator_alone=kind(30))
    assert res['status'] == 'NOT MEASURED' and res['reasons'] == ['not_finite_end_to_end']
    assert T.clause(end_to_end=kind(20), inside_keyed=kind('nan'), estimator_alone=kind(30))['reasons'] == ['not_finite_inside_keyed']
    assert T.clause(end_to_end=kind(20), inside_keyed=kind(20), estimator_alone=kind('-inf'))['reasons'] == ['not_finite_estimator_alone']
    json.dumps(res)


@pytest.mark.parametrize('bad', [np.bool_(True), np.bool_(False), np.array(30.0), np.array([30.0]), np.str_('30'), np.bytes_(b'30')])
def test_X1c_numpy_values_that_are_not_real_numbers_are_refused_like_python_ones(bad):
    """A numpy bool, array or string is as unreadable as a Python bool, list or string: TypeError, never a status."""
    for kw in ({'end_to_end': bad, 'inside_keyed': 20.0, 'estimator_alone': 30.0},
               {'end_to_end': 30.0, 'inside_keyed': bad, 'estimator_alone': 30.0},
               {'end_to_end': 30.0, 'inside_keyed': 20.0, 'estimator_alone': bad}):
        with pytest.raises(TypeError):
            T.clause(**kw)
    with pytest.raises(TypeError):
        T.clause(end_to_end=bad, inside_keyed=None, estimator_alone=None)         # refused even when another number is missing


def test_X1c_a_decimal_is_not_a_real_number_here():
    """decimal.Decimal is not a numbers.Real: it stays refused, as it was (the clause reads ints and floats)."""
    from decimal import Decimal
    with pytest.raises(TypeError):
        T.clause(end_to_end=Decimal('33.0'), inside_keyed=28.0, estimator_alone=30.0)


# ----------------------------------------------------------------------------------------------------------------
# details of the line and the result that the first tests left open
# ----------------------------------------------------------------------------------------------------------------
def test_X1c_a_difference_of_exactly_zero_prints_no_sign():
    """No '+' on zero (and no '-0.0'): end-to-end equal to the worse of the two."""
    r = T.clause(end_to_end=30.0, inside_keyed=28.0, estimator_alone=30.0)
    assert (r['status'], r['difference'], r['abs_difference']) == ('WITHIN 3 POINTS', '0.0', '0.0')
    text = T.report_line(r)
    assert text.endswith('worse of the two 30.0, end-to-end minus worse 0.0 points')
    assert '+0' not in text and '-0' not in text
    assert T.report_line(T.clause(end_to_end=30, inside_keyed=30, estimator_alone=12)).endswith('end-to-end minus worse 0 points')
    assert T.report_line(T.clause(end_to_end=29.5, inside_keyed=28.0, estimator_alone=30.0)).endswith('end-to-end minus worse -0.5 points')
    assert T.report_line(T.clause(end_to_end=30.5, inside_keyed=28.0, estimator_alone=30.0)).endswith('end-to-end minus worse +0.5 points')


def test_X1c_integers_are_numbers_and_stay_integers():
    """Python ints are accepted (the CLI reads floats, but a driver and a --numbers file hold ints); the figures print as given."""
    r = T.clause(end_to_end=33, inside_keyed=28, estimator_alone=30)
    assert (r['status'], r['worse_of'], r['difference'], r['abs_difference']) == ('WITHIN 3 POINTS', '30', '3', '3')
    assert (r['end_to_end'], r['inside_keyed'], r['estimator_alone']) == (33, 28, 30)
    assert T.report_line(r) == ('protocol 3 3-point clause (reported metric, not a gate): WITHIN 3 POINTS; end-to-end 33, '
                                'inside-keyed 28, estimator-alone 30, worse of the two 30, end-to-end minus worse +3 points')
    r = T.clause(end_to_end=34, inside_keyed=28, estimator_alone=30)
    assert r['status'] == 'NOT WITHIN 3 POINTS' and r['difference'] == '4'
    r = T.clause(end_to_end=0, inside_keyed=0, estimator_alone=0)             # zero is a number, not a missing figure
    assert r['status'] == 'WITHIN 3 POINTS' and r['difference'] == '0'
    assert T.clause(end_to_end=10 ** 30, inside_keyed=10 ** 30, estimator_alone=10 ** 30 - 3)['status'] == 'WITHIN 3 POINTS'
    assert T.clause(end_to_end=3, inside_keyed=0, estimator_alone=0.0)['status'] == 'WITHIN 3 POINTS'   # int and float mixed


def test_X1c_abs_difference_is_unsigned_and_difference_is_signed():
    r = T.clause(end_to_end=20.0, inside_keyed=28.0, estimator_alone=30.0)
    assert (r['difference'], r['abs_difference']) == ('-10.0', '10.0')
    r = T.clause(end_to_end=34.5, inside_keyed=28.0, estimator_alone=30.0)
    assert (r['difference'], r['abs_difference']) == ('4.5', '4.5')
    r = T.clause(end_to_end=-4.0, inside_keyed=-2.5, estimator_alone=-6.0)       # negative scores: the worse is the larger, -2.5
    assert (r['worse_of'], r['difference'], r['abs_difference']) == ('-2.5', '-1.5', '1.5') and r['status'] == 'WITHIN 3 POINTS'


def test_X1c_cli_scale_flag_wins_over_the_numbers_file_and_the_file_wins_over_nothing(capsys, tmp_path):
    f = tmp_path / 'n.json'
    f.write_text(json.dumps({'end_to_end': 33.0, 'inside_keyed': 28.0, 'estimator_alone': 30.0, 'scale': 'file scale'}))
    out = tmp_path / 'o.json'
    assert T.main(['--numbers', str(f), '--json', str(out)]) == 0
    assert capsys.readouterr().out.strip().endswith('end-to-end minus worse +3.0 points of file scale')
    assert json.loads(out.read_text())['scale'] == 'file scale'
    assert T.main(['--numbers', str(f), '--scale', 'flag scale', '--json', str(out)]) == 0
    assert capsys.readouterr().out.strip().endswith('end-to-end minus worse +3.0 points of flag scale')
    assert json.loads(out.read_text())['scale'] == 'flag scale'
    f.write_text(json.dumps({'end_to_end': 33.0, 'inside_keyed': 28.0, 'estimator_alone': 30.0}))
    assert T.main(['--numbers', str(f), '--json', str(out)]) == 0
    assert capsys.readouterr().out.strip().endswith('end-to-end minus worse +3.0 points')
    assert json.loads(out.read_text())['scale'] is None
    assert T.main(['--end-to-end', '33', '--inside-keyed', '28', '--estimator-alone', '30', '--scale', 'percent']) == 0
    assert capsys.readouterr().out.strip().endswith('+3.0 points of percent')


def test_X1c_cli_numbers_file_with_integers_and_a_json_ints_result(capsys, tmp_path):
    f = tmp_path / 'n.json'
    f.write_text(json.dumps({'end_to_end': 33, 'inside_keyed': 28, 'estimator_alone': 30}))
    out = tmp_path / 'o.json'
    assert T.main(['--numbers', str(f), '--json', str(out)]) == 0
    assert 'WITHIN 3 POINTS' in capsys.readouterr().out
    data = json.loads(out.read_text())
    assert data['difference'] == '3' and data['abs_difference'] == '3' and data['end_to_end'] == 33
