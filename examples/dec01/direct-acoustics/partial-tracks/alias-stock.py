"""Check receiver-dispatched unsharpened GENERIC against both original stock fixtures."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
ADJACENT = HERE.parent / "unsharpened-generic"
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT/"scripts"), str(HERE)]
from evs_direct_partial_pulses import partial_fixed_codebook_pulses
from evs_direct_pulses import fixed_codebook_pulses
from receiver_acelp_layout import core_field_words
from stock import counts, fractions, digest

PROTOCOL = "9df9da6a7333886cf08831ec9b013ed944cbb3cb568c9cce759f10ba48b01d29"


def compare(words, trace, full):
    """Use the direct-mode octet to select stock oracle events; strip opaque positions for the reader."""
    slots = np.flatnonzero((words[:, 0] & 0xfc) == 0x98)
    original = words[slots].copy()
    mask = np.ones(original.shape, bool)
    if not full:
        mask[:, 1::3] = False
    direct = np.where(mask, original, np.uint8(0))
    before = direct.copy()
    core = core_field_words(direct, mask)
    values, known = partial_fixed_codebook_pulses(core, mask)
    old_values, tracks = fixed_codebook_pulses(core, mask)
    baseline = np.tile(tracks, (1, 1, 16))
    if not np.array_equal(before, direct) or not np.array_equal(core[:, 0], 0x50 | (original[:, 0] & 3)):
        raise ValueError("unexpected alias dispatch or mutated received word")
    poisoned = np.where(mask, original, np.uint8(255))
    vp, mp = partial_fixed_codebook_pulses(core_field_words(poisoned, mask), mask)
    if not np.array_equal(known, mp) or not np.array_equal(values[known], vp[mp]):
        raise ValueError("a masked transport byte changed the reported observations")
    ordered = {int(frame):i for i,frame in enumerate(slots)}
    cursor = Counter()
    oracle = np.empty(values.shape, dtype=np.int8)
    for line in trace.splitlines():
        if not line.startswith("PULSE "):
            continue
        _, frame, start, width, *pulse = line.split()
        frame = int(frame)
        if frame not in ordered:
            continue
        sub = cursor[frame]
        if sub >= 4 or (int(start), int(width)) != ((65,28),(106,28),(150,28),(191,36))[sub] or len(pulse) != 64:
            raise ValueError("unexpected pulse layout or length")
        oracle[ordered[frame], sub] = np.array(pulse, dtype=np.int8)
        cursor[frame] += 1
    if len(cursor) != len(slots) or any(n != 4 for n in cursor.values()):
        raise ValueError("missing stock pulse event")
    if not np.array_equal(oracle[baseline], old_values[baseline]) or np.any(baseline & ~known):
        raise ValueError("baseline full-track observation differs or was lost")
    if not np.array_equal(oracle[known], values[known]):
        raise ValueError("reported raw pulse sample differs from the stock decoder")
    if full and not known.all():
        raise ValueError("complete authored control did not reproduce complete vector")
    extra = known & ~baseline
    c = counts(oracle, baseline, known)
    return dict(frames=len(slots), masks_match_after_poisoning=True, samples_match_after_poisoning=True,
                total_sample_mismatches=0, counts=c, fractions=fractions(c),
                additional_amplitude_counts={str(v):int(np.count_nonzero(extra & (oracle == v))) for v in (-2,-1,0,1,2)})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True, help="new result filename")
    args = p.parse_args()
    if digest(HERE/"alias-stock-protocol.md") != PROTOCOL:
        raise ValueError("stock alias protocol changed")
    args.work.mkdir(exist_ok=True, parents=True)
    module_spec = importlib.util.spec_from_file_location("unsharpened_fixture", ADJACENT/"verify.py")
    fixture = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(fixture)
    checks = []
    old_check = fixture.check
    def check_fields(words, trace, full):
        matched = old_check(words, trace, full)
        checks.append((full, compare(words, trace, full)))
        return matched
    # Intercept only the comparison callback. The original fixture alone prepares
    # both streams, compiles the unchanged stock observer and compares the PCM.
    prior_path = args.work/"unsharpened-stock.json"
    with patch.object(fixture, "check", check_fields):
        fixture.run(prior_path)
    if json.loads(prior_path.read_bytes()) != json.loads((ADJACENT/"stock.json").read_bytes()):
        raise ValueError("underlying original fixture, stream, PCM or comparison differs")
    if [flag for flag,_ in checks] != [True,False,True,False]:
        raise ValueError("unexpected order of original fixture controls")
    prior = json.loads(prior_path.read_bytes())
    out = dict(protocol_sha256=PROTOCOL, original_fixture_receipt_sha256=digest(ADJACENT/"stock.json"),
               reader_sha256=digest(ROOT/"scripts/evs_direct_partial_pulses.py"),
               observer_sha256=digest(ADJACENT/"observe.c"), scorer_sha256=digest(Path(__file__)),
               dispatch_sha256=digest(ROOT/"scripts/receiver_acelp_layout.py"),
               input_pcm_sha256=prior["input_pcm_sha256"], variants={})
    for i,variant in enumerate(("encoder_output", "cycled_two_lsf_bits")):
        source = prior[variant]
        full, direct = checks[2*i][1], checks[2*i+1][1]
        if direct["counts"]["baseline_known"] != source["direct_projection"]["signed_track_samples"]:
            raise ValueError("old direct sample count differs")
        out["variants"][variant] = dict(g192_sha256=source["g192_sha256"], stock_and_observer_pcm_sha256=source["matching_stock_pcm_sha256"],
                                        modes=source["original_mode_octets"], full=full, direct=direct)
    with args.out.open("x") as f:
        json.dump(out, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
