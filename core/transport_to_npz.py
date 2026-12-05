#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Convert a KCT1 transport written by kcbs_salvage into NumPy archives.

Clean-room, derived from core/SPEC.md section 8 (the KCT1 layout and the archive layouts).

    python core/transport_to_npz.py IN.kct OUT_DIR [--packets] [--groups]

OUT_DIR (created, must not exist) receives:
  data_units.npz  counters uint32 (N,), phases uint8 (N,), du uint8 (N, 716), sorted by
                  (counter, phase): the layout the receiver's transport directory uses.
  packets.npz     with --packets: ticks int64 (M,) = 3*counter + phase, packets uint8 (M, 4, 179)
                  (absent packets are zero), packet_ok bool (M, 4). One row per coordinate that has
                  at least one CRC-good packet, is not quarantined, and, if all four packets are
                  present, whose assembled unit passes its CRC.
  groups.npz      with --groups: counters uint32 (G,), du uint8 (G, 3, 716), tails uint8 (G, 3, 16)
                  for the counters that have units in all three phases (tails = du[698:714]), then
                  the four arrays the original tool also writes under --transport-only, as the
                  placeholders it writes there (SPEC 5.4): candidate_ks uint8 (G, 16) zeros,
                  candidate_mask bool (G, 16) False, fill_offset int16 (G,) all -1, verified bool
                  (G, 16) False. The member order is the original's.
  report.json     the counters the original's report.json carries (same names and order; its
                  files = the number of inputs), including the constant candidate_key_groups,
                  verified_text_key_groups, note and text_candidates_evaluated it writes under
                  --transport-only, then the core's own extra key records. It does not carry the two
                  keys the original writes only when they apply, rejected_record_observations and
                  truncated_tails_ignored (the KCT1 file does not hold them; kcbs_salvage prints both).
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

HEADER_LEN = 64
ROW_LEN = 724


def read_kct(data):
    """Parse KCT1 bytes into a dict of NumPy arrays and header counters."""
    if len(data) < HEADER_LEN or data[:4] != b'KCT1':
        raise ValueError('not a KCT1 transport')
    version, header_len = struct.unpack_from('<HH', data, 4)
    if version != 1 or header_len != HEADER_LEN:
        raise ValueError('unsupported KCT1 version %d / header length %d' % (version, header_len))
    (n_units, n_rows, n_conflicts, n_files, records, assigned, reasm, baseline, complete,
     extra, missing) = struct.unpack_from('<IIIIQQIIIII', data, 8)
    need = HEADER_LEN + (n_units + n_rows) * ROW_LEN + n_conflicts * 8 + missing * 4
    if len(data) != need:
        raise ValueError('KCT1 size %d does not match header (expects %d)' % (len(data), need))

    def rows(off, n):
        raw = np.frombuffer(data, np.uint8, n * ROW_LEN, off).reshape(n, ROW_LEN)
        counters = raw[:, 0:4].copy().view('<u4').reshape(n).astype(np.uint32)
        phases = raw[:, 4].copy()
        flags = raw[:, 5].copy()
        return counters, phases, flags, raw[:, 8:].copy()

    off = HEADER_LEN
    uc, up, _, udu = rows(off, n_units)
    off += n_units * ROW_LEN
    pc, pp, pok, pbody = rows(off, n_rows)
    off += n_rows * ROW_LEN
    conflicts = []
    for i in range(n_conflicts):
        c, ph = struct.unpack_from('<IB', data, off + 8 * i)
        conflicts.append([c, ph])
    off += n_conflicts * 8
    missing_groups = list(struct.unpack_from('<%dI' % missing, data, off))
    return dict(n_files=n_files, records=records, assigned_record_observations=assigned,
                original_complete_groups=baseline, salvaged_complete_groups=complete, extra_groups=extra,
                crc_good_data_units=n_units, reassembly_crc_failures=reasm,
                conflicting_data_units=conflicts, missing_baseline_groups=missing_groups,
                units=(uc, up, udu), rows=(pc, pp, pok, pbody))


# what the original tool writes into report.json under --transport-only (SPEC 8.2)
OBSERVED_NOTE = 'Packet/DU CRCs verify container integrity, not text or codec keys.'
GROUP_PLACEHOLDER_WIDTH = 16


def to_arrays(t):
    uc, up, udu = t['units']
    pc, pp, pok, pbody = t['rows']
    data_units = dict(counters=uc, phases=up, du=udu.reshape(-1, 716))
    ticks = pc.astype(np.int64) * 3 + pp.astype(np.int64)
    packets = pbody.reshape(-1, 4, 179)
    packet_ok = np.stack([(pok >> k) & 1 for k in range(4)], axis=1).astype(bool) if len(pok) else \
        np.zeros((0, 4), bool)
    pk = dict(ticks=ticks, packets=packets, packet_ok=packet_ok)
    # complete groups
    by = {}
    for c, p, d in zip(uc, up, udu):
        by.setdefault(int(c), {})[int(p)] = d
    cs = sorted(c for c, v in by.items() if len(v) == 3)
    du = np.zeros((len(cs), 3, 716), np.uint8)
    for i, c in enumerate(cs):
        for p in range(3):
            du[i, p] = by[c][p]
    g = len(cs)
    groups = dict(counters=np.array(cs, np.uint32), du=du, tails=du[:, :, 698:714].copy(),
                  candidate_ks=np.zeros((g, GROUP_PLACEHOLDER_WIDTH), np.uint8),
                  candidate_mask=np.zeros((g, GROUP_PLACEHOLDER_WIDTH), bool),
                  fill_offset=np.full(g, -1, np.int16),
                  verified=np.zeros((g, GROUP_PLACEHOLDER_WIDTH), bool))
    return data_units, pk, groups


def report_dict(t):
    """The contents of report.json: the original's keys in the original's order, then the core's own."""
    return dict(files=t['n_files'],
                assigned_record_observations=t['assigned_record_observations'],
                original_complete_groups=t['original_complete_groups'],
                salvaged_complete_groups=t['salvaged_complete_groups'],
                extra_groups=t['extra_groups'],
                missing_baseline_groups=t['missing_baseline_groups'],
                crc_good_data_units=t['crc_good_data_units'],
                conflicting_data_units=t['conflicting_data_units'],
                reassembly_crc_failures=t['reassembly_crc_failures'],
                candidate_key_groups=0,
                verified_text_key_groups=0,
                note=OBSERVED_NOTE,
                text_candidates_evaluated=False,
                records=t['records'])


def write_outputs(t, out, packets=False, groups=False):
    """Write the archives of a parsed transport into the existing directory `out`; returns the report."""
    out = Path(out)
    data_units, pk, gr = to_arrays(t)
    np.savez_compressed(out / 'data_units.npz', **data_units)
    if packets:
        np.savez_compressed(out / 'packets.npz', **pk)
    if groups:
        np.savez_compressed(out / 'groups.npz', **gr)
    rep = report_dict(t)
    (out / 'report.json').write_text(json.dumps(rep, indent=2) + '\n')
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('kct')
    ap.add_argument('out')
    ap.add_argument('--packets', action='store_true')
    ap.add_argument('--groups', action='store_true')
    a = ap.parse_args(argv)
    t = read_kct(Path(a.kct).read_bytes())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    rep = write_outputs(t, out, a.packets, a.groups)
    print(json.dumps(rep, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
