# SPDX-License-Identifier: AGPL-3.0-only
"""Offline check with the pinned host interfaces and simulated DSP workers."""

import argparse
import ast
from hashlib import sha256
import importlib.util
import json
import logging
import os
from pathlib import Path
import pickle
from queue import Queue
import socket
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
from typing import Optional, Union
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from overlay import INSERTIONS, overlay


INTERFACES = {
    "owrx/monitor.py": "2846a37a8241ccd092f148bfec6f9ec72d281eebb500e7bf32577c6d53a56882",
    "csdr/chain/demodulator.py": "4dbcfef957ea04c45d72ee96c1d1f2d9947e5ca88cef9e9cc83020548edede7d",
    "csdr/chain/__init__.py": "c488285d6e7f8914131b489ab40a9069fe217670777ed8d882f17dce0c610438",
}


def require(case, got, expected):
    if got != expected:
        raise AssertionError(f"{case}: expected {expected!r}, got {got!r}")


def module(name, **attrs):
    item = ModuleType(name)
    vars(item).update(attrs)
    sys.modules[name] = item


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    item = importlib.util.module_from_spec(spec)
    sys.modules[name] = item
    spec.loader.exec_module(item)
    return item


class Worker:
    def __init__(self, source=None, sink=None, cmd=None):
        self.source, self.sink, self.cmd = source, sink, cmd
        self.stopped = False

    def getOutputFormat(self):
        return self.sink

    def setReader(self, reader):
        self.reader = reader

    def setWriter(self, writer):
        self.writer = writer

    def stop(self):
        self.stopped = True


def interfaces(host, tree, scratch):
    for relative, digest in INTERFACES.items():
        require(relative, sha256((host / relative).read_bytes()).hexdigest(), digest)
    for relative, (_, changes) in INSERTIONS.items():
        patched = (tree / relative).read_bytes()
        if relative.endswith(".py"):
            compile(patched, relative, "exec")
        for addition in changes.values():
            require(relative, patched.count(addition.encode()), 1)
            patched = patched.replace(addition.encode(), b"")
        require(relative, patched == (host / relative).read_bytes(), True)

    for package in ("owrx", "csdr", "pycsdr", "distutils"):
        module(package)
    module("distutils.version", LooseVersion=object, StrictVersion=object)
    module("owrx.config", Config=object)
    module("owrx.config.core", CoreConfig=lambda: SimpleNamespace(get_temporary_directory=lambda: str(scratch)))
    module("owrx.audio", ProfileSource=object)
    module("csdr.module", Module=Worker)
    module("pycsdr.modules", Convert=Worker, ExecModule=Worker, Writer=object,
           Buffer=lambda fmt: SimpleNamespace(getReader=lambda: fmt))
    module("pycsdr.types", Format=SimpleNamespace(COMPLEX_SHORT="CS16", COMPLEX_FLOAT="CF32"))
    load("csdr.chain", host / "csdr/chain/__init__.py")
    demod = load("csdr.chain.demodulator", host / "csdr/chain/demodulator.py")
    load("owrx.monitor", host / "owrx/monitor.py")
    probe = load("owrx.kcbs_probe", tree / "owrx/kcbs_probe.py")
    feature = load("owrx.feature", tree / "owrx/feature.py")
    modes = load("owrx.modes", tree / "owrx/modes.py")
    load("csdr.chain.kcbs", tree / "csdr/chain/kcbs.py")

    # Run only the factory method. The full DSP manager requires a radio.
    dsp = ast.parse((tree / "owrx/dsp.py").read_bytes())
    manager = next(node for node in dsp.body if isinstance(node, ast.ClassDef) and node.name == "DspManager")
    factory = next(node for node in manager.body if isinstance(node, ast.FunctionDef)
                   and node.name == "_getDemodulator")
    scope = dict(Union=Union, Optional=Optional, BaseDemodulatorChain=demod.BaseDemodulatorChain)
    exec(compile(ast.Module(body=[factory], type_ignores=[]), "owrx/dsp.py", "exec"), scope)
    module("csdr.chain.drm", Drm=lambda: "stock")
    items = {mode.modulation: mode for mode in modes.Modes.getModes() if mode.modulation in ("drm", "kcbs")}
    return feature, items, scope["_getDemodulator"], demod, probe


def status_roundtrip(chain):
    reports = Queue()
    chain.setMetaWriter(SimpleNamespace(write=reports.put))
    cmd = chain.workers[-1].cmd
    require("W06.command", cmd[:-1], ["kcbs-receiver", "-c", "6", "--sigsrate", "48000",
                                     "--audsrate", "48000", "-I", "-", "-O", "-", "--status-socket"])
    logging.getLogger("owrx.monitor").disabled = True  # malformed input is deliberate
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(cmd[-1])
        server.listen()
        server.settimeout(6)
        for sid in ("A00002", "123456"):
            with server.accept()[0] as peer:
                message = {
                    "mode": {"robustness": 1}, "status": {"msc": 0},
                    "signal": {"snr_db": 10, "if_level_db": 0}, "media": {},
                    "service_list": [{"id": sid, "label": "Test <1>", "is_audio": False}],
                    "kcbs": {"schema": "kcbs-status-1", "cadence": "host-500ms",
                             "service": {"id": sid, "detected": "signalling"}},
                }
                line = json.dumps(message).encode() + b"\n"
                peer.sendall(b"malformed\n[]\n{}\n" + line[:13])
                peer.sendall(line[13:] + b'{"partial":')
                out = pickle.loads(reports.get(timeout=4))
                require("W07.panel", (out["mode"], out["drm_mode"]), ("KCBS", message["mode"]))
                require("W07.label", out["service_list"][0]["label"], "Test &lt;1&gt;")
                require("W07.report", out["kcbs"], message["kcbs"])
    require("W07.extra", reports.empty(), True)


def run(host, receiver, scratch):
    tree = scratch / "overlay"
    overlay(host, tree)
    feature, modes, factory, demod, probe = interfaces(host, tree, scratch)
    require("W01.drm", modes["drm"].requirements, ["drm"])
    require("W01.dream", feature.FeatureDetector().get_requirements("drm"), ["dream"])
    require("W01.factory", factory(None, "drm"), "stock")
    require("W01.mode", modes["kcbs"].requirements, ["kcbs"])
    print("W01 PASS original files preserved apart from insertions, DRM still selects Dream")

    require("W02.name", receiver.name, "kcbs-receiver")
    version = subprocess.check_output([receiver, "--version"], timeout=3).splitlines()[0]
    require("W02.demod", version.endswith(b"; keys: no; evs: no; demod: no"), True)
    with mock.patch.dict(os.environ, PATH=str(receiver.parent)):
        require("W02.unavailable", modes["kcbs"].is_available(), False)
        require("W02.factory", factory(None, "kcbs"), None)
    print("W02 PASS keys-disabled receiver reports demod: no and cannot start")

    yes = b"kcbs-receiver 1.0.0; keys: no; evs: no; demod: yes\n"
    for i, bad in enumerate([b"", yes[1:], yes.rstrip() + b"!", b"noise\n" + yes,
                             yes.replace(b"no;", b"bad;"), yes.replace(b"yes", b"no") + yes]):
        with mock.patch.object(subprocess, "run", return_value=SimpleNamespace(stdout=bad)):
            require(f"W03.{i}", probe.available(), False)
    for error in (FileNotFoundError(), subprocess.TimeoutExpired("test", 3),
                  subprocess.CalledProcessError(2, "test")):
        with mock.patch.object(subprocess, "run", side_effect=error):
            require("W04." + type(error).__name__, probe.available(), False)
    print("W03-W04 PASS malformed version, missing program, timeout and error exit")

    feature.FeatureCache.sharedInstance = None
    with mock.patch.object(subprocess, "run", return_value=SimpleNamespace(stdout=yes)) as simulated:
        require("W05.available", modes["kcbs"].is_available(), True)
        chain = factory(None, "kcbs")
        require("W05.probe", simulated.call_args.args[0], ["kcbs-receiver", "--version"])
    try:
        require("W05.stereo", isinstance(chain, demod.HdStereo), True)
        require("W05.rates", (chain.getFixedAudioRate(), chain.getFixedIfSampleRate()), (48000, 48000))
        require("W05.workers", [(w.source, w.sink) for w in chain.workers],
                [("CF32", "CS16"), ("CS16", "CS16")])
        status_roundtrip(chain)
    finally:
        chain.stop()
    require("W08.stop", all(worker.stopped for worker in chain.workers), True)
    print("W05-W08 PASS simulated process, stereo format, local status reconnect and stop")
    print("Synthetic service IDs A00002, 123456. Text checksum not run. Frames sent to audio decoder 0.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("receiver", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="/tmp") as work:
        run(args.host, args.receiver.absolute(), Path(work))
