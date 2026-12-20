# SPDX-License-Identifier: GPL-2.0-or-later
"""Process-contract and I/O checks for the Dream-enabled kcbs-receiver."""

import errno
import json
import math
import os
import random
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
import zlib


def run_cmd(args, stdin_data=None, timeout=15.0):
    return subprocess.run(
        args,
        input=stdin_data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )


def assert_eq(a, b, msg=""):
    if a != b:
        raise AssertionError(f"{msg}: expected {b!r}, got {a!r}")


def check_finite_numbers(obj, path=""):
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise AssertionError(f"non-finite float at {path}: {obj!r}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            check_finite_numbers(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            check_finite_numbers(v, f"{path}[{i}]")


def check_version_and_help(build_dir):
    for prog, first_prefix in [
        ("kcbs-receiver", "kcbs-receiver 1.0.0; keys: no; evs: no; demod: yes"),
        ("dream", "kcbs-receiver 1.0.0; keys: no; evs: no; demod: yes"),
        ("kcbsd", "kcbsd 1.0.0; keys: no; evs: no; demod: yes"),
    ]:
        p = os.path.join(build_dir, prog)
        res = run_cmd([p, "--version"])
        assert_eq(res.returncode, 0, f"{prog} --version rc")
        assert_eq(res.stderr, b"", f"{prog} --version stderr")
        lines = res.stdout.decode("utf-8").splitlines()
        assert_eq(lines[0], first_prefix, f"{prog} --version line 0")
        assert_eq(lines[1], "libkcbs-core 1.0.0", f"{prog} --version line 1")
        if prog in ("kcbs-receiver", "dream"):
            assert_eq(len(lines), 3, f"{prog} --version line count")
            if not lines[2].startswith("Dream "):
                raise AssertionError(f"{prog} --version missing Dream version: {lines[2]!r}")
        else:
            assert_eq(len(lines), 2, "kcbsd --version line count")

    for prog in ("kcbs-receiver", "dream"):
        p = os.path.join(build_dir, prog)
        res = run_cmd([p, "--help"])
        assert_eq(res.returncode, 0, f"{prog} --help rc")
        assert_eq(res.stdout, b"", f"{prog} --help stdout must be empty")
        err = res.stderr.decode("utf-8")
        if "--status-socket <s>" not in err:
            raise AssertionError(f"{prog} --help stderr missing '--status-socket <s>': {err!r}")
    print("PASS version and help contract")


def check_usage_errors(recv):
    base = ["-c", "6", "--sigsrate", "48000", "--audsrate", "48000", "-I", "-", "-O", "-"]
    bad_cases = [
        ([], "-c"),
        (["--sigsrate", "48000", "--audsrate", "48000", "-I", "-", "-O", "-"], "-c"),
        (["-c", "6", "--audsrate", "48000", "-I", "-", "-O", "-"], "--sigsrate"),
        (["-c", "6", "--sigsrate", "48000", "-I", "-", "-O", "-"], "--audsrate"),
        (["-c", "6", "--sigsrate", "48000", "--audsrate", "48000", "-O", "-"], "-I"),
        (["-c", "6", "--sigsrate", "48000", "--audsrate", "48000", "-I", "-"], "-O"),
        (["-c", "0", "--sigsrate", "48000", "--audsrate", "48000", "-I", "-", "-O", "-"], "-c"),
        (["-c", "6", "--sigsrate", "24000", "--audsrate", "48000", "-I", "-", "-O", "-"], "--sigsrate"),
        (["-c", "6", "--sigsrate", "48000", "--audsrate", "16000", "-I", "-", "-O", "-"], "--audsrate"),
        (["-c", "6", "--sigsrate", "48000", "--audsrate", "48000", "-I", "/dev/null", "-O", "-"], "-I"),
        (["-c", "6", "--sigsrate", "48000", "--audsrate", "48000", "-I", "-", "-O", "/dev/null"], "-O"),
        (base + ["--finality", "at-flush"], "--finality"),
        (base + ["--horizon-groups", "0"], "--horizon-groups"),
        (base + ["--horizon-groups", "257"], "--horizon-groups"),
        (base + ["--max-held-groups", "1048577"], "--max-held-groups"),
        (base + ["--deadline-ms", "abc"], "--deadline-ms"),
        (base + ["--g192", "-"], "--g192"),
        (base + ["--mime", "-"], "--mime"),
        (base + ["--status-file", "-"], "--status-file"),
        (base + ["--kcbx-out", "-"], "--kcbx-out"),
        (base + ["--kcbx-out", "tcp:192.0.2.1:9000"], "--kcbx-out"),
        (base + ["--kcbx-out", "udp:8.8.8.8:9000"], "--kcbx-out"),
        (base + ["--kcbx-out", "tcp:0.0.0.0:9000"], "--kcbx-out"),
        (base + ["--kcbx-name", "foo"], "--kcbx-name"),
        (base + ["--model", "/tmp/m.kmtk"], "--model"),
        (base + ["--evs-lib", "/tmp/libevs.so"], "--evs-lib"),
        (base + ["--text-out", "/tmp/txt.jsonl"], "--text-out"),
        (base + ["--no-prev-unit"], "--no-prev-unit"),
        (base + ["--no-text-charset-gate"], "--no-text-charset-gate"),
        (base + ["-c", "6"], "-c"),
        (["--help", "extra"], ""),
        (["--version", "extra"], ""),
        (base + ["--unknown-opt"], "--unknown-opt"),
        (base + ["--g192"], "--g192"),
    ]
    for args, needle in bad_cases:
        res = run_cmd([recv] + args, stdin_data=b"")
        assert_eq(res.returncode, 2, f"bad args {args} rc")
        assert_eq(res.stdout, b"", f"bad args {args} stdout")
        err = res.stderr.decode("utf-8", errors="replace")
        if not err.strip():
            raise AssertionError(f"empty stderr for {args}")
        if needle and needle not in err:
            raise AssertionError(f"stderr {err!r} did not mention {needle!r} for {args}")
    print(f"PASS usage errors ({len(bad_cases)} cases)")


def check_silent_io_and_delay(recv):
    base = [recv, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000", "-I", "-", "-O", "-"]
    sizes = [0, 1, 2, 3, 4, 4000, 4001, 4002, 4003, 192000]
    rng = random.Random(20261217)
    for n in sizes:
        payload = bytes(rng.getrandbits(8) for _ in range(n))
        res = run_cmd(base, stdin_data=payload, timeout=20.0)
        assert_eq(res.returncode, 0, f"silent io size={n} rc")
        expected_len = (n // 4) * 4
        assert_eq(len(res.stdout), expected_len, f"silent io size={n} out len")
        if res.stdout != b"\x00" * expected_len:
            raise AssertionError(f"non-zero stdout bytes for size={n}")
        if b"records_read=" not in res.stderr:
            raise AssertionError(f"missing summary line on stderr for size={n}: {res.stderr!r}")

    # Streaming fixed-delay check before EOF
    proc = subprocess.Popen(base, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        os.set_blocking(proc.stdout.fileno(), False)
        total_out = 0
        chunk = b"\x01\x02\xff\x7f" * 1200  # 4800 bytes = 25 ms at 48 kHz
        for step in range(8):
            t0 = time.monotonic()
            proc.stdin.write(chunk)
            proc.stdin.flush()
            got = 0
            while got < len(chunk):
                if time.monotonic() - t0 > 0.9:
                    raise AssertionError(f"stream delay exceeded 0.9 s at chunk {step} (got {got}/{len(chunk)})")
                try:
                    data = proc.stdout.read(len(chunk) - got)
                    if data:
                        if data != b"\x00" * len(data):
                            raise AssertionError("non-zero stream silence")
                        got += len(data)
                        continue
                except BlockingIOError:
                    pass
                time.sleep(0.01)
            total_out += got
        # Trailing 3 bytes before closing stdin
        proc.stdin.write(b"\xaa\xbb\xcc")
        proc.stdin.close()
        os.set_blocking(proc.stdout.fileno(), True)
        rest = proc.stdout.read()
        rc = proc.wait(timeout=5.0)
        assert_eq(rc, 0, "streaming EOF rc")
        assert_eq(rest, b"", "trailing 3 bytes must be ignored")
        assert_eq(total_out, 8 * len(chunk), "total streamed bytes")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    print("PASS 1:1 silent stereo output, trailing byte ignore, and streaming delay < 1 s")


def validate_no_signal_status(obj):
    check_finite_numbers(obj)
    for k in ("timestamp", "drm_time", "status", "signal", "frequency", "media", "kcbs"):
        if k not in obj:
            raise AssertionError(f"missing key {k}")
    assert_eq(obj["drm_time"], {"valid": False}, "drm_time when no signal")
    assert_eq(obj["media"], {"program_guide": False, "journaline": False, "slideshow": False}, "media")
    st = obj["status"]
    assert_eq(set(st.keys()), {"io", "time", "frame", "fac", "sdc", "msc"}, "status keys")
    assert_eq(st["msc"], -1, "status.msc with no signal")
    for k in ("mode", "coding", "services", "service_list", "media_content"):
        if k in obj:
            raise AssertionError(f"unexpected key {k} with no signal")
    kc = obj["kcbs"]
    assert_eq(kc["schema"], "kcbs-status-1", "kcbs.schema")
    assert_eq(kc["cadence"], "host-500ms", "kcbs.cadence")
    b = kc["build"]
    assert_eq(b["keys"], False, "build.keys")
    assert_eq(b["evs"], False, "build.evs")
    assert_eq(b["demod"], True, "build.demod")
    assert_eq(b["library"], "libkcbs-core 1.0.0", "build.library")
    assert_eq(b["program"], "kcbs-receiver 1.0.0", "build.program")
    assert_eq(kc["keys"], {"enabled": False}, "kcbs.keys")
    assert_eq(kc["service"], {"id": None, "label": None, "detected": "unconfirmed"}, "kcbs.service")
    if [s["name"] for s in kc["stages"]] != ["salvage", "pool"]:
        raise AssertionError(f"unexpected stages: {kc['stages']!r}")


def recv_lines_until(sock, count, timeout=3.0):
    sock.settimeout(timeout)
    buf = b""
    out = []
    t_end = time.monotonic() + timeout
    while len(out) < count and time.monotonic() < t_end:
        chunk = sock.recv(8192)
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            out.append((time.monotonic(), json.loads(line.decode("utf-8"))))
            if len(out) >= count:
                break
    return out


def check_status_socket_and_signals(recv):
    with tempfile.TemporaryDirectory(prefix="kcbs_dream_test_") as td:
        sock_path = os.path.join(td, "status.sock")
        # Pre-create stale Unix socket to verify unlink on startup
        stale_srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        stale_srv.bind(sock_path)
        stale_srv.close()

        args = [recv, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
                "-I", "-", "-O", "-", "--status-socket", sock_path]
        proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        c1 = None
        c2 = None
        try:
            # Wait for socket bind
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline:
                if os.path.exists(sock_path):
                    try:
                        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                        s.connect(sock_path)
                        c1 = s
                        break
                    except OSError:
                        s.close()
                time.sleep(0.02)
            if c1 is None:
                raise AssertionError("status socket did not accept client within 2 s")

            c2 = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            c2.connect(sock_path)

            # Feed light I/Q for ~1.4 s while reading status lines as they arrive
            chunk = b"\x00" * (4800 * 4)  # 100 ms per chunk
            lines1 = []
            lines2 = []
            bufs = {c1: b"", c2: b""}
            outs = {c1: lines1, c2: lines2}
            c1.setblocking(False)
            c2.setblocking(False)
            start_t = time.monotonic()
            next_write = start_t
            written = 0
            while (len(lines1) < 2 or len(lines2) < 2) and time.monotonic() - start_t < 2.5:
                now = time.monotonic()
                if now >= next_write and written < 18:
                    proc.stdin.write(chunk)
                    proc.stdin.flush()
                    written += 1
                    next_write += 0.1
                for sock in (c1, c2):
                    try:
                        data = sock.recv(8192)
                    except BlockingIOError:
                        continue
                    if data:
                        bufs[sock] += data
                        while b"\n" in bufs[sock]:
                            line, bufs[sock] = bufs[sock].split(b"\n", 1)
                            outs[sock].append((time.monotonic(), json.loads(line.decode("utf-8"))))
                time.sleep(0.02)
            c1.setblocking(True)
            c2.setblocking(True)
            if len(lines1) < 2 or len(lines2) < 2:
                raise AssertionError(f"expected >=2 status objects per client, got {len(lines1)}, {len(lines2)}")
            dt = lines1[1][0] - lines1[0][0]
            if not (0.30 <= dt <= 0.80):
                raise AssertionError(f"unexpected 500 ms status cadence dt={dt:.3f}s")
            for _, obj in lines1 + lines2:
                validate_no_signal_status(obj)

            # Disconnect c1 and reconnect c3
            c1.close()
            c1 = None
            c3 = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            c3.connect(sock_path)
            lines3 = recv_lines_until(c3, 1, timeout=1.5)
            c3.close()
            if len(lines3) < 1:
                raise AssertionError("reconnected client did not receive status line")
            validate_no_signal_status(lines3[0][1])

            c2.close()
            c2 = None
            proc.stdin.close()
            rc = proc.wait(timeout=5.0)
            assert_eq(rc, 0, "status-socket run exit rc")
            if os.path.exists(sock_path):
                raise AssertionError("status socket file was not removed on clean exit")
        finally:
            if c1 is not None:
                c1.close()
            if c2 is not None:
                c2.close()
            if proc.poll() is None:
                proc.kill()
                proc.wait()

        # Verify no socket when omitted
        no_sock_path = os.path.join(td, "no_sock.txt")
        res = run_cmd([recv, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000", "-I", "-", "-O", "-"],
                      stdin_data=b"\x00" * 1024)
        assert_eq(res.returncode, 0, "no status-socket rc")
        assert_eq(os.listdir(td), [], "no files should be created when --status-socket omitted")

        # SIGINT and SIGTERM shutdown < 1 s and cleanup
        for sig in (signal.SIGINT, signal.SIGTERM):
            sp = os.path.join(td, f"sig_{sig}.sock")
            proc = subprocess.Popen(
                [recv, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
                 "-I", "-", "-O", "-", "--status-socket", sp],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
            try:
                deadline = time.monotonic() + 2.0
                while time.monotonic() < deadline and not os.path.exists(sp):
                    time.sleep(0.02)
                if not os.path.exists(sp):
                    raise AssertionError(f"socket not created before {sig.name}")
                t_sig = time.monotonic()
                proc.send_signal(sig)
                rc = proc.wait(timeout=1.0)
                dt = time.monotonic() - t_sig
                assert_eq(rc, 0, f"{sig.name} rc")
                if dt > 1.0:
                    raise AssertionError(f"{sig.name} shutdown took {dt:.3f}s")
                if os.path.exists(sp):
                    raise AssertionError(f"socket not cleaned up on {sig.name}")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()

        # SIGPIPE exit 0
        sp_pipe = os.path.join(td, "sigpipe.sock")
        proc = subprocess.Popen(
            [recv, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
             "-I", "-", "-O", "-", "--status-socket", sp_pipe],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        try:
            proc.stdin.write(b"\x01\x02\x03\x04" * 4096)
            proc.stdin.flush()
            first = proc.stdout.read(4096)
            assert_eq(len(first), 4096, "SIGPIPE initial stdout read")
            proc.stdout.close()
            for _ in range(30):
                if proc.poll() is not None:
                    break
                try:
                    proc.stdin.write(b"\x01\x02\x03\x04" * 4096)
                    proc.stdin.flush()
                except BrokenPipeError:
                    break
                time.sleep(0.02)
            rc = proc.wait(timeout=2.0)
            assert_eq(rc, 0, "SIGPIPE rc")
            if os.path.exists(sp_pipe):
                raise AssertionError("socket not removed after SIGPIPE")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    print("PASS status socket cadence, multi-client, reconnect, cleanup, SIGINT/SIGTERM/SIGPIPE")


def check_malformed_and_loopback_kcbx(recv):
    with tempfile.TemporaryDirectory(prefix="kcbs_dream_kcbx_") as td:
        # Malformed saturated / garbage I/Q + status-file
        status_path = os.path.join(td, "status.jsonl")
        bad_iq = (b"\xff\x7f\x00\x80" * 12000) + os.urandom(192000)  # saturated + 1s random
        res = run_cmd(
            [recv, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
             "-I", "-", "-O", "-", "--status-file", status_path],
            stdin_data=bad_iq,
            timeout=25.0,
        )
        assert_eq(res.returncode, 0, "malformed I/Q rc")
        assert_eq(res.stdout, b"\x00" * len(bad_iq), "malformed I/Q silence len")
        with open(status_path, "r", encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]
        if not lines:
            raise AssertionError("expected status-file lines on malformed I/Q")
        for obj in lines:
            check_finite_numbers(obj)

        # Loopback unix: and tcp:127.0.0.1: KCBX output
        def verify_kcbx_frames(raw_bytes):
            off = 0
            kinds = []
            while off + 32 <= len(raw_bytes):
                magic = raw_bytes[off:off + 4]
                if magic != b"KCBX":
                    raise AssertionError(f"bad KCBX magic {magic!r}")
                ver = raw_bytes[off + 4]
                kind = raw_bytes[off + 5]
                hdr_bytes, pay_bytes = struct.unpack("<HI", raw_bytes[off + 6:off + 12])
                frame = bytearray(raw_bytes[off:off + hdr_bytes + pay_bytes])
                got_crc = struct.unpack("<I", frame[28:32])[0]
                frame[28:32] = b"\x00\x00\x00\x00"
                calc_crc = zlib.crc32(frame) & 0xffffffff
                assert_eq(ver, 1, "KCBX version")
                assert_eq(got_crc, calc_crc, "KCBX CRC32")
                kinds.append(kind)
                off += hdr_bytes + pay_bytes
            assert_eq(off, len(raw_bytes), "trailing bytes in KCBX stream")
            # kind 4 = HELLO
            if 4 not in kinds:
                raise AssertionError(f"missing HELLO record in KCBX stream kinds={kinds!r}")

        # 1. unix:
        usock_path = os.path.join(td, "kcbx.sock")
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(usock_path)
        srv.listen(1)
        srv.settimeout(3.0)
        proc = subprocess.Popen(
            [recv, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
             "-I", "-", "-O", "-", "--kcbx-out", f"unix:{usock_path}", "--kcbx-name", "test-unix"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        try:
            conn, _ = srv.accept()
            conn.settimeout(3.0)
            proc.stdin.write(b"\x00" * 16384)
            proc.stdin.close()
            buf = b""
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                buf += data
            conn.close()
            assert_eq(proc.wait(timeout=5.0), 0, "unix kcbx rc")
            verify_kcbx_frames(buf)
        finally:
            srv.close()
            if proc.poll() is None:
                proc.kill()
                proc.wait()

        # 2. tcp:127.0.0.1
        tsrv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tsrv.bind(("127.0.0.1", 0))
        tsrv.listen(1)
        port = tsrv.getsockname()[1]
        tsrv.settimeout(3.0)
        proc = subprocess.Popen(
            [recv, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
             "-I", "-", "-O", "-", "--kcbx-out", f"tcp:127.0.0.1:{port}"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        try:
            conn, _ = tsrv.accept()
            conn.settimeout(3.0)
            proc.stdin.write(b"\x00" * 16384)
            proc.stdin.close()
            buf = b""
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                buf += data
            conn.close()
            assert_eq(proc.wait(timeout=5.0), 0, "tcp kcbx rc")
            verify_kcbx_frames(buf)
        finally:
            tsrv.close()
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    print("PASS malformed/random I/Q and loopback unix:/tcp: KCBX output")


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <build_dir> <vectors_dir>", file=sys.stderr)
        return 2
    build_dir = sys.argv[1]
    _ = sys.argv[2]
    recv = os.path.join(build_dir, "kcbs-receiver")
    check_version_and_help(build_dir)
    check_usage_errors(recv)
    check_silent_io_and_delay(recv)
    check_status_socket_and_signals(recv)
    check_malformed_and_loopback_kcbx(recv)
    print("ALL check_dream.py TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
