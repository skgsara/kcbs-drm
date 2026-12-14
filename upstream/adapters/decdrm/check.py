# SPDX-License-Identifier: GPL-2.0-or-later
"""Compile the simulated DecDRM interface and compare KCBX with direct replay."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
VECTORS = HERE.parents[1] / "vectors"
RECEIVER = Path(sys.argv[1]).resolve()


def case(folder, number):
    path, = (VECTORS / folder).glob(number + "-*.json")
    return json.loads(path.read_text())


def run(args, data=None, expected=0):
    process = subprocess.run(args, input=data, capture_output=True)
    assert process.returncode == expected, (args[0], expected, process.returncode)
    return process.stdout


def probe(data, mode="on", fields=None, name="file:s0.msc.bin"):
    f = fields or case("detect", "D01")["input"]
    args = [f["packet_mode"], f["data_unit_indicator"], f["packet_id"],
            f["app_domain"], f["packet_len"] + 3, f["service_id"], f["short_id"],
            f["stream_len_a"], f["stream_len_b"], f["app_data"]]
    return run([WORK / "probe", mode, name, *map(str, args)], data)


def records(wire, name="file:s0.msc.bin", frequency=3205000):
    source = 0x811C9DC5
    for byte in name.encode():
        source = ((source ^ byte) * 0x01000193) & 0xFFFFFFFF
    result = []
    while wire:
        magic, v, kind, size, count, sid, seq, time, crc = struct.unpack_from("<4sBBHIIIqI", wire)
        assert (magic, v, size, sid) == (b"KCBX", 1, 32, source or 1)
        body = wire[32:32 + count]
        assert len(body) == count and crc == zlib.crc32(wire[:28] + bytes(4) + body)
        if kind == 4:
            assert json.loads(body) == dict(name=name, host="DecDRM adapter 0.1",
                                            freq_hz=frequency, clock="none")
        if kind != 1:
            assert seq == time == 0
        result.append((kind, seq, time, body))
        wire = wire[32 + count:]
    return result


def replay(inputs, error=0):
    group_file = WORK / "groups"
    args = [RECEIVER, "--status-file", "-", "--kcbx-out", group_file, "--overwrite"]
    for index, (kind, data) in enumerate(inputs):
        path = WORK / f"s{index}.msc.bin"
        path.write_bytes(data)
        args.extend([kind, path])
    output = run(args, expected=error)
    if not error:
        state = json.loads(output.splitlines()[-1])["kcbs"]
        assert state["schema"] == "kcbs-status-1" and state["keys"] == {"enabled": False}
        return state, group_file.read_bytes()


def check_detection():
    for n in range(1, 15):
        vector = case("detect", f"D{n:02d}")
        f = vector["input"]
        wire = probe(bytes(728), fields=f)
        assert bool(wire) == vector["expected"]["kcbs2"], vector["id"]
        if wire:
            hello, signal, frame, end = records(wire)
            app = bytes.fromhex(f["app_data"])
            expected = struct.pack("<I6BHIIH", f["service_id"], f["short_id"], 1, 1, 0,
                                   1, 0, 179, f["stream_len_a"], f["stream_len_b"], len(app))
            assert signal == (3, 0, 0, expected + app + "시험".encode()), vector["id"]
            assert hello[0] == 4 and frame[0] == 1 and end == (5, 0, 0, bytes(4))
            state, _ = replay([("--kcbx", wire)])
            assert state["service"]["id"] == f"{f['service_id']:X}"
            assert state["service"]["detected"] == "signalling"
    overflow = dict(case("detect", "D01")["input"], stream_len_a=0xFFFFFFFF, stream_len_b=729)
    assert not probe(bytes(728), fields=overflow)
    print("D01–D14 and overflowing stream sum passed")


def check_parity(number):
    direct, exported = [], []
    for source in case("l1", number)["sources"]:
        dump = bytes.fromhex(source["hex"])
        direct.append(("--dump", dump))
        data = bytearray()
        for i in range(0, len(dump), 732):
            assert dump[i:i+4] == struct.pack("<I", 728)
            data.extend(dump[i+4:i+732])
        name = "file:" + source["name"]
        wire = probe(data, name=name)
        frames = records(wire, name)[2:-1]
        assert len(frames) * 728 == len(data)
        for seq, frame in enumerate(frames):
            meta = struct.pack("<IhBBII", 3205000, -32768, 255, 0, 2, 0)
            assert frame == (1, seq, 0, meta + data[seq*728:(seq+1)*728]), (number, seq)
        exported.append(("--kcbx", wire))
    expected, groups = replay(direct)
    actual, received = replay(exported)
    assert groups == received, number
    assert actual["counters"] == expected["counters"], number
    assert actual["service"]["id"] == "A00002"
    print(number, "identical groups and counters, complete", actual["counters"]["complete_groups"])
    return data


def check_boundaries(data):
    assert not probe(data, "off")
    assert not probe(data[:727], "malformed")
    assert records(probe(data[:730], "malformed"))[-1] == (5, 0, 0, struct.pack("<I", 2))
    assert [r[0] for r in records(probe(data, "stop"))] == [4, 3, 1, 5]
    switched = records(probe(data, "switch"))
    assert [r[0] for r in switched] == [4, 3, 1, 5, 4, 3, 1, 1, 5]
    before = probe(data[:728])
    retuned = probe(data, "retune")
    assert retuned.startswith(before)
    after = records(retuned[len(before):], "file:other.bin", 6140000)
    assert [r[0] for r in after] == [4, 3, 1, 1, 5]
    assert after[2][3][:4] == struct.pack("<I", 6140000)
    changed = records(probe(data, "change"))
    assert [r[0] for r in changed] == [4, 3, 1, 3, 1, 1, 5]
    assert changed[3][3].endswith(b"new")
    assert changed[2][2] == 73000000
    assert changed[2][3][:16] == struct.pack("<IhBBII", 3205000, 1050, 2, 0, 2, 0)
    gap, _ = replay([("--kcbx", probe(data, "gap"))])
    assert gap["sources"][0]["seq_frames_lost"] == gap["sources"][0]["seq_gaps"] == 1
    uncertain = probe(data, "observation")
    assert all(r[3][8] == 6 for r in records(uncertain) if r[0] == 1)
    state, _ = replay([("--kcbx", uncertain)])
    assert state["counters"]["baseline_groups"] == 0
    restarted = probe(data, "restart")
    assert [r[0] for r in records(restarted)] == [4, 3, 1, 5] * 3
    state, _ = replay([("--kcbx", restarted)])
    assert state["sources"][0]["ended"] == "disconnect"
    assert state["sources"][0]["records_read"] == 3
    broken = bytearray(probe(data))
    broken[-40] ^= 1
    replay([("--kcbx", broken)], error=3)
    print("Off, malformed, service change, gap, unreliable sequence, restart and bad CRC passed")


with tempfile.TemporaryDirectory(dir="/tmp") as directory:
    WORK = Path(directory)
    os.environ["TMPDIR"] = directory
    assert b"keys: no" in run([RECEIVER, "--version"])
    run(["rustc", "--edition=2024", "-D", "warnings", HERE / "probe.rs", "-o", WORK / "probe"])
    check_detection()
    check_boundaries(check_parity("S01"))
    for number in ("S05", "S07", "S12"):
        check_parity(number)
    print("Service A00002 and 123456. Text checksum stage off. Audio decoder off, 0 frames sent.")
