"""Run the graph-free member listener once, then verify its sealed RAM-only delivery."""
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
CLOCK = HERE.parents[1]
ROOT = next(p for p in HERE.parents if (p / "scripts/listen_kcbs_iq.py").is_file())
OLD = CLOCK.parent / "narrow-lines/listener/peer/bundled/member-complete"
MANIFEST = ROOT / "examples/receiver-control/programme-listening/runtime-files.json"
FIELD = ROOT / "work/dec02-spectrum"
SOURCE = FIELD / "nov28-3205-long/3205.wav"


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


FINAL = "33cc125a66e0cce619b1ba6c7494ce9a593dbbeffaab1dff30739a6a44ef2871"
RELEASE = "e6c7335dcfaca6986da7b5ab52a441dab3b9cb21a0828a59986e14f5bc86a6ac"
ISOLATED = ROOT / "examples/dec01/direct-acoustics/voiced-pitch/broadcast-prosody/envelope-diagnostic/station-adaptation/isolated"


def run(stage, private):
    frozen = stage / "runtime-files.json"
    shutil.copyfile(MANIFEST, frozen)
    selected = digest(frozen)
    assert selected in (RELEASE, FINAL)
    manifest = json.loads(frozen.read_bytes())
    package = stage / "package"
    for name, pin in manifest.items():
        target = package / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
        assert digest(target) == pin
    iq = stage / "input.wav"
    shutil.copyfile(SOURCE, iq)
    assert digest(iq) == digest(SOURCE)
    dream_path = ROOT / "work/dream-clear-control/dream"
    dream = private / "dream"
    shutil.copy2(dream_path, dream)
    private_libraries = {}
    for line in subprocess.check_output(["ldd", str(dream_path)], text=True).splitlines():
        fields = line.split()
        if len(fields) > 2 and fields[1] == "=>" and Path(fields[2]).is_relative_to(ROOT):
            dest = private / fields[0]
            shutil.copy2(fields[2], dest)
            private_libraries[fields[0]] = digest(dest)
    assert len(private_libraries) == 5
    parent_guard = stage / "guard/sitecustomize.py"
    parent_guard.parent.mkdir()
    shutil.copyfile(OLD.parent / "guard/sitecustomize.py", parent_guard)
    hooks = stage / "member/guard"
    hooks.mkdir(parents=True)
    (hooks / "sitecustomize.py").write_bytes((OLD / "guard/sitecustomize.py").read_bytes() + b"\n" +
                                              (ISOLATED / "sitecustomize.py").read_bytes())
    native_code = private / "guard.c"
    native_code.write_bytes((ISOLATED / "open_guard.c").read_bytes().replace(b'"input.cf32"', b'"input.wav"'))
    guard = private / "guard.so"
    subprocess.run(["cc","-shared","-fPIC","-O2","-o",str(guard),str(native_code),"-ldl"],check=True)
    output = stage / "delivery"
    renderer = package / "scripts/kcbs_harmonic_speech.py"
    scripts = [package / "scripts" / name for name in (
        "listen_kcbs_iq.py", "receive_drm_iq.py", "drm_sample_clock.py", "drm_sample_clock_measure.py")]
    pinned = {str(p.relative_to(package)): digest(p) for p in scripts}
    (stage / "speech-seal").write_text(digest(renderer))
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONPATH=str(hooks), LD_PRELOAD=str(guard), LD_LIBRARY_PATH=str(private),
               KCBS_STAGE=str(stage), KCBS_EXCLUDED_CHECKOUT=str(ROOT), KCBS_GRAPH=str(stage / "unavailable.onnx"),
               KCBS_OPEN_LOG=str(stage / "opens"), KCBS_ENTRIES=str(stage / "guard-entries"),
               TMPDIR=str(stage), PYTHONDONTWRITEBYTECODE="1", KCBS_AUDIT_IQ=str(iq),
               KCBS_AUDIT_OUTPUT=str(output), KCBS_AUDIT_ENTRYPOINTS=str(stage / "entrypoints"),
               KCBS_RENDER_SOURCE=str(renderer), KCBS_RENDER_USED=str(stage / "used"),
               KCBS_RENDER_SEAL=str(stage / "speech-seal"), KCBS_DREAM=str(dream))
    probe = """for n in ('onnx', 'onnxruntime', 'google.protobuf'):
    try: __import__(n)
    except ModuleNotFoundError as e: assert str(e).startswith('Graph dependencies excluded')
    else: raise RuntimeError(n)
for p in ('models/kcbs-korean-acoustic-layer9.onnx','work/original-iq-listening/member-3205-music.flac','work/dec02-spectrum/simulcast-validation/6100-12k.cf32'):
    try: open(p,'rb')
    except PermissionError: pass
    else: raise RuntimeError(p)
"""
    subprocess.run([sys.executable, "-B", "-c", probe], env=env, cwd=package, check=True)
    args = ["scripts/listen_kcbs_iq.py", str(iq), str(output), "--dream", str(dream), "--recover-sample-clock",
            "--recover-narrow-lines", "--stable-music", "--bundled-pitch", "--station-speech"]
    print("Receiver started.", flush=True)
    start = time.monotonic()
    with (stage / "command.log").open("w") as log:
        proc = subprocess.Popen([sys.executable, "-B", *args], env=env, cwd=package, stdout=log, stderr=subprocess.STDOUT)
        while proc.poll() is None:
            time.sleep(2)
        if proc.returncode:
            raise RuntimeError((stage / "command.log").read_text()[-5000:])
    elapsed = time.monotonic() - start
    entries = (stage / "entrypoints").read_text().splitlines()
    assert entries.count("listen_kcbs_iq.py") == entries.count("receive_drm_iq.py") == 1
    print("Receiver returned. Checking full delivery.", flush=True)
    assert digest(frozen) == selected
    assert all(digest(package / p) == wanted for p, wanted in manifest.items())
    assert all(manifest[p] == wanted for p, wanted in pinned.items())
    assert (stage / "used").read_text().strip() == digest(renderer)
    opens = (stage / "opens").read_text().splitlines()
    from collections import Counter
    native_opens = Counter(tuple(line.split("\t")[:2]) for line in opens)
    assert native_opens[("ALLOW","input")] and native_opens[("ALLOW","weights")]
    assert not native_opens[("ALLOW","graph")] and not any(line.startswith("DENY") for line in opens)
    receipt = dict(launcher_sha256=digest(Path(__file__)),native_opens={"/".join(k):v for k,v in sorted(native_opens.items())},
                   native_guard=digest(native_code), python_guard=digest(hooks / "sitecustomize.py"),
                   package_files=len(manifest), package_bytes=sum((package / p).stat().st_size for p in manifest),
                   dream_sha256=digest(dream), private_libraries=private_libraries, only_signal="input.wav",
                   elapsed_seconds=elapsed, argv=["python", "-B", *args[:1], str(SOURCE.relative_to(ROOT)), "NEW_OUTPUT", "--dream", "PINNED_DREAM", *args[5:]],
                   entrypoints=entries, manifest_sha256=digest(frozen), verified_manifest_files=len(manifest),
                   confirmed_before_and_after=pinned, speech_renderer=digest(renderer),
                   member_guard=digest(OLD / "guard/sitecustomize.py"), python_graph_and_media_guard=digest(OLD.parent / "guard/sitecustomize.py"),
                   excluded_imports=["onnx","onnxruntime","google.protobuf"], rejected_input_probes=3,
                   programme_listening_report_sha256=digest(output / "report.json"))
    (stage / "run.json").write_text(json.dumps(receipt))
    verifier = HERE / "verify.py"
    # Keep the one-shot receiver output available if an independent comparison needs repair.
    for _ in range(3):
        stamp = verifier.stat().st_mtime_ns
        p = subprocess.run([sys.executable,"-B",str(verifier),str(stage)],cwd=ROOT)
        if p.returncode == 0:
            return
        print("Verifier halted; retaining RAM stage while the assertion is diagnosed.", flush=True)
        until = time.monotonic() + 600
        while verifier.stat().st_mtime_ns == stamp and time.monotonic() < until:
            time.sleep(2)
        if verifier.stat().st_mtime_ns == stamp:
            p.check_returncode()
    p.check_returncode()


if __name__ == "__main__":
    scratch = Path(sys.argv[1]) if len(sys.argv) == 2 else Path("/dev/shm")
    scratch.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="kcbs-sample-clock-member-",dir=scratch) as temp, TemporaryDirectory(prefix="kcbs-member-native-") as executable:
        print("RAM verification directory", temp, flush=True)
        run(Path(temp),Path(executable))
