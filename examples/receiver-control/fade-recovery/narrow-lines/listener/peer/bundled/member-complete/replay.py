"""Run and verify the complete member listen command inside a transient RAM filesystem."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "scripts/listen_kcbs_iq.py").is_file())
WORK = ROOT / "work/dec02-spectrum/narrow-runtime"


def main():
    iq = ROOT / "work/dec02-spectrum/nov28-3205-long/3205.wav"
    parent = Path(sys.argv[1])
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as scratch:
        stage = Path(scratch)
        result = stage / "member-stable"
        trace = stage / "entrypoints.txt"
        used = stage / "renderer.sha256"
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONPATH=str(HERE / "guard"),
                   TMPDIR=str(stage), PYTHONDONTWRITEBYTECODE="1", KCBS_AUDIT_IQ=str(iq), KCBS_AUDIT_OUTPUT=str(result),
                   KCBS_AUDIT_ENTRYPOINTS=str(trace), KCBS_RENDER_SOURCE=str(ROOT / "scripts/kcbs_harmonic_speech.py"),
                   KCBS_RENDER_USED=str(used), KCBS_RENDER_SEAL=str(WORK / "member-final-renderer.sha256"))
        env.setdefault("KCBS_DREAM", str(ROOT / "work/dream-clear-control/dream"))
        command = [sys.executable, "-B", "scripts/listen_kcbs_iq.py", str(iq), str(result),
                   "--recover-narrow-lines", "--stable-music", "--bundled-pitch"]
        probe = """for n in ('onnx', 'onnxruntime', 'google.protobuf'):
    try: __import__(n)
    except ModuleNotFoundError as e: assert str(e).startswith('Graph dependencies excluded')
    else: raise RuntimeError(n)
for n in ('models/kcbs-korean-acoustic-layer9.onnx', 'work/dec02-spectrum/narrow-runtime/member/music-001.wav'):
    try: open(n, 'rb')
    except PermissionError: pass
    else: raise RuntimeError(n)
"""
        subprocess.run([sys.executable, "-B", "-c", probe], env=env, cwd=ROOT, check=True)
        start = time.monotonic()
        initial = shutil.disk_usage(stage).used
        peak = initial
        with (WORK / "member-stable-command.log").open("w") as logfile:
            proc = subprocess.Popen(command, stdout=logfile, stderr=subprocess.STDOUT, env=env, cwd=ROOT)
            while proc.poll() is None:
                peak = max(peak, shutil.disk_usage(stage).used)
                time.sleep(1)
            if proc.returncode:
                raise RuntimeError((WORK / "member-stable-command.log").read_text()[-2000:])
        measurement = dict(elapsed_seconds=time.monotonic() - start, peak_additional_ram_filesystem_bytes=peak-initial,
                           polling_seconds=1, renderer_sha256=used.read_text().strip(),
                           entrypoints=trace.read_text().splitlines(), disabled_imports=["onnx", "onnxruntime", "google.protobuf"])
        (WORK / "member-complete-run.json").write_text(json.dumps(measurement, indent=2))
        shutil.copyfile(result / "report.json", WORK / "member-complete-listening-report.json")
        meta = stage / "run.json"
        meta.write_text(json.dumps(measurement))
        checker = HERE / "verify.py"
        for _ in range(3):
            stamp = checker.stat().st_mtime_ns
            check = subprocess.run([sys.executable, "-B", str(checker), str(result), str(meta)], cwd=ROOT)
            if check.returncode == 0:
                return
            # Keep the ephemeral evidence alive while a failed verifier is repaired.
            print("Verifier returned", check.returncode, "and retained the full signed delivery for a correction.", flush=True)
            deadline = time.monotonic() + 600
            while checker.stat().st_mtime_ns == stamp and time.monotonic() < deadline:
                time.sleep(2)
            if checker.stat().st_mtime_ns == stamp:
                check.check_returncode()
        check.check_returncode()


if __name__ == "__main__":
    main()
