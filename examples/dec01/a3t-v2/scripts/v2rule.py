"""A3.1-T version 2: the frozen blind TCX20 role-1 rule (protocol.md section 3).

Used by every v2 driver.  Builds on pipelib.py, which is byte-identical to round 2's
examples/nov30/a3h2/tcx20-pipeline/scripts/pipelib.py (only its location differs, so ROOT and
RESULTS resolve to the repository root and to examples/dec01/a3t-v2/results).

Version 2 differs from version 1 (round 2's frozen primary rule) in four ways, all fixed here:
  * eligibility n_gate >= 4 (TCX20 frames of role 1 without ctx-HM), on top of the v1 base pool;
  * beam width 5 over j5 -> j6 -> j7, rerun once from scratch at width 25 when the width-5 pool is empty;
  * no z floor (no random-key null is computed);
  * j9 is committed only when all four of j5..j8 are committed and no gate-surviving class outside the
    selection shares the selected j5..j8; bits of j9 that vary inside the selection are flagged unresolved.
    j10 is never committed.
Everything else (det score, strict exact gate, evidence classes, cross-role selection with exact ties
merged, same-role agreement) is pipelib.py unchanged.
"""
import numpy as np
from pipelib import CaseRun, in_base, select, slim  # noqa: F401  (CaseRun re-exported for drivers)

VERSION = 'a3t-v2'
K_BEAM = 5
K_WIDE = 25
N_GATE_MIN = 4


def n_gate(cr):
    """Blind: role-1 TCX20 frames whose ctx-HM flag (decoded from text-known bytes) is clear."""
    return int(len(cr.gate_cyc) - cr.n_hm)


def eligible(case, cr):
    """Protocol 3.1: v1 base pool (n_tcx >= 4, n_sc >= 2, n_self >= 1) and n_gate >= 4."""
    return bool(in_base(case) and n_gate(cr) >= N_GATE_MIN)


def committed_bytes(v58):
    """j5..j8 values constant across the selected set; None where they vary."""
    first = v58[0]
    return [int(first[i]) if all(int(x[i]) == int(first[i]) for x in v58) else None for i in range(4)]


def j9_contested(sel, classes):
    """True if a class outside the selection shares any selected j5..j8 combination.
    `classes` is the full pool's class list (pipelib slim() or classes() format); the selection holds
    sel['n_tied'] classes, each of which shares its own combination, so contested iff more than n_tied match."""
    sel58 = set(tuple(int(u) for u in x) for x in sel['v58'])
    nshare = sum(1 for c in classes if set(tuple(int(u) for u in x) for x in c['v58']) & sel58)
    return nshare > sel['n_tied']


def decide(sel, classes):
    """Protocol 3.5-3.7.  sel: pipelib.select() output on the pool; classes: that pool's classes.
    Returns the decision and the committed output (no truth used)."""
    if sel is None or sel.get('status') != 'ok':
        return dict(decision='abstain', reason='empty_pool')
    if not sel['agree']:
        return dict(decision='abstain', reason='same_role_disagrees')
    c58 = committed_bytes(sel['v58'])
    out = dict(decision='accept', reason='accept', j5_j8=c58, full58=all(v is not None for v in c58), j10=None)
    if not out['full58']:
        out['j9'] = None
        out['j9_reason'] = 'j5_j8_not_all_committed'
    elif j9_contested(sel, classes):
        out['j9'] = None
        out['j9_reason'] = 'contested'
    else:
        j9 = [int(v) for v in sel['j9']]
        varying = 0
        for v in j9:
            varying |= v ^ j9[0]
        if varying == 0xFF:
            out['j9'] = None
            out['j9_reason'] = 'no_bit_constant'
        else:
            out['j9'] = dict(value=int(j9[0]) & ~varying & 0xFF, unresolved_mask=int(varying))
            out['j9_reason'] = 'uncontested'
    return out


def run(cr):
    """The whole v2 pipeline on one eligible case.  No truth is read here."""
    beams5, _ = cr.beam(K_BEAM)
    beams = beams5
    cands = cr.pool(beams)
    widened = False
    if len(cands) == 0:
        beams, _ = cr.beam(K_WIDE)
        cands = cr.pool(beams)
        widened = True
    cls = cr.classes(cands)
    sel = select(cls, 0.0, 0.0)          # sd0 = 0 gives z = NaN; z is not part of v2 and is dropped
    sel['z'] = None
    dec = decide(sel, cls)
    return dict(version=VERSION, n_gate=n_gate(cr), widened=widened, beams_k5=[list(b) for b in beams5],
                beams=[list(b) for b in beams], survivors_per_prefix=[int(len(cr.enumerate(p))) for p in beams],
                n_cands=int(len(cands)), sel=sel, classes=slim(cls), **dec)


def score(rec, truth):
    """Labelled outcome of a v2 record (protocol section 4).  truth: (v5..v9) true mask values.
    commit = accepted with all four j5..j8 committed; partial = accepted with some j5..j8 uncommitted."""
    if rec['decision'] != 'accept':
        return dict(accept=False, commit=False, partial=False, exact58=False, wrong58=False, j9_committed=False,
                    j9_committed_bits=0, j9_wrong_bits=0)
    c = rec['j5_j8']
    full = all(v is not None for v in c)
    wrong58 = any(v is not None and v != int(truth[i]) for i, v in enumerate(c))
    exact58 = full and not wrong58
    j9 = rec.get('j9')
    j9_bits = j9_wrong_bits = 0
    if j9 is not None:
        keep = ~j9['unresolved_mask'] & 0xFF
        j9_bits = bin(keep).count('1')
        j9_wrong_bits = bin((j9['value'] ^ int(truth[4])) & keep).count('1')
    return dict(accept=True, commit=bool(full), partial=not full, exact58=bool(exact58), wrong58=bool(wrong58),
                j9_committed=j9 is not None, j9_committed_bits=int(j9_bits), j9_wrong_bits=int(j9_wrong_bits))
