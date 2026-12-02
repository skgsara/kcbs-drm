"""Reproduce both full November 27 estimates in one clean, single-IQ distribution."""
import argparse
from importlib import metadata
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
spec = spec_from_file_location("programme_staging", HERE.parent / "estimated-music/standalone.py")
staging = module_from_spec(spec)
spec.loader.exec_module(staging)
GRAPH = "models/kcbs-korean-acoustic-layer9.onnx"
GRAPH_SHA = "b77283eca0d6c0239bcc66bc121b75fb19c7717ed16cc636fbcca18935ee3a63"
WAV = {"speech": "90ef8833869dcd2cca90d3d1b1a09b18d7b3793837f61db8120d05d9bbcb15b4",
       "music": "3f749fa5ba862a87879a0afc99fd140ebd2f7c24cf263d438700e4d35b81c7f9"}
PACKAGES = {"onnxruntime": ("1.23.2", "onnxruntime"), "onnx": ("1.18.0", "onnx"), "protobuf": ("5.29.5", "google")}
SIGNALS = {".wav", ".flac", ".pcm", ".mp3", ".ogg", ".cs8", ".cf32", ".g192"}
GUARD = """import os, sys
root = os.environ["KCBS_EXCLUDED_CHECKOUT"]
def guard(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        path = os.path.realpath(os.fsdecode(args[0]))
        if path == root or path.startswith(root + os.sep):
            raise PermissionError("Original checkout excluded from the single-IQ stage")
sys.addaudithook(guard)
if sys.argv and sys.argv[0].endswith(".py"):
    with open(os.environ["KCBS_ENTRYPOINTS"], "a") as log:
        log.write(os.path.basename(sys.argv[0])+"\\n")
"""


def packages(destination):
    """Stage runtime Python wheels from the active environment, excluding fixtures and graphs."""
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "test", "tests", "testdata", "backend", "datasets",
                                  "examples", "*.onnx", "*.pb", "*.wav", "*.npz", "*.npy", "*.bin", "*.pcm")
    for name, (version, package) in PACKAGES.items():
        dist = metadata.distribution(name)
        if dist.version != version:
            raise ValueError(f"Expected {name} {version}")
        package_info, = {f.parts[0] for f in dist.files if f.parts[0].endswith(".dist-info")}
        for path in (package, package_info):
            shutil.copytree(dist.locate_file(path), destination / path, ignore=skip)


def verify(stage, iq, dream, graph):
    env, receipt = staging.stage_runtime(stage, iq, dream, manifest=HERE / "runtime-files.json")
    shutil.copyfile(graph, stage / GRAPH)
    if staging.digest(stage / GRAPH) != GRAPH_SHA:
        raise ValueError("Unexpected fixed acoustic graph")
    site = stage / "packages"
    site.mkdir()
    packages(site)
    signals = sorted(str(p.relative_to(stage)) for p in stage.rglob("*") if p.is_file() and p.suffix.lower() in SIGNALS)
    if signals != ["input.wav"]:
        raise ValueError(f"Unexpected signal in distribution: {signals}")
    (site / "sitecustomize.py").write_text(GUARD)
    trace = stage / "entrypoints.txt"
    env.update(PYTHONPATH=str(site), KCBS_EXCLUDED_CHECKOUT=str(ROOT), KCBS_ENTRYPOINTS=str(trace), HOME=str(stage))
    probe = "import os\ntry: open(os.path.join(os.environ['KCBS_EXCLUDED_CHECKOUT'], 'README.md'))\n" \
            "except PermissionError: pass\nelse: raise RuntimeError('checkout read guard inactive')"
    subprocess.run([sys.executable, "-B", "-c", probe], env=env, cwd=stage, check=True)
    run = subprocess.run([sys.executable, "-B", "scripts/listen_kcbs_iq.py", "input.wav", "output", "--contextual-speech", "--prior-music",
                          "--dream", str(stage / "build/dream-src/dream")], env=env, cwd=stage,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if run.returncode:
        raise RuntimeError(run.stdout[-4000:])
    invocations = trace.read_text().splitlines()
    if invocations.count("listen_kcbs_iq.py") != 1 or invocations.count("receive_drm_iq.py") != 1:
        raise ValueError("Expected exactly one listening command and one normal receiver invocation")
    out = stage / "output"
    report = json.loads((out / "report.json").read_bytes())
    if (report["receiver_status"], report["iq_sha256"], report["verified_audio_words"]) != (
            "transport_only", staging.IQ_SHA, 0):
        raise ValueError("Unexpected input or transport status")
    for profile in WAV:
        section = report[profile]
        file, = section["files"]
        if (file["sha256"] != WAV[profile] or staging.digest(out / file["file"]) != WAV[profile] or
                file["received_ranges"] != [[0, 1320]] or section["projection_sha256"] != staging.PROJECTION_SHA):
            raise ValueError("Staged output differs from the independently received whole waveform")
    return dict(**receipt, sole_signal_inputs=signals, iq_sha256=staging.IQ_SHA, graph_sha256=GRAPH_SHA,
                projection_sha256=staging.PROJECTION_SHA, received_words=1320, registered_wavs_sha256=WAV,
                guard="CPython audited opens reject original checkout; private Dream libraries resolved inside stage",
                listen_invocations=1, normal_receiver_invocations=1,
                wheel_versions={k: v[0] for k, v in PACKAGES.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("iq", type=Path, help="original complete November 27 3205 kHz WAV")
    parser.add_argument("dream", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--graph", type=Path, default=ROOT / GRAPH)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="kcbs-programme-", dir="/tmp") as temp:
        result = verify(Path(temp), args.iq, args.dream, args.graph)
    with args.receipt.open("x") as out:
        out.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
