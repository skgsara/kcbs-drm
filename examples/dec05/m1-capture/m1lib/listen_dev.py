"""Development adapters of LISTEN-SESSION-SPEC 13.1 item 1: the development group sets work/devsets/dev0448.npz and dev1246.npz
as a replay-output tree (keys, units, groups, labels, report.json) and as a GroupTable, so that the input stage and the selection
run on development data exactly as they run on a registered block.

What the development sets hold: counters of COMPLETE groups only (three admitted units each, du (N, 3, 716)), the accepted bit
and the 16 key bytes. They store no usable margin8: the stored `margin` field is neither margin8 nor margin5 and is NEVER READ here
(13.1 item 3; a test changes it and checks nothing moves). The declared simplification of 13.1 item 3 applies: every accepted dev
group is M8HI (stand-in margin8 = STAND_IN_MARGIN8, 40.0, a float32 value far above ACCEPT_MARGIN); a caller may declare counters
that are M8LO (a stand-in margin8 below ACCEPT_MARGIN while margin5 stays above it, which is what a real M8LO group looks like), the
synthetic groups UT23 and B7 use. A counter on air between the first and the last counter of the set that the set does not hold is
a group of status S6 (nothing held). Status of a held group: S1 if accepted, else S2.

The programmes are those of mode_mix.programmes over mode_mix.windows of the units (the call fc6.py of the spec evidence makes).

Importing this module has no side effects (the sets are read when a function is called).
"""
from pathlib import Path

import numpy as np

from . import constants as C
from . import contract, groups, interface, keys, units
from . import listen_constants as K
from . import listen_groups as G

REPO_ROOT = Path(__file__).resolve().parents[4]
DEVSETS_DIR = REPO_ROOT / 'work' / 'devsets'
DEV_NAMES = ('dev0448', 'dev1246')

STAND_IN_MARGIN8 = 40.0       # an accepted dev group: M8HI (13.1 item 3)
M8LO_MARGIN8 = 3.0            # a declared M8LO group: margin5 stays above ACCEPT_MARGIN (it is accepted), margin8 is below it
WINDOW_S = 300
DEV_KHZ = 6140


def _mode_mix():
    from . import clock as clk
    return clk._mode_mix()


class DevSet:
    """counters (N,) int64 ascending, du (N, 3, 716) uint8, ks (N, 16) uint8, accepted (N,) bool. The field `margin` of the npz is
    not loaded."""
    __slots__ = ('name', 'counters', 'du', 'ks', 'accepted')

    def __init__(self, name, counters, du, ks, accepted):
        self.name = name
        self.counters = np.asarray(counters, np.int64)
        self.du = np.asarray(du, np.uint8)
        self.ks = np.asarray(ks, np.uint8)
        self.accepted = np.asarray(accepted, bool)
        n = self.counters.shape[0]
        if self.du.shape != (n, 3, contract.DU_BYTES) or self.ks.shape != (n, 16) or self.accepted.shape != (n,):
            raise ValueError('a development set has one row of du (3, 716), ks (16) and accepted per counter')
        if n and np.any(np.diff(self.counters) <= 0):
            raise ValueError('development counters must be strictly ascending')


def load_devset(name_or_path):
    """A DevSet from a name in DEV_NAMES (work/devsets/<name>.npz) or a path to an npz of the same fields."""
    p = Path(name_or_path)
    if p.suffix != '.npz':
        p = DEVSETS_DIR / (str(name_or_path) + '.npz')
    with np.load(p, allow_pickle=False) as z:
        # only these four fields: `margin` is not margin8 and is not read
        return DevSet(p.stem, z['counters'], z['du'], z['ks'], z['accepted'])


def dev_data_missing(name='dev0448'):
    """A reason when the development set is not on disk, else None."""
    p = DEVSETS_DIR / (name + '.npz')
    return None if p.is_file() else 'development set %s is not restored under work/devsets' % name


# ----------------------------------------------------------------------------------------------------------------
# labels and programmes
# ----------------------------------------------------------------------------------------------------------------
def dev_labels(ds):
    """labels_<kHz>.json content from the units of the set: {windows: mode_mix rows, programmes: mode_mix programmes, thresholds}.
    The top-level names are the reading of ANALYSIS-SPEC 6.2 ("per window the mode_mix row, programmes, thresholds, edge flag");
    every window is edge false in a development set."""
    mm = _mode_mix()
    unit_map = {(int(c), p): ds.du[i, p] for i, c in enumerate(ds.counters.tolist()) for p in range(3)}
    rows = mm.windows(unit_map, WINDOW_S)
    for r in rows:
        r['edge'] = False
    progs = mm.programmes(rows, WINDOW_S)
    return {'windows': rows, 'programmes': progs,
            'thresholds': {'MUSIC_SHARE': mm.MUSIC_SHARE, 'FAMILY_SHARE': mm.FAMILY_SHARE, 'MIN_WORDS': mm.MIN_WORDS,
                           'WINDOW_S': WINDOW_S}}


def dev_programmes(ds):
    """The music programmes of the set as the generator reads them ({start_utc, windows, minutes, label})."""
    from . import listen_inputs as LI
    return LI.music_programmes(_jsonround(dev_labels(ds)))


def _jsonround(obj):
    import json
    return json.loads(json.dumps(obj))


# ----------------------------------------------------------------------------------------------------------------
# status and margin of a dev counter
# ----------------------------------------------------------------------------------------------------------------
def _margins(ds, m8lo_counters):
    """(margin5, margin8) float32 arrays: accepted -> margin5 = margin8 = STAND_IN_MARGIN8 (M8HI), a declared M8LO counter
    keeps margin5 = STAND_IN_MARGIN8 and gets margin8 = M8LO_MARGIN8; not accepted -> both 0.0 (choice -1)."""
    m5 = np.where(ds.accepted, np.float32(STAND_IN_MARGIN8), np.float32(0.0)).astype(np.float32)
    m8 = m5.copy()
    lo = set(int(c) for c in m8lo_counters)
    if lo:
        have = set(ds.counters.tolist())
        if not lo <= have:
            raise ValueError('declared M8LO counters are not in the set: %s' % sorted(lo - have)[:10])
        acc = dict(zip(ds.counters.tolist(), ds.accepted.tolist()))
        if not all(acc[c] for c in lo):
            raise ValueError('a declared M8LO group must be an accepted group')
        for i, c in enumerate(ds.counters.tolist()):
            if c in lo:
                m8[i] = np.float32(M8LO_MARGIN8)
    return m5, m8


def dev_group_table(ds, m8lo_counters=(), accept_margin=5.0):
    """The GroupTable of the set over the counters first..last (absent counters: S6), strata by the same casting rule as the
    reader (float32 >= ACCEPT_MARGIN)."""
    if ds.counters.size == 0:
        raise ValueError('empty development set')
    first, last = int(ds.counters[0]), int(ds.counters[-1])
    cs = np.arange(first, last + 1, dtype=np.int64)
    pos = np.searchsorted(ds.counters, cs)
    present = (pos < ds.counters.size) & (ds.counters[np.minimum(pos, ds.counters.size - 1)] == cs)
    acc = np.zeros(cs.shape, bool)
    acc[present] = ds.accepted[pos[present]]
    status = np.where(present, np.where(acc, 1, 2), 6).astype(np.int8)
    _, m8 = _margins(ds, m8lo_counters)
    stratum = np.zeros(cs.shape, np.int8)
    for i in np.flatnonzero(status == 1):
        stratum[i] = G.stratum_of('text', m8[pos[i]], accept_margin)
    ucs = np.repeat(ds.counters, 3)
    return G.GroupTable.build(cs, status, np.zeros(cs.shape, bool), stratum, np.zeros(cs.shape, bool), ucs,
                              ds.du.reshape(-1, contract.DU_BYTES))


# ----------------------------------------------------------------------------------------------------------------
# the replay-output tree
# ----------------------------------------------------------------------------------------------------------------
def _sha(text):
    return contract.sha256_bytes(text.encode('ascii'))


def dev_cells(name, khz, first_counter):
    """Two synthetic sidecar cells (the sidecar needs cell stems of the frequency; the hashes are derived from the set name and say so:
    nothing in a development tree is a registered cell)."""
    stamp = '20261124T194500Z'
    out = []
    for site in ('jl1edu', 'edo'):
        stem = '%s-%d-%s' % (site, khz, stamp)
        out.append(dict(stem=stem, wav_sha256=_sha('dev|%s|%s|wav' % (name, site)), receipt_sha256=_sha('dev|%s|%s|receipt' % (name, site)),
                        timing_csv_sha256=None, data_units_npz_sha256=_sha('dev|%s|%s|du' % (name, site)),
                        msc_bin_sha256=_sha('dev|%s|%s|msc' % (name, site))))
    return out


def _group_rows(ds, m5, m8, m8lo):
    first, last = int(ds.counters[0]), int(ds.counters[-1])
    have = {int(c): i for i, c in enumerate(ds.counters.tolist())}
    rows = []
    for c in range(first, last + 1):
        t_ms = C.T_REF_MS + 1200 * (c - C.C_REF)
        base = dict(counter=c, window_ms=t_ms // C.W_MS * C.W_MS, edge=0, mixed_rx=0)
        i = have.get(c)
        if i is None:
            rows.append(dict(base, status='S6', held=0, admitted=0, prov='', accepted=0))
            continue
        acc = bool(ds.accepted[i])
        rows.append(dict(base, status='S1' if acc else 'S2', held=7, admitted=7, t_complete_ns=int(1796000000000000000 + c),
                         prev_used=0, prov='text', margin5=m5[i], margin8=m8[i], choice=0 if acc else -1, accepted=int(acc),
                         alt_choice=-1, rescue=0))
    return rows


def write_dev_block(ds, out_dir, spec_sha256, khz=DEV_KHZ, m8lo_counters=(), manifest_commit=None, extra_labels=None):
    """Write the replay-output files of one frequency of the set into out_dir (which must exist) and return (outputs, report):
    outputs {file: sha256} of keys, units (npz and json), groups and labels, report the report.json dict (valid, not partial).
    labels_<kHz>.json is written in the spelling of every json of this layer; extra_labels (a dict) is merged over the programme
    labels (a test passes its own programmes)."""
    out_dir = Path(out_dir)
    m5, m8 = _margins(ds, m8lo_counters)
    recs = []
    for i, c in enumerate(ds.counters.tolist()):
        acc = bool(ds.accepted[i])
        recs.append(keys.GroupKey(counter=c, ks=bytes(ds.ks[i]), accepted=acc, choice=0 if acc else -1, alt_choice=-1, rescue=0,
                                  margin5=m5[i], margin8=m8[i], margin5_f64=float(m5[i]), prov='text', prev_used=False,
                                  t_complete_ns=1796000000000000000 + c, flags=(), ncands=1))
    unit_rows = [(c, p, bytes(ds.du[i, p]), True) for i, c in enumerate(ds.counters.tolist()) for p in range(3)]
    grows = _group_rows(ds, m5, m8, m8lo_counters)
    outputs = interface.write_frequency_block(out_dir, khz, recs, unit_rows, grows, dev_cells(ds.name, khz, int(ds.counters[0])),
                                              manifest_commit, spec_sha256)
    labels = dev_labels(ds)
    if extra_labels:
        labels.update(extra_labels)
    name = 'labels_%d.json' % khz
    raw = contract.dumps_json(_jsonround(labels)).encode('ascii')
    (out_dir / name).write_bytes(raw)
    outputs[name] = contract.sha256_bytes(raw)
    report = {'spec_sha256': spec_sha256, 'constants': dict(contract.CONSTANTS), 'pins': {}, 'canary': {},
              'frequencies': {str(khz): {'valid': True, 'reasons': [], 'partial': False, 'stage': 'done',
                                         'outputs': dict(outputs), 'checks': {}, 'totals': {}}}}
    return outputs, report


def standin_note():
    """The declaration printed with every development run (13.1 item 3): what the stand-in does."""
    return ('development stand-in: every accepted dev group is M8HI (margin8 %s); the stored `margin` of the set is not margin8 '
            'and is not read; role-1 FILL and the SOLVED slots are overstated by at most about 1 to 2 percent' % STAND_IN_MARGIN8)
