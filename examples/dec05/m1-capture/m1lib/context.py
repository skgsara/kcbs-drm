"""Solver context rule R_complete and the causality assertion (ANALYSIS-SPEC 3.4, 3.5) [PENDING DECISION A8: Mythos].

The solver takes one optional hint: the last plaintext text unit of the previous group (prev_unit). next_unit (the first
unit of the following group) is non-causal and is never used; the neighbour pass of the batch harness is not part of the
live rule; there is no chaining. Definitions:
  pass-1 of a group g = solve_group(tails_g, model, present=np.ones(3, bool), alternatives=6) with NO context;
  prev_unit(g) for use by g + 1 = int(units_of(tails_g ^ R1_g['ks'])[2, NUNITS - 1]).
Rule R_complete:
  c-1 complete_in and t_complete(c-1) + S1_MS <= t_complete(c)  -> prev_unit(c-1), used whether or not c-1 was accepted;
  c-1 complete_in but t_complete(c-1) + S1_MS > t_complete(c)   -> None (not ready yet);
  c-1 partial, absent, or complete only late (not complete_in)  -> None.
The rule never looks at acceptance, at later groups or at any copy that arrived after the group's own t_complete.

Importing this module has no side effects (the frozen solver is imported on first use)."""
from collections import namedtuple

import numpy as np

from m1lib import _repo
from m1lib.constants import S1_NS
from m1lib.merge import PHASES

PrevContext = namedtuple('PrevContext', 'prev_unit used reason prev_counter')
# reason: 'ready' (hint used) | 'not_ready' | 'late' (c-1 complete only late) | 'partial' | 'absent'


class CausalityError(AssertionError):
    """A violation of the causality rules of 3.4: a bug that aborts the run."""


def forward_order(groups):
    """Counters of the complete_in groups in ascending (t_complete, c): the order of the forward pass (3.4)."""
    return [c for _t, c in sorted((g.t_complete, c) for c, g in groups.items() if g.complete_in)]


def tails_of(g):
    """The 3 x 16 array of bytes 698..713 of the three merged_in units of a complete_in group."""
    return np.ascontiguousarray(g.du3_in()[:, 698:714])


def prev_unit_from_pass1(tails, ks):
    """int(units_of(tails ^ ks)[2, NUNITS - 1]): the last unit (index 7) of phase 2 under pass-1's best key."""
    gtk = _repo.import_script('group_text_keys')
    plain = gtk.units_of(np.asarray(tails, np.uint8) ^ np.asarray(ks, np.uint8))
    return int(plain[2, gtk.NUNITS - 1])


class ContextProvider:
    """prev_unit for every group of a MergeResult under rule R_complete.

    solver(tails, model, present=..., alternatives=...) defaults to scripts/group_text_keys.solve_group (the frozen solver,
    imported unchanged); a test may pass a stub. Pass-1 results are cached by counter: pass-1 of g depends on g's own merged
    bytes only, so it can be computed once whatever the order in which later groups ask for it."""

    def __init__(self, groups, model=None, solver=None, s1_ns=S1_NS):
        self.groups = groups
        self.model = model
        self._solver = solver
        self.s1_ns = int(s1_ns)
        self._pass1 = {}
        self.pass1_calls = []         # counters for which pass-1 was run, in call order (a test reads it)

    def _solve(self, tails):
        if self._solver is None:
            self._solver = _repo.import_script('group_text_keys').solve_group
        return self._solver(tails, self.model, present=np.ones(3, bool), alternatives=6)

    def pass1(self, c):
        """The pass-1 result of group c (no context); c must be complete_in."""
        if c not in self._pass1:
            g = self.groups[c]
            if not g.complete_in:
                raise ValueError(f'group {c} is not complete_in: no pass-1')
            self.pass1_calls.append(c)
            self._pass1[c] = self._solve(tails_of(g))
        return self._pass1[c]

    def prev_unit_of(self, c):
        """prev_unit(c) for use by c + 1, from pass-1 of c."""
        return prev_unit_from_pass1(tails_of(self.groups[c]), self.pass1(c)['ks'])

    def context_for(self, c):
        """PrevContext for the complete_in group c under rule R_complete."""
        cur = self.groups[c]
        if not cur.complete_in:
            raise ValueError(f'group {c} is not complete_in')
        prev = self.groups.get(c - 1)
        if prev is None:
            return PrevContext(None, False, 'absent', c - 1)
        if prev.complete_in:
            if prev.t_complete + self.s1_ns <= cur.t_complete:
                return PrevContext(self.prev_unit_of(c - 1), True, 'ready', c - 1)
            return PrevContext(None, False, 'not_ready', c - 1)
        if prev.complete_any:
            return PrevContext(None, False, 'late', c - 1)
        return PrevContext(None, False, 'partial' if prev.held else 'absent', c - 1)


def assert_causal(group, context, prev_group=None, s1_ns=S1_NS):
    """The causality assertion of 3.4, run on every group (a violation aborts the run).
    'Used' means the bytes fed to the solver: the earliest admitted copy of each of the three phases of c (their bytes are
    the merged_in bytes) must have t_a <= t_complete(c); and the group c-1 whose pass-1 result gives prev_unit must satisfy
    t_complete(c-1) + S1_MS <= t_complete(c). Copies read only for the conflict check of 3.3 are not 'used'."""
    if not group.complete_in:
        raise CausalityError(f'group {group.counter} is not complete_in but is being keyed')
    for p in PHASES:
        t = group.first_t[p]
        if t is None or t > group.t_complete:
            raise CausalityError(f'group {group.counter}: phase {p} used a copy at {t} after t_complete {group.t_complete}')
    if context is not None and context.used:
        if prev_group is None or not prev_group.complete_in or prev_group.t_complete is None:
            raise CausalityError(f'group {group.counter}: prev_unit used but c-1 is not a complete_in group')
        if prev_group.t_complete + s1_ns > group.t_complete:
            raise CausalityError(
                f'group {group.counter}: prev_unit used before c-1 was ready (t_complete(c-1) + S1 > t_complete(c))')
