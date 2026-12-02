"""Check production stable music on the member radio's natural runs at the Edogawa clock."""
from hashlib import sha256
import json

import numpy as np

from check_delivery import HERE, OUT, STUDY, peer
from estimate_kcbs_speech import observed
from listen_kcbs_iq import MUSIC, playback_module


def main():
    expected = peer.read(STUDY / "results.json")
    native = OUT / "member/radio/diversity/transport/direct-slots.npz"
    prior = expected["member"]
    assert peer.digest(native) == prior["projection"]
    coords, words = observed(native)
    grid = np.arange(expected["timeline_first"], expected["timeline_first"] + expected["timeline_words"])
    pcm = np.zeros((len(grid), 640), dtype="<i2")
    runtime = playback_module("verified_member_stable", MUSIC / "half-hop/half_hop_runtime.py")
    models = runtime.load_models()
    covered = np.zeros(len(grid), dtype=bool)
    for first, length in prior["complete_natural_runs"]:
        lo = int(np.searchsorted(coords, first))
        ix = np.arange(lo, lo + length)
        np.testing.assert_array_equal(coords[ix], first + np.arange(length))
        assert not lo or coords[lo - 1] != first - 1
        assert lo + length == len(coords) or coords[lo + length] != first + length
        active = first
        for block in runtime.synthesize(words[ix], coords[ix], models, stable_phase=True):
            clock = active + np.arange(len(block))
            keep = (clock >= grid[0]) & (clock <= grid[-1])
            positions = clock[keep] - grid[0]
            assert not covered[positions].any()
            pcm[positions] = block[keep]
            covered[positions] = True
            active += len(block)
        assert active == first + length
    np.testing.assert_array_equal(covered, np.isin(grid, coords, assume_unique=True))
    digest = sha256(pcm.tobytes()).hexdigest()
    assert digest == prior["timeline_arms"]["quadrature"]["signed_pcm_sha256"]
    assert not pcm[~covered].any()
    peak = max(-int(pcm.min()), int(pcm.max()))
    assert peak < 32767
    result = dict(iq=prior["source"], existing_native_projection=prior["projection"], full_runs=prior["complete_natural_runs"],
                  first_native_word=int(grid[0]), timeline_words=len(grid), supported_words=int(covered.sum()),
                  exact_signed_music_samples=pcm.size, gap_samples=int((~covered).sum()) * 640,
                  signed_pcm_sha256=digest, peak=peak, code=peer.digest(HERE / "check_member_music.py"),
                  independent_reference=peer.digest(STUDY / "results.json"))
    (HERE / "member-music.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
