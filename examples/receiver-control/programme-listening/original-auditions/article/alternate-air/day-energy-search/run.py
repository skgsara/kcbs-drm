"""Run the extraction and both checks in one process with a temporary RAM cache."""
from pathlib import Path
from tempfile import TemporaryDirectory

from cache import build
from search import main as discover
from corroborate import main as corroborate


if __name__=="__main__":
    with TemporaryDirectory(dir="/dev/shm") as folder:
        cache=Path(folder)/"levels.npy"
        build(cache)
        discover(cache)
        corroborate()
