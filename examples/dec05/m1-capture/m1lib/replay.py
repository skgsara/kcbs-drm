"""The replay glue of ANALYSIS-SPEC 3 and 6.2: the cells of one frequency in, every file of 6.2 for that frequency out.

This module only composes the pieces that exist (arrival -> merge -> context -> keys -> taxonomy -> coverage -> drift, and the
writers of interface, units, groups); it decides nothing that those pieces decide. What it adds is the forward pass over time and
the late layer, because both are orchestration of the pieces and not a piece themselves:

  Forward pass (3.4). The complete_in groups of the frequency in ascending (t_complete, c). For each: the context of 3.5
  (context.ContextProvider, pass-1 of c-1 under the readiness test), the causality assertion (context.assert_causal) plus the
  ordering assertion that the group whose pass-1 gives the hint came earlier in the order, the pass-2 solve with that hint, then
  rule LA (keys.decide_group: the top candidate audited alone, the alternatives only offline). Nothing about acceptance, a later
  group, a late unit or another receiver's copy after t_complete enters.
  Late layer (3.9). A group that is complete_any and not complete_in is keyed offline by the same procedure on the merged_any
  units, with the hint of c-1 when c-1 is complete_any and no ordering test: accepted -> S3, else S4. Never in N1, N2, N3.

Groups with a counter that lies in no window of the block are neither keyed nor given a groups row (taxonomy counts them as
outside and never scores them); they may still supply the hint of their successor, and their units keep their rows in
units_<kHz>.npz. Edge windows are keyed, labelled and listed like any other window; only the aggregate rows leave them out (4.1).

The expensive callables are injected: solver (default scripts/group_text_keys.solve_group, imported unchanged), role0_flags and
decoder (default the real role-0 EVS audit with the TRACED decoder), so a test can pass stubs and a run can pass memoised
wrappers; the defaults are resolved on first use and importing this module has no side effect.

Determinism (6.3): the files are a function of the inputs alone. The per-group live latency (pass-2 plus the top-candidate audit,
wall seconds) is the one non-deterministic by-product; it is returned in ReplayResult.latencies_s for runtime.json and check C10 and
written nowhere else.
"""
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from m1lib import clock as clk
from m1lib import context as ctxmod
from m1lib import contract
from m1lib import coverage as cv
from m1lib import drift as dr
from m1lib import interface
from m1lib import keys as keymod
from m1lib import merge as mg
from m1lib import taxonomy as tx
from m1lib.context import CausalityError

PHASES = mg.PHASES
ONES3 = np.ones(3, bool)


# ----------------------------------------------------------------------------------------------------------------
# the result
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class ReplayResult:
    """Everything the replay of one frequency produced, in memory.

    merge: the merge.MergeResult; order: the forward-pass order (counters of ALL complete_in groups, ascending (t_complete, c));
    keys: {counter: keys.GroupKey} of the complete_in groups inside the block windows (the rows of keys_<kHz>.npz);
    contexts: {counter: context.PrevContext} of the same groups; late_keys / late_contexts: the same for the late layer (3.9);
    facts, late_accepted: what the taxonomy takes; outside_complete_in: complete_in counters in no window of the block (not keyed);
    block, accounts: taxonomy.ClassifiedBlock and coverage.window_accounts; units: {(counter, phase): merged_any du};
    label_rows, label_outside, units_outside, programmes: the mode_mix rows of every window, the number of windows with units that
    lie outside the block (clock.label_rows' second value), the number of merged_any units in no window of the block, the
    programmes of the non-edge rows; latencies_s: per keyed group, wall seconds of pass-2 plus the top-candidate audit (runtime.json only)."""
    frequency_khz: int
    b0_ms: int
    b1_ms: int
    windows: list
    sources: list
    coverage_cells: list
    merge: object
    order: list
    keys: dict
    contexts: dict
    late_keys: dict
    late_contexts: dict
    facts: dict
    late_accepted: dict
    outside_complete_in: list
    block: object
    accounts: dict
    units: dict = field(repr=False)
    label_rows: list = field(repr=False)
    label_outside: int = 0
    units_outside: int = 0
    programmes: list = field(default_factory=list)
    latencies_s: list = field(default_factory=list)

    def key_records(self):
        """The GroupKey records of the keys file, ascending counter."""
        return [self.keys[c] for c in sorted(self.keys)]

    def summary(self):
        """Integer counts of this replay (no timing): the numbers a report and the dry run print."""
        groups = self.merge.groups
        ctx_reasons = {}
        for ctx in self.contexts.values():
            ctx_reasons[ctx.reason] = ctx_reasons.get(ctx.reason, 0) + 1
        return {
            'complete_in': sum(1 for g in groups.values() if g.complete_in),
            'complete_any': sum(1 for g in groups.values() if g.complete_any),
            'late': sum(1 for g in groups.values() if g.complete_any and not g.complete_in),
            'keyed': len(self.keys), 'accepted': sum(1 for k in self.keys.values() if k.accepted),
            'prev_used': sum(1 for k in self.keys.values() if k.prev_used),
            'no_prev_context': sum(1 for k in self.keys.values() if not k.prev_used),
            'context_reasons': dict(sorted(ctx_reasons.items())),
            'mixed_rx': sum(1 for g in groups.values() if g.mixed_rx),
            'late_keyed': len(self.late_keys), 'late_accepted': sum(1 for v in self.late_accepted.values() if v),
            'outside_complete_in': len(self.outside_complete_in), 'units_outside_block': self.units_outside,
            'conflicts_in': len(self.merge.conflicts_in), 'conflicts_any': len(self.merge.conflicts_any)}


# ----------------------------------------------------------------------------------------------------------------
# the forward pass
# ----------------------------------------------------------------------------------------------------------------
class _TimedAudit:
    """role0_flags wrapped to time each call; the first call of a group is the live top-candidate audit."""

    def __init__(self, role0_flags):
        self._f = role0_flags
        self.calls = []

    def __call__(self, items, *rest):
        t0 = time.perf_counter()
        try:
            return self._f(items, *rest)
        finally:
            self.calls.append(time.perf_counter() - t0)


def resolve_callables(solver, role0_flags, decoder):
    """(solver, role0_flags, decoder) with the defaults filled in: the frozen solve_group and the real audit with the TRACED decoder."""
    if solver is None:
        solver = keymod.frozen_module().solve_group
    if role0_flags is None:
        role0_flags, default_decoder = keymod.real_audit()
        if decoder is None:
            decoder = default_decoder
    return solver, role0_flags, decoder


def forward_pass(groups, in_block, *, model, solver=None, role0_flags=None, decoder=None, provider=None):
    """The forward pass of 3.4 over the complete_in groups of `groups` ({counter: GroupMerge}).

    in_block: the set of counters that are keyed (the complete_in groups inside the block windows); every complete_in group is in
    the order and can serve as context, only these get a record. provider: a context.ContextProvider (default one built here, a
    test may pass its own). Returns (keys {counter: GroupKey}, contexts {counter: PrevContext}, order [counter], latencies_s [float])
    where latencies_s follows the order of the keyed groups. Raises CausalityError when a rule of 3.4 is violated."""
    solver, role0_flags, decoder = resolve_callables(solver, role0_flags, decoder)
    if provider is None:
        provider = ctxmod.ContextProvider(groups, model=model, solver=solver)
    order = ctxmod.forward_order(groups)
    rank = {c: i for i, c in enumerate(order)}
    audit = _TimedAudit(role0_flags)
    keys, contexts, latencies = {}, {}, []
    for c in order:
        if c not in in_block:
            continue
        g = groups[c]
        ctx = provider.context_for(c)
        prev = groups.get(c - 1)
        ctxmod.assert_causal(g, ctx, prev, s1_ns=provider.s1_ns)
        if ctx.used and rank[ctx.prev_counter] >= rank[c]:
            raise CausalityError('group %d: its hint comes from group %d, which is later in the forward order' % (c, ctx.prev_counter))
        du3 = g.du3_in()
        audit.calls = []
        t0 = time.perf_counter()
        r2 = solver(ctxmod.tails_of(g), model, present=ONES3, alternatives=keymod.MAX_CANDIDATES, prev_unit=ctx.prev_unit)
        t_solve = time.perf_counter() - t0
        keys[c] = keymod.decide_group(r2, du3, role0_flags=audit, decoder=decoder, prev_used=ctx.used, counter=c,
                                      t_complete_ns=g.t_complete)
        if not audit.calls:
            raise AssertionError('group %d: the top candidate was not audited' % c)
        latencies.append(t_solve + audit.calls[0])
        contexts[c] = ctx
    return keys, contexts, order, latencies


def late_layer(groups, late_counters, *, model, solver=None, role0_flags=None, decoder=None):
    """The late layer of 3.9: every counter of late_counters (complete_any and not complete_in) keyed offline by rule LA on the
    merged_any units; the hint is prev_unit of c-1 from ITS pass-1 when c-1 is complete_any (no ordering test, no readiness test),
    else none. Returns ({counter: GroupKey}, {counter: PrevContext}); a record has t_complete_ns None (a late group has none)."""
    solver, role0_flags, decoder = resolve_callables(solver, role0_flags, decoder)
    memo = {}

    def hint_from(prev):
        tails = np.ascontiguousarray(prev.du3_any()[:, 698:714])
        key = tails.tobytes()
        if key not in memo:
            r1 = solver(tails, model, present=ONES3, alternatives=keymod.MAX_CANDIDATES)
            memo[key] = ctxmod.prev_unit_from_pass1(tails, r1['ks'])
        return memo[key]

    keys, contexts = {}, {}
    for c in sorted(late_counters):
        g = groups[c]
        if not (g.complete_any and not g.complete_in):
            raise ValueError('group %d is not a late group' % c)
        prev = groups.get(c - 1)
        if prev is not None and prev.complete_any:
            ctx = ctxmod.PrevContext(hint_from(prev), True, 'ready', c - 1)
        else:
            ctx = ctxmod.PrevContext(None, False, 'absent' if prev is None else 'partial', c - 1)
        du3 = g.du3_any()
        r2 = solver(np.ascontiguousarray(du3[:, 698:714]), model, present=ONES3, alternatives=keymod.MAX_CANDIDATES,
                    prev_unit=ctx.prev_unit)
        keys[c] = keymod.decide_group(r2, du3, role0_flags=role0_flags, decoder=decoder, prev_used=ctx.used, counter=c,
                                      t_complete_ns=None)
        contexts[c] = ctx
    return keys, contexts


# ----------------------------------------------------------------------------------------------------------------
# one frequency
# ----------------------------------------------------------------------------------------------------------------
def replay_frequency(sources, b0_ms, b1_ms, coverage_cells, *, frequency_khz, model=None, solver=None, role0_flags=None,
                     decoder=None):
    """Replay one frequency of a block: sources (one arrival.CellArrival per cell that takes part, both sites) -> admission and
    merge at the literal cutoff -> forward pass -> late layer -> statuses -> window accounts -> label rows.

    b0_ms, b1_ms: the block span from the committed manifest; coverage_cells: clock.CoverageCell for every cell that counts as
    recorded (an excluded cell is not passed, a cell with no usable clock map has no span and covers nothing). model: a loaded
    TextModel (default keys.load_model(), which checks the model pin). The literal D (4000 ms) and LAMBDA 0 are used: there is no
    parameter for either, a verdict never takes another value (3.3, 3.7)."""
    sources = list(sources)
    if model is None:
        model = keymod.load_model()
    windows = clk.block_windows(b0_ms, b1_ms)
    in_window = set()
    for w in windows:
        in_window.update(clk.window_counters(w.index))
    result = mg.merge_frequency(sources)
    groups = result.groups
    complete_in = [c for c, g in groups.items() if g.complete_in]
    keyed_set = {c for c in complete_in if c in in_window}
    outside = sorted(c for c in complete_in if c not in in_window)
    keys, contexts, order, latencies = forward_pass(groups, keyed_set, model=model, solver=solver, role0_flags=role0_flags,
                                                    decoder=decoder)
    late_counters = [c for c, g in groups.items() if g.complete_any and not g.complete_in and c in in_window]
    late_keys, late_contexts = late_layer(groups, late_counters, model=model, solver=solver, role0_flags=role0_flags,
                                         decoder=decoder)
    facts = tx.facts_from_group_keys([keys[c] for c in sorted(keys)])
    late_accepted = {c: bool(k.accepted) for c, k in late_keys.items()}
    block = tx.classify_block(windows, groups, facts, late_accepted, coverage_cells)
    accounts = cv.window_accounts(block)
    units = {(c, p): np.frombuffer(du, dtype=np.uint8) for c, g in groups.items() for p, du in g.du_any.items()}
    label_rows, label_outside = clk.label_rows(units, windows)
    units_outside = sum(1 for (c, _p) in units if c not in in_window)
    programmes = clk.programmes_non_edge(label_rows)
    return ReplayResult(
        frequency_khz=int(frequency_khz), b0_ms=int(b0_ms), b1_ms=int(b1_ms), windows=windows, sources=sources,
        coverage_cells=list(coverage_cells), merge=result, order=order, keys=keys, contexts=contexts, late_keys=late_keys,
        late_contexts=late_contexts, facts=facts, late_accepted=late_accepted, outside_complete_in=outside, block=block,
        accounts=accounts, units=units, label_rows=label_rows, label_outside=label_outside, units_outside=units_outside,
        programmes=programmes,
        latencies_s=latencies)


# ----------------------------------------------------------------------------------------------------------------
# the rows of the files
# ----------------------------------------------------------------------------------------------------------------
def unit_rows(merge_groups):
    """The rows of units_<kHz>.npz: (counter, phase, du or None, in_time) for every (counter, phase) with at least one copy in any
    source. du is the merged_in unit (the admitted bytes) when the phase is in the admitted set, else None (held false)."""
    rows = []
    for c in sorted(merge_groups):
        g = merge_groups[c]
        for p in PHASES:
            if g.copies[p] > 0:
                held = bool(g.admitted >> p & 1)
                rows.append((c, p, g.du_in[p] if held else None, bool(g.in_time >> p & 1)))
    return rows


def group_table_rows(result):
    """The rows of groups_<kHz>.csv: one per counter on air of every window of the block, edge windows included."""
    return cv.group_rows(result.block, result.merge.groups, result.facts, result.late_accepted)


# ----------------------------------------------------------------------------------------------------------------
# the json files
# ----------------------------------------------------------------------------------------------------------------
def _plain(x):
    """numpy scalars and arrays as plain Python values (json), recursively."""
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, np.ndarray):
        return _plain(x.tolist())
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        return float(x)
    return x


def span_document(b0_ms, b1_ms):
    """The span the coverage file carries: {start_utc, end_utc, b0_ms, b1_ms} (6.2 names the member `span` and no content)."""
    return {'start_utc': dr.utc_text(int(b0_ms)), 'end_utc': dr.utc_text(int(b1_ms)), 'b0_ms': int(b0_ms), 'b1_ms': int(b1_ms)}


def labels_document(result):
    """labels_<kHz>.json (6.2: "per window the mode_mix row, programmes, thresholds, edge flag"): {frequency_khz, windows: the
    mode_mix rows of every window of the block with start_epoch, start_utc, words, acelp, hq, tcx20, other, transform_share, label
    and edge, programmes: those of mode_mix.programmes() on the non-edge rows, thresholds: the mode_mix constants and the window
    length, units_outside_block: the units that lie in no window of the block}. The top-level names are the reading step 7 uses."""
    mm = clk._mode_mix()
    return _plain({
        'frequency_khz': result.frequency_khz, 'windows': result.label_rows, 'programmes': result.programmes,
        'thresholds': {'MUSIC_SHARE': mm.MUSIC_SHARE, 'FAMILY_SHARE': mm.FAMILY_SHARE, 'MIN_WORDS': mm.MIN_WORDS,
                       'MIN_PROGRAMME_WINDOWS': mm.MIN_PROGRAMME_WINDOWS, 'WINDOW_S': clk.W_MS // 1000},
        'units_outside_block': result.units_outside})


def coverage_document(result, *, valid, reasons, spec_sha256):
    """coverage_<kHz>.json as a dict (coverage.coverage_report) for this replay."""
    return cv.coverage_report(result.windows, result.accounts, result.label_rows, frequency_khz=result.frequency_khz, valid=valid,
                              reasons=list(reasons), span=span_document(result.b0_ms, result.b1_ms), spec_sha256=spec_sha256,
                              programmes=result.programmes)


def drift_document(result, *, valid, reasons):
    """drift_<kHz>.json as a dict (drift.drift_report) for this replay."""
    wdr = dr.window_drifts(result.block, result.facts, result.accounts, result.label_rows)
    return dr.drift_report(wdr, valid=valid, reasons=list(reasons), frequency_khz=result.frequency_khz)


# ----------------------------------------------------------------------------------------------------------------
# writing the files of one frequency
# ----------------------------------------------------------------------------------------------------------------
def write_outputs(result, out_dir, *, sidecar_cells, manifest_commit, spec_sha256, valid=True, reasons=()):
    """Write keys, units (npz and sidecar), groups, labels, coverage and drift files of the frequency into out_dir (it must
    exist) and return {file name: sha256}, the dict report.json lists under outputs. valid and reasons are those of the frequency
    entry of report.json (they are repeated at the top of the coverage and drift files, 6.2). A partial frequency publishes no
    file: the caller does not call this for it."""
    out_dir = Path(out_dir)
    khz = result.frequency_khz
    outputs = interface.write_frequency_block(out_dir, khz, result.key_records(), unit_rows(result.merge.groups),
                                              group_table_rows(result), sidecar_cells, manifest_commit, spec_sha256)
    for name, text in (
            ('labels_%d.json' % khz, contract.dumps_json(labels_document(result))),
            ('coverage_%d.json' % khz, cv.coverage_json_text(coverage_document(result, valid=valid, reasons=reasons,
                                                                                spec_sha256=spec_sha256))),
            ('drift_%d.json' % khz, dr.drift_json_text(drift_document(result, valid=valid, reasons=reasons)))):
        raw = text.encode('ascii')
        (out_dir / name).write_bytes(raw)
        outputs[name] = contract.sha256_bytes(raw)
    return outputs


# ----------------------------------------------------------------------------------------------------------------
# check C9: the real batch solver
# ----------------------------------------------------------------------------------------------------------------
def real_batch_solver(model, workdir):
    """The solver argument of checks.c9: the unmodified scripts/group_text_keys.solve_and_audit (shared decoder state, alternative
    fallback, neighbour pass: the keyed_listen path) run on the merged transport, its keys npz written under workdir and read back.
    Returns solver(counters, du, present) -> {name: array} of that file (counters, ks, accepted, margin_bytes0_11, margin, choice,
    provenance, present, ...). About 125 s per 552 groups: run it for the first block of a frequency only (6.4)."""
    workdir = Path(workdir)

    def solver(counters, du, present):
        gtk = keymod.frozen_module()
        out = workdir / 'c9_batch_keys.npz'
        gtk.solve_and_audit(np.asarray(counters, np.int64), np.asarray(du, np.uint8), model, out, present=np.asarray(present, bool))
        with np.load(out) as z:
            return {name: z[name] for name in z.files}
    return solver
