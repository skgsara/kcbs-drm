# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the simulated OnAir observer and replay synthetic records only."""

import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib


HERE = Path(__file__).resolve().parent
UP = HERE.parents[1]
VECTORS = UP / "vectors"
NAME = "onair:fixture"
FREQ = 3205000


def run(*args, data=b"", expected=0):
    process = subprocess.run(args, input=data, capture_output=True)
    if process.returncode != expected:
        raise SystemExit(f"{args[1]} expected exit {expected}, got {process.returncode}\n"
                         f"{process.stderr.decode(errors='replace')}")
    return process.stdout


def check(case, value, expected):
    if value != expected:
        if isinstance(value, bytes):
            offset = next((i for i, (x, y) in enumerate(zip(value, expected)) if x != y),
                          min(len(value), len(expected)))
            case += f" at byte {offset}"
            value, expected = value[offset:offset+8].hex(), expected[offset:offset+8].hex()
        raise SystemExit(f"{case} expected {expected!r}, got {value!r}")


def detection(probe):
    fields = ("service_id", "short_id", "packet_mode", "data_unit_indicator",
              "packet_id", "app_domain", "packet_len", "stream_len_a", "stream_len_b")
    cases = sorted((VECTORS / "detect").glob("D*.json"))
    check("frozen case count", len(cases), 14)
    for path in cases:
        case = json.loads(path.read_text())
        inputs = case["input"]
        app = bytes.fromhex(inputs["app_data"])
        values = [inputs[k] for k in fields] + [len(app), *app]
        actual = run(probe, "detect", data=" ".join(map(str, values)).encode())
        check(case["id"], actual, b"1" if case["expected"]["kcbs2"] else b"0")


def record(kind, payload, seq=0, timestamp=0):
    source = 0x811C9DC5
    for b in NAME.encode():
        source = ((source ^ b) * 0x01000193) & 0xFFFFFFFF
    header = struct.pack("<4sBBHIIIq", b"KCBX", 1, kind, 32, len(payload),
                         source or 1, seq, timestamp)
    crc = zlib.crc32(header + bytes(4) + payload)
    return header + struct.pack("<I", crc) + payload


def reference(mode, frames):
    hello = record(4, json.dumps(dict(name=NAME, host="OnAir adapter 0.1",
                                      freq_hz=FREQ, clock="none"),
                                 separators=(",", ":")).encode())
    end = record(5, bytes(4))
    lost = record(5, struct.pack("<I", 1))

    def service(identifier=0xA00002):
        if mode == "callbacks":
            fields = struct.pack("<I6BHIIH", identifier, 0, 1, 1, 0, 1, 0, 179, 100, 628, 3)
            return record(3, fields + bytes([0, 0, 255]) + "시험".encode())
        fields = struct.pack("<I6BHIIH", identifier, 0, 1, 1, 0, 1, 0, 179, 0, 728, 2)
        return record(3, fields + b"\0\0Test")

    def msc(i, seq):
        known = mode == "indexed"
        meta = struct.pack("<IhBBII", FREQ, -32768, 255, 0, 0 if known else 4, 0)
        return record(1, meta + frames[i], seq, 123456789 + 400000*i if known else 0)

    if mode == "restart":
        return (hello + service() + msc(0, 0) + lost +
                hello + service() + msc(1, 0) + end +
                hello + service(0x123456) + msc(2, 0) + end)
    positions = [0, 2] if mode == "gap" else range(3)
    return hello + service() + b"".join(msc(i, i) for i in positions) + end


def replay(root, receiver, probe):
    fixture = json.loads((VECTORS / "l1/S01-rule-b-intact-group.json").read_text())
    dump = bytes.fromhex(fixture["sources"][0]["hex"])
    frames = [dump[pos+4:pos+732] for pos in range(0, len(dump), 732)]
    raw = b"".join(frames)
    check("S01 size", len(raw), 3*728)
    for case in ("ordinary", "failure"):
        check(case, run(probe, case, data=raw), b"")

    def decode(case, wire, flag="--kcbx"):
        path = root / case
        path.write_bytes(wire)
        groups = root / (case + ".groups")
        lines = run(receiver, flag, path, "--status-file", "-", "--kcbx-out", groups)
        status = json.loads(lines.splitlines()[-1])["kcbs"]
        check(case + " key layer", status["keys"], {"enabled": False})
        return groups.read_bytes(), status

    direct, batch = decode("S01", dump, "--dump")
    for mode in ("indexed", "callbacks", "gap", "restart"):
        wire = run(probe, mode, data=raw)
        expected = reference(mode, frames)
        check(mode + " wire", wire, expected)
        groups, status = decode(mode, wire)
        if mode == "indexed":
            wanted, other = direct, batch
        else:
            # A dump has no way to express bit 2, gaps or connection boundaries.
            wanted, other = decode(mode + ".direct", expected)
        check(mode + " groups", groups, wanted)
        for field in ("counters", "words", "last_group"):
            check(mode + " " + field, status[field], other[field])
        sid = "123456" if mode == "restart" else "A00002"
        label = "시험" if mode == "callbacks" else "Test"
        check(mode + " service", status["service"],
              {"id": sid, "label": label, "detected": "signalling"})
        check(mode + " complete", status["counters"]["complete_groups"], int(mode == "indexed"))
        source, = status["sources"]
        check(mode + " name", source["name"], NAME)
        check(mode + " ended", source["ended"], "normal")
        check(mode + " gap", source["seq_frames_lost"], int(mode == "gap"))
        check(mode + " last receive time", source["last_rx_time_us"],
              124256789 if mode == "indexed" else None)
        check(mode + " count", source["records_read"], 2 if mode == "gap" else 3)
        print(f"{mode} {sid} {source['records_read']} records, "
              f"{status['counters']['complete_groups']} complete groups")

    bad = root / "bad-crc.kcbx"
    bad.write_bytes(wire[:-1] + bytes([wire[-1] ^ 1]))
    run(receiver, "--kcbx", bad, expected=3)
    print("D01-D14, ordinary services, sink failure and checksum rejection passed")
    print("Text checksum not run. Audio decoder not run, 0 frames sent.")


def main():
    library, receiver = [Path(arg).resolve() for arg in sys.argv[1:]]
    check("receiver", b"keys: no" in run(receiver, "--version").splitlines()[0], True)
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        root = Path(tmp)
        probe = root / "probe"
        os.environ["TMPDIR"] = tmp
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra",
                        "-Werror", "-pedantic", "-I", UP / "libkcbs-core/include",
                        "-I", UP / "spec", HERE / "probe.cpp", library, "-o", probe],
                       check=True, cwd=root)
        detection(probe)
        replay(root, receiver, probe)


if __name__ == "__main__":
    main()
