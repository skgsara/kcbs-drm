"""Scan only candidates affected by defensible, newly available fourth packets."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import verify as previous

from assembled_text_control import SERVICE, TEXT, make_control
from direct_kcbs_text import TICK_PERIOD, kcbs_identity
from drm_row_alignment import read_msc
from inspect_drm_signalling import inspect_file
from parse_text_records import parse_record, RecordError
from received_evs_packets import read_packet_snapshot
from salvage_msc_packets import salvage

D = previous.ROOT / "work/dec02-spectrum"
PIN = "dd2c208c44f50707d45f1b24dc226b8951e46d3a46b590a7e9b5cbda4a490c6b"
TRANSFER = "fade-recovery/narrow-lines/transfer/"
RUNS = {
    "nov19-170940": ("short-reacquisition/integrated/170940", "diversity/transport"),
    "nov19-173139": ("programme-listening/nov19-solo-reacquire/radio", "diversity/transport"),
    "nov27-120909": ("narrow-runtime/new-transfer/radio", "diversity/transport"),
    "nov27-121122": (TRANSFER + "2026-11-27T12_11_22Z_3205.00_iq/comprehensive", "../comprehensive-filter-union/transport"),
    "nov27-long": ("programme-listening/nov27-centered/radio", "diversity/transport"),
    "nov27-7l4iou": (TRANSFER + "7l4iou-3205-43900392-iq12/comprehensive", "../comprehensive-filter-union/transport"),
    "nov28-edogawa": ("narrow-runtime/edogawa/radio", "diversity/transport"),
}


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def registry():
    """Freeze same-input earlier certificates using source labels, without reading payloads."""
    source_names = {previous.read(D / run / "report.json")["source"]: k for k, (run, _) in RUNS.items()}
    catalog = defaultdict(dict)
    for cert in sorted(D.rglob("assembled-text.json")):
        if not (cert.parent / "packets.npz").is_file():
            continue
        for folder in (cert.parent.parent, cert.parent.parent.parent):
            report = folder / "report.json"
            if report.is_file():
                source = previous.read(report).get("source")
                if source in source_names:
                    catalog[source_names[source]][str(cert.relative_to(D))] = previous.sha(cert)
                    break
    write(HERE / "prior-certificates.json", catalog)


def old_coordinates(reg):
    coords = set()
    for name, digest in reg.items():
        path = D / name
        assert previous.sha(path) == digest
        cert = previous.read(path)
        assert cert["service_id"] == "A00002" and cert["data_unit_byte_range"] == [698, 714]
        runs = set()
        for row in cert["coordinate_runs"]:
            first, last, n = (row[x] for x in ("first_tick", "last_tick", "blocks"))
            assert (first + n - 1) % TICK_PERIOD == last
            runs.update((first + i) % TICK_PERIOD for i in range(n))
        assert len(runs) == cert["blocks_checked"]
        coords.update(runs)
    return coords


class NativeObservations:
    def __init__(self, path):
        self.wire = read_msc(path)

    def __len__(self):
        return len(self.wire)

    @lru_cache(maxsize=512)
    def at(self, i):
        return previous.parse_row(self.wire[i])

    def __getitem__(self, k):
        if isinstance(k, slice):
            return [self.at(i) for i in range(*k.indices(len(self)))]
        return self.at(k)


def incremental(folder, known, service=None):
    ticks, units, flags = read_packet_snapshot(folder / "packets.npz")
    ledger = previous.read(folder / "provenance.json")
    transport = previous.read(folder / "report.json")
    assert not transport["conflicting_data_units"] and not transport["reassembly_crc_failures"]
    complete = set(ticks[flags.all(axis=1)].tolist())
    fourth = {int(ticks[i]): i for i in np.flatnonzero(flags[:, 3])}
    extra = set(fourth) - complete - known
    starts = {(t - d) % TICK_PERIOD for t in extra for d in range(10)}
    windows = {}
    for start in sorted(starts.intersection(fourth)):
        blocklist = []
        for i in range(10):
            tick = (start + i) % TICK_PERIOD
            if tick not in fourth:
                break
            blocklist.append(tick)
        if extra.intersection(blocklist):
            windows[start] = blocklist

    examined = sorted({t for window in windows.values() for t in window})
    tails = {}
    counter = Counter()
    raw = {}
    for tick in examined:
        c, p = divmod(tick, 3)
        packet = units[fourth[tick], 537:716].tobytes()
        evidence = ledger[f"{c},{p},3"]
        assert evidence
        for name, index in evidence:
            src = Path(name)
            if src not in raw:
                identity = service if service is not None else inspect_file(src.with_name("signalling.bits"))["fac_services"]
                assert kcbs_identity(identity)
                raw[src] = NativeObservations(src)
            rows = raw[src]
            assert 0 <= index < len(rows) and previous.has_coordinate_witness(rows, index, c, p)
            assert rows[index][0].get(3) == packet
            counter[src] += 1
        tails[tick] = packet[161:177]
        assert tails[tick] == units[fourth[tick], 698:714].tobytes()

    result = {"strict": [], "extended": []}
    for start, window in windows.items():
        joined = b"".join(tails[t] for t in window)
        for kind in result:
            try:
                record = parse_record(joined, extended=kind == "extended")
            except RecordError:
                continue
            used = window[:record.size // 16]
            if not extra.intersection(used):
                continue
            crc_pos = 2 + record.body_length
            result[kind].append(dict(ticks=used, header=record.header_hex, text=record.text,
                                     text_crc=joined[crc_pos:crc_pos+2].hex()))
    positions = previous.sorted_ticks(fourth)
    span = int((int(positions[-1]) - int(positions[0])) % TICK_PERIOD + 1) if len(positions) else 0
    new_digest = sha256(b"".join(struct.pack(">Q", t) + tails[t] for t in sorted(extra))).hexdigest()
    return dict(accepted_complete_units=len(complete), available_terminal_packets=len(fourth),
                terminal_span_ticks=span, terminal_only=len(set(fourth) - complete),
                earlier_complete_coordinates=len(known), novel_terminal_packets=len(extra),
                new_ticks=sorted(extra), new_coordinate_and_tail_sha256=new_digest,
                affected_starts=len(windows), examined_blocks=len(examined),
                checked_terminal_wire_observations=sum(counter.values()), native_wire_files=len(raw), records=result)


def controls(root):
    out = {}
    for label in ("authored", "wrong_text_crc", "packet3_loss"):
        folder = root / label
        folder.mkdir()
        _, sources = make_control(folder, wrong_text_crc=label == "wrong_text_crc")
        source = next(iter(sources))
        if label == "packet3_loss":
            wires = read_msc(source)
            damaged = bytearray(wires[2])
            damaged[3*182+1] ^= 1
            wires[2] = bytes(damaged)
            source = folder / "damaged.msc"
            source.write_bytes(b"".join(struct.pack("<I", len(row)) + row for row in wires))
        saved = folder / "partial"
        with (folder / "log").open("w") as log, redirect_stdout(log):
            salvage([source], saved, transport_only=True, save_packets=True)
        a = incremental(saved, set(), SERVICE)
        for records in a["records"].values():
            assert [r["text"] for r in records] == ([TEXT] if label == "authored" else [])
            if records:
                assert records[0]["ticks"] == [TICK_PERIOD - 1, 0] and records[0]["text_crc"] == "c792"
        out[label] = a
    return out


def main():
    assert previous.sha(HERE / "protocol.md") == PIN
    if sys.argv[1:] == ["--register"]:
        registry()
        return
    prior = previous.read(HERE / "prior-certificates.json")
    with TemporaryDirectory() as tmp:
        validation = controls(Path(tmp))
    inputs = {}
    for name, (run, relative) in RUNS.items():
        radio = D / run
        receiver = previous.read(radio / "report.json")
        assert kcbs_identity(receiver["services"])
        src = Path(receiver["source"])
        folder = (radio / relative).resolve()
        known = old_coordinates(prior[name])
        result = incremental(folder, known)
        assert result["accepted_complete_units"] < .95 * result["terminal_span_ticks"]
        result.update(iq_file=src.name, iq_sha256=previous.sha(src), receiver_report_sha256=previous.sha(radio/"report.json"),
                      native_ledger_sha256=previous.sha(folder/"provenance.json"), snapshot_sha256=previous.sha(folder/"packets.npz"),
                      previous_text_certificates=len(prior[name]), folder=str(folder.relative_to(D)))
        inputs[name] = result
    write(HERE / "results.json", dict(protocol_sha256=PIN, scorer_sha256=previous.sha(Path(__file__)),
          prior_registry_sha256=previous.sha(HERE / "prior-certificates.json"), controls=validation, inputs=inputs))


if __name__ == "__main__":
    main()
