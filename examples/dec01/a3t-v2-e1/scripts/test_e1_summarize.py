"""Unit test of e1_summarize.verdict() over every branch.  Exits nonzero on failure.

    python3 examples/dec01/a3t-v2-e1/scripts/test_e1_summarize.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from e1_summarize import verdict, ub95  # noqa: E402


def C(**kw):
    base = dict(N4=400, S4=0, N5=350, S5=0, N6=300, S6=0, N7=250, S7=0, W4=0, audit_k=0, audit_n=1000,
                err_k=0, err_n=1300, rb_k=5, rb_n=600)
    base.update(kw)
    return base


CASES = [
    ('pass', C(), dict(verdict='PASS', widening_kept=True, j9_on_broadcast=True)),
    ('pass, widening leaks', C(W4=3), dict(verdict='PASS', widening_kept=False, j9_on_broadcast=True)),
    ('pass, truth-b too high', C(rb_k=30, rb_n=600), dict(verdict='PASS', j9_on_broadcast=False)),
    ('underpowered', C(N4=299), dict(verdict='INCONCLUSIVE_UNDERPOWERED', widening_kept=False,
                                     j9_on_broadcast=False)),
    ('leak above m4 only', C(S6=1), dict(verdict='FAIL_ABOVE_M4', j9_on_broadcast=False)),
    ('leak above m4 only (m7)', C(S7=2), dict(verdict='FAIL_ABOVE_M4')),
    ('fail m4, clean m7', C(S4=2), dict(verdict='FAIL_M4_PASS_M7', j9_on_broadcast=False)),
    ('fail m4, m7 underpowered', C(S4=2, N7=99), dict(verdict='FAIL_M4_M7_UNDERPOWERED')),
    ('kill', C(S4=1, S7=1), dict(verdict='KILL_BROADCAST_TRANSFER', j9_on_broadcast=False)),
    ('key audit', C(audit_k=21, audit_n=1000), dict(verdict='INCONCLUSIVE_KEY_AUDIT', widening_kept=False)),
    ('key audit at boundary passes', C(audit_k=20, audit_n=1000), dict(verdict='PASS')),
    ('errors', C(err_k=14, err_n=1300), dict(verdict='INCONCLUSIVE_ERRORS', widening_kept=False)),
    ('key audit before errors', C(audit_k=50, err_k=50), dict(verdict='INCONCLUSIVE_KEY_AUDIT')),
]


def main():
    bad = 0
    for name, c, want in CASES:
        got = verdict(c)
        for k, v in want.items():
            if got[k] != v:
                bad += 1
                print('FAIL', name, k, 'want', v, 'got', got[k])
        for k in ('verdict', 'widening_kept', 'widening_reason', 'j9_on_broadcast', 'j9_reason', 'consequence'):
            if k not in got:
                bad += 1
                print('FAIL', name, 'missing', k)
    # the j9 bound is decided on integers: 0.04 must not be reached by rounding
    if not ub95(33, 824) > 0.04:
        bad += 1
        print('FAIL ub95(33, 824) should exceed 0.04')
    print('%d checks failed' % bad if bad else 'all %d cases passed' % len(CASES))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
