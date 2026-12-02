"""Pack the pinned seven-donor coefficients and their fixed orthogonal spectral basis."""
import argparse
from hashlib import file_digest
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import orth
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from kcbs_music_waveform import CENTERS, load_model

WEIGHTS_SHA256 = "e84c20b4dacc9c3f64e958bfbdeb26d957b6ba27eae19ae3d785698962083c06"


def package(source, destination):
    with source.open("rb") as handle:
        if file_digest(handle, "sha256").hexdigest() != WEIGHTS_SHA256:
            raise ValueError("Incorrect donor weights")
        handle.seek(0)
        with np.load(handle, allow_pickle=False) as data:
            weights = {name: data[name] for name in data.files}
    frequencies = np.arange(1, 160) * 50.
    mel = 2595 * np.log10(1 + frequencies / 700)
    basis = orth(np.column_stack([np.interp(mel, CENTERS, row) for row in np.eye(32)]))
    np.testing.assert_allclose(basis @ basis.T, load_model()["projector"], atol=1e-14, rtol=0.)
    with destination.open("xb") as output:
        np.savez_compressed(output, **weights, basis=basis)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        package(args.source, args.destination)
