"""Run the ordinary listener with graph imports disabled, then audit its complete delivery."""
import os
import subprocess
import sys

from check_delivery import HERE, OUT, ROOT, main as verify


def run():
    iq = ROOT / "examples/nov27/validation/swb-gsc/7l4iou-6140-20261128T0002Z-iq48.flac"
    destination = OUT / "stable-edogawa"
    log = OUT / "stable-edogawa.log"
    trace = OUT / "stable-edogawa-entrypoints.txt"
    if destination.exists() or trace.exists():
        raise FileExistsError("The guarded command requires a new output and trace; run check_delivery.py to audit the existing delivery.")
    OUT.mkdir(exist_ok=True, parents=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONPATH=str(HERE / "guard"),
               PYTHONDONTWRITEBYTECODE="1", KCBS_AUDIT_IQ=str(iq), KCBS_AUDIT_OUTPUT=str(destination),
               KCBS_AUDIT_ENTRYPOINTS=str(trace))
    env.setdefault("KCBS_DREAM", str(ROOT / "work/dream-clear-control/dream"))
    probe = """for name in ('onnx', 'onnxruntime', 'google.protobuf'):
    try:
        __import__(name)
    except ModuleNotFoundError as exc:
        assert str(exc).startswith('Graph dependencies excluded')
    else:
        raise RuntimeError(name)
for name in ('models/kcbs-korean-acoustic-layer9.onnx', 'work/dec02-spectrum/narrow-runtime/member/music-001.wav'):
    try:
        open(name, 'rb')
    except PermissionError:
        pass
    else:
        raise RuntimeError(name)
"""
    subprocess.run([sys.executable, "-B", "-c", probe], env=env, cwd=ROOT, check=True)
    command = [sys.executable, "-B", "scripts/listen_kcbs_iq.py", str(iq), str(destination),
               "--recover-narrow-lines", "--stable-music", "--bundled-pitch"]
    with log.open("w") as f:
        subprocess.run(command, env=env, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, check=True)
    verify()


if __name__ == "__main__":
    run()
