"""Scan the 16 literal scrolling-text bytes of each intact A00002 data unit."""

from hashlib import sha256
from pathlib import Path
import sys

from drm_row_alignment import parse_msc
from native_text_records import scan_tail_run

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
