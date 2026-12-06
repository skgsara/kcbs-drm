"""units_<kHz>.npz and its sidecar units_<kHz>.json (ANALYSIS-SPEC 6.2, contract C-1).

units_<kHz>.npz: one row per (counter, phase) that has at least one copy in any source of the frequency, ascending
(counter, phase): counters int64, phases uint8, du (N,716) uint8 = the merged ADMITTED unit bytes after the cutoff and
conflict rule of 3.3 (all zero for a row that is not held), held bool (the unit is in merged_in), in_time bool (at least
one copy arrived at or before the cutoff of its group; held implies in_time; the only in_time rows that are not held are
units dropped by a conflict).

The sidecar units_<kHz>.json (keys sorted, ASCII) carries frequency_khz, cutoff {base: "t_ref", D_MS: 4000,
LAMBDA_MS: 0}, npz_sha256 (of units_<kHz>.npz), the cells of the frequency with the sha256 of every input, the manifest
commit id and the spec sha256. The spec names those four contents but not the key names of the last ones; the names
below (cells, manifest_commit, spec_sha256, and per cell stem, wav_sha256, receipt_sha256, timing_csv_sha256,
data_units_npz_sha256, msc_bin_sha256) follow the spelling of the fixture dev_inputs.json.

Importing this module has no side effects.
"""
import json
import re
from pathlib import Path

import numpy as np

from . import contract, detnpz
from .contract import Refusal

CELL_STEM_RE = re.compile(r'^(jl1edu|edo)-(6140|3205)-[0-9]{8}T[0-9]{6}Z$')
SIDECAR_KEYS = ('frequency_khz', 'cutoff', 'npz_sha256', 'cells', 'manifest_commit', 'spec_sha256')
CELL_KEYS = ('stem', 'wav_sha256', 'receipt_sha256', 'timing_csv_sha256', 'data_units_npz_sha256', 'msc_bin_sha256')
_HEX64 = re.compile(r'^[0-9a-f]{64}$')
_HEX40 = re.compile(r'^[0-9a-f]{40}$')


# ----------------------------------------------------------------------------------------------------------------
# units_<kHz>.npz
# ----------------------------------------------------------------------------------------------------------------
def build_units_arrays(rows):
    """The arrays of units_<kHz>.npz from rows (counter, phase, du, in_time): one row per key with at least one copy.

    du is the merged admitted unit (716 bytes) or None for a key that is not held (a unit that arrived only after the
    cutoff, or was dropped by a conflict): held = du is not None, and the row's bytes are all zero. A held row must be
    in_time. Rows are sorted by (counter, phase); a repeated key, a phase outside 0..2 or a wrong length is an error."""
    rows = sorted(((int(c), int(p), d, bool(t)) for c, p, d, t in rows), key=lambda r: (r[0], r[1]))
    n = len(rows)
    counters = np.zeros(n, np.int64)
    phases = np.zeros(n, np.uint8)
    du = np.zeros((n, contract.DU_BYTES), np.uint8)
    held = np.zeros(n, bool)
    in_time = np.zeros(n, bool)
    prev = None
    for i, (c, p, d, t) in enumerate(rows):
        if p not in (0, 1, 2):
            raise ValueError('phase must be 0, 1 or 2, got %d' % p)
        if prev == (c, p):
            raise ValueError('key (%d, %d) appears twice' % (c, p))
        prev = (c, p)
        counters[i], phases[i], in_time[i] = c, p, t
        if d is not None:
            b = bytes(d)
            if len(b) != contract.DU_BYTES:
                raise ValueError('a data unit has %d bytes, got %d' % (contract.DU_BYTES, len(b)))
            if not t:
                raise ValueError('held implies in_time: key (%d, %d)' % (c, p))
            du[i] = np.frombuffer(b, np.uint8)
            held[i] = True
    arrays = dict(counters=counters, phases=phases, du=du, held=held, in_time=in_time)
    return {name: arrays[name] for name, _ in contract.UNITS_FIELDS}


def write_units_npz(path, rows):
    """Write units_<kHz>.npz deterministically; returns its sha256."""
    detnpz.write_npz(path, build_units_arrays(rows))
    return contract.sha256_file(path)


class UnitsTable:
    """units_<kHz>.npz after reading: counters int64, phases uint8, du (N,716), held, in_time."""
    __slots__ = ('n', 'counters', 'phases', 'du', 'held', 'in_time')

    def held_bits(self):
        """{counter: bitmask of the phases with a held row} (bit p = phase p): the admitted bits of groups_<kHz>.csv."""
        out = {}
        for c, p in zip(self.counters[self.held].tolist(), self.phases[self.held].tolist()):
            out[c] = out.get(c, 0) | (1 << p)
        return out

    def usable_bits(self):
        """{counter: bitmask of the phases with a row that is held AND in_time}: the rows ROLE1-TRUTH-SPEC 3.1 uses."""
        ok = self.held & self.in_time
        out = {}
        for c, p in zip(self.counters[ok].tolist(), self.phases[ok].tolist()):
            out[c] = out.get(c, 0) | (1 << p)
        return out

    def unit(self, counter, phase):
        """The 716 bytes of a held row, or None."""
        i = np.flatnonzero((self.counters == counter) & (self.phases == phase) & self.held)
        return None if i.size == 0 else self.du[i[0]]


def read_units_npz(path):
    """Read and validate units_<kHz>.npz: dtypes and shapes as 6.2 writes them, rows strictly ascending by
    (counter, phase), phases in 0..2, held implies in_time, du all zero where not held. A violation is a ValueError."""
    with np.load(path, allow_pickle=False) as z:
        data = {name: z[name] for name in z.files}
    for name, dtype in contract.UNITS_FIELDS:
        if name not in data:
            raise ValueError('units file lacks the field %s' % name)
        if data[name].dtype != np.dtype(dtype):
            raise ValueError('units field %s has dtype %s, 6.2 writes %s' % (name, data[name].dtype, dtype))
    n = data['counters'].shape[0]
    for name, _ in contract.UNITS_FIELDS:
        want = (n, contract.DU_BYTES) if name == 'du' else (n,)
        if data[name].shape != want:
            raise ValueError('units field %s has shape %r, expected %r' % (name, data[name].shape, want))
    t = UnitsTable()
    t.n = n
    t.counters, t.phases, t.du = data['counters'], data['phases'], data['du']
    t.held, t.in_time = data['held'], data['in_time']
    if np.any(t.phases > 2):
        raise ValueError('a phase is outside 0..2')
    key = t.counters * 3 + t.phases.astype(np.int64)
    if n and np.any(np.diff(key) <= 0):
        raise ValueError('units rows are not strictly ascending by (counter, phase)')
    if np.any(t.held & ~t.in_time):
        raise ValueError('held implies in_time is violated')
    if np.any(t.du[~t.held]):
        raise ValueError('du is not all zero in a row that is not held')
    return t


# ----------------------------------------------------------------------------------------------------------------
# units_<kHz>.json
# ----------------------------------------------------------------------------------------------------------------
def _check_hex(value, pattern, what, allow_none=False):
    if value is None and allow_none:
        return
    if not isinstance(value, str) or not pattern.match(value):
        raise ValueError('%s is not a lowercase hex digest: %r' % (what, value))


def build_sidecar(frequency_khz, npz_sha256, cells, manifest_commit, spec_sha256):
    """The sidecar dict. cells: iterable of dicts with the keys CELL_KEYS (timing_csv_sha256 may be None); they are
    sorted by stem and each stem must be a cell of this frequency (1.1). manifest_commit is the 40-hex commit id of the
    committed block manifest (None only for a manifest that is not committed, such as the one of the Dec-4 dry run)."""
    frequency_khz = int(frequency_khz)
    _check_hex(npz_sha256, _HEX64, 'npz_sha256')
    _check_hex(spec_sha256, _HEX64, 'spec_sha256')
    _check_hex(manifest_commit, _HEX40, 'manifest_commit', allow_none=True)
    out_cells = []
    for cell in cells:
        if set(cell) != set(CELL_KEYS):
            raise ValueError('a sidecar cell has exactly the keys %s, got %s' % (list(CELL_KEYS), sorted(cell)))
        m = CELL_STEM_RE.match(cell['stem'])
        if not m or int(m.group(2)) != frequency_khz:
            raise ValueError('cell stem %r is not a cell of %d kHz' % (cell['stem'], frequency_khz))
        for k in CELL_KEYS[1:]:
            _check_hex(cell[k], _HEX64, k, allow_none=(k == 'timing_csv_sha256'))
        out_cells.append({k: cell[k] for k in CELL_KEYS})
    out_cells.sort(key=lambda c: c['stem'])
    if len({c['stem'] for c in out_cells}) != len(out_cells):
        raise ValueError('a cell stem is listed twice')
    return {'frequency_khz': frequency_khz, 'cutoff': dict(contract.CUTOFF), 'npz_sha256': npz_sha256,
            'cells': out_cells, 'manifest_commit': manifest_commit, 'spec_sha256': spec_sha256}


def write_sidecar(path, sidecar):
    """Write the sidecar (keys sorted, ASCII, LF); returns its sha256."""
    Path(path).write_text(contract.dumps_json(sidecar), encoding='ascii')
    return contract.sha256_file(path)


def write_units(out_dir, frequency_khz, rows, cells, manifest_commit, spec_sha256):
    """Write units_<kHz>.npz and units_<kHz>.json into out_dir. Returns {'npz': (path, sha256), 'json': (path, sha256)}."""
    out_dir = Path(out_dir)
    npz = out_dir / ('units_%d.npz' % int(frequency_khz))
    js = out_dir / ('units_%d.json' % int(frequency_khz))
    npz_sha = write_units_npz(npz, rows)
    side = build_sidecar(frequency_khz, npz_sha, cells, manifest_commit, spec_sha256)
    return {'npz': (npz, npz_sha), 'json': (js, write_sidecar(js, side))}


def read_sidecar(path):
    """Read units_<kHz>.json. A missing member or a member of the wrong shape is a ValueError (the spec names no
    refusal for a malformed sidecar); the checks against the npz and the constants are check_sidecar."""
    side = json.loads(Path(path).read_text(encoding='ascii'))
    if not isinstance(side, dict) or set(side) != set(SIDECAR_KEYS):
        raise ValueError('the sidecar has exactly the keys %s' % list(SIDECAR_KEYS))
    cutoff = side['cutoff']
    if not isinstance(cutoff, dict):
        raise ValueError('cutoff is not an object')
    if not isinstance(side['cells'], list):
        raise ValueError('cells is not a list')
    for cell in side['cells']:
        if not isinstance(cell, dict) or set(cell) != set(CELL_KEYS):
            raise ValueError('a sidecar cell has exactly the keys %s' % list(CELL_KEYS))
    return side


def check_sidecar(side, frequency_khz, units_npz_path):
    """The consumer's sidecar check (ROLE1-TRUTH-SPEC 3.1, LISTEN-SESSION-SPEC 2.2 item 3): frequency_khz equals the
    frequency read, the cutoff is {base: t_ref, D_MS: 4000, LAMBDA_MS: 0}, and the sha256 of units_<kHz>.npz equals
    npz_sha256. Run-level refusals: manifest_mismatch (a hash or the frequency differs), constants_mismatch (the cutoff
    differs: the spec names no reason id for a sidecar frequency or cutoff mismatch, these two are the nearest)."""
    if side.get('frequency_khz') != int(frequency_khz):
        raise Refusal(['manifest_mismatch'], {'what': 'sidecar frequency_khz', 'sidecar': side.get('frequency_khz'),
                                              'read': int(frequency_khz)}, run_level=True)
    if side.get('cutoff') != contract.CUTOFF:
        raise Refusal(['constants_mismatch'], {'what': 'sidecar cutoff', 'sidecar': side.get('cutoff'),
                                               'expected': contract.CUTOFF}, run_level=True)
    got = contract.sha256_file(units_npz_path)
    if got != side.get('npz_sha256'):
        raise Refusal(['manifest_mismatch'], {'what': 'units npz_sha256', 'sidecar': side.get('npz_sha256'),
                                              'file': got}, run_level=True)
    return True
