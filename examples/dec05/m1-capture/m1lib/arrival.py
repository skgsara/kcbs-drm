"""Arrival model (ANALYSIS-SPEC section 2): the strace parser for E, rec(u), the counter-clock Kd and its fallbacks, the
outlier rule and the per-unit arrival tier.

  2.1  rec(u) = max over the four packets of the smallest provenance record per packet (causal); rec_min(u) is a
       sensitivity variant only; an entry whose dump is not this cell's msc.bin voids E (multi_dump).
  2.2  E(r): the largest end offset of bytes read by read and pread64 after the LAST successful openat of the wav,
       taken at every 732-byte write to the dump; lseek never raises it. Sanity conditions of check C5.
  2.3  t_a(u) = M_cell(E[rec(u)]) in integer ns.
  2.4  Kd_cell = lower median of K_ns(u) over ALL E-based units, only if there are KD_MIN_UNITS of them; fallbacks
       sibling cells of the same site and frequency, block median, KD_PRIOR_S.
  2.5  tiers A1 / A2 / A3, the 0.25 s outlier rule, implausible counters.

Importing this module has no side effects; nothing here reads the wall clock or a random source."""
import hashlib
import os
import re
import shutil
import subprocess
from collections import namedtuple
from dataclasses import dataclass, field

import numpy as np

from m1lib import clock as clk
from m1lib.constants import (
    C_REF, GROUP_MS, IMPLAUSIBLE_SLACK_NS, KD_MIN_UNITS, KD_PRIOR_NS, OUTLIER_NS, PHASE_MS, RECORD_BYTES, T_REF_MS,
    WAV_HEADER_BYTES)

# ------------------------------------------------------------------------------------------------ 2.2 strace parser

_PID_RE = re.compile(r'^(?:\[pid\s+(\d+)\]\s+|(\d+)\s+)')
_RESUMED_RE = re.compile(r'^<\.\.\.\s+(\w+)\s+resumed>(.*)$')
_FD_RE = re.compile(r'^(\w+)\((\d+)<(.*?)>(?:,\s|\))')
_RET_RE = re.compile(r'^(-?\d+|\?)(?:<(.*)>)?')
_QUOTED_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


def _join_unfinished(lines):
    """Yield complete syscall lines. A line that ends in '<unfinished ...>' is held (per pid) and completed by the matching
    '<... name resumed>' line of the same pid (strace -f interleaves threads)."""
    pending = {}
    for raw in lines:
        line = raw.rstrip('\r\n')
        m = _PID_RE.match(line)
        pid = None
        if m:
            pid = m.group(1) or m.group(2)
            line = line[m.end():]
        if line.endswith('<unfinished ...>'):
            pending[pid] = line[:-len('<unfinished ...>')]
            continue
        mr = _RESUMED_RE.match(line)
        if mr:
            head = pending.pop(pid, None)
            if head is None:
                continue                      # a resumed line whose start was never seen cannot be interpreted
            line = head + mr.group(2)
        yield line


def _split_call(line):
    """(args text, return value int or None, return annotation or None) of a complete syscall line."""
    idx = line.rfind(') = ')
    if idx < 0:
        return None, None, None
    m = _RET_RE.match(line[idx + 4:])
    if m is None or m.group(1) == '?':
        return line[:idx], None, None
    return line[:idx], int(m.group(1)), m.group(2)


def parse_strace(lines, wav, dump):
    """E (int64 array, one entry per 732-byte write to the dump) from the lines of a strace log (2.2, exact rule).

    wav = the path of the cell wav as strace -y prints it (the text inside <...> after the descriptor), dump = the path of
    the dump file (msc.bin) as printed likewise. Scan in file order: every successful openat of WAV (return value >= 0)
    RESETS the state (pos = 0, file offset = 0, emissions emptied), so only the LAST open counts. After the last open:
    read(WAV, ..., n) = r (r >= 0) advances the file offset by r; pread64(WAV, ..., n, off) = r does not move the file
    offset and contributes off + r; lseek(WAV, ...) = x ONLY sets the file offset to x and NEVER raises pos. pos = the
    largest of (file offset after a read) and (off + r of a pread64). At every write of exactly 732 bytes (return value
    732) to the dump path append pos; E[r] = (pos - 44) // 4."""
    pos = off = 0
    emitted = []
    for line in _join_unfinished(lines):
        m = _FD_RE.match(line)
        if m is None:
            if line.startswith('openat('):
                args, ret, ann = _split_call(line)
                if ret is None or ret < 0:
                    continue
                qm = _QUOTED_RE.search(args or '')
                opened = ann if ann is not None else (qm.group(1) if qm else None)
                if opened == wav:
                    pos = off = 0
                    emitted = []
            continue
        name, _fd, path = m.group(1), m.group(2), m.group(3)
        if name == 'read' and path == wav:
            _args, ret, _ann = _split_call(line)
            if ret is not None and ret >= 0:
                off += ret
                pos = max(pos, off)
        elif name == 'pread64' and path == wav:
            args, ret, _ann = _split_call(line)
            if ret is not None and ret >= 0:
                try:
                    at = int(args.rsplit(',', 1)[1])
                except (IndexError, ValueError):
                    continue
                pos = max(pos, at + ret)
        elif name == 'lseek' and path == wav:
            _args, ret, _ann = _split_call(line)
            if ret is not None and ret >= 0:
                off = ret
        elif name == 'write' and path == dump:
            _args, ret, _ann = _split_call(line)
            if ret == RECORD_BYTES:
                emitted.append((pos - WAV_HEADER_BYTES) // 4)
    return np.array(emitted, dtype=np.int64)


def parse_strace_file(path, wav, dump):
    with open(path, errors='replace') as fh:
        return parse_strace(fh, wav, dump)


def parse_strace_naive_lseek_raises(lines, wav, dump):
    """The WRONG parser the spec warns about (lseek raises pos): kept only so that a test can show that check C5 rejects the
    result it gives (E = end of file for every record). Never used by the analysis."""
    pos = off = 0
    emitted = []
    for line in _join_unfinished(lines):
        m = _FD_RE.match(line)
        if m is None:
            if line.startswith('openat('):
                args, ret, ann = _split_call(line)
                if ret is not None and ret >= 0 and ann == wav:
                    pos = off = 0
                    emitted = []
            continue
        name, path = m.group(1), m.group(3)
        args, ret, _ann = _split_call(line)
        if name == 'read' and path == wav and ret is not None and ret >= 0:
            off += ret
            pos = max(pos, off)
        elif name == 'lseek' and path == wav and ret is not None and ret >= 0:
            off = ret
            pos = max(pos, off)
        elif name == 'write' and path == dump and ret == RECORD_BYTES:
            emitted.append((pos - WAV_HEADER_BYTES) // 4)
    return np.array(emitted, dtype=np.int64)


def timing_pass_command(repo, wav):
    """The Dream command of 2.2 (cwd = OUT/cells/<stem>/timing, Dream.ini copied there; KCBS_DUMP_MSC is $PWD/msc.bin, so the
    caller gives the absolute msc.bin path through run_timing_pass)."""
    return ['strace', '-f', '-y', '-s', '0', '-e', 'trace=openat,read,pread64,write,lseek', '-o', 'strace.log',
            f'{repo}/build/dream-src/dream', '-c', '6', '--sigsrate', '48000', '-m', '1', '-f', str(wav), '--mlciter', '1']


def run_timing_pass(repo, wav, rx_dir, timing_dir, wall_limit_s):
    """Run the timing pass: copy rx/rf/Dream.ini into timing_dir and run the command of 2.2 there under nice -n 10. Killed at
    wall_limit_s (the pass is then void, tier A3). Returns {'status': 'ok'|'killed'|'failed', 'returncode': int|None}. The
    caller compares msc.bin with the cold pass (msc_identity) and parses strace.log (parse_strace_file); this function does
    not read the clock and measures nothing."""
    timing_dir = os.path.abspath(timing_dir)
    os.makedirs(timing_dir, exist_ok=True)
    shutil.copyfile(os.path.join(rx_dir, 'rf', 'Dream.ini'), os.path.join(timing_dir, 'Dream.ini'))
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', KCBS_DUMP_MSC=os.path.join(timing_dir, 'msc.bin'),
               DREAM_FILE_OFFLINE='1')
    cmd = ['nice', '-n', '10'] + timing_pass_command(repo, wav)
    with open(os.path.join(timing_dir, 'dream.out'), 'wb') as out, open(os.path.join(timing_dir, 'dream.err'), 'wb') as err:
        proc = subprocess.Popen(cmd, cwd=timing_dir, env=env, stdout=out, stderr=err, start_new_session=True)
        try:
            rc = proc.wait(timeout=wall_limit_s)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, 9)
            proc.wait()
            return {'status': 'killed', 'returncode': None}
    return {'status': 'ok' if rc == 0 else 'failed', 'returncode': rc}


def e_sha256(E):
    """sha256 of E as int64 little-endian (fixture timing_E.csv)."""
    return hashlib.sha256(np.asarray(E, dtype='<i8').tobytes()).hexdigest()


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 22), b''):
            h.update(block)
    return h.hexdigest()


def msc_identity(cold_msc, timing_msc):
    """Check C5 equality of the two dumps: 'pass', 'fail', or 'not_applicable' when either file is absent (an absent file
    never counts as a failure, 1.3). A failure voids E for the cell (tier A3)."""
    if not (os.path.isfile(cold_msc) and os.path.isfile(timing_msc)):
        return 'not_applicable'
    return 'pass' if file_sha256(cold_msc) == file_sha256(timing_msc) else 'fail'


def check_E(E, sample_pairs, msc_records=None):
    """The sanity conditions of 2.2 and check C5: E non-decreasing, len(E) == size(msc.bin) / 732 (when msc_records is
    given), 0 <= E <= sample_pairs, more than one distinct value when there are at least 2 records, E[0] below 10 percent of
    sample_pairs (this rejects a parse in which the end-of-file probe seek raised the position). Returns the list of failed
    condition names (empty: E is sane). The prefix spot check of check C5 runs Dream and belongs to the driver."""
    E = np.asarray(E, dtype=np.int64)
    n = len(E)
    fails = []
    if msc_records is not None and n != int(msc_records):
        fails.append('len_E_ne_msc_records')
    if n >= 2 and bool(np.any(np.diff(E) < 0)):
        fails.append('E_decreasing')
    if n and (int(E.min()) < 0 or int(E.max()) > int(sample_pairs)):
        fails.append('E_outside_wav')
    if n >= 2 and len(np.unique(E)) < 2:
        fails.append('E_single_value')
    if n and int(E[0]) * 10 >= int(sample_pairs):
        fails.append('E0_not_below_10_percent')
    return fails


# ------------------------------------------------------------------------------------------------ 2.1 rec(u)

def first_rows(counters, phases):
    """Row indices (ascending file order) of the FIRST row of each (counter, phase) key (the GroupStore rule, 3.2) and
    the keys with more than one row as [(counter, phase, rows)] sorted by key (report.json multi_row_keys, check C8)."""
    seen, rows = {}, {}
    keep = []
    for i, key in enumerate(zip(np.asarray(counters).tolist(), np.asarray(phases).tolist())):
        if key in seen:
            rows[key] += 1
        else:
            seen[key] = i
            rows[key] = 1
            keep.append(i)
    dup = sorted((c, p, n) for (c, p), n in rows.items() if n > 1)
    return np.array(keep, dtype=np.int64), dup


UnitRecords = namedtuple('UnitRecords', 'rec rec_min n_records multi_dump')


def unit_records(provenance, counters, phases, dump_path):
    """rec(u) per unit (2.1). For each packet q = 0..3 of the unit (c, p) let rec_q = the smallest record index among the
    provenance entries of key 'c,p,q'; rec(u) = max over q of rec_q (a unit exists when its LAST needed packet is in).
    rec_min(u) = the smallest index over all packets and copies: NON-causal, a sensitivity report only. n_records = the
    number of distinct record indices among the unit's entries. A missing provenance key for a packet gives rec = -1
    (rec(u) missing, tier A3 for that unit). multi_dump is True when an entry of a unit names a dump other than dump_path
    (compared after os.path.realpath): that voids E for the cell (tier A3)."""
    n = len(counters)
    rec = np.full(n, -1, dtype=np.int64)
    rec_min = np.full(n, -1, dtype=np.int64)
    n_rec = np.zeros(n, dtype=np.int64)
    own = os.path.realpath(dump_path)
    real = {}
    multi_dump = False
    for i, (c, p) in enumerate(zip(np.asarray(counters).tolist(), np.asarray(phases).tolist())):
        mins, allrecs, complete = [], set(), True
        for q in range(4):
            entries = provenance.get(f'{c},{p},{q}')
            if not entries:
                complete = False
                continue
            recs = []
            for path, r in entries:
                rp = real.get(path)
                if rp is None:
                    rp = real[path] = os.path.realpath(path)
                if rp != own:
                    multi_dump = True
                recs.append(int(r))
            mins.append(min(recs))
            allrecs.update(recs)
        n_rec[i] = len(allrecs)
        if complete:
            rec[i] = max(mins)
            rec_min[i] = min(allrecs)
    return UnitRecords(rec, rec_min, n_rec, multi_dump)


def tick_minus_record_offsets(counters, phases, rec):
    """{t - r: unit count} with t = 3 c + phase and r = rec(u), over the units that have a record (check C4, cell.json)."""
    c = np.asarray(counters, dtype=np.int64)
    p = np.asarray(phases, dtype=np.int64)
    ok = np.asarray(rec) >= 0
    off = 3 * c[ok] + p[ok] - np.asarray(rec)[ok]
    vals, cnt = np.unique(off, return_counts=True)
    return {int(v): int(k) for v, k in zip(vals, cnt)}


# ------------------------------------------------------------------------------------------------ 2.4 Kd

def lower_median(values):
    """Lower median: sorted ascending, element (n - 1) // 2, an integer for integer input (n >= 1)."""
    a = np.sort(np.asarray(values, dtype=np.int64)) if not isinstance(values, np.ndarray) else np.sort(values)
    if len(a) == 0:
        raise ValueError('lower median of nothing')
    return int(a[(len(a) - 1) // 2])


def kd_own(k_ns):
    """Kd_cell = lower median of K_ns over all E-based units with NO outlier filter, only if n >= KD_MIN_UNITS; else None."""
    if len(k_ns) < KD_MIN_UNITS:
        return None
    return lower_median(k_ns)


def spread_s(k_ns, kd_ns):
    """Check C1 spread: 1.4826 x the lower median (index (n-1)//2) of abs(K_ns(u) - Kd_cell), computed from the integers,
    in seconds."""
    dev = np.abs(np.asarray(k_ns, dtype=np.int64) - int(kd_ns))
    return 1.4826 * lower_median(dev) / 1e9


KdChoice = namedtuple('KdChoice', 'kd_ns source flags')


def resolve_kd(cells):
    """Kd per cell with the fallback order of 2.4. cells: iterable of (stem, site, khz, own_kd_ns or None) for the cells that
    take part (an excluded cell is not passed; a no_lock or cold_pass_failed cell is, with own_kd_ns None).
      own      the cell has KD_MIN_UNITS E-based units;
      sibling  (a) lower median of the own Kd of the OTHER cells of the same site and frequency in the block;
      block    (b) lower median over all cells of the block with their own Kd (the text says all cells of the block);
      prior    (c) KD_PRIOR_S = 3.72 s, flag kd_prior (a constant of Dec-4, never updated).
    Returns {stem: KdChoice(kd_ns, source, flags)}."""
    cells = list(cells)
    out = {}
    for stem, site, khz, own in cells:
        if own is not None:
            out[stem] = KdChoice(int(own), 'own', [])
            continue
        sib = [o for s2, site2, khz2, o in cells if s2 != stem and site2 == site and khz2 == khz and o is not None]
        if sib:
            out[stem] = KdChoice(lower_median(sib), 'sibling', [])
            continue
        blk = [o for s2, _site2, _khz2, o in cells if s2 != stem and o is not None]
        if blk:
            out[stem] = KdChoice(lower_median(blk), 'block', [])
            continue
        out[stem] = KdChoice(KD_PRIOR_NS, 'prior', ['kd_prior'])
    return out


# ------------------------------------------------------------------------------------------------ 2.3 / 2.5 placement

def air_ns(counters, phases):
    """(T(c) + 400 p) * 10^6 per unit, int64 ns (about 1.8e18, inside the int64 range)."""
    c = np.asarray(counters, dtype=np.int64)
    p = np.asarray(phases, dtype=np.int64)
    return (T_REF_MS + GROUP_MS * (c - C_REF) + PHASE_MS * p) * 1000000


def e_based_arrivals(*, counters, phases, rec, E, clock, e_valid):
    """E-based arrival t_a(u) = M_cell(E[rec(u)]) (2.3) for the units that have one: the cell has a valid E and a usable
    clock map (K1 or K2), rec(u) exists and rec(u) < len(E). Returns (mask, t_E, K_ns): mask over the units, t_E and K_ns =
    t_E - (T(c) + 400 p) * 10^6 aligned to the True entries of mask."""
    n = len(counters)
    if not e_valid or E is None or clock is None or not clock.usable_for_arrival or n == 0:
        return np.zeros(n, dtype=bool), np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64)
    rec = np.asarray(rec, dtype=np.int64)
    mask = (rec >= 0) & (rec < len(E))
    t_e = clock.map_many(np.asarray(E, dtype=np.int64)[rec[mask]]) if mask.any() else np.zeros(0, dtype=np.int64)
    k = t_e - air_ns(np.asarray(counters)[mask], np.asarray(phases)[mask])
    return mask, t_e, k


PlacedUnits = namedtuple('PlacedUnits', 't_a tier outlier implausible e_based t_model')


def place_units(*, counters, phases, mask, t_e, kd_ns, clock):
    """Tier per unit (2.5) given the cell's Kd. t_m(u) = (T(c) + 400 p) * 10^6 + Kd_cell.
      A1  K1 map, E-based arrival within OUTLIER_S of t_m                -> t_a = M_K1(E[rec])
      A2  K2 map, E-based arrival within OUTLIER_S of t_m                -> t_a = M_K2(E[rec])
      A3  no valid E, no usable map, outlier (abs(t_a - t_m) > 0.25 s, integer ns, STRICTLY greater), rec(u) missing or
          rec(u) >= len(E)                                               -> t_a = t_m
    A unit is never left unplaced. implausible: the model time lies more than 120 s outside the hull of the cell's span
    (start of the first segment to the end of the last): such a unit is flagged for exclusion from the store (2.5); a cell
    without a clock span has no hull and no implausible unit."""
    n = len(counters)
    t_m = air_ns(counters, phases) + int(kd_ns)
    t_a = t_m.copy()
    tier = np.full(n, 3, dtype=np.uint8)
    outlier = np.zeros(n, dtype=bool)
    if mask.any():
        idx = np.flatnonzero(mask)
        diff = t_e - t_m[idx]
        far = np.abs(diff) > OUTLIER_NS
        outlier[idx[far]] = True
        near = idx[~far]
        t_a[near] = t_e[~far]
        tier[near] = 1 if clock.tier == 'K1' else 2
    implausible = np.zeros(n, dtype=bool)
    if clock is not None and n:
        lo, hi = clk.clock_hull(clock)
        implausible = (t_m < lo - IMPLAUSIBLE_SLACK_NS) | (t_m > hi + IMPLAUSIBLE_SLACK_NS)
    return PlacedUnits(t_a, tier, outlier, implausible, mask.copy(), t_m)


@dataclass
class CellInput:
    """What the arrival step needs of one cell with a loaded transport. E is the parsed E of the timing pass (None when the
    timing pass was skipped, killed or void); msc_identity is the C5 equality of the cold and timing dumps."""
    stem: str
    site: str
    khz: int
    counters: np.ndarray
    phases: np.ndarray
    du: np.ndarray
    provenance: dict
    dump_path: str
    sample_pairs: int
    clock: object = None
    E: object = None
    n_msc_records: object = None
    msc_identity: str = 'not_applicable'
    void_reasons: list = field(default_factory=list)


@dataclass
class PreparedCell:
    cell: CellInput
    rows: np.ndarray              # row indices of the first copy of each key, ascending file order
    multi_row_keys: list
    records: UnitRecords
    e_valid: bool
    e_reasons: list
    e_mask: np.ndarray
    t_e: np.ndarray
    k_ns: np.ndarray
    own_kd_ns: object
    n_multi_record: int


def prepare_cell(cell):
    """Everything about a cell that does not need a Kd: first copies, rec(u), the validity of E, the E-based arrivals and
    the own Kd. E is valid iff the timing pass left an E, its msc.bin equals the cold pass's (msc_identity 'pass'), the dump
    entries are all this cell's dump (no multi_dump), check_E finds nothing wrong, and a clock map usable for arrival
    exists (K1 or K2)."""
    rows, dup = first_rows(cell.counters, cell.phases)
    counters, phases = cell.counters[rows], cell.phases[rows]
    records = unit_records(cell.provenance, counters, phases, cell.dump_path)
    reasons = list(cell.void_reasons)
    if cell.E is None:
        reasons.append('no_timing_pass')
    else:
        if cell.msc_identity != 'pass':
            reasons.append('msc_identity_' + cell.msc_identity)
        reasons.extend(check_E(cell.E, cell.sample_pairs, cell.n_msc_records))
    if records.multi_dump:
        reasons.append('multi_dump')
    if cell.clock is None or not cell.clock.usable_for_arrival:
        reasons.append('no_usable_clock_map')
    e_valid = not reasons
    mask, t_e, k = e_based_arrivals(counters=counters, phases=phases, rec=records.rec, E=cell.E, clock=cell.clock,
                                    e_valid=e_valid)
    return PreparedCell(cell, rows, dup, records, e_valid, reasons, mask, t_e, k, kd_own(k), int((records.n_records > 1).sum()))


@dataclass
class CellArrival:
    """A cell's units with their arrival: the input of the merge. Arrays are aligned and exclude implausible units."""
    stem: str
    site: str
    khz: int
    counters: np.ndarray
    phases: np.ndarray
    du: np.ndarray
    t_a: np.ndarray
    tier: np.ndarray
    kd_ns: int
    kd_source: str
    kd_flags: list
    own_kd_ns: object
    n_e_units: int
    e_valid: bool
    e_reasons: list
    n_outlier: int
    n_multi_record: int
    multi_dump: bool
    multi_row_keys: list
    implausible: list             # [(counter, phase)]
    n_units_in_file: int


def finish_cell(prep, choice):
    """Place the units with the resolved Kd (KdChoice) and drop the implausible ones."""
    cell = prep.cell
    counters, phases = cell.counters[prep.rows], cell.phases[prep.rows]
    du = cell.du[prep.rows]
    placed = place_units(counters=counters, phases=phases, mask=prep.e_mask, t_e=prep.t_e, kd_ns=choice.kd_ns, clock=cell.clock)
    keep = ~placed.implausible
    implausible = [(int(c), int(p)) for c, p in zip(counters[~keep], phases[~keep])]
    return CellArrival(
        stem=cell.stem, site=cell.site, khz=cell.khz, counters=counters[keep], phases=phases[keep], du=du[keep],
        t_a=placed.t_a[keep], tier=placed.tier[keep], kd_ns=choice.kd_ns, kd_source=choice.source,
        kd_flags=list(choice.flags), own_kd_ns=prep.own_kd_ns, n_e_units=int(prep.e_mask.sum()), e_valid=prep.e_valid,
        e_reasons=list(prep.e_reasons), n_outlier=int(placed.outlier[keep].sum()), n_multi_record=prep.n_multi_record,
        multi_dump=prep.records.multi_dump, multi_row_keys=list(prep.multi_row_keys), implausible=implausible,
        n_units_in_file=len(cell.counters))


def tier_counts(tier):
    return {name: int((np.asarray(tier) == code).sum()) for code, name in ((1, 'A1'), (2, 'A2'), (3, 'A3'))}
