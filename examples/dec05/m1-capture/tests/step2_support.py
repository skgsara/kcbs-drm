"""Shared helpers of the step-2 tests (keys, units, interface). Not a test module.

Everything here reads only development data: the committed fixtures under results/spec-evidence/ and the Dec-4
transports under work/reflabel/keyed/ (the cold-pass outputs the spec names for the dry run, ANALYSIS-SPEC 6.9). The
expensive objects (merged store, model, the 552-group replay) are built once per process and cached.
"""
import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
REPO = HERE.parents[3]
for _p in (str(M1), str(REPO / 'scripts')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FIX_ANALYSIS = M1 / 'results' / 'spec-evidence' / 'analysis'
FIX_ROLE1 = M1 / 'results' / 'spec-evidence' / 'role1'
FIX_LISTEN = M1 / 'results' / 'spec-evidence' / 'listen'
KEYED = REPO / 'work' / 'reflabel' / 'keyed'
JL_CELL = 'jl1edu-6140-20261204T220059Z'
EDO_CELL = 'edo-6140-20261204T220757Z'
SPEC = M1 / 'ANALYSIS-SPEC.md'

_cache = {}


def dev_data_missing():
    """A reason string when the Dec-4 development transports are not on disk, else None."""
    for cell in (JL_CELL, EDO_CELL):
        if not (KEYED / cell / 'rx' / 'transport' / 'data_units.npz').is_file():
            return 'development transport %s is not restored under work/reflabel/keyed' % cell
    return None


def read_csv(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f))


def merged_store():
    """GroupStore.from_transports([jl 22:00:59, edo 22:07:57]): the 552-group merged Dec-4 pair of ANALYSIS-SPEC 3.10."""
    if 'store' not in _cache:
        from group_store import GroupStore
        _cache['store'] = GroupStore.from_transports(
            [KEYED / JL_CELL / 'rx' / 'transport', KEYED / EDO_CELL / 'rx' / 'transport'])
    return _cache['store']


def du3_of(store, counter):
    return np.stack([store.get_unit(counter, p) for p in range(3)])


def model():
    if 'model' not in _cache:
        from m1lib import keys
        _cache['model'] = keys.load_model()
    return _cache['model']


def replay_pair():
    """Key every complete group of the merged pair with the real solver and the real isolated audit: pass-2 with the
    context rule R_complete (the previous group's pass-1 hint when that group is complete; on this pair the 150 ms
    readiness test is met everywhere, ANALYSIS-SPEC 3.5), then rule LA. Returns {counter: GroupKey}."""
    if 'replay' not in _cache:
        from m1lib import keys
        store = merged_store()
        mdl = model()
        complete = store.complete_groups()
        cset = set(complete)
        hints = {}

        def hint(c):
            if c not in hints:
                hints[c] = keys.pass1_prev_unit(du3_of(store, c), mdl)
            return hints[c]

        out = {}
        for c in complete:
            prev = hint(c - 1) if (c - 1) in cset else None
            out[c] = keys.key_group(du3_of(store, c), mdl, prev, counter=c, t_complete_ns=0)
        _cache['replay'] = out
    return _cache['replay']


def float32_exact(text):
    """The float32 value of a margin text that is its exact float64 widening (ValueError otherwise)."""
    from m1lib import contract
    return contract.parse_margin_text(text)


def records_from_keys_fixture(path=None, t_complete=None):
    """GroupKey records from results/spec-evidence/role1/keys_dec4merged.csv (the replay fields of the 552 complete
    groups of the merged pair; ROLE1-TRUTH-SPEC 7.0). prov text, prev_used false and t_complete_ns = T(c) + 3.7 s are
    the synthetic fields of DRY-1 (the fixture carries none of them)."""
    from m1lib import constants, keys
    rows = read_csv(path or (FIX_ROLE1 / 'keys_dec4merged.csv'))
    recs = []
    for r in rows:
        c = int(r['counter'])
        m5, m8 = float32_exact(r['margin5']), float32_exact(r['margin8'])
        t = ((constants.T_REF_MS + 1200 * (c - constants.C_REF)) * 1000000 + 3700000000) if t_complete is None else t_complete
        recs.append(keys.GroupKey(
            counter=c, ks=bytes.fromhex(r['ks_hex']), accepted=r['accepted'] == '1', choice=int(r['choice']),
            alt_choice=int(r['alt_choice']), rescue=int(r['rescue']), margin5=m5, margin8=m8,
            margin5_f64=float(m5), prov='text', prev_used=False, t_complete_ns=t, flags=(), ncands=0))
    return recs, rows
