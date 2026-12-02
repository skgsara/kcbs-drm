"""Make ONNX and additional recordings unavailable to the verification subprocesses."""
import os
from pathlib import Path
import sys


class NoOnnx:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"onnx", "onnxruntime"} or fullname.startswith("google.protobuf"):
            raise ModuleNotFoundError("Graph dependencies excluded in this reception", name=fullname)


sys.meta_path.insert(0, NoOnnx())
iq = Path(os.environ["KCBS_AUDIT_IQ"]).resolve()
out = Path(os.environ["KCBS_AUDIT_OUTPUT"]).resolve()
media = {".flac", ".wav", ".mp3", ".ogg", ".g192", ".m4a", ".cs8", ".cf32", ".pcm"}


def guard(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        path = Path(os.fsdecode(args[0]))
        if path.suffix.lower() == ".onnx":
            raise PermissionError("Acoustic graph excluded")
        if path.suffix.lower() in media:
            path = path.resolve()
            own_scratch = any(p.parent == out.parent and p.name.startswith(".programme-listening-") for p in path.parents)
            if not (path == iq or path.is_relative_to(out) or own_scratch):
                raise PermissionError("Only the requested IQ and its receiver outputs are visible")


sys.addaudithook(guard)
if sys.argv and sys.argv[0].endswith(".py"):
    with open(os.environ["KCBS_AUDIT_ENTRYPOINTS"], "a") as f:
        f.write(Path(sys.argv[0]).name + "\n")
