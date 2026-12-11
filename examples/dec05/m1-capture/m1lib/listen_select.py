"""Excerpt selection of the LISTEN generator, phase `select` (LISTEN-SESSION-SPEC.md section 6; the steps 2, 4 and 5 of 6.9).

  programmes_of      6.1  the music programmes of the labels files and their counter spans, eligible windows (6.2), the selectable
                          list L_p (6.4) per programme; programmes of refused frequency-blocks listed unused (frequency_invalid)
  allocate           6.5  candidate order, reservation of the label families, P_MAX, a_p, thin, shortfall, unused reasons
  build_pass1        6.9 step 2  allocation, replacement pool (6.6), flo_index (chosen windows first, then pool windows), span and
                          c_origin (7.1 step 2, 4.1), N_BUILD_MIN in pass 1 (B18)
  finish_selection   6.9 steps 4 and 5  the two mechanical replacements (near silence, rail) from per-window measurements, N_BUILD_MIN
                          again after the last replacement (B18), thin, C_TESTED (6.8), final ids e01.., n_best (B15), selection.json
                          and its sha256, the custody.json record

The measurements of step 3 (S rms, rail flags, null flags, solved counts, the render log) come from the render phase, which is not
part of this module: finish_selection takes them as a Measurements object. That object is the whole interface between phase render
and phase select: one WindowMeasure per chosen and pool window, one span entry per used programme, the render_log list.

Nothing here reads audio, a key or a file of the replay (the inputs are m1lib.listen_inputs objects); the order of operations is the
spec's. Importing this module has no side effects.
"""
from dataclasses import dataclass, field, replace

from pathlib import Path

import numpy as np

from . import contract
from . import listen_constants as K
from . import listen_groups as G
from . import listen_inputs as LI
from . import listen_span as SP


# ----------------------------------------------------------------------------------------------------------------
# 6.1 programmes
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class BlockRef:
    """What the span rule needs of the block of a programme (groups_<kHz>.csv and units_<kHz>.npz of that frequency-block)."""
    table: object                # GroupTable
    first_counter: int
    last_counter: int
    admitted_counters: object    # np.ndarray of counters with an admitted unit


@dataclass
class Programme:
    """A programme (block_id, frequency_khz, start_utc) with its counter span, its eligible windows and its selectable list L_p."""
    block_id: str
    frequency_khz: int
    start_utc: str
    label: str
    minutes: float
    windows: int
    c_lo: int
    c_hi: int
    n_eligible: int
    L: list                      # list of listen_groups.Window in rank order (the selectable list L_p)
    ref: BlockRef = None

    @property
    def key(self):
        return (self.block_id, self.frequency_khz, self.start_utc)

    @property
    def n_p(self):
        return len(self.L)


def programme_from_table(block_id, frequency_khz, prog, ref, exclude_exact=None, exclude_chosen=None):
    """The Programme of one labels entry {start_utc, windows, minutes, label} over the block reference ref (6.1 to 6.4)."""
    c_lo, c_hi = LI.programme_counter_span(prog['start_utc'], prog['windows'])
    elig = G.eligible_windows(ref.table, c_lo, c_hi)
    if exclude_exact or exclude_chosen:
        from .listen_constants import MIN_SEP
        ex_set = {int(c) for c in (exclude_exact or ())}
        ch_tup = tuple(int(c) for c in (exclude_chosen or ()))
        elig = [
            w for w in elig
            if int(w.c0) not in ex_set and all(abs(int(w.c0) - ch) >= MIN_SEP for ch in ch_tup)
        ]
    return Programme(block_id, int(frequency_khz), prog['start_utc'], prog['label'], prog['minutes'], int(prog['windows']), c_lo,
                     c_hi, len(elig), G.selectable(elig), ref)


def programmes_of(inputs, exclude_by_prog=None):
    """(programmes of the valid frequency-blocks in input order, programmes of refused frequency-blocks as dicts, K).
    Input order: the blocks of listen-manifest.json in their order, the frequencies ascending, the programmes of labels_<kHz>.json
    in file order. K = the number of music programmes in the labels files of the blocks of listen-manifest.json, refused
    frequency-blocks included (6.5 step 7); a refused block whose labels file cannot be read counts for none."""
    progs, invalid = [], []
    excl = exclude_by_prog or {}
    for fb in inputs.freq_blocks:
        if fb.measured:
            ref = BlockRef(fb.table, fb.first_counter, fb.last_counter, fb.admitted_counters)
            for p in fb.programmes:
                pe = excl.get((fb.block_id, int(fb.frequency_khz), p['start_utc']), {})
                progs.append(programme_from_table(
                    fb.block_id, fb.frequency_khz, p, ref,
                    exclude_exact=pe.get('exact'), exclude_chosen=pe.get('chosen'),
                ))
        else:
            for p in fb.programmes:
                invalid.append({'block_id': fb.block_id, 'frequency_khz': fb.frequency_khz, 'start_utc': p['start_utc'],
                                'label': p['label'], 'minutes': p['minutes'], 'reasons': list(fb.reasons)})
    return progs, invalid, len(progs) + len(invalid)


# ----------------------------------------------------------------------------------------------------------------
# 6.5 allocation
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class Allocation:
    """used: the used programmes (objects of the input list) in the order of step 1; a_p: {key: excerpts}; unused: [(key, reason)] in
    input order; reserved: the keys reserved in step 2 (the first candidate of each label family present)."""
    used: list
    a_p: dict
    unused: list
    reserved: list

    @property
    def total(self):
        return sum(self.a_p.values())


def candidate_key(p):
    """6.5 step 1: (0 if n_p >= MIN_PER else 1, -minutes, start_utc, block_id, frequency_khz), ascending."""
    return (0 if p.n_p >= K.MIN_PER else 1, -p.minutes, p.key[2], p.key[0], p.key[1])


def allocate(progs):
    """The allocation of 6.5. progs: objects with .key = (block_id, frequency_khz, start_utc), .label, .minutes, .n_p (the number
    of selectable windows). Programmes with n_p = 0 are not candidates (unused, no_selectable_window)."""
    progs = list(progs)
    cands = sorted((p for p in progs if p.n_p >= 1), key=candidate_key)
    reserved = []
    for fam in K.FAMILY_ORDER:
        for p in cands:
            if p.label == fam:
                reserved.append(p.key)
                break
    used_keys = list(reserved)
    for p in cands:
        if len(used_keys) >= K.P_MAX:
            break
        if p.key not in used_keys:
            used_keys.append(p.key)
    used = [p for p in cands if p.key in used_keys]            # the order of step 1
    a = {p.key: min(p.n_p, K.MIN_PER) for p in used}           # step 4
    while sum(a.values()) < K.N_EX:                            # step 5
        opts = [p for p in used if a[p.key] < min(p.n_p, K.MAX_PER)]
        if not opts:
            break
        m = min(a[p.key] for p in opts)
        pick = next(p for p in opts if a[p.key] == m)
        a[pick.key] += 1
    unused = [(p.key, K.UNUSED_NO_WINDOW if p.n_p == 0 else K.UNUSED_BEYOND) for p in progs if p.key not in a]
    return Allocation(used, a, unused, reserved)


# ----------------------------------------------------------------------------------------------------------------
# 6.9 step 2: pass 1
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class UsedProgramme:
    """A used programme: index (0.. in the order of step 1), the Programme, a_p, the chosen windows (the first a_p of L_p), the pool
    (the windows after them, at most POOL_MAX), flo_index per window ({c0: flo_index}), the span of 7.1 step 2 with c_origin and the
    number of S1 groups of the span."""
    index: int
    prog: Programme
    a_p: int
    chosen: list
    pool: list
    flo: dict
    span: object
    span_s1: int


@dataclass
class Pass1:
    programmes: list             # all programmes of the valid frequency-blocks (input order)
    invalid: list                # programmes of refused frequency-blocks (unused, frequency_invalid)
    K: int
    allocation: Allocation
    used: list                   # UsedProgramme
    total: int
    unused: list                 # [{block_id, frequency_khz, start_utc, label, minutes, reason}]


class NotMeasured(Exception):
    """total < N_BUILD_MIN, in pass 1 or after the last replacement (B18): no session; condition 2 reads 'not measured on this
    capture' and nothing is written for the owner. stage: 'pass1' or 'replacements'."""

    def __init__(self, total, stage):
        self.total = total
        self.stage = stage
        super().__init__('NOT_MEASURED: %d excerpts after %s, below N_BUILD_MIN = %d: no session' % (total, stage, K.N_BUILD_MIN))


def build_pass1(programmes, invalid=(), K_total=None):
    """Steps 2 of 6.9 on Programme objects: the allocation, the pool of every used programme (the windows of L_p after the first a_p,
    at most POOL_MAX, in rank order), flo_index (0-based: first the chosen windows in the order (programme index, c0 ascending), then
    the pool windows in the order (programme index, rank)), the span and c_origin of every used programme. Does not stop on
    N_BUILD_MIN: check_pass1 does (the allocation is printed whatever the outcome)."""
    programmes = list(programmes)
    alloc = allocate(programmes)
    used = []
    for i, p in enumerate(alloc.used):
        a = alloc.a_p[p.key]
        chosen = list(p.L[:a])
        pool = list(p.L[a:a + K.POOL_MAX])
        used.append([i, p, a, chosen, pool])
    flo = [dict() for _ in used]
    n = 0
    for i, p, a, chosen, pool in used:
        for w in sorted(chosen, key=lambda w: w.c0):
            flo[i][w.c0] = n
            n += 1
    for i, p, a, chosen, pool in used:
        for w in pool:                                  # in rank order
            flo[i][w.c0] = n
            n += 1
    ups = []
    for (i, p, a, chosen, pool) in used:
        ref = p.ref
        c0s = [w.c0 for w in chosen + pool]
        span = SP.make_span(p.c_lo, p.c_hi, c0s, ref.first_counter, ref.last_counter, ref.admitted_counters)
        if span is None:
            raise ValueError('programme %s has no admitted unit in its span' % (p.key,))
        gt = ref.table
        in_span = (gt.counters >= span.c_origin) & (gt.counters <= span.c_last)
        span_s1 = int(((gt.status == 1) & in_span).sum())
        for w in chosen + pool:
            if w.c0 < span.c_origin:
                raise ValueError('window %d starts before the origin %d: the first group of a window is S1 and has an admitted '
                                 'unit' % (w.c0, span.c_origin))
        ups.append(UsedProgramme(i, p, a, sorted(chosen, key=lambda w: w.c0), pool, flo[i], span, span_s1))
    inv = [dict(x, reason=K.UNUSED_INVALID) for x in invalid]
    unused = [{'block_id': k[0], 'frequency_khz': k[1], 'start_utc': k[2], 'reason': r,
               'label': next(p.label for p in programmes if p.key == k), 'minutes': next(p.minutes for p in programmes if p.key == k)}
              for k, r in alloc.unused]
    unused += [{k: v for k, v in x.items() if k != 'reasons'} for x in inv]
    return Pass1(programmes, list(invalid), len(programmes) + len(list(invalid)) if K_total is None else K_total, alloc, ups,
                 alloc.total, unused)


def check_pass1(p1):
    """B18 in pass 1: stop when the total of the allocation is below N_BUILD_MIN."""
    if p1.total < K.N_BUILD_MIN:
        raise NotMeasured(p1.total, 'pass1')


def run_pass1(inputs, exclude_by_prog=None):
    """Pass 1 on a ListenInputs: programmes, allocation, pool, flo_index, spans. Does not stop (see check_pass1)."""
    progs, invalid, k_total = programmes_of(inputs, exclude_by_prog=exclude_by_prog)
    return build_pass1(progs, invalid, k_total)


# ----------------------------------------------------------------------------------------------------------------
# 6.9 step 3 interface (produced by the render phase) and step 4 (the two mechanical replacements)
# ----------------------------------------------------------------------------------------------------------------
@dataclass
class WindowMeasure:
    """What the render of one chosen or pool window gives selection (6.6, 6.7): s_rms_dbfs = 20 log10(rms / 32768) of the S clip over the
    8 groups before fade and dither (None or -inf for digital silence); rail_s, rail_e, rail_floor: a sample at -32768 or 32767 before
    dither in S, in E after the gain of LR1, in the FLOOR(S) clip; rail_c: the same in C (only a reason when the window is not null);
    null_c: keep_S == keep_C over the 480 slots (4.3); solved_slots and m8lo_removed_solved: (role 2, role 3); m8lo_removed_fill."""
    s_rms_dbfs: object
    rail_s: bool = False
    rail_e: bool = False
    rail_floor: bool = False
    rail_c: bool = False
    null_c: bool = False
    solved_slots: tuple = (0, 0)
    m8lo_removed_fill: int = 0
    m8lo_removed_solved: tuple = (0, 0)


@dataclass
class Measurements:
    """windows: {(programme index, c0): WindowMeasure} for every chosen and pool window; spans: {programme index: {'solved': (n2, n3)}}
    (the SOLVED slots by role over the whole rendered span after the wrapper); render_log: the UTC start time of every span render
    (strings, appended in render order)."""
    windows: dict
    spans: dict = field(default_factory=dict)
    render_log: list = field(default_factory=list)


def drop_reason(m):
    """The replacement reason of a window or None (6.6): 'near_silence' when the S clip rms is below SILENCE_DBFS (digital silence
    included), else 'rail' when any rail sample exists in S, in E after the gain, in FLOOR(S), or in C when the window is not null.
    A window that fails both is recorded as near_silence (the spec names no precedence: spec issue)."""
    v = m.s_rms_dbfs
    if v is None or (isinstance(v, float) and v == float('-inf')) or v < K.SILENCE_DBFS:
        return K.REPL_SILENCE
    if m.rail_s or m.rail_e or m.rail_floor or (m.rail_c and not m.null_c):
        return K.REPL_RAIL
    return None


@dataclass
class Excerpt:
    """A final excerpt: its window, the programme index, the measurement, the replacement record (reason, replaced c0) and its id."""
    prog_index: int
    window: object
    measure: WindowMeasure
    reason: object = None
    replaced_c0: object = None
    id: str = ''


@dataclass
class Final:
    excerpts: list               # Excerpt, ids assigned, by (programme index, c0 ascending)
    per_programme: dict          # {programme index: {'n_final', 'thin', 'c_tested', 'pool_used': {c0: bool}}}
    total: int
    supplementary: bool
    n_best: int
    render_log: list


def c_tested(windows):
    """6.8: a programme is C_TESTED iff at least MIN_C_INFO of its excerpts have fill_slots >= FILL_MIN."""
    return sum(1 for w in windows if w.fill_slots >= K.FILL_MIN) >= K.MIN_C_INFO


def apply_replacements(p1, meas):
    """Step 4 of 6.9, programme by programme: a chosen window whose measurement gives a reason is dropped and replaced by the first
    pool window, in rank order, that is not used and does not itself fail the two tests; if the pool is exhausted the programme
    keeps fewer excerpts and the allocation is not redone. Returns {programme index: [Excerpt]} (chosen windows kept, then
    replacements; not yet sorted or numbered)."""
    out = {}
    for up in p1.used:
        def measure(w):
            try:
                return meas.windows[(up.index, w.c0)]
            except KeyError:
                raise ValueError('no measurement for window c0 %d of programme %d (every chosen and pool window is rendered)'
                                 % (w.c0, up.index))
        ex = []
        dropped = []
        for w in sorted(up.chosen, key=lambda w: w.rank):
            m = measure(w)
            r = drop_reason(m)
            if r is None:
                ex.append(Excerpt(up.index, w, m))
            else:
                dropped.append((w, r))
        valid_pool = [(w, measure(w)) for w in up.pool if drop_reason(measure(w)) is None]
        for (old, reason), (new, m) in zip(dropped, valid_pool):
            ex.append(Excerpt(up.index, new, m, reason=reason, replaced_c0=old.c0))
        out[up.index] = ex
    return out


def finish_selection(p1, meas):
    """Steps 4 of 6.9: the replacements, the total again (B18: NotMeasured below N_BUILD_MIN, nothing is built), thin and C_TESTED
    (6.8) over the final excerpts, ids e01..eNN by (programme index, c0 ascending), the null flag of a C_NOT_TESTED programme set to
    None, and n_best (B15) = the non-null excerpts of the C_TESTED programmes. Returns a Final."""
    per = apply_replacements(p1, meas)
    total = sum(len(v) for v in per.values())
    if total < K.N_BUILD_MIN:
        raise NotMeasured(total, 'replacements')
    info, excerpts, n_best = {}, [], 0
    for up in p1.used:
        ex = sorted(per[up.index], key=lambda e: e.window.c0)
        ct = c_tested([e.window for e in ex])
        used_c0 = {e.window.c0 for e in ex if e.reason is not None}
        info[up.index] = {'n_final': len(ex), 'thin': len(ex) < K.MIN_PER, 'c_tested': ct,
                          'pool_used': {w.c0: (w.c0 in used_c0) for w in up.pool}}
        if ct:
            n_best += sum(1 for e in ex if not e.measure.null_c)
        excerpts.extend(ex)
    for i, e in enumerate(excerpts):
        e.id = 'e%02d' % (i + 1)
    return Final(excerpts, info, total, total < K.N_EX, n_best, list(meas.render_log))


def n_best_line(n_best):
    """The line of B15 printed, without stopping the build, when n_best < N_C_MIN; None otherwise."""
    if n_best < K.N_C_MIN:
        return 'conceal-only half under-sampled: %d informative of %d (best case, before any answer)' % (n_best, K.N_C_MIN)
    return None


# ----------------------------------------------------------------------------------------------------------------
# 6.7 selection.json
# ----------------------------------------------------------------------------------------------------------------
def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def _by_role(t):
    return {'2': int(t[0]), '3': int(t[1])}


def selection_document(p1, final, inputs, spec_sha256, pins_digest, meas):
    """The content of selection.json (6.7), FINAL after the replacements: per excerpt, per programme and per session. Floats are the
    values given (the S rms as measured, null for digital silence); JSON keys are strings. Nothing in it names an arm of any clip."""
    ups = {up.index: up for up in p1.used}
    excerpts = []
    for e in final.excerpts:
        up, w, m = ups[e.prog_index], e.window, e.measure
        ct = final.per_programme[e.prog_index]['c_tested']
        rms = m.s_rms_dbfs
        if rms is None or (isinstance(rms, float) and rms == float('-inf')):
            rms = None
        excerpts.append({
            'id': e.id, 'block_id': up.prog.block_id, 'frequency_khz': up.prog.frequency_khz, 'programme': up.index,
            'start_utc': up.prog.start_utc, 'c0': w.c0, 'c_origin': up.span.c_origin, 'statuses': ['S' + d for d in w.statuses],
            'gap_words': w.gap_words, 'fill_slots': w.fill_slots, 'fill_m8lo': w.fill_m8lo, 'rank': w.rank,
            'flo_index': up.flo[w.c0], 'solved_slots': _by_role(m.solved_slots), 'eligible_slots': _by_role(w.eligible_slots),
            'm8lo_removed_fill': int(m.m8lo_removed_fill), 'm8lo_removed_solved': _by_role(m.m8lo_removed_solved),
            'padded_groups': w.padded_groups, 'mixed_receiver': w.mixed_receiver, 'other_e8_f7': w.other_e8_f7,
            'S1_m8hi': w.s1_m8hi, 'S1_idle': w.s1_idle, 'S1_m8lo': w.s1_m8lo, 's_rms_dbfs': rms,
            'null_c': (bool(m.null_c) if ct else None), 'replacement_reason': e.reason, 'replaced_c0': e.replaced_c0})
    programmes = []
    for up in p1.used:
        pf = final.per_programme[up.index]
        exs = [e for e in final.excerpts if e.prog_index == up.index]
        solved = meas.spans.get(up.index, {}).get('solved', (0, 0))
        programmes.append({
            'index': up.index, 'block_id': up.prog.block_id, 'frequency_khz': up.prog.frequency_khz,
            'start_utc': up.prog.start_utc, 'label': up.prog.label, 'minutes': up.prog.minutes,
            'n_eligible': up.prog.n_eligible, 'n_selectable': up.prog.n_p, 'a_p': up.a_p, 'n_final': pf['n_final'],
            'thin': pf['thin'], 'c_tested': pf['c_tested'], 'c_start': up.span.c_start, 'c_stop': up.span.c_stop,
            'c_origin': up.span.c_origin, 'c_last': up.span.c_last, 'span_groups': up.span.span_groups, 'span_s1': up.span_s1,
            'span_solved': _by_role(solved),
            'fill_m8lo': sum(e.window.fill_m8lo for e in exs),
            'm8lo_removed_fill': sum(int(e.measure.m8lo_removed_fill) for e in exs),
            'm8lo_removed_solved': {'2': sum(int(e.measure.m8lo_removed_solved[0]) for e in exs),
                                    '3': sum(int(e.measure.m8lo_removed_solved[1]) for e in exs)},
            'S1_m8hi': sum(e.window.s1_m8hi for e in exs), 'S1_idle': sum(e.window.s1_idle for e in exs),
            'S1_m8lo': sum(e.window.s1_m8lo for e in exs),
            'pool': [{'c0': w.c0, 'rank': w.rank, 'flo_index': up.flo[w.c0], 'used': pf['pool_used'][w.c0]} for w in up.pool]})
    n3_solved = sum(int(sum(x['solved_slots'].values())) for x in excerpts)
    n3_elig = sum(int(sum(x['eligible_slots'].values())) for x in excerpts)
    freqs = {}
    for khz, e in inputs.n_of_m().items():
        freqs[str(khz)] = {'blocks_measured': e['n'], 'blocks_total': e['m'], 'measured': e['measured'],
                           'not_measured': e['not_measured']}
    refused = [{'block_id': fb.block_id, 'frequency_khz': fb.frequency_khz, 'reasons': list(fb.reasons),
                'detail': _jsonable(fb.detail)} for fb in inputs.refused()]
    doc = {
        'version': 1, 'total': final.total, 'supplementary': final.supplementary, 'K': p1.K,
        'excerpts': excerpts, 'programmes': programmes, 'unused': p1.unused, 'refused': refused, 'frequencies': freqs,
        'mixed_receiver_all': inputs.mixed_receiver_all(), 'n3_solved_sample': {'solved': n3_solved, 'eligible': n3_elig},
        'replay_sha256': inputs.replay_hashes(), 'spec_sha256': spec_sha256, 'pins_digest': pins_digest,
        'render_log': list(final.render_log)}
    return _jsonable(doc)


def selection_bytes(doc):
    """selection.json as bytes: keys sorted, indent 1, ASCII, LF, final newline (the spelling of every json of this layer)."""
    return contract.dumps_json(doc).encode('ascii')


def selection_sha256(doc):
    return contract.sha256_bytes(selection_bytes(doc))


def render_log_bytes(render_log):
    return contract.dumps_json(list(render_log)).encode('ascii')


def custody_record(selection_sha, spec_sha256, head, render_log):
    """The content custody.json gets at the end of phase select (6.9 step 5): the sha256 of selection.json, the spec sha256, HEAD and
    the sha256 of render_log (the bytes of render_log_bytes). Phase kit adds the rest (9.6)."""
    return {'selection_sha256': selection_sha, 'spec_sha256': spec_sha256, 'head': head,
            'render_log_sha256': contract.sha256_bytes(render_log_bytes(render_log))}


class BuildCheckFailed(Exception):
    """A build check of 7.3 failed: the build stops with a message and writes nothing for the owner. check: 'B1' ..."""

    def __init__(self, check, detail):
        self.check = check
        self.detail = detail
        super().__init__('build check %s failed: %s' % (check, detail))


def check_b1(doc, out_root):
    """B1: the replay statuses of the 8 groups of every excerpt, read again from groups_<kHz>.csv at the end of the build, equal those in
    selection.json (and the csv read is the file whose sha256 selection.json records)."""
    from . import groups
    rows_of, bad = {}, []
    for x in doc['excerpts']:
        key = (x['block_id'], x['frequency_khz'])
        if key not in rows_of:
            path = Path(out_root) / x['block_id'] / ('groups_%d.csv' % x['frequency_khz'])
            listed = doc['replay_sha256'].get(x['block_id'], {}).get(path.name)
            if listed is None or contract.sha256_file(path) != listed:
                raise BuildCheckFailed('B1', {'what': 'groups csv differs from the sha256 recorded', 'file': str(path)})
            rows_of[key] = groups.read_groups_csv(path, ('counter', 'status')).by_counter()
        rows = rows_of[key]
        got = [rows[c]['status'] if c in rows else None for c in range(x['c0'], x['c0'] + K.WG)]
        if got != x['statuses']:
            bad.append({'id': x['id'], 'c0': x['c0'], 'selection': x['statuses'], 'csv': got})
    if bad:
        raise BuildCheckFailed('B1', {'excerpts': bad})


# ----------------------------------------------------------------------------------------------------------------
# printed reports
# ----------------------------------------------------------------------------------------------------------------
def allocation_lines(p1):
    """The allocation, printed whatever the outcome (6.5 last sentence, 6.9 step 2)."""
    L = ['allocation: %d programmes of K = %d music programmes, total %d excerpts (N_EX = %d, N_BUILD_MIN = %d)'
         % (len(p1.used), p1.K, p1.total, K.N_EX, K.N_BUILD_MIN)]
    for up in p1.used:
        p = up.prog
        L.append('  programme %d  %s %d kHz %s  %s  %.1f min  n_eligible %d  n_selectable %d  a_p %d%s  pool %d  c_origin %d'
                 % (up.index, p.block_id, p.frequency_khz, p.start_utc, p.label, p.minutes, p.n_eligible, p.n_p, up.a_p,
                    ' thin' if p.n_p < K.MIN_PER else '', len(up.pool), up.span.c_origin))
    for u in p1.unused:
        L.append('  unused  %s %d kHz %s  %s' % (u['block_id'], u['frequency_khz'], u['start_utc'], u['reason']))
    if p1.total < K.N_EX:
        L.append('  shortfall: %d < N_EX = %d, nothing is relaxed; %s' % (
            p1.total, K.N_EX, 'SUPPLEMENTARY, CONDITION2_LISTEN reads NOT_MEASURED' if p1.total >= K.N_BUILD_MIN
            else 'below N_BUILD_MIN: no session, condition 2 reads "not measured on this capture"'))
    return L
