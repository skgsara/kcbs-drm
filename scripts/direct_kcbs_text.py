"""Scan the 16 literal scrolling-text bytes of each intact A00002 data unit."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys

import numpy as np

from drm_row_alignment import parse_msc
from native_text_records import scan_tail_run
from parse_text_records import BLOCK_SIZE, scan_records
from received_evs_packets import PACKET_BYTES, read_packet_snapshot
from salvage_msc_packets import records as packet_records

CONTROL = Path(__file__).resolve().parents[1] / "examples/receiver-control"
sys.path.insert(0, str(CONTROL))
from discover import inspect_row


def kcbs_identity(services):
    """Require all CRC-valid FAC service observations to identify KCBS-2."""
    return bool(services) and all(
        service.get("service_id") == "A00002" and service.get("service") == "data"
        and service.get("short_id") == 0 and service.get("audio_ca") == 0
        and service.get("data_ca") == 0 for service in services)


def _native_groups(rows):
    """Yield intact triples in native order. Unselected rows break adjacency."""
    for first in range(len(rows) - 2):
        triple = rows[first:first + 3]
        if all(unit is not None and info["received_phase"] == phase
               for phase, (info, unit) in enumerate(triple)):
            yield first, triple[0][0]["phase0_counter"], b"".join(unit[698:714] for _, unit in triple)


def scan_direct_text(msc: Path, signals: dict) -> dict:
    """Inspect one native MSC dump and the FAC observations from the same pass.

    Each selected row has the four canonical packet headers, all four packet
    CRCs and the DU CRC. The text parser checks aligned records across groups
    only while their native rows and uint32 counters advance consecutively.
    """
    if not kcbs_identity(signals["fac_services"]):
        raise ValueError("literal broadcast text requires the A00002 data service")
    raw = Path(msc).read_bytes()
    rows = [inspect_row(i, wire) for i, wire in enumerate(parse_msc(raw))]
    runs, records = [], []
    tails = bytearray()

    def finish_run():
        run = runs[-1]
        records.extend(scan_tail_run(bytes(tails), run=len(runs) - 1,
                                     first_native_row=run["first_native_row"],
                                     first_counter=run["first_counter"]))
        tails.clear()

    for first, counter, blocks in _native_groups(rows):
        if (not runs or first != runs[-1]["last_native_row"] + 1
                or counter != (runs[-1]["last_counter"] + 1) % (1 << 32)):
            if runs:
                finish_run()
            runs.append(dict(first_native_row=first, first_counter=counter))
        runs[-1].update(last_native_row=first + 2, last_counter=counter)
        tails.extend(blocks)
    if runs:
        finish_run()
    checked = sum(run["last_native_row"] - run["first_native_row"] + 1 for run in runs)
    return dict(service_id="A00002", native_msc_sha256=sha256(raw).hexdigest(),
                native_rows=len(rows), complete_native_groups=checked // 3,
                blocks_checked=checked, data_unit_byte_range=[698, 714],
                range_convention="Zero-based half-open DU range. Native row indices are zero-based. "
                                 "Record CRC offsets count bytes from the first literal tail of each run.",
                records=records, native_runs=runs)

# Three phase coordinates per unsigned 32-bit group counter.
TICK_PERIOD = 3 * (1 << 32)


def _check_witnesses(tick, unit, ledger, native):
    """Recheck every cited packet body against its original dump and wire CRC."""
    counter, phase = divmod(tick, 3)
    for packet in range(4):
        key = f"{counter},{phase},{packet}"
        witnesses = ledger.get(key)
        if not isinstance(witnesses, list) or not witnesses:
            raise ValueError(f"no packet provenance for {key}")
        expected = unit[packet * PACKET_BYTES:(packet + 1) * PACKET_BYTES].tobytes()
        for witness in witnesses:
            if not isinstance(witness, list) or len(witness) != 2:
                raise ValueError(f"invalid witness for {key}")
            name, index = witness
            observations = native.get(os.path.abspath(name)) if isinstance(name, str) else None
            if observations is None or type(index) is not int or not 0 <= index < len(observations):
                raise ValueError(f"unknown dump or native row for {key}")
            row = observations[index]
            if (row is None or not row["packet_ok"][0] or row["phase"] != phase
                    or not row["packet_ok"][packet] or row["payload"][packet] != expected
                    or (phase == 0 and row["packet_ok"][3] and row["counter"] != counter)):
                raise ValueError(f"packet provenance mismatch for {key}")


def scan_assembled_text(transport_dir: Path, services_by_dump: dict) -> dict:
    """Scan literal tails of complete DUs from one receiver assembly.

    The caller supplies the native paths and FAC observations for the passes
    made over the same IQ. The assembler quarantines conflicting copies.
    Recheck receipt flags, DU coordinates/CRC and the listed packet witnesses
    before accepting a tail. A missing or incomplete phase breaks its run.
    """
    if not services_by_dump or not all(kcbs_identity(s) for s in services_by_dump.values()):
        raise ValueError("all contributing passes must identify the A00002 data service")
    directory = Path(transport_dir)
    snapshot = (directory / "packets.npz").read_bytes()
    provenance = (directory / "provenance.json").read_bytes()
    ledger = json.loads(provenance)
    ticks, units, flags = read_packet_snapshot(BytesIO(snapshot))
    native = {os.path.abspath(path): list(packet_records(path)) for path in services_by_dump}
    complete = np.flatnonzero(flags.all(axis=1))
    # In a bounded capture spanning rollover, the large numerical gap
    # separates the two ends of the recording. Put the earlier ticks first.
    wrap = np.flatnonzero(np.diff(ticks[complete]) > TICK_PERIOD // 2)
    if len(wrap):
        complete = np.roll(complete, -int(wrap[0])-1)
    breaks = np.flatnonzero(np.diff(ticks[complete]) % TICK_PERIOD != 1) + 1
    runs = np.split(complete, breaks) if len(complete) else []
    records, spans = [], []
    for run_number, indices in enumerate(runs):
        for i in indices:
            _check_witnesses(int(ticks[i]), units[i], ledger, native)
        coord = ticks[indices]
        tails = units[indices, 698:714].tobytes()
        spans.append(dict(first_tick=int(coord[0]), last_tick=int(coord[-1]), blocks=len(indices)))
        for item in scan_records(tails):
            first = item.offset // BLOCK_SIZE
            end = first + item.size // BLOCK_SIZE
            blocks = coord[first:end].tolist()
            counter, phase = divmod(blocks[0], 3)
            crc_offset = item.offset + 2 + item.body_length
            records.append(dict(run=run_number, counter=counter, phase=phase, ticks=blocks, text=item.text,
                                header_hex=item.header_hex, record_bytes=item.size, crc_offset=crc_offset,
                                text_crc=tails[crc_offset:crc_offset + 2].hex()))
    return dict(service_id="A00002", blocks_checked=len(complete), incomplete_units_skipped=len(ticks)-len(complete),
                packets_sha256=sha256(snapshot).hexdigest(), provenance_sha256=sha256(provenance).hexdigest(),
                data_unit_byte_range=[698, 714], coordinate_runs=spans, records=records,
                coordinates="tick = 3 * counter + phase. Runs advance one tick modulo 3 * 2**32. "
                            "Text CRC offsets count bytes from the first literal tail of each run. "
                            "For each record tick, packet 3 in provenance.json contains its tail.")
