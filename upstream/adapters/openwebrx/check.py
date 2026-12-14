# SPDX-License-Identifier: AGPL-3.0-only
"""Offline check with the pinned host interfaces and simulated DSP workers."""

import argparse
import ast
from hashlib import sha256
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
from typing import Optional, Union
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from overlay import INSERTIONS, overlay


INTERFACES = {
    "csdr/chain/demodulator.py": "5bc27908bcb6a8f3bff0add567bac16e868c19d639fbe0a34a55898480269328",
    "csdr/chain/__init__.py": "e437e4edf149cddcb2dfc6830e298c85333a52b056bcc57c62e4601c9a65d6dc",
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
           Downmix=lambda fmt: Worker(fmt, fmt, "downmix"),
           Buffer=lambda fmt: SimpleNamespace(getReader=lambda: fmt))
    module("pycsdr.types", Format=SimpleNamespace(COMPLEX_SHORT="CS16", COMPLEX_FLOAT="CF32", SHORT="S16"))
    load("csdr.chain", host / "csdr/chain/__init__.py")
    demod = load("csdr.chain.demodulator", host / "csdr/chain/demodulator.py")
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


def run(host, receiver, scratch):
    tree = scratch / "overlay"
    overlay(host, tree)
    feature, modes, factory, demod, probe = interfaces(host, tree, scratch)
    require("O01.drm", modes["drm"].requirements, ["drm"])
    require("O01.dream", feature.FeatureDetector().get_requirements("drm"), ["dream"])
    require("O01.factory", factory(None, "drm"), "stock")
    require("O01.mode", modes["kcbs"].requirements, ["kcbs"])
    print("O01 PASS original files preserved apart from insertions, DRM still selects Dream")

    require("O02.name", receiver.name, "kcbs-receiver")
    version = subprocess.check_output([receiver, "--version"], timeout=3).splitlines()[0]
    require("O02.demod", version.endswith(b"; keys: no; evs: no; demod: no"), True)
    with mock.patch.dict(os.environ, PATH=str(receiver.parent)):
        require("O02.unavailable", modes["kcbs"].is_available(), False)
        require("O02.factory", factory(None, "kcbs"), None)
    print("O02 PASS keys-disabled receiver reports demod: no and cannot start")

    yes = b"kcbs-receiver 1.0.0; keys: no; evs: no; demod: yes\n"
    for i, bad in enumerate([b"", yes[1:], yes.rstrip() + b"!", b"noise\n" + yes,
                             yes.replace(b"no;", b"bad;"), yes.replace(b"yes", b"no") + yes]):
        with mock.patch.object(subprocess, "run", return_value=SimpleNamespace(stdout=bad)):
            require(f"O03.{i}", probe.available(), False)
    for error in (FileNotFoundError(), subprocess.TimeoutExpired("test", 3),
                  subprocess.CalledProcessError(2, "test")):
        with mock.patch.object(subprocess, "run", side_effect=error):
            require("O04." + type(error).__name__, probe.available(), False)
    print("O03-O04 PASS malformed version, missing program, timeout and error exit")

    feature.FeatureCache.sharedInstance = None
    with mock.patch.object(subprocess, "run", return_value=SimpleNamespace(stdout=yes)) as simulated:
        require("O05.available", modes["kcbs"].is_available(), True)
        chain = factory(None, "kcbs")
        require("O05.probe", simulated.call_args.args[0], ["kcbs-receiver", "--version"])
    try:
        require("O05.audio", isinstance(chain, demod.HdAudio), True)
        require("O05.rates", (chain.getFixedAudioRate(), chain.getFixedIfSampleRate()), (48000, 48000))
        require("O05.workers", [(w.source, w.sink) for w in chain.workers],
                [("CF32", "CS16"), ("CS16", "S16"), ("S16", "S16")])
        require("O06.command", chain.workers[1].cmd, [
            "kcbs-receiver", "-c", "6", "--sigsrate", "48000", "--audsrate", "48000",
            "-I", "-", "-O", "-",
        ])
        require("O07.downmix", chain.workers[2].cmd, "downmix")
    finally:
        chain.stop()
    require("O08.stop", all(worker.stopped for worker in chain.workers), True)
    print("O05-O08 PASS simulated process, interleaved shorts to mono worker and stop")
    print("Service ID unavailable. Text checksum not run. Frames sent to audio decoder 0.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("receiver", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="/tmp") as work:
        run(args.host, args.receiver.absolute(), Path(work))
