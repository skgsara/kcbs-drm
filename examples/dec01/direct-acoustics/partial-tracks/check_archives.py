"""Validate the compact receiver extension against the original pulse archive."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from evs_direct_pulses import fixed_codebook_pulses
from received_innovation import export_innovation
from receiver_acelp_layout import core_field_words


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(directory, out):
    projection, previous = directory / "direct-slots.npz", directory / "direct-innovation.npz"
    report = export_innovation(projection, out)
    with np.load(projection, allow_pickle=False) as z:
        words, masks, ticks = z["direct_octets"], z["direct_octet_mask"], z["ticks"]
    readable = core_field_words(words, masks)
    _, old_tracks = fixed_codebook_pulses(readable, masks)
    samples, known = partial_fixed_codebook_pulses(readable, masks)
    extra = known & ~np.tile(old_tracks, (1, 1, 1, 16))
    row, slot = np.nonzero(extra.any(axis=(-2, -1)))
    with np.load(previous, allow_pickle=False) as before, np.load(out, allow_pickle=False) as now:
        if set(before.files) != {"ticks", "slots", "mode_octets", "pulses", "known_tracks"}:
            raise ValueError("expected a prior receiver archive")
        for name in before.files:
            a, b = before[name], now[name]
            if a.dtype != b.dtype or a.shape != b.shape or a.tobytes() != b.tobytes():
                raise ValueError(f"original {name} differs")
        np.testing.assert_array_equal(now["partial_ticks"], ticks[row])
        np.testing.assert_array_equal(now["partial_slots"], slot)
        np.testing.assert_array_equal(now["partial_mode_octets"], words[row, slot, 0])
        observed = np.unpackbits(now["partial_known_samples_packed"], axis=-1, bitorder="big").astype(bool)
        np.testing.assert_array_equal(observed, extra[row, slot])
        values = np.zeros(observed.shape, np.int8)
        indices = now["partial_nonzero_flat_indices"]
        if len(indices) > 1 and not np.all(indices[:-1] < indices[1:]):
            raise ValueError("unordered or repeated nonzero coordinates")
        values.ravel()[indices] = now["partial_nonzero_values"]
        np.testing.assert_array_equal(values, np.where(observed, samples[row, slot], 0))
    by_mode = {}
    for name, mode in (("generic", 0x50), ("voiced", 0x58), ("unsharpened_generic", 0x98)):
        eligible = masks[..., 0] & ((words[..., 0] & 0xfc) == mode)
        e = extra[eligible]
        added = np.where(e, samples[eligible], 0)
        by_mode[name] = {
            "eligible_frames": int(eligible.sum()), "additional_known_zero_samples": int(e.sum() - np.count_nonzero(added)),
            "extra_negative_samples": int((added < 0).sum()), "extra_positive_samples": int((added > 0).sum()),
            "frames_with_extra_nonzero": int(added.any(axis=(-2, -1)).sum()),
            "subframes_with_extra_nonzero": int(added.any(axis=-1).sum()),
        }
    return {
        "projection_sha256": digest(projection), "old_archive_sha256": digest(previous),
        "archive_sha256": digest(out), "original_arrays_compared": 5,
        "slots_with_any_partial_sample": report["slots_with_partial_samples"],
        "slots_with_extra_nonzero": sum(m["frames_with_extra_nonzero"] for m in by_mode.values()),
        "slots_with_partial_samples_only": int((~old_tracks[row, slot].any(axis=(-2, -1))).sum()),
        "additional_samples": report["partial_exact_samples"],
        "additional_nonzero_samples": report["partial_nonzero_samples"], "mode_counts": by_mode,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-3205", type=Path, default=ROOT / "work/dec01-iq/midpoint-receiver-3205")
    p.add_argument("--input-6140", type=Path, default=ROOT / "work/dec01-iq/midpoint-receiver-6140")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    protocol = HERE / "archive-protocol.md"
    if digest(protocol) != (HERE / "archive-protocol.sha256").read_text().split()[0]:
        raise ValueError("registered archive protocol changed")
    args.out.mkdir(parents=True, exist_ok=True)
    report = {}
    for freq, base in ((3205, args.input_3205), (6140, args.input_6140)):
        for profile, directory in (("primary", base), ("diversity", base / "diversity")):
            name = f"{freq}_{profile}"
            report[name] = check(directory / "transport", args.out / f"{name}.npz")
    hashes = {p.name: digest(p) for p in (protocol, Path(__file__), ROOT / "scripts/received_innovation.py",
              ROOT / "scripts/evs_direct_partial_pulses.py", ROOT / "scripts/receiver_acelp_layout.py")}
    (args.out / "archive.json").write_text(json.dumps({"inputs": report, "hashes": hashes}, indent=2) + "\n")


if __name__ == "__main__":
    main()
