"""Re-run each sealed stage in a fresh process and compare original JSON bytes."""
from importlib import import_module
import json
from pathlib import Path
import subprocess
import sys


def verify(path, data):
    encoded = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    assert encoded.encode() == path.read_bytes(), f"Replay differs at {path.name}"


if __name__ == "__main__":
    stages = ("seal_iq", "reference_words", "score")
    if len(sys.argv) == 1:
        for name in stages:
            subprocess.run([sys.executable, "-B", Path(__file__), name], check=True)
    else:
        name, = sys.argv[1:]
        assert name in stages
        stage = import_module(name)
        stage.save = verify
        stage.main()
