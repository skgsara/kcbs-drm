# SPDX-License-Identifier: GPL-2.0-or-later
"""Convert the output directory of the salvage oracle (scripts/salvage_msc_packets.py run with --transport-only
--save-packets) into the neutral result form of upstream/spec/HARNESS.md. Reads only the files the oracle writes
(report.json, data_units.npz and packets.npz) and the input dumps, to count records_read. Never imports or reads the
oracle itself.

Usage as a program: python3 oracle_convert.py OUTDIR INPUT [INPUT ...]  (prints the neutral JSON)."""

import hashlib
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kcbsvec  # noqa: E402

ERROR_CODES = (
    ('bad record length', 'bad_record_length'),
    ('truncated record header', 'truncated_header'),
    ('truncated record', 'truncated_record'),
)


def error_code(message):
    """Map the oracle's last error line to a neutral error code, or 'other'."""
    for text, code in ERROR_CODES:
        if text in message:
            return code
    return 'other'


def records_read(paths):
    """Records fully read from the containers (any length), counted from the files themselves."""
    n = 0
    for path in paths:
        data = open(path, 'rb').read()
        pos = 0
        while pos + 4 <= len(data):
            length = int.from_bytes(data[pos:pos + 4], 'little')
            if length == 0 or length > kcbsvec.MAX_RECORD_LEN or pos + 4 + length > len(data):
                break
            n += 1
            pos += 4 + length
    return n


def convert(outdir, inputs):
    report = json.load(open(os.path.join(outdir, 'report.json')))
    du = np.load(os.path.join(outdir, 'data_units.npz'))
    pk = np.load(os.path.join(outdir, 'packets.npz'))
    rejected = report.get('rejected_record_observations', {})
    tails = []
    for t in report.get('truncated_tails_ignored', []):
        entry = {'source': inputs.index(t['file']), 'record': t['record'], 'kind': t['kind']}
        if t['kind'] == 'payload':
            entry['declared'] = t['declared']
        entry['bytes'] = t['bytes']
        tails.append(entry)
    units = [(int(c), int(p), bytes(d)) for c, p, d in zip(du['counters'], du['phases'], du['du'])]
    rows = []
    for tick, bodies, ok in zip(pk['ticks'], pk['packets'], pk['packet_ok']):
        mask = sum(1 << k for k in range(4) if ok[k])
        rows.append((int(tick) // 3, int(tick) % 3, mask, [bytes(bodies[k]) if ok[k] else None for k in range(4)]))
    by_coord = {(c, p): d for c, p, d in units}
    complete = sorted({c for c, _, _ in units if all((c, q) in by_coord for q in range(3))},
                      key=lambda c: c)
    groups = [(c, [w for q in range(3) for w in kcbsvec.unit_words(by_coord[(c, q)])]) for c in complete]
    result = {
        'report': {
            'files': report['files'],
            'records_read': records_read(inputs),
            'records_assigned': report['assigned_record_observations'],
            'units': report['crc_good_data_units'],
            'packet_rows': len(rows),
            'complete_groups': report['salvaged_complete_groups'],
            'baseline_groups': report['original_complete_groups'],
            'extra_groups': report['extra_groups'],
            'missing_baseline': [int(c) for c in report['missing_baseline_groups']],
            'conflicts': [[int(c), int(p)] for c, p in report['conflicting_data_units']],
            'reassembly_failures': report['reassembly_crc_failures'],
            'rejected': {'bad_unit_crc': rejected.get('complete_du_crc', 0),
                         'unexpected_header': rejected.get('unexpected_packet_header', 0)},
            'truncated_tails': tails,
        },
        'units': [{'counter': c, 'phase': p, 'du_sha256': hashlib.sha256(d).hexdigest()} for c, p, d in units],
        'packet_rows': [{'counter': c, 'phase': p, 'ok': m,
                         'bodies_sha256': [hashlib.sha256(b).hexdigest() if b is not None else None for b in bs]}
                        for c, p, m, bs in rows],
        'digests': {
            'units': kcbsvec.units_digest(units),
            'packet_rows': kcbsvec.rows_digest(rows),
            'words': kcbsvec.words_digest(groups),
        },
    }
    return result


if __name__ == '__main__':
    print(json.dumps(convert(sys.argv[1], sys.argv[2:]), indent=1))
