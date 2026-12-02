"""Score a pair of post-reception direct-slot projections against the released music stream."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from check_evs_origin import PROJECTED_OCTETS
from compare_evs_group import read_words


def identity(path):
    return dict(file=str(path), sha256=sha256(path.read_bytes()).hexdigest())


def read_programme(ledger, stream):
    positions = {}
    words = []
    supplied = []
    with ledger.open(newline="") as f:
        for row, word in zip(csv.DictReader(f), read_words(stream), strict=True):
            c, p, k, role = (int(row[name]) for name in ("counter", "phase", "cycle", "position"))
            if not (0 <= c <= 0xffffffff and 0 <= p < 3 and 0 <= k < 5 and 1 <= role <= 4):
                raise ValueError("invalid slot coordinates in published ledger")
            key = (3*c + p, 4*k + role - 1)
            if key in positions or bool(word) != (row["source"] != "erasure"):
                raise ValueError("duplicate ledger slot or inconsistent G.192 erasure")
            positions[key] = len(words)
            supplied.append(bool(word))
            words.append(np.frombuffer(word or bytes(33), dtype=np.uint8))
    return positions, np.stack(words), np.array(supplied)


def read_projection(path, positions):
    values = np.zeros((len(positions), 33), np.uint8)
    known = np.zeros(values.shape, bool)
    outside = 0
    with np.load(path, allow_pickle=False) as z:
        ticks, direct, mask = (z[name] for name in ("ticks", "direct_octets", "direct_octet_mask"))
        if (ticks.ndim != 1 or ticks.dtype.kind not in "iu" or len(np.unique(ticks)) != len(ticks)
                or direct.dtype != np.uint8 or mask.dtype != bool
                or direct.shape != mask.shape or mask.shape != (len(ticks), 20, 33)):
            raise ValueError("invalid direct-slot array")
        if mask[..., ~np.isin(np.arange(33), PROJECTED_OCTETS)].any():
            raise ValueError("projection includes an opaque octet")
        for tick, row, flags in zip(ticks, direct, mask, strict=True):
            for slot in range(20):
                index = positions.get((int(tick), slot))
                if index is None:
                    outside += int(flags[slot].sum()) * 8
                else:
                    values[index] = row[slot]
                    known[index] = flags[slot]
    return values, known, outside


def differences(left, right, mask):
    return int(np.unpackbits(np.bitwise_xor(left[mask], right[mask])).sum())


def score(values, known, words, supplied):
    compared = known & supplied[:, None]
    overlap = compared.any(axis=1)
    return dict(received_slots_in_ledger=int(known.any(axis=1).sum()),
                direct_bits_in_ledger=int(known.sum()) * 8,
                published_supplied_slots_in_overlap=int(overlap.sum()),
                published_erasure_slots_in_overlap=int(np.count_nonzero(known.any(axis=1) & ~supplied)),
                maximum_comparable_bits_in_overlapping_supplied_words=int(overlap.sum()) * len(PROJECTED_OCTETS) * 8,
                direct_bits_compared=int(compared.sum()) * 8,
                mismatched_bits=differences(values, words, compared))


def compare(args):
    positions, words, supplied = read_programme(args.ledger, args.stream)
    receivers = {}
    projections = []
    for name, path in (("3205", args.iq3205_projection), ("6140", args.iq6140_projection)):
        values, known, outside = read_projection(path, positions)
        receivers[name] = dict(input=identity(path), direct_bits_outside_ledger=outside,
                               **score(values, known, words, supplied))
        projections.append((values, known))
    (a, ak), (b, bk) = projections
    common = ak & bk
    conflict = common & (a != b)
    union = (ak | bk) & ~conflict
    return dict(ledger=identity(args.ledger), stream=identity(args.stream),
                ledger_slots=len(words), published_supplied_words=int(supplied.sum()),
                unverified_octets_per_word=33-len(PROJECTED_OCTETS),
                receivers=receivers, cross_receiver_shared_bits=int(common.sum()) * 8,
                cross_receiver_differing_bits=differences(a, b, common),
                union_conflicting_octets_quarantined=int(conflict.sum()),
                union_in_ledger=score(np.where(ak, a, b), union, words, supplied),
                scope="Direct octets in the supplied recording projections only. The published G.192 stream is a "
                      "reconstruction. Its other octets have no independent clear labels in this score.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("ledger", "stream", "iq3205_projection", "iq6140_projection"):
        parser.add_argument(arg, type=Path)
    print(json.dumps(compare(parser.parse_args()), indent=2))
