"""Export conservative TCX20 acoustic bounds from one native direct-slot projection."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from bounds import digest, project, public_tables
from observe import load


def export(source, destination):
    words, mask, coords = load(source)
    with TemporaryDirectory() as scratch:
        tables = public_tables(Path(scratch))
    rows, residual, endpoint, legal = project(words, mask, coords, tables)
    with destination.open("xb") as out:
        np.savez_compressed(out, format="tcx20-lsf-coordinate-bounds-v1",
                            projection_sha256=digest(source), native_slot_coordinates=coords[rows],
                            residual_lower_hz=residual[:,0], residual_upper_hz=residual[:,1],
                            ordinary_endpoint_lower_hz=endpoint[:,0], ordinary_endpoint_upper_hz=endpoint[:,1],
                            all_layouts_have_legal_rank=legal)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("projection", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    export(a.projection, a.output)
