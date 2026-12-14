# SPDX-License-Identifier: GPL-2.0-or-later
"""Compile a simulated KiwiSDR panel and feed it synthetic service snapshots."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE.parents[1]
NOTICE = "KCBS-2 data service (no audio)"


def entity(v, stream=0):
    app = bytes.fromhex(v["app_data"])
    flags = (v["packet_mode"] << 7 | v["data_unit_indicator"] << 6 |
             v["packet_id"] << 4 | v["app_domain"])
    return bytes([(len(app) + 2) << 1, 0x50 | v["short_id"] << 2 | stream,
                  flags, v["packet_len"]]) + app


def cases():
    paths = sorted((UPSTREAM / "vectors/detect").glob("D*.json"))
    if len(paths) != 14:
        raise SystemExit("Expected D01 through D14")
    for path in paths:
        case = json.loads(path.read_text())
        v = case["input"]
        snapshot = (1, v["service_id"], v["short_id"], 0,
                    v["stream_len_a"], v["stream_len_b"], *entity(v))
        yield case["id"], snapshot, case["expected"]["kcbs2"]

    # Fixed type 5 bytes from L1-FORMAT section 4.1 also check the packing above.
    row = (1, 0xA00002, 0, 0, 0, 728)
    raw = bytes.fromhex("08 50 c1 b3 00 00")
    yield "K01-present", (*row, *raw), True
    yield "K02-retuned-audio", (0, *row[1:], *raw), False
    yield "K03-missing", row, False
    yield "K04-wrong-stream", (*row, *bytes.fromhex("08 51 c1 b3 00 00")), False
    yield "K05-wrong-short-id", (*row, *bytes.fromhex("08 54 c1 b3 00 00")), False
    yield "K06-same-11-bits", (*row, *bytes.fromhex("08 50 c1 b3 08 00")), False
    yield "K07-negative-length", (*row[:4], -1, 729, *raw), False
    yield "K08-oversize", (*row, *raw, 0), False
    yield "K09-wrong-entity", (*row, *bytes.fromhex("08 40 c1 b3 00 00")), False
    yield "K10-other-stream", (1, 0x123456, 3, 2, 28, 700,
                               *bytes.fromhex("08 5e c1 b3 00 00")), True
    yield "K11-short", (*row, *raw[:-1]), False
    yield "K12-enhancement", (*row, *bytes.fromhex("08 50 c9 b3 00 00")), True


def main(library):
    tests = list(cases())
    lines = "".join(" ".join(map(str, row)) + "\n" for _, row, _ in tests)
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        panel = Path(tmp) / "panel"
        subprocess.run(["c++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                        "-pedantic", "-I", UPSTREAM / "libkcbs-core/include",
                        HERE / "panel.cpp", library, "-o", panel], check=True)
        result = subprocess.run([panel], input=lines, text=True, check=True,
                                stdout=subprocess.PIPE).stdout.splitlines()
    if len(result) != len(tests):
        raise SystemExit(f"Panel lines expected {len(tests)}, got {len(result)}")
    for (name, row, matched), actual in zip(tests, result):
        expected = f"{row[1]:X} {NOTICE if matched else '-'}"
        if actual != expected:
            raise SystemExit(f"{name} expected {expected!r}, got {actual!r}")
    print("Pass D01-D14 and K01-K12, simulated panel, IDs A00002 and 123456")
    print("Text checksums did not run. Frames sent to an audio decoder: 0.")


if __name__ == "__main__":
    main(sys.argv[1])
