"""Verify counter-bracketed units from whole raw rows and check both transport unions."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / 'work/dec02-spectrum/short-reacquisition'
sys.path.insert(0, str(HERE.parent / 'reacquisition'))
from check import checked_snapshot, parse_row, read_msc
from project_evs_group import DIRECT_COLUMNS, WORD_OFFSETS


def get_json(path):
    return json.loads(path.read_bytes())


def traces(name, trial):
    ordinary = WORK / trial / name
    frequency = WORK / 'frequency' / trial / name
    first = get_json(ordinary / 'result.json')
    if name in ('170052', '170940'):
        original = ROOT / 'work/dec02-spectrum' / {'170052':'nov19-170052', '170940':'nov19-duet'}[name] / 'receiver'
        diversity = get_json(original / 'report.json')['diversity']
        base = [original / s['directory'] / 'rf/msc.bin' for s in diversity['passes'] + diversity['reacquisition_windows']
                if s.get('identity_accepted', True) and s['native_rows']]
    else:
        base = [ROOT / 'work/dec01-iq/nov27-research' / ('rf-' + name) / 'rf/msc.bin']
        base.extend(ordinary / s['directory'] / 'rf/msc.bin' for s in first['additional_full_baseline'] if s['fac_accepted'])
    extra = []
    for parent, rows in ((ordinary, first['windows']), (frequency, get_json(frequency / 'result.json')['profiles'])):
        for row in rows:
            if row['fac_accepted'] and row['native_rows']:
                path = parent / row['directory'] / 'rf/msc.bin'
                if sha256(path.read_bytes()).hexdigest() != row['msc_sha256']:
                    raise ValueError(f'{path} changed since demodulation')
                extra.append(path)
    return [(ordinary / 'base/transport', base), (frequency / 'combined/transport', base + extra)]


def observed_units(path):
    # parse_row checks the 4 wire CRCs, ordinal headers and the original unit CRC.
    rows = [parse_row(row) for row in read_msc(path)]
    for i, current in enumerate(rows):
        if current is None or len(current[0]) != 4 or current[1] not in (1, 2):
            continue
        phase = current[1]
        start = i - phase
        if start < 0 or start + 3 >= len(rows):
            continue
        bracket = rows[start:start + 4]
        if any(row is None for row in bracket):
            continue
        left, right = bracket[0][2], bracket[3][2]
        if left is None or right != (left + 1) % 2**32:
            continue
        if any(row[1] is not None and row[1] != j % 3 for j, row in enumerate(bracket)):
            continue
        body = b''.join(current[0][q] for q in range(4))
        yield 3 * left + phase, body, (start, i, start + 3)


def test_stage(directory, paths, canonical, trial, caches):
    native_cache, pending = caches
    snapshot = checked_snapshot(directory, native_cache)
    by_tick = {}
    witnesses = defaultdict(list)
    for path in paths:
        if path not in pending:
            pending[path] = list(observed_units(path))
        label = '/'.join('TRIAL' if k == trial else k for k in path.relative_to(ROOT).parts)
        for tick, body, indices in pending[path]:
            if by_tick.setdefault(tick, body) != body:
                raise ValueError(f'Duplicate bracket gave different bytes at {tick}')
            witnesses[tick].append([label, *indices])
    old_packets = snapshot.packets
    packets = dict(old_packets)
    units = dict(snapshot.units)
    for tick, body in by_tick.items():
        if units.setdefault(tick, body) != body:
            raise ValueError(f'Unit differs from old accepted bytes at {tick}')
        for q in range(4):
            packet = body[q * 179:(q + 1) * 179]
            if packets.setdefault((tick, q), packet) != packet:
                raise ValueError(f'Wire differs from old accepted bytes at {(tick, q)}')
    groups = {tick // 3: units[tick] + units[tick + 1] + units[tick + 2]
              for tick in units if tick % 3 == 0 and tick + 1 in units and tick + 2 in units}
    if any(groups.get(i) != b for i, b in snapshot.groups.items()):
        raise ValueError('A complete group changed')
    touched = sorted(units.keys() - snapshot.units.keys())
    added = {str(tick):sha256(units[tick]).hexdigest() for tick in touched}
    flags = {tick:np.array([(tick, q) in packets for q in range(4)]) for tick, _ in packets}
    visible = WORD_OFFSETS[:, DIRECT_COLUMNS] // 179
    full_words = sum(int(f[visible].all(axis=1).sum()) for f in flags.values())
    counts = dict(packets=len(packets), units=len(units), groups=len(groups), complete_direct_words=full_words)
    if any(canonical[k] != v for k, v in counts.items()) or added != canonical['additions']:
        raise ValueError('Recomputed union or checked additions differ from the primary receipt')
    if sorted(groups.keys() - snapshot.groups.keys()) != canonical['new_groups']:
        raise ValueError('New group coordinates disagree')
    if any(sorted(witnesses[t]) != sorted(canonical['new_unit_witnesses'][str(t)]) for t in touched):
        raise ValueError('Native trace witnesses differ from the primary receipt')
    return dict(**counts, distinct_bracket_rows=len(by_tick), physical_bracket_observations=sum(map(len, witnesses.values())),
                distinct_bracket_rows_already_accepted=len(by_tick.keys() & snapshot.units.keys()),
                old_partial_or_full_packet_cells_reconfirmed=sum((t, q) in old_packets for t in by_tick for q in range(4)),
                new_units={str(t):dict(sha256=added[str(t)], witness_count=len(witnesses[t]), sample_witness=sorted(witnesses[t])[0]) for t in touched})


def main():
    path = WORK / 'anchor-result.json'
    target = get_json(path)
    results = {}
    caches = {}, {}
    for name, stages in target['sources'].items():
        trials = []
        for attempt in ('first', 'repeat'):
            observed = {}
            for label, (directory, paths) in zip(('ordinary', 'all'), traces(name, attempt), strict=True):
                observed[label] = test_stage(directory, paths, stages[label], attempt, caches)
            trials.append(observed)
        if trials[0] != trials[1]:
            raise ValueError('Independent native demodulations disagree')
        results[name] = trials[0]
    return dict(primary_receipt_sha256=sha256(path.read_bytes()).hexdigest(), verifier_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                identical_independent_trial=True, sources=results)


if __name__ == '__main__':
    print(json.dumps(main(), indent=2, allow_nan=False))
