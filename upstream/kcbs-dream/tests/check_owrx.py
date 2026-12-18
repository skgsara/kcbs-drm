# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline OpenWebRX+ and OpenWebRX integration check for kcbs-receiver."""

import argparse
import glob
import json
import os
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time


DEFAULT_IQ_PAIRS_EXPECTED = 4188160


def copy_patched_tree(base_dir: str, overlay_script: str, out_dir: str) -> None:
    overlay_tmp = out_dir + ".overlay"
    if os.path.exists(overlay_tmp):
        shutil.rmtree(overlay_tmp)
    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    shutil.copytree(base_dir, out_dir, symlinks=True)
    res = subprocess.run(
        [sys.executable, "-I", "-B", overlay_script, base_dir, overlay_tmp],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"overlay.py failed ({res.returncode}): {res.stdout}\n{res.stderr}"
        )
    for root, _, files in os.walk(overlay_tmp):
        rel = os.path.relpath(root, overlay_tmp)
        dest_root = os.path.join(out_dir, rel) if rel != "." else out_dir
        os.makedirs(dest_root, exist_ok=True)
        for name in files:
            shutil.copy2(os.path.join(root, name), os.path.join(dest_root, name))
    shutil.rmtree(overlay_tmp)


def make_clean_bin_dir(root_dir: str, receiver_bin: str = None, with_dummy_dream: bool = False) -> str:
    bdir = os.path.join(root_dir, "bin")
    if os.path.exists(bdir):
        shutil.rmtree(bdir)
    os.makedirs(bdir, exist_ok=True)
    if receiver_bin is not None:
        os.symlink(os.path.abspath(receiver_bin), os.path.join(bdir, "kcbs-receiver"))
    if with_dummy_dream:
        dream_path = os.path.join(bdir, "dream")
        with open(dream_path, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho 'Dream dummy' >&2\nexit 0\n")
        os.chmod(dream_path, 0o755)
    return bdir


def run_probe_subprocess(patched_dir: str, bin_dir: str, flavor: str, scratch_dir: str,
                         expect_kcbs: bool, expect_dream: bool) -> dict:
    script = r"""
import importlib
import json
import os
import shutil
import sys
import types
from enum import Enum

patched_dir = sys.argv[1]
flavor = sys.argv[2]
scratch_dir = sys.argv[3]
sys.path.insert(0, patched_dir)

def mkmod(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m

class FakeCoreConfig:
    def __getitem__(self, k):
        return None
    def get(self, k, default=None):
        return default
    def __contains__(self, k):
        return False
    def get_temporary_directory(self):
        return scratch_dir

class FakeConfig:
    @staticmethod
    def get():
        return {}

class Format(Enum):
    CHAR = "char"
    SHORT = "short"
    FLOAT = "float"
    COMPLEX_SHORT = "cs16"
    COMPLEX_FLOAT = "cf32"

class AgcProfile:
    def __init__(self, *a, **kw):
        pass

class Writer:
    def write(self, data):
        pass

class Reader:
    pass

class Buffer:
    def __init__(self, fmt=None):
        self.fmt = fmt
    def getFormat(self):
        return self.fmt
    def getReader(self):
        return Reader()

class Module:
    def __init__(self):
        self.reader = None
        self.writer = None
    def setReader(self, r):
        self.reader = r
    def setWriter(self, w):
        self.writer = w
    def stop(self):
        pass

class ExecModule(Module):
    def __init__(self, fmt_in, fmt_out, cmd, *a, **kw):
        super().__init__()
        self.fmt_in = fmt_in
        self.fmt_out = fmt_out
        self.cmd = cmd
    def getOutputFormat(self):
        return self.fmt_out

class Convert(Module):
    def __init__(self, fmt_in, fmt_out, *a, **kw):
        super().__init__()
        self.fmt_in = fmt_in
        self.fmt_out = fmt_out
    def getOutputFormat(self):
        return self.fmt_out

class Downmix(Module):
    def __init__(self, fmt=None, *a, **kw):
        super().__init__()
        self.fmt = fmt
    def getOutputFormat(self):
        return self.fmt or Format.SHORT

class DrmSentinel:
    def __init__(self):
        self.kind = "upstream-dream-chain"

class StubDummy:
    def __init__(self, *a, **kw):
        pass

class PropObj:
    def __getitem__(self, k):
        return 0
    def get(self, k, d=None):
        return d
    def __contains__(self, k):
        return False

class FakeVer:
    def __init__(self, v):
        self.v = tuple(int(p) if p.isdigit() else 0 for p in str(v).split("."))
    def __lt__(self, o): return self.v < o.v
    def __le__(self, o): return self.v <= o.v
    def __eq__(self, o): return self.v == o.v
    def __ge__(self, o): return self.v >= o.v
    def __gt__(self, o): return self.v > o.v

mkmod("distutils")
mkmod("distutils.version", LooseVersion=FakeVer, StrictVersion=FakeVer)
mkmod("pycsdr")
mkmod("pycsdr.types", Format=Format, AgcProfile=AgcProfile)
mkmod("pycsdr.modules", Buffer=Buffer, Writer=Writer, Reader=Reader,
      ExecModule=ExecModule, Convert=Convert, Downmix=Downmix)
mkmod("csdr.module", Module=Module)
mkmod("csdr.chain.drm", Drm=DrmSentinel)
for sub in ["analog", "digiham", "tetra", "hdradio", "m17", "freedv", "dablin", "selector", "clientaudio", "fft", "dummy"]:
    mkmod("csdr.chain." + sub, NFm=StubDummy, WFm=StubDummy, BCFm=StubDummy, Am=StubDummy,
          SAm=StubDummy, Ssb=StubDummy, Dmr=StubDummy, Dstar=StubDummy, Ysf=StubDummy,
          Nxdn=StubDummy, P25=StubDummy, Tetra=StubDummy, HdRadio=StubDummy, M17=StubDummy,
          FreeDV=StubDummy, RADE=StubDummy, Dablin=StubDummy, Empty=StubDummy, IqStream=StubDummy,
          Selector=StubDummy, SecondarySelector=StubDummy, ClientAudioChain=StubDummy,
          FftChain=StubDummy, DummyDemodulator=StubDummy)

class _SdrSourceEventClient:
    pass

mkmod("owrx.config", Config=FakeConfig)
mkmod("owrx.config.core", CoreConfig=FakeCoreConfig)
mkmod("owrx.source", SdrSourceEventClient=_SdrSourceEventClient, SdrSourceState=object, SdrClientClass=object)
mkmod("owrx.property", PropertyStack=PropObj, PropertyLayer=PropObj,
      PropertyValidator=object, PropertyDeleted=object, PropertyDeletion=object)
mkmod("owrx.property.validators", OrValidator=object, RegexValidator=object, BoolValidator=object)
mkmod("owrx.rigcontrol", RigControl=StubDummy)
mkmod("owrx.audio", ProfileSource=object)

from owrx.feature import FeatureCache, FeatureDetector
from owrx.modes import Modes
from owrx.dsp import DspManager
from csdr.chain.kcbs import Kcbs

FeatureCache.sharedInstance = None
fd = FeatureDetector()
mgr = object.__new__(DspManager)
mgr.props = {}

all_modes = {m.modulation: m for m in Modes.getModes()}
kcbs_mode = all_modes.get("kcbs")
drm_mode = all_modes.get("drm")
kcbs_chain = mgr._getDemodulator("kcbs")
drm_chain = mgr._getDemodulator("drm")

out = {
    "which_dream": shutil.which("dream"),
    "which_kcbs": shutil.which("kcbs-receiver"),
    "req_drm": list(fd.get_requirements("drm")),
    "req_kcbs": list(fd.get_requirements("kcbs")),
    "has_kcbs": bool(fd.has_kcbs()),
    "avail_kcbs": bool(fd.is_available("kcbs")),
    "mode_kcbs_avail": bool(kcbs_mode.is_available()) if kcbs_mode else None,
    "has_dream": bool(fd.has_dream()),
    "avail_drm": bool(fd.is_available("drm")),
    "mode_drm_avail": bool(drm_mode.is_available()) if drm_mode else None,
    "dsp_kcbs": None if kcbs_chain is None else type(kcbs_chain).__name__,
    "dsp_kcbs_is_kcbs": isinstance(kcbs_chain, Kcbs),
    "dsp_drm": None if drm_chain is None else type(drm_chain).__name__,
    "dsp_drm_is_sentinel": isinstance(drm_chain, DrmSentinel),
    "dsp_drm_is_kcbs": isinstance(drm_chain, Kcbs),
}
if hasattr(fd, "has_dream_2_2"):
    out["has_dream_2_2"] = bool(fd.has_dream_2_2())
if kcbs_chain is not None:
    kcbs_chain.stop()
print(json.dumps(out))
"""
    os.makedirs(scratch_dir, exist_ok=True)
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}
    res = subprocess.run(
        [sys.executable, "-I", "-B", "-c", script, patched_dir, flavor, scratch_dir],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"probe subprocess failed ({flavor}, rc={res.returncode}):\nSTDOUT:{res.stdout}\nSTDERR:{res.stderr}"
        )
    data = json.loads(res.stdout.strip())
    assert data["req_drm"] == ["dream"], data
    assert data["req_kcbs"] == ["kcbs"], data
    assert data["has_kcbs"] is expect_kcbs, data
    assert data["avail_kcbs"] is expect_kcbs, data
    assert data["mode_kcbs_avail"] is expect_kcbs, data
    assert data["has_dream"] is expect_dream, data
    assert data["avail_drm"] is expect_dream, data
    assert data["mode_drm_avail"] is expect_dream, data
    assert data["dsp_kcbs_is_kcbs"] is expect_kcbs, data
    assert data["dsp_drm_is_sentinel"] is True, data
    assert data["dsp_drm_is_kcbs"] is False, data
    if "has_dream_2_2" in data:
        assert data["has_dream_2_2"] is False, data
    return data


def _extract_exec_argv(chain):
    for w in getattr(chain, "workers", []):
        if hasattr(w, "cmd"):
            cmd = w.cmd
            if isinstance(cmd, str):
                return shlex.split(cmd)
            return list(cmd)
    raise AssertionError(f"No ExecModule cmd found in chain workers: {getattr(chain, 'workers', [])}")


def _extract_status_socket_arg(argv):
    for i, tok in enumerate(argv):
        if tok == "--status-socket" and i + 1 < len(argv):
            return argv[i + 1]
        if tok.startswith("--status-socket="):
            return tok.split("=", 1)[1]
    return None


def _run_receiver_stream(cmd_argv, iq_path: str, pace_for_ticks: bool = False):
    proc = subprocess.Popen(
        cmd_argv,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    out_chunks = []
    err_chunks = []

    def drain_out():
        while True:
            b = proc.stdout.read(65536)
            if not b:
                break
            out_chunks.append(b)

    def drain_err():
        while True:
            b = proc.stderr.read(4096)
            if not b:
                break
            err_chunks.append(b)

    t_out = threading.Thread(target=drain_out, daemon=True)
    t_err = threading.Thread(target=drain_err, daemon=True)
    t_out.start()
    t_err.start()

    try:
        with open(iq_path, "rb") as f:
            total = os.path.getsize(iq_path)
            if not pace_for_ticks:
                while True:
                    buf = f.read(65536)
                    if not buf:
                        break
                    proc.stdin.write(buf)
                proc.stdin.flush()
            else:
                # Feed in 4 phases with brief pauses so wall-clock 500 ms status ticks fire
                # both before and after FAC/SDC/MSC lock.
                pause_points = [total // 4, total // 2, (3 * total) // 4]
                pi = 0
                sent = 0
                while sent < total:
                    n = min(131072, total - sent)
                    buf = f.read(n)
                    if not buf:
                        break
                    proc.stdin.write(buf)
                    proc.stdin.flush()
                    sent += len(buf)
                    while pi < len(pause_points) and sent >= pause_points[pi]:
                        time.sleep(0.65)
                        pi += 1
                time.sleep(0.65)
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass

    rc = proc.wait(timeout=120)
    t_out.join(timeout=10)
    t_err.join(timeout=10)
    return rc, b"".join(out_chunks), b"".join(err_chunks).decode("utf-8", errors="replace")


def verify_owrx_plus_runtime(plus_patched: str, demod_bin: str, iq_path: str, work_dir: str):
    tmp_bin = make_clean_bin_dir(os.path.join(work_dir, "plus_rt_bin"), receiver_bin=demod_bin, with_dummy_dream=False)
    sock_cadence = os.path.join(work_dir, "cadence.sock")
    rt_scratch = os.path.join(work_dir, "plus_rt_scratch")
    os.makedirs(rt_scratch, exist_ok=True)

    # Test 1: real SocketMonitor cadence (~500 ms no-signal) + disconnect/reconnect on real kcbs-receiver
    import types
    saved_mods = {k: sys.modules.get(k) for k in ("owrx", "owrx.config", "owrx.config.core", "owrx.monitor")}
    sys_path_added = False
    if plus_patched not in sys.path:
        sys.path.insert(0, plus_patched)
        sys_path_added = True
    try:
        m_owrx = types.ModuleType("owrx")
        m_owrx.__path__ = [os.path.join(plus_patched, "owrx")]
        m_cfg = types.ModuleType("owrx.config")
        m_cfg.__path__ = []
        m_core = types.ModuleType("owrx.config.core")

        class _RtCoreConfig:
            def get_temporary_directory(self):
                return rt_scratch

        m_core.CoreConfig = _RtCoreConfig
        sys.modules["owrx"] = m_owrx
        sys.modules["owrx.config"] = m_cfg
        sys.modules["owrx.config.core"] = m_core
        from owrx.monitor import SocketMonitor
    finally:
        if sys_path_added and sys.path[0] == plus_patched:
            sys.path.pop(0)
        for k, v in saved_mods.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    monitor_events = []
    mon_lock = threading.Lock()

    def on_status(st):
        with mon_lock:
            monitor_events.append((time.monotonic(), st))

    mon = SocketMonitor(sock_cadence)
    mon.add_callback(on_status)
    mon.start()

    # Phase A: no-signal cadence on proc1
    base_cmd = [demod_bin, "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
                "-I", "-", "-O", "-", "--status-socket", sock_cadence]
    proc1 = subprocess.Popen(
        base_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    silence_chunk = b"\x00" * 4096
    t_start = time.monotonic()
    out1 = bytearray()

    def drain_proc1():
        while True:
            d = proc1.stdout.read(65536)
            if not d:
                break
            out1.extend(d)

    t_d1 = threading.Thread(target=drain_proc1, daemon=True)
    t_d1.start()

    while time.monotonic() - t_start < 2.2:
        proc1.stdin.write(silence_chunk)
        proc1.stdin.flush()
        time.sleep(0.05)

    with mon_lock:
        phase_a = list(monitor_events)
    assert len(phase_a) >= 2, f"Expected >=2 ~500ms no-signal events via SocketMonitor, got {len(phase_a)}"
    dts = [phase_a[i][0] - phase_a[i - 1][0] for i in range(1, len(phase_a))]
    assert all(0.25 <= dt <= 0.90 for dt in dts), f"No-signal cadence out of range: {dts}"
    for _, st in phase_a:
        assert st.get("kcbs", {}).get("schema") == "kcbs-status-1", st
        assert st.get("kcbs", {}).get("cadence") == "host-500ms", st
        assert st.get("status", {}).get("fac") == -1, st
        assert "mode" not in st, st
        assert "service_list" not in st, st

    # Close proc1 cleanly to trigger disconnect/reconnect handling in SocketMonitor
    proc1.stdin.close()
    rc1 = proc1.wait(timeout=10)
    t_d1.join(timeout=5)
    assert rc1 == 0, f"proc1 rc={rc1}"
    assert out1 == b"\x00" * len(out1) and len(out1) > 0
    time.sleep(0.35)

    # Phase B: reconnect SocketMonitor cleanly to fresh proc2 streaming real IQ
    with mon_lock:
        pre_reconn = len(monitor_events)
    rc2, out2, err2 = _run_receiver_stream(base_cmd, iq_path, pace_for_ticks=True)
    mon.stop()
    assert rc2 == 0, f"proc2 rc={rc2}, stderr={err2}"
    iq_bytes = os.path.getsize(iq_path)
    assert len(out2) == iq_bytes, f"Expected {iq_bytes} stereo bytes, got {len(out2)}"
    assert out2 == b"\x00" * iq_bytes, "Non-zero byte in kcbs-receiver stdout!"

    with mon_lock:
        phase_b = monitor_events[pre_reconn:]
    assert len(phase_b) >= 2, f"SocketMonitor did not reconnect / capture events on proc2: {len(phase_b)}"
    synced_b = [st for _, st in phase_b
                if st.get("status", {}).get("fac") == 0 and st.get("service_list")]
    assert len(synced_b) >= 1, f"Expected synced status with service_list after reconnect, got {phase_b}"
    svc_match = False
    for st in synced_b:
        ids = [str(s.get("id", "")).upper() for s in st.get("service_list", [])]
        kcbs_svc = st.get("kcbs", {}).get("service", {})
        if "A00002" in ids and kcbs_svc.get("id") == "A00002" and kcbs_svc.get("detected") == "signalling":
            svc_match = True
    assert svc_match, f"A00002 signalling missing in SocketMonitor status: {synced_b}"

    # Test 2: Real patched csdr.chain.kcbs.Kcbs chain + MetaWriter + MetaPanel.js in Node.js
    # Run inside a helper subprocess with clean sys.path and mocked pycsdr capturing ExecModule command and meta_writer output.
    capture_json = os.path.join(work_dir, "owrx_plus_meta_capture.json")
    helper = r"""
import json
import os
import pickle
import shlex
import subprocess
import sys
import threading
import time
import types
from enum import Enum

plus_patched, demod_bin, iq_path, capture_json, rt_scratch = sys.argv[1:6]
sys.path.insert(0, plus_patched)

def mkmod(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m

class FakeCoreConfig:
    def get_temporary_directory(self):
        return rt_scratch

class Format(Enum):
    CHAR = "char"
    SHORT = "short"
    FLOAT = "float"
    COMPLEX_SHORT = "cs16"
    COMPLEX_FLOAT = "cf32"

class Writer:
    pass

class CapturingMetaWriter(Writer):
    def __init__(self):
        self.messages = []
        self.lock = threading.Lock()
    def write(self, data):
        obj = pickle.loads(data)
        with self.lock:
            self.messages.append(obj)

class Buffer:
    def __init__(self, fmt=None):
        self.fmt = fmt
    def getFormat(self):
        return self.fmt
    def getReader(self):
        return object()

class Module:
    def __init__(self):
        self.reader = None
        self.writer = None
    def setReader(self, r):
        self.reader = r
    def setWriter(self, w):
        self.writer = w
    def stop(self):
        pass

class ExecModule(Module):
    def __init__(self, fmt_in, fmt_out, cmd, *a, **kw):
        super().__init__()
        self.fmt_in = fmt_in
        self.fmt_out = fmt_out
        self.cmd = cmd
    def getOutputFormat(self):
        return self.fmt_out

class Convert(Module):
    def __init__(self, fmt_in, fmt_out, *a, **kw):
        super().__init__()
        self.fmt_in = fmt_in
        self.fmt_out = fmt_out
    def getOutputFormat(self):
        return self.fmt_out

mkmod("owrx", __path__=[os.path.join(plus_patched, "owrx")])
mkmod("owrx.config", __path__=[], Config=object)
mkmod("owrx.config.core", CoreConfig=FakeCoreConfig)
mkmod("pycsdr")
mkmod("pycsdr.types", Format=Format)
mkmod("pycsdr.modules", Buffer=Buffer, Writer=Writer, ExecModule=ExecModule, Convert=Convert)
mkmod("csdr.module", Module=Module)

from csdr.chain.kcbs import Kcbs

chain = Kcbs()
mw = CapturingMetaWriter()
chain.setMetaWriter(mw)

# Extract command and verify --status-socket is present
exec_workers = [w for w in chain.workers if isinstance(w, ExecModule)]
assert len(exec_workers) == 1, f"Expected 1 ExecModule, got {exec_workers}"
raw_cmd = exec_workers[0].cmd
argv = shlex.split(raw_cmd) if isinstance(raw_cmd, str) else list(raw_cmd)
assert argv[0] == "kcbs-receiver" or os.path.basename(argv[0]) == "kcbs-receiver", argv
sock_path = None
for i, tok in enumerate(argv):
    if tok == "--status-socket" and i + 1 < len(argv):
        sock_path = argv[i + 1]
    elif tok.startswith("--status-socket="):
        sock_path = tok.split("=", 1)[1]
assert sock_path, f"OpenWebRX+ Kcbs chain missing --status-socket: {argv}"

# Use exact binary resolved from PATH cleanly + real socket path created by Kcbs's SocketMonitor!
run_argv = [demod_bin] + argv[1:]
proc = subprocess.Popen(run_argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
out_bytes = []
err_bytes = []
def rd_out():
    while True:
        c = proc.stdout.read(65536)
        if not c: break
        out_bytes.append(c)
def rd_err():
    while True:
        c = proc.stderr.read(4096)
        if not c: break
        err_bytes.append(c)
to = threading.Thread(target=rd_out, daemon=True)
te = threading.Thread(target=rd_err, daemon=True)
to.start()
te.start()

# Feed brief silence first (1.4 s) so SocketMonitor connects cleanly and captures no-signal metadata too,
# then paced iq_194943.raw
for _ in range(28):
    proc.stdin.write(b"\x00" * 4096)
    proc.stdin.flush()
    time.sleep(0.05)

total = os.path.getsize(iq_path)
with open(iq_path, "rb") as f:
    pause_points = [total // 4, total // 2, (3 * total) // 4]
    pi = 0
    sent = 0
    while sent < total:
        c = f.read(min(131072, total - sent))
        if not c: break
        proc.stdin.write(c)
        proc.stdin.flush()
        sent += len(c)
        while pi < len(pause_points) and sent >= pause_points[pi]:
            time.sleep(0.65)
            pi += 1
time.sleep(0.65)
proc.stdin.close()
rc = proc.wait(timeout=120)
to.join(timeout=10)
te.join(timeout=10)
chain.stop()

stdout_data = b"".join(out_bytes)
expected_len = total + 28 * 4096
assert rc == 0, f"rc={rc} stderr={b''.join(err_bytes)}"
assert len(stdout_data) == expected_len, f"{len(stdout_data)} != {expected_len}"
assert stdout_data == b"\x00" * expected_len

with mw.lock:
    msgs = list(mw.messages)
assert len(msgs) >= 3, f"Expected >=3 mapped metadata messages, got {len(msgs)}"

with open(capture_json, "w", encoding="utf-8") as f:
    json.dump({"argv": argv, "messages": msgs}, f, ensure_ascii=False, indent=2)
"""
    res = subprocess.run(
        [sys.executable, "-I", "-B", "-c", helper, plus_patched, demod_bin, iq_path, capture_json, rt_scratch],
        env={"PATH": f"{tmp_bin}:/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"owrx-plus runtime helper failed: {res.stdout}\n{res.stderr}")

    with open(capture_json, "r", encoding="utf-8") as f:
        cap = json.load(f)
    msgs = cap["messages"]
    for m in msgs:
        assert m.get("mode") == "KCBS", m
        assert m.get("kcbs", {}).get("schema") == "kcbs-status-1", m
    synced_msgs = [m for m in msgs if m.get("status", {}).get("fac") == 0 and m.get("service_list")]
    assert len(synced_msgs) >= 1, f"No synced OpenWebRX+ metadata messages mapped: {msgs}"
    last_synced = synced_msgs[-1]
    assert isinstance(last_synced.get("drm_mode"), dict), last_synced
    assert last_synced["drm_mode"]["robustness"] == 1, last_synced
    assert last_synced["drm_mode"]["bandwidth"] == 3, last_synced
    assert last_synced["drm_mode"]["interleaver"] == 0, last_synced
    assert any(s == {"id": "A00002", "label": "조선중앙제2라지오방송", "is_audio": False}
               for s in last_synced.get("service_list", [])), last_synced

    # Test 3: Run REAL patched htdocs/lib/MetaPanel.js under Node.js!
    metapanel_js = os.path.join(plus_patched, "htdocs", "lib", "MetaPanel.js")
    node_script = r"""
const fs = require("fs");
const vm = require("vm");

const metaJsPath = process.argv[1];
const capPath = process.argv[2];

function makeMockNode(selector) {
    const node = {
        selector: selector || "",
        _classes: new Set(),
        _text: "",
        _html: "",
        _data: {},
        _props: { id: "openwebrx-panel-metadata-kcbs" },
        _attrs: {},
        _children: {},
        find(sel) {
            if (!node._children[sel]) {
                node._children[sel] = makeMockNode(sel);
            }
            return node._children[sel];
        },
        addClass(c) {
            if (typeof c === "string") {
                c.split(/\s+/).filter(Boolean).forEach(x => node._classes.add(x));
            }
            return node;
        },
        removeClass(c) {
            if (typeof c === "string") {
                c.split(/\s+/).filter(Boolean).forEach(x => node._classes.delete(x));
            }
            return node;
        },
        toggleClass(c, state) {
            if (state) node.addClass(c); else node.removeClass(c);
            return node;
        },
        hasClass(c) {
            return node._classes.has(c);
        },
        text(v) {
            if (arguments.length === 0) return node._text;
            node._text = v === undefined || v === null ? "" : String(v);
            return node;
        },
        html(v) {
            if (arguments.length === 0) return node._html;
            node._html = v === undefined || v === null ? "" : String(v);
            return node;
        },
        empty() {
            node._text = "";
            node._html = "";
            return node;
        },
        prop(k, v) {
            if (arguments.length === 1) return node._props[k];
            node._props[k] = v;
            return node;
        },
        attr(k, v) {
            if (arguments.length === 1) return node._attrs[k];
            node._attrs[k] = v === undefined ? "" : String(v);
            return node;
        },
        data(k, v) {
            if (arguments.length === 1) return node._data[k];
            node._data[k] = v;
            return node;
        },
        css() { return node; },
        show() { return node; },
        hide() { return node; },
        append(child) {
            if (typeof child === "string") node._html += child;
            return node;
        },
        map(fn) { return [fn.call(node)]; },
    };
    return node;
}

const $root = makeMockNode("#openwebrx-panel-metadata-kcbs");
function $(arg) {
    if (arg && typeof arg === "object" && arg.find) return arg;
    return makeMockNode(String(arg || ""));
}
$.fn = {};

const code = fs.readFileSync(metaJsPath, "utf8");
const sandbox = {
    $,
    jQuery: $,
    console,
    encodeURIComponent,
    decodeURIComponent,
    parseInt,
    parseFloat,
    String,
    Number,
    Array,
    Object,
    Math,
    Date,
    RegExp,
    JSON,
    Boolean,
    Set,
    Map,
    isNaN,
    window: {},
    document: {},
};
vm.createContext(sandbox);
vm.runInContext(code, sandbox, { filename: metaJsPath });

const DrmMetaPanel = sandbox.DrmMetaPanel;
if (typeof DrmMetaPanel !== "function") {
    throw new Error("DrmMetaPanel constructor not found");
}
const panel = new DrmMetaPanel($root);
if (!Array.isArray(panel.modes) || !panel.modes.includes("KCBS") || !panel.modes.includes("DRM")) {
    throw new Error("Expected panel.modes to include both DRM and KCBS, got " + JSON.stringify(panel.modes));
}

const cap = JSON.parse(fs.readFileSync(capPath, "utf8"));
let supportedCount = 0;
let syncedRendered = false;
function collectTextAndClasses(n) {
    let parts = [n._text || "", n._html || "", ...Array.from(n._classes)];
    for (const k of Object.keys(n._children)) {
        parts.push(k + ":" + collectTextAndClasses(n._children[k]));
    }
    return parts.join(" | ");
}

for (const msg of cap.messages) {
    if (panel.isSupported(msg)) {
        supportedCount++;
    }
    panel.update(msg);
    if (msg.status && msg.status.fac === 0 && Array.isArray(msg.service_list) && msg.service_list.length > 0) {
        const dump = collectTextAndClasses($root);
        if (dump.includes("0xA00002") || dump.includes("조선중앙제2라지오방송")) {
            syncedRendered = true;
        }
    }
}

// Re-run latest synced message to verify rendered DOM content in detail
const syncedList = cap.messages.filter(m => m.status && m.status.fac === 0 && Array.isArray(m.service_list) && m.service_list.length > 0);
const targetMsg = syncedList[syncedList.length - 1];
panel.update(targetMsg);
const finalDump = collectTextAndClasses($root);
const childClasses = sel => ($root._children[sel] ? Array.from($root._children[sel]._classes).sort() : []);

const checks = {
    modes: panel.modes,
    msg_count: cap.messages.length,
    supported_count: supportedCount,
    synced_rendered: syncedRendered,
    has_service_label: finalDump.includes("조선중앙제2라지오방송"),
    has_mode_b: /\bB\b/.test($root._children[".drm-mode"] ? $root._children[".drm-mode"]._text : ""),
    has_bw_10: /10\s*kHz/.test($root._children[".drm-bandwidth"] ? $root._children[".drm-bandwidth"]._text : ""),
    has_16qam: /16-QAM/.test(($root._children[".drm-sdc-qam"] ? $root._children[".drm-sdc-qam"]._text : "") + "|" + ($root._children[".drm-msc-qam"] ? $root._children[".drm-msc-qam"]._text : "")),
    has_short: /Short/.test($root._children[".drm-interleave"] ? $root._children[".drm-interleave"]._text : ""),
    has_0xa00002: finalDump.includes("0xA00002"),
    has_data_type: finalDump.includes("Data"),
    indicator_classes: {
        fac: childClasses(".drm-fac"),
        sdc: childClasses(".drm-sdc"),
        msc: childClasses(".drm-msc"),
    },
    target_msg: targetMsg,
    dom_snapshot: finalDump,
};
console.log(JSON.stringify(checks, null, 2));
"""
    node_res = subprocess.run(
        ["node", "-e", node_script, metapanel_js, capture_json],
        capture_output=True,
        text=True,
        check=False,
    )
    if node_res.returncode != 0:
        raise RuntimeError(f"Node MetaPanel.js failed:\nSTDOUT:{node_res.stdout}\nSTDERR:{node_res.stderr}")
    ui = json.loads(node_res.stdout)
    assert ui["supported_count"] == ui["msg_count"], ui
    assert ui["synced_rendered"], ui
    assert ui["has_service_label"], ui
    assert ui["has_0xa00002"], ui
    assert ui["has_data_type"], ui
    assert ui["has_mode_b"], ui
    assert ui["has_bw_10"], ui
    assert ui["has_16qam"], ui
    assert ui["has_short"], ui
    return {
        "cadence_intervals_s": [round(x, 3) for x in dts],
        "reconnect_events": len(phase_b),
        "meta_messages": len(msgs),
        "ui_modes": ui["modes"],
        "ui_checks": {k: ui[k] for k in ("has_service_label", "has_0xa00002", "has_data_type", "has_mode_b", "has_bw_10", "has_16qam", "has_short")},
        "indicator_classes": ui["indicator_classes"],
    }


def verify_owrx_orig_runtime(orig_patched: str, demod_bin: str, iq_path: str, work_dir: str):
    tmp_bin = make_clean_bin_dir(os.path.join(work_dir, "orig_rt_bin"), receiver_bin=demod_bin, with_dummy_dream=False)
    out_json = os.path.join(work_dir, "orig_chain.json")
    helper = r"""
import json
import os
import shlex
import sys
import types
from enum import Enum

orig_patched, out_json = sys.argv[1:3]
sys.path.insert(0, orig_patched)

def mkmod(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m

class Format(Enum):
    CHAR = "char"
    SHORT = "short"
    FLOAT = "float"
    COMPLEX_SHORT = "cs16"
    COMPLEX_FLOAT = "cf32"

class Buffer:
    def __init__(self, fmt=None):
        self.fmt = fmt
    def getFormat(self):
        return self.fmt
    def getReader(self):
        return object()

class Module:
    def __init__(self):
        self.reader = None
        self.writer = None
    def setReader(self, r):
        self.reader = r
    def setWriter(self, w):
        self.writer = w
    def stop(self):
        pass

class ExecModule(Module):
    def __init__(self, fmt_in, fmt_out, cmd, *a, **kw):
        super().__init__()
        self.fmt_in = fmt_in
        self.fmt_out = fmt_out
        self.cmd = cmd
    def getOutputFormat(self):
        return self.fmt_out

class Convert(Module):
    def __init__(self, fmt_in, fmt_out, *a, **kw):
        super().__init__()
        self.fmt_in = fmt_in
        self.fmt_out = fmt_out
    def getOutputFormat(self):
        return self.fmt_out

class Downmix(Module):
    def __init__(self, fmt=None, *a, **kw):
        super().__init__()
        self.fmt = fmt
    def getOutputFormat(self):
        return self.fmt or Format.SHORT

mkmod("pycsdr")
mkmod("pycsdr.types", Format=Format)
mkmod("pycsdr.modules", Buffer=Buffer, Writer=object, ExecModule=ExecModule, Convert=Convert, Downmix=Downmix)
mkmod("csdr.module", Module=Module)

from csdr.chain.kcbs import Kcbs
from csdr.chain.demodulator import FixedAudioRateChain, FixedIfSampleRateChain

chain = Kcbs()
workers = []
argv = None
for w in chain.workers:
    desc = {"class": type(w).__name__}
    if isinstance(w, ExecModule):
        desc["fmt_in"] = str(w.fmt_in)
        desc["fmt_out"] = str(w.fmt_out)
        argv = shlex.split(w.cmd) if isinstance(w.cmd, str) else list(w.cmd)
        desc["argv"] = argv
    elif hasattr(w, "fmt_in"):
        desc["fmt_in"] = str(w.fmt_in)
        desc["fmt_out"] = str(w.fmt_out)
    elif hasattr(w, "fmt"):
        desc["fmt"] = str(w.fmt)
    workers.append(desc)

res = {
    "argv": argv,
    "if_rate": chain.getFixedIfSampleRate() if isinstance(chain, FixedIfSampleRateChain) else None,
    "audio_rate": chain.getFixedAudioRate() if isinstance(chain, FixedAudioRateChain) else None,
    "workers": workers,
}
chain.stop()
with open(out_json, "w", encoding="utf-8") as f:
    json.dump(res, f, indent=2)
"""
    res = subprocess.run(
        [sys.executable, "-I", "-B", "-c", helper, orig_patched, out_json],
        env={"PATH": f"{tmp_bin}:/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"orig helper failed: {res.stdout}\n{res.stderr}")
    with open(out_json, "r", encoding="utf-8") as f:
        info = json.load(f)
    argv = info["argv"]
    assert argv is not None and os.path.basename(argv[0]) == "kcbs-receiver", info
    assert "--status-socket" not in " ".join(argv), f"Unexpected --status-socket in orig argv: {argv}"
    assert info["if_rate"] == 48000 and info["audio_rate"] == 48000, info

    # Run real kcbs-receiver in empty temp dir and verify zero socket created & stereo->mono downmix exact zero samples
    run_cwd = os.path.join(work_dir, "orig_run_cwd")
    os.makedirs(run_cwd, exist_ok=True)
    run_cmd = [demod_bin] + argv[1:]
    proc = subprocess.run(
        run_cmd,
        cwd=run_cwd,
        input=open(iq_path, "rb").read(),
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, f"orig kcbs-receiver failed ({proc.returncode}): {proc.stderr}"
    assert os.listdir(run_cwd) == [], f"Unexpected files/sockets created: {os.listdir(run_cwd)}"
    assert len(proc.stdout) == os.path.getsize(iq_path)
    mono_samples = [((l + r) // 2) for l, r in struct.iter_unpack("<hh", proc.stdout)]
    expected_pairs = os.path.getsize(iq_path) // 4
    assert len(mono_samples) == expected_pairs, f"{len(mono_samples)} != {expected_pairs}"
    assert all(s == 0 for s in mono_samples), "Non-zero mono downmix sample!"
    return {
        "argv": argv,
        "workers": info["workers"],
        "mono_samples": len(mono_samples),
        "non_zero_samples": 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify patched OpenWebRX+ and OpenWebRX integrations offline.")
    ap.add_argument("--plus-dir", required=True)
    ap.add_argument("--orig-dir", required=True)
    ap.add_argument("--nodemod-bin", required=True)
    ap.add_argument("--demod-bin", required=True)
    ap.add_argument("--iq", required=True)
    args = ap.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    plus_overlay = os.path.join(repo_root, "upstream", "adapters", "openwebrx-plus", "overlay.py")
    orig_overlay = os.path.join(repo_root, "upstream", "adapters", "openwebrx", "overlay.py")

    with tempfile.TemporaryDirectory(prefix="kcbs-owrx-check-") as td:
        plus_patched = os.path.join(td, "owrx-plus-patched")
        orig_patched = os.path.join(td, "owrx-orig-patched")
        copy_patched_tree(args.plus_dir, plus_overlay, plus_patched)
        copy_patched_tree(args.orig_dir, orig_overlay, orig_patched)
        print("PASS patched OpenWebRX+ and OpenWebRX trees via overlay.py")

        # Selection matrix
        for flavor, patched in [("plus", plus_patched), ("orig", orig_patched)]:
            b_nodemod_nodream = make_clean_bin_dir(os.path.join(td, f"{flavor}_b1"), args.nodemod_bin, False)
            run_probe_subprocess(patched, b_nodemod_nodream, flavor, os.path.join(td, f"{flavor}_s1"),
                                 expect_kcbs=False, expect_dream=False)

            b_nodemod_dream = make_clean_bin_dir(os.path.join(td, f"{flavor}_b2"), args.nodemod_bin, True)
            run_probe_subprocess(patched, b_nodemod_dream, flavor, os.path.join(td, f"{flavor}_s2"),
                                 expect_kcbs=False, expect_dream=True)

            b_demod_nodream = make_clean_bin_dir(os.path.join(td, f"{flavor}_b3"), args.demod_bin, False)
            r3 = run_probe_subprocess(patched, b_demod_nodream, flavor, os.path.join(td, f"{flavor}_s3"),
                                      expect_kcbs=True, expect_dream=False)
            assert r3["which_dream"] is None, r3

            b_demod_dream = make_clean_bin_dir(os.path.join(td, f"{flavor}_b4"), args.demod_bin, True)
            run_probe_subprocess(patched, b_demod_dream, flavor, os.path.join(td, f"{flavor}_s4"),
                                 expect_kcbs=True, expect_dream=True)
            print(f"PASS {flavor} feature/mode/DspManager selection (demod:no rejected; demod:yes selects Kcbs; drm keeps Dream)")

        plus_rt = verify_owrx_plus_runtime(plus_patched, args.demod_bin, args.iq, td)
        print(
            "PASS owrx-plus runtime (real kcbs-receiver + SocketMonitor + MetaPanel.js): "
            f"cadence={plus_rt['cadence_intervals_s']} reconnect_events={plus_rt['reconnect_events']} "
            f"meta_msgs={plus_rt['meta_messages']} ui={plus_rt['ui_checks']} "
            f"indicators={plus_rt['indicator_classes']}"
        )

        orig_rt = verify_owrx_orig_runtime(orig_patched, args.demod_bin, args.iq, td)
        print(
            "PASS owrx-orig runtime (real kcbs-receiver without --status-socket + 48 kHz mono downmix): "
            f"mono_samples={orig_rt['mono_samples']} non_zero={orig_rt['non_zero_samples']}"
        )

        print("NOTE Scope: kcbs-receiver process, 48 kHz CS16 I/Q, OpenWebRX+ SocketMonitor, and Node MetaPanel.js are real; pycsdr workers (ExecModule/Convert/Downmix/Buffer) and SDR front-end config/properties are stubbed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
