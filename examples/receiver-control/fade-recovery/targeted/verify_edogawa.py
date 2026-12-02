"""Verify targeted additions against the same broadcast at an independent receiver."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from windows import BASE, HERE, study, verify_file

sys.path.insert(0, str(HERE.parent))
from peer_centered import MASK, aligned, read

PROTOCOL = "32e316de4395e4786b5279e8fa71c57e9c37fbbd4109b45fb005440e99e32c19"


def check():
    verify_file(HERE / "separate-frequency.md", PROTOCOL)
    baseline = read(study.WORK / "delivered/edogawa")
    peer = read(study.BASE / "programme-listening/member-centered")
    observations = study.read(BASE / "edogawa/results.json")
    if baseline["input"] != observations["source"] or baseline["input"] == peer["input"]:
        raise ValueError("Expected two different original IQs recording the same programme")
    snapshot = BASE / "edogawa/raw/combined/transport/direct-slots.npz"
    verify_file(snapshot, observations["arms"]["raw"]["counts"]["hashes"]["direct-slots.npz"])
    with np.load(snapshot, allow_pickle=False) as data:
        coords = (20 * data["ticks"][:, None] + np.arange(20)).ravel()
        added_words = data["direct_octets"][:, :, MASK].reshape(-1, 22)
        added_mask = data["direct_octet_mask"][:, :, MASK].reshape(-1, 22)
    if np.any(np.diff(coords) <= 0):
        raise ValueError("Native word coordinates are not strictly ordered")
    old, old_mask = aligned(baseline, coords)
    other, other_mask = aligned(peer, coords)
    if np.any(old_mask & ~added_mask) or np.any(old[old_mask] != added_words[old_mask]):
        raise ValueError("Reacquisition failed to retain previously received values")
    new = added_mask & ~old_mask
    comparable = new & other_mask
    complete = added_mask.all(axis=1) & ~old_mask.all(axis=1)
    shared = complete & other_mask.all(axis=1)
    wrong, wrong_mask = aligned(peer, coords + 1)
    common = shared & wrong_mask.all(axis=1)
    return dict(protocol=PROTOCOL, verifier=study.sha(Path(__file__)), baseline_iq=baseline["input"],
                independent_iq=peer["input"], baseline_projection=baseline["projection"],
                independent_projection=peer["projection"], tested_projection=study.sha(snapshot),
                added_octets=int(new.sum()), peer_witnessed_added_octets=int(comparable.sum()),
                different_added_octets=int(np.count_nonzero(added_words[comparable] != other[comparable])),
                additional_complete_words=int(complete.sum()), peer_measurable_complete_words=int(shared.sum()),
                identical_complete_words=int(np.all(added_words[shared] == other[shared], axis=1).sum()),
                displacement_control=dict(common_words=int(common.sum()),
                    correct_identical=int(np.all(added_words[common] == other[common], axis=1).sum()),
                    one_word_late_identical=int(np.all(added_words[common] == wrong[common], axis=1).sum())),
                newly_comparable_complete_coordinates=coords[shared].tolist())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    result = check()
    study.save(args.out, result)
    print(json.dumps({k: v for k, v in result.items() if k != "newly_comparable_complete_coordinates"}))
