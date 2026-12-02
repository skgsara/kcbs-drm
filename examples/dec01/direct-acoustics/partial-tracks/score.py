"""Count additional directly determined ACELP samples in each receiver projection."""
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
from evs_direct_pulses import _LAYOUTS, _TRACK_BITS, fixed_codebook_pulses


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(samples, prior, extra, tracks):
    """View as frame, subframe, track, and position within track."""
    select = tracks[..., None]
    new = extra & select
    old = prior & select
    nonzero = new & (samples != 0)
    physical = samples[nonzero].astype(np.int64)
    signs, counts = np.unique(physical, return_counts=True)
    return {
        "eligible_tracks": int(tracks.sum()),
        "complete_tracks": int(old.all(axis=-1).sum()),
        "previous_exact_nonzero_samples": int(np.count_nonzero(samples[old])),
        "previous_exact_energy": int(np.square(samples[old].astype(np.int64)).sum()),
        "additional_exact_zero_samples": int(new.sum() - len(physical)),
        "additional_exact_nonzero_samples": len(physical),
        "additional_exact_energy": int(np.square(physical).sum()),
        "additional_amplitude_counts": {str(s): int(n) for s, n in zip(signs, counts)},
        "tracks_with_additional_nonzero": int(nonzero.any(axis=3).sum()),
        "subframes_with_additional_nonzero": int(nonzero.any(axis=(2, 3)).sum()),
        "frames_with_additional_nonzero": int(nonzero.any(axis=(1, 2, 3)).sum()),
    }


def score(path):
    with np.load(path, allow_pickle=False) as z:
        words = z["direct_octets"].reshape(-1, 33)
        mask = z["direct_octet_mask"].reshape(-1, 33)
    old, old_tracks = fixed_codebook_pulses(words, mask)
    samples, exact = partial_fixed_codebook_pulses(words, mask)
    old_mask = np.tile(old_tracks, (1, 1, 16))
    if not np.all(exact[old_mask]) or not np.array_equal(samples[old_mask], old[old_mask]):
        raise ValueError("complete track coverage or amplitude changed")
    def track_view(array):
        return array.reshape(-1, 4, 16, 4).swapaxes(2, 3)
    pulses, prior, extra = map(track_view, (samples, old_mask, exact & ~old_mask))
    allocation = np.zeros(old_tracks.shape, np.uint8)
    details = {}
    for mode, subframes in _LAYOUTS:
        eligible = mask[:, 0] & ((words[:, 0] & 0xfc) == mode)
        widths = [[len(bits) for bits in _TRACK_BITS[width]] for _, width in subframes]
        allocation[eligible] = widths
        by_width = {}
        for width in (5, 9):
            include = eligible[:, None, None] & (allocation == width)
            by_width[f"{width}_bit_track"] = summarize(pulses, prior, extra, include)
        details[hex(mode)] = {"eligible_frames": int(eligible.sum()), **by_width}
    return {
        "input_sha256": sha(path),
        "timeline_slots": len(words),
        "received_mode_octets": int(mask[:, 0].sum()),
        "eligible_frames": int((allocation[:, 0, 0] != 0).sum()),
        "by_mode": details,
        "all": summarize(pulses, prior, extra, allocation != 0),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-3205", type=Path, default=ROOT / "work/dec01-iq/issue4-3205")
    parser.add_argument("--input-6140", type=Path, default=ROOT / "work/dec01-iq/issue4-6140")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if sha(HERE / "protocol.md") != (HERE / "protocol.sha256").read_text().split()[0]:
        raise ValueError("protocol digest differs")
    report = {}
    for freq, base in ((3205, args.input_3205), (6140, args.input_6140)):
        for name, directory in (("primary", base), ("diversity", base / "diversity")):
            path = directory / "transport/direct-slots.npz"
            report[f"{freq}_{name}"] = score(path)
    hashes = {p.name: sha(p) for p in (HERE / "protocol.md", Path(__file__),
              ROOT / "scripts/evs_direct_pulses.py", ROOT / "scripts/evs_direct_partial_pulses.py")}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"inputs": report, "hashes": hashes}, indent=2) + "\n")


if __name__ == "__main__":
    main()
