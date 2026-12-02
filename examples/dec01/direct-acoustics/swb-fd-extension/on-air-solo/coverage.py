"""Count direct November 19 high-band observations in the predeclared solo passage."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
EXPORT = ROOT / "work/dec02-spectrum/swb-fd-extension/nov19-fields.npz"
PROTOCOL_SHA = "5a541a3488256d38a9f60c342e80c8bfde405eac71aadc5df0c43795da9fba77"
EXPORT_SHA = "9cd637f48abd6791c086510322a6d3adef3ecbe02cdefa92abcfc82345e2ae20"
CLASS = {-1: "absent", 0: "noise", 1: "transient", 2: "normal", 3: "harmonic"}
START = 2597316839 + 2940
WORDS = 420


def pinned(path, expected):
    actual = sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch for {path}")
    return actual


def coverage():
    protocol_pin = pinned(HERE / "protocol.md", PROTOCOL_SHA)
    export_pin = pinned(EXPORT, EXPORT_SHA)
    with np.load(EXPORT, allow_pickle=False) as archive:
        coords = 20 * archive["ticks"].astype(np.int64) + archive["slots"]
        if not np.all(np.diff(coords) > 0):
            raise ValueError("Native word order or uniqueness changed")
        inside = (coords >= START) & (coords < START + WORDS)
        levels = archive["spectral_levels_q1"][inside, :2]
        classes = archive["bwe_class"][inside]
    if not np.isin(classes, list(CLASS)).all():
        raise ValueError("Unexpected bandwidth-extension class")
    qualified = np.isin(classes, [0, 2, 3]) & (levels >= 0).all(axis=1)
    n = int(qualified.sum())
    return {
        "protocol_sha256": protocol_pin,
        "native_fields_sha256": export_pin,
        "native_range_exclusive_end": [START, START + WORDS],
        "total_native_slots": WORDS,
        "seconds": WORDS / 50,
        "native_fd_bwe_entries_in_window": int(inside.sum()),
        "class_counts": {label: int((classes == code).sum()) for code, label in CLASS.items()},
        "distinct_native_coordinates_with_first_two_levels": n,
        "distinct_first_two_level_pairs": len(np.unique(levels[qualified], axis=0)),
        "minimum_required_native_coordinates": 20,
        "eligible_for_reference_scoring": n >= 20,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_receipt", type=Path)
    output = parser.parse_args().new_receipt
    with output.open("x") as handle:
        json.dump(coverage(), handle, indent=2, allow_nan=False)
        handle.write("\n")
