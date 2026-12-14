# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the Dream adapter with synthetic bit vectors and the L1 receiver."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

here = Path(__file__).resolve().parent
vectors = here.parents[1] / "vectors"
receiver = Path(sys.argv[1]).resolve()
name = "dream:fixture/3205"


def probe(case, info, samples, mode="normal", enhancement=False):
    f = info
    app = bytes.fromhex(f["app_data"])
    descriptor = (f["packet_mode"] << 7 | f["data_unit_indicator"] << 6 |
                  f["packet_id"] << 4 | enhancement << 3 | f["app_domain"])
    raw = bytes([(2 + len(app)) << 1, 0x50 | f["short_id"] << 2,
                 descriptor, f["packet_len"]]) + app
    path = work / (case + ".kcbx")
    cmd = [work / "probe", mode, str(f["service_id"]), str(f["stream_len_a"]),
           str(f["stream_len_b"]), raw.hex()]
    if mode != "off":
        cmd += ["--export-unsupported", name, path]
    subprocess.run(cmd, input=samples, check=True, cwd=work)
    if mode == "normal" and path.exists():
        prior = path.read_bytes()
        assert subprocess.run(cmd, input=samples, cwd=work).returncode == 3, case
        assert path.read_bytes() == prior
        assert subprocess.run(cmd[:-1], input=samples, cwd=work).returncode == 2
    return path


def unpack(path):
    wire = path.read_bytes()
    source = 0x811c9dc5
    for c in name.encode():
        source = (source ^ c) * 0x01000193 & 0xffffffff
    records = []
    while wire:
        magic, version, kind, size, n, sid, seq, rx, crc = struct.unpack_from(
            "<4sBBHIIIqI", wire)
        assert (magic, version, size, sid) == (b"KCBX", 1, 32, source or 1)
        body = wire[32:32+n]
        assert len(body) == n and crc == zlib.crc32(wire[:28] + bytes(4) + body)
        if kind == 4:
            assert json.loads(body) == dict(name=name, host="Dream fixture-1",
                                            freq_hz=3205000 if path.stem == "uncertain" else 0,
                                            clock="none")
        records.append((kind, seq, rx, body))
        wire = wire[32+n:]
    return records


def replay(path, raw=False):
    output = path.with_suffix(".groups")
    result = subprocess.run(
        [receiver, "--dump" if raw else "--kcbx", path, "--replay",
         "--kcbx-out", output, "--status-file", "-"], check=True, capture_output=True)
    status = json.loads(result.stdout.splitlines()[-1])["kcbs"]
    assert status["schema"] == "kcbs-status-1"
    assert not any(status["build"][k] for k in ("keys", "evs", "demod"))
    assert not status["rejected_input"] and not status["drops"]
    return status, output.read_bytes()


def check():
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-Wall", "-Wextra",
                    "-pedantic", "-Werror", "-I", here.parents[1] / "spec",
                    here / "export_data.cpp", here / "probe.cpp", "-o", work / "probe"],
                   cwd=work, check=True)
    cases = sorted((vectors / "detect").glob("D*.json"))
    assert len(cases) == 14
    baseline = json.loads(cases[0].read_text())["input"]
    for case in cases:
        v = json.loads(case.read_text())
        f = v["input"]
        path = probe(v["id"], f, bytes(f["stream_len_a"] + f["stream_len_b"]))
        if f["packet_mode"]:
            status, _ = replay(path)
            actual = status["service"]["detected"] == "signalling"
        else:
            assert not path.exists()
            actual = False
        assert actual == v["expected"]["kcbs2"], (v["id"], v["expected"], actual)
    extra = dict(baseline, app_data="8000aa")
    reserved = probe("reserved", extra, bytes(728))
    assert unpack(reserved)[1][3][22:] == bytes.fromhex("8000aa") + b"Test"
    assert replay(reserved)[0]["service"]["detected"] == "unconfirmed"
    enhanced = probe("enhanced", baseline, bytes(728), enhancement=True)
    assert replay(enhanced)[0]["service"]["detected"] == "signalling"
    for mode in ("off", "known", "audio", "label"):
        assert not probe(mode, baseline, bytes(728), mode).exists()
    print("D01-D14, raw application bytes, enhancement and ordinary services passed")

    vector = json.loads((vectors / "l1/S01-rule-b-intact-group.json").read_text())
    dump = bytes.fromhex(vector["sources"][0]["hex"])
    records = [dump[i+4:i+732] for i in range(0, len(dump), 732)]
    samples = b"".join(records)
    direct = work / "direct.bin"
    direct.write_bytes(dump)
    expected, groups = replay(direct, True)
    stream = probe("S01", baseline, samples)
    wire = unpack(stream)
    assert [r[0] for r in wire] == [4, 3, 1, 1, 1, 5]
    assert wire[-1][3] == bytes(4)
    for i, (kind, seq, rx, payload) in enumerate(wire[2:-1]):
        assert (seq, rx, payload[16:]) == (i, 0, records[i])
        assert struct.unpack("<IhBBII", payload[:16]) == (0, -32768, 255, 0, 2, 0)
    status, actual = replay(stream)
    assert groups == actual and expected["counters"] == status["counters"]
    assert status["service"] == dict(id="A00002", label="Test", detected="signalling")
    assert status["counters"]["complete_groups"] == 1
    print("S01 A00002, identical groups and counters, text checksum not run, decoder frames 0")

    gap = replay(probe("gap", baseline, samples, "gap"))[0]["sources"][0]
    assert (gap["seq_gaps"], gap["seq_frames_lost"]) == (1, 2)
    uncertain = probe("uncertain", baseline, samples, "uncertain")
    _, _, rx, body = unpack(uncertain)[2]
    assert rx == 1234567890123456
    assert struct.unpack("<IhBBII", body[:16]) == (3205000, -120, 1, 0, 6, 0)
    assert replay(uncertain)[0]["counters"]["baseline_groups"] == 0
    for mode, reason in [("restart", 1), ("malformed", 2), ("change", 0)]:
        path = probe(mode, baseline, samples, mode)
        wire = unpack(path)
        assert [r[0] for r in wire] == [4, 3, 1, 5, 4, 3, 1, 1, 5]
        assert wire[3][3] == struct.pack("<I", reason)
        state, _ = replay(path)
        assert state["sources"][0]["records_read"] == 3
        assert state["sources"][0]["seq_backward"] == 0
        assert state["service"]["label"] == ("Changed" if mode == "change" else "Test")
    bad = bytearray(stream.read_bytes())
    bad[30] ^= 1
    assert subprocess.run([receiver, "--kcbx", "-"], input=bad,
                          capture_output=True).returncode == 3
    print("Loss, uncertain sequence, restart, malformed frame, service change and CRC passed")


with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
    work = Path(tmp)
    check()
