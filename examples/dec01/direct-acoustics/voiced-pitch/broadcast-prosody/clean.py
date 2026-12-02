"""Replay the harmonic speech and sparse pitch outputs in a clean single-CF32 distribution."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT / "examples/receiver-control/programme-listening"))
import standalone as package

IQ = "0972ce82793b2559d6c21299f555b4db0776f7b8e349da3e6dabf1426537a7a0"
PROJECTION = "a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e"
EXPECTED = {
    "listening/speech-001.wav": "9928f7ddeb824bd30dcadb365d08e86fbc81e35e4b6e748b8ca570e88788467a",
    "listening/music-001.wav": "080102a40f8ea4d236ac04066d12a3fe923926599c1ed86aba05db7c9506c853",
    "speech-pitch-001.wav": "876d6cf160fcc1186bbd69d408f1f6d884bec9b52f44141d3650121138ca80f4",
    "speech-pitch-001.npz": "da8da449756e8271fb63dbf23fdcf9f82366b9673dff2cccffac7d7790913111",
}


def verify(stage, iq, dream):
    staging = package.staging
    staging.IQ_SHA = IQ
    env, receipt = staging.stage_runtime(stage, iq, dream, manifest=package.HERE / "runtime-files.json")
    (stage / "input.wav").rename(stage / "input.cf32")
    runner = stage / HERE.relative_to(ROOT)
    runner.mkdir(parents=True)
    wrappers = {}
    for name in ("receive.py", "pitch_audio.py"):
        shutil.copyfile(HERE / name, runner / name)
        wrappers[name] = staging.digest(runner / name)
    shutil.copyfile(ROOT / package.GRAPH, stage / package.GRAPH)
    if staging.digest(stage / package.GRAPH) != package.GRAPH_SHA:
        raise ValueError("Unknown acoustic graph")
    site = stage / "packages"
    site.mkdir()
    package.packages(site)
    signals = sorted(str(p.relative_to(stage)) for p in stage.rglob("*") if p.is_file() and p.suffix.lower() in package.SIGNALS)
    if signals != ["input.cf32"]:
        raise ValueError("Unexpected additional signal in isolated receiver")
    (site / "sitecustomize.py").write_text(package.GUARD)
    trace = stage / "entries"
    env.update(PYTHONPATH=str(site), KCBS_EXCLUDED_CHECKOUT=str(ROOT), KCBS_ENTRYPOINTS=str(trace), HOME=str(stage))
    probe = "import os\ntry: open(os.path.join(os.environ['KCBS_EXCLUDED_CHECKOUT'],'README.md'))\nexcept PermissionError: pass\nelse: raise RuntimeError('absent checkout read guard')"
    subprocess.run([sys.executable, "-B", "-c", probe], check=True, cwd=stage, env=env)
    args = [str((runner / "receive.py").relative_to(stage)), "input.cf32", "result", "--sample-rate", "12000",
            "--dream", str(stage / "build/dream-src/dream")]
    proc = subprocess.run([sys.executable, "-B", *args], cwd=stage, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode:
        raise RuntimeError(proc.stdout[-3500:])
    entries = trace.read_text().splitlines()
    if any(entries.count(name) != 1 for name in ("receive.py", "listen_kcbs_iq.py", "receive_drm_iq.py")):
        raise ValueError("Expected one learner-free playback and one physical demodulation")
    result = stage / "result"
    files = {name: staging.digest(result / name) for name in EXPECTED}
    if files != EXPECTED:
        raise ValueError(f"Different signed listening output: {files}")
    report = json.loads((result / "listening/report.json").read_bytes())
    speech, = report["speech"]["files"]
    if (report["iq_sha256"], report["consumed_sample_pairs"], report["verified_audio_words"],
            report["speech"]["projection_sha256"], speech["received_ranges"], speech["harmonic_words"]) != (
            IQ, 3600000, 0, PROJECTION, [[0, 14840]], 3150):
        raise ValueError("Unexpected native word receipt or waveform coverage")
    return dict(**receipt, iq=IQ, only_signal=signals, files=files, native_projection=PROJECTION,
                received_pairs=3600000, estimated_words=14840, harmonic_words=3150, tone_words=5357,
                whole_file_gain=speech["gain"], verified_complete_evs_words=0, fixed_graph=package.GRAPH_SHA,
                wrappers=wrappers, entrypoints=entries, checkout_open_guard=True, verifier=staging.digest(Path(__file__)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("iq", "dream", "output"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    with TemporaryDirectory(prefix="kcbs-harmonic-") as tmp:
        receipt = verify(Path(tmp), args.iq, args.dream)
    with args.output.open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
