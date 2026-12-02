"""Verify accepted transport coordinates against their native MSC wires and an earlier run."""
import argparse
from binascii import crc_hqx
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from drm_row_alignment import read_msc
from project_evs_group import projected_octets
from received_evs_packets import read_packet_snapshot

HEADERS = (0x80, 0x01, 0x02, 0x43)
WIRE_BYTES = 182


def checked_crc(data):
    return (crc_hqx(data[:-2], 0xffff) ^ 0xffff) == int.from_bytes(data[-2:], "big")


def parse_row(row):
    """Keep canonical CRC-valid wire payloads, their phase/counter, and CRC-valid unit status."""
    if len(row) != 4 * WIRE_BYTES:
        return None
    wires = [row[q:q + WIRE_BYTES] for q in range(0, len(row), WIRE_BYTES)]
    packet = {}
    for q, wire in enumerate(wires):
        if checked_crc(wire):
            if wire[0] != HEADERS[q]:
                return None
            packet[q] = wire[1:-2]
    body = b"".join(w[1:-2] for w in wires)
    if len(packet) == 4 and not checked_crc(body):
        return None
    phase = body[1] >> 4 if 0 in packet else None
    counter = int.from_bytes(body[664:668], "big") if phase == 0 and 3 in packet else None
    return packet, phase, counter


def has_coordinate_witness(rows, index, counter, phase):
    row = rows[index]
    if row is None or row[1] != phase:
        return False
    if phase == 0:
        return row[2] == counter
    start = index - phase
    if start < 0:
        return False
    triple = rows[start:start + 3]
    if len(triple) != 3 or any(r is None or r[1] != p for p, r in enumerate(triple)):
        return False
    if triple[0][2] != counter:
        return False
    if all(len(r[0]) == 4 for r in triple):
        return True
    following = start + 3
    return (following < len(rows) and rows[following] is not None
            and rows[following][2] == (counter + 1) % (1 << 32))


@dataclass
class Snapshot:
    packets: dict
    units: dict
    groups: dict
    witnesses: dict
    ordered_ticks: dict
    coverage: dict
    wire_checks: int


def checked_snapshot(directory, native_cache):
    report = json.loads((directory / "report.json").read_bytes())
    if report["conflicting_data_units"] or report["reassembly_crc_failures"]:
        raise ValueError(f"{directory}: conflicting accepted payloads or failed data-unit reassembly reported")
    provenance = json.loads((directory / "provenance.json").read_bytes())
    ticks, bodies, flags = read_packet_snapshot(directory / "packets.npz")
    packets, units, groups, witnesses = {}, {}, {}, {}
    by_source_row = defaultdict(dict)
    nwire = 0
    for tick, body, present in zip(ticks, bodies, flags, strict=True):
        tick = int(tick)
        c, p = divmod(tick, 3)
        for q in np.flatnonzero(present):
            q = int(q)
            key = tick, q
            expected = body[q*179:(q+1)*179].tobytes()
            packets[key] = expected
            sources = provenance.get(f"{c},{p},{q}", [])
            if not sources:
                raise ValueError(f"{directory}: no wire witness for {key}")
            origins = set()
            for filename, index in sources:
                path = Path(filename)
                if path not in native_cache:
                    native_cache[path] = [parse_row(row) for row in read_msc(path)]
                rows = native_cache[path]
                if not (0 <= index < len(rows) and has_coordinate_witness(rows, index, c, p)
                        and rows[index][0].get(q) == expected):
                    raise ValueError(f"{directory}: CRC, packet, or counter witness failed for {key} in {path}:{index}")
                nwire += 1
                origins.add(filename)
                source_rows = by_source_row[filename]
                if source_rows.setdefault(index, tick) != tick:
                    raise ValueError(f"{directory}: one native row assigned two transport coordinates")
            witnesses[key] = origins
        if present.all():
            raw = body.tobytes()
            if not checked_crc(raw):
                raise ValueError(f"{directory}: CRC failed for unit {tick}")
            units[tick] = raw
    if len(provenance) != len(packets):
        raise ValueError(f"{directory}: unrepresented or duplicate provenance coordinates")
    with np.load(directory / "data_units.npz", allow_pickle=False) as data:
        saved_ticks = 3*data["counters"].astype(np.int64) + data["phases"]
        if saved_ticks.tolist() != sorted(units):
            raise ValueError(f"{directory}: data-unit coordinates differ from complete packet rows")
        if any(units[int(tick)] != raw.tobytes() for tick, raw in zip(saved_ticks, data["du"], strict=True)):
            raise ValueError(f"{directory}: data-unit bytes differ from their four packets")
    for tick in units:
        if tick % 3 == 0 and tick + 1 in units and tick + 2 in units:
            groups[tick//3] = units[tick] + units[tick+1] + units[tick+2]
    with np.load(directory / "groups.npz", allow_pickle=False) as data:
        ids = data["counters"]
        if ids.tolist() != sorted(groups):
            raise ValueError(f"{directory}: group counters differ from complete data-unit triples")
        if any(groups[int(c)] != g.tobytes() for c, g in zip(ids, data["du"], strict=True)):
            raise ValueError(f"{directory}: complete group bytes differ from their data units")
    if (report["crc_good_data_units"] != len(units) or report["salvaged_complete_groups"] != len(groups)):
        raise ValueError(f"{directory}: transport report disagrees with measured coverage")
    _, _, visible = projected_octets(bodies, flags)
    coverage = dict(packets=len(packets), units=len(units), groups=len(groups),
                    slots_with_any_direct_bits=int(visible.any(axis=-1).sum()),
                    slots_with_mode=int(visible[..., 0].sum()), direct_bits=int(8*visible.sum()))
    ordered_ticks = {}
    for source, indexed in by_source_row.items():
        ordered = [tick for _, tick in sorted(indexed.items())]
        if any(b <= a for a, b in zip(ordered, ordered[1:])):
            raise ValueError(f"native rows in {source} moved backward or repeated a counter-phase tick")
        ordered_ticks[source] = ordered
    return Snapshot(packets, units, groups, witnesses, ordered_ticks, coverage, nwire)


def compare(before, after):
    comparisons = {}
    for name in ("packets", "units", "groups"):
        a, b = getattr(before, name), getattr(after, name)
        missing = a.keys() - b.keys()
        different = [key for key in a.keys() & b.keys() if a[key] != b[key]]
        comparisons[name] = dict(old=len(a), combined=len(b), added=len(b.keys() - a.keys()),
                                 missing=len(missing), different=len(different))
        if missing or different:
            raise ValueError(f"{name}: {len(missing)} old coordinates missing, {len(different)} byte mismatches")
    additional = sorted(after.packets.keys() - before.packets.keys())
    shared_ticks = defaultdict(set)
    for key in before.packets:
        for source in after.witnesses[key]:
            shared_ticks[source].add(key[0])
    bracketed = 0
    for key in additional:
        for source in after.witnesses[key]:
            anchors = shared_ticks[source]
            if anchors and min(anchors) < key[0] < max(anchors):
                bracketed += 1
                break
    return dict(byte_comparisons=comparisons, baseline=before.coverage, combined=after.coverage,
                gains={k:v-before.coverage[k] for k,v in after.coverage.items()},
                added_group_counters=sorted(after.groups.keys() - before.groups.keys()),
                new_packet_witnessing_dumps=dict(sorted(Counter(
                    len(after.witnesses[key]) for key in additional).items())),
                new_packets_bracketed_in_native_order_by_old_packet_ticks=bracketed,
                native_dumps_with_monotone_counter_phase_order=len(after.ordered_ticks),
                baseline_wire_witnesses_checked=before.wire_checks, combined_wire_witnesses_checked=after.wire_checks)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path, help="ordinary three-pass transport directory")
    p.add_argument("combined", type=Path, help="same-source combined transport directory")
    p.add_argument("--repeat", type=Path, help="independent replay combined transport directory")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    native_cache = {}
    before = checked_snapshot(args.baseline, native_cache)
    after = checked_snapshot(args.combined, native_cache)
    result = compare(before, after)
    if args.repeat:
        replay = checked_snapshot(args.repeat, native_cache)
        rechecked = compare(after, replay)
        if any(m["added"] for m in rechecked["byte_comparisons"].values()):
            raise ValueError("independent replay added different accepted coordinates")
        result["repeat_byte_comparisons"] = rechecked["byte_comparisons"]
        result["repeat_wire_witnesses_checked"] = replay.wire_checks
    result["compared_bytes"] = "Each retained 179-byte packet body, 716-byte unit and 2,148-byte group."
    result["checker_sha256"] = sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
