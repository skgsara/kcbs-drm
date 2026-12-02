"""Admit only a pinned speech renderer after the long receiver has processed its input."""
from hashlib import sha256
import os
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parents[2]
parent_guard = BASE / "guard/sitecustomize.py"
# Preserve the receiver's argv[0] while importing the shared audit hook.
exec(compile(parent_guard.read_bytes(), str(parent_guard), "exec"),
     {"__file__": str(parent_guard), "__name__": "kcbs_graph_guard"})


class PinnedSpeech:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "kcbs_harmonic_speech":
            seal = Path(os.environ["KCBS_RENDER_SEAL"])
            end = time.monotonic() + 1500
            while not seal.is_file():
                if time.monotonic() >= end:
                    raise RuntimeError("Timed out awaiting the verified scratch-bounded renderer digest")
                time.sleep(2)
            digest = sha256(Path(os.environ["KCBS_RENDER_SOURCE"]).read_bytes()).hexdigest()
            if digest != seal.read_text().strip():
                raise RuntimeError("The complete listening run expected a different renderer")
            Path(os.environ["KCBS_RENDER_USED"]).write_text(digest + "\n")


sys.meta_path.insert(0, PinnedSpeech())
